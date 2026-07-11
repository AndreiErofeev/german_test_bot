"""Per-presentation answer-option shuffling (issue #15), shared by the bot
and (from issue #11 onward) the Mini App API so both inherit the same
must-not-shuffle rule.

The composite image itself shows four numbered choices for some image
questions (Wappen, flags, maps, ballot papers; see content/README.md); the
DB row's options for those are just the placeholder "1".."4", pairing the
number in the picture with the number in the answer. Shuffling would break
that pairing, so placeholder-numbered questions always get the identity
permutation. Everything else (textual options, and numeric options that are
themselves the answer, e.g. years) is safe to shuffle.
"""

from __future__ import annotations

import random

PLACEHOLDER_OPTIONS = [str(i) for i in range(1, 5)]

# perm[display_position] = catalog index of the option shown there.
IDENTITY_PERM = "0123"

# Shared default rng, so generate_perm's fallback agrees with its
# ``random.Random | None`` annotation (the `random` module itself is not a
# random.Random instance).
_DEFAULT_RNG = random.Random()


def is_placeholder_options(options: list[str]) -> bool:
    return options == PLACEHOLDER_OPTIONS


def generate_perm(options: list[str], rng: random.Random | None = None) -> str:
    """A 4-character digit string mapping display position -> catalog index.

    Placeholder-numbered image questions always get ``IDENTITY_PERM``
    (never shuffled); everything else gets a random permutation of "0123",
    freshly drawn on every call (one per presentation).
    """
    if is_placeholder_options(options):
        return IDENTITY_PERM
    rng = rng or _DEFAULT_RNG
    order = [0, 1, 2, 3]
    rng.shuffle(order)
    return "".join(str(i) for i in order)


def permute(items: list[str], perm: str) -> list[str]:
    """Reorder ``items`` (catalog order) into display order per ``perm``."""
    return [items[int(d)] for d in perm]
