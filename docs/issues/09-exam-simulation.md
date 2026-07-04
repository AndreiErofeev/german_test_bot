---
id: 9
title: "Exam simulation: 33 questions, 60-min timer, result card with share button"
github: https://github.com/AndreiErofeev/german_test_bot/issues/9
status: not started
agent_model: sonnet
blocked_by: [5]
branch: issue-9-exam-simulation
---

## What to build
Per design §6: /exam draws 33 questions from the user's pool (real-exam composition), no feedback until the end, 60-minute limit, pass at 17; result card shows score, pass/fail, weakest topics, and a share button (sharing results into group chats is the growth loop). Sessions stored in exam_sessions. Include the flagged-off sponsor-line ad slot on the result card (ads_enabled=false renders nothing).

**Agent: Sonnet.**

## Acceptance criteria
- [ ] Exam matches real composition and timing; timer expiry auto-submits
- [ ] Result card correct (score, pass at 17, weakest topics) with share button
- [ ] Session persisted and resumable after bot restart
- [ ] Ad slot present but invisible while flag is off

## Blocked by
- #5

## Status log

- 2026-07-04 — ticket created (not started)
