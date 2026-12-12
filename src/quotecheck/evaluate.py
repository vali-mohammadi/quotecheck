"""Tune the local methods on dev, run every system on a split, and score them."""

from __future__ import annotations

import csv
import json
import random
import statistics
from collections import Counter
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from . import check, llm, metrics
from .check import Verdict
from .data import Doc

TUNED_PATH = Path("results/tuned.json")
RANDOM_SEEDS = 20
WINDOWS = {"lexical": (1, 2, 3), "embedding": (1, 2, 3), "nli": (1, 2)}
THRESHOLDS = [round(0.02 * i, 2) for i in range(1, 50)]
MODEL_SYSTEMS = ("haiku", "sonnet", "haiku + number rule", "haiku, then sonnet")
LOCAL_SYSTEMS = ("lexical", "embedding", "nli")


@dataclass
class Output:
    """What one system said about one summary."""

    verdicts: list[Verdict]
    calls: list[llm.Completion] = field(default_factory=list)


System = Callable[[Doc], Output]
Scores = list[list[tuple[float, object]]]


def make_scorer(name: str, window: int) -> check.Scorer:
    return {"lexical": check.Lexical, "embedding": check.Embedding, "nli": check.NLI}[name](window)


def claim_texts(doc: Doc) -> list[str]:
    return [c.text for c in doc.claims]


def flags_at(scores: Scores, threshold: float) -> list[bool]:
    return [score < threshold for doc in scores for score, _ in doc]


def tune(dev: list[Doc], names: Sequence[str] = LOCAL_SYSTEMS) -> dict:
    """Pick window and threshold for each local method by F1 on dev. Test is never read here."""
    truth = [c.unsupported for d in dev for c in d.claims]
    tuned: dict = {
        "dev_summaries": len(dev),
        "dev_claims": len(truth),
        "dev_unsupported_share": round(sum(truth) / len(truth), 4),
    }
    for name in names:
        best: dict | None = None
        for window in WINDOWS[name]:
            scorer = make_scorer(name, window)
            scores = [scorer.score(d.source, claim_texts(d)) for d in dev]
            for threshold in THRESHOLDS:
                counts = metrics.count(truth, flags_at(scores, threshold))
                if best is None or counts.f1 > best["dev_f1"]:
                    best = {
                        "window": window,
                        "threshold": threshold,
                        "dev_f1": round(counts.f1, 4),
                        "dev_balanced_accuracy": round(counts.balanced_accuracy, 4),
                    }
        tuned[name] = best
    return tuned


def local_system(name: str, settings: dict) -> System:
    scorer = make_scorer(name, settings["window"])

    def run(doc: Doc) -> Output:
        return Output(
            check.by_threshold(scorer, doc.source, claim_texts(doc), settings["threshold"])
        )

    return run


def model_systems(backend: llm.Backend) -> dict[str, System]:
    def ask(model: str) -> System:
        def run(doc: Doc) -> Output:
            result = llm.check(doc.source, claim_texts(doc), backend, model)
            return Output(result.verdicts, result.calls)

        return run

    haiku, sonnet = ask(llm.HAIKU), ask(llm.SONNET)

    def haiku_numbers(doc: Doc) -> Output:
        first = haiku(doc)
        return Output(check.number_guard(doc.source, first.verdicts), first.calls)

    def cascade(doc: Doc) -> Output:
        """Sonnet re-checks a summary only when haiku flagged something in it."""
        first = haiku(doc)
        if all(v.supported for v in first.verdicts):
            return first
        second = sonnet(doc)
        return Output(second.verdicts, first.calls + second.calls)

    return {
        "haiku": haiku,
        "sonnet": sonnet,
        "haiku + number rule": haiku_numbers,
        "haiku, then sonnet": cascade,
    }


