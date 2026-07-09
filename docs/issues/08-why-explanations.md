---
id: 8
title: "'Why?' button serving pre-generated explanations"
github: https://github.com/AndreiErofeev/german_test_bot/issues/8
status: done
agent_model: sonnet
blocked_by: [4, 5]
branch: issue-8-why-explanations
---

## What to build
Per design §6/§7: after answering, a [💡 Why?] button serves the pre-generated explanation in the user's language from the DB — instant, free, no live LLM call. Same content exposed via API for the Mini App.

**Agent: Sonnet.**

## Acceptance criteria
- [x] Why? returns the explanation in the user's language for any question
- [x] Works on correct AND wrong answers
- [x] No LLM API call in the request path (served from Postgres)

## Blocked by
- #4, #5

## Status log

- 2026-07-04 — ticket created (not started)
- 2026-07-10 — implemented (Sonnet). `[💡 Why?] [➡️ Next]` reveal keyboard
  (`why_next_keyboard`); `handle_why` (`why:<id>`) serves `Explanation.why`+`hint`
  from Postgres in the user's language (`translation_lang` if en/ru/tr else
  `ui_lang` else de), no LLM; idempotent single-serve via the `try_edit`
  keyboard test-and-set (Why→Next), sent as a new message (dodges the photo
  caption limit); works after correct AND wrong answers; `why`/`hint` HTML
  escaped. Shared fetch `backend/core/explanations.py::get_explanation` reused
  by the API: `GET /api/questions/{id}?lang=` adds an `explanation` field
  (de valid). No migration (explanations table exists since 4b). 180/180 tests
  green, ruff clean.
- 2026-07-10 — reviewed (separate Sonnet reviewer): spec ✅, quality Approved,
  no Critical/Important (1 stylistic Minor: long import line). Idempotency +
  language-resolution edge cases + no-LLM + dependency direction all verified.
- 2026-07-10 — done (merged to main)
