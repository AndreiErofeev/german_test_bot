---
id: 1
title: "Walking skeleton: scaffold, Docker Compose, bot answers /start"
github: https://github.com/AndreiErofeev/german_test_bot/issues/1
status: done
agent_model: sonnet
blocked_by: []
branch: issue-1-walking-skeleton
---

## What to build
Monorepo scaffold per the design doc (docs/2026-07-04-einbuergerungstest-trainer-design.md §4): FastAPI app with aiogram bot (long-polling in dev, webhook route for prod), Postgres via Docker Compose, Caddy in the compose file, Alembic migrations infra, CI running lint + pytest. The bot answers /start with a static greeting. Healthcheck endpoint responds.

**Agent: Sonnet.**

## Acceptance criteria
- [x] `docker compose up` brings up app + Postgres + Caddy locally
- [ ] Bot replies to /start in Telegram (long-polling dev mode, token via .env) — verified via unit tests + reviewer; no real token in test env
- [x] /healthz returns 200 with DB connectivity check
- [x] Alembic migration runs on startup; CI (lint + pytest) green
- [x] README with 5-minute setup instructions

## Blocked by
None - can start immediately

## Status log

- 2026-07-04 — ticket created (ready)
- 2026-07-04 — implementation started (in progress)
- 2026-07-04 — implementation complete, handed off for review (in review). Scaffold, /healthz, /start, Alembic, Docker Compose, CI all in place and unit-tested; `docker compose up` itself could not be exercised live in the implementer's sandbox (no Docker daemon available there) — `docker compose config` resolves cleanly and the app/Alembic logic was verified by other means, but the tester stage should confirm a real `docker compose up`. See .superpowers/sdd/reports/issue-1-report.md for details.
- 2026-07-04 — in test (live compose smoke)
- 2026-07-04 — test passed (details in report)
- 2026-07-04 — done (merged to main)
