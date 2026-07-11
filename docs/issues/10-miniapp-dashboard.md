---
id: 10
title: "Mini App: initData auth + dashboard"
github: https://github.com/AndreiErofeev/german_test_bot/issues/10
status: done
agent_model: sonnet
blocked_by: [7]
branch: issue-10-miniapp-dashboard
---

## What to build
Per design §4/§6: React+Vite app served by Caddy, launched from the bot's menu button; Telegram initData HMAC validation as auth; dashboard showing readiness score (estimated pass probability), streak, due-review count, per-topic mastery bars, weakest questions. Include the flagged-off dashboard banner ad container.

API groundwork: the only REST surface today is `GET /api/questions/{id}` — this issue adds the authed Mini App API foundation: an initData-validation dependency and the dashboard data endpoint(s) (e.g. `GET /api/me/dashboard`: readiness, streak, due count, per-topic mastery, weakest questions), contract documented in the PR. The readiness-score formula must be pinned down here — design §6 only gives the shape `f(coverage over the user's 310-question pool, recent accuracy)`.

Out of scope: the settings screen (split to #16) and the feedback form (#12).

**Agent: Sonnet.** Use the frontend-design skill for the dashboard.

## Acceptance criteria
- [x] Mini App opens from the bot menu button (code-level: menu button wiring unit-tested with the fake-bot pattern) and authenticates via initData (HMAC verified server-side, tested against known-good vectors). Live check ("does tapping the menu button actually open the deployed app") is pending — batched for the owner, needs WEBAPP_URL pointed at a real deployment.
- [x] Dashboard reflects the authed user's real data in all 4 UI languages (backend/core/i18n.py UI_LANG_LABELS: de/en/ru/tr — ticket text said 3, the shipped set is 4; followed the code)
- [x] Readiness score defined and unit-tested (f(coverage, recent accuracy) per design §6)
- [x] Ad container renders nothing while ads_enabled=false
- [x] Dashboard REST endpoint contract documented and covered by API tests (initData auth enforced)

## Blocked by
- #7

## Status log

- 2026-07-04 — ticket created (not started)
- 2026-07-11 — spec revised: API groundwork made explicit (initData dependency + dashboard endpoint contract); settings screen split out to #16
- 2026-07-11 — in progress: implementing initData auth dependency, readiness model, dashboard aggregation/endpoint, webapp scaffold
- 2026-07-11 — in review: backend (auth + readiness + dashboard) and webapp (React/Vite dashboard, i18n, ad container) done; full pytest (261) + ruff + vitest (13) + webapp build all green. Live menu-button tap batched for the owner (needs a deployed WEBAPP_URL).
- 2026-07-11 — review approved (Opus: spec compliant, quality Approved, 3 Minors deferred to final review); merged to main (done). Live menu-button tap pending owner (needs deployed WEBAPP_URL)