def run(name: str, system: System, docs: list[Doc], workers: int = 1) -> list[dict]:
    with ThreadPoolExecutor(workers) as pool:
        outputs = list(pool.map(system, docs))
    rows = []
    for doc, output in zip(docs, outputs, strict=True):
        cost = sum(c.cost_usd or 0 for c in output.calls)
        for i, (claim, verdict) in enumerate(zip(doc.claims, output.verdicts, strict=True)):
            quote = verdict.quotes[0] if verdict.quotes else None
            rows.append({
                "system": name,
                "source_id": doc.source_id,
                "response_id": doc.response_id,
                "writer": doc.writer,
                "claim_index": i,
                "claim": claim.text,
                "unsupported": int(claim.unsupported),
                "kinds": "; ".join(claim.kinds),
                "flagged": int(not verdict.supported),
                "score": "" if verdict.score is None else round(verdict.score, 4),
                "quote": quote.text if quote else "",
                "quote_start": quote.start if quote else "",
                "quote_end": quote.end if quote else "",
                "quotes": len(verdict.quotes),
                "note": verdict.note,
                "cost_usd": cost / len(doc.claims),
            })  # fmt: skip
    return rows


def trivial(name: str, docs: list[Doc], flag: Callable[[], bool]) -> list[dict]:
    return [
        {
            "system": name,
            "source_id": doc.source_id,
            "response_id": doc.response_id,
            "writer": doc.writer,
            "claim_index": i,
            "claim": claim.text,
            "unsupported": int(claim.unsupported),
            "kinds": "; ".join(claim.kinds),
            "flagged": int(flag()),
            "cost_usd": 0.0,
        }
        for doc in docs
        for i, claim in enumerate(doc.claims)
    ]


def by_source(rows: list[dict]) -> list[metrics.Counts]:
    """Counts per source, in a fixed order, so two systems can be paired."""
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(row["source_id"], []).append(row)
    return [
        metrics.count([bool(r["unsupported"]) for r in g], [bool(r["flagged"]) for r in g])
        for _, g in sorted(groups.items())
    ]


METRICS: dict[str, metrics.Metric] = {
    "precision": lambda c: c.precision,
    "recall": lambda c: c.recall,
    "f1": lambda c: c.f1,
    "balanced_accuracy": lambda c: c.balanced_accuracy,
    "review_share": lambda c: c.review_share,
}


def summarise_system(name: str, rows: list[dict]) -> dict:
    clusters = by_source(rows)
    counts = metrics.total(clusters)
    out: dict = {"system": name, "claims": counts.n, "unsupported": counts.tp + counts.fn}
    for key, metric in METRICS.items():
        out[key] = metric(counts)
        out[key + "_ci"] = list(metrics.bootstrap_ci(clusters, metric))
    out["tp"], out["fp"], out["fn"], out["tn"] = counts.tp, counts.fp, counts.fn, counts.tn
    cost = sum(r.get("cost_usd", 0) for r in rows)
    out["cost_usd"] = cost
    out["cost_per_100"] = 100 * cost / counts.n
    notes = Counter(r["note"].split(":")[0] for r in rows if r.get("flagged") and r.get("note"))
    out["flag_reasons"] = dict(notes.most_common())
    out["recall_by_kind"] = recall_by_kind(rows)
    return out


def recall_by_kind(rows: list[dict]) -> dict[str, list[int]]:
    """For each RAGTruth label type: [caught, total]."""
    out: dict[str, list[int]] = {}
    for row in rows:
        for kind in filter(None, row["kinds"].split("; ")):
            caught, total = out.get(kind, [0, 0])
            out[kind] = [caught + int(row["flagged"]), total + 1]
    return dict(sorted(out.items()))


def summarise_random(docs: list[Doc], share: float) -> dict:
    """Flag at random at the dev share of unsupported claims. Mean over seeds, no interval."""
    runs = []
    for seed in range(RANDOM_SEEDS):
        draw = random.Random(seed).random
        rows = trivial("random", docs, lambda draw=draw: draw() < share)
        runs.append(metrics.total(by_source(rows)))
    out: dict = {"system": "random", "claims": runs[0].n, "unsupported": runs[0].tp + runs[0].fn}
    for key, metric in METRICS.items():
        out[key] = statistics.fmean(metric(c) for c in runs)
    out["cost_usd"] = out["cost_per_100"] = 0.0
    return out


