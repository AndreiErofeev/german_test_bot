# Einbürgerungstest Trainer

[![CI](https://github.com/AndreiErofeev/german_test_bot/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/AndreiErofeev/german_test_bot/actions/workflows/ci.yml)

A Telegram bot and Telegram Mini App that help people prepare for the German
naturalization test ("Einbürgerungstest"): all 460 official BAMF questions,
EN/RU/TR translations, pre-generated explanations, spaced repetition, exam
simulation and a dashboard. v1 is live since 2026-10-02 as @GermanoidBot.

- Spec: `docs/2026-07-04-einbuergerungstest-trainer-design.md`
- Current state, owner actions, gotchas: `HANDOFF.md`
- Open work: GitHub issues
- Prod deploy and security: `deploy/README.md`
- Catalog, translations, explanations, hints: `content/README.md`

## Layout

```
backend/
  bot/       aiogram handlers (long polling in dev, webhook in prod)
  api/       FastAPI: REST for the Mini App, /tg/webhook, /healthz
  core/      shared logic: models, SRS, exam, dashboard, i18n, settings
webapp/      Mini App: React + Vite + TypeScript (Vitest, Playwright e2e)
content/     validated catalog, images, translations, explanations (JSON)
pipelines/   ingestion, content generation, seeding; prompts/ = swarm worker prompts
migrations/  Alembic
deploy/      prod Compose override, Caddy, deploy and backup scripts
tests/       pytest suite
docs/        spec, competitor research
```

On the `development` branch, `scripts/` adds dev-only tools (`scripts/README.md` there).

One process runs both surfaces. In dev the bot long-polls Telegram from inside
the FastAPI process. In prod the same handlers run through `/tg/webhook`.

## Local development

Needs Python 3.11+, Docker and Node.

```bash
python3.11 -m venv .venv
.venv/bin/pip install -e ".[dev]"
cp .env.example .env                          # DATABASE_URL points at localhost

docker compose up -d db                       # Postgres only
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m pipelines.seed            # 460 questions
.venv/bin/python -m pipelines.seed_content    # 1380 translations + 1840 explanations
.venv/bin/python -m uvicorn backend.api.main:app --reload
```

With the placeholder `BOT_TOKEN`, the app runs API-only and logs a warning. To
talk to a bot locally, use a separate dev bot token: one token cannot serve the
prod webhook and local polling at the same time, and the app does not poll a
bot that has a webhook set.

### Full stack in Docker

Caddy serves the Mini App from `webapp/dist`, so build it first:

```bash
(cd webapp && npm ci && npm run build)
docker compose up --build        # db + app (runs migrations) + Caddy on :80
curl http://localhost/healthz    # {"status": "ok", "db": "ok"}
```

Seed the database once (see above). `docker compose down -v` also deletes the
Postgres volume.

## Tests

```bash
.venv/bin/ruff check .
.venv/bin/python -m pytest
(cd webapp && npm test)            # Vitest
(cd webapp && npm run test:e2e)    # Playwright
(cd webapp && npm run screenshots) # every screen x colour x light/dark
```

**Caution:** pytest uses the database in `DATABASE_URL` and deletes all its
rows. Seed again before a live test.

- pytest sends Telegram calls to a fake aiogram session; no network.
- The e2e run needs Docker Postgres and `npx playwright install chromium`
  (again after a Playwright upgrade). It seeds the database itself and resets
  only its own test user.
- `npm run screenshots` has the same needs as the e2e run. It writes PNGs to
  `webapp/e2e-screenshots/` (gitignored) and one contact sheet per screen and
  scheme to `webapp/e2e-screenshots/sheets/`. It fails when a coloured screen
  still shows a Telegram theme colour.
- CI (`.github/workflows/ci.yml`) runs the same checks on every branch push:
  ruff, Alembic, pytest on Postgres 16, vitest, `npm run build`.
