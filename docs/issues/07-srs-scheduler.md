---
id: 7
title: "SRS scheduler (SM-2-lite) driving practice order"
github: https://github.com/AndreiErofeev/german_test_bot/issues/7
status: done
agent_model: sonnet
blocked_by: [5]
branch: issue-7-srs-scheduler
---

## What to build
Per design §6: srs_state per (user, question); correct answers grow the interval by ease factor, wrong answers reset interval and drop ease (floored); practice interleaves due reviews with unseen questions. Include a debug time-travel command so the behavior is demoable without waiting days.

**Agent: Sonnet.** TDD the date math.

## Acceptance criteria
- [x] Unit tests cover growth, reset, ease floor, due-query ordering
- [x] Wrongly answered questions demonstrably resurface sooner (via time-travel)
- [x] Practice mixes due + unseen; no starvation of either

## Blocked by
- #5

## Status log

- 2026-07-04 — ticket created (not started)
- 2026-07-09 — in progress (blocker #5 merged to main)
- 2026-07-09 — in review (SM-2-lite scheduler implemented: SrsState model + migration 0005 revising 0004, backend/core/srs.py pure `next_state` math + `record_review` upsert, `pick_next_question` rewritten to interleave unseen/due-review buckets with an injectable `now=` and NEW_QUESTION_EVERY=4 no-starvation policy, `handle_answer` records the review inside the existing commit, `/timetravel N` debug command registered via create_router; TDD'd next_state first; 122/122 tests green, ruff clean, migration round-trip (upgrade head → downgrade 0004 → upgrade head) verified against dev Postgres)
- 2026-07-09 — reviewed (separate Sonnet reviewer): spec ✅, quality Approved, no Critical/Important. 3 Minors deferred to final review: (1) duplicate-callback test doesn't also assert srs_state singularity (behavior structurally guaranteed by try_edit gate); (2) /timetravel silently defaults invalid N; (3) due-review query has no secondary sort for identical due_at ties
- 2026-07-09 — done (merged to main)
