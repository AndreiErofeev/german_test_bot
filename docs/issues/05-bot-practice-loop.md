---
id: 5
title: "Bot onboarding + practice loop (German only)"
github: https://github.com/AndreiErofeev/german_test_bot/issues/5
status: done
agent_model: sonnet
blocked_by: [3]
branch: issue-5-bot-practice-loop
---

## What to build
Core bot UX per design §6: /start onboarding via three inline-button steps (UI language → translation language → Bundesland) stored on the user; practice mode serving questions from the user's 310-question pool with numbered options in the body and [1][2][3][4] buttons; on answer, edit message in place (✅/❌, correct option marked), record the attempt, offer [➡️ Next]. Image questions send the photo. German text only at this stage.

**Agent: Sonnet.**

## Acceptance criteria
- [x] Fresh user completes onboarding with buttons only (no typing) in all 3 UI languages' button labels
- [x] Practice loop serves questions, marks answers, records attempts
- [x] Image questions render correctly
- [x] State-specific questions match the user's chosen Bundesland
- [x] Handler tests with mocked Bot API

## Blocked by
- #3

## Status log

- 2026-07-04 — ticket created (not started)
- 2026-07-06 — ready (blocker #3 done)
- 2026-07-06 — in progress
- 2026-07-06 — in review (onboarding + practice loop implemented, 51/51 tests green, ruff clean, migration 0003 applied)
- 2026-07-06 — review fixes applied (duplicate-callback idempotency, user-creation upsert, migration/ORM index alignment, Bundesland ids moved to core, localized Stop/Next chrome; 60/60 green)
- 2026-07-09 — rebased onto current main (post issue-4); resolved pipelines/bundesland.py by moving scope_sort_key into backend/core; 98/98 green
- 2026-07-09 — 4b landed on this branch: question_translations + explanations tables (migration 0004) + idempotent content seed; 103/103 green (impl + review by separate Sonnet agents)
- 2026-07-09 — live test PASS on @GermanoidBot: owner completed onboarding (ui=ru, translation=ru, Bundesland=BY) buttons-only, answered 9 practice questions incl. 2 image questions, attempts recorded, 0 handler errors. Note: practice serves Bundesland questions before general (raw scope ordering, deterministic; #7 SRS supersedes)
- 2026-07-09 — done (merged to main)
