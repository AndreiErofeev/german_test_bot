# Hint rework: German-anchored memorization hints (issue #4)

Date: 2026-07-08. Rework of already-generated content on branch
`issue-4-content-generation`, triggered by the owner's review of
`docs/russian-content-spot-check.md`.

## Problem

Two problems surfaced during the owner's Russian sign-off review:

1. **Image questions reference the option number.** For the 43 image
   questions (`Wappen`/flags/maps), `options` are literally `["1","2","3","4"]`
   and `correct_index` points at one of them. Explanations and hints were
   written as "the answer is 4 / Nummer 4 / цифрой 4 / option 4". But the
   option order can be shuffled (in our practice loop and in the real exam),
   so a number-based hint is *wrong*, not merely weak. ~124/172 image `why`
   fields and ~119/172 image `hint` fields carry such a reference. Some image
   `why` texts also invent heraldic detail (Haiku never saw the images).

2. **Hints are not anchored in German.** The exam is strictly in German. A
   learner training with the RU/EN/TR translation who only occasionally taps
   "translation" needs the German trigger words to connect to the German
   answer at exam time. Current hints are often a pure target-language
   restatement with no German hook (e.g. ru #110 `"4 года — неизменный срок…"`).

## Decisions (owner-approved 2026-07-08)

- **Layered hints, en/ru/tr non-image only.** Keep the substance of the
  existing target-language 1-sentence hint, then append a short German
  **trigger → answer anchor** (prefixed `DE:`) built *extractively* from the
  question's German keyword and the German correct answer.
- **`de` non-image hints left untouched.** They are already German and were
  not flagged; reworking them would risk regressing good content (surgical
  changes). The German-anchor need only applies to translation readers.
- **Image questions → "just remember", all 4 languages.** Replace both `why`
  and `hint` for every image question with a fixed, honest per-language
  template: no option number, no invented visual description. This removes the
  number bug from `why` too (the owner confirmed fixing whys, not only hints).
- **Mechanism: Haiku swarm, hints only.** Regenerate just the `hint` field for
  non-image en/ru/tr. Translations, non-image `why` texts, and `de` hints stay
  byte-for-byte as reviewed. Image `why`/`hint` come from the deterministic
  template (no model call → zero hallucination, zero cost).

## Scope of change (`content/explanations.json` only)

| Records | Field(s) | Source |
|---|---|---|
| 417 non-image Q × {en,ru,tr} = 1251 | `hint` | Haiku swarm (layered) |
| 43 image Q × {de,en,ru,tr} = 172 | `why` + `hint` | deterministic template |
| everything else (de non-image hints, all non-image whys, all translations) | — | unchanged |

Total record count stays 1840 explanations / 1380 translations. `translations.json`
is not touched.

## Hint format

`<concise target-language meaning>. DE: <german trigger> → <german answer>.`

Examples (RU):
- #78 SPD → `СДПГ — социал-демократическая, старейшая партия Германии. DE: SPD = Sozialdemokratische Partei Deutschlands (S-P-D = 3 слова).`
- #110 Bundestag → `Бундестаг избирается на 4 года. DE: Bundestag → 4 Jahre.`
- #166 → `1989, ГДР, протесты за перемены. DE: «Wir sind das Volk» → Montagsdemonstrationen 1989.`

The anchor is extractive: the German words come from `text_de` and
`correct_text`, so the worker copies rather than invents. `≤ 2 sentences`.

## Image template (per language)

- `why`: states it is a picture task, that image order can change, and that
  there is no rule — memorize the correct image itself. No digit, no
  heraldic claim.
- `hint`: "picture question — the number is not a clue; memorize the correct image."

Update: the template now applies only to the 36 image questions with options
1–4. The 7 with text options get normal explanations.

## Pipeline

`pipelines/rework_hints.py`:
- `chunks` — writes per-(chunk × lang) input files under
  `.superpowers/sdd/hints/inputs/` for the 417 non-image questions, each record
  = `{scope, catalog_number, text_de, options, correct_text, current_hint}`.
- worker prompt `.superpowers/sdd/hints/PROMPT_TEMPLATE.md` — one Haiku worker
  per (chunk × lang) writes `{scope, catalog_number, lang, hint}` records to
  `.superpowers/sdd/hints/outputs/`.
- `merge` — loads committed `explanations.json`; overwrites image `why`+`hint`
  from the template; overwrites non-image en/ru/tr `hint` from validated swarm
  outputs; re-runs the existing injection screen + script sanity on new text;
  refuses to write on any coverage/injection/number-reference problem; writes
  `explanations.json` in the same sorted order + format as `merge_swarm.py`.

## Verification

- Existing `tests/test_generated_content.py` must stay green (coverage,
  non-empty, `why ≤ 900`, script sanity, injection screen).
- New test: no image-question `why`/`hint` contains an option-number reference
  (digit 1–4 token or number-word in any of the four languages).
- New test: every reworked non-image en/ru/tr hint carries a `DE:` anchor.
- `ruff` clean; full `pytest` green.
- Regenerate `docs/russian-content-spot-check.md` (seed 7, plus one image
  question) → fresh owner sign-off. Sign-off remains the merge gate for #4.
