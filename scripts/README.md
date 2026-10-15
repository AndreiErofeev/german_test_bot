# Dev scripts

On `development` only. Never merge them into `main`.

- `dev-telegram.sh`: runs the local stack inside real Telegram with a dev bot. Put the dev bot's token in the local `.env` as `BOT_DEV_TOKEN`, never the prod token. Needs `cloudflared`. The dev bot polls from your machine. Vite serves the Mini App through a Cloudflare quick tunnel (HTTPS), and the app points the dev bot's menu button at the tunnel URL. The backend is on :8020, so a plain dev server on :8000 can still run.
- `dev-emulator.sh`: runs the local stack against a Telegram emulator, with no Telegram account. See `tg_emulator/README.md`.

One bot token cannot serve a webhook and polling at the same time. If a local token has a webhook set (for example the prod token), the app logs an error and does not poll.
