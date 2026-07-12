---
id: 23
title: "Topic taxonomy for the catalog (owner-gated content work)"
github: not filed yet
status: not started
agent_model: sonnet
blocked_by: []
branch: issue-23-topic-taxonomy
---

## What to build

UX review B2 (docs/2026-07-12-ux-review.md). `Question.topic` is null catalog-wide, which degrades three shipped features: per-topic mastery bars collapse to one "Overall" bar, and the dashboard/exam weak-area lists have no topical grouping. One-time tagging pass mapping the 300 general questions (and optionally the 16×10 state questions) to ~6–8 coarse categories (Grundrechte, Geschichte, Institutionen, Wahlen, Religion/Gesellschaft, Länder/Symbole, …) via a `pipelines/` swarm run in the style of `swarm_chunks.py`, with validation gates (full coverage, category whitelist) and a reviewable JSON diff in `content/`.

**OWNER-GATED — do not start without the owner:** the category set itself is a product decision, the tagging needs an owner spot-check before seeding (same bar as the translations/explanations content), and a swarm run has cost/session-limit implications.

## Acceptance criteria
- [ ] Category set approved by owner before tagging
- [ ] Every general question tagged with exactly one whitelisted category; CI content validation extended
- [ ] Owner spot-check sample passes; seed pipeline upserts topics idempotently
- [ ] Mastery bars/weak areas group by topic on both surfaces (existing code paths light up)

## Status log

- 2026-07-12 — ticket created from UX review B2; parked pending owner decisions (categories, spot-check, swarm cost)
