---
id: 12
title: "Feedback channel: /feedback + Mini App form → private admin group"
github: https://github.com/AndreiErofeev/german_test_bot/issues/12
status: not started
agent_model: sonnet
blocked_by: [5, 10]
branch: issue-12-feedback-channel
---

## What to build
Per design §5/§6: /feedback in the bot (ForceReply) and a form in Mini App settings (POST /api/feedback). Every submission stored in the feedback table AND posted by the bot to the private admin group (FEEDBACK_CHAT_ID) formatted with a 💬 header, user's name/@username/id/lang/Bundesland, context (screen or question), separator, then the text. User gets a confirmation.

The Mini App form gets its own authed route so this issue doesn't wait on the settings screen; the settings screen (#16) links to it when that lands.

**Agent: Sonnet** (simple — Haiku-viable if it has the repo conventions to follow).

## Acceptance criteria
- [ ] Bot and Mini App submissions both land in DB + admin group with the spec'd format
- [ ] Context field filled automatically (current question/screen)
- [ ] Admin-group posting failure doesn't lose feedback (DB row still written)

## Blocked by
- #5, #10

## Status log

- 2026-07-04 — ticket created (not started)
- 2026-07-11 — spec note: form lives on its own route; settings screen (#16) links to it
