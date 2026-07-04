---
id: 1
title: "Walking skeleton: scaffold, Docker Compose, bot answers /start"
github: https://github.com/AndreiErofeev/german_test_bot/issues/1
status: in progress
agent_model: sonnet
blocked_by: []
branch: issue-1-walking-skeleton
---

## What to build
Monorepo scaffold per the design doc (docs/2026-07-04-einbuergerungstest-trainer-design.md §4): FastAPI app with aiogram bot (long-polling in dev, webhook route for prod), Postgres via Docker Compose, Caddy in the compose file, Alembic migrations infra, CI running lint + pytest. The bot answers /start with a static greeting. Healthcheck endpoint responds.

**Agent: Sonnet.**

## Acceptance criteria
- [ ] `docker compose up` brings up app + Postgres + Caddy locally
- [ ] Bot replies to /start in Telegram (long-polling dev mode, token via .env)
- [ ] /healthz returns 200 with DB connectivity check
- [ ] Alembic migration runs on startup; CI (lint + pytest) green
- [ ] README with 5-minute setup instructions

## Blocked by
None - can start immediately

## Status log

- 2026-07-04 — ticket created (ready)
- 2026-07-04 — implementation started (in progress)
