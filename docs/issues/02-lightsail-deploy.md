---
id: 2
title: "Deploy walking skeleton to AWS Lightsail (prod webhook mode)"
github: https://github.com/AndreiErofeev/german_test_bot/issues/2
status: not started
agent_model: sonnet
blocked_by: [1]
branch: issue-2-lightsail-deploy
---

> **Note:** DEFERRED: infra/AWS explicitly postponed by owner (2026-07-04). Do not pick up until owner green-lights.

## What to build
Production deployment per design §2/§4: Lightsail 2GB instance, Docker Compose prod profile, Caddy TLS on the project domain, bot switched to webhook mode with secret token, nightly pg_dump to S3.

⚠️ Requires AWS account credentials and domain from the owner — coordinate before starting.

**Agent: Sonnet.**

## Acceptance criteria
- [ ] Bot answers /start in production via webhook (no polling)
- [ ] HTTPS via Caddy with valid cert; webhook secret token validated
- [ ] Nightly pg_dump lands in S3 (verified at least once)
- [ ] Documented deploy/update procedure (single command or script)

## Blocked by
- #1

## Status log

- 2026-07-04 — ticket created (not started)
