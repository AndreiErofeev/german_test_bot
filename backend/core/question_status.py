"""One rule for a question's learning status, shared by every screen that
shows a status dot (Questions tab, review queue).

- ``not_seen``: the user has no attempt on the question.
- ``learned``: the last attempt is correct and the review interval is at
  least ``LEARNED_INTERVAL_DAYS`` days.
- ``in_progress``: every other seen question.
"""

from __future__ import annotations

from typing import Literal

QuestionStatus = Literal["not_seen", "in_progress", "learned"]

LEARNED_INTERVAL_DAYS = 7


def question_status(*, seen: bool, last_correct: bool | None, interval_days: int) -> QuestionStatus:
    if not seen:
        return "not_seen"
    if last_correct and interval_days >= LEARNED_INTERVAL_DAYS:
        return "learned"
    return "in_progress"
