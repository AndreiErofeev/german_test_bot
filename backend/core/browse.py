"""Browse-mode pool + ordering (issue #33): the deterministic, position-
addressed walk through the user's catalog pool behind
`GET /api/questions/browse`. Same pool as
``backend.core.practice_selection.pick_next_question`` (the 300 general
questions + the user's Bundesland's 10, or just the 300 if unset), but
ordered - general first by catalog_number, then the Bundesland scope by
catalog_number - rather than SRS-selected. NEVER ``func.random()``: two calls
at the same index must return the same question.
"""

from __future__ import annotations

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import Question

# general first (0), the Bundesland scope second (1) - only those two values
# are ever in the pool (see _pool_scopes), so this is a complete ordering.
_SCOPE_ORDER = case((Question.scope == "general", 0), else_=1)


def _pool_scopes(bundesland: str | None) -> list[str]:
    """Same pool as pick_next_question: general + the user's Bundesland (or
    just general, defensively, if the user has none set yet).
    """
    return ["general", bundesland] if bundesland else ["general"]


async def browse_pool_total(session: AsyncSession, bundesland: str | None) -> int:
    scopes = _pool_scopes(bundesland)
    total = await session.scalar(
        select(func.count()).select_from(Question).where(Question.scope.in_(scopes))
    )
    return total or 0


async def question_at_position(
    session: AsyncSession, bundesland: str | None, index: int
) -> Question | None:
    """The 1-based ``index``-th question in the pool's stable order (general
    by catalog_number, then the Bundesland scope by catalog_number). ``None``
    if ``index`` is out of range - callers 404 rather than clamp.
    """
    if index < 1:
        return None
    scopes = _pool_scopes(bundesland)
    stmt = (
        select(Question)
        .where(Question.scope.in_(scopes))
        .order_by(_SCOPE_ORDER, Question.catalog_number)
        .offset(index - 1)
        .limit(1)
    )
    return (await session.execute(stmt)).scalar_one_or_none()
