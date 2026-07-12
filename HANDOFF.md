# Handoff

State of the build as of 2026-07-10. Read `docs/2026-07-04-einbuergerungstest-trainer-design.md` for *what* is being built and `docs/issues/` for per-issue specs — this file is only the *where we are / how to continue*.

## How the work is run

Issues are executed with the **subagent-driven-development** skill: one implementer subagent per issue, a separate reviewer subagent (never the implementer), an optional tester/live-test for user-facing issues, branch-per-issue, merge to `main` only after review (+ test) passes. Durable progress lives in `.superpowers/sdd/progress.md` (git-ignored) — trust it and `git log` over memory. Per-issue reports are in `.superpowers/sdd/reports/`.

Local tickets in `docs/issues/NN-*.md` mirror the GitHub issues and carry a `status:` frontmatter field plus a Status log.

## Issue status

| # | Issue | State |
|---|---|---|
| 1 | Walking skeleton | **merged to main** |
| 3 | Catalog ingestion (460 Q + images) | **merged to main** |
| 4 | Content generation (translations + explanations) | **merged to main** (4a + hint rework) |
| 4b | DB tables + seed for translations/explanations | **merged to main** (migration 0004, `pipelines/seed_content.py`) — landed with #5 |
| 5 | Bot onboarding + practice loop | **merged to main** — live test PASSED on @GermanoidBot |
| 6 | Translations display (blockquote + toggle + API) | **merged to main** |
| 7 | SRS scheduler (SM-2-lite) + `/timetravel` | **merged to main** |
| 8 | "Why?" button (pre-generated explanations) | **merged to main** |
| 9 | Exam simulation (33 Q, 60-min, result card, share) | **merged to main** |
| 2 | AWS Lightsail deploy | **deferred** by owner (infra) |
| 10, 11 | Mini App dashboard + practice/exam | **merged to main** (2026-07-12 run) |
| 12, 13 | Feedback channel, housekeeping (`/delete_me`, reminders) | **merged to main** (2026-07-12 run) |
| 15 | Random practice order + option shuffle (image-question exception) | **merged to main** (2026-07-12 run) |
| 16 | Mini App settings screen | **merged to main** (2026-07-12 run) |
| 17–20, 22 | UX run: command menu + /help, exam framing/exit, localization polish, retention surfacing, exam review mode | **merged to main** (2026-07-12 UX run, from `docs/2026-07-12-ux-review.md`) |
| 23, 24 | Topic taxonomy, habit loop | **parked, owner-gated** (content decisions / brainstorming needed) |
| 14 | Enable CI/CD | **deferred** — needs `workflow` OAuth scope (see below) |

