"""CI enforcement of the PDF↔portal identity guarantee (no network).

content/README.md promises that every shipped question is provably the same
question in both official BAMF sources. `pipelines/ingest.py` enforces that at
ingest time (exits non-zero, refuses to write); these tests re-run the same
checks on every CI run against the *committed* artifacts — the committed source
PDF and the committed questions.json — so the guarantee cannot silently rot
through a hand-edit or a bad regeneration.
"""

import json
from pathlib import Path

import pytest

from pipelines.ingest import PDF_PATH, _cross_check
from pipelines.parse_pdf import parse_pdf

CATALOG_PATH = Path(__file__).resolve().parent.parent / "content" / "questions.json"


@pytest.fixture(scope="module")
def pdf_questions() -> dict:
    assert PDF_PATH.exists(), f"{PDF_PATH} is missing — the committed source PDF is required"
    return {(q.scope, q.number): q for q in parse_pdf(PDF_PATH)}


@pytest.fixture(scope="module")
def questions() -> list[dict]:
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))["questions"]


def test_pdf_parses_to_exactly_460_questions(pdf_questions):
    assert len(pdf_questions) == 460


def test_every_stem_matches_the_pdf_verbatim(pdf_questions, questions):
    """text_de is sourced from the PDF, so it must equal the parse byte-for-byte."""
    for q in questions:
        pdf_q = pdf_questions.get((q["scope"], q["catalog_number"]))
        assert pdf_q is not None, f"{q['scope']}#{q['catalog_number']} not found in the PDF"
        assert q["text_de"] == pdf_q.stem, (
            f"{q['scope']}#{q['catalog_number']} stem diverges from the PDF:\n"
            f"  json: {q['text_de']!r}\n  pdf:  {pdf_q.stem!r}"
        )


def test_every_question_passes_the_identity_cross_check(pdf_questions, questions):
    """Options (portal-sourced) must prove they belong to the same PDF question."""
    problems: list[str] = []
    for q in questions:
        pdf_q = pdf_questions[(q["scope"], q["catalog_number"])]
        _cross_check(q["scope"], q["catalog_number"], {"options": q["options"]}, pdf_q, problems)
    assert problems == []
