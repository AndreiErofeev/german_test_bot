# Handoff

Where the build is and how to continue. What is built: `docs/2026-07-04-einbuergerungstest-trainer-design.md`. Open work: GitHub issues. History: `git log`. Deleted docs and tickets are in git history: `git log --all -- docs/<name>`.

## How the work is run

- **Tracker:** GitHub issues only (since 2026-10-15). Labels: `ready` / `blocked` for triage, `model:*` for the agent model. Close an issue when its branch merges.
- **Issue numbers:** until 2026-10-15 the tickets were local files (`docs/issues/NN-*.md`). Code comments, commit messages and old docs cite those local numbers (for example "issue #32" = manual marking). GitHub issues from #15 on are different tickets; each one names its old local number. To read an old local ticket: `git log --all -- 'docs/issues/NN-*'`.
- One branch per issue. The implementer never reviews or tests its own work. A reviewer checks each change. User-facing changes also get a `qa-tester` run in the emulator (`.claude/agents/qa-tester.md`, local and untracked).

## Current state

- v1 is live on the owner's VPS since 2026-10-02 (@GermanoidBot). Runbook and security: `deploy/README.md`.
- Open work: `gh issue list`. Parked, owner-gated: #15 (topic taxonomy), #16 (habit loop). #21 lists QA observations that are not spec yet.

## Owner actions pending

- Feedback admin group: create the private group, add the bot, set `FEEDBACK_CHAT_ID` on the prod server, test `/feedback`.
- Reminder on prod: set a `/reminder` time and check that it arrives at that Berlin hour.
- Server hardening and the S3 copy of the dumps (`deploy/README.md`, "Open follow-ups").
- Triage the QA observations in #21.

## Parked refactors (architecture review, 2026-10-02)

An architecture review found no refactor worth doing now. Do not propose these again before their trigger:

| Candidate | Verdict | Do it when |
|---|---|---|
| Practice turn: one core `record_practice_answer` (like `record_exam_answer`) | later | a feature adds a step to every practice answer (e.g. in-flow feedback from #16) |
| Exam session: core `open_exam` / `start_exam` / `last_finished_exam` | later, small slice | the next exam lifecycle change (e.g. #18 U13 stable perms) |
| Question presentation module | full version: no (shallow) | only move `translations_enabled` + the `{en,ru,tr}` set into core, with the Practice turn or a 4th language |
| Typed Mini App contract (response models + generated TS) | no | CI is on (#14), or backend/frontend work lands separately; 0 drift in 20 types today |
| One bot question sender (photo/caption block ×3) | later | bundle with whichever change rewrites the 3 send sites |
| One source for the exam format numbers | no | format is stable; `readiness.py` re-declares 33/17 (harmless) |

## Non-obvious gotchas

- **Branches:** `main` = what prod runs. `development` = `main` + dev-only tooling (e.g. `scripts/dev-telegram.sh`). `.github/workflows/cascade-main-to-development.yml` merges every push to `main` into `development`; a conflict fails the job, so resolve it locally. Merge dev-only work into `development`, everything else into `main`.
- **Workflows:** the gh token has the `workflow` scope since 2026-10-02. CI (`ci.yml`) runs on every branch push, not on `pull_request` (a same-repo PR shows the push run; this halves minutes on a private repo).
- **pytest deletes all rows** in the local database. Only one agent may use Postgres at a time. Seed again before a live test (`README.md`).
- **Telegram test environment is a dead end (2026-10-02).** Test numbers `99966XYYYY` + code `XXXXX` give "invalid code" in Telegram Desktop and both web clients (all 3 DCs; public reports since 2021). The owner won't use a real number or share their account.
- **Live bot tests use the Telegram emulator, which is on `development` only** (`scripts/dev-emulator.sh`, chat at http://localhost:8090; details in `scripts/tg_emulator/README.md` on `development`). A feature branch starts from `main` and has neither the emulator nor the `BOT_API_BASE` hook, so the tester tests a throwaway merge: `git checkout -b test/<issue> development && git merge --no-edit <issue>`, then runs the script and clicks through with the Chrome extension or Playwright (`/_emu/click` and `/_emu/send` skip ahead). Never commit on the test branch: fix on `<issue>`, then merge it into a new test branch. Delete the test branch after the test; merge `<issue>` into `main` as usual. One tester at a time (one DB, fixed ports, no worktrees). Real-Telegram rendering still needs the owner's taps on the dev bot (`scripts/dev-telegram.sh`).
- **No PII / no `Co-Authored-By` trailers** in commits — anonymize any owner-provided example before committing (a real Telegram ID leaked once and required history rewrite).
- **Content (re)generation lives on branch `content-pipeline`** (`merge_swarm.py`, `rework_hints.py`, `test_generated_content.py` were removed from `main` on 2026-12-17): `swarm_chunks.py` + `merge_swarm.py` (full translations+explanations via ~40 Haiku workers) and `rework_hints.py` (hint-only rework: image templates + hand-authored `ANCHOR_OVERRIDES`); both refuse to write on any coverage/injection problem. Worker prompts: `pipelines/prompts/`. Russian workers must use guillemets « » not embedded `"` (JSON breakage). Details: `content/README.md`.
- **A harness may drop a stray `AGENTS.md`** (a copy of the coding guidelines) into the tree mid-run — it's an artifact, not project content; don't commit it (seen again 2026-10-15). Stage files explicitly, never `git add -A`.
- Anthropic-side **rate/session limits and the safety classifier** intermittently block Bash/agent dispatch mid-run — retry after a pause; resume interrupted subagents via SendMessage (their working tree survives).
- Tests + ruff run via `.venv/bin/python -m pytest` / `.venv/bin/ruff` (no `uv` on this machine).
