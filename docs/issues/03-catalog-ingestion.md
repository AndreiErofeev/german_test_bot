---
id: 3
title: "Catalog ingestion: BAMF questions + images → validated content JSON → DB"
github: https://github.com/AndreiErofeev/german_test_bot/issues/3
status: done
agent_model: opus
blocked_by: [1]
branch: issue-3-catalog-ingestion
---

## What to build
Ingestion pipeline per design §4/§5: pull the official BAMF catalog (published question PDF preferred; the ORDS portal at oet.bamf.de as fallback), including image-based questions (federal eagle, ballot papers). Produce versioned JSON + image files in content/, a questions table migration, a seed command, and CI content-validation tests. Add a debug endpoint returning question N.

**Agent: Opus** — parsing official sources with images and getting 460/460 exactly right is the fiddly part of this project.

## Acceptance criteria
- [ ] content/ holds exactly 300 general + 10×16 state questions with catalog_version
- [ ] CI content tests: 4 options each, exactly 1 correct, images resolve for image questions
- [ ] Seed command loads content into Postgres idempotently
- [ ] GET /api/questions/{id} (debug) returns any question incl. image reference

## Blocked by
- #1

## Status log

- 2026-07-04 — ticket created (not started)
- 2026-07-04 — ready (blocker #1 done)
- 2026-07-04 — in progress (starting ingestion pipeline)
- 2026-07-06 — in review (460/460 ingested + validated, seed + endpoint verified live)
- 2026-07-06 — done (merged to main)
