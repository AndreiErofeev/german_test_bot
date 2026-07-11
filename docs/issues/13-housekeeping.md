---
id: 13
title: "Housekeeping: /stats, /language, /land, /delete_me, daily reminders"
github: https://github.com/AndreiErofeev/german_test_bot/issues/13
status: not started
agent_model: sonnet
blocked_by: [7]
branch: issue-13-housekeeping
---

## What to build
Per design §6: compact /stats with an Open-dashboard button; /language and /land settings commands; /delete_me full GDPR erasure with confirmation; opt-in daily reminder at a user-chosen time (streak + due count + Start button), broadcasts batched under Telegram's ~30 msg/s limit with jitter, silently disabled for users who blocked the bot.

The reminder opt-in field and its read/write helpers belong in core — the Mini App settings screen (#16) reuses them.

**Agent: Sonnet.**

## Acceptance criteria
- [ ] /stats matches dashboard numbers
- [ ] /delete_me removes all user rows (users, srs_state, attempts, exams, feedback author refs) after confirmation
- [ ] Reminders arrive at the chosen time, respect opt-out, survive restart (scheduler state)
- [ ] Blocked-bot users are marked and skipped without errors

## Blocked by
- #7

## Status log

- 2026-07-04 — ticket created (not started)
- 2026-07-11 — spec note: reminder field/helpers go in core, shared with Mini App settings (#16)
