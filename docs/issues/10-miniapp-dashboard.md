---
id: 10
title: "Mini App: initData auth + dashboard"
github: https://github.com/AndreiErofeev/german_test_bot/issues/10
status: not started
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
- [ ] Mini App opens from the bot menu button and authenticates via initData (HMAC verified server-side, tested against known-good vectors)
- [ ] Dashboard reflects the authed user's real data in all 3 UI languages
- [ ] Readiness score defined and unit-tested (f(coverage, recent accuracy) per design §6)
- [ ] Ad container renders nothing while ads_enabled=false
- [ ] Dashboard REST endpoint contract documented and covered by API tests (initData auth enforced)

## Blocked by
- #7

## Status log

- 2026-07-04 — ticket created (not started)
- 2026-07-11 — spec revised: API groundwork made explicit (initData dependency + dashboard endpoint contract); settings screen split out to #16
