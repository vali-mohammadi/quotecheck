import pytest

from quotecheck.text import find_verbatim, numbers, split_sentences, squash, tokens, windows

SOURCE = "The door was  propped open\nwith a pallet.\n\nDana said: “it is usually closed”."


def test_squash_collapses_whitespace_and_keeps_an_index():
    flat, index = squash("  a \n\t b  ")
    assert flat == "a b"
    assert index == [2, 3, 7]


def test_exact_quote_is_found_with_offsets_into_the_source():
    span = find_verbatim(SOURCE, "with a pallet.")
    assert span is not None
    assert SOURCE[span.start : span.end] == span.text == "with a pallet."


@pytest.mark.parametrize(
    "quote",
    [
        "The door was propped open with a pallet.",  # double space and newline in the source
        "  The door   was propped\topen\nwith a pallet.  ",  # messy whitespace in the quote
        "with a pallet. Dana said:",  # across a paragraph break
        "propped open",  # non-breaking space
    ],
)
def test_whitespace_differences_are_ignored(quote):
    span = find_verbatim(SOURCE, quote)
    assert span is not None
    assert squash(SOURCE[span.start : span.end])[0] == squash(quote)[0]
    assert span.text == SOURCE[span.start : span.end]


@pytest.mark.parametrize(
    "quote",
    [
        "the door was propped open",  # case
        "The door was propped open with a pallet",  # fine: prefix, see next test
        "The door was left open with a pallet.",  # one word changed
        "The door was propped open, with a pallet.",  # punctuation added
        "The door was propped open ... usually closed",  # two passages joined
        'Dana said: "it is usually closed".',  # straight quotes for curly ones
        "Thedoor was propped open",  # whitespace removed inside a word boundary
        "The door was propped open with a pallet. It was heavy.",  # runs past the source
    ],
)
def test_anything_else_is_rejected(quote):
    expected_found = quote == "The door was propped open with a pallet"
    assert (find_verbatim(SOURCE, quote) is not None) == expected_found


@pytest.mark.parametrize("quote", ["", "   ", "\n\t"])
def test_empty_quote_is_rejected(quote):
    assert find_verbatim(SOURCE, quote) is None


def test_empty_source():
    assert find_verbatim("", "anything") is None


def test_first_occurrence_wins():
    span = find_verbatim("no. no. no.", "no.")
    assert (span.start, span.end) == (0, 3)


def test_quote_can_be_the_whole_source_or_one_character():
    assert find_verbatim(SOURCE, SOURCE).text == SOURCE
    span = find_verbatim("abc", "c")
    assert (span.start, span.end) == (2, 3)


def test_split_sentences_keeps_offsets():
    text = "Dr. Lee met J. Okoro at 9 a.m. in the U.S. office. It went well!  Was it long?\nNo."
    spans = split_sentences(text)
    assert [s.text for s in spans] == [
        "Dr. Lee met J. Okoro at 9 a.m. in the U.S. office.",
        "It went well!",
        "Was it long?",
        "No.",
    ]
    assert all(text[s.start : s.end] == s.text for s in spans)


def test_split_sentences_closing_quote_and_empty():
    assert [s.text for s in split_sentences('He said "stop." Then he left.')] == [
        'He said "stop."',
        "Then he left.",
    ]
    assert split_sentences("  \n ") == []


def test_windows_join_neighbouring_sentences():
    text = "One. Two. Three."
    sentences = split_sentences(text)
    assert [w.text for w in windows(sentences, text, 2)] == ["One. Two.", "Two. Three."]
    assert [w.text for w in windows(sentences, text, 9)] == [text]


def test_tokens_drop_stop_words_and_stem():
    assert tokens("The inspectors were checking 1,200 doors.") == [
        "inspector",
        "check",
        "1200",
        "door",
    ]


def test_numbers():
    assert numbers("In 2019, 1,200 people paid $3.50.") == {"2019", "1200", "3.50"}
