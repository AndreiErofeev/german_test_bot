---
id: 33
title: "Browse mode: walk the full catalog with position and persistent answer state"
github: not filed yet
status: done
agent_model: sonnet
blocked_by: [25, 32]
branch: issue-33-browse-all-questions-mode
---

## What to build

Competitor-driven gap (`docs/2026-07-19-competitor-and-ux-research.md` §1,
learning-flow comparison against "Leben in DE" —
[App Store](https://apps.apple.com/de/app/leben-in-de/id1192572714)). The
largest structural gap found in the competitor pass, and one the earlier
feature-matrix comparison missed entirely because it compared capabilities
rather than screens.

The incumbent's primary mode — the first of three items on their home screen —
is a **browsable catalog**: `Alle Fragen (310)`, with `<vorherige — 55 von 310 —
nächste>` pinned to the bottom of every question. The user can walk the whole
catalog in order, page back, skip ahead, and always knows where they are.
Answer state persists visually when navigating away and back: a red dot on the
option they picked wrongly, green on the correct one, grey on untouched
questions. It reads as a study sheet, not a quiz.

We offer no equivalent. Practice
(`webapp/src/components/PracticeScreen.tsx`, `GET /api/practice/next`) is an
SRS-chosen, unbounded, one-way stream: no position, no back, no ordering, no way
to simply read the catalog through once, and no persistence of what you
previously answered on a given question (finding U7 noted the missing session
summary; the deeper issue is that there is no addressable catalog at all).

This matters beyond feature parity, for two reasons:
1. Reading the catalog straight through once, then drilling, is a common and
   legitimate prep strategy — and it is the *only* strategy the market leader
   supports. We currently cannot serve those users at all.
2. `55 von 310` is an honest, legible coverage signal that costs nothing. Our
   equivalent signal is the Mastery widget, which is currently wrong in exactly
   this respect (U3 / #28 — the bar tracks accuracy while the label tracks
   distinct-questions-attempted).

Evidence: `docs/2026-07-19-competitor-and-ux-research.md` §1 (learning-flow gap
1) — new; not in the §2 findings table.

### Blocked by
- **#25** — gates/drops the unauthenticated `GET /api/questions/{id}` (it leaks
  `correct_index`). This ticket adds a second, authed catalog-read surface; the
  auth and `correct_index`-exposure decisions for #25 must be settled first so
  both endpoints follow one rule rather than diverging.
- **#32** — the marked-questions list is the natural second entry point beside
  browse (the incumbent puts them adjacent), and browse is where a manual mark
  control most obviously belongs. Landing #32 first avoids reworking the browse
  screen's header to add it.

### Proposed scope

**Ordering.** The user's pool is the 300 `general` questions plus their
Bundesland's 10 (same pool as `pick_next_question`,
`backend/core/practice_selection.py:38-41`). Browse order must be **stable and
meaningful** — `general` first by `catalog_number`, then the Bundesland scope by
`catalog_number` — never `func.random()`. Position is 1-based over that order.

**API.** An authed, position-addressed read: `GET /api/questions/browse?index=N`
returning the question at position N plus the pool total, so prev/next is a
single request per step (matching the incumbent's interaction and avoiding
shipping all 310 to the client). Include the user's prior answer for that
question — their last `Attempt`'s `chosen_option` and the `correct_index` —
so the screen can restore the red/green/grey state. Reuse
`question_payload` (`backend/api/routes/practice.py:61-84`) for the question
body so the display permutation and translation alignment stay consistent with
practice; note that the stored `chosen_option` is a *catalog* index, which is
what `question_payload`'s per-option `index` already carries, so no remapping is
needed. Out-of-range `index` is a 404, not a clamp.

**Answering while browsing — decide explicitly.** A browsed question the user
answers should record an `Attempt` and call `record_review`, exactly as
`submit_practice_answer` does, so the two surfaces remain one state (the
`practice.py` module docstring makes this a standing principle: answering in the
Mini App writes the rows the bot reads, and vice versa). **Recommendation: reuse
`POST /api/practice/answer` unchanged rather than adding a parallel write
path.** The consequence to accept deliberately is that a user who reads straight
through all 310 seeds SRS state for the whole catalog in one sitting; that is
correct behaviour (they *did* answer them) but it will make the due queue large
the following day. If the implementer concludes this is wrong, do not silently
pick the alternative — raise it, because it is a product decision, not an
implementation detail.

