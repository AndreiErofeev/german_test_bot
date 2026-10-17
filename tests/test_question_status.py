"""The one rule that turns a user's history on a question into a status."""

from __future__ import annotations

import pytest

from backend.core.question_status import question_status


@pytest.mark.parametrize(
    ("seen", "last_correct", "interval_days", "expected"),
    [
        (False, None, 0, "not_seen"),
        (True, False, 0, "in_progress"),
        (True, True, 1, "in_progress"),
        (True, True, 6, "in_progress"),
        (True, True, 7, "learned"),
        (True, True, 15, "learned"),
        # a long interval does not help when the last answer was wrong
        (True, False, 15, "in_progress"),
        # seen, but no schedule row (interval 0)
        (True, True, 0, "in_progress"),
    ],
)
def test_question_status_rule(seen, last_correct, interval_days, expected):
    assert (
        question_status(seen=seen, last_correct=last_correct, interval_days=interval_days)
        == expected
    )
