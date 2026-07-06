"""Minimal i18n dict for onboarding chrome (issue #5).

Question content stays German-only at this stage (translations = issue #6);
this covers only the onboarding prompts/buttons, which design §6 requires to
be localized from step 1 (UI language choice) onward.
"""

from __future__ import annotations

UI_LANGS: list[str] = ["de", "en", "ru", "tr"]

# Native display names for language-choice buttons (shown before any
# language has been picked, so they're never "translated").
UI_LANG_LABELS: dict[str, str] = {
    "de": "Deutsch",
    "en": "English",
    "ru": "Русский",
    "tr": "Türkçe",
}

# Shown before the UI language is known, so it's spelled out in all four.
CHOOSE_UI_LANG_PROMPT = (
    "Wähle deine Sprache / Choose your language / Выберите язык / Dilinizi seçin:"
)

_STRINGS: dict[str, dict[str, str]] = {
    "de": {
        "choose_translation_lang": (
            "Möchtest du Übersetzungen? Wähle eine Sprache oder „Keine“."
        ),
        "choose_bundesland": "In welchem Bundesland lebst du?",
        "none": "Keine",
        "setup_done": "✅ Eingerichtet! Los geht's:",
        "welcome_back": "Willkommen zurück! Weiter üben oder Einrichtung neu starten?",
        "continue_practicing": "▶️ Weiter üben",
        "redo_setup": "🔁 Neu einrichten",
    },
    "en": {
        "choose_translation_lang": 'Would you like translations? Choose a language or "None".',
        "choose_bundesland": "Which federal state (Bundesland) do you live in?",
        "none": "None",
        "setup_done": "✅ All set! Here we go:",
        "welcome_back": "Welcome back! Continue practicing or redo setup?",
        "continue_practicing": "▶️ Continue practicing",
        "redo_setup": "🔁 Redo setup",
    },
    "ru": {
        "choose_translation_lang": "Нужен перевод? Выберите язык или «Нет».",
        "choose_bundesland": "В какой федеральной земле вы живёте?",
        "none": "Нет",
        "setup_done": "✅ Готово! Начинаем:",
        "welcome_back": "С возвращением! Продолжить практику или настроить заново?",
        "continue_practicing": "▶️ Продолжить практику",
        "redo_setup": "🔁 Настроить заново",
    },
    "tr": {
        "choose_translation_lang": 'Çeviri ister misiniz? Bir dil seçin ya da "Yok".',
        "choose_bundesland": "Hangi eyalette (Bundesland) yaşıyorsunuz?",
        "none": "Yok",
        "setup_done": "✅ Hazır! Başlayalım:",
        "welcome_back": "Tekrar hoş geldiniz! Alıştırmaya devam mı, kurulumu baştan mı yapalım?",
        "continue_practicing": "▶️ Alıştırmaya devam et",
        "redo_setup": "🔁 Kurulumu yenile",
    },
}


def t(lang: str | None, key: str) -> str:
    """Look up a UI string; falls back to German for unknown/unset languages."""
    strings = _STRINGS.get(lang or "de", _STRINGS["de"])
    return strings.get(key, _STRINGS["de"][key])
