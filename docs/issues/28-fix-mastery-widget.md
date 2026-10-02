---
id: 28
title: "Fix the dashboard Mastery widget's conflated bar/label metrics"
github: not filed yet
status: in review
agent_model: sonnet
blocked_by: []
branch: issue-28-fix-mastery-widget
---

## What to build

UX finding U3 (`docs/2026-07-19-competitor-and-ux-research.md`, §2 findings
table + §3(c) rec. 7), motivational-layer fix on the most-viewed screen (the
dashboard) — small, pre-deploy per product-owner steer.

The "Mastery N/310" widget conflates two different metrics under one heading:
`MasteryEntry` (`backend/core/dashboard.py`, dataclass docstring ~lines 36-45)
defines `mastery` as **all-time accuracy** (drives the bar's fill %, via
`webapp/src/components/MasteryBars.tsx` line
`width: ${Math.round(entry.mastery * 100)}%`) and `attempted` as **distinct
questions attempted** (drives the `{attempted}/{total}` label, same file line
`{entry.attempted}/{entry.total}`). Because these are different metrics, the
fill % and the count can diverge arbitrarily — the click-through observed a
31% fill next to a count reading 91/310 (≈29%). Exam answers also create
`Attempt` rows (`Attempt.mode` includes `"exam"`), so mid-exam answers move
the attempted count even before any SRS review happens. After three failed
exams the widget reads "Mastery 91/310", which a user reasonably reads as "I
know 91 of 310 questions" — not true.

Evidence: `docs/2026-07-19-competitor-and-ux-research.md` finding U3, rec. 7.

### Proposed scope

Implementer's call between two acceptable fixes (research doc offers both, no
strong preference):

(a) **Relabel honestly**: keep both numbers but stop implying they're one
    coherent metric — e.g. rename the count label to something like "Seen
    91/310" (i18n'd) and give the accuracy bar its own separate caption, so
    the heading no longer reads as a single contradictory number. No backend
    change needed — `webapp/src/components/MasteryBars.tsx` +
    `webapp/src/i18n.ts` copy only.

(b) **Reconcile bar and label to the same metric** (e.g. bar tracks coverage
    instead of accuracy, or the label switches to something that agrees with
    the bar's percentage). Touches `backend/core/dashboard.py`'s
    `MasteryEntry`/`build_dashboard` if the underlying computation changes, in
    addition to the frontend.

Whichever is picked, the widget must not present two disagreeing numbers under
one unqualified "Mastery" heading.

### Out of scope
- Per-topic mastery grouping — `Question.topic` is null catalog-wide
  (parked #23); don't pull that forward as part of this fix.
- Changing the underlying accuracy/coverage formulas in
  `backend/core/readiness.py` (separate from this widget).

## Acceptance criteria
- [x] The mastery widget's bar and label no longer read as contradictory under
      one heading (ticket's Status log states which fix — relabel or
      reconcile — was implemented)
- [x] Any new/changed copy present in de/en/ru/tr (`webapp/src/i18n.ts`)
- [x] vitest coverage asserting the new copy/behavior
      (`webapp/src/components/Dashboard.test.tsx` or a new
      `MasteryBars.test.tsx`); backend test in `tests/test_dashboard.py` added
      if `MasteryEntry`'s shape changes
- [x] Full `pytest` + vitest suites green, `tsc && vite build` clean

## Status log

- 2026-07-19 — ticket created from UX research finding U3 / rec. 7
- 2026-10-03 — in review (branch `fix/qa-g2-exam`). Fix (b) reconcile: the bar now shows coverage (`attempted/total`), the same metric as the label. Heading renamed from "Mastery" to "Questions seen" (de/en/ru/tr). No backend change; `mastery` (accuracy) stays in the API, unused by the widget. Test: `webapp/src/components/MasteryBars.test.tsx`.
