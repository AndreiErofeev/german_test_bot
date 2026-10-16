// Minimal typed i18n dictionary, mirroring the bot's dictionary approach in
// backend/core/i18n.py (UI_LANG_LABELS: de, en, ru, tr) — no i18n framework.

export type Lang = "de" | "en" | "ru" | "tr";

// Mirrors backend/bot/keyboards.py TRANSLATION_LANG_CODES.
export const TRANSLATION_LANG_CODES = ["en", "ru", "tr"] as const;

export const UI_LANGS: Lang[] = ["de", "en", "ru", "tr"];

// Native display names for language pickers (issue #16 settings screen),
// mirroring backend/core/i18n.py UI_LANG_LABELS - shown as-is, never
// translated, same as the bot's onboarding keyboard.
export const UI_LANG_NATIVE_LABELS: Record<Lang, string> = {
  de: "Deutsch",
  en: "English",
  ru: "Русский",
  tr: "Türkçe",
};

export interface Strings {
  readinessLabel: string;
  readinessSubtitle: string;
  // Cold-start empty state (issue #20, UX review F7): shown instead of the
  // readiness hero while the user has zero attempts.
  readinessEmptyTitle: string;
  readinessEmptyBody: string;
  // Nudge to Settings when the user's Bundesland is unset (issue #20).
  bundeslandNudge: string;
  streakLabel: string;
  streakUnit: string;
  dueLabel: string;
  masteryTitle: string;
  masteryOverall: string;
  weakestTitle: string;
  weakestEmpty: string;
  // Label for the scope "general" in "<scope> #<n>" (QA 2026-10-02 #19).
  scopeGeneral: string;
  loading: string;
  errorTitle: string;
  errorBody: string;
  openInTelegramTitle: string;
  openInTelegramBody: string;
  // Dashboard navigation (issue #11)
  practiceButton: string;
  examButton: string;
  backToDashboardButton: string;
  // Practice + exam shared chrome
  stopButton: string;
  nextButton: string;
  whyButton: string;
  // Practice screen
  practiceDoneTitle: string;
  practiceDoneBody: string;
  // Exam screen
  examFramingTitle: string;
  examFramingRules: string;
  examStartButton: string;
  examLastResultButton: string; // issue #26: reopen the last finished exam's result
  examExitButton: string;
  examOnboardingTitle: string;
  examOnboardingBody: string;
  examQuestionLabel: string;
  examTimeLeftLabel: string;
  examResultTitle: string;
  examPassedLabel: string;
  examFailedLabel: string;
  examPassMarkLabel: string;
  examWeakestTitle: string;
  examWeakestEmpty: string;
  // "+N more" under the capped missed list (QA 2026-10-02 #8); `{count}` is
  // the number left out. Same wording as the bot's `exam_missed_more`.
  examMissedMoreFormat: string;
  // Exam review (issue #22)
  examReviewButton: string;
  // Feedback (issue #12)
  feedbackLinkLabel: string;
  feedbackTitle: string;
  feedbackPlaceholder: string;
  feedbackSubmitButton: string;
  feedbackSuccessTitle: string;
  feedbackSuccessBody: string;
  feedbackErrorBody: string;
  // Settings (issue #16)
  settingsLinkLabel: string;
  settingsTitle: string;
  settingsUiLangLabel: string;
  settingsTranslationLangLabel: string;
  settingsTranslationLangNoneOption: string;
  settingsShowTranslationsLabel: string;
  settingsBundeslandLabel: string;
  settingsBundeslandNotSetOption: string;
  settingsReminderLabel: string;
  settingsReminderOffOption: string;
  settingsSavingLabel: string;
  settingsSavedLabel: string;
  settingsSaveErrorLabel: string;
  settingsDoneButton: string;
  // Manual marking (issue #32)
  markButton: string;
  unmarkButton: string;
  // Practice translate toggle, Settings colors
  translateToggleLabel: string;
  settingsColorLabel: string;
  colorDefault: string;
  colorCream: string;
  colorMint: string;
  colorSky: string;
  colorLavender: string;
  colorRose: string;
  colorGraphite: string;
  markedLinkLabel: string;
  markedTitle: string;
  markedEmpty: string;
  settingsAutoMarkWrongLabel: string;
  settingsAutoUnmarkCorrectLabel: string;
  // Browse mode (issue #33): "N <browsePositionLabel> TOTAL", e.g. "55 von 310".
  browseButton: string;
  browsePrevButton: string;
  browseNextButton: string;
  browsePositionLabel: string;
}

