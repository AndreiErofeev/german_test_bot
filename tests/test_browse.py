"""backend.core.browse (issue #33): the deterministic, position-addressed
pool walk behind `GET /api/questions/browse`. Same pool as
backend.core.practice_selection.pick_next_question (general + the user's
Bundesland), but ordered - general first by catalog_number, then the
Bundesland scope by catalog_number - never func.random(). This file exercises
the core module directly; tests/test_browse_api.py covers the route.
"""

from __future__ import annotations

from backend.core.browse import browse_pool_total, question_at_position
from backend.core.models import Question


async def _make_question(db_session, **overrides) -> Question:
    defaults = dict(
        catalog_number=1,
        scope="general",
        text_de="Frage?",
        options=["a", "b", "c", "d"],
        correct_index=0,
        topic=None,
        image_path=None,
        image_credit=None,
        catalog_version="test",
    )
    defaults.update(overrides)
    question = Question(**defaults)
    db_session.add(question)
    await db_session.commit()
    await db_session.refresh(question)
    return question


# --- browse_pool_total -----------------------------------------------------


async def test_pool_total_counts_general_plus_bundesland(db_session):
    for n in range(1, 4):
        await _make_question(db_session, scope="general", catalog_number=n)
    for n in range(1, 3):
        await _make_question(db_session, scope="BY", catalog_number=n)

    total = await browse_pool_total(db_session, "BY")

    assert total == 5


async def test_pool_total_excludes_other_bundeslaender(db_session):
    await _make_question(db_session, scope="general", catalog_number=1)
    await _make_question(db_session, scope="BY", catalog_number=1)
    await _make_question(db_session, scope="BW", catalog_number=1)

    total = await browse_pool_total(db_session, "BY")

    assert total == 2


async def test_pool_total_defensive_no_bundesland_is_general_only(db_session):
    for n in range(1, 4):
        await _make_question(db_session, scope="general", catalog_number=n)
    await _make_question(db_session, scope="BY", catalog_number=1)

    total = await browse_pool_total(db_session, None)

    assert total == 3


# --- question_at_position: ordering -----------------------------------------


async def test_general_questions_come_first_ordered_by_catalog_number(db_session):
    # Insert out of catalog order to prove the ordering isn't just insertion
    # order - it must be catalog_number ascending.
    g3 = await _make_question(db_session, scope="general", catalog_number=3)
    g1 = await _make_question(db_session, scope="general", catalog_number=1)
    g2 = await _make_question(db_session, scope="general", catalog_number=2)

    assert (await question_at_position(db_session, "BY", 1)).id == g1.id
    assert (await question_at_position(db_session, "BY", 2)).id == g2.id
    assert (await question_at_position(db_session, "BY", 3)).id == g3.id


async def test_bundesland_questions_follow_general_ordered_by_catalog_number(db_session):
    await _make_question(db_session, scope="general", catalog_number=1)
    by2 = await _make_question(db_session, scope="BY", catalog_number=2)
    by1 = await _make_question(db_session, scope="BY", catalog_number=1)

    # position 1 is the sole general question; 2 and 3 are BY's, ordered by
    # catalog_number even though by2 was inserted first.
    assert (await question_at_position(db_session, "BY", 2)).id == by1.id
    assert (await question_at_position(db_session, "BY", 3)).id == by2.id


async def test_other_bundeslaender_never_appear_in_the_pool(db_session):
    await _make_question(db_session, scope="general", catalog_number=1)
    await _make_question(db_session, scope="BY", catalog_number=1)
    other = await _make_question(db_session, scope="BW", catalog_number=1)

    total = await browse_pool_total(db_session, "BY")
    picked_ids = {
        (await question_at_position(db_session, "BY", i)).id for i in range(1, total + 1)
    }

    assert other.id not in picked_ids


async def test_no_bundesland_pool_is_general_only(db_session):
    g1 = await _make_question(db_session, scope="general", catalog_number=1)
    await _make_question(db_session, scope="BY", catalog_number=1)

    assert (await question_at_position(db_session, None, 1)).id == g1.id
    assert await question_at_position(db_session, None, 2) is None


# --- question_at_position: determinism + bounds -----------------------------


async def test_repeated_calls_at_the_same_index_agree(db_session):
    for n in range(1, 6):
        await _make_question(db_session, scope="general", catalog_number=n)

    first = await question_at_position(db_session, None, 3)
    second = await question_at_position(db_session, None, 3)

    assert first.id == second.id


async def test_out_of_range_index_returns_none_not_a_clamp(db_session):
    await _make_question(db_session, scope="general", catalog_number=1)

    assert await question_at_position(db_session, None, 2) is None
    assert await question_at_position(db_session, None, 0) is None
    assert await question_at_position(db_session, None, -1) is None
