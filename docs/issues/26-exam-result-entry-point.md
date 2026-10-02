---
id: 26
title: "Exam-result entry point: reopen the last finished exam's result + review"
github: not filed yet
status: not started
agent_model: sonnet
blocked_by: []
branch: issue-26-exam-result-entry-point
---

## What to build

UX finding U1 (`docs/2026-07-19-competitor-and-ux-research.md`, §2 findings
table + §3(c) rec. 5): after a user leaves the exam result screen, that exam's
result **and** its "Review mistakes" become unreachable — the dashboard has no
exam-history entry point either. An interrupted user loses their review.

Root cause is **frontend-only** (research doc §4 correction B, verified
against source, not assumed): `GET /api/exam/state`
(`backend/api/routes/exam.py:170-195`) already returns `last_result` — the
structured result of the user's most recent finished exam — on every call
when no session is active, and `GET /api/exam/review` stays available
regardless of what the client shows. `ExamScreen`'s mount effect
(`webapp/src/components/ExamScreen.tsx:73-86`) fetches this same payload but,
when `response.active` is false, **always** sets `status: "framing"`
(line 82), discarding `response.last_result` — deliberately, so a user can
start a new exam. There is simply no UI path back to a `last_result` once the
result screen itself has been left. Compare `syncFromServer`
(lines 58-71), which *does* render `last_result` into the "result" state —
that's the code path this fix should reuse.

Evidence: `docs/2026-07-19-competitor-and-ux-research.md` finding U1, rec. 5,
and correction B.

### Proposed scope

Give the Mini App an in-app path back to the last finished exam's result.
Implementer's call on exact placement, but the cheapest, purely-frontend
option research flagged as "highest UX-per-effort":

- In the mount effect (`ExamScreen.tsx:73-86`), when `response.active` is
  false and `response.last_result` is non-null, don't drop straight to
  `"framing"` — retain `last_result` and surface an entry point (e.g. "View
  last result" / "Fehler durchsehen" button) on the framing screen that
  switches state to `{status: "result", result: last_result}` (the same state
  `syncFromServer` already produces, which renders the existing result screen
  including the `ExamReview` entry point from issue #22).

Alternative (acceptable but larger): a "Last exam: 13/33" card directly on
the `Dashboard` (`webapp/src/components/Dashboard.tsx`) that deep-links into
`ExamScreen`'s result view — this needs `last_result` (or a summary of it)
added to `DashboardResponse` (`webapp/src/types.ts:17-26`, which doesn't carry
it today) and the corresponding backend payload
(`backend/api/routes/dashboard.py`), reusing `_result_payload`
(`backend/api/routes/exam.py:126-136`) rather than reshaping it.

### Required backend fix (found 2026-10-02)
`ExamScreen` shows "score/total" and "pass mark/total" only when its `total`
state is set (`ExamScreen.tsx:226-234`). Only an active-exam payload sets it
(`:62`, `:79`, `:92`, `:161`). The new entry point opens `last_result` with no
active payload first, so the result shows "18" instead of "18/33". The result
payload has no question count.

Fix: add `"question_count": EXAM_QUESTION_COUNT` to `_result_payload`
(`backend/api/routes/exam.py:126-136`) and to `ExamResultPayload`
(`webapp/src/types.ts`), and render `result.question_count`. The `total` state
can then go. #30 U5 adds `text` to the same payload; do not reshape it twice.

### Out of scope
- Changing exam retake semantics: starting a fresh exam from the framing
  screen must still work exactly as today, whether or not a `last_result`
  exists.
- No backend changes beyond the `question_count` fix above for the
  framing-screen-link variant. If the dashboard-card variant is chosen
  instead, keep the backend addition minimal.

## Acceptance criteria
- [ ] A user who leaves the exam result screen can navigate back to their most
      recent finished exam's result AND its review, without starting a new exam
- [ ] Starting a new exam from the framing screen still works unchanged
- [ ] A result opened from the new entry point shows "score/33" and "17/33";
      `tests/test_exam_api.py` asserts `question_count` in the result payload
- [ ] Any new copy added is present in de/en/ru/tr (`webapp/src/i18n.ts`)
- [ ] vitest coverage for the new entry point (`ExamScreen.test.tsx`);
      `webapp/e2e/exam.spec.ts` updated/extended if the existing Playwright
      flow exercises leave-and-return

## Status log

- 2026-07-19 — ticket created from UX research finding U1 / rec. 5
- 2026-10-02 — architecture review: the entry point needs `question_count` in the result payload; added "Required backend fix"
