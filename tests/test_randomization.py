"""backend.core.randomization (issue #15): the placeholder-options detector
(promoted from backend/bot/handlers/practice.py so bot + API share one
source of truth) plus the permutation helpers used to shuffle answer
options per presentation.

The must-not-shuffle rule: questions whose options are the literal
placeholder ["1", "2", "3", "4"] refer to numbered items ON a composite
image (Wappen, flags, maps, ballot papers) - the number in the picture is
the pairing, so shuffling would create wrong question-answer pairs.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

from backend.core.randomization import (
    IDENTITY_PERM,
    generate_perm,
    is_placeholder_options,
    permute,
)

CATALOG_PATH = Path(__file__).resolve().parent.parent / "content" / "questions.json"


# --- is_placeholder_options ---------------------------------------------------


def test_placeholder_options_are_detected():
    assert is_placeholder_options(["1", "2", "3", "4"]) is True


def test_textual_options_are_not_placeholder():
    assert is_placeholder_options(["Schwarz-Rot-Gold", "Blau-Weiß", "Grün", "Gelb"]) is False


def test_numeric_options_that_are_not_1234_are_not_placeholder():
    # Non-image questions where the number *is* the answer (years/counts)
    # must still shuffle - only the exact ["1","2","3","4"] sequence is the
    # image-pairing placeholder.
    assert is_placeholder_options(["1949", "1990", "1955", "1918"]) is False
    assert is_placeholder_options(["2", "3", "4", "1"]) is False


def test_detector_matches_exactly_36_questions_across_the_460_question_catalog():
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    questions = catalog["questions"]
    assert len(questions) == 460

    placeholder_qs = [q for q in questions if is_placeholder_options(q["options"])]
    assert len(placeholder_qs) == 36
    # every placeholder question is an image question - the placeholder only
    # makes sense paired with a composite image
    assert all(q.get("image") for q in placeholder_qs)


# --- generate_perm --------------------------------------------------------------


def test_generate_perm_for_placeholder_options_is_always_identity():
    rng = random.Random(1)
    for _ in range(20):
        assert generate_perm(["1", "2", "3", "4"], rng=rng) == IDENTITY_PERM


def test_generate_perm_for_textual_options_is_a_permutation_of_0123():
    perm = generate_perm(["a", "b", "c", "d"], rng=random.Random(7))
    assert sorted(perm) == list("0123")


def test_generate_perm_is_deterministic_given_a_seeded_rng():
    perm_a = generate_perm(["a", "b", "c", "d"], rng=random.Random(42))
    perm_b = generate_perm(["a", "b", "c", "d"], rng=random.Random(42))
    assert perm_a == perm_b


def test_generate_perm_varies_across_calls_without_a_fixed_seed():
    perms = {generate_perm(["a", "b", "c", "d"]) for _ in range(30)}
    assert len(perms) > 1, "expected at least some variation across 30 unseeded calls"


# --- permute ---------------------------------------------------------------------


def test_permute_reorders_items_by_the_permutation_string():
    assert permute(["a", "b", "c", "d"], "3210") == ["d", "c", "b", "a"]


def test_permute_identity_is_a_no_op():
    assert permute(["a", "b", "c", "d"], IDENTITY_PERM) == ["a", "b", "c", "d"]