def compare(a: list[dict], b: list[dict]) -> dict:
    """Paired differences a - b over the same sources."""
    ca, cb = by_source(a), by_source(b)
    out = {"a": a[0]["system"], "b": b[0]["system"]}
    for key in ("f1", "balanced_accuracy", "recall", "precision", "review_share"):
        point, lo, hi = metrics.paired_difference(ca, cb, METRICS[key])
        out[key] = {"difference": point, "ci": [lo, hi]}
    return out


def best(summary: list[dict], names: Sequence[str]) -> str:
    return max((s for s in summary if s["system"] in names), key=lambda s: s["f1"])["system"]


def interval(s: dict, key: str) -> str:
    if key + "_ci" not in s:
        return ""
    lo, hi = s[key + "_ci"]
    return f"{lo:.2f} to {hi:.2f}"


def table(summary: list[dict]) -> str:
    lines = [
        "| System | Precision | Recall | F1 | F1 95% CI | Balanced accuracy | BA 95% CI "
        "| Sent to review | Cost per 100 statements |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for s in summary:
        cost = f"${s['cost_per_100']:.2f}" if s["cost_per_100"] else "0"
        lines.append(
            f"| {s['system']} | {s['precision']:.2f} | {s['recall']:.2f} | {s['f1']:.2f} "
            f"| {interval(s, 'f1')} | {s['balanced_accuracy']:.2f} "
            f"| {interval(s, 'balanced_accuracy')} | {s['review_share']:.0%} | {cost} |"
        )
    return "\n".join(lines)


def write_csv(rows: list[dict], path: Path) -> None:
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def evaluate(docs: list[Doc], tuned: dict, backend: llm.Backend | None, out_dir: Path,
             local: Sequence[str] = LOCAL_SYSTEMS, workers: int = 4) -> dict:  # fmt: skip
    rows: dict[str, list[dict]] = {
        "flag everything": trivial("flag everything", docs, lambda: True),
    }
    for name in local:
        rows[name] = run(name, local_system(name, tuned[name]), docs)
    if backend:
        for name, system in model_systems(backend).items():
            rows[name] = run(name, system, docs, workers)

    summary = [summarise_system("flag nothing", trivial("flag nothing", docs, lambda: False))]
    summary.append(summarise_random(docs, tuned["dev_unsupported_share"]))
    summary += [summarise_system(name, r) for name, r in rows.items()]
    result: dict = {
        "summaries": len(docs),
        "sources": len({d.source_id for d in docs}),
        "claims": sum(len(d.claims) for d in docs),
        "unsupported": sum(c.unsupported for d in docs for c in d.claims),
        "systems": summary,
    }
    if backend:
        best_model = best(summary, MODEL_SYSTEMS)
        best_local = best(summary, local)
        result["best_model_vs_best_local"] = compare(rows[best_model], rows[best_local])
        result["sonnet_vs_haiku"] = compare(rows["sonnet"], rows["haiku"])
        result["number_rule_vs_haiku"] = compare(rows["haiku + number rule"], rows["haiku"])
        result["cascade_vs_sonnet"] = compare(rows["haiku, then sonnet"], rows["sonnet"])
        result["cascade_vs_haiku"] = compare(rows["haiku, then sonnet"], rows["haiku"])
        result["model_cost_usd"] = sum(
            r["cost_usd"] for name in ("haiku", "sonnet") for r in rows[name]
        )
    out_dir.mkdir(parents=True, exist_ok=True)
    write_csv([r for system in rows.values() for r in system], out_dir / "per_item.csv")
    (out_dir / "summary.json").write_text(json.dumps(result, indent=1))
    (out_dir / "table.md").write_text(table(summary) + "\n")
    return result
