---
id: 4
title: "Content generation swarm: EN/RU/TR translations + DE/EN/RU/TR explanations"
github: https://github.com/AndreiErofeev/german_test_bot/issues/4
status: ready
agent_model: haiku
blocked_by: [3]
branch: issue-4-content-generation
---

> **Note:** Executed as parallel Haiku sub-agents, one per (language x ~50-question chunk).

## What to build
Generate the static content per design §7 tier 1: for each of the 460 questions — translations of question+options into EN/RU/TR, and a short pedagogical explanation of the correct answer in DE/EN/RU/TR. Explanation should also give hint how easily to memorize question-answer. Output into content/ JSON matching the validation schema, plus migrations/seed for question_translations and explanations tables.

**Execution: parallel Haiku sub-agents, one per (language × ~50-question chunk)** — ≈30 small tasks so no single agent handles more than 50 questions. Each agent gets: its question chunk (German text, options, correct answer) and writes translation + explanation together per question. A coordinating task merges chunks and runs validation.

## Acceptance criteria
- [ ] CI content tests: a translation exists for every (question × EN/RU/TR) and an explanation for every (question × DE/EN/RU/TR) — no gaps, valid question IDs
- [ ] Explanations reference the correct answer; ≤ ~120 words each
- [ ] Owner spot-check of a random Russian sample signed off before merge
- [ ] Seed loads translations + explanations idempotently

## Blocked by
- #3

## Status log

- 2026-07-04 — ticket created (not started)
- 2026-07-06 — ready (blocker #3 done)
