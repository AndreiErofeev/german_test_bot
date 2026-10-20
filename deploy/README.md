# Deploy (issue #2)

Prod runs on a VPS with Docker Compose: `app` (FastAPI + bot webhook), `db` (Postgres, not published), `caddy` (TLS + the built Mini App).

Port 443 on the VPS belongs to another service. HTTPS is on **8443** (Telegram webhooks support it). Port 80 serves the ACME challenge and redirects to HTTPS.

Do not put the server's address, host alias or public host name in git. They live in the git-ignored `.env` files only.

## One-time setup

1. In the local `.env`, set `DEPLOY_HOST=<ssh host alias>`.
2. Run `ssh <host> 'bash -s -- <public-host>' < deploy/setup-server.sh`. This installs Docker, creates `/opt/german_test_bot/.env` with generated secrets, and installs the nightly backup cron.
3. Add the prod `BOT_TOKEN` to `/opt/german_test_bot/.env` on the server.
   Optional: set `ADMIN_USER_ID` there to your personal Telegram user id (a number). Only this user can open `/admin` (usage stats). Empty = no admin menu for anyone. Restart the app after a change.
4. Run `deploy/deploy.sh`.
5. Seed the content once, and again after content changes:
   `ssh <host> 'cd /opt/german_test_bot && docker compose -f docker-compose.yml -f docker-compose.prod.yml exec app sh -c "python -m pipelines.seed && python -m pipelines.seed_content"'`

## Update

Commit, then run `deploy/deploy.sh [revision]` (default `HEAD`). It ships only committed files, rebuilds, and restarts. It does not touch the server's `.env`. Migrations run at app start. A deploy that passes `verify.sh` is added to the server's `DEPLOYS` file.

## Rollback

`deploy/rollback.sh [revision]` redeploys the given revision, or the newest verified deploy in `DEPLOYS` that is not the current one, then runs `verify.sh`. It does not downgrade the database; it warns when `migrations/` differs.

## Caching

`index.html` and the SPA fallback send `Cache-Control: no-cache`, and `/assets/*` (hashed Vite files) sends `public, max-age=31536000, immutable`. Without this, the Telegram WebView kept an old `index.html` by heuristic caching after a deploy and so kept the old build.

## Checks

- `deploy/deploy.sh` ends with `deploy/verify.sh [revision]`. Exit 0 = all checks pass. It checks: `REVISION` on disk; the running app's `/version`; `/healthz`; `Cache-Control` of `index.html` and of a hashed asset; the menu button URL (equals `WEBAPP_URL`, host is `PUBLIC_HOST`, not a tunnel); the webhook URL. On success it prints the Mini App URL.
- `/version` returns the deployed SHA. Caddy serves it to private IPs only; others get 404. `verify.sh` calls it over loopback on the server.
- A local run with the prod token can repoint the menu button. Only `verify.sh` shows it.
- Caddy writes an access log to the container log: `docker compose logs caddy`.
- `https://<public-host>:8443/healthz` returns OK with a valid certificate.
- The bot answers `/start`. On startup the app registers the webhook (`WEBHOOK_URL`) with `WEBHOOK_SECRET`.
- Backups: `/var/backups/german_test_bot/*.dump` (14 days). Restore: `pg_restore --clean -U app -d german_test_bot` inside the `db` container.

## Security

- Postgres is not published outside the Docker network.
- `POSTGRES_PASSWORD` is required, and `WEBHOOK_SECRET` must be random: prod refuses to start with the shipped default secret. `setup-server.sh` generates both.
- The app container runs as a non-root user. `.dockerignore` keeps `.env` files out of the images.
- Caddy sends HSTS and `X-Content-Type-Options: nosniff`.
- Checked from outside on 2026-10-02: valid Let's Encrypt certificate; HTTP redirects to HTTPS on 8443; `/api` and `/tg/webhook` return 401 without auth; ports 5432, 8000 and 2019 are closed; the webhook is registered with no delivery errors; the menu button opens the Mini App; the nightly backup ran and `pg_restore --list` reads it.

## Open follow-ups

- S3 offsite copy of the dumps.
- Server hardening, owner-gated (it affects SSH access and the VPNs on the box): SSH key-only root login, reboot into the installed kernel, host firewall.

## Local dev after go-live

One bot token cannot serve a webhook and polling at the same time. Use a separate dev bot token locally (`BOT_DEV_TOKEN` in the local `.env`). The prod token is only in the server's `.env`. A PreToolUse hook (`.claude/hooks/prod-secrets-guard.py`) blocks agent commands that read it, except bare calls of `deploy/deploy.sh`, `verify.sh` and `rollback.sh`. If the local token has a webhook set, the app logs an error and does not poll. On `development`, `scripts/README.md` explains local runs against Telegram or the emulator.
