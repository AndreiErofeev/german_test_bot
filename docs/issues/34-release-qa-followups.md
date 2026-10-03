---
id: 34
title: "Follow-ups from the release/2026-10-03 QA pass (B1–B6)"
github: not filed yet
status: not started
agent_model: sonnet
blocked_by: []
branch: issue-34-release-qa-followups
---

## What to build

Black-box QA of `release/2026-10-03` (deployed as `6f8f7ad`) found 0 blockers, 0 majors, and the 6 bugs below. Each item is independent. Land them as separate commits on this branch.

### B1 (minor): "message is not modified" from a single action
The bot sends an `editMessageReplyMarkup` that Telegram rejects, without a double tap:
- (a) `/exam` → Start, answer Q1–Q4 in the bot, answer Q5 in the Mini App, tap Q5 in the bot (toast, buttons go), send `/exam`. The resume tries to strip buttons from a copy that has none.
- (b) Answer all 33 exam questions in the bot. The answer to Q33 adds one entry (the finish clears buttons that the answer edit already removed).

Fix: do not edit a message whose buttons are already gone (for example, clear `question_message_id` once its buttons are removed).

### B2 (minor): commands still act on a deleted user
After `/delete_me` → Yes: `/stats` answers "Bereitschaft 0% / Serie 0 Tage / Fällig 0". `/translations` toggles. `/reminder`, `/land` and `/language` show their pickers. These can create a new user row. `/exam` and old buttons already say "finish /start first".
Fix: use one rule: these commands answer "finish /start" for a user with no row or no UI language, and create no data. The toast language also differs from the message language for this user (the toast uses the Telegram client language).

### B3 (minor): the weak-area line drops the key word before "…"
In the exam result card, the cut inside a completion stem can remove the last word before "…". Example: general #185, "Für die Abschottung …" becomes "Für die… des Warschauer Pakts…". Also #93, #145 and #279.
Fix: keep the words just before "…" (cut from the start of the stem), or skip the cut when stem + answer fit. `backend/core/exam.py`, weak-area formatting.

### B4 (minor): the streak counts UTC days
Practice before 02:00 Berlin time (UTC midnight) and again later the same Berlin day: the streak goes 1 → 2.
Fix: compute streak days in Europe/Berlin, the same as the reminders.

### B5 (cosmetic, content): Turkish typos in general #129
Option translation "Başbakanır." → "Başbakandır.". Hint "Cumhurbaşkan değil" → "Cumhurbaşkanı değil".

### B6 (cosmetic): misleading toast on a concurrent double tap
The losing tap of two concurrent taps on the live practice question gets "This question is no longer active. Send /start to continue.", but the user can just tap Next. Fix: a neutral toast (for example "Already answered") when the tapped message is the one that was just answered.

### Not tested in that QA pass (re-test while on this branch)
- #7: a reminder set to a time that has already passed today.
- Exam timer expiry in the bot.
- `/delete_me` for a user who only used the Mini App.
- The Mini App screen after delete.

## Acceptance criteria
- [ ] B1–B6 fixed, each with a test that fails first (B5: content fix only).
- [ ] i18n strings present in de/en/ru/tr.
- [ ] Full `pytest`, ruff, vitest, `tsc && vite build` green.

## Status log

- 2026-10-03: ticket created from the release/2026-10-03 QA report.
