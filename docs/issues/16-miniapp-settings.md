---
id: 16
title: "Mini App: settings screen (languages, Bundesland, reminder)"
github: not filed yet
status: done
agent_model: sonnet
blocked_by: [10, 13]
branch: issue-16-miniapp-settings
---

## What to build

Design §6 gives the Mini App a settings screen that no ticket owned (#10 = dashboard, #11 = practice/exam, #12 = feedback form, #13 = bot commands). Build it: UI language, translation language (incl. "none"), translations-blockquote toggle (`users.show_translations`, issue #6), Bundesland, reminder opt-in + time (the field and semantics #13 introduces — reuse its core helpers, don't duplicate). REST: GET/PATCH settings endpoints under the initData auth from #10. Changes take effect on both surfaces — it's the same `users` row the bot reads. Link to the feedback form (#12). Premium/paywall section is v1.5 — out of scope.

**Agent: Sonnet.**

## Acceptance criteria
- [x] All settings readable and editable in the Mini App in all 3 UI languages
- [x] Changing translation language or Bundesland in the Mini App changes what the bot serves next (shared `users` row; covered by API + handler test)
- [x] Reminder opt-in/time round-trips with the bot reminder scheduler (#13)
- [x] Invalid values rejected server-side (language / Bundesland whitelists)

## Blocked by
- #10, #13

## Status log

- 2026-07-11 — ticket created (not started); split out of the untracked design-§6 settings scope
- 2026-07-12 — in review: GET/PATCH /api/me/settings (whitelist-validated) + Mini App settings screen implemented, backend TDD (379/379 pytest, ruff clean), frontend 57/57 vitest + build green; cross-surface PATCH→bot-serving tests added for translation_lang, bundesland (+ SRS-state-survives check) and reminder_time round-trip
- 2026-07-12 — review approved (Sonnet: Needs fixes → null-bundesland placeholder fix 7dedf64 → Approved); merged to main (done)
