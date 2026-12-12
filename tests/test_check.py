from quotecheck import check
from quotecheck.check import Verdict, apply_verbatim_rule, by_threshold, number_guard

SOURCE = (
    "The bay has four fire extinguishers. One exit sign was not lit. "
    "The last drill was on 12 November."
)


def test_verbatim_quote_is_accepted_with_offsets():
    v = apply_verbatim_rule(SOURCE, "claim", ["One exit sign was not lit."])
    assert v.supported
    assert SOURCE[v.quotes[0].start : v.quotes[0].end] == "One exit sign was not lit."


def test_paraphrased_quote_is_rejected():
    v = apply_verbatim_rule(SOURCE, "claim", ["One exit sign was unlit."])
    assert not v.supported and v.quotes == []
    assert v.note == check.NOT_VERBATIM


def test_one_invented_quote_spoils_the_claim():
    v = apply_verbatim_rule(SOURCE, "claim", ["The bay has four fire extinguishers.", "All work."])
    assert not v.supported and v.quotes == []


def test_several_real_quotes_are_all_returned():
    v = apply_verbatim_rule(SOURCE, "claim", ["four fire extinguishers", "12 November"])
    assert v.supported and [q.text for q in v.quotes] == ["four fire extinguishers", "12 November"]


def test_no_quote_means_not_supported_and_keeps_the_reason():
    assert not apply_verbatim_rule(SOURCE, "claim", []).supported
    v = apply_verbatim_rule(SOURCE, "claim", [], "no date in the source")
    assert v.note == "no supporting quote: no date in the source"


def test_a_quote_that_is_not_text_is_rejected():
    assert not apply_verbatim_rule(SOURCE, "claim", [{"text": "The bay"}]).supported
    assert not apply_verbatim_rule(SOURCE, "claim", ["   "]).supported


def test_lexical_finds_the_matching_sentence():
    scores = check.Lexical().score(SOURCE, ["The exit sign was not lit.", "Lunch was served."])
    (high, span), (low, _) = scores
    assert span.text == "One exit sign was not lit."
    assert high > 0.9 and low == 0.0


def test_lexical_handles_empty_input():
    assert check.Lexical().score("", ["a claim here"]) == [(0.0, None)]
    assert check.Lexical().score(SOURCE, ["the of and"]) == [(0.0, None)]


def test_by_threshold_quote_is_a_passage_of_the_source():
    good, bad = by_threshold(
        check.Lexical(), SOURCE, ["The exit sign was not lit.", "Lunch was served."], 0.5
    )
    assert (
        good.supported and SOURCE[good.quotes[0].start : good.quotes[0].end] == good.quotes[0].text
    )
    assert not bad.supported and bad.quotes == []


def test_number_guard_flags_numbers_the_source_never_writes():
    verdicts = [
        Verdict("The last drill was on 12 November.", True),
        Verdict("The last drill was on 21 November.", True),
        Verdict("There were 7 signs.", False, note="kept"),
    ]
    out = number_guard(SOURCE, verdicts)
    assert [v.supported for v in out] == [True, False, False]
    assert "21" in out[1].note and out[2].note == "kept"
