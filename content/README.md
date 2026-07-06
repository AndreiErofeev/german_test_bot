# Catalog content

Versioned, validated question data for the Einbürgerungstest trainer. Everything
here is generated from official BAMF sources by `pipelines/` and committed so
that catalog updates are reviewable diffs. CI validates `questions.json`
(`tests/test_content.py`); it never contacts BAMF.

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
refuses to write `questions.json`, and CI re-runs the same checks against the
committed PDF and JSON on every change (`tests/test_cross_check.py`, offline).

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
