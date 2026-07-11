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
| 10, 11 | Mini App dashboard + practice/exam | not started |
| 12, 13 | Feedback channel, housekeeping (`/delete_me`, reminders) | not started |
| 15 | Random practice order + option shuffle (image-question exception) | not started — blocks #11 |
| 16 | Mini App settings screen | not started — blocked by #10, #13 |
| 14 | Enable CI/CD | **deferred** — needs `workflow` OAuth scope (see below) |

Migration chain is linear `0001..0007`. `main` head carries all of 1/3/4/4b/5/6/7/8/9. **These merges are local — not yet pushed to origin** (push is the owner's call; see below).

Final whole-branch review (opus, `7fd75f7..HEAD`): **coherent & mergeable as-is, no must-fix.** All carry-over Minors triaged as deferrable (list in `.superpowers/sdd/progress.md`).

## Bot / live-test setup (no deployment needed)

The bot runs on **long polling** locally — no server/webhook/deploy. `.env` (git-ignored) holds a real `BOT_TOKEN` for **@GermanoidBot**. To run a live session:

1. `docker compose up -d db` (Postgres), then `.venv/bin/python -m alembic upgrade head`.
2. Seed: `.venv/bin/python -m pipelines.seed` (460 questions) + `.venv/bin/python -m pipelines.seed_content` (1380 translations + 1840 explanations). **The test suite's `db_engine` fixture wipes all rows, so re-seed after any `pytest` run before a live test.**
3. Start polling: `.venv/bin/python -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000` (ENV=dev + real token → auto long-polls). aiogram's app logger isn't wired to uvicorn's handler by default; a `logging.basicConfig(INFO)` runner shows `Run polling for bot @GermanoidBot` + per-update logs.

Live tests done: #5 (onboarding + practice + image questions), and the combined #6/#7/#8/#9 pass (translations blockquote, Why explanations, `/timetravel`, `/exam`).

## To resume

Next unstarted issues: **#15** (randomization in core: random unseen-question order + option shuffle, never shuffling the 36 placeholder-numbered image questions — small, unblocked, and a blocker for #11), **#10, #11** (Mini App dashboard + practice/exam over REST — the question API already exposes `translation` + `explanation` via `?lang=`), then **#12** (feedback → admin group), **#13** (housekeeping: `/delete_me`, opt-in reminders), **#16** (Mini App settings, after #10 + #13). Tickets #15/#16 exist locally only — not filed on GitHub yet. **#2** (deploy) and **#14** (CI) are owner-deferred.

Recommended follow-up from the final review (not a blocker): **HTML-safety hardening** — exam/onboarding/answer-reveal paths send text unescaped under HTML parse mode. Inert today (0 HTML-special chars across all current content), but a future catalog import containing `<`/`&` would cause a `TelegramBadRequest` on send (which `try_edit` does NOT swallow). Cheap fix: `html.escape` the two shared formatters, or add an ingest-time HTML-safety assertion to the content validation.

## Non-obvious gotchas

- **No `.github/workflows/` on `main`.** Pushing workflow files needs a `workflow` OAuth scope the owner deferred; the working CI config is parked at `.github/ci.yml.disabled`. Re-enabling = issue #14 (`gh auth refresh -h github.com -s workflow`, then `git mv`). Don't reintroduce a workflow file into a commit or the push to `main` will be rejected.
- **No PII / no `Co-Authored-By` trailers** in commits — anonymize any owner-provided example before committing (a real Telegram ID leaked once and required history rewrite).
- **Content (re)generation lives in `pipelines/`**: `swarm_chunks.py` + `merge_swarm.py` (full translations+explanations via ~40 Haiku workers) and `rework_hints.py` (hint-only rework: image templates + hand-authored `ANCHOR_OVERRIDES`); both refuse to write on any coverage/injection problem. Russian workers must use guillemets « » not embedded `"` (JSON breakage). Design: `docs/2026-07-08-hint-rework-design.md`.
- **A harness may drop a stray `AGENTS.md`** (a copy of the coding guidelines) into the tree mid-run — it's an artifact, not project content; don't commit it. Stage files explicitly, never `git add -A`.
- Anthropic-side **rate/session limits and the safety classifier** intermittently block Bash/agent dispatch mid-run — retry after a pause; resume interrupted subagents via SendMessage (their working tree survives).
- Tests + ruff run via `.venv/bin/python -m pytest` / `.venv/bin/ruff` (no `uv` on this machine).
