---
id: 4
title: "Content generation swarm: EN/RU/TR translations + DE/EN/RU/TR explanations"
github: https://github.com/AndreiErofeev/german_test_bot/issues/4
status: done
agent_model: haiku
blocked_by: [3]
branch: issue-4-content-generation
---

> **Note:** Executed as parallel Haiku sub-agents, one per (language x ~50-question chunk).
>
> **Split execution (2026-07-06):** Part 4a (now): staging harness + Haiku swarm + merged content JSONs + validation tests. Part 4b (after issue #5 merges): migration + seed — deferred because #5's unmerged branch owns migration 0003, and a second 0003 here would fork the Alembic history. Owner answer sign-off gate: PASSED 2026-07-06 (25/25 live-portal verified, see docs/answer-spot-check.md).

## What to build
Generate the static content per design §7 tier 1: for each of the 460 questions — translations of question+options into EN/RU/TR, and a short pedagogical explanation of the correct answer in DE/EN/RU/TR. Explanation should also give hint how easily to memorize question-answer. Output into content/ JSON matching the validation schema, plus migrations/seed for question_translations and explanations tables.

**Execution: parallel Haiku sub-agents, one per (language × ~50-question chunk)** — ≈30 small tasks so no single agent handles more than 50 questions. Each agent gets: its question chunk (German text, options, correct answer) and writes translation + explanation together per question. A coordinating task merges chunks and runs validation.

## Acceptance criteria
- [x] CI content tests: a translation exists for every (question × EN/RU/TR) and an explanation for every (question × DE/EN/RU/TR) — no gaps, valid question IDs
- [x] Explanations reference the correct answer; ≤ ~120 words each
- [x] Owner spot-check of a random Russian sample signed off before merge
- [ ] Seed loads translations + explanations idempotently — **4b, deferred to land with #5**

## Blocked by
- #3

## Status log

- 2026-07-04 — ticket created (not started)
- 2026-07-06 — ready (blocker #3 done)
- 2026-07-06 — in progress (part 4a: harness + swarm)
- 2026-07-06 — harness ready, swarm phase next
- 2026-07-07 — swarm complete: 1380 translations + 1840 explanations merged, 14 validation tests pass; in review
- 2026-07-07 — code review APPROVED (3 rounds); merge held on owner Russian sign-off (docs/russian-content-spot-check.md)
- 2026-07-08 — hint rework: German-anchored memory aids for all non-image hints + honest no-option-number template for the 43 image questions (docs/2026-07-08-hint-rework-design.md, pipelines/rework_hints.py)
- 2026-07-09 — owner signed off on regenerated Russian sample; two flags addressed (negation-aware + sharper anchors via ANCHOR_OVERRIDES); merged to main; GitHub issue closed. 4a done; **4b (migration + seed) folds into #5**
