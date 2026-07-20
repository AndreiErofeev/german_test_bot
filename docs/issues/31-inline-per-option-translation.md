---
id: 31
title: "Render translations inline under each option instead of behind an expander"
github: not filed yet
status: not started
agent_model: sonnet
blocked_by: []
branch: issue-31-inline-per-option-translation
---

## What to build

Competitor-driven core-loop fix (`docs/2026-07-19-competitor-and-ux-research.md`
§1, learning-flow comparison against "Leben in DE",
[App Store](https://apps.apple.com/de/app/leben-in-de/id1192572714) — 45K
ratings, the market leader). **Supersedes U15**, which was previously bundled
into the #30 polish cluster; U15's numbering workaround is dropped in favour of
the layout change below, and the U15 sub-item is removed from #30.

Today the translation is a **collapsible block, separated from the options**:
`webapp/src/components/QuestionCard.tsx:17-27` renders a `<details>` containing
the translated stem and an `<ol>` of translated options, while
`webapp/src/components/OptionList.tsx:33-44` renders the German options as
unnumbered buttons elsewhere on the screen. Mapping a translated option back to
its German button therefore requires (a) opening the expander and (b) counting
list positions — the workaround U15 proposed was to number both lists.

The market leader instead renders the translation **inline, always-on, directly
beneath each line**: the translated stem sits under the German stem, and each
option button carries its own translated text as a second, visually secondary
line. Nothing to open, nothing to count, eyes never leave the option being read.
For an audience whose entire reason to use the product is that German is hard,
this is the single most-used interaction in the app, and we are measurably worse
at it than the incumbent.

The data already supports this with **no backend change**:
`backend/api/routes/practice.py`'s `question_payload` (lines 61-84) builds
`translation.options` from the *same* `catalog_indices` permutation as
`options`, so `question.translation.options[i]` is already the translation of
`question.options[i]` — they are positionally aligned today.

Evidence: `docs/2026-07-19-competitor-and-ux-research.md` §1 (learning-flow gap
2) — supersedes finding U15 in the §2 table.

### Proposed scope

- Pass the (already index-aligned) translated options into `OptionList` and
  render each option button as two lines: German primary, translation secondary
  (smaller / muted, mirroring the incumbent's italic-grey treatment). Styling
  lives in `webapp/src/styles.css` alongside the existing `.option-button`
  rules.
- In `QuestionCard`, render the translated stem inline under `text_de` instead
  of inside `<details>`; drop the `<details>`/`<summary>`/`<ol>` block and the
  now-unused `translationToggleLabel` string (remove it from all four languages
  in `webapp/src/i18n.ts` and from the `Strings` type).
- Gating is unchanged: the server only sends `translation` when
  `translations_enabled(user)` (the `show_translations` setting), so a user who
  wants German-only still turns it off in Settings. Inline-always is only
  "always" within that existing opt-in.

**Tradeoff to accept deliberately:** this trades vertical space for zero
interaction cost — a translated question is roughly twice as tall. That is the
incumbent's bet and it is the right one for this audience, but check the
400×850 phone viewport still reads well without the option list falling below
the fold on the longest question in the catalog.

### Out of scope
- Any backend change — `question_payload`'s alignment already holds.
- Exam screens: the exam deliberately never sends a translation (issue #11 part
  A), so `OptionList`'s exam usage must keep working unchanged with no
  translation prop.
- Adding translations to exam **review** — that is #30's U14 item, still its
  own open question.
- The `show_translations` setting itself, and the translation-language picker.

## Acceptance criteria
- [ ] In practice with translations enabled, each German option button shows its
      translation directly beneath it, with no expander to open
- [ ] The translated stem renders inline beneath the German stem; the
      `<details>` expander and `translationToggleLabel` are gone from
      `QuestionCard.tsx` and `i18n.ts` (all four languages + the `Strings` type)
- [ ] Option/translation pairing is asserted, not assumed: a vitest case with a
      non-identity permutation proves button *i* shows the translation of the
      German text on button *i*
- [ ] `OptionList` still renders correctly with no translation supplied (exam
      path, and practice with `show_translations` off) — test covers both
- [ ] U15's numbering workaround is NOT implemented (superseded), and the U15
      sub-item is removed from `docs/issues/30-ux-polish-cluster.md` including
      its acceptance-criteria line
- [ ] Layout verified at the 400×850 phone viewport on the longest catalog
      question with translation on
- [ ] Full vitest suite green, `tsc && vite build` clean, Playwright e2e still
      passes

## Status log

- 2026-07-20 — ticket created from the "Leben in DE" learning-flow comparison; supersedes U15 (was in #30)
