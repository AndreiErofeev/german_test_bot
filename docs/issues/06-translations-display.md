---
id: 6
title: "Show translations in practice (expandable blockquote + user toggle)"
github: https://github.com/AndreiErofeev/german_test_bot/issues/6
status: not started
agent_model: sonnet
blocked_by: [4, 5]
branch: issue-6-translations-display
---

## What to build
Per design §6: display the translation in the user's chosen language beneath the German question inside a Telegram expandable blockquote (options translated too); a setting to toggle translations off. Web/Mini App consumes the same data later — expose translations in the question API response.

**Agent: Sonnet.**

## Acceptance criteria
- [ ] RU/TR/EN users see their translation collapsed under the German text
- [ ] Toggle in settings hides/shows translations
- [ ] API question payload includes translations for the user's language

## Blocked by
- #4, #5

## Status log

- 2026-07-04 — ticket created (not started)
