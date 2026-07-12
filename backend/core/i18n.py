"""Minimal i18n dict for bot chrome (issue #5).

Question content stays German-only at this stage (translations = issue #6);
this covers only the onboarding prompts/buttons and the practice-loop button
chrome (Stop/Next), which design §6 requires to be localized from step 1
(UI language choice) onward.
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
        "stop": "⏹ Stop",
        "next": "➡️ Weiter",
        "why": "💡 Warum?",
        "stopped": "Übung pausiert. Sende /start zum Fortsetzen.",
        "share_result": "📤 Teilen",
        "translations_on": "Übersetzungen: an",
        "translations_off": "Übersetzungen: aus",
        "translations_no_lang": (
            "Du hast noch keine Übersetzungssprache gewählt – sende /start, um eine zu wählen."
        ),
        "feedback_prompt": "Was möchtest du uns mitteilen? Antworte auf diese Nachricht.",
        "feedback_thanks": "Danke! Ich lese alles.",
        "stats_text": "📊 Bereitschaft: {readiness}%\n🔥 Serie: {streak} Tage\n📚 Fällig: {due}",
        "open_dashboard": "📊 Dashboard öffnen",
        "delete_confirm_prompt": (
            "⚠️ Wirklich alle deine Daten unwiderruflich löschen "
            "(Fortschritt, Statistiken, Einstellungen)?"
        ),
        "yes": "Ja",
        "no": "Nein",
        "delete_done": "✅ Alle deine Daten wurden gelöscht. Sende /start, um neu zu beginnen.",
        "delete_cancelled": "Abgebrochen. Deine Daten bleiben erhalten.",
        "reminder_prompt": "Wann möchtest du täglich an das Üben erinnert werden? (Berliner Zeit)",
        "reminder_off": "🔕 Aus",
        "reminder_set": "✅ Erinnerung eingestellt: {time} Uhr (Berliner Zeit).",
        "reminder_cleared": "🔕 Erinnerungen ausgeschaltet.",
        "reminder_daily": (
            "🔔 Zeit zum Üben! Serie: {streak} Tage · Fällig: {due}. Sende /start, um zu üben."
        ),
    },
    "en": {
        "choose_translation_lang": 'Would you like translations? Choose a language or "None".',
        "choose_bundesland": "Which federal state (Bundesland) do you live in?",
        "none": "None",
        "setup_done": "✅ All set! Here we go:",
        "welcome_back": "Welcome back! Continue practicing or redo setup?",
        "continue_practicing": "▶️ Continue practicing",
        "redo_setup": "🔁 Redo setup",
        "stop": "⏹ Stop",
        "next": "➡️ Next",
        "why": "💡 Why?",
        "stopped": "Practice paused. Send /start to continue.",
        "share_result": "📤 Share",
        "translations_on": "Translations: on",
        "translations_off": "Translations: off",
        "translations_no_lang": (
            "You haven't picked a translation language yet – send /start to choose one."
        ),
        "feedback_prompt": "What would you like to tell us? Reply to this message.",
        "feedback_thanks": "Thanks! I read everything.",
        "stats_text": "📊 Readiness: {readiness}%\n🔥 Streak: {streak} days\n📚 Due: {due}",
        "open_dashboard": "📊 Open dashboard",
        "delete_confirm_prompt": (
            "⚠️ Really delete ALL your data permanently (progress, stats, settings)?"
        ),
        "yes": "Yes",
        "no": "No",
        "delete_done": "✅ All your data has been deleted. Send /start to begin again.",
        "delete_cancelled": "Cancelled. Your data is untouched.",
        "reminder_prompt": "When would you like a daily practice reminder? (Berlin time)",
        "reminder_off": "🔕 Off",
        "reminder_set": "✅ Reminder set: {time} (Berlin time).",
        "reminder_cleared": "🔕 Reminders turned off.",
        "reminder_daily": (
            "🔔 Time to practice! Streak: {streak} days · Due: {due}. Send /start to practice."
        ),
    },
    "ru": {
        "choose_translation_lang": "Нужен перевод? Выберите язык или «Нет».",
        "choose_bundesland": "В какой федеральной земле вы живёте?",
        "none": "Нет",
        "setup_done": "✅ Готово! Начинаем:",
        "welcome_back": "С возвращением! Продолжить практику или настроить заново?",
        "continue_practicing": "▶️ Продолжить практику",
        "redo_setup": "🔁 Настроить заново",
        "stop": "⏹ Стоп",
        "next": "➡️ Дальше",
        "why": "💡 Почему?",
        "stopped": "Практика на паузе. Отправьте /start, чтобы продолжить.",
        "share_result": "📤 Поделиться",
        "translations_on": "Перевод: включён",
        "translations_off": "Перевод: выключен",
        "translations_no_lang": (
            "Вы ещё не выбрали язык перевода — отправьте /start, чтобы выбрать."
        ),
        "feedback_prompt": "Что бы вы хотели нам сообщить? Ответьте на это сообщение.",
        "feedback_thanks": "Спасибо! Я читаю всё.",
        "stats_text": (
            "📊 Готовность: {readiness}%\n🔥 Серия: {streak} дней\n📚 К повторению: {due}"
        ),
        "open_dashboard": "📊 Открыть панель",
        "delete_confirm_prompt": (
            "⚠️ Действительно удалить ВСЕ ваши данные без возможности восстановления "
            "(прогресс, статистика, настройки)?"
        ),
        "yes": "Да",
        "no": "Нет",
        "delete_done": "✅ Все ваши данные удалены. Отправьте /start, чтобы начать заново.",
        "delete_cancelled": "Отменено. Ваши данные не изменены.",
        "reminder_prompt": "Когда присылать ежедневное напоминание? (время Берлина)",
        "reminder_off": "🔕 Выкл",
        "reminder_set": "✅ Напоминание установлено: {time} (время Берлина).",
        "reminder_cleared": "🔕 Напоминания выключены.",
        "reminder_daily": (
            "🔔 Время позаниматься! Серия: {streak} дней · К повторению: {due}. "
            "Отправьте /start, чтобы начать."
        ),
    },
    "tr": {
        "choose_translation_lang": 'Çeviri ister misiniz? Bir dil seçin ya da "Yok".',
        "choose_bundesland": "Hangi eyalette (Bundesland) yaşıyorsunuz?",
        "none": "Yok",
        "setup_done": "✅ Hazır! Başlayalım:",
        "welcome_back": "Tekrar hoş geldiniz! Alıştırmaya devam mı, kurulumu baştan mı yapalım?",
        "continue_practicing": "▶️ Alıştırmaya devam et",
        "redo_setup": "🔁 Kurulumu yenile",
        "stop": "⏹ Dur",
        "next": "➡️ Devam",
        "why": "💡 Neden?",
        "stopped": "Alıştırma duraklatıldı. Devam etmek için /start gönderin.",
        "share_result": "📤 Paylaş",
        "translations_on": "Çeviriler: açık",
        "translations_off": "Çeviriler: kapalı",
        "translations_no_lang": (
            "Henüz bir çeviri dili seçmediniz – seçmek için /start gönderin."
        ),
        "feedback_prompt": "Bize ne iletmek istersiniz? Bu mesaja yanıt verin.",
        "feedback_thanks": "Teşekkürler! Her şeyi okuyorum.",
        "stats_text": (
            "📊 Hazır olma durumu: {readiness}%\n🔥 Seri: {streak} gün\n"
            "📚 Tekrar edilecek: {due}"
        ),
        "open_dashboard": "📊 Paneli aç",
        "delete_confirm_prompt": (
            "⚠️ Tüm verilerinizi (ilerleme, istatistikler, ayarlar) kalıcı olarak silmek "
            "istediğinizden emin misiniz?"
        ),
        "yes": "Evet",
        "no": "Hayır",
        "delete_done": "✅ Tüm verileriniz silindi. Yeniden başlamak için /start gönderin.",
        "delete_cancelled": "İptal edildi. Verileriniz değişmedi.",
        "reminder_prompt": (
            "Günlük çalışma hatırlatmasını ne zaman almak istersiniz? (Berlin saati)"
        ),
        "reminder_off": "🔕 Kapalı",
        "reminder_set": "✅ Hatırlatma ayarlandı: {time} (Berlin saati).",
        "reminder_cleared": "🔕 Hatırlatmalar kapatıldı.",
        "reminder_daily": (
            "🔔 Çalışma zamanı! Seri: {streak} gün · Tekrar edilecek: {due}. "
            "Başlamak için /start gönderin."
        ),
    },
}


def t(lang: str | None, key: str) -> str:
    """Look up a UI string; falls back to German for unknown/unset languages."""
    strings = _STRINGS.get(lang or "de", _STRINGS["de"])
    return strings.get(key, _STRINGS["de"][key])
