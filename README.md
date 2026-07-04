# Einbürgerungstest Trainer

Telegram bot + API to help people prepare for the German naturalization
("Einbürgerungstest") exam. See `docs/2026-07-04-einbuergerungstest-trainer-design.md`
for the full design.

This is the **walking skeleton**: scaffold, Docker Compose (app + Postgres +
Caddy), Alembic migrations, and a bot that replies to `/start`. Practice
questions, SRS, Mini App, etc. land in later issues.

## 5-minute setup (Docker Compose)

1. **Copy the env file:**

   ```bash
   cp .env.example .env
   ```

   Leave `BOT_TOKEN` as the placeholder if you just want the API/DB stack up
   (the app starts fine and logs a warning instead of polling Telegram). To
   actually talk to the bot, get a real token from
   [@BotFather](https://t.me/BotFather) and put it in `.env`.

2. **Bring everything up:**

   ```bash
   docker compose up --build
   ```

   This starts Postgres, runs Alembic migrations, starts the API (with the
   bot on long-polling since `ENV=dev`), and starts Caddy in front of it.

3. **Check it's alive:**

   ```bash
   curl http://localhost/healthz
   # {"status": "ok", "db": "ok"}
   ```

4. **Talk to the bot** (if you set a real `BOT_TOKEN`): open a chat with
   your bot in Telegram and send `/start`.

5. **Tear down:**

   ```bash
   docker compose down
   ```

   Add `-v` to also drop the Postgres volume.

## Local dev without Docker (for the app itself)

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env   # DATABASE_URL here points at localhost

docker compose up -d db   # just the database
alembic upgrade head

uvicorn backend.api.main:app --reload
```

## Tests & lint

```bash
source .venv/bin/activate
ruff check .
pytest
```

Tests never touch the network or a real Postgres — Telegram calls are
intercepted via a fake aiogram session, and the DB connectivity check used
by `/healthz` is swapped out via FastAPI dependency overrides.

## Layout

```
backend/
  bot/     # aiogram handlers + Bot/Dispatcher factories
  api/     # FastAPI app: /healthz, /tg/webhook (dev uses long-polling instead)
  core/    # settings, DB engine — shared by bot and api
migrations/  # Alembic
content/     # versioned catalog data (populated in a later issue)
pipelines/   # ingestion/generation scripts (populated in a later issue)
```

One process runs both surfaces: in dev the bot long-polls Telegram from
inside the same FastAPI process; in prod the same handlers are driven by the
`/tg/webhook` route instead. Webhook *registration* against a public URL is
set up in the deploy issue — the route here is real but unused until then.
