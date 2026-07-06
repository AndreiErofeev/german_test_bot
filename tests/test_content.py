"""Content-validation tests for the ingested BAMF catalog (design §10).

These are the highest-value CI tests: they gate merges on the integrity of
content/questions.json — the data served to every user. They read the
committed JSON + image files only; they never hit BAMF.

Contract (issue #3 acceptance criteria):
- exactly 300 general questions + 10 for each of the 16 Bundesländer
- every question has exactly 4 options and exactly 1 correct answer
- no duplicate catalog numbers within a scope
- image-based questions reference an image file that resolves on disk
- every question carries a catalog_version
"""

import json
from pathlib import Path

import pytest

CONTENT_DIR = Path(__file__).resolve().parent.parent / "content"
CATALOG_PATH = CONTENT_DIR / "questions.json"

# The 16 German Bundesländer as ISO 3166-2:DE-style codes.
BUNDESLAND_CODES = {
    "BW", "BY", "BE", "BB", "HB", "HH", "HE", "MV",
    "NI", "NW", "RP", "SL", "SN", "ST", "SH", "TH",
}


@pytest.fixture(scope="module")
def catalog() -> dict:
    assert CATALOG_PATH.exists(), (
        f"{CATALOG_PATH} is missing — run `python -m pipelines.ingest` to build it"
    )
    with CATALOG_PATH.open(encoding="utf-8") as fh:
        return json.load(fh)


@pytest.fixture(scope="module")
def questions(catalog: dict) -> list[dict]:
    return catalog["questions"]


def test_catalog_has_version(catalog: dict):
    assert catalog.get("catalog_version"), "top-level catalog_version is required"


def test_total_question_count(questions: list[dict]):
    # 300 general + 16 states * 10 = 460
    assert len(questions) == 460


def test_exactly_300_general(questions: list[dict]):
    general = [q for q in questions if q["scope"] == "general"]
    assert len(general) == 300


def test_each_bundesland_has_10(questions: list[dict]):
    for code in BUNDESLAND_CODES:
        state_qs = [q for q in questions if q["scope"] == code]
        assert len(state_qs) == 10, f"{code} has {len(state_qs)} questions, expected 10"


def test_only_known_scopes(questions: list[dict]):
    valid = {"general"} | BUNDESLAND_CODES
    for q in questions:
        assert q["scope"] in valid, f"unknown scope {q['scope']!r}"


def test_four_options_each(questions: list[dict]):
    for q in questions:
        assert len(q["options"]) == 4, (
            f"{q['scope']}#{q['catalog_number']} has {len(q['options'])} options"
        )
        for opt in q["options"]:
            assert isinstance(opt, str) and opt.strip(), (
                f"{q['scope']}#{q['catalog_number']} has an empty option"
            )


def test_exactly_one_correct_answer(questions: list[dict]):
    for q in questions:
        idx = q["correct_index"]
        assert isinstance(idx, int) and 0 <= idx <= 3, (
            f"{q['scope']}#{q['catalog_number']} correct_index={idx!r} out of range"
        )


def test_stem_text_present(questions: list[dict]):
    for q in questions:
        assert q["text_de"].strip(), f"{q['scope']}#{q['catalog_number']} has empty text_de"


def test_catalog_number_ranges(questions: list[dict]):
    for q in questions:
        n = q["catalog_number"]
        if q["scope"] == "general":
            assert 1 <= n <= 300, f"general#{n} out of range"
        else:
            assert 1 <= n <= 10, f"{q['scope']}#{n} out of range"


def test_no_duplicate_catalog_number_per_scope(questions: list[dict]):
    seen: set[tuple[str, int]] = set()
    for q in questions:
        key = (q["scope"], q["catalog_number"])
        assert key not in seen, f"duplicate {key}"
        seen.add(key)


def test_every_question_has_catalog_version(questions: list[dict]):
    for q in questions:
        assert q.get("catalog_version"), (
            f"{q['scope']}#{q['catalog_number']} missing catalog_version"
        )


def test_image_references_resolve(questions: list[dict]):
    image_qs = [q for q in questions if q.get("image")]
    # there is at least one image-based question (federal eagle, Wappen, …)
    assert image_qs, "expected at least one image-based question"
    for q in image_qs:
        img_path = CONTENT_DIR / q["image"]
        assert img_path.exists(), (
            f"{q['scope']}#{q['catalog_number']} references missing image {q['image']}"
        )
        assert img_path.stat().st_size > 0, f"empty image {q['image']}"


def test_image_paths_are_relative(questions: list[dict]):
    for q in questions:
        if q.get("image"):
            assert not q["image"].startswith("/"), "image paths must be relative to content/"
