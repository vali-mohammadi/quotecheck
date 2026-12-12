"""Command line: check, demo, fetch, tune, eval."""

from __future__ import annotations

import argparse
import json
import sys
import textwrap
from importlib import resources
from pathlib import Path

from . import check as checkers
from . import llm
from .check import Verdict

MODELS = {"haiku": llm.HAIKU, "sonnet": llm.SONNET}
METHODS = ("lexical", "embedding", "nli", "haiku", "sonnet")
WIDTH = 96


def read_claims(path: Path) -> list[str]:
    """One claim per line. Empty lines are skipped."""
    return [line.strip() for line in path.read_text().splitlines() if line.strip()]


def run_method(method: str, source: str, claims: list[str], backend: llm.Backend) -> list[Verdict]:
    if method in MODELS:
        return llm.check(source, claims, backend, MODELS[method]).verdicts
    settings = checkers.DEFAULTS[method]
    scorer = {
        "lexical": checkers.Lexical,
        "embedding": checkers.Embedding,
        "nli": checkers.NLI,
    }[method](settings["window"])
    return checkers.by_threshold(scorer, source, claims, settings["threshold"])


def wrap(text: str, indent: str) -> str:
    flat = " ".join(text.split())
    return textwrap.fill(flat, WIDTH, initial_indent=indent, subsequent_indent=" " * len(indent))


def render(verdicts: list[Verdict]) -> str:
    """A plain table: number, verdict, the statement, and under it the quote with its place."""
    rule = "-" * WIDTH
    lines = [rule, f"{'#':<3} {'VERDICT':<14} STATEMENT, AND THE QUOTE THAT SUPPORTS IT", rule]
    for i, v in enumerate(verdicts, 1):
        label = "supported" if v.supported else "NOT SUPPORTED"
        lines.append(wrap(v.claim, f"{i:<3} {label:<14} "))
        for q in v.quotes:
            lines.append(wrap(f'"{q.text}"', " " * 19 + f"source[{q.start}:{q.end}]  "))
        if not v.supported:
            lines.append(wrap(v.note, " " * 19 + "needs a person: "))
        lines.append(rule)
    good = sum(v.supported for v in verdicts)
    lines.append(
        f"{good} of {len(verdicts)} supported with a quote. "
        f"{len(verdicts) - good} sent to a person for review."
    )
    return "\n".join(lines)


def as_json(verdicts: list[Verdict]) -> str:
    return json.dumps(
        [
            {
                "claim": v.claim,
                "verdict": "supported" if v.supported else "not supported",
                "quotes": [{"text": q.text, "start": q.start, "end": q.end} for q in v.quotes],
                "note": v.note,
            }
            for v in verdicts
        ],
        indent=1,
    )


def cmd_check(args: argparse.Namespace) -> int:
    source = args.source.read_text()
    claims = read_claims(args.claims)
    backend = llm.Cached(llm.default_backend(), args.cache)
    verdicts = run_method(args.method, source, claims, backend)
    print(as_json(verdicts) if args.json else render(verdicts))
    return 0 if all(v.supported for v in verdicts) else 1


def cmd_demo(args: argparse.Namespace) -> int:
    folder = resources.files("quotecheck") / "demo_data"
    source = (folder / "inspection_note.txt").read_text()
    claims = read_claims(Path(str(folder / "claims.txt")))
    print("A made-up inspection note (the place and the people do not exist):\n")
    for paragraph in source.strip().split("\n\n"):
        print(textwrap.fill(paragraph, WIDTH, initial_indent="  ", subsequent_indent="  ") + "\n")
    print("Six statements from an AI-written summary of that note, checked one by one.")
    lexical = run_method("lexical", source, claims, llm.Replay())
    if args.method == "lexical":
        print("Method: word overlap, no model.\n")
        print(render(lexical))
        return 0
    backend = llm.Cached(llm.Replay(), Path(str(folder / "cache")))
    try:
        verdicts = run_method(args.method, source, claims, backend)
    except LookupError:
        print("No stored model reply found. Falling back to word overlap.\n")
        print(render(lexical))
        return 0
    print(f"Method: {MODELS[args.method]} (stored reply, no key needed), then the verbatim rule.\n")
    print(render(verdicts))
    slipped = [
        str(i)
        for i, (a, b) in enumerate(zip(lexical, verdicts, strict=True), 1)
        if a.supported and not b.supported
    ]
    if slipped:
        print(
            "\nFor comparison: the word-overlap baseline would have passed statement"
            f"{'s' if len(slipped) > 1 else ''} {', '.join(slipped)}."
        )
    return 0


