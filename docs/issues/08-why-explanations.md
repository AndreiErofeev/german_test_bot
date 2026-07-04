---
id: 8
title: "'Why?' button serving pre-generated explanations"
github: https://github.com/AndreiErofeev/german_test_bot/issues/8
status: not started
agent_model: sonnet
blocked_by: [4, 5]
branch: issue-8-why-explanations
---

## What to build
Per design §6/§7: after answering, a [💡 Why?] button serves the pre-generated explanation in the user's language from the DB — instant, free, no live LLM call. Same content exposed via API for the Mini App.

**Agent: Sonnet.**

## Acceptance criteria
- [ ] Why? returns the explanation in the user's language for any question
- [ ] Works on correct AND wrong answers
- [ ] No LLM API call in the request path (served from Postgres)

## Blocked by
- #4, #5

## Status log

- 2026-07-04 — ticket created (not started)
