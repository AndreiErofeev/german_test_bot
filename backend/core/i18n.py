"""Minimal i18n dict for bot chrome (issue #5).

Question content stays German-only at this stage (translations = issue #6);
this covers only the onboarding prompts/buttons and the practice-loop button
chrome (Stop/Next), which design §6 requires to be localized from step 1
(UI language choice) onward.
"""

from __future__ import annotations

UI_LANGS: list[str] = ["de", "en", "ru", "tr"]

# Canonical command menu order (issue #17, UX review F1): registered at
# startup via backend.bot.setup.set_bot_commands and rendered by /help.
# /timetravel is a debug command and deliberately excluded.
BOT_COMMANDS: list[str] = [
    "start",
    "exam",
    "stats",
    "reminder",
    "translations",
    "language",
    "land",
    "feedback",
    "help",
    "delete_me",
]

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
        "welcome_new": (
            "👋 Willkommen bei Germanoid! Bereite dich auf den Einbürgerungstest vor:\n"
            "📚 Die offiziellen Fragen, auch die deines Bundeslands\n"
            "🌍 Übersetzungen + 💡 Erklärungen zu jeder Frage\n"
            "📝 Prüfungssimulation, 🔥 Serie und Erinnerungen\n"
            "⏱ Die Einrichtung dauert 3 Taps."
        ),
        "bot_description": (
            "Germanoid hilft dir, den Einbürgerungstest zu bestehen.\n"
            "\n"
            "📚 Die offiziellen Fragen: allgemeine + die deines Bundeslands\n"
            "🌍 Übersetzungen auf Englisch, Russisch oder Türkisch\n"
            "💡 Eine kurze Erklärung zu jeder Frage\n"
            "📝 Prüfungssimulation: 33 Fragen, 17 richtige zum Bestehen\n"
            "🔥 Serie und tägliche Erinnerung\n"
            "\n"
            "Die Einrichtung dauert 3 Taps. Tippe unten auf den Button und leg los!"
        ),
        "bot_short_description": (
            "Einbürgerungstest bestehen: offizielle Fragen, "
            "Übersetzungen, Erklärungen und Prüfungssimulation."
        ),
        "choose_translation_lang": (
            "Möchtest du Übersetzungen? Wähle eine Sprache oder „Keine“."
        ),
        "choose_bundesland": "In welchem Bundesland lebst du?",
        "none": "Keine",
        "setup_done": "✅ Eingerichtet! Los geht's:",
        "settings_saved": "✅ Gespeichert.",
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
            "Du hast noch keine Übersetzungssprache gewählt – sende /language, um eine zu wählen."
        ),
        "feedback_prompt": "Was möchtest du uns mitteilen? Antworte auf diese Nachricht.",
        "feedback_thanks": "Danke! Ich lese alles.",
        "support_reply_header": "💬 Antwort vom Support",
        "support_reply_hint": "↩️ Antworte auf diese Nachricht, um dem Support zu antworten.",
        "support_reply_sent": "✅ An den Support gesendet.",
        "stats_text": "📊 Bereitschaft: {readiness}%\n🔥 Serie: {streak} Tage\n📚 Fällig: {due}",
        "open_dashboard": "📊 Übersicht öffnen",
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
        "reminder_offer": "🔔 Möchtest du täglich an das Üben erinnert werden?",
        "help_intro": (
            "Ich helfe dir, dich auf den Einbürgerungstest vorzubereiten. Verfügbare Befehle:"
        ),
        "cmd_start_desc": "Einrichtung starten oder Übung fortsetzen",
        "cmd_exam_desc": "Prüfung · 33 Fragen · 60 Min",
        "cmd_stats_desc": "Fortschritt & Statistik",
        "cmd_reminder_desc": "Tägliche Erinnerung einstellen",
        "cmd_translations_desc": "Übersetzungen ein-/ausschalten",
        "cmd_language_desc": "Sprache & Übersetzungssprache ändern",
        "cmd_land_desc": "Bundesland ändern",
        "cmd_feedback_desc": "Feedback senden",
        "cmd_help_desc": "Hilfe & Befehlsübersicht",
        "cmd_delete_me_desc": "Alle Daten löschen",
        "exam_score_line": "Ergebnis: {score}/{total}",
        "exam_passed": "✅ Bestanden",
        "exam_failed": "❌ Nicht bestanden",
        # Label before the owner's ad line on the exam result card.
        "ad_label": "Anzeige",
        "exam_weak_topics_header": "Schwächste Themen:",
        "exam_missed_questions_header": "Verpasste Fragen:",
        "exam_missed_more": "+{count} weitere",
        "no_more_questions": (
            "🎉 Du hast alle verfügbaren Fragen durchgearbeitet! "
            "Mach doch eine Prüfung: /exam"
        ),
        "needs_onboarding": "Bitte zuerst /start abschließen.",
        "answer_correct": "✅ Richtig!",
        "answer_wrong": "❌ Falsch",
        "practice_orientation": "Tippe 1–4 zum Antworten · danach erklärt 💡 Warum? die Antwort",
        "question_stale": "Diese Frage ist nicht mehr aktiv. Sende /start, um weiterzumachen.",
        "question_already_answered": "Schon beantwortet.",
        "exam_framing_intro": (
            "📝 Prüfungssimulation\n\n"
            "• 33 Fragen\n"
            "• 60 Minuten\n"
            "• 17 zum Bestehen\n"
            "• Keine Rückmeldung bis zum Ende\n"
            "• Fragen nur auf Deutsch\n\n"
            "Bereit?"
        ),
        "exam_start_button": "▶️ Start",
        "exam_cancel_button": "❌ Abbrechen",
        "exam_cancelled": "Abgebrochen.",
        "exam_question_stale": "Diese Frage ist schon beantwortet. Sende /exam, um weiterzumachen.",
        "exam_already_finished": "Diese Prüfung ist schon beendet.",
        "scope_general": "Allgemein",
        "exam_question_progress": "Frage {index}/{total}",
        "exam_review_button": "🔍 Fehler durchsehen",
        "exam_review_progress": "Verpasste Frage {index}/{total}",
        "exam_review_done": "Das war's – weiter üben lohnt sich, dranbleiben! 💪",
    },
    "en": {
        "welcome_new": (
            "👋 Welcome to Germanoid! Get ready for the Einbürgerungstest:\n"
            "📚 The official questions, including your federal state's\n"
            "🌍 Translations + 💡 explanations for every question\n"
            "📝 Exam simulation, 🔥 streak and reminders\n"
            "⏱ Setup takes 3 taps."
        ),
        "bot_description": (
            "Germanoid helps you pass the German citizenship test (Einbürgerungstest).\n"
            "\n"
            "📚 The official questions: general + your federal state's\n"
            "🌍 Translations in English, Russian or Turkish\n"
            "💡 A short explanation for every question\n"
            "📝 Exam simulation: 33 questions, 17 to pass\n"
            "🔥 Streak and daily reminders\n"
            "\n"
            "Setup takes 3 taps. Tap Start below!"
        ),
        "bot_short_description": (
            "Pass the German citizenship test: official questions, "
            "translations, explanations, exam simulation."
        ),
        "choose_translation_lang": 'Would you like translations? Choose a language or "None".',
        "choose_bundesland": "Which federal state (Bundesland) do you live in?",
        "none": "None",
        "setup_done": "✅ All set! Here we go:",
        "settings_saved": "✅ Saved.",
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
            "You haven't picked a translation language yet – send /language to choose one."
        ),
        "feedback_prompt": "What would you like to tell us? Reply to this message.",
        "feedback_thanks": "Thanks! I read everything.",
        "support_reply_header": "💬 Reply from support",
        "support_reply_hint": "↩️ Reply to this message to answer support.",
        "support_reply_sent": "✅ Sent to support.",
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
        "reminder_offer": "🔔 Want a daily reminder to practice?",
        "help_intro": (
            "I help you prepare for the Einbürgerungstest (German citizenship test). "
            "Available commands:"
        ),
        "cmd_start_desc": "Start setup or resume practicing",
        "cmd_exam_desc": "Exam · 33 questions · 60 min",
        "cmd_stats_desc": "Progress & stats",
        "cmd_reminder_desc": "Set a daily practice reminder",
        "cmd_translations_desc": "Toggle translations on/off",
        "cmd_language_desc": "Change UI & translation language",
        "cmd_land_desc": "Change your federal state (Bundesland)",
        "cmd_feedback_desc": "Send feedback",
        "cmd_help_desc": "Help & command list",
        "cmd_delete_me_desc": "Delete all your data",
        "exam_score_line": "Result: {score}/{total}",
        "exam_passed": "✅ Passed",
        "exam_failed": "❌ Not passed",
        "ad_label": "Ad",
        "exam_weak_topics_header": "Weakest topics:",
        "exam_missed_questions_header": "Missed questions:",
        "exam_missed_more": "+{count} more",
        "no_more_questions": (
            "🎉 You've worked through all available questions! Try an exam: /exam"
        ),
        "needs_onboarding": "Please finish /start first.",
        "answer_correct": "✅ Correct!",
        "answer_wrong": "❌ Wrong",
        "practice_orientation": "Tap 1–4 to answer · then 💡 Why? explains the answer",
        "question_stale": "This question is no longer active. Send /start to continue.",
        "question_already_answered": "Already answered.",
        "exam_framing_intro": (
            "📝 Exam simulation\n\n"
            "• 33 questions\n"
            "• 60 minutes\n"
            "• 17 to pass\n"
            "• No feedback until the end\n"
            "• Questions in German only\n\n"
            "Ready?"
        ),
        "exam_start_button": "▶️ Start",
        "exam_cancel_button": "❌ Cancel",
        "exam_cancelled": "Cancelled.",
        "exam_question_stale": "This question is already answered. Send /exam to continue.",
        "exam_already_finished": "This exam is already finished.",
        "scope_general": "General",
        "exam_question_progress": "Question {index}/{total}",
        "exam_review_button": "🔍 Review mistakes",
        "exam_review_progress": "Missed question {index}/{total}",
        "exam_review_done": "That's it – keep practicing, you've got this! 💪",
    },
    "ru": {
        "welcome_new": (
            "👋 Добро пожаловать в Germanoid! Готовьтесь к Einbürgerungstest:\n"
            "📚 Официальные вопросы, в том числе вашей федеральной земли\n"
            "🌍 Переводы + 💡 объяснения к каждому вопросу\n"
            "📝 Пробный экзамен, 🔥 серия дней и напоминания\n"
            "⏱ Настройка займёт 3 нажатия."
        ),
        "bot_description": (
            "Germanoid поможет сдать тест на гражданство Германии (Einbürgerungstest).\n"
            "\n"
            "📚 Официальные вопросы: общие + вашей федеральной земли\n"
            "🌍 Переводы на английский, русский или турецкий\n"
            "💡 Короткое объяснение к каждому вопросу\n"
            "📝 Пробный экзамен: 33 вопроса, для сдачи нужно 17\n"
            "🔥 Серия дней и ежедневные напоминания\n"
            "\n"
            "Настройка займёт 3 нажатия. Нажмите кнопку внизу, чтобы начать!"
        ),
        "bot_short_description": (
            "Сдайте тест на гражданство Германии: официальные вопросы, "
            "переводы, объяснения, пробный экзамен."
        ),
        "choose_translation_lang": "Нужен перевод? Выберите язык или «Нет».",
        "choose_bundesland": "В какой федеральной земле вы живёте?",
        "none": "Нет",
        "setup_done": "✅ Готово! Начинаем:",
        "settings_saved": "✅ Сохранено.",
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
            "Вы ещё не выбрали язык перевода — отправьте /language, чтобы выбрать."
        ),
        "feedback_prompt": "Что бы вы хотели нам сообщить? Ответьте на это сообщение.",
        "feedback_thanks": "Спасибо! Я читаю всё.",
        "support_reply_header": "💬 Ответ от поддержки",
        "support_reply_hint": "↩️ Ответьте на это сообщение, чтобы ответить поддержке.",
        "support_reply_sent": "✅ Отправлено в поддержку.",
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
        "reminder_offer": "🔔 Хотите получать ежедневное напоминание о занятиях?",
        "help_intro": (
            "Я помогаю подготовиться к тесту на получение немецкого гражданства "
            "(Einbürgerungstest). Доступные команды:"
        ),
        "cmd_start_desc": "Начать настройку или продолжить практику",
        "cmd_exam_desc": "Экзамен · 33 вопроса · 60 мин",
        "cmd_stats_desc": "Прогресс и статистика",
        "cmd_reminder_desc": "Настроить ежедневное напоминание",
        "cmd_translations_desc": "Включить или выключить перевод",
        "cmd_language_desc": "Изменить язык интерфейса и перевода",
        "cmd_land_desc": "Изменить федеральную землю",
        "cmd_feedback_desc": "Отправить отзыв",
        "cmd_help_desc": "Справка и список команд",
        "cmd_delete_me_desc": "Удалить все данные",
        "exam_score_line": "Результат: {score}/{total}",
        "exam_passed": "✅ Сдано",
        "exam_failed": "❌ Не сдано",
        "ad_label": "Реклама",
        "exam_weak_topics_header": "Слабые темы:",
        "exam_missed_questions_header": "Вопросы с ошибками:",
        "exam_missed_more": "+ещё {count}",
        "no_more_questions": (
            "🎉 Вы прошли все доступные вопросы! Попробуйте пробный экзамен: /exam"
        ),
        "needs_onboarding": "Сначала завершите настройку через /start.",
        "answer_correct": "✅ Правильно!",
        "answer_wrong": "❌ Неправильно",
        "practice_orientation": "Нажмите 1–4, чтобы ответить · затем 💡 Почему? объяснит ответ",
        "question_stale": "Этот вопрос уже не активен. Отправьте /start, чтобы продолжить.",
        "question_already_answered": "Уже отвечено.",
        "exam_framing_intro": (
            "📝 Пробный экзамен\n\n"
            "• 33 вопроса\n"
            "• 60 минут\n"
            "• 17 для сдачи\n"
            "• Без обратной связи до конца\n"
            "• Вопросы только на немецком\n\n"
            "Готовы?"
        ),
        "exam_start_button": "▶️ Начать",
        "exam_cancel_button": "❌ Отмена",
        "exam_cancelled": "Отменено.",
        "exam_question_stale": "На этот вопрос уже есть ответ. Отправьте /exam, чтобы продолжить.",
        "exam_already_finished": "Этот экзамен уже завершён.",
        "scope_general": "Общий",
        "exam_question_progress": "Вопрос {index}/{total}",
        "exam_review_button": "🔍 Разбор ошибок",
        "exam_review_progress": "Вопрос с ошибкой {index}/{total}",
        "exam_review_done": "Это всё — продолжайте заниматься, у вас всё получится! 💪",
    },
    "tr": {
        "welcome_new": (
            "👋 Germanoid'e hoş geldiniz! Einbürgerungstest'e birlikte hazırlanalım:\n"
            "📚 Resmî sorular, eyaletinizin soruları dahil\n"
            "🌍 Çeviriler + 💡 her soru için açıklama\n"
            "📝 Deneme sınavı, 🔥 seri ve hatırlatmalar\n"
            "⏱ Kurulum 3 dokunuş sürer."
        ),
        "bot_description": (
            "Germanoid, Almanya vatandaşlık sınavını (Einbürgerungstest) geçmenize yardımcı olur.\n"
            "\n"
            "📚 Resmî sorular: genel sorular + eyaletinizin soruları\n"
            "🌍 İngilizce, Rusça veya Türkçe çeviriler\n"
            "💡 Her soru için kısa bir açıklama\n"
            "📝 Deneme sınavı: 33 soru, geçmek için 17\n"
            "🔥 Günlük seri ve hatırlatmalar\n"
            "\n"
            "Kurulum 3 dokunuş sürer. Başlamak için aşağıdaki düğmeye dokunun!"
        ),
        "bot_short_description": (
            "Almanya vatandaşlık sınavını geçin: resmî sorular, "
            "çeviriler, açıklamalar, sınav simülasyonu."
        ),
        "choose_translation_lang": 'Çeviri ister misiniz? Bir dil seçin ya da "Yok".',
        "choose_bundesland": "Hangi eyalette (Bundesland) yaşıyorsunuz?",
        "none": "Yok",
        "setup_done": "✅ Hazır! Başlayalım:",
        "settings_saved": "✅ Kaydedildi.",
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
            "Henüz bir çeviri dili seçmediniz – seçmek için /language gönderin."
        ),
        "feedback_prompt": "Bize ne iletmek istersiniz? Bu mesaja yanıt verin.",
        "feedback_thanks": "Teşekkürler! Her şeyi okuyorum.",
        "support_reply_header": "💬 Destekten yanıt",
        "support_reply_hint": "↩️ Desteğe yanıt vermek için bu mesajı yanıtlayın.",
        "support_reply_sent": "✅ Desteğe gönderildi.",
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
        "reminder_offer": "🔔 Günlük çalışma hatırlatması almak ister misiniz?",
        "help_intro": (
            "Einbürgerungstest'e (Alman vatandaşlık sınavı) hazırlanmana yardımcı oluyorum. "
            "Kullanılabilir komutlar:"
        ),
        "cmd_start_desc": "Kuruluma başla veya alıştırmaya devam et",
        "cmd_exam_desc": "Sınav · 33 soru · 60 dk",
        "cmd_stats_desc": "İlerleme ve istatistikler",
        "cmd_reminder_desc": "Günlük hatırlatma ayarla",
        "cmd_translations_desc": "Çevirileri aç/kapat",
        "cmd_language_desc": "Arayüz ve çeviri dilini değiştir",
        "cmd_land_desc": "Eyaletini (Bundesland) değiştir",
        "cmd_feedback_desc": "Geri bildirim gönder",
        "cmd_help_desc": "Yardım ve komut listesi",
        "cmd_delete_me_desc": "Tüm verilerini sil",
        "exam_score_line": "Sonuç: {score}/{total}",
        "exam_passed": "✅ Geçti",
        "exam_failed": "❌ Geçemedi",
        "ad_label": "Reklam",
        "exam_weak_topics_header": "En zayıf konular:",
        "exam_missed_questions_header": "Yanlış cevaplanan sorular:",
        "exam_missed_more": "+{count} soru daha",
        "no_more_questions": (
            "🎉 Mevcut tüm soruları tamamladınız! Bir deneme sınavı yapın: /exam"
        ),
        "needs_onboarding": "Lütfen önce /start ile kurulumu tamamlayın.",
        "answer_correct": "✅ Doğru!",
        "answer_wrong": "❌ Yanlış",
        "practice_orientation": "Cevaplamak için 1–4'e dokunun · ardından 💡 Neden? cevabı açıklar",
        "question_stale": "Bu soru artık etkin değil. Devam etmek için /start gönderin.",
        "question_already_answered": "Zaten cevaplandı.",
        "exam_framing_intro": (
            "📝 Deneme sınavı\n\n"
            "• 33 soru\n"
            "• 60 dakika\n"
            "• Geçmek için 17\n"
            "• Sonuna kadar geri bildirim yok\n"
            "• Sorular yalnızca Almanca\n\n"
            "Hazır mısınız?"
        ),
        "exam_start_button": "▶️ Başlat",
        "exam_cancel_button": "❌ İptal",
        "exam_cancelled": "İptal edildi.",
        "exam_question_stale": "Bu soru zaten cevaplandı. Devam etmek için /exam gönderin.",
        "exam_already_finished": "Bu sınav zaten bitti.",
        "scope_general": "Genel",
        "exam_question_progress": "Soru {index}/{total}",
        "exam_review_button": "🔍 Hataları inceleyin",
        "exam_review_progress": "Yanlış soru {index}/{total}",
        "exam_review_done": "Hepsi bu – çalışmaya devam edin, başaracaksınız! 💪",
    },
}


def welcome_lang(client_language_code: str | None) -> str:
    """The language of the first welcome: the Telegram client language if it
    is a UI language (region tags like "en-US" count), else English.
    """
    base = (client_language_code or "").replace("_", "-").split("-")[0].lower()
    return base if base in UI_LANGS else "en"


def effective_lang(ui_lang: str | None, client_language_code: str | None) -> str:
    """The language for a reply: the UI language if set, else the Telegram
    client language (see `welcome_lang`), else English.
    """
    if ui_lang in UI_LANGS:
        return ui_lang
    return welcome_lang(client_language_code)


def t(lang: str | None, key: str) -> str:
    """Look up a UI string; falls back to German for unknown/unset languages."""
    strings = _STRINGS.get(lang or "de", _STRINGS["de"])
    return strings.get(key, _STRINGS["de"][key])
