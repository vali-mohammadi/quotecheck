"""Checkers. Each one takes a source and a list of claims and returns one verdict per claim."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Protocol

from .text import Span, find_verbatim, numbers, split_sentences, tokens, windows

# Picked on the dev split by `quotecheck tune` (see results/tuned.json). A test keeps them in sync.
DEFAULTS = {
    "lexical": {"window": 2, "threshold": 0.28},
    "embedding": {"window": 2, "threshold": 0.6},
    "nli": {"window": 2, "threshold": 0.04},
}


@dataclass
class Verdict:
    claim: str
    supported: bool
    quotes: list[Span] = field(default_factory=list)
    score: float | None = None
    note: str = ""


class Scorer(Protocol):
    """A local method: for each claim, the best passage of the source and a support score."""

    window: int

    def score(self, source: str, claims: Sequence[str]) -> list[tuple[float, Span | None]]: ...


def passages(source: str, window: int) -> list[Span]:
    return windows(split_sentences(source), source, window)


class Lexical:
    """Share of the claim's words found in the best passage, rare words counting more."""

    def __init__(self, window: int = 1) -> None:
        self.window = window

    def score(self, source: str, claims: Sequence[str]) -> list[tuple[float, Span | None]]:
        spans = passages(source, self.window)
        bags = [set(tokens(s.text)) for s in spans]
        df = Counter(t for bag in bags for t in bag)
        n = len(spans)

        def idf(token: str) -> float:
            return math.log((n + 1) / (df[token] + 0.5))

        out: list[tuple[float, Span | None]] = []
        for claim in claims:
            words = set(tokens(claim))
            total = sum(idf(t) for t in words)
            if not spans or total <= 0:
                out.append((0.0, None))
                continue
            scores = [sum(idf(t) for t in words & bag) / total for bag in bags]
            best = max(range(n), key=scores.__getitem__)
            out.append((scores[best], spans[best]))
        return out


class Embedding:
    """Cosine similarity between the claim and the closest passage (all-MiniLM-L6-v2)."""

    def __init__(self, window: int = 1, model: str = "sentence-transformers/all-MiniLM-L6-v2"):
        from sentence_transformers import SentenceTransformer

        self.window = window
        self.model = SentenceTransformer(model)

    def score(self, source: str, claims: Sequence[str]) -> list[tuple[float, Span | None]]:
        spans = passages(source, self.window)
        if not spans or not claims:
            return [(0.0, None) for _ in claims]
        sims = self.similarities(spans, claims)
        best = sims.argmax(axis=1)
        return [(float(sims[i, j]), spans[j]) for i, j in enumerate(best)]

    def similarities(self, spans: Sequence[Span], claims: Sequence[str]):
        """Cosine similarity, one row per claim and one column per passage."""
        vectors = self.model.encode(
            [s.text for s in spans] + list(claims), normalize_embeddings=True, batch_size=64
        )
        return vectors[len(spans) :] @ vectors[: len(spans)].T


class NLI:
    """Probability that a passage entails the claim, from a small cross-encoder.

    Only the `top_k` passages closest to the claim by embedding are sent to the cross-encoder.
    """

    def __init__(
        self, window: int = 1, model: str = "cross-encoder/nli-deberta-v3-small", top_k: int = 5
    ):
        from sentence_transformers import CrossEncoder

        self.window = window
        self.top_k = top_k
        self.retriever = Embedding(window)
        self.model = CrossEncoder(model)
        labels = {v.lower(): k for k, v in self.model.model.config.id2label.items()}
        self.entailment = int(labels["entailment"])

    def score(self, source: str, claims: Sequence[str]) -> list[tuple[float, Span | None]]:
        import numpy as np

        spans = passages(source, self.window)
        if not spans or not claims:
            return [(0.0, None) for _ in claims]
        sims = self.retriever.similarities(spans, claims)
        k = min(self.top_k, len(spans))
        nearest = np.argsort(-sims, axis=1)[:, :k]
        pairs = [
            (spans[j].text, claim) for claim, row in zip(claims, nearest, strict=True) for j in row
        ]
        logits = np.asarray(self.model.predict(pairs, batch_size=32, show_progress_bar=False))
        logits = logits - logits.max(axis=1, keepdims=True)
        probs = np.exp(logits) / np.exp(logits).sum(axis=1, keepdims=True)
        entail = probs[:, self.entailment].reshape(len(claims), k)
        best = entail.argmax(axis=1)
        return [(float(entail[i, b]), spans[nearest[i, b]]) for i, b in enumerate(best)]


def by_threshold(scorer: Scorer, source: str, claims: Sequence[str],
                 threshold: float) -> list[Verdict]:  # fmt: skip
    """Turn scores into verdicts. The quote is a passage of the source, so it is verbatim."""
    verdicts = []
    for claim, (score, span) in zip(claims, scorer.score(source, claims), strict=True):
        ok = span is not None and score >= threshold
        note = "" if ok else "no passage scored above the threshold"
        verdicts.append(Verdict(claim, ok, [span] if ok and span else [], score, note))
    return verdicts


NO_QUOTE = "no supporting quote"
NOT_VERBATIM = "the model's quote is not in the source"


def apply_verbatim_rule(
    source: str, claim: str, quotes: Sequence[str], problem: str = ""
) -> Verdict:
    """Accept a model's answer only when every quote it gave is in the source word for word."""
    if not quotes:
        return Verdict(claim, False, note=f"{NO_QUOTE}: {problem}" if problem else NO_QUOTE)
    found = []
    for quote in quotes:
        span = find_verbatim(source, quote) if isinstance(quote, str) else None
        if span is None:
            return Verdict(claim, False, note=NOT_VERBATIM)
        found.append(span)
    return Verdict(claim, True, found)


def number_guard(source: str, verdicts: Sequence[Verdict]) -> list[Verdict]:
    """Extra rule: a supported claim is flagged when it has a number the source never writes."""
    known = numbers(source)
    out = []
    for v in verdicts:
        missing = sorted(numbers(v.claim) - known)
        if v.supported and missing:
            note = "number not in the source: " + ", ".join(missing)
            out.append(Verdict(v.claim, False, [], v.score, note))
        else:
            out.append(v)
    return out
