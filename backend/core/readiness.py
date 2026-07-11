"""Exam-readiness score: pure probability model (issue #10, design §6).

Pinned-down formula (design §6 only specifies the shape f(coverage, recent
accuracy)):

    pool          = the user's 310-question pool (300 general + their
                    Bundesland's 10; 300 if unset) — computed by
                    backend.core.dashboard, not here.
    coverage      = (# pool questions with an srs_state row) / pool_size
    recent_accuracy = fraction correct over the user's last 50 attempts
                    (any mode); 0.0 if the user has no attempts yet.
    p             = coverage * recent_accuracy + (1 - coverage) * 0.25
                    (0.25 = blind-guess baseline on 4 options; unreviewed
                    pool questions are modeled as guesses, not zeros)
    readiness     = P(X >= 17) for X ~ Binomial(33, p) — exact closed-form
                    sum (no simulation), matching the real exam's pass mark
                    (backend.core.exam.EXAM_QUESTION_COUNT / EXAM_PASS_MARK).

No DB, no clock — kept pure so it's cheap to unit test (tests/test_readiness.py).
"""

from __future__ import annotations

from math import comb

EXAM_TOTAL = 33
EXAM_PASS_MARK = 17
BLIND_GUESS_BASELINE = 0.25


def compute_p(coverage: float, recent_accuracy: float) -> float:
    """Blend covered-question accuracy with the blind-guess baseline for the
    uncovered fraction of the pool.
    """
    return coverage * recent_accuracy + (1 - coverage) * BLIND_GUESS_BASELINE


def probability_of_at_least(n: int, k: int, p: float) -> float:
    """Exact P(X >= k) for X ~ Binomial(n, p), summed term by term."""
    return sum(comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k, n + 1))


def compute_readiness(coverage: float, recent_accuracy: float) -> float:
    """Estimated probability of passing the real 33-question / 17-correct exam."""
    p = compute_p(coverage, recent_accuracy)
    return probability_of_at_least(EXAM_TOTAL, EXAM_PASS_MARK, p)