def cmd_fetch(args: argparse.Namespace) -> int:
    from . import data

    data.fetch()
    docs = data.load()
    for name, part in data.split(docs).items():
        claims = [c for d in part for c in d.claims]
        print(
            f"{name}: {len({d.source_id for d in part})} sources, {len(part)} summaries, "
            f"{len(claims)} claims, {sum(c.unsupported for c in claims)} unsupported"
        )
    return 0


def cmd_tune(args: argparse.Namespace) -> int:
    from . import data, evaluate

    dev = data.split(data.load())["dev"]
    tuned = evaluate.tune(dev)
    evaluate.TUNED_PATH.parent.mkdir(parents=True, exist_ok=True)
    evaluate.TUNED_PATH.write_text(json.dumps(tuned, indent=1) + "\n")
    print(json.dumps(tuned, indent=1))
    return 0


def cmd_eval(args: argparse.Namespace) -> int:
    from . import data, evaluate

    docs = data.split(data.load())[args.split]
    if args.limit:
        keep = sorted({d.source_id for d in docs}, key=data.digest)[: args.limit]
        docs = [d for d in docs if d.source_id in keep]
    tuned = json.loads(evaluate.TUNED_PATH.read_text())
    backend = None
    if not args.no_models:
        backend = llm.Cached(llm.default_backend() if args.live else llm.Replay(), args.cache)
    out_dir = args.out or Path("results") / args.split
    result = evaluate.evaluate(docs, tuned, backend, out_dir, workers=args.workers)
    print(f"{result['claims']} claims, {result['unsupported']} unsupported\n")
    print(evaluate.table(result["systems"]))
    if "model_cost_usd" in result:
        print(f"\nmodel cost of this run: ${result['model_cost_usd']:.2f}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="quotecheck", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check", help="check claims against a source text")
    p.add_argument("--source", type=Path, required=True, help="text file with the source")
    p.add_argument("--claims", type=Path, required=True, help="text file, one claim per line")
    p.add_argument("--method", choices=METHODS, default="haiku")
    p.add_argument("--cache", type=Path, default=llm.CACHE_DIR)
    p.add_argument("--json", action="store_true", help="print JSON instead of a table")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("demo", help="run on a bundled made-up inspection note, no key needed")
    p.add_argument("--method", choices=("haiku", "sonnet", "lexical"), default="sonnet")
    p.set_defaults(func=cmd_demo)

    p = sub.add_parser("fetch", help="download RAGTruth and print the split sizes")
    p.set_defaults(func=cmd_fetch)

    p = sub.add_parser("tune", help="pick thresholds for the local methods on the dev split")
    p.set_defaults(func=cmd_tune)

    p = sub.add_parser("eval", help="score every system on a split")
    p.add_argument("--split", choices=("dev", "test"), default="test")
    p.add_argument("--live", action="store_true", help="call the model on a cache miss")
    p.add_argument("--no-models", action="store_true", help="local methods only")
    p.add_argument("--limit", type=int, help="only the first N sources of the split")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--cache", type=Path, default=llm.CACHE_DIR)
    p.add_argument("--out", type=Path)
    p.set_defaults(func=cmd_eval)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
