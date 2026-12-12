import json

import pytest

from quotecheck import llm

SOURCE = "The bay has four fire extinguishers.\nOne exit sign was not lit."
CLAIMS = ["There are four extinguishers.", "An exit sign was dark.", "The roof leaks."]


class Fake:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.seen = []

    def complete(self, system, user, model):
        self.seen.append((system, user, model))
        return llm.Completion(self.replies.pop(0), model, 10, 5, 0.001, 0.1)


def reply(*entries):
    return json.dumps({"results": [{"id": i, **e} for i, e in enumerate(entries, 1)]})


def test_prompt_numbers_the_claims_and_carries_the_source():
    prompt = llm.build_prompt(SOURCE, ["first\nclaim", "second"])
    assert SOURCE in prompt
    assert prompt.endswith("STATEMENTS:\n1. first claim\n2. second")


def test_verbatim_quotes_pass_and_the_rest_is_flagged():
    fake = Fake(
        reply(
            {"quotes": ["The bay has four fire extinguishers."]},
            {"quotes": ["One exit sign was dark."]},  # reworded by the model
            {"quotes": [], "problem": "no roof in the source"},
        )
    )
    result = llm.check(SOURCE, CLAIMS, fake, "m")
    assert [v.supported for v in result.verdicts] == [True, False, False]
    assert result.verdicts[0].quotes[0].start == 0
    assert result.verdicts[1].note == "the model's quote is not in the source"
    assert "no roof in the source" in result.verdicts[2].note
    assert len(result.calls) == 1 and len(fake.seen) == 1


def test_quote_with_line_break_differences_still_counts():
    fake = Fake(reply({"quotes": ["four fire extinguishers. One exit sign"]}))
    assert llm.check(SOURCE, CLAIMS[:1], fake, "m").verdicts[0].supported


def test_unreadable_reply_flags_everything():
    result = llm.check(SOURCE, CLAIMS, Fake("All three look fine to me."), "m")
    assert [v.supported for v in result.verdicts] == [False, False, False]
    result = llm.check(SOURCE, CLAIMS, Fake('{"results": [{"id": 1, '), "m")
    assert not any(v.supported for v in result.verdicts)


def test_missing_entry_is_flagged():
    fake = Fake(reply({"quotes": ["The bay has four fire extinguishers."]}))
    verdicts = llm.check(SOURCE, CLAIMS, fake, "m").verdicts
    assert [v.supported for v in verdicts] == [True, False, False]
    assert verdicts[1].note == "the model gave no answer for this claim"


def test_parse_reply_tolerates_fences_and_odd_entries():
    text = (
        '```json\n{"results": [{"id": 1, "quotes": "a single string"}, {"id": 9, "quotes": ["x"]}, '
        '{"id": true, "quotes": ["x"]}, "junk", {"id": 2, "quotes": null}, '
        '{"id": 1, "quotes": ["a later duplicate"]}]}\n```'
    )
    assert llm.parse_reply(text, 2) == {1: (["a single string"], ""), 2: ([], "")}


def test_parse_reply_without_json():
    with pytest.raises(ValueError):
        llm.parse_reply("no json here", 2)


def test_no_claims_no_call():
    fake = Fake()
    assert llm.check(SOURCE, [], fake, "m").verdicts == []
    assert fake.seen == []


def test_cache_replays_without_a_backend(tmp_path):
    fake = Fake(reply({"quotes": ["One exit sign was not lit."]}))
    first = llm.check(SOURCE, CLAIMS[1:2], llm.Cached(fake, tmp_path), "m")
    again = llm.check(SOURCE, CLAIMS[1:2], llm.Cached(llm.Replay(), tmp_path), "m")
    assert first.verdicts == again.verdicts and again.calls[0].cost_usd == 0.001
    with pytest.raises(LookupError):
        llm.check(SOURCE, CLAIMS, llm.Cached(llm.Replay(), tmp_path), "m")


def test_a_corrected_second_answer_wins():
    text = (
        '{"results": [{"id": 1, "quotes": ["first try"]}]}\n\nCorrection:\n'
        '{"results": [{"id": 1, "quotes": ["second try"]}]}'
    )
    assert llm.parse_reply(text, 1) == {1: (["second try"], "")}


def test_broken_json_before_a_good_answer_is_skipped():
    text = 'Draft {"results": [{"id": 1, oops}]} final {"results": [{"id": 1, "quotes": []}]}'
    assert llm.parse_reply(text, 1) == {1: ([], "")}
