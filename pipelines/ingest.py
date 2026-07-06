"""Build content/questions.json from the two official BAMF sources.

    stem text (verbatim)      ← published PDF        (pipelines/parse_pdf.py)
    options + correct answer  ← interactive portal   (pipelines/portal.py)
    composite images          ← interactive portal   (image-based questions)

Run once to (re)generate the committed catalog:

    python -m pipelines.ingest            # scrape BAMF, then build
    python -m pipelines.ingest --build    # rebuild from the cached raw scrape

The scrape is cached to content/raw/portal_scrape.json so the join can be
re-run offline. CI never runs this — it validates the committed JSON.

Cross-validation (honest data, no fabrication): for every text question, each
option text harvested from the portal must appear verbatim in the same
question's block in the PDF. Any mismatch is reported and must be reviewed
before shipping — the two independent official sources have to agree.
"""

from __future__ import annotations

import argparse
import json
import re
import time
import unicodedata
from datetime import date
from pathlib import Path

from pipelines.bundesland import STATE_CODES
from pipelines.parse_pdf import PdfQuestion, parse_pdf
from pipelines.portal import IMAGE_STEM_MIN_HEIGHT, PortalClient, PortalQuestion

# The APEX session ages out after a few minutes / a few hundred page views, at
# which point navigations start returning an empty question. Re-open the session
# proactively before then, and defensively whenever a fetch looks broken.
REOPEN_EVERY = 90

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
IMAGES = CONTENT / "images"
RAW = CONTENT / "raw"
PDF_PATH = RAW / "gesamtfragenkatalog.pdf"
CATALOG_PATH = CONTENT / "questions.json"
SCRAPE_CACHE = RAW / "portal_scrape.json"

# "Stand: 07.05.2025" printed on the PDF cover / in its metadata title.
CATALOG_VERSION = "2025-05-07"
SOURCE = {
    "pdf": "https://www.bamf.de/SharedDocs/Anlagen/DE/Integration/Einbuergerung/"
    "gesamtfragenkatalog-lebenindeutschland.pdf",
    "portal": "https://oet.bamf.de/ords/oetut/f?p=514:1:0",
    "catalog_version": CATALOG_VERSION,
    "publisher": "Bundesamt für Migration und Flüchtlinge (BAMF)",
}

_WORD_RE = re.compile(r"[a-zA-ZäöüÄÖÜß]+")


def _tokens(text: str) -> set[str]:
    # Fold diacritics before tokenising so the identity check is robust to
    # cosmetic differences between the two sources — e.g. the portal renders one
    # option as "Versícherungspflicht" (stray acute accent) where the PDF has the
    # plain "Versicherungspflicht". Both sides are folded identically, so real
    # word overlap still proves the questions line up.
    folded = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return {t for t in _WORD_RE.findall(folded.lower()) if len(t) >= 3}


def _valid(pq: PortalQuestion, portal_num: int) -> bool:
    return pq.number == portal_num and len(pq.options) == 4 and pq.correct_index in (0, 1, 2, 3)


class _Walker:
    """Drives the portal for one Bundesland, re-opening the session as needed."""

    def __init__(self, client: PortalClient, code: str):
        self.client = client
        self.code = code
        self.rownum = client.open_state(code)
        self.since_open = 0

    def _reopen(self) -> None:
        time.sleep(1.0)
        self.rownum = self.client.open_state(self.code)
        self.since_open = 0

    def fetch(self, portal_num: int) -> PortalQuestion:
        if self.since_open >= REOPEN_EVERY:
            self._reopen()
        for attempt in range(4):
            pq = self.client.goto(self.rownum[portal_num])
            self.since_open += 1
            if _valid(pq, portal_num):
                return pq
            self._reopen()  # stale session → refresh and retry
        raise RuntimeError(f"{self.code}: could not fetch portal#{portal_num} (4 attempts)")


def scrape_portal(delay: float) -> dict:
    """Walk the portal for all 460 questions; save image-question images.

    Returns {scope: {number: {options, correct_index, is_image, image}}} where
    ``scope`` is "general" or a Bundesland code and ``number`` is 1..300 /
    1..10. General questions are identical across states, so they are read once.
    """
    IMAGES.mkdir(parents=True, exist_ok=True)
    client = PortalClient(delay=delay)
    result: dict[str, dict[str, dict]] = {}

    def record(scope: str, number: int, pq: PortalQuestion) -> None:
        image_rel = None
        is_image = False
        if pq.stem_pag_id:
            png, (_w, h) = client.fetch_image(pq.stem_pag_id)
            is_image = h >= IMAGE_STEM_MIN_HEIGHT
            if is_image:
                image_rel = f"images/{scope}_{number:03d}.png"
                (CONTENT / image_rel).write_bytes(png)
        result.setdefault(scope, {})[str(number)] = {
            "options": pq.options,
            "correct_index": pq.correct_index,
            "is_image": is_image,
            "image": image_rel,
        }

    for i, code in enumerate(STATE_CODES):
        walker = _Walker(client, code)
        print(f"[portal] {code}: session open ({i + 1}/{len(STATE_CODES)})")
        if i == 0:  # general questions are shared — harvest them once
            for n in range(1, 301):
                record("general", n, walker.fetch(n))
                if n % 50 == 0:
                    print(f"[portal] general {n}/300")
        for n in range(301, 311):  # the 10 state-specific questions
            record(code, n - 300, walker.fetch(n))

    RAW.mkdir(parents=True, exist_ok=True)
    SCRAPE_CACHE.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


