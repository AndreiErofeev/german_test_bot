"""backend.core.practice_selection.pick_next_question: prefer unanswered,
then least-recently-answered, scoped to general + the user's Bundesland.
"""

from datetime import UTC, datetime

from backend.core.models import Attempt, Question, User
from backend.core.practice_selection import pick_next_question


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
        catalog_version="2025-05-07",
    )
    defaults.update(overrides)
    question = Question(**defaults)
    db_session.add(question)
    await db_session.commit()
    await db_session.refresh(question)
    return question


async def _make_user(db_session, **overrides) -> User:
    defaults = dict(tg_user_id=1)
    defaults.update(overrides)
    user = User(**defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def _make_attempt(db_session, user: User, question: Question, answered_at=None) -> Attempt:
    attempt = Attempt(
        user_id=user.id,
        question_id=question.id,
        mode="practice",
        chosen_option=0,
        is_correct=True,
        **({"answered_at": answered_at} if answered_at is not None else {}),
    )
    db_session.add(attempt)
    await db_session.commit()
    return attempt


async def test_prefers_an_unanswered_question(db_session):
    seen = await _make_question(db_session, catalog_number=1)
    unseen = await _make_question(db_session, catalog_number=2)
    user = await _make_user(db_session)
    await _make_attempt(db_session, user, seen)

    picked = await pick_next_question(db_session, user.id, bundesland=None)

    assert picked.id == unseen.id


async def test_unanswered_questions_are_ordered_deterministically(db_session):
    later = await _make_question(db_session, catalog_number=5)
    earlier = await _make_question(db_session, catalog_number=2)
    user = await _make_user(db_session)

    picked = await pick_next_question(db_session, user.id, bundesland=None)

    assert picked.id == earlier.id
    assert picked.id != later.id


async def test_falls_back_to_least_recently_answered_once_all_seen(db_session):
    answered_recently = await _make_question(db_session, catalog_number=1)
    answered_long_ago = await _make_question(db_session, catalog_number=2)
    user = await _make_user(db_session)
    await _make_attempt(
        db_session, user, answered_recently, answered_at=datetime(2026, 7, 1, tzinfo=UTC)
    )
    await _make_attempt(
        db_session, user, answered_long_ago, answered_at=datetime(2026, 1, 1, tzinfo=UTC)
    )

    picked = await pick_next_question(db_session, user.id, bundesland=None)

    assert picked.id == answered_long_ago.id


async def test_pool_includes_users_own_bundesland_question(db_session):
    # Only a same-state question is unseen (general is already answered), so
    # picking it back proves the Bundesland scope is genuinely included —
    # not just that other states are excluded.
    general = await _make_question(db_session, scope="general", catalog_number=1)
    own_state = await _make_question(db_session, scope="BY", catalog_number=1)
    user = await _make_user(db_session, bundesland="BY")
    await _make_attempt(db_session, user, general)

    picked = await pick_next_question(db_session, user.id, bundesland="BY")

    assert picked.id == own_state.id


async def test_pool_excludes_other_bundeslaender(db_session):
    general = await _make_question(db_session, scope="general", catalog_number=1)
    own_state = await _make_question(db_session, scope="BY", catalog_number=1)
    other_state = await _make_question(db_session, scope="BW", catalog_number=1)
    user = await _make_user(db_session, bundesland="BY")
    # Mark the in-pool questions seen so the fallback branch (which still
    # must respect the scope filter) is exercised too.
    await _make_attempt(db_session, user, general)
    await _make_attempt(db_session, user, own_state)

    picked = await pick_next_question(db_session, user.id, bundesland="BY")

    assert picked.id in {general.id, own_state.id}
    assert picked.id != other_state.id


async def test_returns_none_when_pool_is_empty(db_session):
    user = await _make_user(db_session)

    picked = await pick_next_question(db_session, user.id, bundesland=None)

    assert picked is None
