---
id: 18
title: "Exam framing: pre-exam confirm, exit control, option-button affordance"
github: not filed yet
status: done
agent_model: sonnet
blocked_by: []
branch: issue-18-exam-framing
---

## What to build

UX review F2 + F8 + quick wins 5/6 (docs/2026-07-12-ux-review.md). Both surfaces currently drop the user into the live timed exam on one tap, with no rules and (Mini App) no way out.

1. **Bot**: `/exam` with no in-progress session shows a localized pre-exam framing message (33 Fragen / 60 Minuten / 17 zum Bestehen / keine Rückmeldung bis zum Ende / Fragen nur auf Deutsch) with inline [Start] [Abbrechen] buttons. The session is drawn and the clock starts only on Start; Abbrechen edits the message closed and creates nothing. An existing in-progress session keeps today's behavior (resume immediately, no confirm). Duplicate-tap safety via the existing `try_edit` pattern.
2. **Mini App**: `ExamScreen` renders the same framing screen first; `startExam` fires only on the user's Start tap (this also makes the StrictMode ref guard moot for the initial mount, but keep it). An in-progress session (state returns active) skips the framing and resumes. Active exam gets a localized "Beenden" control that returns to the dashboard WITHOUT finalizing — the session stays resumable server-side (document this in the control's copy, e.g. "Beenden (Fortschritt bleibt erhalten)").
3. **Option-button affordance** (F8): `.option-button` in `webapp/src/styles.css` gets a visible border or filled secondary background and ≥44px min tap height, practice + exam alike.

## Acceptance criteria
- [x] Bot: /exam → framing; Start → Q1 with the timer anchored at Start; Abbrechen → no ExamSession row; resume path unchanged (tests)
- [x] Mini App: framing rendered before any startExam call; Beenden returns to dashboard and GET /exam/state still shows the session active (tests)
- [x] All new strings in de/en/ru/tr on both surfaces (completeness tests pass)
- [x] Option buttons: visible affordance + ≥44px tap target

## Status log

- 2026-07-12 — ticket created from UX review F2/F8 + quick wins 5/6
- 2026-07-12 — in progress: TDD across `backend/bot/handlers/exam.py` (`/exam` with no in-progress session now sends the localized framing message + `examstart:go`/`examstart:cancel` inline keyboard instead of drawing immediately; the draw+create+schedule-timeout+send-Q1 logic moved into `_resume_or_start_exam`, shared by the new `handle_exam_start_confirm`/`handle_exam_start_cancel` callback handlers), `backend/bot/keyboards.py` (`exam_framing_keyboard`), 4 new i18n keys ×4 languages in `backend/core/i18n.py`. Mini App: `ExamScreen.tsx` restructured so the mount effect calls `fetchExamState` (not `startExam`) - active resumes straight in, otherwise a new "framing" screen renders (rules copy, Start button) and `startExam` only fires on the Start tap; the active screen gained a `btn btn--text` "Beenden" control (mirroring Practice's Stop button) that calls `onExit` directly with no API call, so the session stays server-side resumable. 4 new i18n keys ×4 languages in `webapp/src/i18n.ts`. `.option-button` (`webapp/src/styles.css`): border color switched from `--tg-theme-secondary-bg-color` (same as the button's own background - effectively invisible) to `--tg-theme-hint-color`, plus `min-height: 44px`. Updated `webapp/e2e/exam.spec.ts` to click Start after the framing screen appears.
- 2026-07-12 — in review: backend full suite 412/412 green (407 baseline + 5 net new, one old composition test replaced by 6 new framing/confirm/cancel/duplicate-tap tests), ruff clean. Frontend 61/61 vitest green (58 baseline + 3 net new), `tsc && vite build` clean. Duplicate-Start-tap safety verified two ways: same-message double tap via `try_edit` test-and-set, and a second *distinct* framing message (from two `/exam` invocations before either is tapped) via `_resume_or_start_exam`'s own in-progress-session re-check - both covered by dedicated tests. The exam REST API (`backend/api/routes/exam.py`) is untouched; the Mini App framing is purely client-side sequencing of the existing `GET /state` / `POST /start` endpoints.
- 2026-07-12 — review approved (Sonnet, 2 Minors deferred: Start/Cancel cross-button race edits message misleadingly [cosmetic], resume branch duplicated between handle_exam_command and _resume_or_start_exam); merged to main (done). e2e verified by controller at final verification
