---
id: 11
title: "Mini App: practice + exam flows"
github: https://github.com/AndreiErofeev/german_test_bot/issues/11
status: not started
agent_model: sonnet
blocked_by: [9, 10]
branch: issue-11-miniapp-practice-exam
---

## What to build
Per design §6: full practice (translations, Why? explanations, SRS-driven order) and exam (progress bar, countdown timer, result screen) in the Mini App over REST — feature parity with the bot flows, same core engine, nicer rendering incl. images. Between-sessions ad placeholder included (flagged off).

**Agent: Sonnet.**

## Acceptance criteria
- [ ] Complete practice session incl. explanations works in Mini App
- [ ] Complete exam incl. timer + result screen works in Mini App
- [ ] Attempts/SRS state shared with bot (answering in one surface updates the other)
- [ ] Playwright smoke test covers both flows

## Blocked by
- #9, #10

## Status log

- 2026-07-04 — ticket created (not started)
