"""backend.core.readiness: pure exam-pass-probability model (issue #10,
design §6). No DB, no clock — the formula is pinned down here and TDD'd
before the dashboard aggregation that feeds it real coverage/accuracy.

Model (see backend/core/readiness.py docstring for the authoritative version):
    p = coverage * recent_accuracy + (1 - coverage) * 0.25
    readiness = P(X >= 17) for X ~ Binomial(33, p)
"""

from fractions import Fraction

import pytest

from backend.core.readiness import (
    BLIND_GUESS_BASELINE,
    EXAM_PASS_MARK,
    EXAM_TOTAL,
    compute_p,
    compute_readiness,
    probability_of_at_least,
)

# --- compute_p -----------------------------------------------------------------


def test_p_at_zero_coverage_is_blind_guess_baseline_regardless_of_accuracy():
    assert compute_p(coverage=0.0, recent_accuracy=0.0) == BLIND_GUESS_BASELINE
    assert compute_p(coverage=0.0, recent_accuracy=0.9) == BLIND_GUESS_BASELINE


def test_p_at_full_coverage_equals_recent_accuracy():
    assert compute_p(coverage=1.0, recent_accuracy=0.73) == pytest.approx(0.73)


def test_p_blends_coverage_and_baseline():
    # half covered, perfect recent accuracy: 0.5*1.0 + 0.5*0.25 = 0.625
    assert compute_p(coverage=0.5, recent_accuracy=1.0) == pytest.approx(0.625)


# --- probability_of_at_least (exact closed-form binomial survival) -------------


def _reference_probability_of_at_least(n: int, k: int, p: float) -> float:
    """Independent re-implementation (DP over the pmf table) used only to
    cross-check `probability_of_at_least`, so the test isn't tautological
    against the implementation it's verifying.
    """
    fp = Fraction(p).limit_denominator(10**9)
    # pmf[j] = P(exactly j successes so far), built by convolving n Bernoulli(fp) trials
    pmf = [Fraction(1)]
    for _ in range(n):
        new_pmf = [Fraction(0)] * (len(pmf) + 1)
        for j, mass in enumerate(pmf):
            new_pmf[j] += mass * (1 - fp)
            new_pmf[j + 1] += mass * fp
        pmf = new_pmf
    return float(sum(pmf[k:]))


@pytest.mark.parametrize("p", [0.0, 0.1, 0.25, 0.5, 0.73, 0.9, 1.0])
def test_probability_of_at_least_matches_independent_reference(p):
    got = probability_of_at_least(EXAM_TOTAL, EXAM_PASS_MARK, p)
    expected = _reference_probability_of_at_least(EXAM_TOTAL, EXAM_PASS_MARK, p)
    assert got == pytest.approx(expected, abs=1e-9)


def test_probability_of_at_least_zero_trials_needed_is_certain():
    assert probability_of_at_least(10, 0, 0.3) == pytest.approx(1.0)


def test_probability_of_at_least_more_than_n_successes_is_impossible():
    assert probability_of_at_least(10, 11, 0.9) == pytest.approx(0.0)


# --- compute_readiness (the full pipeline) --------------------------------------


def test_no_activity_readiness_is_near_zero():
    # coverage=0, recent_accuracy=0.0 (no attempts) -> p=0.25 blind-guess baseline
    readiness = compute_readiness(coverage=0.0, recent_accuracy=0.0)
    assert readiness < 0.05


def test_full_coverage_and_perfect_accuracy_readiness_is_near_one():
    readiness = compute_readiness(coverage=1.0, recent_accuracy=1.0)
    assert readiness == pytest.approx(1.0)


def test_readiness_is_monotonic_in_coverage_when_accuracy_beats_baseline():
    accuracy = 0.9  # > BLIND_GUESS_BASELINE, so more coverage should only help
    values = [
        compute_readiness(coverage=c, recent_accuracy=accuracy)
        for c in (0.0, 0.25, 0.5, 0.75, 1.0)
    ]
    assert values == sorted(values)


def test_readiness_is_monotonic_in_accuracy_at_fixed_positive_coverage():
    values = [
        compute_readiness(coverage=0.6, recent_accuracy=a) for a in (0.0, 0.25, 0.5, 0.75, 1.0)
    ]
    assert values == sorted(values)


def test_readiness_at_p_quarter_sanity_value():
    # p=0.25 (e.g. zero coverage) should give a small-but-nonzero readiness -
    # a candidate who has only guessed has a real but low chance of clearing
    # 17/33 by chance.
    readiness = compute_readiness(coverage=0.0, recent_accuracy=0.0)
    reference = _reference_probability_of_at_least(EXAM_TOTAL, EXAM_PASS_MARK, 0.25)
    assert readiness == pytest.approx(reference, abs=1e-9)
    assert 0.0 < readiness < 0.02
