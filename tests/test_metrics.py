import pytest

from quotecheck import metrics
from quotecheck.metrics import Counts


def test_count_and_scores():
    c = metrics.count([True, True, False, False, False], [True, False, True, False, False])
    assert c == Counts(tp=1, fp=1, fn=1, tn=2)
    assert c.precision == 0.5 and c.recall == 0.5 and c.f1 == 0.5
    assert c.specificity == pytest.approx(2 / 3)
    assert c.balanced_accuracy == pytest.approx((0.5 + 2 / 3) / 2)
    assert c.review_share == pytest.approx(0.4)


def test_flag_nothing_and_flag_everything():
    truth = [True, False, False, False]
    nothing = metrics.count(truth, [False] * 4)
    everything = metrics.count(truth, [True] * 4)
    assert nothing.f1 == 0 and nothing.balanced_accuracy == 0.5 and nothing.review_share == 0
    assert everything.recall == 1 and everything.precision == 0.25
    assert everything.balanced_accuracy == 0.5 and everything.review_share == 1


def test_empty_counts_do_not_divide_by_zero():
    c = Counts()
    assert (c.precision, c.recall, c.f1, c.review_share) == (0, 0, 0, 0)


def test_bootstrap_interval_contains_the_point_estimate():
    clusters = [Counts(1, 0, 0, 3), Counts(0, 1, 1, 2), Counts(2, 1, 0, 4), Counts(0, 0, 1, 5)] * 5
    lo, hi = metrics.bootstrap_ci(clusters, lambda c: c.f1, resamples=500)
    assert lo <= metrics.total(clusters).f1 <= hi
    assert metrics.bootstrap_ci(clusters, lambda c: c.f1, 500) == (lo, hi)  # seeded


def test_paired_difference():
    a = [Counts(1, 0, 0, 3), Counts(1, 0, 0, 3), Counts(0, 0, 1, 3)] * 4
    b = [Counts(0, 1, 1, 2), Counts(1, 1, 0, 2), Counts(0, 0, 1, 3)] * 4
    same = metrics.paired_difference(a, a, lambda c: c.f1, resamples=200)
    assert same == (0, 0, 0)
    point, lo, hi = metrics.paired_difference(a, b, lambda c: c.f1, resamples=500)
    assert point > 0 and lo <= point <= hi
    with pytest.raises(ValueError):
        metrics.paired_difference(a, b[:-1], lambda c: c.f1)
