---
id: 11
title: "Mini App: practice + exam flows"
github: https://github.com/AndreiErofeev/german_test_bot/issues/11
status: in progress
agent_model: sonnet
blocked_by: [9, 10, 15]
branch: issue-11-miniapp-practice-exam
---

## What to build
Per design §6: full practice (translations, Why? explanations, SRS-driven order) and exam (progress bar, countdown timer, result screen) in the Mini App over REST — feature parity with the bot flows, same core engine, nicer rendering incl. images. Between-sessions ad placeholder included (flagged off).

REST surface to add (contract documented in the PR): practice next-question + answer submission, and the exam lifecycle (start/resume/answer/finish). The 60-minute exam expiry is enforced server-side (same authority as the bot's `is_expired` — the client countdown is display only). Question images must be served over HTTP (static route or Caddy mapping for `content/images`); today the bot sends them from disk.

Randomization parity (per #15, which lands it in core): unseen practice questions arrive in random order; answer options are shuffled per presentation with the same permutation applied to German and translation options and answers scored by catalog index — EXCEPT placeholder-numbered image questions (`["1","2","3","4"]` pointing at items on the image), which never shuffle.

**Agent: Sonnet.**

## Acceptance criteria
- [ ] Complete practice session incl. explanations works in Mini App
- [ ] Complete exam incl. timer + result screen works in Mini App
- [ ] Attempts/SRS state shared with bot (answering in one surface updates the other)
- [ ] Playwright smoke test covers both flows
- [ ] Options arrive shuffled per presentation except placeholder-numbered image questions (parity with #15; API test)
- [ ] Answers after the 60-minute exam expiry are rejected server-side
- [ ] Image questions render their image in both practice and exam

## Blocked by
- #9, #10, #15

## Status log

- 2026-07-04 — ticket created (not started)
- 2026-07-11 — spec revised: REST contract + server-side exam expiry + HTTP image serving made explicit; randomization parity added, now blocked by #15
- 2026-07-11 — part A (REST backend) started: practice next/answer + exam start/state/answer + /images static route, TDD.
- 2026-07-11 — part A (REST backend) done: `backend/api/routes/practice.py` + `backend/api/routes/exam.py`, `/images` StaticFiles mount, Dockerfile now copies `content/` (needed for the mount to not crash prod startup), vite/Caddy `/images` proxy lines. 302/302 tests green, ruff clean. Part B (React screens + Playwright smoke) still pending — see .superpowers/sdd/reports/issue-11a-report.md for the full API contract and self-review.
