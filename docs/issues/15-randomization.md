---
id: 15
title: "Randomization: random question order in practice + answer-option shuffle (with image-question exception)"
github: not filed yet
status: done
agent_model: sonnet
blocked_by: []
branch: issue-15-randomization
---

## What to build

Two randomization behaviors in the shared core so the bot gets them now and the Mini App (#11) inherits them. Neither is in the original design §6; the 2026-07-08 hint rework already *assumed* option shuffling ("option order can be shuffled") and made all explanations/hints shuffle-safe — this issue builds the feature that assumption was preparing for.

1. **Random unseen-question order in practice.** `backend/core/practice_selection.py` serves unseen questions in catalog order (`order_by(Question.scope, Question.catalog_number)`) — every user gets the same deterministic sequence. Pick randomly among unseen instead. Due-review ordering (most overdue first) is SRS semantics and stays. The exam draw is already random (`backend/core/exam.py`).

2. **Per-presentation answer-option shuffling** in practice AND exam: each time a question is shown, display its options in random order.

**The must-not-shuffle exception:** questions whose options are the placeholder `["1","2","3","4"]` referring to numbered items ON the composite image (Wappen, flags, maps, ballot papers) must NEVER shuffle — the number on the picture is the pairing, shuffling creates wrong question-answer pairs. That's 36 of the 43 image questions in the current catalog. The detector already exists as `_is_placeholder_options` in `backend/bot/handlers/practice.py` — promote it to core (single source of truth for bot + API). Everything else shuffles: the 7 image questions with textual options, and the 48 non-image questions whose options are numbers (years/counts — there the number IS the answer, so shuffling is safe).

**Invariants:**
- DB stays in catalog indices: `attempts.chosen_option`, `exam_sessions.answers`, `correct_index` semantics unchanged. Answer buttons carry the catalog index of the option displayed at that position, so scoring never depends on display order.
- The same permutation applies to the German options and the translation-blockquote options (the lists are index-aligned).
- The practice answer reveal lists options in the same order the user saw. The permutation must be recoverable at reveal time (e.g. encoded compactly in callback data alongside the catalog index). Duplicate-callback idempotency (`try_edit` test-and-set) must survive: a duplicate tap recomputes an identical reveal.
- No content changes: explanations/hints carry no positional references since the hint rework.

**Agent: Sonnet.**

## Acceptance criteria
- [x] Unseen practice questions arrive in randomized order (test: sequence differs from catalog order; due-review ordering unchanged)
- [x] Options shuffled per presentation in practice and exam; answers scored by catalog index regardless of display position (test includes a correct answer displayed at a non-catalog position)
- [x] Placeholder-numbered image questions never shuffle (test: detector matches exactly the 36 expected questions across the 460-question catalog; their rendering keeps 1→4)
- [x] Translation options permuted identically to German options
- [x] Reveal shows the order the user saw; duplicate taps still absorbed
- [ ] Live bot test: one placeholder image question (unshuffled), one text question (shuffled), one exam question — pending, batched for the owner

## Blocked by
- nothing (issues #5/#7/#9 are merged)

## Status log

- 2026-07-11 — ticket created (not started); spec from owner requirement + catalog analysis (36 numeric-option image questions)
- 2026-07-11 — implementation started (in progress): TDD per brief, core `backend/core/randomization.py` promoted from `_is_placeholder_options`, SQL-level random unseen ordering, callback-encoded permutation for practice reveal
- 2026-07-11 — implementation complete, full suite green (199/199), ruff clean; handed off (in review). Live bot test (placeholder image / text / exam question) still pending — batched for the owner per the task brief
- 2026-07-11 — review fixes: validate perm from callback data (identity fallback on garbage), treat legacy pre-15 3-part `ans:` callbacks as identity, fix generate_perm rng annotation/fallback mismatch; suite 205/205, ruff clean
- 2026-07-11 — review approved (spec compliant + quality Approved after one review-fix commit); merged to main (done). Live bot test still pending — batched for the owner
