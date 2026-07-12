---
id: 18
title: "Exam framing: pre-exam confirm, exit control, option-button affordance"
github: not filed yet
status: not started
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
- [ ] Bot: /exam → framing; Start → Q1 with the timer anchored at Start; Abbrechen → no ExamSession row; resume path unchanged (tests)
- [ ] Mini App: framing rendered before any startExam call; Beenden returns to dashboard and GET /exam/state still shows the session active (tests)
- [ ] All new strings in de/en/ru/tr on both surfaces (completeness tests pass)
- [ ] Option buttons: visible affordance + ≥44px tap target

## Status log

- 2026-07-12 — ticket created from UX review F2/F8 + quick wins 5/6
