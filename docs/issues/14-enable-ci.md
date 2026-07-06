---
id: 14
title: "Enable CI/CD (GitHub Actions)"
github: https://github.com/AndreiErofeev/german_test_bot/issues/14
status: not started
agent_model: sonnet
blocked_by: []
branch: issue-14-enable-ci
---

> **Note:** Needs owner action first: `gh auth refresh -h github.com -s workflow` (or a PAT/SSH remote with workflow scope).

## What to build
Re-enable continuous integration. A complete, working GitHub Actions config (ruff + Alembic migration check + pytest against a postgres:16 service) was built and live-verified in issue #1, then parked as `.github/ci.yml.disabled` because pushing workflow files requires the `workflow` OAuth scope (owner deferred 2026-07-04). Quality gates currently run via the agent review/test pipeline.

To enable: grant scope, `git mv .github/ci.yml.disabled .github/workflows/ci.yml`, adjust for any drift since issue #1 (e.g. the cross-check test added in issue #3 needs the `dev` extra, already handled), verify green run, add README badge.

## Acceptance criteria
- [ ] CI runs on push/PR and is green on main
- [ ] Failing test or ruff violation makes the run red
- [ ] README badge shows CI status

## Blocked by
None - can start immediately (needs owner scope grant)

## Status log

- 2026-07-06 — ticket created (not started); CI config parked as .github/ci.yml.disabled
