# Handoff

State of the build as of 2026-07-09. Read `docs/2026-07-04-einbuergerungstest-trainer-design.md` for *what* is being built and `docs/issues/` for per-issue specs — this file is only the *where we are / how to continue*.

## How the work is run

Issues are executed with the **subagent-driven-development** skill: one implementer subagent per issue, a separate reviewer subagent (never the implementer), an optional tester subagent for user-facing issues, branch-per-issue, merge to `main` only after review (+ test) passes. Durable progress lives in `.superpowers/sdd/progress.md` (git-ignored) — trust it and `git log` over memory. Per-issue reports are in `.superpowers/sdd/reports/`.

Local tickets in `docs/issues/NN-*.md` mirror the GitHub issues and carry a `status:` frontmatter field plus a Status log. **Status on `main` is stale for any issue whose branch isn't merged** — the branch has the live status.

## Issue status

| # | Issue | State |
|---|---|---|
| 1 | Walking skeleton | **merged to main** |
| 3 | Catalog ingestion (460 Q + images) | **merged to main** |
| 4 | Content generation (translations + explanations) | **merged to main** — 4a done + hint rework signed off; **4b (DB migration + seed) still deferred**, lands with #5 |
| 5 | Bot onboarding + practice loop | code **approved**, on branch `issue-5-bot-practice-loop`, **merge held on live-test stage (needs bot token)** |
| 6, 8 | Translations display, "Why?" button | **ready** — unblocked by #4 |
| 7, 9,10,11,12,13 | SRS, exam, Mini App ×2, feedback, housekeeping | not started — blocked by #5 (and each other; see ticket `blocked_by`) |
| 2 | AWS Lightsail deploy | **deferred** by owner (infra) |
| 14 | Enable CI/CD | **deferred** — needs `workflow` OAuth scope (see below) |

`issue-5-bot-practice-loop` is pushed to GitHub but **not** merged; `main` head is the issue-4 merge.

## The gate blocking everything

**Bot token** → unblocks #5 live test + merge (then #7, #9, #10, #11, #12, #13). Owner runs @BotFather `/newbot`, puts `BOT_TOKEN=...` in `.env` (git-ignored). Then a tester subagent runs a live onboarding+practice session incl. image questions.

Open decision: #5's live test was owner-marked *required*. If a bot isn't wanted now, #5 can be merged with the live test deferred (like #2), unblocking 6 of 7 remaining issues — owner's call.

## To resume

**#6 and #8 can start now** (only depended on #4). **#5** needs the bot-token gate above (or an owner call to defer its live test); it also carries **4b** (migration + seed for `question_translations`/`explanations`). Dispatch the next `ready` issue's implementer per the SDD skill, respecting `blocked_by`. Recommended order: (6, 8) now; then once the gate clears 5 → 7 → 9 → 10 → (11, 12) → 13, then the final whole-branch review (opus). Carry-over Minors for that final review are in `.superpowers/sdd/progress.md` (issue #5: attempt-loss-on-commit-failure comment, race-test coverage note, empty-pool test; issue #4: one Turkish injection-pattern adverb-insertion gap).

## Non-obvious gotchas

- **No `.github/workflows/` on `main`.** Pushing workflow files needs a `workflow` OAuth scope the owner deferred; the working CI config is parked at `.github/ci.yml.disabled`. Re-enabling = issue #14 (`gh auth refresh -h github.com -s workflow`, then `git mv`). Don't reintroduce a workflow file into a commit or the push to `main` will be rejected.
- **No PII / no `Co-Authored-By` trailers** in commits — anonymize any owner-provided example before committing (a real Telegram ID leaked once and required history rewrite).
- **Content (re)generation lives in `pipelines/`**: `swarm_chunks.py` + `merge_swarm.py` (full translations+explanations via ~40 Haiku workers) and `rework_hints.py` (hint-only rework: image templates + hand-authored `ANCHOR_OVERRIDES`); both refuse to write on any coverage/injection problem. Russian workers must use guillemets « » not embedded `"` (JSON breakage). Design: `docs/2026-07-08-hint-rework-design.md`.
- Anthropic-side **rate/session limits and the safety classifier** intermittently block Bash/agent dispatch mid-run — retry after a pause; resume interrupted subagents via SendMessage (their working tree survives).
- Tests + ruff run via `.venv/bin/python -m pytest` / `.venv/bin/ruff` (no `uv` on this machine).
