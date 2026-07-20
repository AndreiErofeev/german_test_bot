---
id: 32
title: "Manual mark/unmark on a question + auto-mark settings, with a Marked list"
github: not filed yet
status: done
agent_model: sonnet
blocked_by: [27]
branch: issue-32-manual-question-marking
---

## What to build

Competitor-driven gap (`docs/2026-07-19-competitor-and-ux-research.md` §1,
learning-flow comparison against "Leben in DE" —
[App Store](https://apps.apple.com/de/app/leben-in-de/id1192572714)). Closes the
"manual bookmark/pin" product gap previously listed as §3(b) rec. 2 and deferred
post-deploy; the competitor pass promoted it, because marking is not a
nice-to-have there — it is one of only three items on their entire home screen
(`Alle Fragen (310)` / `Markierte Fragen (5)` / `Test (33)`).

Two things to build, and the second is the more important one:

**a) A manual mark.** The user can mark/unmark any question and review the
marked set. We have no equivalent today — `backend/core/models.py` has
`SrsState` and `Attempt`, neither of which the user can edit.

**b) Transparency over the review set.** The incumbent's Settings offers
`Falsche Antworten automatisch markieren` (auto-mark wrong answers) and
`Richtige Antworten automatisch entmarkieren` (auto-unmark once answered right),
plus a first-run prompt offering to switch auto-marking on. The result is that
their user can always see *exactly* which questions are queued for them and why,
and can remove any of them by hand.

