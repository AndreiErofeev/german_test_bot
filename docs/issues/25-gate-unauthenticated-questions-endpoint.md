---
id: 25
title: "Gate or drop the unauthenticated GET /api/questions/{id} answer-key leak"
github: not filed yet
status: done
agent_model: sonnet
blocked_by: []
branch: issue-25-gate-questions-endpoint
---

## What to build

Security gap, deployment-gating per `HANDOFF.md`'s 2026-07-18 hardening-run
paragraph and "To resume" section: *"notable follow-ups: gate or drop the
unauthenticated `GET /api/questions/{id}` (returns `correct_index`) before/with
the deploy"*. It has no ticket of its own — issue #2 (Lightsail deploy)'s
acceptance criteria cover webhook mode, HTTPS, backups, and the runbook only,
nothing about this endpoint — so it must ship before or alongside #2, not be
assumed covered by it.

`backend/api/routes/questions.py:26-56` (`GET /api/questions/{question_id}`)
takes only `Depends(get_session)` — no auth dependency at all, unlike every
other Mini App route family (`dashboard.py`, `practice.py`, `exam.py`, all of
which use `Depends(get_current_user)` from `backend.api.auth`, which validates
the Telegram `initData` HMAC). `Question.as_dict()`
(`backend/core/models.py:61-73`) includes `correct_index` in the response body.
Anyone who can guess or enumerate a question id can read the answer key for
that question with a plain unauthenticated GET — no bot session, no Telegram
account, nothing.

Evidence: `docs/2026-07-19-competitor-and-ux-research.md` §3(a) (lists this
follow-up as accompanying Deploy #2, sourced from `HANDOFF.md`); `HANDOFF.md`,
2026-07-18 hardening-run paragraph, "gate or drop the unauthenticated
`GET /api/questions/{id}`... before/with the deploy".

Grep confirms this endpoint is **not called** by the Mini App frontend
(`webapp/src/`) or any bot handler (`backend/bot/`) — it exists solely as
issue #3's acceptance-criterion "minimal surface to inspect ingested content
end to end" (see the route's own module docstring). It is not on the critical
path of any shipped feature.

### Proposed scope

Pick ONE of the following (implementer's call — no strong steer either way,
but record which was chosen and why in the Status log):

(a) **Auth-gate it**: add `Depends(get_current_user)` (same pattern as
    `backend/api/routes/dashboard.py`), so only an authed Mini App session can
    call it. Keeps the debug utility for a logged-in caller.
(b) **Env-gate it**: 404 (or don't register the router) when
    `get_settings().env == "prod"` (`backend/core/config.py:13`,
    `env: Literal["dev", "prod"] = "dev"`) — consistent with it being a
    debug-only endpoint per its own docstring.
(c) **Drop it**: remove the route and its registration in
    `backend/api/main.py:96` entirely, since nothing in production calls it.

Whichever is chosen, the end state must be: **no unauthenticated request in a
prod-like configuration can retrieve `correct_index` (or any other field) for
an arbitrary question id.**

### Out of scope
- Broader API-wide auth audit of other routes (`dashboard.py`/`practice.py`/
  `exam.py` are already correctly auth-gated).
- Rate limiting.
- Changing the response shape of any other endpoint.

## Acceptance criteria
- [x] An unauthenticated request to `GET /api/questions/{id}` in a prod-like
      configuration can no longer retrieve `correct_index` (or the endpoint no
      longer exists) — regression test added that is proven to fail against
      pre-fix code
- [x] If the endpoint is kept (options a/b), the debug/inspection use case
      still works for an authed or dev-mode caller; `tests/test_questions_api.py`
      updated to match the chosen gate (auth header or dev-only setup) rather
      than deleted wholesale
- [x] Full `pytest` suite green, `ruff` clean
- [x] Status log records which of (a)/(b)/(c) was chosen and why

## Status log

- 2026-07-19 — ticket created from HANDOFF.md's deployment-gating follow-up (not covered by #2's acceptance criteria)
- 2026-07-20 — chose (a) auth-gate with `Depends(get_current_user)`, added to
  `GET /api/questions/{id}` in `backend/api/routes/questions.py`, same pattern
  as `dashboard.py`/`practice.py`/`exam.py`. Chosen over (b) env-gate or (c)
  drop because issue #33 adds a second authed catalog-read endpoint
  (`GET /api/questions/browse`), and both catalog reads should follow one
  auth rule rather than diverging. Regression test
  `test_get_question_requires_auth` added to `tests/test_questions_api.py`
  and proven to fail against pre-fix code (`assert 200 == 401`) before the
  fix; all other cases in that file updated to send a valid Mini App
  `Authorization: tma <initData>` header rather than being deleted. Full
  `pytest` suite green (one pre-existing, unrelated failure in
  `tests/test_exam.py` present identically on main before this change) and
  `ruff check` / `ruff format --check` clean on the touched files.
- 2026-07-20 — review (sonnet) Important finding fixed by controller: `test_get_question_requires_auth` now takes the `fake_bot_token` fixture, matching every sibling `*_requires_auth` test. Without it `_validated_init_data` raises 503 (no bot token) before the 401 header check, so the test only asserted 401 on a machine whose `.env` carried a real-shaped token; proven pre-fix failure with `BOT_TOKEN=""`, passes after.
