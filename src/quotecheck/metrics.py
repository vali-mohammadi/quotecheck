"""Scores for the task "catch the unsupported statements", with bootstrap intervals by source."""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Counts:
    """Positive means: the statement is unsupported, and the checker flagged it."""

    tp: int = 0
    fp: int = 0
    fn: int = 0
    tn: int = 0

    def __add__(self, other: Counts) -> Counts:
        return Counts(
            self.tp + other.tp, self.fp + other.fp, self.fn + other.fn, self.tn + other.tn
        )

    @property
    def n(self) -> int:
        return self.tp + self.fp + self.fn + self.tn

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0

    @property
    def specificity(self) -> float:
        return self.tn / (self.tn + self.fp) if self.tn + self.fp else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0

    @property
    def balanced_accuracy(self) -> float:
        return (self.recall + self.specificity) / 2

    @property
    def review_share(self) -> float:
        """Share of all statements that the checker sends to a person."""
        return (self.tp + self.fp) / self.n if self.n else 0.0


def count(unsupported: Sequence[bool], flagged: Sequence[bool]) -> Counts:
    tp = fp = fn = tn = 0
    for truth, flag in zip(unsupported, flagged, strict=True):
        if truth and flag:
            tp += 1
        elif flag:
            fp += 1
        elif truth:
            fn += 1
        else:
            tn += 1
    return Counts(tp, fp, fn, tn)


def total(parts: Sequence[Counts]) -> Counts:
    out = Counts()
    for part in parts:
        out = out + part
    return out


Metric = Callable[[Counts], float]


def bootstrap_ci(clusters: Sequence[Counts], metric: Metric, resamples: int = 2000,
                 seed: int = 0) -> tuple[float, float]:  # fmt: skip
    """95% interval. Whole sources are resampled, since claims about one source are not
    independent."""
    rng = random.Random(seed)
    n = len(clusters)
    values = sorted(metric(total(rng.choices(clusters, k=n))) for _ in range(resamples))
    return values[int(0.025 * resamples)], values[int(0.975 * resamples) - 1]


def paired_difference(
    a: Sequence[Counts], b: Sequence[Counts], metric: Metric, resamples: int = 2000, seed: int = 0
) -> tuple[float, float, float]:
    """metric(a) - metric(b) on the same sources, with a 95% bootstrap interval."""
    if len(a) != len(b):
        raise ValueError("the two systems must be scored on the same sources")
    rng = random.Random(seed)
    n = len(a)
    diffs = []
    for _ in range(resamples):
        picks = rng.choices(range(n), k=n)
        diffs.append(metric(total([a[i] for i in picks])) - metric(total([b[i] for i in picks])))
    diffs.sort()
    point = metric(total(a)) - metric(total(b))
    return point, diffs[int(0.025 * resamples)], diffs[int(0.975 * resamples) - 1]
