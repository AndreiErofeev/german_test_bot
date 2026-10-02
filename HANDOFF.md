# Handoff

State of the build as of 2026-10-02. Read `docs/2026-07-04-einbuergerungstest-trainer-design.md` for *what* is being built and `docs/issues/` for per-issue specs — this file is only the *where we are / how to continue*.

## How the work is run

Issues are executed with the **subagent-driven-development** skill: one implementer subagent per issue, a separate reviewer subagent (never the implementer), an optional tester/live-test for user-facing issues, branch-per-issue, merge to `main` only after review (+ test) passes. Durable progress lives in `.superpowers/sdd/progress.md` (git-ignored) — trust it and `git log` over memory. Per-issue reports are in `.superpowers/sdd/reports/`.

Local tickets in `docs/issues/NN-*.md` mirror the GitHub issues and carry a `status:` frontmatter field plus a Status log. Done tickets are deleted (2026-10-02); read them from git history.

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
| 2 | VPS deploy (was Lightsail) | **live** (2026-10-02); owner /start tap-through pending — see the deploy paragraph below |
| 10, 11 | Mini App dashboard + practice/exam | **merged to main** (2026-07-12 run) |
| 12, 13 | Feedback channel, housekeeping (`/delete_me`, reminders) | **merged to main** (2026-07-12 run) |
| 15 | Random practice order + option shuffle (image-question exception) | **merged to main** (2026-07-12 run) |
| 16 | Mini App settings screen | **merged to main** (2026-07-12 run) |
| 17–20, 22 | UX run: command menu + /help, exam framing/exit, localization polish, retention surfacing, exam review mode | **merged to main** (2026-07-12 UX run, from `docs/2026-07-12-ux-review.md`) |
| 23, 24 | Topic taxonomy, habit loop | **parked, owner-gated** (content decisions / brainstorming needed) |
| 14 | Enable CI/CD | **deferred** — needs `workflow` OAuth scope (see below) |
| 25, 31, 27, 32, 33 | Competitor-parity run (2026-07-21) | **merged to main + pushed** — see the run paragraph below |
| 26 | Exam-result entry point (U1) | **merged to main + pushed** (2026-10-02) — see the #26 paragraph below |
| 28, 29, 30 | Remaining UX-cluster tickets | **not started** (tickets in `docs/issues/`) |

### Pre-deploy queue (ordered, 2026-07-20)

Order set after the "Leben in DE" competitor pass
(`docs/2026-07-19-competitor-and-ux-research.md` §1). Tickets #31/#32/#33 are new
from that pass and take priority over the earlier UX-cluster items, because they
sit in the first ten minutes of a new user's session — the question view — where
the market leader is currently better than us.

| Order | # | Why here |
|---|---|---|
| 1 | **25** — gate unauthenticated `GET /api/questions/{id}` | ✅ **done** — auth-gated (option a); leak closed |
| 2 | **31** — inline per-option translation | ✅ **done** — expander removed, translations inline; supersedes U15 in #30 |
| 3 | **27** — cap immediate practice repeat | ✅ **done** — last-served exclusion + single-pool fallback |
| 4 | **32** — manual marking + auto-mark settings | ✅ **done** — `question_marks` (0011), both auto-toggles default ON |
| 5 | **33** — browse mode | ✅ **done** — `GET /api/questions/browse`, stable order, prior-answer restore |
| 6 | **26** — exam-result entry point (U1) | ✅ **done** — "View last result" on the exam framing screen; `question_count` in the result payload |
| 7 | **28** — fix the Mastery widget (U3) | #33 makes an honest coverage count available first |
| 8 | **29** — humanize Readiness floor (U11) | |
| 9 | **30** — polish cluster (U4–U14, U16) | Last: broadest, least individually blocking |

### Competitor-parity run — 2026-07-21 (merged + pushed)

