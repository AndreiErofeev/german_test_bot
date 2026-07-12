---
id: 22
title: "Exam review mode: step through missed questions with explanations"
github: not filed yet
status: done
agent_model: sonnet
blocked_by: [18, 19]
branch: issue-22-exam-review-mode
---

## What to build

UX review B3 (docs/2026-07-12-ux-review.md): the exam dead-ends at a score; the moment right after failing is peak motivation and we already ship explanations for every question. Let the user step through their missed questions with the correct answer and the Why?/hint content.

1. **Derivation, no migration**: a finished `ExamSession` has `question_ids` + `answers` — missed = answered wrong or unanswered. Build the review list in `backend/core/exam.py` (shared by both surfaces).
2. **API**: `GET /api/exam/review` (authed) → for the user's most recent finished session: ordered list of missed questions `{question payload (unshuffled/identity — this is study, not quiz), chosen_index | null, correct_index, explanation {why, hint} | null}`. Ownership by construction (authed user's own latest session). 404/empty-shape when no finished session.
3. **Mini App**: result screen (both the finish path and the timeout `last_result` path) gets a localized "Fehler durchsehen" button when there are missed questions → sequential review cards (reuse `QuestionCard` + reveal styling + explanation block), with progress ("3/7") and a back-to-dashboard exit.
4. **Bot**: the exam result card keyboard gains a localized [🔍 Fehler ansehen] button → paginated messages, one missed question per message (German stem, options in catalog order with ✅ on correct / ❌ on the user's wrong pick, then 💡 why + 🧠 hint in `explanation_lang(user)`), with a localized [Weiter] button; final message ends with a short encouraging line. Duplicate-tap safe via `try_edit`. Cap: if more than 15 missed, review the first 15 (bot only; note in copy).

## Acceptance criteria
- [x] Core: missed-list derivation covers wrong AND unanswered (incl. timeout sessions); unit tests
- [x] API: review payload for latest finished session, explanations in the user's language, auth enforced (tests)
- [x] Mini App: review flow reachable from both result paths, renders explanation, i18n complete (tests)
- [x] Bot: pagination works, duplicate taps absorbed, i18n complete (tests)

## Blocked by
- #18, #19 (both reshape the exam result surfaces this builds on)

## Status log

- 2026-07-12 — ticket created from UX review B3
- 2026-07-12 — implemented: `get_missed_review_questions` (core, uncapped, wrong-or-unanswered
  in exam order), `GET /api/exam/review` (identity-order question payload, no translation, 404
  when no finished exam, empty `{"items": []}` on a perfect score), bot `[🔍 Fehler ansehen]` +
  paginated `[Weiter]` review (capped to first 15, `try_edit` idempotent, capped-note copy),
  Mini App `ExamReview` component wired into both `ExamScreen` result paths (finish + timeout
  `last_result`). i18n ×4 both sides. Backend 456/456 pytest (+29) + ruff clean; frontend 75/75
  vitest (+10) + clean build. Status -> in review; see
  `.superpowers/sdd/reports/issue-22-report.md` for full detail.
- 2026-07-12 — review: Needs fixes (result-card keyboard wiped on review tap) → fix c36ed76 (keyboard rebuilt minus examrev buttons) → Approved. Merged to main (done). Deferred to owner: whether the review payload should carry translations
