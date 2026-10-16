# Telegram emulator

Dev-only tooling, on `development` only. `scripts/dev-emulator.sh` runs the local stack against this emulator. You need no Telegram account, phone number or tunnel.

## What it does

- Fakes the Bot API methods that the bot calls. `BOT_API_BASE` points aiogram at it.
- Serves a Telegram-like private chat at http://localhost:8090.
- Opens the Mini App in a side panel with signed initData.
- Posts feedback to a second chat tab (a fake admin group).
- Rejects what Telegram rejects: unsupported HTML, too-long text, `callback_data` over 64 bytes, "message is not modified". A red banner on the page lists each rejection.

## Use

- Run `scripts/dev-emulator.sh` (Docker must run). Ctrl-C stops all.
- Ports: emulator 8090, API 8030, Vite 5180.
- Drive the page with the Chrome extension or Playwright. For long flows, use the page API: `GET /_emu/state`, `POST /_emu/send`, `POST /_emu/click` (see `server.py`).
- Back button: the page draws `‹ Back` (`#emu-back`) in the Mini App panel header when the app sends `web_app_setup_back_button`. A click sends `back_button_pressed` to the app. It hides on close and reload. Other `web_app_set*` events are only logged to the console.
- "method is not emulated" means a new Bot API method: add it to `METHODS` in `server.py`.
- State is in memory. A restart clears the chat, not the database.
- Real-Telegram rendering still needs a manual check on the dev bot (`scripts/dev-telegram.sh`).

## Known harness limits (QA run 2026-10-02)

- Scrolling does not work in the Mini App iframe. Workaround: open the Mini App URL in a second tab, 390 px wide.
- The Mini App panel does not reload when the user changes (for example after `/delete_me`), so it can show old data. Click ↻ to reload it.
- The `qa-tester` Write tool was blocked for `report.md`, although the hook allows `.superpowers/qa/`. Not checked again.
