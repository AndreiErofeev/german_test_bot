"""The Questions tab list: the user's pool in browse order, each row with a
status, filtered by seen/unseen (practice answers only) and by a search
text. The pool is the same as ``backend.core.browse`` and
``backend.core.dashboard`` (general questions plus the user's Bundesland),
so "seen" equals the dashboard's ``explored_count``.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.browse import SCOPE_ORDER, pool_scopes
from backend.core.models import Attempt, Question, QuestionMark, SrsState, User
from backend.core.question_status import QuestionStatus, question_progress

ListFilter = Literal["all", "unseen", "seen"]

PREVIEW_LIMIT = 200


@dataclass(frozen=True)
class QuestionRowData:
    question_id: int
    index: int  # 1-based position in the whole pool (the browse index)
    scope: str
    catalog_number: int
    text_de: str
    status: QuestionStatus
    streak: int
    last_wrong: bool
    marked: bool


@dataclass(frozen=True)
class QuestionList:
    rows: list[QuestionRowData]
    counts: dict[str, int]


def _plain(text: str) -> str:
    """Lower case; ß as ss; umlaut and other accents dropped (ä -> a)."""
    text = text.casefold().replace("ß", "ss")
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _digraph(text: str) -> str:
    """Lower case; ß as ss; umlaut as its two-letter form (ä -> ae)."""
    text = text.casefold().replace("ß", "ss")
    for umlaut, pair in (("ä", "ae"), ("ö", "oe"), ("ü", "ue")):
        text = text.replace(umlaut, pair)
    return text


def text_matches(query: str, text: str) -> bool:
    """True when ``query`` is in ``text``, ignoring case. A typed ``a``, ``ae``
    or ``ä`` all find ``ä`` (and the same for ö, ü); ß and ss are the same.
    """
    return _plain(query) in _plain(text) or _digraph(query) in _digraph(text)


def _preview(text: str) -> str:
    if len(text) <= PREVIEW_LIMIT:
        return text
    return text[: PREVIEW_LIMIT - 1].rstrip() + "…"


def _is_number(text: str) -> bool:
    return text.isascii() and text.isdigit()


def _matches(query: str, question: Question) -> bool:
    """``#43`` finds catalog numbers starting with 43. Digits alone find the
    same plus German text containing them. Other text finds German text only.
    """
    if query.startswith("#"):
        digits = query[1:].strip()
        return _is_number(digits) and str(question.catalog_number).startswith(digits)
    if _is_number(query) and str(question.catalog_number).startswith(query):
        return True
    return text_matches(query, question.text_de)


async def list_questions(
    session: AsyncSession, user: User, list_filter: ListFilter = "all", query: str = ""
) -> QuestionList:
    questions = (
        (
            await session.execute(
                select(Question)
                .where(Question.scope.in_(pool_scopes(user.bundesland)))
                .order_by(SCOPE_ORDER, Question.catalog_number)
            )
        )
        .scalars()
        .all()
    )
    ids = [q.id for q in questions]

    # Seen comes from practice attempts, the circles from srs_state. Both agree
    # because every practice answer writes its attempt and its srs_state row
    # in one transaction, and nothing else creates either.
    practised = set(
        (
            await session.execute(
                select(Attempt.question_id).where(
                    Attempt.user_id == user.id,
                    Attempt.mode == "practice",
                    Attempt.question_id.in_(ids),
                )
            )
        )
        .scalars()
        .all()
    )
    streaks = dict(
        (
            await session.execute(
                select(SrsState.question_id, SrsState.reps).where(
                    SrsState.user_id == user.id, SrsState.question_id.in_(ids)
                )
            )
        ).all()
    )
    marked = set(
        (
            await session.execute(
                select(QuestionMark.question_id).where(QuestionMark.user_id == user.id)
            )
        )
        .scalars()
        .all()
    )

    query = query.strip()
    if query.startswith("#") and not query[1:].strip():
        query = ""  # a lone "#" is no search yet
    rows: list[QuestionRowData] = []
    seen_count = 0
    for position, question in enumerate(questions, start=1):
        seen = question.id in practised
        seen_count += seen
        if list_filter == "seen" and not seen:
            continue
        if list_filter == "unseen" and seen:
            continue
        if query and not _matches(query, question):
            continue
        progress = question_progress(streaks.get(question.id))
        rows.append(
            QuestionRowData(
                question_id=question.id,
                index=position,
                scope=question.scope,
                catalog_number=question.catalog_number,
                text_de=_preview(question.text_de),
                status=progress.status,
                streak=progress.streak,
                last_wrong=progress.last_wrong,
                marked=question.id in marked,
            )
        )
    total = len(questions)
    return QuestionList(
        rows=rows,
        counts={"all": total, "unseen": total - seen_count, "seen": seen_count},
    )
