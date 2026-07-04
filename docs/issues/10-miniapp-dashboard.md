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

**Agent: Sonnet.** Use the frontend-design skill for the dashboard.

## Acceptance criteria
- [ ] Mini App opens from the bot menu button and authenticates via initData (HMAC verified server-side, tested against known-good vectors)
- [ ] Dashboard reflects the authed user's real data in all 3 UI languages
- [ ] Readiness score defined and unit-tested (f(coverage, recent accuracy) per design §6)
- [ ] Ad container renders nothing while ads_enabled=false

## Blocked by
- #7

## Status log

- 2026-07-04 — ticket created (not started)
