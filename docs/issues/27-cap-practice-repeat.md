---
id: 27
title: "Cap immediate practice repetition of a just-failed question"
github: not filed yet
status: done
agent_model: sonnet
blocked_by: []
branch: issue-27-cap-practice-repeat
---

## What to build

UX finding U2 (`docs/2026-07-19-competitor-and-ux-research.md`, §2 findings
table + §3(c) rec. 6): a wrongly-answered practice question is re-served
immediately and repeatedly — observed 5x within one 8-question session in the
click-through. Reads as broken to a new user.

Root cause is **structural**, verified against source:
- `backend/core/srs.py`'s `next_state` resets `interval_days` to 0 on a wrong
  answer (due immediately).
- `backend/core/practice_selection.py`'s `pick_next_question`: the interleave
  policy (`NEW_QUESTION_EVERY = 4`) serves an unseen question on every 4th
  pick and the single most-overdue due question the rest of the time (the
  `due_stmt` query orders `SrsState.due_at.asc()).limit(1)`). A fresh user's
  due bucket holds only just-failed questions (all `due_at` effectively "now"
  after a wrong answer), so 3 of every 4 picks re-serve the same just-failed
  question until something else becomes due.

Evidence: `docs/2026-07-19-competitor-and-ux-research.md` finding U2, rec. 6.
Code anchors: `backend/core/srs.py` (`next_state`, wrong-answer branch);
`backend/core/practice_selection.py` (`NEW_QUESTION_EVERY`, `due_stmt`,
lines ~24, ~58-66).

### Proposed scope

Add a "don't re-serve within N" guard so a just-failed question isn't picked
again immediately, when at least one other due/unseen question exists in the
pool. Implementer's call on mechanism; options to consider:

- Track the most-recently-served question id(s) (e.g. last K picks, in the
  same call or a short per-user memory) and exclude them from `due_stmt`'s
  candidate set unless excluding them would leave no question at all.
- Or: on a wrong answer, set `due_at` to a small positive offset instead of
  "now", so it naturally sorts behind other already-due items — but this must
  not change the pure SM-2 date-math semantics `next_state` exposes today (its
  correct-answer scheduling and interval/ease math must stay intact; only the
  immediate-due behavior changes).

Whichever is chosen:
- Must not touch the exam flow (exam never reads `srs.py`/`practice_selection.py`).
- Must not starve or error a session where the **entire** due bucket is
  just-failed questions (e.g. a single-question pool) — it must still serve
  something rather than hang or 500.

### Relationship to #32 (manual marking)

The "Leben in DE" comparison (`docs/2026-07-19-competitor-and-ux-research.md`
§1, learning-flow gap 3) identified a second, independent contributor to why U2
*reads as broken*: the queue is invisible and the user has no lever on it. The
incumbent's review set is a list the user can see and edit by hand, so a
repeated question there never feels like a malfunction.

#32 adds that lever. It does **not** replace this ticket and this ticket does
not replace it — #27 fixes the scheduling pathology, #32 fixes the opacity.
**Land #27 first**, so #32 builds on a queue that is no longer pathological.

### Out of scope
- Changing SM-2 interval/ease correctness for correct answers
  (`FIRST_INTERVAL`/`SECOND_INTERVAL`, ease drop amount) — untouched.
- Changing `NEW_QUESTION_EVERY`'s unseen/due interleave ratio.
- Anything user-facing about marking or queue visibility — that is #32.

## Acceptance criteria
- [x] A wrongly-answered question is not re-served as the very next question
      (or within a small N-question window) when at least one other
      due/unseen question exists — unit test in
      `tests/test_practice_selection.py` reproducing the observed 5x-in-8
      pattern, proven to fail pre-fix
- [x] Single-remaining-question edge case (only the just-failed question is
      due, nothing else in the pool) still serves it rather than erroring or
      looping — test covers this
- [x] Existing SM-2 date-math tests (`tests/test_srs.py`) stay green; correct-
      answer scheduling is unchanged
- [x] Full `pytest` suite green, `ruff` clean

## Status log

- 2026-07-19 — ticket created from UX research finding U2 / rec. 6
- 2026-07-20 — noted complementary relationship to #32 (manual marking) from the "Leben in DE" comparison; #27 lands first
- 2026-07-20 — implemented, chose the "exclude last-served id" mechanism (option 1)
  over the "small due_at offset" mechanism (option 2): option 2 was ruled out
  because `tests/test_srs.py::test_record_review_wrong_floors_ease_and_is_due_immediately`
  asserts `state.due_at == now` exactly on a wrong answer, and that test must
  stay green and unmodified per the ticket. Implementation in
  `backend/core/practice_selection.py::pick_next_question`: track the most
  recently served practice question via the last `Attempt` row
  (`mode="practice"`, ordered by `id desc`), exclude its id from the due-bucket
  query, and only fall back to re-including it when *both* the due bucket and
  the unseen bucket are empty (the single-question-pool edge case). Repro test
  `test_wrong_answer_is_not_reserved_back_to_back_across_a_session` proven red
  pre-fix (6/8 picks were the wrong question, 4 back-to-back pairs); green
  post-fix (alternates, 0 back-to-back pairs). Edge case covered by
  `test_serves_the_only_question_when_the_entire_pool_is_just_failed`. One
  pre-existing test (`test_interleave_serves_both_unseen_and_due_over_a_run_of_picks`)
  needed its fixture updated to attribute its synthetic "advance the counter"
  Attempt to whichever question was actually picked (previously hardcoded to
  the due question), matching the test's own stated intent ("like real
  attempts do") now that "last served" is a real signal the code reads.
  Full `pytest` (471 passed) and `ruff check .` (clean) after the change;
  `tests/test_srs.py` untouched.