const DEFAULT_LANG: Lang = "de";

export const STRINGS: Record<Lang, Strings> = {
  de: {
    readinessLabel: "Bereitschaft",
    readinessSubtitle: "Geschätzte Bestehenswahrscheinlichkeit",
    readinessEmptyTitle: "Noch keine Übung",
    readinessEmptyBody: "Übe ein paar Fragen, um deine Bestehenschance freizuschalten.",
    bundeslandNudge: "Wähle dein Bundesland in den Einstellungen für genauere Ergebnisse.",
    streakLabel: "Serie",
    streakUnit: "Tage",
    dueLabel: "Fällige Wiederholungen",
    masteryTitle: "Gesehene Fragen",
    masteryOverall: "Gesamt",
    weakestTitle: "Schwächste Fragen",
    weakestEmpty: "Noch keine Schwachstellen – weiter so!",
    scopeGeneral: "Allgemein",
    loading: "Lädt…",
    errorTitle: "Fehler beim Laden",
    errorBody: "Dein Dashboard konnte nicht geladen werden. Versuche es später erneut.",
    openInTelegramTitle: "In Telegram öffnen",
    openInTelegramBody:
      "Diese App funktioniert nur innerhalb von Telegram. Öffne sie über den Menü-Button im Bot.",
    practiceButton: "Üben",
    examButton: "Prüfung",
    backToDashboardButton: "Zur Übersicht",
    stopButton: "Stopp",
    nextButton: "Weiter",
    whyButton: "Warum?",
    practiceDoneTitle: "Geschafft!",
    practiceDoneBody:
      "Du hast alle fälligen Fragen für jetzt geübt. Schau später wieder vorbei.",
    examFramingTitle: "Prüfungssimulation",
    examFramingRules:
      "• 33 Fragen\n• 60 Minuten\n• 17 zum Bestehen\n• Keine Rückmeldung bis zum Ende\n• Fragen nur auf Deutsch",
    examStartButton: "▶️ Start",
    examLastResultButton: "Letztes Ergebnis ansehen",
    examExitButton: "Beenden (Fortschritt bleibt erhalten)",
    examOnboardingTitle: "Bitte zuerst einrichten",
    examOnboardingBody: "Schließe /start im Bot ab, um die Prüfung zu starten.",
    examQuestionLabel: "Frage",
    examTimeLeftLabel: "Verbleibende Zeit",
    examResultTitle: "Prüfungsergebnis",
    examPassedLabel: "Bestanden",
    examFailedLabel: "Nicht bestanden",
    examPassMarkLabel: "Bestehensgrenze",
    examWeakestTitle: "Verpasste Fragen",
    examWeakestEmpty: "Keine verpassten Fragen – sehr gut!",
    examMissedMoreFormat: "+{count} weitere",
    examReviewButton: "Fehler durchsehen",
    feedbackLinkLabel: "Feedback geben",
    feedbackTitle: "Dein Feedback",
    feedbackPlaceholder: "Was möchtest du uns mitteilen?",
    feedbackSubmitButton: "Senden",
    feedbackSuccessTitle: "Danke!",
    feedbackSuccessBody: "Wir haben dein Feedback erhalten und lesen alles.",
    feedbackErrorBody: "Dein Feedback konnte nicht gesendet werden. Versuche es später erneut.",
    settingsLinkLabel: "Einstellungen",
    settingsTitle: "Einstellungen",
    settingsUiLangLabel: "Sprache",
    settingsTranslationLangLabel: "Übersetzungssprache",
    settingsTranslationLangNoneOption: "Keine",
    settingsShowTranslationsLabel: "Übersetzung bei Fragen anzeigen",
    settingsBundeslandLabel: "Bundesland",
    settingsBundeslandNotSetOption: "Nicht gewählt",
    settingsReminderLabel: "Tägliche Erinnerung (Berliner Zeit)",
    settingsReminderOffOption: "Aus",
    settingsSavingLabel: "Speichert…",
    settingsSavedLabel: "Gespeichert",
    settingsSaveErrorLabel: "Konnte nicht gespeichert werden. Versuche es erneut.",
    settingsDoneButton: "Fertig",
    markButton: "Markieren",
    unmarkButton: "Entmarkieren",
    translateToggleLabel: "Übersetzen",
    settingsColorLabel: "Farbe",
    colorDefault: "Standard",
    colorCream: "Creme",
    colorMint: "Mint",
    colorSky: "Himmelblau",
    colorLavender: "Lavendel",
    colorRose: "Rosa",
    colorGraphite: "Graphit",
    markedLinkLabel: "Markierte Fragen",
    markedTitle: "Markierte Fragen",
    markedEmpty: "Noch keine markierten Fragen.",
    settingsAutoMarkWrongLabel: "Falsche Antworten automatisch markieren",
    settingsAutoUnmarkCorrectLabel: "Richtige Antworten automatisch entmarkieren",
    browseButton: "Alle Fragen",
    browsePrevButton: "Zurück",
    browseNextButton: "Weiter",
    browsePositionLabel: "von",
  },
  en: {
    readinessLabel: "Readiness",
    readinessSubtitle: "Estimated chance of passing",
    readinessEmptyTitle: "No practice yet",
    readinessEmptyBody: "Practice a few questions to unlock your pass-chance estimate.",
    bundeslandNudge: "Choose your federal state in Settings for more accurate results.",
    streakLabel: "Streak",
    streakUnit: "days",
    dueLabel: "Due for review",
    masteryTitle: "Questions seen",
    masteryOverall: "Overall",
    weakestTitle: "Questions to review",
    weakestEmpty: "No weak spots yet — keep practicing!",
    scopeGeneral: "General",
    loading: "Loading…",
    errorTitle: "Couldn't load dashboard",
    errorBody: "Something went wrong loading your dashboard. Please try again later.",
    openInTelegramTitle: "Open in Telegram",
    openInTelegramBody: "This app only works inside Telegram. Open it from the bot's menu button.",
    practiceButton: "Practice",
    examButton: "Exam",
    backToDashboardButton: "Back to dashboard",
    stopButton: "Stop",
    nextButton: "Next",
    whyButton: "Why?",
    practiceDoneTitle: "All done!",
    practiceDoneBody: "You've practiced all the questions due for now. Check back later.",
    examFramingTitle: "Exam simulation",
    examFramingRules:
      "• 33 questions\n• 60 minutes\n• 17 to pass\n• No feedback until the end\n• Questions in German only",
    examStartButton: "▶️ Start",
    examLastResultButton: "View last result",
    examExitButton: "Quit (progress is kept)",
    examOnboardingTitle: "Please finish setup first",
    examOnboardingBody: "Complete /start in the bot to start the exam.",
    examQuestionLabel: "Question",
    examTimeLeftLabel: "Time left",
    examResultTitle: "Exam result",
    examPassedLabel: "Passed",
    examFailedLabel: "Not passed",
    examPassMarkLabel: "Pass mark",
    examWeakestTitle: "Missed questions",
    examWeakestEmpty: "No missed questions – great job!",
    examMissedMoreFormat: "+{count} more",
    examReviewButton: "Review mistakes",
    feedbackLinkLabel: "Send feedback",
    feedbackTitle: "Your feedback",
    feedbackPlaceholder: "What would you like to tell us?",
    feedbackSubmitButton: "Send",
    feedbackSuccessTitle: "Thanks!",
    feedbackSuccessBody: "We've received your feedback and read everything.",
    feedbackErrorBody: "Couldn't send your feedback. Please try again later.",
    settingsLinkLabel: "Settings",
    settingsTitle: "Settings",
    settingsUiLangLabel: "Language",
    settingsTranslationLangLabel: "Translation language",
    settingsTranslationLangNoneOption: "None",
    settingsShowTranslationsLabel: "Show translation on questions",
    settingsBundeslandLabel: "Federal state (Bundesland)",
    settingsBundeslandNotSetOption: "Not set",
    settingsReminderLabel: "Daily reminder (Berlin time)",
    settingsReminderOffOption: "Off",
    settingsSavingLabel: "Saving…",
    settingsSavedLabel: "Saved",
    settingsSaveErrorLabel: "Couldn't save. Please try again.",
    settingsDoneButton: "Done",
    markButton: "Mark",
    unmarkButton: "Unmark",
    translateToggleLabel: "Translate",
    settingsColorLabel: "Color",
    colorDefault: "Default",
    colorCream: "Cream",
    colorMint: "Mint",
    colorSky: "Sky",
    colorLavender: "Lavender",
    colorRose: "Rose",
    colorGraphite: "Graphite",
    markedLinkLabel: "Marked questions",
    markedTitle: "Marked questions",
    markedEmpty: "No marked questions yet.",
    settingsAutoMarkWrongLabel: "Automatically mark wrong answers",
    settingsAutoUnmarkCorrectLabel: "Automatically unmark once answered right",
    browseButton: "All questions",
    browsePrevButton: "Previous",
    browseNextButton: "Next",
    browsePositionLabel: "of",
  },
  ru: {
    readinessLabel: "Готовность",
    readinessSubtitle: "Оценка вероятности сдачи",
    readinessEmptyTitle: "Пока нет практики",
    readinessEmptyBody: "Порешайте несколько вопросов, чтобы узнать свои шансы на успех.",
    bundeslandNudge: "Укажите свою федеральную землю в настройках для более точных результатов.",
    streakLabel: "Серия",
    streakUnit: "дней",
    dueLabel: "К повторению",
    masteryTitle: "Просмотренные вопросы",
    masteryOverall: "Всего",
    weakestTitle: "Сложные вопросы",
    weakestEmpty: "Слабых мест пока нет — продолжайте практиковаться!",
    scopeGeneral: "Общий",
    loading: "Загрузка…",
    errorTitle: "Не удалось загрузить",
    errorBody: "Не удалось загрузить ваш дашборд. Попробуйте позже.",
    openInTelegramTitle: "Откройте в Telegram",
    openInTelegramBody:
      "Это приложение работает только внутри Telegram. Откройте его через кнопку меню в боте.",
    practiceButton: "Практика",
    examButton: "Экзамен",
    backToDashboardButton: "Назад на главную",
    stopButton: "Стоп",
    nextButton: "Дальше",
    whyButton: "Почему?",
    practiceDoneTitle: "Готово!",
    practiceDoneBody: "Вы разобрали все вопросы, доступные на данный момент. Загляните позже.",
    examFramingTitle: "Пробный экзамен",
    examFramingRules:
      "• 33 вопроса\n• 60 минут\n• 17 для сдачи\n• Без обратной связи до конца\n• Вопросы только на немецком",
    examStartButton: "▶️ Начать",
    examLastResultButton: "Последний результат",
    examExitButton: "Завершить (прогресс сохранится)",
    examOnboardingTitle: "Сначала завершите настройку",
    examOnboardingBody: "Чтобы начать экзамен, завершите команду /start в боте.",
    examQuestionLabel: "Вопрос",
    examTimeLeftLabel: "Осталось времени",
    examResultTitle: "Результат экзамена",
    examPassedLabel: "Сдано",
    examFailedLabel: "Не сдано",
    examPassMarkLabel: "Проходной балл",
    examWeakestTitle: "Вопросы с ошибками",
    examWeakestEmpty: "Ошибок нет — отлично!",
    examMissedMoreFormat: "+ещё {count}",
    examReviewButton: "Разбор ошибок",
    feedbackLinkLabel: "Оставить отзыв",
    feedbackTitle: "Ваш отзыв",
    feedbackPlaceholder: "Что бы вы хотели нам сообщить?",
    feedbackSubmitButton: "Отправить",
    feedbackSuccessTitle: "Спасибо!",
    feedbackSuccessBody: "Мы получили ваш отзыв и читаем всё.",
    feedbackErrorBody: "Не удалось отправить отзыв. Попробуйте позже.",
    settingsLinkLabel: "Настройки",
    settingsTitle: "Настройки",
    settingsUiLangLabel: "Язык",
    settingsTranslationLangLabel: "Язык перевода",
    settingsTranslationLangNoneOption: "Нет",
    settingsShowTranslationsLabel: "Показывать перевод в вопросах",
    settingsBundeslandLabel: "Федеральная земля",
    settingsBundeslandNotSetOption: "Не выбрано",
    settingsReminderLabel: "Ежедневное напоминание (время Берлина)",
    settingsReminderOffOption: "Выкл",
    settingsSavingLabel: "Сохранение…",
    settingsSavedLabel: "Сохранено",
    settingsSaveErrorLabel: "Не удалось сохранить. Попробуйте ещё раз.",
    settingsDoneButton: "Готово",
    markButton: "Отметить",
    unmarkButton: "Снять отметку",
    translateToggleLabel: "Перевод",
    settingsColorLabel: "Цвет",
    colorDefault: "По умолчанию",
    colorCream: "Кремовый",
    colorMint: "Мятный",
    colorSky: "Голубой",
    colorLavender: "Лавандовый",
    colorRose: "Розовый",
    colorGraphite: "Графит",
    markedLinkLabel: "Отмеченные вопросы",
    markedTitle: "Отмеченные вопросы",
    markedEmpty: "Пока нет отмеченных вопросов.",
    settingsAutoMarkWrongLabel: "Автоматически отмечать неправильные ответы",
    settingsAutoUnmarkCorrectLabel: "Автоматически снимать отметку при правильном ответе",
    browseButton: "Все вопросы",
    browsePrevButton: "Назад",
    browseNextButton: "Далее",
    browsePositionLabel: "из",
  },
  tr: {
    readinessLabel: "Hazır Olma",
    readinessSubtitle: "Tahmini geçme olasılığı",
    readinessEmptyTitle: "Henüz pratik yok",
    readinessEmptyBody: "Geçme şansınızı görmek için birkaç soru çözün.",
    bundeslandNudge: "Daha doğru sonuçlar için Ayarlar'dan eyaletinizi seçin.",
    streakLabel: "Seri",
    streakUnit: "gün",
    dueLabel: "Tekrar edilecek",
    masteryTitle: "Görülen sorular",
    masteryOverall: "Genel",
    weakestTitle: "Zayıf sorular",
    weakestEmpty: "Henüz zayıf nokta yok — pratiğe devam!",
    scopeGeneral: "Genel",
    loading: "Yükleniyor…",
    errorTitle: "Yüklenemedi",
    errorBody: "Panonuz yüklenemedi. Lütfen daha sonra tekrar deneyin.",
    openInTelegramTitle: "Telegram'da açın",
    openInTelegramBody: "Bu uygulama yalnızca Telegram içinde çalışır. Botun menü düğmesinden açın.",
    practiceButton: "Alıştırma",
    examButton: "Sınav",
    backToDashboardButton: "Panoya dön",
    stopButton: "Dur",
    nextButton: "Devam",
    whyButton: "Neden?",
    practiceDoneTitle: "Tamamlandı!",
    practiceDoneBody: "Şu an için sırası gelen tüm soruları çalıştın. Daha sonra tekrar bak.",
    examFramingTitle: "Deneme sınavı",
    examFramingRules:
      "• 33 soru\n• 60 dakika\n• Geçmek için 17\n• Sonuna kadar geri bildirim yok\n• Sorular yalnızca Almanca",
    examStartButton: "▶️ Başlat",
    examLastResultButton: "Son sonucu görüntüleyin",
    examExitButton: "Bitir (ilerleme korunur)",
    examOnboardingTitle: "Önce kurulumu tamamlayın",
    examOnboardingBody: "Sınavı başlatmak için bottaki /start komutunu tamamlayın.",
    examQuestionLabel: "Soru",
    examTimeLeftLabel: "Kalan süre",
    examResultTitle: "Sınav sonucu",
    examPassedLabel: "Geçti",
    examFailedLabel: "Geçemedi",
    examPassMarkLabel: "Geçme sınırı",
    examWeakestTitle: "Yanlış cevaplanan sorular",
    examWeakestEmpty: "Yanlış cevaplanan soru yok — harika!",
    examMissedMoreFormat: "+{count} soru daha",
    examReviewButton: "Hataları inceleyin",
    feedbackLinkLabel: "Geri bildirim gönder",
    feedbackTitle: "Geri bildiriminiz",
    feedbackPlaceholder: "Bize ne iletmek istersiniz?",
    feedbackSubmitButton: "Gönder",
    feedbackSuccessTitle: "Teşekkürler!",
    feedbackSuccessBody: "Geri bildiriminizi aldık ve her şeyi okuyoruz.",
    feedbackErrorBody: "Geri bildiriminiz gönderilemedi. Lütfen daha sonra tekrar deneyin.",
    settingsLinkLabel: "Ayarlar",
    settingsTitle: "Ayarlar",
    settingsUiLangLabel: "Dil",
    settingsTranslationLangLabel: "Çeviri dili",
    settingsTranslationLangNoneOption: "Yok",
    settingsShowTranslationsLabel: "Sorularda çeviriyi göster",
    settingsBundeslandLabel: "Eyalet (Bundesland)",
    settingsBundeslandNotSetOption: "Seçilmedi",
    settingsReminderLabel: "Günlük hatırlatma (Berlin saati)",
    settingsReminderOffOption: "Kapalı",
    settingsSavingLabel: "Kaydediliyor…",
    settingsSavedLabel: "Kaydedildi",
    settingsSaveErrorLabel: "Kaydedilemedi. Lütfen tekrar deneyin.",
    settingsDoneButton: "Tamam",
    markButton: "İşaretle",
    unmarkButton: "İşareti kaldır",
    translateToggleLabel: "Çeviri",
    settingsColorLabel: "Renk",
    colorDefault: "Varsayılan",
    colorCream: "Krem",
    colorMint: "Nane",
    colorSky: "Gökyüzü",
    colorLavender: "Lavanta",
    colorRose: "Gül",
    colorGraphite: "Grafit",
    markedLinkLabel: "İşaretli sorular",
    markedTitle: "İşaretli sorular",
    markedEmpty: "Henüz işaretli soru yok.",
    settingsAutoMarkWrongLabel: "Yanlış cevapları otomatik işaretle",
    settingsAutoUnmarkCorrectLabel: "Doğru cevaplananları otomatik işaretten kaldır",
    browseButton: "Tüm sorular",
    browsePrevButton: "Önceki",
    browseNextButton: "Sonraki",
    browsePositionLabel: "/",
  },
};

function isLang(value: string | null | undefined): value is Lang {
  return !!value && Object.prototype.hasOwnProperty.call(STRINGS, value);
}

export function stringsFor(lang: string | null | undefined): Strings {
  return STRINGS[isLang(lang) ? lang : DEFAULT_LANG];
}

// "<scope> #<n>" with the scope "general" localized; a Bundesland code stays.
export function scopeLabel(scope: string, strings: Strings): string {
  return scope === "general" ? strings.scopeGeneral : scope;
}
