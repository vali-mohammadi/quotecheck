import json
from pathlib import Path

from quotecheck import check, evaluate, llm
from quotecheck.data import Claim, Doc

SOURCE = "The bay has four fire extinguishers. One exit sign was not lit."


def doc(response_id: str, source_id: str, *claims: tuple[str, bool]) -> Doc:
    kinds = ("Evident Conflict",)
    made = tuple(Claim(text, bad, kinds if bad else ()) for text, bad in claims)
    return Doc(response_id, source_id, "writer", SOURCE, made)


DOCS = [
    doc("r1", "s1", ("The bay has four fire extinguishers.", False), ("The roof leaks.", True)),
    doc("r2", "s2", ("One exit sign was not lit.", False)),
]


class Scripted:
    """Haiku quotes the first claim only. Sonnet quotes nothing."""

    def __init__(self):
        self.models = []

    def complete(self, system, user, model):
        self.models.append(model)
        n = user.split("STATEMENTS:\n")[1].count("\n") + 1
        first = user.split("STATEMENTS:\n1. ")[1].split("\n")[0]
        results = [{"id": i, "quotes": []} for i in range(1, n + 1)]
        if model == llm.HAIKU:
            results[0]["quotes"] = [first]
        return llm.Completion(json.dumps({"results": results}), model, 100, 20, 0.01, 0.1)


def test_model_systems_and_cascade_costs():
    backend = Scripted()
    systems = evaluate.model_systems(backend)
    haiku = evaluate.run("haiku", systems["haiku"], DOCS)
    assert [r["flagged"] for r in haiku] == [0, 1, 0]
    assert haiku[0]["quote"] == "The bay has four fire extinguishers."
    assert (haiku[0]["quote_start"], haiku[0]["quote_end"]) == (0, 36)
    backend.models.clear()
    cascade = evaluate.run("haiku, then sonnet", systems["haiku, then sonnet"], DOCS)
    # sonnet is called for r1 only, because haiku flagged nothing in r2
    assert sorted(backend.models) == sorted([llm.HAIKU, llm.HAIKU, llm.SONNET])
    assert [r["flagged"] for r in cascade] == [1, 1, 0]
    assert sum(r["cost_usd"] for r in cascade) == 0.03


def test_summary_counts_and_recall_by_kind():
    rows = evaluate.run("haiku", evaluate.model_systems(Scripted())["haiku"], DOCS)
    s = evaluate.summarise_system("haiku", rows)
    assert (s["tp"], s["fp"], s["fn"], s["tn"]) == (1, 0, 0, 2)
    assert s["f1"] == 1 and s["review_share"] == 1 / 3
    assert s["cost_per_100"] == 100 * 0.02 / 3
    assert s["recall_by_kind"] == {"Evident Conflict": [1, 1]}


def test_local_system_and_trivial_rows():
    system = evaluate.local_system("lexical", {"window": 1, "threshold": 0.5})
    rows = evaluate.run("lexical", system, DOCS)
    assert [r["flagged"] for r in rows] == [0, 1, 0]
    everything = evaluate.trivial("flag everything", DOCS, lambda: True)
    assert evaluate.summarise_system("x", everything)["recall"] == 1


def test_evaluate_writes_results(tmp_path):
    tuned = {"dev_unsupported_share": 0.3, "lexical": {"window": 1, "threshold": 0.5}}
    result = evaluate.evaluate(DOCS, tuned, Scripted(), tmp_path, local=("lexical",), workers=1)
    names = [s["system"] for s in result["systems"]]
    assert names[:4] == ["flag nothing", "random", "flag everything", "lexical"]
    assert set(evaluate.MODEL_SYSTEMS) <= set(names)
    assert result["best_model_vs_best_local"]["b"] == "lexical"
    assert (tmp_path / "per_item.csv").read_text().count("\n") == 1 + 3 * 6
    assert json.loads((tmp_path / "summary.json").read_text())["claims"] == 3
    assert (tmp_path / "table.md").read_text().startswith("| System |")


def test_defaults_match_the_tuned_file():
    path = Path(__file__).parent.parent / evaluate.TUNED_PATH
    tuned = json.loads(path.read_text())
    for name, settings in check.DEFAULTS.items():
        assert settings == {k: tuned[name][k] for k in ("window", "threshold")}