Sequential subagent-driven run of the top five queue items (25/31/27/32/33), each
via a fresh implementer + task reviewer (opus on the two large tasks #32/#33),
with fix loops. **All merged to `main` and pushed to `origin/main` (`15a2296`).**
This is the **first push to origin since `d7c9e64`** — origin now carries the full
2026-07-12, 2026-07-18, and this run (76 commits). No `.github/workflows/` in the
range, so the missing `workflow` scope did not block it.

New migration **0011** (`question_marks` + `users.auto_mark_wrong`/
`auto_unmark_correct`); chain linear through 0011, up/down round-trip verified on
real Postgres. New API: `GET /api/questions/browse`, `GET/POST/DELETE /api/me/marks`.
`GET /api/questions/{id}` is now auth-gated (was an unauthenticated `correct_index`
leak — verified closed against the live process).

Final verification on merged `main`: **pytest 537, ruff clean, vitest 109,
`tsc && vite build` clean, Playwright e2e 2/2**, migration 0011 up/down/up on real
PG, and a live uvicorn smoke confirming the new routes are registered + auth-gated.
DB re-seeded after the run (460 / 1380 / 1840).

Three pre-existing test-isolation bugs were found and fixed along the way (they
failed on a clean `main` because the local `.env` now sets `WEBAPP_URL` and the
clock rolled past midnight Berlin): `no_webapp_url` fixture in `test_exam.py`,
`fake_bot_token` added to the #25 auth test, and a wall-clock-independent seed in
`test_bot_scheduler.py`.

Deferred **Minor** follow-ups (none push-blocking; full list in
`.superpowers/sdd/progress.md`): #33 browse error state reuses the dashboard error
string ("Couldn't load dashboard" on the browse screen) — user-facing, wants a new
i18n key ×4; the `/api/questions/browse` vs `/{id}` route order in `main.py` is
load-bearing (documented there; a `{question_id:int}` converter would make it
order-independent); #32 `MarkedScreen` unmark swallows errors silently and
`mark_question` select-then-insert could 500 on truly-concurrent POSTs.

Migration chain is linear `0001..0010`. `main` carries all of 1/3/4/4b/5–13/15–20/22. Everything through issue 9 (`d7c9e64`) is on origin; **both 2026-07-12 runs (~48 commits: issues 15/10/11/12/13/16, the UX run 17–20/22, and fixes) plus the 2026-07-18 hardening run (9 commits) are local — not yet pushed** (push is the owner's call).

Final whole-branch reviews (opus): all three — `7fd75f7..d7c9e64`, the Mini App run, and the UX run (`3cbf1e2..HEAD`) — **coherent & ready, no Critical**. Each run's single Important was fixed on `main` (mastery label; exam-review keyboard wipe) plus the recommended negative-page guard. All deferred Minors triaged non-blocking (list in `.superpowers/sdd/progress.md`); notable follow-ups: gate or drop the unauthenticated `GET /api/questions/{id}` (returns `correct_index`) before/with the deploy; the deploy runbook must `npm run build` in `webapp/` before `docker compose up` (Caddy serves the git-ignored `webapp/dist`); owner product call pending on whether the exam-review payload should include question translations.

Controller-verified on final `main` (2026-07-12): pytest 456/456, ruff clean, vitest 75/75, `tsc && vite build` clean, Playwright e2e 2/2 (incl. the new exam-framing step), migration head 0010, and a live API smoke against the running bot/API (cold-start dashboard signals, settings round-trip, shuffled practice, full 33-question exam → result → review endpoint with explanations, 410/409/401 paths).

**2026-07-18 hardening run** (9 commits on `main`; 3 branches × separate impl/test/review sonnet subagents, one final all-up verifier — GREEN): fixed the 6 priority findings from the 2026-07-17 xhigh code review. (1) Bot exam answers now go through a shared `backend.core.exam.record_exam_answer` guard (also used by the API route, byte-identical HTTP behavior) — a stale-keyboard tap can no longer overwrite an answer, duplicate an Attempt, or fork the flow; (2) exam Start-confirm re-checks `bundesland` (post-`/delete_me` crash); (3) onboarding callbacks whitelist-validate before writing; (4) `format_question_text`/`format_answer_reveal` now `html.escape` (closes the HTML-safety follow-up below); (5) Mini App countdown-zero resync fires once per `expires_at` with a 5s retry instead of 1 Hz with option reshuffle; (6) `ExamReview` guards empty `items`. All regression tests were proven to fail on pre-fix `main`. Suites after the run: pytest 468/468, ruff clean, vitest 77/77, `tsc && vite build` clean. Lower-priority findings from the same review, still open: efficiency (streak loads full attempt history per dashboard call; reminder renders a full dashboard per due user; exam-review explanation N+1; `GET /api/exam/state` rebuilds the finalize summary each call), timeout-card parity for Mini-App-started exams, Settings screen's hardcoded Bundesland/translation-lang lists (drift risk), bare `int()` casts on callback data (forged-data crash before ack; practice answer fixed 2026-10-02, exam answer still open), and the feedback ForceReply matcher swallowing later-registered commands typed as a reply.

### Architecture review + bug fixes — 2026-10-02 (merged, pushed)

An architecture review (`/improve-codebase-architecture`, then one opus explorer per
candidate) found no refactor worth doing now. Parked, each with its trigger:

| Candidate | Verdict | Do it when |
|---|---|---|
| Practice turn: one core `record_practice_answer` (like `record_exam_answer`) | later | a feature adds a step to every practice answer (e.g. #24 in-flow feedback) |
| Exam session: core `open_exam` / `start_exam` / `last_finished_exam` | later, small slice | the next exam lifecycle change (e.g. #30 U13 stable perms) |
| Question presentation module | full version: no (shallow) | only move `translations_enabled` + the `{en,ru,tr}` set into core, with the Practice turn or a 4th language |
| Typed Mini App contract (response models + generated TS) | no | CI is on (#14), or backend/frontend work lands separately; 0 drift in 20 types today |
| One bot question sender (photo/caption block ×3) | later | bundle with whichever change rewrites the 3 send sites |
| One source for the exam format numbers | no | format is stable; `readiness.py` re-declares 33/17 (harmless) |

Fixed and merged (`3d60555`): the Mini App printed "1 / 1".."4 / 4" on the 36
placeholder image questions (translated options are "1".."4" too; `question_payload`
now sends none); bot practice accepted a forged answer index (9 / −1 recorded an
Attempt + SRS lapse + auto-mark, non-numeric crashed before the ack; now a silent
ack); new test for
the bot's SRS write (removing `record_review` from the bot left the suite green).
Ticket updates: #26 needs `question_count` in the exam result payload (else
"18" instead of "18/33"); #30 U4 extended to the bot streak strings; #30 U16 added
(bot vs Mini App wording). Verification: pytest 544, ruff clean; DB re-seeded.

Known, low severity, not fixed: two concurrent finalizes can send two exam result
cards (bot expiry check runs before `try_edit`); no unique constraint on in-progress
exam sessions, so two near-simultaneous Starts can draw two.

### #26 exam-result entry point — 2026-10-02 (merged, pushed)

The exam framing screen keeps `GET /api/exam/state`'s `last_result` and shows
"View last result". It opens the existing result screen and its "Review
mistakes". The result payload has `question_count`, so a reopened result shows
"score/33" and "17/33". `ExamScreen`'s `total` state is gone.

Two sonnet reviewers and two sonnet testers (component and live API/browser at
390×844, all 4 languages) found one bug, now fixed: Start in flight, then
"View last result", then review, left a stale `reviewing` flag. The new exam's
result screen did not show. The button is now disabled while Start is in
flight. Also fixed: polite Turkish label, and the button stacks under Start.

Gates on merged `main` (`40e08a1`): pytest 544, ruff clean, vitest 114, build
clean, e2e 2/2 (the e2e now reopens the result and review). DB re-seeded.
`npx playwright install chromium` was needed again after a Playwright upgrade.

### #2 VPS deploy — 2026-10-02 (live)

Prod runs on the owner's VPS: Docker Compose (`docker-compose.prod.yml`), Caddy TLS on **:8443** (another service owns :443), bot in webhook mode. Runbook: `deploy/README.md`. Update = commit, then `deploy/deploy.sh` (ships committed `HEAD` only). Host details live only in the git-ignored local and server `.env` files — never commit them.

Security: Postgres not published; required random `WEBHOOK_SECRET`/`POSTGRES_PASSWORD` (prod refuses the shipped secret); app container non-root; no `.env` in images; HSTS/nosniff headers. Verified from outside: valid Let's Encrypt cert, HTTP→HTTPS:8443 redirect, `/api` and `/tg/webhook` 401 without auth, ports 5432/8000/2019 closed, webhook registered with no delivery errors, menu button → Mini App, nightly backup ran once and `pg_restore --list` reads it.

Owner-gated hardening (not done; affects SSH access and the VPNs on the box): SSH key-only root login, reboot into the installed kernel, host firewall. Follow-up: S3 offsite copy of the dumps.

**@GermanoidBot is now the prod bot.** The dev bot's token is `BOT_DEV_TOKEN` in the local `.env`. `scripts/dev-telegram.sh` runs the local stack inside real Telegram: the dev bot polls from the Mac, Vite serves the Mini App through a Cloudflare quick tunnel (HTTPS), and the app points the dev bot's menu button at the tunnel URL. Backend on :8020, so a plain dev server on :8000 can still run. A plain local run with the prod token logs an error and does not poll.

`scripts/dev-emulator.sh` runs the local stack against a Telegram emulator (`scripts/tg_emulator/`), with no Telegram account, phone number or tunnel. The emulator fakes the Bot API methods the bot calls (`BOT_API_BASE` points aiogram at it) and serves a Telegram-like chat at http://localhost:8090. The Mini App opens in a side panel with signed initData; feedback posts go to a second tab (fake admin group). It rejects what Telegram rejects (unsupported HTML, too-long text, `callback_data` over 64 bytes, "message is not modified") and lists each rejection on the page. Claude drives it with the Chrome extension or Playwright. Ports: emulator 8090, API 8030, Vite 5180. A new Bot API method shows "method is not emulated": add it to `METHODS` in `server.py`. Real-Telegram rendering still needs the owner's tap-through.

## Bot / live-test setup (no deployment needed)

The bot runs on **long polling** locally — no server/webhook/deploy. `.env` (git-ignored) holds a real `BOT_TOKEN` for **@GermanoidBot**. To run a live session:

1. `docker compose up -d db` (Postgres), then `.venv/bin/python -m alembic upgrade head`.
2. Seed: `.venv/bin/python -m pipelines.seed` (460 questions) + `.venv/bin/python -m pipelines.seed_content` (1380 translations + 1840 explanations). **The test suite's `db_engine` fixture wipes all rows, so re-seed after any `pytest` run before a live test.**
3. Start polling: `.venv/bin/python -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000` (ENV=dev + real token → auto long-polls). aiogram's app logger isn't wired to uvicorn's handler by default; a `logging.basicConfig(INFO)` runner shows `Run polling for bot @GermanoidBot` + per-update logs.

Live tests done: #5 (onboarding + practice + image questions), and the combined #6/#7/#8/#9 pass (translations blockquote, Why explanations, `/timetravel`, `/exam`).

## To resume

All planned build issues are done. Remaining: **#2** owner /start tap-through on prod, and **#14** (CI, owner-deferred). Owner decisions/actions pending:

1. **Push** the 2026-07-12 run to origin (local `main` is ~25 commits ahead; no workflow files included).
2. **Live checks, batched** (bot + Mini App on @GermanoidBot; re-seed DB first — see below): (a) #15 randomization: a placeholder image question renders options 1–4 unshuffled, a text question arrives shuffled, exam still scores right; (b) #10/#11 Mini App: set `WEBAPP_URL` (needs a deployed/tunneled HTTPS URL) → menu button opens the app → dashboard/practice/exam full pass; (c) #12: create the private admin group, set `FEEDBACK_CHAT_ID`, send /feedback + a Mini App form submission; (d) #13: set a `/reminder` time and verify arrival (Berlin wall-clock).
3. **File GitHub issues for #15/#16** (local tickets say `github: not filed yet`).
4. Mini App e2e locally: `cd webapp && npm run test:e2e` (seeds the DB itself; needs Docker Postgres + `npx playwright install chromium` once).

~~Recommended follow-up from the final review: HTML-safety hardening~~ — **done in the 2026-07-18 hardening run** (`html.escape` in the two shared formatters + regression tests), along with the exam answer-index guard, onboarding whitelists, and the two Mini App exam-screen fixes. See the hardening-run paragraph above for what's still open from the 2026-07-17 review.

## Non-obvious gotchas

- **Branches:** `main` = what prod runs. `development` = `main` + dev-only tooling (e.g. `scripts/dev-telegram.sh`). `.github/workflows/cascade-main-to-development.yml` merges every push to `main` into `development`; a conflict fails the job, so resolve it locally. Merge dev-only work into `development`, everything else into `main`.
- **Workflows:** the gh token has the `workflow` scope since 2026-10-02. CI is still parked at `.github/ci.yml.disabled` (issue #14: `git mv` it into `.github/workflows/`).
- **Telegram test environment is a dead end (2026-10-02).** Test numbers `99966XYYYY` + code `XXXXX` give "invalid code" in Telegram Desktop and both web clients (all 3 DCs; public reports since 2021). The owner won't use a real number or share their account.
- **Live bot tests use the Telegram emulator, which is on `development` only** (`scripts/dev-emulator.sh`, chat at http://localhost:8090; details in `development`'s HANDOFF.md). A feature branch starts from `main` and has neither the emulator nor the `BOT_API_BASE` hook, so the tester tests a throwaway merge: `git checkout -b test/<issue> development && git merge --no-edit <issue>`, then runs the script and clicks through with the Chrome extension or Playwright (`/_emu/click` and `/_emu/send` skip ahead). Never commit on the test branch: fix on `<issue>`, then merge it into a new test branch. Delete the test branch after the test; merge `<issue>` into `main` as usual. One tester at a time (one DB, fixed ports, no worktrees). Real-Telegram rendering still needs the owner's taps on the dev bot (`scripts/dev-telegram.sh`).
- **No PII / no `Co-Authored-By` trailers** in commits — anonymize any owner-provided example before committing (a real Telegram ID leaked once and required history rewrite).
- **Content (re)generation lives in `pipelines/`**: `swarm_chunks.py` + `merge_swarm.py` (full translations+explanations via ~40 Haiku workers) and `rework_hints.py` (hint-only rework: image templates + hand-authored `ANCHOR_OVERRIDES`); both refuse to write on any coverage/injection problem. Russian workers must use guillemets « » not embedded `"` (JSON breakage). Design: `docs/2026-07-08-hint-rework-design.md`.
- **A harness may drop a stray `AGENTS.md`** (a copy of the coding guidelines) into the tree mid-run — it's an artifact, not project content; don't commit it. Stage files explicitly, never `git add -A`.
- Anthropic-side **rate/session limits and the safety classifier** intermittently block Bash/agent dispatch mid-run — retry after a pause; resume interrupted subagents via SendMessage (their working tree survives).
- Tests + ruff run via `.venv/bin/python -m pytest` / `.venv/bin/ruff` (no `uv` on this machine).
