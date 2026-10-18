"""The one rule that turns a user's practice state on a question into a status."""

from __future__ import annotations

import pytest

from backend.core.question_status import QuestionProgress, question_progress, question_status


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


@pytest.mark.parametrize(
    ("reps", "expected"),
    [
        (None, QuestionProgress(status="not_seen", streak=0, last_wrong=False)),  # grey x3
        (0, QuestionProgress(status="in_progress", streak=0, last_wrong=True)),  # red
        (1, QuestionProgress(status="in_progress", streak=1, last_wrong=False)),
        (2, QuestionProgress(status="in_progress", streak=2, last_wrong=False)),
        (3, QuestionProgress(status="learned", streak=3, last_wrong=False)),
        (6, QuestionProgress(status="learned", streak=3, last_wrong=False)),  # capped
    ],
)
def test_question_progress_gives_the_circle_state(reps, expected):
    assert question_progress(reps) == expected