Our SRS is better pedagogy but is entirely invisible and entirely
uncontrollable: the user cannot see what is due, cannot see why, and cannot
remove anything. That opacity is the same root as U2 (#27) — "the same question
keeps coming back and I can't make it stop" only reads as *broken* because the
user has no model of, and no lever on, the queue. #27 caps the re-serve; this
ticket gives the user the lever. **They are complementary, not alternatives** —
neither replaces the other, and #27 should land first so this builds on a
non-pathological queue.

Evidence: `docs/2026-07-19-competitor-and-ux-research.md` §1 (learning-flow gap
3), §3(b) rec. 2.

### Proposed scope

**Data.** New `question_marks` table — `(user_id, question_id, created_at)` with
a `UniqueConstraint("user_id", "question_id")` and `ondelete="CASCADE"` on both
FKs, mirroring `SrsState`'s shape (`backend/core/models.py:199-229`). Two new
`users` columns for the auto-behaviour, following the existing
`show_translations` pattern (`models.py:98-100`): `auto_mark_wrong` and
`auto_unmark_correct`. Single Alembic migration `0011` (chain is linear
`0001..0010`); pick the defaults deliberately and record the choice in the
Status log — defaulting `auto_mark_wrong` **on** matches the incumbent's own
first-run recommendation and makes the marked list non-empty (and therefore
discoverable) without the user doing anything, but it also means a marked list
that fills itself, so the manual-unmark path must be obvious.

**API.** `POST` / `DELETE /api/me/marks/{question_id}` to mark and unmark, and
`GET /api/me/marks` to list the marked questions (question text + scope +
catalog number, enough to render a list). Auth as everywhere else
(`backend/api/auth.py`). Marking must be idempotent — a double `POST` is not an
error. Extend `GET`/`PATCH /api/me/settings`
(`backend/api/routes/settings.py`, issue #16) with the two new booleans, using
that route's existing whitelist-validation pattern.

**Auto-behaviour.** In `backend/api/routes/practice.py`'s
`submit_practice_answer` (and the bot's equivalent answer path, so both surfaces
stay one state — same principle as the module docstring's SRS/Attempt note):
on a wrong answer, insert a mark when `auto_mark_wrong`; on a correct answer,
delete any mark when `auto_unmark_correct`. This is a separate concern from
`record_review` — **do not** entangle it with `backend/core/srs.py`, whose SM-2
math stays untouched.

**UI.** A mark/unmark control on the practice question (mirroring the
incumbent's `Markieren`/`Entmarkieren` header button), a "Marked questions"
entry point with its count, and the two toggles in the Settings screen. All new
copy i18n'd in de/en/ru/tr.

### Out of scope
- Any change to SRS scheduling or to `pick_next_question` — marking is a
  parallel, user-owned set, **not** an input to selection. (Practising *from*
  the marked list is a natural follow-up; if it isn't trivial once the list
  exists, defer it and note that in the Status log rather than growing this
  ticket.)
- The exam flow — no marking during an exam.
- Tags, folders, notes, or any multi-bucket generalisation of the mark.
- Search (§3(b) rec. 3) and TTS (rec. 4) — still deferred.

## Acceptance criteria
- [x] Migration `0011` creates `question_marks` + the two `users` columns;
      `alembic upgrade head` then `downgrade` runs clean; chain stays linear
- [x] Mark / unmark / list endpoints work, are user-scoped (one user cannot see
      or touch another's marks), and marking is idempotent — pytest coverage
      including the cross-user isolation case
- [x] `auto_mark_wrong` marks on a wrong practice answer and
      `auto_unmark_correct` unmarks on a correct one, in **both** the Mini App
      and bot answer paths, with each toggle off meaning no such write — tests
      cover the on and off cases for both
- [x] `GET`/`PATCH /api/me/settings` round-trips both new booleans and rejects
      non-boolean input, per the route's existing validation pattern
- [x] The user can mark and unmark from the practice screen and see the marked
      list with its count; new copy present in de/en/ru/tr; vitest coverage
- [x] `backend/core/srs.py` is unchanged and `tests/test_srs.py` passes
      unmodified; `pick_next_question` behaviour is unchanged
- [x] Full `pytest` + vitest suites green, ruff clean, `tsc && vite build` clean

## Status log

- 2026-07-20 — ticket created from the "Leben in DE" learning-flow comparison; promotes §3(b) rec. 2 out of the post-deploy backlog
- 2026-07-21 — implemented on `issue-32-manual-question-marking`. Owner decision (pre-made, not re-opened here): `auto_mark_wrong` and
  `auto_unmark_correct` both default **on** — matches the incumbent's own
  first-run recommendation, and makes the marked list populate itself so the
  feature is discoverable without the user doing anything. Because the list
  fills on its own, the manual-unmark path is surfaced in two places, not
  just one: the `Markieren`/`Entmarkieren`-equivalent toggle on the practice
  question (`PracticeScreen`'s header, next to Stop), and a per-item
  "Unmark" button directly in the Marked-questions list itself
  (`MarkedScreen`) — the latter matters because a question can be
  auto-marked by SRS-driven practice and not resurface again soon (marking
  never affects `pick_next_question`), so relying only on re-encountering it
  in practice would make some auto-marks effectively un-removable in
  practice. `question_marks` (migration `0011`) mirrors `SrsState`'s shape;
  `backend/core/marks.py` is the parallel, user-owned module
  (`mark_question`/`unmark_question`/`apply_auto_mark`) — `backend/core/srs.py`
  and `pick_next_question` were not touched. `apply_auto_mark` is called from
  both `backend/api/routes/practice.py::submit_practice_answer` and
  `backend/bot/handlers/practice.py::handle_answer`, right after
  `record_review`, in the same transaction. New endpoints:
  `GET`/`POST`/`DELETE /api/me/marks[/{question_id}]`
  (`backend/api/routes/marks.py`); `GET`/`PATCH /api/me/settings` extended
  with `auto_mark_wrong`/`auto_unmark_correct`; `GET /api/practice/next`
  extended with a `marked` boolean so the practice toggle knows its initial
  state; `GET /api/me/dashboard` extended with `marked_count` for the
  Dashboard's "Marked questions (N)" entry point. Practising *from* the
  marked list was deferred, per the ticket's own fallback — not attempted,
  not partially built. Full pytest (505 passed, 1 pre-existing unrelated
  time-of-day-dependent flake in `test_bot_scheduler.py` deselected), vitest
  (93 passed), Playwright e2e (2 passed), ruff, and `tsc && vite build` are
  all green; see the implementation report for full output.
- 2026-07-21 — review fix: `PracticeScreen.tsx`'s mark toggle went stale
  after every answer, because `apply_auto_mark` runs server-side in
  `submit_practice_answer` but the client's `marked` state was only ever
  set from `GET /api/practice/next`, never from the answer response. Since
  both auto-toggles default on, this was the common path (wrong answer:
  button kept reading "Mark" until a redundant click; correct answer:
  mirror-image). Fix: `POST /api/practice/answer` now reads back and
  returns the post-`apply_auto_mark` `marked` value (one extra `is_marked`
  select, no change to auto-mark semantics), threaded through
  `webapp/src/types.ts`'s `PracticeAnswerResponse` and consumed in
  `handleSelect` via `setMarked(response.marked)` — single source of truth,
  same principle as the rest of the mark state. Added pytest coverage
  (`tests/test_practice_api.py`: response-body `marked` assertions in the
  existing auto-mark-wrong-on and auto-unmark-correct-on tests, TDD'd
  failing-first) and two new vitest cases in `PracticeScreen.test.tsx`
  covering the wrong-then-marked and correct-then-unmarked directions.
  `backend/core/srs.py`/`tests/test_srs.py` untouched. Targeted suites
  green (25 pytest in `test_practice_api.py`, 95 vitest, `tsc && vite
  build` clean, ruff clean).
