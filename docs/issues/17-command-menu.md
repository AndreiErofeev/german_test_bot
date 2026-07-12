---
id: 17
title: "Bot: command menu + /help (discoverability)"
github: not filed yet
status: done
agent_model: sonnet
blocked_by: []
branch: issue-17-command-menu
---

## What to build

UX review F1 (docs/2026-07-12-ux-review.md): nothing calls `set_my_commands`, so /exam, /stats, /reminder, /feedback, /translations, /language, /land, /delete_me are invisible; there is no /help. Register the command menu at startup (same lifecycle spot as the WEBAPP_URL menu-button wiring) with localized descriptions: default scope in German plus `language_code`-scoped sets for en/ru/tr (aiogram `set_my_commands(..., language_code=...)`). Include: start, exam, stats, reminder, translations, language, land, feedback, help, delete_me. Do NOT include /timetravel (debug). Add a `/help` command: localized short summary of what the bot does + the command list. Descriptions live in `backend/core/i18n.py` alongside the other strings. The exam entry's description carries its weight ("Prüfung · 33 Fragen · 60 Min" style) per quick-win 5.

## Acceptance criteria
- [x] Startup registers the menu for default + en/ru/tr scopes (fake-bot test asserts the calls and the command list; /timetravel absent)
- [x] /help replies localized in all 4 UI languages
- [x] Command registration failure doesn't break startup (log + continue)

## Status log

- 2026-07-12 — ticket created from UX review F1 + quick win 5
- 2026-07-12 — in progress: TDD (RED tests for `set_bot_commands`, startup wiring, `/help`) then implementation
- 2026-07-12 — in review: `BOT_COMMANDS` + localized `cmd_*_desc`/`help_intro` strings added to `backend/core/i18n.py`; `backend.bot.setup.set_bot_commands` registers default (German) + en/ru/tr language-scoped menus at startup (`backend/api/main.py`, failure-tolerant try/except mirroring the webapp menu button); new `/help` handler (`backend/bot/handlers/help.py`) renders the same descriptions. Full suite 389/389 green (380 baseline + 9 new), ruff clean.
- 2026-07-12 — review approved (Sonnet, zero findings); merged to main (done). Live menu UI check pending owner
