"""One rule for a question's learning status, shared by every screen that
shows it (Questions tab, review queue, practice).

The input is the practice streak (``SrsState.reps``), or ``None`` when the
user has no practice answer on the question. Exam answers never count.

- ``not_seen``: no practice answer.
- ``learned``: streak of at least ``LEARNED_STREAK`` steps.
- ``in_progress``: every other practised question.
"""

from __future__ import annotations

from typing import Literal

QuestionStatus = Literal["not_seen", "in_progress", "learned"]

LEARNED_STREAK = 3


def question_status(reps: int | None) -> QuestionStatus:
    """Return the status for a practice streak (``None`` = never practised)."""
    if reps is None:
        return "not_seen"
    if reps >= LEARNED_STREAK:
        return "learned"
    return "in_progress"
