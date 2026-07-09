---
id: 9
title: "Exam simulation: 33 questions, 60-min timer, result card with share button"
github: https://github.com/AndreiErofeev/german_test_bot/issues/9
status: done
agent_model: sonnet
blocked_by: [5]
branch: issue-9-exam-simulation
---

## What to build
Per design §6: /exam draws 33 questions from the user's pool (real-exam composition), no feedback until the end, 60-minute limit, pass at 17; result card shows score, pass/fail, weakest topics, and a share button (sharing results into group chats is the growth loop). Sessions stored in exam_sessions. Include the flagged-off sponsor-line ad slot on the result card (ads_enabled=false renders nothing).

**Agent: Sonnet.**

## Acceptance criteria
- [x] Exam matches real composition and timing; timer expiry auto-submits
- [x] Result card correct (score, pass at 17, weakest topics) with share button
- [x] Session persisted and resumable after bot restart
- [x] Ad slot present but invisible while flag is off

## Blocked by
- #5

## Status log

- 2026-07-04 — ticket created (not started)
- 2026-07-09 — in review (ExamSession model + migration 0006 revising 0005;
  backend/core/exam.py: `draw_exam_questions` (30 general + 3 Bundesland,
  seeded-rng deterministic), pure `score_exam`, `is_expired`,
  `finalize_exam` (idempotent, topic-aware-with-fallback missed-questions
  list capped at 10), `render_result_card`; `backend/bot/handlers/exam.py`:
  `/exam` (onboarding gate, new-session draw, resume-at-first-unanswered,
  lazy finalize on expiry), exam-answer callback reusing practice's
  edit-first `try_edit` idempotency (keyboard-clear only — no reveal),
  Attempt(mode="exam") recorded without touching SRS, best-effort
  asyncio timeout task (DB-authoritative expiry survives restart);
  `exam_answer_keyboard`/`exam_result_keyboard` (native Telegram share URL)
  added to keyboards.py; `ads_enabled` config flag (default off);
  DbSessionMiddleware now also injects the sessionmaker for the timeout
  task. TDD'd scoring/finalize first; 147/147 tests green (25 new), ruff
  clean, migration round-trip (upgrade head → downgrade 0005 → upgrade
  head → `0006 (head)`) verified against dev Postgres.
- 2026-07-09 — reviewed (separate Sonnet reviewer): spec ✅, quality Needs
  fixes — 1 Important (no ownership check on exam-answer callback: a forged
  session_id could write into another user's exam). Fixed (commit e44f539):
  handle_exam_answer now no-ops when the tapping user != exam owner, with a
  RED→GREEN non-owner test; also added a direct weak-area render test.
  Re-review: Resolved, no remaining Critical/Important. 150/150 tests green.
- 2026-07-09 — done (merged to main). Deferred to final review: repeated
  /exam while a question is outstanding re-sends it (bounded, last-write-wins).
