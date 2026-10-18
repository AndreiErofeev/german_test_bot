"""The one rule that turns a user's practice state on a question into a status."""

from __future__ import annotations

import pytest

from backend.core.question_status import question_status


@pytest.mark.parametrize(
    ("reps", "expected"),
    [
        (None, "not_seen"),  # no practice answer
        (0, "in_progress"),  # last practice answer wrong
        (1, "in_progress"),
        (2, "in_progress"),
        (3, "learned"),
        (7, "learned"),
    ],
)
def test_question_status_rule(reps, expected):
    assert question_status(reps) == expected