Migration chain is linear `0001..0010`. `main` carries all of 1/3/4/4b/5–13/15–20/22. Everything through issue 9 (`d7c9e64`) is on origin; **both 2026-07-12 runs (~48 commits: issues 15/10/11/12/13/16, the UX run 17–20/22, and fixes) are local — not yet pushed** (push is the owner's call).

Final whole-branch reviews (opus): all three — `7fd75f7..d7c9e64`, the Mini App run, and the UX run (`3cbf1e2..HEAD`) — **coherent & ready, no Critical**. Each run's single Important was fixed on `main` (mastery label; exam-review keyboard wipe) plus the recommended negative-page guard. All deferred Minors triaged non-blocking (list in `.superpowers/sdd/progress.md`); notable follow-ups: gate or drop the unauthenticated `GET /api/questions/{id}` (returns `correct_index`) before/with the deploy; the deploy runbook must `npm run build` in `webapp/` before `docker compose up` (Caddy serves the git-ignored `webapp/dist`); owner product call pending on whether the exam-review payload should include question translations.

Controller-verified on final `main` (2026-07-12): pytest 456/456, ruff clean, vitest 75/75, `tsc && vite build` clean, Playwright e2e 2/2 (incl. the new exam-framing step), migration head 0010, and a live API smoke against the running bot/API (cold-start dashboard signals, settings round-trip, shuffled practice, full 33-question exam → result → review endpoint with explanations, 410/409/401 paths).

## Bot / live-test setup (no deployment needed)

The bot runs on **long polling** locally — no server/webhook/deploy. `.env` (git-ignored) holds a real `BOT_TOKEN` for **@GermanoidBot**. To run a live session:

1. `docker compose up -d db` (Postgres), then `.venv/bin/python -m alembic upgrade head`.
2. Seed: `.venv/bin/python -m pipelines.seed` (460 questions) + `.venv/bin/python -m pipelines.seed_content` (1380 translations + 1840 explanations). **The test suite's `db_engine` fixture wipes all rows, so re-seed after any `pytest` run before a live test.**
3. Start polling: `.venv/bin/python -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000` (ENV=dev + real token → auto long-polls). aiogram's app logger isn't wired to uvicorn's handler by default; a `logging.basicConfig(INFO)` runner shows `Run polling for bot @GermanoidBot` + per-update logs.

Live tests done: #5 (onboarding + practice + image questions), and the combined #6/#7/#8/#9 pass (translations blockquote, Why explanations, `/timetravel`, `/exam`).

## To resume

All planned build issues are done. Remaining: **#2** (Lightsail deploy) and **#14** (CI) — both owner-deferred. Owner decisions/actions pending:

1. **Push** the 2026-07-12 run to origin (local `main` is ~25 commits ahead; no workflow files included).
2. **Live checks, batched** (bot + Mini App on @GermanoidBot; re-seed DB first — see below): (a) #15 randomization: a placeholder image question renders options 1–4 unshuffled, a text question arrives shuffled, exam still scores right; (b) #10/#11 Mini App: set `WEBAPP_URL` (needs a deployed/tunneled HTTPS URL) → menu button opens the app → dashboard/practice/exam full pass; (c) #12: create the private admin group, set `FEEDBACK_CHAT_ID`, send /feedback + a Mini App form submission; (d) #13: set a `/reminder` time and verify arrival (Berlin wall-clock).
3. **File GitHub issues for #15/#16** (local tickets say `github: not filed yet`).
4. Mini App e2e locally: `cd webapp && npm run test:e2e` (seeds the DB itself; needs Docker Postgres + `npx playwright install chromium` once).

Recommended follow-up from the final review (not a blocker): **HTML-safety hardening** — exam/onboarding/answer-reveal paths send text unescaped under HTML parse mode. Inert today (0 HTML-special chars across all current content), but a future catalog import containing `<`/`&` would cause a `TelegramBadRequest` on send (which `try_edit` does NOT swallow). Cheap fix: `html.escape` the two shared formatters, or add an ingest-time HTML-safety assertion to the content validation.

## Non-obvious gotchas

- **No `.github/workflows/` on `main`.** Pushing workflow files needs a `workflow` OAuth scope the owner deferred; the working CI config is parked at `.github/ci.yml.disabled`. Re-enabling = issue #14 (`gh auth refresh -h github.com -s workflow`, then `git mv`). Don't reintroduce a workflow file into a commit or the push to `main` will be rejected.
- **No PII / no `Co-Authored-By` trailers** in commits — anonymize any owner-provided example before committing (a real Telegram ID leaked once and required history rewrite).
- **Content (re)generation lives in `pipelines/`**: `swarm_chunks.py` + `merge_swarm.py` (full translations+explanations via ~40 Haiku workers) and `rework_hints.py` (hint-only rework: image templates + hand-authored `ANCHOR_OVERRIDES`); both refuse to write on any coverage/injection problem. Russian workers must use guillemets « » not embedded `"` (JSON breakage). Design: `docs/2026-07-08-hint-rework-design.md`.
- **A harness may drop a stray `AGENTS.md`** (a copy of the coding guidelines) into the tree mid-run — it's an artifact, not project content; don't commit it. Stage files explicitly, never `git add -A`.
- Anthropic-side **rate/session limits and the safety classifier** intermittently block Bash/agent dispatch mid-run — retry after a pause; resume interrupted subagents via SendMessage (their working tree survives).
- Tests + ruff run via `.venv/bin/python -m pytest` / `.venv/bin/ruff` (no `uv` on this machine).
