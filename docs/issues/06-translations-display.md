---
id: 6
title: "Show translations in practice (expandable blockquote + user toggle)"
github: https://github.com/AndreiErofeev/german_test_bot/issues/6
status: done
agent_model: sonnet
blocked_by: [4, 5]
branch: issue-6-translations-display
---

## What to build
Per design §6: display the translation in the user's chosen language beneath the German question inside a Telegram expandable blockquote (options translated too); a setting to toggle translations off. Web/Mini App consumes the same data later — expose translations in the question API response.

**Agent: Sonnet.**

## Acceptance criteria
- [x] RU/TR/EN users see their translation collapsed under the German text
- [x] Toggle in settings hides/shows translations
- [x] API question payload includes translations for the user's language

## Blocked by
- #4, #5

## Status log

- 2026-07-04 — ticket created (not started)
- 2026-07-10 — in review. `User.show_translations` (not-null, default True,
  server_default true) + migration 0007 revising 0006 (round-trip upgrade
  head → downgrade 0006 → upgrade head → `0007 (head)` verified on dev
  Postgres). Practice-local `format_question_display(question, translation)`
  renders the German stem/options plus an expandable
  `<blockquote expandable>` with the translated stem/options, all dynamic
  text `html.escape`d (only the two blockquote tags are literal HTML); the
  shared `format_question_text` (exam path) stays German-only and
  untouched. `send_question` fetches the user's translation only when
  translations are enabled (`show_translations` AND `translation_lang` in
  {en,ru,tr}), builds the full text once, then feeds it through the existing
  image caption-vs-separate-message fallback so the blockquote rides along.
  Placeholder ("1".."4") questions show only the translated stem in the
  blockquote (no redundant list). New `/translations` command
  (`backend/bot/handlers/settings.py`, registered via `create_router()`)
  flips the flag, commits, and replies with a localized on/off confirmation
  (i18n keys `translations_on`/`translations_off`/`translations_no_lang` for
  de/en/ru/tr; the no-lang note is appended when turning on without a real
  translation language). `GET /api/questions/{id}?lang=` adds a `translation`
  key ({lang,text,options} or null); `as_dict()` unchanged. 165/165 tests
  green (18 new), ruff clean.
- 2026-07-10 — reviewed (separate Sonnet reviewer): spec ✅, quality
  Approved, no Critical/Important. Verified escaping completeness,
  format_question_text untouched (exam unaffected), caption fallback
  preserved. 2 stylistic Minors only. (Implementer was interrupted mid-task
  by an Anthropic session limit, resumed via SendMessage to verify+commit.)
- 2026-07-10 — done (merged to main). Deferred to final review: exam/
  onboarding/reveal paths still send text unescaped under HTML parse mode
  (pre-existing latent issue, out of #6 scope).
