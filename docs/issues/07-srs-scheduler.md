---
id: 7
title: "SRS scheduler (SM-2-lite) driving practice order"
github: https://github.com/AndreiErofeev/german_test_bot/issues/7
status: not started
agent_model: sonnet
blocked_by: [5]
branch: issue-7-srs-scheduler
---

## What to build
Per design §6: srs_state per (user, question); correct answers grow the interval by ease factor, wrong answers reset interval and drop ease (floored); practice interleaves due reviews with unseen questions. Include a debug time-travel command so the behavior is demoable without waiting days.

**Agent: Sonnet.** TDD the date math.

## Acceptance criteria
- [ ] Unit tests cover growth, reset, ease floor, due-query ordering
- [ ] Wrongly answered questions demonstrably resurface sooner (via time-travel)
- [ ] Practice mixes due + unseen; no starvation of either

## Blocked by
- #5

## Status log

- 2026-07-04 — ticket created (not started)
