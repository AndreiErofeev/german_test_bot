---
id: 29
title: "Humanize the Readiness hero at the low end (floor state)"
github: not filed yet
status: not started
agent_model: sonnet
blocked_by: []
branch: issue-29-humanize-readiness-floor
---

## What to build

UX finding U11 (`docs/2026-07-19-competitor-and-ux-research.md`, §2 findings
table + §3(c) rec. 8), motivational-layer fix on the most-viewed screen (the
dashboard) — small, pre-deploy per product-owner steer.

Dashboard readiness stays pinned at "0% Estimated chance of passing" through
~90 answers and 3 full exams in the click-through. This is technically honest
— `backend/core/readiness.py`'s `compute_readiness`/`compute_p` blends
coverage-weighted recent accuracy with a `BLIND_GUESS_BASELINE = 0.25` for the
uncovered fraction of the pool, and `P(X >= 17)` for `Binomial(33, p)` is
genuinely close to 0% until coverage/accuracy climb well past a new user's
early state — but it's demotivating. `ReadinessHero`
(`webapp/src/components/ReadinessHero.tsx`) already special-cases the true
cold start (`hasAttempts === false`, lines 12-22, added by issue #20) with an
encouraging empty state. Once `hasAttempts` is true, though, it shows the raw
rounded percent unconditionally (line 24:
`Math.round(readiness * 100)`) with no floor treatment — so a newly-unlocked
user sees a literal "0%" immediately, which also makes the unlock ceremony
(transition from the cold-start card to the hero) feel pointless, since it
unlocks straight into the same demoralizing number it was hiding.

Evidence: `docs/2026-07-19-competitor-and-ux-research.md` finding U11, rec. 8.
Distinct from the already-shipped 2026-07-12 F7 cold-start card (issue #20) —
this is the next tier down: practiced, but not enough yet.

### Proposed scope

Below a floor threshold, show an encouraging non-numeric message ("Too early
to tell — keep practicing", i18n'd) instead of a near-zero percent, in
`ReadinessHero.tsx`. Implementer picks the floor (e.g. a fixed readiness
threshold such as `< 5%`, or a minimum-attempts threshold) — this is a
presentational change only: **no change to `backend/core/readiness.py`'s
probability model** (its honesty about pass probability is not the bug; only
how the frontend presents a near-zero value is). The floor treatment is also
the fix for the "unlock already showing 0%" half of U11: once a below-floor
readiness never renders as a literal "0%", the unlock ceremony no longer
displays a demotivating zero — no separate change to when the unlock happens
is needed.

The new floor state must stay visually and structurally distinguishable from
the existing `hasAttempts === false` empty state in markup and tests (they
are semantically different: never-practiced vs. practiced-but-not-enough-yet)
— use a different message and a different `data-testid`.

### Out of scope
- Changing the readiness probability formula (coverage/recent-accuracy blend,
  blind-guess baseline, binomial pass-mark math) — correct and untouched.
- Any change to `backend/core/dashboard.py`'s `has_attempts` cold-start signal
  (issue #20) — that gate stays as-is; this ticket only adds a second,
  lower-severity floor state above it.

## Acceptance criteria
- [ ] Below the chosen floor threshold, the readiness hero (post-unlock,
      `hasAttempts=true`) shows an encouraging non-numeric message instead of
      "0%"/a near-zero percent — i18n'd in de/en/ru/tr
- [ ] The floor state is distinguishable from the true cold-start
      (`hasAttempts=false`) empty state in markup/tests (different message,
      different `data-testid`)
- [ ] `backend/core/readiness.py`'s probability model is unchanged;
      `tests/test_readiness.py` stays green without modification
- [ ] vitest coverage in a new `ReadinessHero.test.tsx` (or extended
      `Dashboard.test.tsx`) for the floor boundary (just below / at / just
      above threshold)
- [ ] Full vitest suite green, `tsc && vite build` clean

## Status log

- 2026-07-19 — ticket created from UX research finding U11 / rec. 8
