"""i18n key completeness (issue #19): every key defined for German must also
be defined for en/ru/tr - `t()` silently falls back to German for a missing
key, so a plain lookup wouldn't catch a gap; this asserts each language's
dict actually carries every key itself.
"""

from __future__ import annotations

import re
from pathlib import Path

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


def _webapp_strings(lang: str) -> dict[str, str]:
    """`key: "value"` pairs of one language block in webapp/src/i18n.ts."""
    src = (Path(__file__).resolve().parent.parent / "webapp/src/i18n.ts").read_text("utf-8")
    block = re.search(rf"\n  {lang}: \{{\n(.*?)\n  \}},", src, re.S).group(1)
    return dict(re.findall(r'^\s+(\w+): "([^"]*)",$', block, re.M))


def test_bot_and_mini_app_use_one_wording_per_concept():
    """QA 2026-10-02 #16: the same concept has the same words on both surfaces."""
    for lang in UI_LANGS:
        app = _webapp_strings(lang)
        bot = _STRINGS[lang]
        if lang in ("ru", "tr"):  # de/en already match ("Fällig", "Due")
            assert f"📚 {app['homeDueLabel']}: {{due}}" in bot["stats_text"], lang
        assert bot["exam_missed_questions_header"] == f"{app['examWeakestTitle']}:", lang
        assert bot["exam_review_button"] == f"🔍 {app['examReviewButton']}", lang
    assert "Übersicht" in _STRINGS["de"]["open_dashboard"]


def test_stale_question_toast_names_the_way_out():
    """G1 review: the stale practice-question toast must tell the user what to do."""
    for lang in UI_LANGS:
        assert "/start" in _STRINGS[lang]["question_stale"], lang


def test_support_reply_hint_says_the_reply_goes_to_support():
    """Same meaning in every language: "Reply to this message to answer support"."""
    support_word = {"de": "Support", "en": "support", "ru": "поддержк", "tr": "Desteğ"}
    for lang in UI_LANGS:
        assert support_word[lang] in _STRINGS[lang]["support_reply_hint"], lang