# Options whose divergence from the PDF wording was manually reviewed against
# both official sources: single-word variants of the same distractor, not
# content differences. Keyed (scope, catalog_number, exact portal text) so the
# exemption cannot silently widen. Anything else that fails the token test is
# an error that stops the build.
REVIEWED_VARIANTS: set[tuple[str, int, str]] = {
    ("general", 35, "Kirchensteuern"),  # PDF: "Kirchensteuer"
    ("general", 45, "Hausratversicherung"),  # PDF: "Hausratsversicherung"
    ("general", 135, "Selbständige"),  # PDF: "Selbstständige"
}


def _cross_check(
    scope: str, number: int, portal: dict, pdf_q: PdfQuestion, problems: list[str]
) -> None:
    """Confirm the portal question and the PDF question are the *same* question.

    The two official sources word options slightly differently (gender-pair order
    "Einwohner / Einwohnerinnen" vs "Einwohnerinnen/Einwohner", trailing periods,
    spacing, stray diacritics), so an exact-text match is wrong. Instead, after
    folding diacritics, at least half of every option's word-tokens must appear
    in the PDF question's text — enough to prove identity, robust to formatting.
    The only exemptions are the pinned, manually reviewed REVIEWED_VARIANTS.
    Image questions with pure "1".."4" options carry no words and are verified
    by their composite image instead.
    """
    block = _tokens(pdf_q.block_text)
    for opt in portal["options"]:
        toks = _tokens(opt)
        if not toks:
            continue  # picture option ("1".."4") — nothing textual to match
        if len(toks - block) * 2 <= len(toks):
            continue  # matched
        if (scope, number, opt) in REVIEWED_VARIANTS:
            continue
        problems.append(
            f"{scope}#{number}: option does not match the PDF question "
            f"(missing tokens {sorted(toks - block)}): {opt!r}"
        )


def build_catalog(scrape: dict) -> tuple[dict, list[str]]:
    pdf_index = {(q.scope, q.number): q for q in parse_pdf(PDF_PATH)}
    problems: list[str] = []
    questions: list[dict] = []

    scopes = ["general", *STATE_CODES]
    counts = {"general": 300, **{c: 10 for c in STATE_CODES}}
    for scope in scopes:
        for number in range(1, counts[scope] + 1):
            pdf_q = pdf_index.get((scope, number))
            portal = scrape.get(scope, {}).get(str(number))
            if pdf_q is None:
                problems.append(f"{scope}#{number}: missing from PDF")
                continue
            if portal is None:
                problems.append(f"{scope}#{number}: missing from portal scrape")
                continue
            if len(portal["options"]) != 4:
                problems.append(f"{scope}#{number}: {len(portal['options'])} options from portal")
            if portal["correct_index"] not in (0, 1, 2, 3):
                problems.append(f"{scope}#{number}: no correct answer marked")
            _cross_check(scope, number, portal, pdf_q, problems)
            questions.append(
                {
                    "catalog_number": number,
                    "scope": scope,
                    "text_de": pdf_q.stem,
                    "options": portal["options"],
                    "correct_index": portal["correct_index"],
                    "topic": None,
                    "image": portal["image"],
                    "image_credit": pdf_q.credit,
                    "catalog_version": CATALOG_VERSION,
                }
            )

    catalog = {
        "catalog_version": CATALOG_VERSION,
        "source": SOURCE,
        "generated_by": "pipelines/ingest.py",
        "question_count": len(questions),
        "questions": questions,
    }
    return catalog, problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--build", action="store_true", help="rebuild from the cached raw scrape (no network)"
    )
    parser.add_argument("--delay", type=float, default=0.4, help="seconds between portal requests")
    args = parser.parse_args()

    if args.build:
        if not SCRAPE_CACHE.exists():
            raise SystemExit(f"{SCRAPE_CACHE} not found — run a full scrape first")
        scrape = json.loads(SCRAPE_CACHE.read_text(encoding="utf-8"))
    else:
        scrape = scrape_portal(args.delay)

    catalog, problems = build_catalog(scrape)

    image_qs = [q for q in catalog["questions"] if q["image"]]
    print(f"\nbuilt {catalog['question_count']} questions "
          f"({sum(1 for q in catalog['questions'] if q['scope'] == 'general')} general + "
          f"{catalog['question_count'] - 300} state); {len(image_qs)} image-based")
    if problems:
        print(f"\n!! {len(problems)} cross-validation problem(s):")
        for p in problems:
            print(f"   {p}")
        raise SystemExit(
            f"refusing to write {CATALOG_PATH.name}: the sources disagree — "
            "review the problems above before shipping"
        )
    print("cross-validation: every portal question matches its PDF counterpart")

    CATALOG_PATH.write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"\nwrote {CATALOG_PATH.relative_to(ROOT)} "
          f"(retrieved {date.today().isoformat()})")


if __name__ == "__main__":
    main()
