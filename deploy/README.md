# Deploy (issue #2)

Prod runs on a VPS with Docker Compose: `app` (FastAPI + bot webhook), `db` (Postgres, not published), `caddy` (TLS + the built Mini App).

Port 443 on the VPS belongs to another service. HTTPS is on **8443** (Telegram webhooks support it). Port 80 serves the ACME challenge and redirects to HTTPS.

Do not put the server's address, host alias or public host name in git. They live in the git-ignored `.env` files only.

## One-time setup

1. In the local `.env`, set `DEPLOY_HOST=<ssh host alias>`.
2. Run `ssh <host> 'bash -s -- <public-host>' < deploy/setup-server.sh`. This installs Docker, creates `/opt/german_test_bot/.env` with generated secrets, and installs the nightly backup cron.
3. Add the prod `BOT_TOKEN` to `/opt/german_test_bot/.env` on the server.
4. Run `deploy/deploy.sh`.
5. Seed the content once, and again after content changes:
   `ssh <host> 'cd /opt/german_test_bot && docker compose -f docker-compose.yml -f docker-compose.prod.yml exec app sh -c "python -m pipelines.seed && python -m pipelines.seed_content"'`

## Update

Commit, then run `deploy/deploy.sh`. It ships only the committed `HEAD`, rebuilds, and restarts. It does not touch the server's `.env`. Migrations run at app start.

## Checks

- `https://<public-host>:8443/healthz` returns OK with a valid certificate.
- The bot answers `/start`. On startup the app registers the webhook (`WEBHOOK_URL`) with `WEBHOOK_SECRET`.
- Backups: `/var/backups/german_test_bot/*.dump` (14 days). Restore: `pg_restore --clean -U app -d german_test_bot` inside the `db` container.

## Local dev after go-live

One bot token cannot serve a webhook and polling at the same time. Put a separate dev bot's token in the local `.env` as `BOT_DEV_TOKEN` and run `scripts/dev-telegram.sh` (needs `cloudflared`). If a local token has a webhook set, the app logs an error and does not poll. To test without Telegram, run `scripts/dev-emulator.sh` (see HANDOFF.md).
