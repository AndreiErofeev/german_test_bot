---
id: 12
title: "Feedback channel: /feedback + Mini App form → private admin group"
github: https://github.com/AndreiErofeev/german_test_bot/issues/12
status: done
agent_model: sonnet
blocked_by: [5, 10]
branch: issue-12-feedback-channel
---

## What to build
Per design §5/§6: /feedback in the bot (ForceReply) and a form in Mini App settings (POST /api/feedback). Every submission stored in the feedback table AND posted by the bot to the private admin group (FEEDBACK_CHAT_ID) formatted with a 💬 header, user's name/@username/id/lang/Bundesland, context (screen or question), separator, then the text. User gets a confirmation.

The Mini App form gets its own authed route so this issue doesn't wait on the settings screen; the settings screen (#16) links to it when that lands.

**Agent: Sonnet** (simple — Haiku-viable if it has the repo conventions to follow).

## Acceptance criteria
- [x] Bot and Mini App submissions both land in DB + admin group with the spec'd format (code-level: tests assert the exact posted string and DB row; live post to a real Telegram group not yet checked — pending owner, batch with other live checks)
- [x] Context field filled automatically (current question/screen) — bot derives "question <catalog_number> (<mode>)" from the user's most recent Attempt (else "bot"); Mini App sends "miniapp:dashboard" (its only entry point today)
- [x] Admin-group posting failure doesn't lose feedback (DB row still written) — commit happens before the best-effort post; covered directly by tests/test_feedback_core.py

## Blocked by
- #5, #10

## Status log

- 2026-07-04 — ticket created (not started)
- 2026-07-11 — spec note: form lives on its own route; settings screen (#16) links to it
- 2026-07-12 — implementation started (TDD): feedback table, /feedback bot flow, POST /api/feedback, Mini App form
- 2026-07-12 — implementation complete, handoff to review: 323/323 backend + 47/47 frontend green, ruff/build clean, migration round-trips. Live admin-group post not yet checked (needs a real Telegram group) — batch with other live checks. Report: .superpowers/sdd/reports/issue-12-report.md
- 2026-07-12 — review approved (Sonnet: spec compliant incl. exact §5 format + escaping, quality Approved, 3 Minors deferred); merged to main (done). Live admin-group post pending owner (needs real group + FEEDBACK_CHAT_ID)
