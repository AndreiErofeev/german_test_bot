"""Extract verbatim question stems from the official BAMF PDF catalog.

Why the PDF (and not the portal) for the stem text: on oet.bamf.de every
question stem is rendered as a bitmap image, so the only machine-readable,
verbatim German stem text is in the published "Gesamtfragenkatalog" PDF. The
portal is used elsewhere for the answer options + the correct answer (which the
PDF does not mark) — see pipelines/portal.py.

The PDF is quirky:
- Two different "empty checkbox" glyphs mark answer options: Wingdings2 U+F0A3
  (older questions) and Arial U+25A1 "□" (the 2025 Jewish-life/Israel block).
  The stem is simply everything between the "Aufgabe N" header and the first
  such marker, so we don't need to parse the options here at all.
- Section headers "Aufgabe 16" are sometimes split across two spans
  ("Aufgabe" + "16").
- A few 2025 questions repeat the number inline ("184. Auf welcher …"); we strip
  that leading duplicate.
- Question numbering restarts at 1 inside each "Bundesland <Name>" (Teil II)
  section.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import fitz  # PyMuPDF

from pipelines.bundesland import NAME_TO_CODE

# Option-marker glyphs: an option starts here, so the stem ends here.
_MARKER_CHARS = {"", "□", "☐"}
_FOOTER_RE = re.compile(r"^\s*Seite \d+ von \d+\s*$")
_HEADER_RE = re.compile(r"^\s*Aufgabe\s*(\d+)?\s*$")
# Section header like "Teil II Fragen für das Bundesland Baden-Württemberg".
_BUNDESLAND_RE = re.compile(r"Bundesland\s+(\S.*?)\s*$")
# Image-answer questions label their picture options "Bild 1 … Bild 4"; those
# labels sit before the first checkbox glyph and get swept into the stem.
_BILD_TAIL_RE = re.compile(r"(?:\s*Bild\s+\d+)+\s*$")


@dataclass
class PdfQuestion:
    scope: str  # "general" or a Bundesland code
    number: int  # 1..300 (general) or 1..10 (per state)
    stem: str
    block_text: str  # normalised stem + all options, for cross-checking the portal
    page: int  # 1-based PDF page, for provenance
    credit: str | None = None  # "© …" image attribution, lifted out of the stem
    markers: int = field(default=0)  # option markers seen (sanity only)


def _is_marker(span: dict) -> bool:
    font = span["font"]
    text = span["text"]
    if font.startswith("Wingdings"):
        return True
    return any(ch in _MARKER_CHARS for ch in text)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def parse_pdf(pdf_path: str | Path) -> list[PdfQuestion]:
    """Return every question's verbatim stem, in document order."""
    doc = fitz.open(pdf_path)
    questions: list[PdfQuestion] = []

    scope = "general"
    cur: PdfQuestion | None = None
    stem_parts: list[str] = []
    block_parts: list[str] = []
    seen_marker = False
    awaiting_number = False  # saw a bare bold "Aufgabe", number is in the next span

    def flush() -> None:
        nonlocal cur, stem_parts, block_parts, seen_marker
        if cur is not None:
            stem = _norm(" ".join(stem_parts))
            # strip a duplicated inline number prefix like "184. "
            stem = re.sub(rf"^{cur.number}\.\s+", "", stem)
            # strip trailing "Bild 1 … Bild 4" picture-option labels
            stem = _BILD_TAIL_RE.sub("", stem).strip()
            # lift a trailing image credit "© Deutscher Bundestag/…" out of the stem
            credit = re.search(r"(©\s.*)$", stem)
            if credit:
                cur.credit = credit.group(1).strip()
                stem = stem[: credit.start()].strip()
            cur.stem = stem
            cur.block_text = _norm(" ".join(block_parts))
            questions.append(cur)
        cur, stem_parts, block_parts, seen_marker = None, [], [], False

    for pno in range(doc.page_count):
        for block in doc[pno].get_text("dict")["blocks"]:
            if block.get("type") == 1:  # image block — irrelevant to stem text
                continue
            for line in block.get("lines", []):
                for span in line["spans"]:
                    raw = span["text"]
                    if not raw.strip():
                        continue
                    bold = "Bold" in span["font"]
                    stripped = raw.strip()

                    if _is_marker(span):
                        if cur is not None:
                            seen_marker = True
                            cur.markers += 1
                        continue

                    if bold and awaiting_number and stripped.isdigit():
                        flush()
                        cur = PdfQuestion(scope, int(stripped), "", "", pno + 1)
                        awaiting_number = False
                        continue

                    if bold:
                        header = _HEADER_RE.match(raw)
                        if header:
                            if header.group(1):
                                flush()
                                cur = PdfQuestion(scope, int(header.group(1)), "", "", pno + 1)
                            else:
                                awaiting_number = True
                            continue
                        bl = _BUNDESLAND_RE.search(stripped)
                        if bl and bl.group(1) in NAME_TO_CODE:
                            scope = NAME_TO_CODE[bl.group(1)]
                            continue
                        if stripped.startswith("Teil") or stripped == "Allgemeine Fragen":
                            continue

                    if _FOOTER_RE.match(raw):
                        continue

                    if cur is None:
                        continue
                    block_parts.append(raw)
                    if not seen_marker:
                        stem_parts.append(raw)

    flush()
    return questions


if __name__ == "__main__":  # pragma: no cover - manual inspection helper
    import sys

    qs = parse_pdf(sys.argv[1])
    from collections import Counter

    by_scope = Counter(q.scope for q in qs)
    print(f"parsed {len(qs)} questions; scopes: {dict(by_scope)}")
    for q in qs[:3]:
        print(f"  {q.scope}#{q.number}: {q.stem!r}")
