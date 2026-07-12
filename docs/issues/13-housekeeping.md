---
id: 13
title: "Housekeeping: /stats, /language, /land, /delete_me, daily reminders"
github: https://github.com/AndreiErofeev/german_test_bot/issues/13
status: done
agent_model: sonnet
blocked_by: [7]
branch: issue-13-housekeeping
---

## What to build
Per design §6: compact /stats with an Open-dashboard button; /language and /land settings commands; /delete_me full GDPR erasure with confirmation; opt-in daily reminder at a user-chosen time (streak + due count + Start button), broadcasts batched under Telegram's ~30 msg/s limit with jitter, silently disabled for users who blocked the bot.

The reminder opt-in field and its read/write helpers belong in core — the Mini App settings screen (#16) reuses them.

**Agent: Sonnet.**

## Acceptance criteria
- [x] /stats matches dashboard numbers — verified by a test comparing the /stats message against the live GET /api/me/dashboard payload (both read backend.core.dashboard.build_dashboard)
- [x] /delete_me removes all user rows (users, srs_state, attempts, exams, feedback author refs) after confirmation — all user_id FKs are ON DELETE CASCADE (verified in migrations 0003/0005/0006/0008); test seeds one row per table and asserts all-zero after Yes
- [ ] Reminders arrive at the chosen time, respect opt-out, survive restart (scheduler state) — code-level scheduling fully tested (eligibility with injected Berlin clock; once-per-day via users.reminder_last_sent_on in DB = restart-safe; opt-out = reminder_time NULL, the default); **live arrival at a real chosen time pending owner verification**
- [x] Blocked-bot users are marked and skipped without errors — TelegramForbiddenError → reminder_time = NULL, logged, batch continues (fake transport simulates the block)

Note: reminder times are Europe/Berlin wall-clock (the audience is in Germany); no per-user timezone selection in v1.

## Blocked by
- #7

## Status log

- 2026-07-04 — ticket created (not started)
- 2026-07-11 — spec note: reminder field/helpers go in core, shared with Mini App settings (#16)
- 2026-07-11 — in progress: implementation started on branch issue-13-housekeeping
- 2026-07-12 — in review: /stats, /language, /land, /delete_me, /reminder + Berlin-time scheduler implemented (migration 0009); full suite 366/366, ruff clean, 0009 round-trips; live reminder arrival pending owner check
- 2026-07-12 — review approved (Sonnet: spec compliant, all 4 named risks verified clean, quality Approved, 3 Minors deferred); merged to main (done). Live reminder arrival pending owner
