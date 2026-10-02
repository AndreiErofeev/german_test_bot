---
id: 2
title: "Deploy to a VPS (prod webhook mode)"
github: https://github.com/AndreiErofeev/german_test_bot/issues/2
status: in test
agent_model: sonnet
blocked_by: [1]
branch: issue-2-vps-deploy
---

## What to build
Production deploy on the owner's VPS (changed from Lightsail, 2026-10-02): Docker Compose prod override, Caddy TLS, bot in webhook mode with a secret token, nightly `pg_dump`. Runbook: `deploy/README.md`.

Host details (address, ssh alias, public host name) stay in the git-ignored `.env` files only.

Owner decisions (2026-10-02):
- Another service owns :443 on the VPS. HTTPS is on **:8443**; :80 serves ACME HTTP-01 and redirects.
- Free wildcard-DNS host name for now. Switch to an own domain later by changing `PUBLIC_HOST`/`WEBAPP_URL`/`WEBHOOK_URL` in the server `.env`.
- @GermanoidBot is the prod bot. Local dev needs a separate dev bot token.
- Backups: local nightly dumps, 14 days. S3 offsite later.

## Acceptance criteria
- [ ] Bot answers /start in production via webhook (no polling) — webhook registered, no delivery errors; owner tap-through pending
- [x] HTTPS via Caddy with valid cert; webhook secret token validated
- [x] Nightly `pg_dump` (local, not S3, per owner) — verified once, `pg_restore --list` reads it
- [x] Documented deploy/update procedure (`deploy/deploy.sh`, `deploy/README.md`)

## Follow-ups
- S3 offsite copy of the dumps.
- Server hardening, owner-gated (affects SSH access and the VPNs on the box): SSH key-only root login, reboot into the installed kernel, host firewall.

## Status log

- 2026-07-04 — ticket created (not started)
- 2026-10-02 — retargeted from Lightsail to the owner's VPS; deployed and verified (TLS, redirect, 401s, closed ports, webhook, menu button, backup); waiting for the owner's /start tap-through
