# Catalog content

Versioned, validated question data for the Einbürgerungstest trainer. Everything
here is generated from official BAMF sources by `pipelines/` and committed so
that catalog updates are reviewable diffs. The tests validate `questions.json`
(`tests/test_content.py`); they never contact BAMF.

## Source & provenance

The Einbürgerungstest catalog is **460 questions**: 300 nationwide ("Teil I –
Allgemeine Fragen") + 10 per Bundesland × 16 states ("Teil II"). Correct answers
are taken **verbatim** from the official source — nothing is paraphrased,
reconstructed, or filled in from memory.

Two official BAMF sources are combined, because neither alone is sufficient:

| Field | Source | Why |
|---|---|---|
| `text_de` (question stem) | **Published PDF** | The portal renders every stem as a bitmap image; the PDF is the only machine-readable, verbatim German text. |
| `options`, `correct_index` | **Interactive portal** | The PDF prints only empty checkboxes — it does **not** mark the correct answer. The portal does (per-option "richtige/falsche Antwort" labels). |
| `image` (image-based questions) | **Interactive portal** | The portal serves one ready-made composite picture per question (stem + numbered choices); the PDF stores the four choices as separate images that would have to be re-composited. |

Exact sources:

- **PDF** — "Gesamtfragenkatalog zum Test „Leben in Deutschland" und zum
  „Einbürgerungstest"", **Stand: 07.05.2025** (embedded PDF metadata title).
  <https://www.bamf.de/SharedDocs/Anlagen/DE/Integration/Einbuergerung/gesamtfragenkatalog-lebenindeutschland.pdf>
  A copy is committed at `content/raw/gesamtfragenkatalog.pdf` so the parse is
  reproducible offline.
- **Interactive portal** — "Fragenkatalog zur Testvorbereitung" (Oracle APEX app
  514). <https://oet.bamf.de/ords/oetut/f?p=514:1:0>
- **Retrieved:** 2026-07-04.
- **`catalog_version`:** `2025-05-07` (from the PDF "Stand").
- **Publisher / attribution:** Bundesamt für Migration und Flüchtlinge (BAMF).
  Used as an unofficial study aid with source attribution (design §11). Photo
  questions keep BAMF's own image credit in `image_credit`.

## How the two sources are joined (and cross-checked)

`pipelines/ingest.py` matches PDF and portal question-by-question (general #N ↔
portal #N; each state's 1–10 ↔ portal 301–310 with that Bundesland selected).

An anti-fabrication guard then proves each pair is the **same question**. What
the check actually asserts (see `_cross_check` in `pipelines/ingest.py`):

- Question stems must equal the PDF text byte-for-byte (`text_de` is *copied*
  from the PDF, and CI re-verifies the copy).
- For the portal-sourced options, diacritics are folded and each option's word
  tokens are looked up in the PDF question's text; an option "matches" when at
  least half of its tokens are found. **Every** option must match, with exactly
  three pinned exemptions (`REVIEWED_VARIANTS` in `pipelines/ingest.py`) where
  the two official sources word a single distractor differently — PDF
  "Kirchensteuer" vs portal "Kirchensteuern" (#35), "Hausratsversicherung" vs
  "Hausratversicherung" (#45), "Selbstständige" vs "Selbständige" (#135) —
  each manually reviewed against both sources. The allowlist is keyed on the
  exact option text, so it cannot silently widen.
- Image-based questions whose options are just "1"–"4" carry no words to match
  and are verified by their composite image instead.

This is an *identity* guarantee (right answer attached to the right question),
not a claim that option wording is identical across the two sources — option
text is served verbatim from the portal, the source that marks the answer.
Violations are enforced, not advisory: `pipelines/ingest.py` exits non-zero and
refuses to write `questions.json`, and the tests re-run the same checks against
the committed PDF and JSON (`tests/test_cross_check.py`, offline).

Image-based questions are detected by the height of the portal's composite stem
image: text stems render as a short strip, picture questions are tall.

## Regenerating

```bash
pip install -e ".[pipeline]"
python -m pipelines.ingest            # scrape BAMF + rebuild questions.json + images
python -m pipelines.ingest --build    # rebuild from the cached raw scrape only (no network)
```

## Files

- `questions.json` — the validated catalog (schema below).
- `images/` — composite PNGs for image-based questions, named `<scope>_<NNN>.png`.
- `raw/gesamtfragenkatalog.pdf` — committed source PDF.
- `raw/portal_scrape.json` — cached portal harvest (options + correct answer +
  image flag per question), so the join is reproducible without re-scraping.

## `questions.json` schema

Issue #4 (translations + explanations) consumes this, so it is stable and
precise.

```jsonc
{
  "catalog_version": "2025-05-07",
  "source": { "pdf": "…", "portal": "…", "catalog_version": "2025-05-07",
              "publisher": "Bundesamt für Migration und Flüchtlinge (BAMF)" },
  "generated_by": "pipelines/ingest.py",
  "question_count": 460,
  "questions": [
    {
      "catalog_number": 1,          // int. 1–300 for general; 1–10 per state.
      "scope": "general",           // "general" or a Bundesland code (see below).
      "text_de": "In Deutschland …",// verbatim German stem (from the PDF).
      "options": ["…", "…", "…", "…"], // exactly 4, verbatim (from the portal).
      "correct_index": 3,           // 0-based index into options; exactly one.
      "topic": null,                // reserved; not populated in v1.
      "image": "images/general_021.png", // path relative to content/, or null.
      "image_credit": null,         // "© …" attribution for photo questions, or null.
      "catalog_version": "2025-05-07"
    }
  ]
}
```

`(scope, catalog_number)` is the natural key (unique). Bundesland codes:

```
BW Baden-Württemberg   BY Bayern            BE Berlin              BB Brandenburg
HB Bremen              HH Hamburg           HE Hessen              MV Mecklenburg-Vorpommern
NI Niedersachsen       NW Nordrhein-Westf.  RP Rheinland-Pfalz     SL Saarland
SN Sachsen             ST Sachsen-Anhalt    SH Schleswig-Holstein  TH Thüringen
```

For image-based questions the four `options` may be `"1"…"4"` (the choices live
in the composite `image`); `text_de` still holds the verbatim question stem.

## Translations & explanations (issue #4)

> `pipelines/merge_swarm.py`, `pipelines/rework_hints.py` and
> `tests/test_generated_content.py` were moved off `main` on 2026-12-17. They
> live on the `content-pipeline` branch. Use that branch to regenerate content.

Issue #4 adds two more content files, generated by a swarm of parallel Haiku
sub-agents rather than by scraping (design §7): `pipelines/swarm_chunks.py`
splits the catalog into fixed chunks and `pipelines/merge_swarm.py` validates
and merges the swarm's per-chunk output. Same natural-key discipline as
`questions.json`: every record is keyed on `(scope, catalog_number, lang)`.

### `translations.json`

EN/RU/TR translations of the question stem and its 4 options. Options are
translated **in the same order as the German original**, so `correct_index`
from `questions.json` stays valid against the translated `options` array too.

```jsonc
[
  {
    "scope": "general",
    "catalog_number": 1,
    "lang": "en",                // "en" | "ru" | "tr"
    "text": "In Germany, people may openly say something against the government because …",
    "options": ["…", "…", "…", "…"]  // exactly 4, same order as questions.json
  }
]
```

Coverage: 460 questions × 3 languages = 1,380 records.

### `explanations.json`

A short pedagogical explanation of the correct answer, in DE/EN/RU/TR, plus a
memorization hint.

```jsonc
[
  {
    "scope": "general",
    "catalog_number": 1,
    "lang": "de",                // "de" | "en" | "ru" | "tr"
    "why": "…",                  // explains why the correct answer is correct; ≤ ~120 words
    "hint": "…"                  // 1-2 sentence memorization aid (mnemonic/association/pattern)
  }
]
```

Coverage: 460 questions × 4 languages = 1,840 records.

### How these are generated

`pipelines/swarm_chunks.py` deterministically splits the 460 questions into
10 fixed chunks of 46 (general questions ordered by `catalog_number`, then
Bundesland scopes alphabetically by code, then `catalog_number`) and writes
them to `.superpowers/sdd/swarm/inputs/` (gitignored staging, not part of the
repository). A swarm of parallel Haiku sub-agents — one per (chunk ×
language), following `pipelines/prompts/content_swarm.md` — each write
one staging output file to `.superpowers/sdd/swarm/outputs/`.
`pipelines/merge_swarm.py` then validates every staging output (exact ID
coverage of its own chunk, 4 options per translation, non-empty `why`/`hint`,
a per-language script sanity check, and a screen for instruction-like
injection text) and merges them into the two files documented above, sorted
deterministically by `(scope, catalog_number, lang)`. Any validation problem
stops the merge and nothing is written — the tool lists every problem with
its chunk and question identifiers.

`tests/test_generated_content.py` re-validates the committed
`translations.json` and `explanations.json`.

Regenerate:

```bash
python -m pipelines.swarm_chunks           # (re)write the 10 staging input chunks
# … dispatch the Haiku swarm to fill .superpowers/sdd/swarm/outputs/ …
python -m pipelines.merge_swarm            # full validate + merge (all 10 chunks x 4 langs)
python -m pipelines.merge_swarm --partial  # validate whatever exists so far; never merges
```

## Hints

The `hint` field in `explanations.json` was reworked after the owner's Russian
review (2026-07-08, `pipelines/rework_hints.py`):

- **en/ru/tr hints of non-image questions:**
  `<meaning in the target language>. DE: <German trigger> → <German answer>.`
  At most 2 sentences. The German words are copied from `text_de` and the
  correct option, not invented. Reason: the exam is German only, so a learner
  who reads the translation needs a German hook.
- **de hints of non-image questions:** not changed.
- **Image questions with options "1"–"4" (36):** `why` and `hint` in all four
  languages come from a fixed per-language template. No option number (the
  option order can be shuffled) and no invented visual detail (the workers
  never saw the images).
- The other 7 image questions have text options and get normal explanations,
  so 424 questions get swarm hints.

Regenerate:

```bash
python -m pipelines.rework_hints chunks   # write the swarm inputs to .superpowers/sdd/hints/inputs/
# … dispatch Haiku workers with pipelines/prompts/hint_rework.md; they write .superpowers/sdd/hints/outputs/ …
python -m pipelines.rework_hints merge    # validate + rewrite explanations.json
```

`merge` refuses to write on any coverage, injection or option-number problem.
`tests/test_generated_content.py` checks that no image-question text names an
option number and that each reworked hint has a `DE:` anchor.

## Sign-offs

Answers checked 25/25 against the BAMF portal on 2026-07-06. The owner signed
off a Russian sample on 2026-07-09. The sign-off sheets are in git history
(`docs/answer-spot-check.md`, `docs/russian-content-spot-check.md`).
