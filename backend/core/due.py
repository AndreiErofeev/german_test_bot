"""The user's due set: pool questions whose SRS review is due.

One rule for the Home `due_count`, the due list and due-only practice, so they
cannot drift apart.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Select, select

from backend.core.models import Question, SrsState


def pool_scopes(bundesland: str | None) -> list[str]:
    """Return the question scopes of a user's pool: general plus their Bundesland, if set."""
    return ["general", bundesland] if bundesland else ["general"]


def due_questions_stmt(user_id: int, scopes: list[str], now: datetime) -> Select:
    """Select the pool questions (scope in `scopes`) whose review is due at `now`, unordered."""
    return (
        select(Question)
        .join(SrsState, SrsState.question_id == Question.id)
        .where(
            SrsState.user_id == user_id,
            Question.scope.in_(scopes),
            SrsState.due_at <= now,
        )
    )


def due_queue_stmt(user_id: int, scopes: list[str], now: datetime) -> Select:
    """Select the due questions in queue order: most overdue first, ties by question id."""
    return due_questions_stmt(user_id, scopes, now).order_by(
        SrsState.due_at.asc(), Question.id.asc()
    )
