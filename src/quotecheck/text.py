"""Text helpers: the verbatim-quote rule, a sentence splitter with offsets, and tokens."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Span:
    """A piece of the source: `source[start:end]`, with the text as it appears there."""

    text: str
    start: int
    end: int


def squash(text: str) -> tuple[str, list[int]]:
    """Collapse every run of whitespace to one space and trim the ends.

    Also returns, for each character of the result, its index in `text`.
    """
    chars: list[str] = []
    index: list[int] = []
    pending: int | None = None
    for i, ch in enumerate(text):
        if ch.isspace():
            if chars and pending is None:
                pending = i
            continue
        if pending is not None:
            chars.append(" ")
            index.append(pending)
            pending = None
        chars.append(ch)
        index.append(i)
    return "".join(chars), index


def find_verbatim(source: str, quote: str) -> Span | None:
    """Find `quote` in `source`, ignoring only differences in whitespace.

    This is the rule the whole tool rests on. Case, punctuation and spelling must match. The
    returned offsets point into the original `source`, so `source[start:end]` is the quote as
    it stands there. Returns None when the quote is empty or is not in the source.
    """
    wanted, _ = squash(quote)
    if not wanted:
        return None
    flat, index = squash(source)
    at = flat.find(wanted)
    if at < 0:
        return None
    start = index[at]
    end = index[at + len(wanted) - 1] + 1
    return Span(source[start:end], start, end)


_ABBREVIATIONS = frozenset(
    "mr mrs ms dr prof sr jr st vs etc inc ltd co corp gen gov sen rep col lt sgt capt no "
    "jan feb mar apr jun jul aug sep sept oct nov dec u.s u.k e.g i.e a.m p.m".split()
)
_BREAK = re.compile(r"([.!?]+[\"'”’)\]]*)\s+|\n+")
_LAST_WORD = re.compile(r"([A-Za-z][A-Za-z.]*)\.$")


def split_sentences(text: str) -> list[Span]:
    """Split into sentences and keep each one's offsets. Simple rules, no model."""
    spans: list[Span] = []
    start = 0

    def close(end: int) -> None:
        piece = text[start:end]
        stripped = piece.strip()
        if stripped:
            lead = len(piece) - len(piece.lstrip())
            begin = start + lead
            spans.append(Span(stripped, begin, begin + len(stripped)))

    for match in _BREAK.finditer(text):
        mark = match.group(1)
        if mark and mark.startswith(".") and len(mark.rstrip("\"'”’)]")) == 1:
            word = _LAST_WORD.search(text[start : match.start() + 1])
            if word:
                w = word.group(1).lower()
                if w in _ABBREVIATIONS or len(w) == 1:
                    continue
            following = text[match.end() : match.end() + 1]
            if following.islower():
                continue
        end = match.start() + len(mark) if mark else match.start()
        close(end)
        start = match.end()
    close(len(text))
    return spans


def windows(sentences: list[Span], source: str, size: int) -> list[Span]:
    """Every run of `size` consecutive sentences, as one span of the source."""
    if not sentences:
        return []
    size = max(1, min(size, len(sentences)))
    out = []
    for i in range(len(sentences) - size + 1):
        start, end = sentences[i].start, sentences[i + size - 1].end
        out.append(Span(source[start:end], start, end))
    return out


_WORD = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)*")
_STOP = frozenset(
    "a an the and or but of to in on at by for with from as is are was were be been being it its "
    "this that these those he she they them his her their we you i has have had do does did will "
    "would can could should may might not no so than then there which who whom what when where "
    "also said says say".split()
)


def stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def tokens(text: str) -> list[str]:
    """Lower-case content words, lightly stemmed. Numbers keep their digits ("1,200" -> "1200")."""
    out = []
    for raw in _WORD.findall(text.lower()):
        word = raw.replace(",", "") if raw[0].isdigit() else raw
        if word not in _STOP:
            out.append(stem(word))
    return out


_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def numbers(text: str) -> set[str]:
    """Numbers written with digits, without thousands separators."""
    return {n.replace(",", "") for n in _NUMBER.findall(text)}
