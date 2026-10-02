---
id: 30
title: "UX polish cluster: copy-and-consistency pass (U4/U5/U6/U7/U8/U9/U10/U12/U13/U14/U16)"
github: not filed yet
status: not started
agent_model: sonnet
blocked_by: []
branch: issue-30-ux-polish-cluster
---

## What to build

`docs/2026-07-19-competitor-and-ux-research.md` §3(c) rec. 9: ten minor/
polish findings from the UX click-through, bundled into one copy-and-
consistency pass rather than ten micro-tickets (product-owner steer — the
research doc's rec. 9 already enumerates exactly this set). Each sub-item
below is independently gradable; land them as separate commits on this one
branch. None is individually deployment-blocking, but as a set they're judged
worth doing before the first public impression alongside the majors (U1/U2,
tickets #26/#27) and the mastery/readiness fixes (tickets #28/#29).

Evidence for every item below: `docs/2026-07-19-competitor-and-ux-research.md`
§2 findings table (rows U4-U15, excluding U1/U2/U3/U11 which have their own
tickets: #26, #27, #28, #29) + §3(c) rec. 9.

### U4 — streak pluralization ("1 days" / "1 Tage")
`webapp/src/i18n.ts:102` (DE `streakUnit: "Tage"`) and `:168` (EN
`streakUnit: "days"`) are static strings with no singular form, rendered by
`webapp/src/components/StatRow.tsx` as `{streakDays} {strings.streakUnit}`.
Fix: singular-aware rendering (or per-language plural strings) for `n === 1`,
in all 4 languages (also check RU/TR forms while touching this).

The bot has the same bug (found 2026-10-02): `backend/core/i18n.py:66, 81,
147, 161, 228, 244` render `{streak} Tage/days/дней` in `stats_text` and the
reminder ("1 Tage", "1 days", "1 дней", "2 дней"). Fix both surfaces here.
Russian needs three forms (день/дня/дней).

### U5 — weakest list shows bare IDs, not question text; mislabeled "topics"
`webapp/src/components/ExamScreen.tsx:244` renders
`` {item.topic ?? `${item.scope} #${item.catalog_number}`} `` — bare IDs like
"general #217", because `topic` is always `null` (parked #23) and the API
payload never carried text. The data already exists: `MissedQuestion`
(`backend/core/exam.py`, `finalize_exam`, ~line 218) already computes
`text=question.text_de`, but `_result_payload`
(`backend/api/routes/exam.py:127-138`) drops it — the dict comprehension at
line 135 only forwards `scope`/`catalog_number`/`topic`. Fix: add `"text":
m.text` to that dict, thread it through to `ExamScreen.tsx`'s render (mirror
`webapp/src/components/WeakestQuestions.tsx`, which already shows
`q.text_de` for the dashboard's equivalent list), and rename the heading
string `examWeakestTitle` from "Weakest topics" / "Schwächste Themen" (etc.)
to "Weakest questions" / "Schwächste Fragen" (etc.) since these are questions,
not topics.

### U6 — no back/cancel on the exam framing screen
`webapp/src/components/ExamScreen.tsx` framing render block (`status ===
"framing"`, ~lines 179-186) offers only the Start button; an accidental Exam
tap has no in-app escape. `onExit` is already a prop on `ExamScreen` (used
elsewhere, e.g. the exam exit button ~line 266). Fix: add a back/cancel
control to the framing screen that calls `onExit`.

### U7 — no practice session summary on Stop
`webapp/src/components/PracticeScreen.tsx`'s Stop button (line 113-115) calls
`onExit` directly with no in-session counter anywhere in `PracticeState`
(lines 9-21) — jumps straight to the dashboard, no "you got X/Y" and no
in-session progress indicator. Fix: track a lightweight session tally (e.g.
answered/correct counts in local component state, no backend change needed)
and show a brief summary before/instead of the immediate exit on Stop.

### U8 — "Due for review" vs "Questions to review" read as the same thing
`webapp/src/components/StatRow.tsx` (`strings.dueLabel`, SRS-due count) sits
directly above `webapp/src/components/WeakestQuestions.tsx`
(`strings.weakestTitle`, a 5-item weakest list) — two different concepts
(SRS-due vs. weakest-by-accuracy) with near-identical EN names. The German
labels ("Fällige Wiederholungen" vs. "Schwächste Fragen",
`webapp/src/i18n.ts`) already separate them better. Fix: rework the EN (and
check RU/TR) copy in `i18n.ts` to disambiguate the two concepts as clearly as
the German already does.

### U9 — Bundesland change applies silently
`webapp/src/components/SettingsScreen.tsx` (~lines 157-164): the Bundesland
`<select>`'s `onChange` calls `save({ bundesland: event.target.value })`
immediately, with no confirmation or explanation that the 10 state-specific
questions swap. Fix: add a confirmation step (dialog, inline notice, or
undo-style toast) before/around the PATCH, i18n'd.

### U10 — no optimistic UI on settings controls
`webapp/src/components/SettingsScreen.tsx`: all controls (`ui_lang`,
`translation_lang`, `show_translations`, `bundesland`, reminder) call `save()`
and only reflect the new value once the PATCH round-trip resolves (component
docstring ~line 42-44: "Each control PATCHes on change... `state.data`... is
only replaced by a server-confirmed PATCH response"). Tap visibly lags,
risky-feeling on slow mobile. Fix: render the new value immediately on
interaction, roll back on a failed PATCH (there is already a
`settingsSaveErrorLabel` string to reuse for the rollback case).

### U12 — image question shows its text twice
`webapp/src/components/QuestionCard.tsx` lines 13-16 render the image
(`question.image_url`) and `question.text_de` unconditionally — for image
questions whose text is baked into the bitmap itself (Wappen/flags/maps/
ballot-paper composites, see `content/README.md`), the stem shows twice. Fix:
suppress the text line when an image is present and known to bake in the
stem, or otherwise dedupe — implementer's call on the exact signal (may need
a flag from the question payload, or may already be inferable from
`is_placeholder_options`-style option shape in `backend/core/randomization.py`
used for the shuffle exception).

### U13 — exam options reshuffle on leave/resume
`_session_envelope` (`backend/api/routes/exam.py:113-122`) calls
`generate_perm(question.options)` (`backend/core/randomization.py`) **fresh
on every call**, including every `GET /api/exam/state` poll — so leaving and
returning to an in-progress exam (or even a stray resync) re-shuffles the
current unanswered question's option order versus what the user saw before
leaving. Note: the 2026-07-18 hardening run already fixed the *countdown-
driven* reshuffle (1 Hz resync); this leave/return reshuffle is a separate,
still-open case, hit via the mount-effect / manual navigate-away-and-back
path rather than the countdown timer. Fix: the permutation for a given
`(session, question index)` must be stable across repeated envelope builds
while that question is still unanswered — e.g. persist the drawn perm (on
`ExamSession` or derived from a stored per-question seed) instead of
re-drawing it in `_session_envelope` every call. Must not change perm
generation for a *freshly served* question (first time that index is shown).

### U14 — duplicate "Back to dashboard" buttons + no translation expander in review
`webapp/src/components/ExamReview.tsx`: a "Back to dashboard" button renders
unconditionally near the top (the `onClick={onExit}` button right after the
progress line) AND again at the bottom when `isLast` is true (the
`{isLast ? strings.backToDashboardButton : strings.nextButton}` button) —
the final review screen shows two. Fix: dedupe (top button probably becomes
an "Exit early" affordance that's clearly distinct, or is removed in favor of
the bottom one). Also consider adding a translation expander to review cards
(German-only today, `ExamReview.tsx` renders `QuestionCard` without a
`translation` field on the payload) — `question_payload` for review calls
`IDENTITY_PERM`-based rendering with no translation attached
(`backend/api/routes/exam.py` `get_exam_review`, ~line 261); adding a
translation here is a nice-to-have within this item, not required if it needs
new backend plumbing beyond what's already there — implementer's call, note
in Status log if deferred.

### U16 — same control, different words in the bot and the Mini App
Found 2026-10-02 (architecture review). The same user sees both surfaces (the
bot result card links to the dashboard), but the copy differs:
- de: "⏹ Stop" (`backend/core/i18n.py:54`) vs "Stopp" (`webapp/src/i18n.ts:129`).
  "Stopp" is the correct German spelling.
- de: "🔍 Fehler ansehen" (`i18n.py:122`) vs "Fehler durchsehen" (`i18n.ts:150`).
- tr: "Hazır olma durumu" (`i18n.py:312`) vs "Hazır Olma" (`i18n.ts:333`).
Fix: choose one wording per concept and use it on both surfaces. Copy only;
no shared string catalogue.

### ~~U15 — German answer cards unnumbered vs. numbered translated options~~
**Moved to #31 and superseded** (2026-07-20). U15 proposed numbering both lists
so they could be matched by counting; the "Leben in DE" comparison showed the
incumbent removes the need to match at all by rendering each translation
inline under its own option button. #31 does that instead, which deletes the
`<ol>` this finding was about. Do not implement the numbering here.

### Out of scope
- U1 (#26), U2 (#27), U3 (#28), U11 (#29) — each has its own ticket.
- U15 — superseded by #31 (inline per-option translation).
- Arabic, bookmark/pin, search, TTS (§3(b) product gaps) — explicitly deferred
  to post-deploy, not part of this pass.
- Any change to the underlying SRS/readiness/exam scoring logic beyond what's
  needed for U13's perm-stability fix.

## Acceptance criteria
- [ ] U4: streak count renders correctly for n=1 in de/en/ru/tr on both
      surfaces (Mini App `StatRow`, bot `stats_text` + reminder); tests added
- [ ] U5: exam-result weakest list shows question text; heading renamed
      ("Weakest questions"/equivalent) in de/en/ru/tr; backend + frontend
      tests added
- [ ] U6: exam framing screen has a working back/cancel control; test added
- [ ] U7: practice Stop shows a session tally before exiting; test added
- [ ] U8: "Due for review" and "Questions to review" (or renamed equivalents)
      read as distinct concepts in de/en/ru/tr
- [ ] U9: changing Bundesland in Settings requires/shows a confirmation before
      the swap applies; test added
- [ ] U10: settings controls reflect the new value immediately on interaction,
      with rollback on a failed PATCH; test added
- [ ] U12: image questions no longer show duplicate stem text; test added
- [ ] U13: an in-progress exam's current-question option order is stable
      across a leave/return (or any repeated `GET /state`) while unanswered;
      regression test in `tests/test_exam_api.py` (or equivalent) proven to
      fail pre-fix
- [ ] U14: exam review shows exactly one unambiguous exit control at the end;
      translation expander added or explicitly deferred with a Status-log note
- [ ] U16: the listed controls use the same wording in the bot and the Mini App
- [ ] Full `pytest` + vitest suites green, ruff clean, `tsc && vite build`
      clean; Playwright e2e (`webapp/e2e/`) still passes

## Status log

- 2026-07-19 — ticket created from UX research findings U4-U15 (minus U1/U2/U3/U11, ticketed separately) / rec. 9
- 2026-07-20 — U15 removed from this cluster: superseded by #31 (inline per-option translation) after the "Leben in DE" comparison
- 2026-10-02 — architecture review: U4 extended to the bot strings; U16 added (bot/Mini App wording drift)
