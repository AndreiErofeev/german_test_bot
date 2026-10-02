"""i18n key completeness (issue #19): every key defined for German must also
be defined for en/ru/tr - `t()` silently falls back to German for a missing
key, so a plain lookup wouldn't catch a gap; this asserts each language's
dict actually carries every key itself.
"""

from __future__ import annotations

from backend.core.i18n import _STRINGS, UI_LANGS


def test_every_language_defines_every_german_key():
    german_keys = set(_STRINGS["de"])
    for lang in UI_LANGS:
        missing = german_keys - set(_STRINGS[lang])
        assert missing == set(), f"{lang} is missing keys: {missing}"


def test_no_language_has_stray_keys_not_in_german():
    german_keys = set(_STRINGS["de"])
    for lang in UI_LANGS:
        extra = set(_STRINGS[lang]) - german_keys
        assert extra == set(), f"{lang} has keys not defined for de: {extra}"


def test_practice_orientation_names_the_real_why_button():
    """QA 2026-10-02 #12: there is no 💡 button before the answer, so the
    intro must point at the post-answer Why? button by its real label."""
    for lang in UI_LANGS:
        text = _STRINGS[lang]["practice_orientation"]
        assert _STRINGS[lang]["why"] in text, lang
