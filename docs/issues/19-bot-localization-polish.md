---
id: 19
title: "Bot: localize result card + dead-ends; practice reveal polish"
github: not filed yet
status: done
agent_model: sonnet
blocked_by: []
branch: issue-19-bot-localization-polish
---

## What to build

UX review F3/F5/F6-short-term + quick wins 1–4 (docs/2026-07-12-ux-review.md). German-only leaks hit the RU/TR audience at the worst moments.

1. **Localize the exam result card chrome** (`backend/core/exam.py` `render_result_card` + `_weak_area_lines`) via `t(ui_lang, ...)`: score line, bestanden/nicht bestanden verdict, weak-areas header. Question stems stay German. Weak areas list the truncated question text (~60 chars) instead of bare "general #47" (F6 short-term), keeping scope+number as a suffix.
2. **Localize dead-ends**: `NO_MORE_QUESTIONS_TEXT` (`backend/bot/handlers/practice.py`) becomes a localized, friendly done-state with a CTA (suggest /exam; add an "open dashboard" web_app button when WEBAPP_URL is set). `NEEDS_ONBOARDING_TEXT` (`backend/bot/handlers/exam.py`) localized.
3. **Reveal verdict line** (QW2): `format_answer_reveal` output gets a localized "✅ Richtig!" / "❌ Falsch" first line so the outcome isn't only a mark buried in the option list.
4. **Orientation line** (QW3): after onboarding's `setup_done`, one localized line before the first question ("Tippe 1–4 zum Antworten · 💡 erklärt die Antwort").
5. **Result-card dashboard button** (QW4): "📊 Dashboard" web_app button beside Share on the exam result keyboard when WEBAPP_URL is set.

Note: `format_answer_reveal`'s exact-recompute duplicate-tap idempotency must survive (the verdict line is deterministic from the same inputs). The exam path reuses `format_question_text` — do not leak practice-only chrome into exam rendering.

## Acceptance criteria
- [x] Result card fully localized in all 4 languages; weak areas show truncated question text (tests incl. a ru render)
- [x] No-more-questions + needs-onboarding localized with CTA; dashboard buttons appear only when WEBAPP_URL set
- [x] Reveal carries the localized verdict line; duplicate taps still absorbed
- [x] i18n key completeness for all new strings

## Status log

- 2026-07-12 — ticket created from UX review F3/F5/F6-short + quick wins 1–4
- 2026-07-12 — in progress: TDD across `backend/core/exam.py` (localized `render_result_card`/`_weak_area_lines`, truncated+escaped missed-question text), `backend/bot/handlers/practice.py` (localized `no_more_questions` + dashboard button, verdict line in `format_answer_reveal`), `backend/bot/handlers/exam.py` (localized `needs_onboarding`, dashboard button on the result keyboard), `backend/bot/handlers/onboarding.py` (orientation line appended to `setup_done`), `backend/bot/keyboards.py` (shared `_dashboard_button`/`no_more_questions_keyboard`, `exam_result_keyboard` gains `webapp_url`), 10 new i18n keys ×4 languages in `backend/core/i18n.py`.
- 2026-07-12 — in review: full suite 407/407 green (389 baseline + 18 new), ruff clean. `MissedQuestion` gained a `text` field (default `""`, backward-compatible) consumed only by the bot's `render_result_card`; the Mini App's `backend/api/routes/exam.py::_result_payload` builds its dict manually from `scope`/`catalog_number`/`topic` and is untouched/unbroken. `format_question_text` (exam question rendering) and the exam no-feedback flow are untouched.
- 2026-07-12 — review approved (Sonnet, Minors only: t()-based assertions per repo convention, /land re-shows orientation line, dashboard-button copy reuses open_dashboard key, share_text still German [out of scope]); merged to main (done)