**UI.** A browse screen with prev/next controls, a `N von TOTAL` position
indicator, restored answer state on revisit, and an entry point from the
dashboard. Inline translation comes free once #31 lands (same `question_payload`
shape). New copy i18n'd in de/en/ru/tr.

### Out of scope
- Jump-to-question, a scrollable index/grid, or filtering by scope or topic —
  prev/next only for v1 of this screen.
- Search (§3(b) rec. 3) — still deferred, though this screen is where it will
  eventually belong.
- Any change to `pick_next_question` or to the practice stream itself; browse is
  an additional mode beside practice, not a replacement.
- Reworking the Mastery widget to use browse's coverage count — that is #28's
  call; this ticket only makes the honest count available.

## Acceptance criteria
- [x] `GET /api/questions/browse?index=N` returns the Nth question of the user's
      pool (general by catalog_number, then Bundesland by catalog_number) plus
      the pool total; order is deterministic across calls — pytest asserts the
      exact ordering and that two identical calls agree
- [x] The endpoint is authed and pool-scoped: a user with Bundesland BY never
      sees a BE-scoped question, and total is 310 for an onboarded user — tests
      cover both, plus the no-Bundesland defensive case (300)
- [x] Out-of-range and non-integer `index` return 404/422 rather than clamping
      or 500ing
- [x] A previously-answered question restores the user's chosen option and the
      correct option on revisit; an unanswered one renders with no marker —
      vitest coverage for all three states (wrong / correct / untouched)
- [x] Prev/next moves one position and the `N von TOTAL` indicator matches the
      served question; first/last positions have no broken prev/next
- [x] Answering while browsing writes the same `Attempt` + SRS rows as practice
      (or the raised-and-agreed alternative is recorded in the Status log)
- [x] `pick_next_question` and the practice stream are unchanged;
      `tests/test_practice_selection.py` passes unmodified
- [x] Full `pytest` + vitest suites green, ruff clean, `tsc && vite build`
      clean, Playwright e2e still passes

## Status log

- 2026-07-20 — ticket created from the "Leben in DE" learning-flow comparison; new finding, not in the §2 UX table
- 2026-07-21 — Implemented on branch `issue-33-browse-all-questions-mode`, built on
  #25 (auth) and #32 (marks) both merged to main. Owner decision from this
  ticket's "Answering while browsing" section was accepted as written, not
  re-opened: answering a browsed question reuses `POST /api/practice/answer`
  unchanged (no parallel write path) - `backend/api/routes/browse.py` only
  reads (`GET /api/questions/browse?index=N`); the accepted consequence
  (reading straight through 310 questions seeds SRS state for the whole
  catalog in one sitting) stands as specified. New modules:
  `backend/core/browse.py` (pool + deterministic ordering, mirrors
  `pick_next_question`'s pool rule but orders instead of SRS-selects; never
  `func.random()`) and `backend/api/routes/browse.py` (the route, reusing
  `question_payload` from `practice.py`). `browse_router` is registered in
  `backend/api/main.py` *before* `questions_router`, since Starlette would
  otherwise route `/api/questions/browse` into `/api/questions/{question_id}`
  first (that path has no `:int` converter, so "browse" fails FastAPI's
  int-parsing and 422s instead of falling through). Restoring prior answer
  state reads the user's last `Attempt` on the question **regardless of
  mode** (not filtered to `mode="practice"`) - the ticket says "last Attempt
  for that question", and Attempt is one shared table across
  practice/exam/browse; noted as a judgment call in the implementer's report.
  Frontend: `webapp/src/components/BrowseScreen.tsx` (prev/next, `N von
  TOTAL`, mark toggle reusing #32's mark endpoints), wired into `App.tsx` as
  a new `"browse"` view with a `Dashboard` entry point (`Alle Fragen
  (pool_size)`, `data-testid="browse-link"`). Copy added in i18n.ts for all
  four languages (de/en/ru/tr). Full suite green: 537 pytest (21 new in
  `tests/test_browse_api.py`, 9 in `tests/test_browse.py`), 109 vitest (13
  new in `BrowseScreen.test.tsx`), ruff clean, `tsc && vite build` clean, both
  Playwright e2e specs still pass unmodified. `tests/test_practice_selection.py`
  passes unmodified; `backend/core/practice_selection.py` untouched (verified
  via `git diff main`).
