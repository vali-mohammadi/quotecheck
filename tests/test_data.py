from quotecheck import data
from quotecheck.data import Claim, Doc


def test_a_labelled_span_marks_only_the_sentence_it_touches():
    response = (
        "Here is the summary:\nThe ship sank in 1942 near the coast. "
        "It carried silver coins for the treasury."
    )
    start = response.index("1942")
    labels = [{"start": start, "end": start + 4, "label_type": "Evident Conflict"}]
    claims = data.to_claims(response, labels)
    assert [c.text for c in claims] == [
        "The ship sank in 1942 near the coast.",
        "It carried silver coins for the treasury.",
    ]
    assert [c.unsupported for c in claims] == [True, False]
    assert claims[0].kinds == ("Evident Conflict",)


def test_a_span_over_two_sentences_marks_both():
    response = "The ship sank in winter storms. Nobody on board survived the cold water."
    labels = [{"start": 20, "end": 40, "label_type": "Evident Baseless Info"}]
    assert [c.unsupported for c in data.to_claims(response, labels)] == [True, True]


def test_short_fragments_are_dropped():
    assert data.to_claims("Sure! The ship sank near the coast.", []) == (
        Claim("The ship sank near the coast.", False, ()),
    )


def make_docs(sources: int, per_source: int = 6) -> list[Doc]:
    claim = (Claim("A claim with enough words.", False, ()),)
    return [
        Doc(f"{s}-{r}", str(s), "writer", "source text", claim)
        for s in range(sources)
        for r in range(per_source)
    ]


def test_split_keeps_sources_apart_and_ignores_order():
    docs = make_docs(data.TEST_SOURCES + data.DEV_SOURCES + 20)
    parts = data.split(docs)
    test = {d.source_id for d in parts["test"]}
    dev = {d.source_id for d in parts["dev"]}
    assert len(test) == data.TEST_SOURCES and len(dev) == data.DEV_SOURCES
    assert not test & dev
    assert len(parts["test"]) == data.TEST_SOURCES * data.RESPONSES_PER_SOURCE
    again = data.split(list(reversed(docs)))
    assert [d.response_id for d in again["test"]] == [d.response_id for d in parts["test"]]
