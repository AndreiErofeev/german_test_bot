"""E2E backend bootstrap for the Mini App practice/exam Playwright smoke test
(issue #11, part B). Invoked once by Playwright's global setup
(webapp/e2e/global-setup.ts) - never run against a real bot token or a
production database.

Does, in order:
1. ``alembic upgrade head`` (shells out, so it exercises the project's real
   migrations rather than re-implementing schema setup here).
2. ``pipelines.seed`` + ``pipelines.seed_content`` - the same idempotent
   upserts documented in those modules, loading content/*.json.
3. Upserts the fixed e2e test user with a ``bundesland`` already set, and
   wipes any Attempt/SrsState/ExamSession rows left over from a previous e2e
   run - otherwise a stale in-progress ``ExamSession`` from an earlier
   (possibly failed) run would get server-side "resumed" instead of the
   fresh one the specs expect, and practice's SRS state would drift run to
   run. The smoke test only ever talks to the REST API, never the bot, so
   the bot's ``/start`` onboarding flow (which normally sets ``bundesland``)
   is bypassed here on purpose - both practice and exam need an onboarded
   user to do anything.
4. Seeds practice answers so the Questions list and the Reviews-due list show
   all five progress-circle states (``PROGRESS_SEED``).
5. Prints (stdout, and *only* this - global-setup.ts captures it) a valid
   ``initData`` string for that user, signed with
   ``tests.miniapp_init_data.FAKE_BOT_TOKEN`` (the same fixed fake token the
   e2e backend process is started with; see webapp/playwright.config.ts).

Re-runnable: every step here is an upsert (or a delete scoped to the fixed
e2e user only - never touches other users' rows), so running this against an
already-seeded DB (e.g. a second local e2e run) is safe and deterministic.
"""

from __future__ import annotations

import asyncio
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from sqlalchemy import delete, select  # noqa: E402
from sqlalchemy.dialects.postgresql import insert  # noqa: E402

from backend.core.browse import question_at_position  # noqa: E402
from backend.core.db import AsyncSessionLocal, engine  # noqa: E402
from backend.core.models import Attempt, ExamSession, SrsState, User  # noqa: E402
from backend.core.srs import record_review  # noqa: E402
from pipelines.seed import seed_from_file  # noqa: E402
from pipelines.seed_content import seed_content_from_files  # noqa: E402
from tests.miniapp_init_data import FAKE_BOT_TOKEN, build_init_data  # noqa: E402

# Fixed, fake, never a real Telegram id - only ever used against the local
# e2e Postgres with FAKE_BOT_TOKEN.
E2E_TG_USER_ID = 900_000_001
E2E_BUNDESLAND = "BY"

# Browse position -> practice answers, one per Berlin day, the last one
# `last_days_ago` days ago. Positions 1-4 open the Questions list with red, 1,
# 2 and 3 greens; position 5 stays not started. They are not due, so practice
# does not change them. Positions 6-8 are due now, for the Reviews-due list.
PROGRESS_SEED: dict[int, tuple[tuple[bool, ...], int, bool]] = {
    # position: (answers, last_days_ago, due)
    1: ((False,), 0, False),
    2: ((True,), 0, False),
    3: ((True, True), 0, False),
    4: ((True, True, True), 0, False),
    6: ((True,), 1, True),
    7: ((True, True), 1, True),
    8: ((False,), 1, True),
}


async def _reset_e2e_user_progress(session) -> None:
    existing_id = await session.scalar(select(User.id).where(User.tg_user_id == E2E_TG_USER_ID))
    if existing_id is None:
        return
    for model in (Attempt, SrsState, ExamSession):
        await session.execute(delete(model).where(model.user_id == existing_id))


async def _upsert_e2e_user() -> None:
    async with AsyncSessionLocal() as session:
        await _reset_e2e_user_progress(session)
        stmt = insert(User).values(
            tg_user_id=E2E_TG_USER_ID,
            bundesland=E2E_BUNDESLAND,
            ui_lang="en",
            show_translations=True,
            translation_lang="en",
            bg_color=None,
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["tg_user_id"],
            set_={
                "bundesland": stmt.excluded.bundesland,
                "ui_lang": stmt.excluded.ui_lang,
                "show_translations": stmt.excluded.show_translations,
                "translation_lang": stmt.excluded.translation_lang,
                "bg_color": stmt.excluded.bg_color,
            },
        )
        await session.execute(stmt)
        await session.commit()


async def _seed_progress() -> None:
    now = datetime.now(UTC)
    async with AsyncSessionLocal() as session:
        user_id = await session.scalar(select(User.id).where(User.tg_user_id == E2E_TG_USER_ID))
        for position, (answers, last_days_ago, due) in PROGRESS_SEED.items():
            question = await question_at_position(session, E2E_BUNDESLAND, position)
            for step, is_correct in enumerate(answers):
                answered_at = now - timedelta(days=last_days_ago + len(answers) - 1 - step)
                chosen = question.correct_index if is_correct else (question.correct_index + 1) % 4
                session.add(
                    Attempt(
                        user_id=user_id,
                        question_id=question.id,
                        mode="practice",
                        chosen_option=chosen,
                        is_correct=is_correct,
                        answered_at=answered_at,
                    )
                )
                await record_review(session, user_id, question.id, is_correct, now=answered_at)
            if not due:
                state = await session.scalar(
                    select(SrsState).where(
                        SrsState.user_id == user_id, SrsState.question_id == question.id
                    )
                )
                state.due_at = now + timedelta(days=30)
        await session.commit()


def _run_alembic_upgrade() -> None:
    # capture_output: alembic logs to stdout, which would otherwise land in
    # between the caller's stdout-only-contains-initData assumption; only
    # surface it (to stderr) if the migration actually fails.
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(result.stdout, file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        result.check_returncode()


async def _main() -> None:
    _run_alembic_upgrade()
    await seed_from_file()
    await seed_content_from_files()
    await _upsert_e2e_user()
    await _seed_progress()
    await engine.dispose()
    # Only line on stdout - global-setup.ts reads it verbatim as initData.
    print(build_init_data(user_id=E2E_TG_USER_ID, bot_token=FAKE_BOT_TOKEN))


if __name__ == "__main__":
    asyncio.run(_main())
