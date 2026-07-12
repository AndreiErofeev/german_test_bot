---
id: 19
title: "Bot: localize result card + dead-ends; practice reveal polish"
github: not filed yet
status: not started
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
- [ ] Result card fully localized in all 4 languages; weak areas show truncated question text (tests incl. a ru render)
- [ ] No-more-questions + needs-onboarding localized with CTA; dashboard buttons appear only when WEBAPP_URL set
- [ ] Reveal carries the localized verdict line; duplicate taps still absorbed
- [ ] i18n key completeness for all new strings

## Status log

- 2026-07-12 — ticket created from UX review F3/F5/F6-short + quick wins 1–4
