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
  // Nudge to Settings when the user's Bundesland is unset (issue #20).
  bundeslandNudge: string;
  retryButton: string;
  backButton: string;
  adLabel: string;
  tabHome: string;
  tabQuestions: string;
  tabSaved: string;
  tabSettings: string;
  tabBarLabel: string;
  homeEyebrow: string;
  homeTitle: string;
  homeStreakLabel: string;
  homeDueLabel: string;
  homeExploredTitle: string;
  homeExploredProgress: string;
  homeExploredProgressOne: string;
  homeReviewDueTitle: string;
  homeReviewDueOneTitle: string;
  homeReviewDueSubtitle: string;
  dueTitle: string;
  dueSubtitle: string;
  dueSubtitleOne: string;
  dueNote: string;
  dueReviewButton: string;
  dueEmptyTitle: string;
  dueEmptyBody: string;
  dueErrorTitle: string;
  dueDoneTitle: string;
  dueDoneBody: string;
  dueTomorrowLabel: string; // on a due row capped for today
  dueSubtitleTomorrow: string; // every due question is capped for today
  dueDoneTodayTitle: string; // due practice ended, the rest is capped for today
  dueDoneTodayBody: string;
  // Label for the scope "general" in "<scope> #<n>" (QA 2026-10-02 #19).
  scopeGeneral: string;
  loading: string;
  errorTitle: string;
  errorBody: string;
  genericErrorTitle: string; // any failure outside the dashboard
  genericErrorBody: string;
  openInTelegramTitle: string;
  openInTelegramBody: string;
  // Dashboard navigation (issue #11)
  practiceButton: string;
  examButton: string;
  // Practice + exam shared chrome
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
  // Exam question screen: free navigation
  examAnsweredFormat: string;
  examSelectHint: string;
  examSavedNote: string;
  examPreviousButton: string;
  examKeepButton: string;
  // Exam review screen after question 33: answered count, row status, Submit
  examOverviewAnsweredFormat: string;
  examOverviewAnswered: string;
  examOverviewUnanswered: string;
  examOverviewNotSaved: string;
  examSubmitButton: string;
  examSubmitConfirm: string;
  examYesButton: string;
  examNoButton: string;
  examBackToReviewButton: string;
  // Exam introduction: the three numbers under the title
  examIntroTitle: string;
  examStatQuestions: string;
  examStatMinutes: string;
  examStatToPass: string;
  // Leave confirmation on Back during an active exam
  examLeaveTitle: string;
  examLeaveBody: string;
  examLeaveButton: string;
  // Shown on the question when saving its answer failed (network, server)
  examNotSaved: string;
  // Feedback (issue #12)
  feedbackLinkLabel: string;
  feedbackTitle: string;
  feedbackHint: string;
  feedbackPlaceholder: string;
  feedbackSubmitButton: string;
  feedbackSuccessTitle: string;
  feedbackSuccessBody: string;
  feedbackErrorBody: string;
  // Settings (issue #16)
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
  // Saved tab: {count} is a number.
  savedTitle: string;
  savedSubtitle: string;
  savedHint: string;
  savedPractiseButton: string;
  savedEmpty: string;
  savedUnsaveLabel: string;
  savedUnsaveError: string;
  savedDoneTitle: string;
  savedDoneBody: string;
  settingsAutoMarkWrongLabel: string;
  settingsAutoUnmarkLearnedLabel: string;
  // Browse mode (issue #33): "N <browsePositionLabel> TOTAL", e.g. "55 von 310".
  browsePrevButton: string;
  browseNextButton: string;
  browsePositionLabel: string;
  // Questions tab: {total} and {explored} are numbers.
  questionsSubtitle: string;
  questionsSearchPlaceholder: string;
  questionsFiltersLabel: string;
  questionsLegendLabel: string;
  filterAll: string;
  filterUnseen: string;
  filterSeen: string;
  questionsEmpty: string;
  questionsLoadError: string;
  // Progress circles; {count} is 1 or 2.
  circlesNotStarted: string;
  circlesLastWrong: string;
  circlesStreak: string;
  circlesLearned: string;
}

const DEFAULT_LANG: Lang = "de";

export const STRINGS: Record<Lang, Strings> = {
  de: {
    readinessLabel: "Bereitschaft",
    bundeslandNudge: "Wähle dein Bundesland in den Einstellungen für genauere Ergebnisse.",
    retryButton: "Erneut versuchen",
    backButton: "Zurück",
    adLabel: "Anzeige",
    tabHome: "Start",
    tabQuestions: "Fragen",
    tabSaved: "Gemerkt",
    tabSettings: "Einstellungen",
    tabBarLabel: "Hauptnavigation",
    homeEyebrow: "EINBÜRGERUNGSTEST",
    homeTitle: "Deine Vorbereitung",
    homeStreakLabel: "Tage in Folge",
    homeDueLabel: "Zu wiederholen",
    homeExploredTitle: "Entdeckte Fragen",
    homeExploredProgress: "{percent} % entdeckt · noch {remaining} Fragen zu entdecken",
    homeExploredProgressOne: "{percent} % entdeckt · noch 1 Frage zu entdecken",
    homeReviewDueTitle: "{count} Fragen zur Wiederholung fällig",
    homeReviewDueOneTitle: "1 Frage zur Wiederholung fällig",
    homeReviewDueSubtitle: "Wiederholungsliste öffnen",
    dueTitle: "Zur Wiederholung",
    dueSubtitle: "{count} Fragen warten auf deine Wiederholung.",
    dueSubtitleOne: "1 Frage wartet auf deine Wiederholung.",
    dueNote: "Dein Wiederholungsplan ist unabhängig von Gemerkt.",
    dueReviewButton: "Fällige Fragen wiederholen · {count}",
    dueEmptyTitle: "Gerade nichts fällig",
    dueEmptyBody: "Übe neue Fragen, dann entsteht hier deine Wiederholungsliste.",
    dueErrorTitle: "Wiederholungsliste konnte nicht geladen werden",
    dueDoneTitle: "Wiederholung geschafft",
    dueDoneBody: "Gerade ist nichts mehr fällig.",
    dueTomorrowLabel: "Morgen",
    dueSubtitleTomorrow: "Diese Fragen kommen morgen wieder.",
    dueDoneTodayTitle: "Das war's für heute",
    dueDoneTodayBody: "Der Rest kommt morgen wieder.",
    scopeGeneral: "Allgemein",
    loading: "Lädt…",
    errorTitle: "Fehler beim Laden",
    errorBody: "Dein Dashboard konnte nicht geladen werden. Versuche es später erneut.",
    genericErrorTitle: "Etwas ist schiefgelaufen",
    genericErrorBody: "Bitte versuche es später erneut.",
    openInTelegramTitle: "In Telegram öffnen",
    openInTelegramBody:
      "Diese App funktioniert nur innerhalb von Telegram. Öffne sie über den Menü-Button im Bot.",
    practiceButton: "Üben",
    examButton: "Prüfung",
    nextButton: "Weiter",
    whyButton: "Warum?",
    practiceDoneTitle: "Geschafft!",
    practiceDoneBody:
      "Du hast alle fälligen Fragen für jetzt geübt. Schau später wieder vorbei.",
    examFramingTitle: "Prüfungssimulation",
    examFramingRules:
      "Keine Rückmeldung bis zum Ende\nFragen nur auf Deutsch\nEine Antwort wird beim Antippen gespeichert; du kannst sie bis zum Ende ändern\nMit Vorherige und Weiter wechselst du zwischen den Fragen\nDer Timer läuft weiter, wenn du die Prüfung verlässt",
    examStartButton: "Prüfung starten",
    examLastResultButton: "Letztes Ergebnis ansehen",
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
    examNotSaved: "Antwort nicht gespeichert. Tippe sie noch einmal an.",
    examLeaveTitle: "Prüfung verlassen?",
    examLeaveBody: "Deine Antworten sind gespeichert, aber der Timer läuft weiter. Du kannst fortfahren, bevor die Zeit abläuft.",
    examLeaveButton: "Prüfung verlassen",
    examIntroTitle: "Stell dich der Prüfung.",
    examStatQuestions: "Fragen",
    examStatMinutes: "Minuten",
    examStatToPass: "zum Bestehen",
    examAnsweredFormat: "{count} beantwortet",
    examSelectHint: "Wähle eine Antwort und tippe dann auf Weiter.",
    examSavedNote: "Antwort gespeichert. Du kannst sie ändern.",
    examPreviousButton: "Vorherige",
    examKeepButton: "Prüfung fortsetzen",
    examOverviewAnsweredFormat: "{count} von {total} beantwortet",
    examOverviewAnswered: "Beantwortet",
    examOverviewUnanswered: "Nicht beantwortet",
    examOverviewNotSaved: "Nicht gespeichert",
    examSubmitButton: "Abgeben",
    examSubmitConfirm: "Möchtest du die Prüfung beenden? Du hast nicht alle Fragen beantwortet.",
    examYesButton: "Ja",
    examNoButton: "Nein",
    examBackToReviewButton: "Zurück zur Übersicht",
    feedbackLinkLabel: "An den Support schreiben",
    feedbackTitle: "Support",
    feedbackHint: "Du startest ein Gespräch mit dem Support. Stell eine Frage, melde einen Fehler, schlag eine Idee oder eine Zusammenarbeit vor. Wir antworten hier im Bot-Chat.",
    feedbackPlaceholder: "Deine Nachricht",
    feedbackSubmitButton: "Senden",
    feedbackSuccessTitle: "Nachricht gesendet",
    feedbackSuccessBody: "Wir antworten dir hier im Bot-Chat.",
    feedbackErrorBody: "Deine Nachricht konnte nicht gesendet werden. Versuche es später erneut.",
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
    savedTitle: "Gemerkte Fragen",
    savedSubtitle: "{count} gemerkt · von dir oder nach einer falschen Antwort",
    savedHint: "Tippe auf eine Frage, um sie zu öffnen. Tippe auf ihr Lesezeichen, um sie zu entfernen.",
    savedPractiseButton: "Alle {count} üben",
    savedEmpty: "Merke eine Frage mit ihrem Lesezeichen. Ist die Einstellung an, merkt auch eine falsche Antwort die Frage.",
    savedUnsaveLabel: "Aus Gemerkt entfernen",
    savedUnsaveError: "Die Frage konnte nicht entfernt werden. Bitte versuche es erneut.",
    savedDoneTitle: "Für heute geschafft",
    savedDoneBody: "Keine gemerkte Frage ist heute noch offen.",
    settingsAutoMarkWrongLabel: "Falsche Antworten automatisch markieren",
    settingsAutoUnmarkLearnedLabel: "Aus Gemerkt entfernen, wenn gelernt",
    browsePrevButton: "Zurück",
    browseNextButton: "Weiter",
    browsePositionLabel: "von",
    questionsSubtitle: "{total} Fragen · {explored} entdeckt",
    questionsSearchPlaceholder: "Frage oder Nummer suchen",
    questionsFiltersLabel: "Filter",
    questionsLegendLabel: "Status",
    filterAll: "Alle",
    filterUnseen: "Ungesehen",
    filterSeen: "Gesehen",
    questionsEmpty: "Keine Fragen gefunden.",
    questionsLoadError: "Die Fragen konnten nicht geladen werden.",
    circlesNotStarted: "Nicht begonnen",
    circlesLastWrong: "Letzte Antwort falsch",
    circlesStreak: "{count} von 3 richtig",
    circlesLearned: "Gelernt",
  },
  en: {
    readinessLabel: "Readiness",
    bundeslandNudge: "Choose your federal state in Settings for more accurate results.",
    retryButton: "Try again",
    backButton: "Back",
    adLabel: "Ad",
    tabHome: "Home",
    tabQuestions: "Questions",
    tabSaved: "Saved",
    tabSettings: "Settings",
    tabBarLabel: "Main navigation",
    homeEyebrow: "EINBÜRGERUNGSTEST",
    homeTitle: "Your preparation",
    homeStreakLabel: "Day streak",
    homeDueLabel: "Review due",
    homeExploredTitle: "Questions explored",
    homeExploredProgress: "{percent}% explored · {remaining} questions still to discover",
    homeExploredProgressOne: "{percent}% explored · 1 question still to discover",
    homeReviewDueTitle: "{count} questions due for review",
    homeReviewDueOneTitle: "1 question due for review",
    homeReviewDueSubtitle: "Open your review queue",
    dueTitle: "Due for review",
    dueSubtitle: "{count} questions are ready to revisit.",
    dueSubtitleOne: "1 question is ready to revisit.",
    dueNote: "Your review schedule is separate from Saved.",
    dueReviewButton: "Review due questions · {count}",
    dueEmptyTitle: "Nothing due right now",
    dueEmptyBody: "Practice new questions to build your review queue.",
    dueErrorTitle: "Couldn't load your review queue",
    dueDoneTitle: "Reviews cleared",
    dueDoneBody: "Nothing else is due right now.",
    dueTomorrowLabel: "Tomorrow",
    dueSubtitleTomorrow: "These questions come back tomorrow.",
    dueDoneTodayTitle: "That's all for today",
    dueDoneTodayBody: "The rest comes back tomorrow.",
    scopeGeneral: "General",
    loading: "Loading…",
    errorTitle: "Couldn't load dashboard",
    errorBody: "Something went wrong loading your dashboard. Please try again later.",
    genericErrorTitle: "Something went wrong",
    genericErrorBody: "Please try again later.",
    openInTelegramTitle: "Open in Telegram",
    openInTelegramBody: "This app only works inside Telegram. Open it from the bot's menu button.",
    practiceButton: "Practice",
    examButton: "Exam",
    nextButton: "Next",
    whyButton: "Why?",
    practiceDoneTitle: "All done!",
    practiceDoneBody: "You've practiced all the questions due for now. Check back later.",
    examFramingTitle: "Exam simulation",
    examFramingRules:
      "No feedback until the end\nQuestions in German only\nA tap on an answer saves it; you can change it until you finish\nPrevious and Next move between the questions\nThe timer keeps running if you leave",
    examStartButton: "Start exam",
    examLastResultButton: "View last result",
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
    examNotSaved: "Answer not saved. Tap it again.",
    examLeaveTitle: "Leave this exam?",
    examLeaveBody: "Your answers are saved, but the timer will keep running. You can resume before time runs out.",
    examLeaveButton: "Leave exam",
    examIntroTitle: "Put yourself to the test.",
    examStatQuestions: "Questions",
    examStatMinutes: "Minutes",
    examStatToPass: "To pass",
    examAnsweredFormat: "{count} answered",
    examSelectHint: "Select an answer, then tap Next.",
    examSavedNote: "Answer saved. You can change it.",
    examPreviousButton: "Previous",
    examKeepButton: "Keep taking exam",
    examOverviewAnsweredFormat: "{count} of {total} answered",
    examOverviewAnswered: "Answered",
    examOverviewUnanswered: "Not answered",
    examOverviewNotSaved: "Not saved",
    examSubmitButton: "Submit",
    examSubmitConfirm: "Do you want to finish the test? You have not answered all questions.",
    examYesButton: "Yes",
    examNoButton: "No",
    examBackToReviewButton: "Back to review",
    feedbackLinkLabel: "Write to support",
    feedbackTitle: "Support",
    feedbackHint: "You are starting a conversation with support. Ask a question, report a bug, suggest an idea or a partnership. We reply here in the bot chat.",
    feedbackPlaceholder: "Your message",
    feedbackSubmitButton: "Send",
    feedbackSuccessTitle: "Message sent",
    feedbackSuccessBody: "We'll reply here in the bot chat.",
    feedbackErrorBody: "Couldn't send your message. Please try again later.",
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
    savedTitle: "Saved questions",
    savedSubtitle: "{count} saved · by you or after a wrong answer",
    savedHint: "Tap a question to open it. Tap its bookmark to remove.",
    savedPractiseButton: "Practise all {count}",
    savedEmpty: "Save a question with its bookmark. With the setting on, a wrong answer saves it too.",
    savedUnsaveLabel: "Remove from Saved",
    savedUnsaveError: "Couldn't remove the question. Please try again.",
    savedDoneTitle: "Done for today",
    savedDoneBody: "No saved question is left for today.",
    settingsAutoMarkWrongLabel: "Automatically mark wrong answers",
    settingsAutoUnmarkLearnedLabel: "Remove from Saved when learned",
    browsePrevButton: "Previous",
    browseNextButton: "Next",
    browsePositionLabel: "of",
    questionsSubtitle: "{total} questions · {explored} explored",
    questionsSearchPlaceholder: "Search question or number",
    questionsFiltersLabel: "Filter",
    questionsLegendLabel: "Status",
    filterAll: "All",
    filterUnseen: "Unseen",
    filterSeen: "Seen",
    questionsEmpty: "No questions found.",
    questionsLoadError: "Couldn't load the questions.",
    circlesNotStarted: "Not started",
    circlesLastWrong: "Last answer wrong",
    circlesStreak: "{count} of 3 correct",
    circlesLearned: "Learned",
  },
  ru: {
    readinessLabel: "Готовность",
    bundeslandNudge: "Укажите свою федеральную землю в настройках для более точных результатов.",
    retryButton: "Повторить",
    backButton: "Назад",
    adLabel: "Реклама",
    tabHome: "Главная",
    tabQuestions: "Вопросы",
    tabSaved: "Отмеченные",
    tabSettings: "Настройки",
    tabBarLabel: "Основная навигация",
    homeEyebrow: "EINBÜRGERUNGSTEST",
    homeTitle: "Ваша подготовка",
    homeStreakLabel: "Дней подряд",
    homeDueLabel: "К повторению",
    homeExploredTitle: "Изучено вопросов",
    homeExploredProgress: "Изучено {percent}% · осталось открыть вопросов: {remaining}",
    homeExploredProgressOne: "Изучено {percent}% · осталось открыть вопросов: 1",
    homeReviewDueTitle: "К повторению: вопросов — {count}",
    homeReviewDueOneTitle: "К повторению: 1 вопрос",
    homeReviewDueSubtitle: "Открыть очередь повторения",
    dueTitle: "К повторению",
    dueSubtitle: "Вопросов, готовых к повторению: {count}.",
    dueSubtitleOne: "1 вопрос готов к повторению.",
    dueNote: "Расписание повторений не зависит от «Отмеченных».",
    dueReviewButton: "Повторить вопросы · {count}",
    dueEmptyTitle: "Сейчас повторять нечего",
    dueEmptyBody: "Практикуйте новые вопросы, и здесь появится очередь повторения.",
    dueErrorTitle: "Не удалось загрузить очередь повторения",
    dueDoneTitle: "Повторение завершено",
    dueDoneBody: "Сейчас больше нечего повторять.",
    dueTomorrowLabel: "Завтра",
    dueSubtitleTomorrow: "Эти вопросы вернутся завтра.",
    dueDoneTodayTitle: "На сегодня всё",
    dueDoneTodayBody: "Остальное вернётся завтра.",
    scopeGeneral: "Общий",
    loading: "Загрузка…",
    errorTitle: "Не удалось загрузить",
    errorBody: "Не удалось загрузить ваш дашборд. Попробуйте позже.",
    genericErrorTitle: "Что-то пошло не так",
    genericErrorBody: "Попробуйте позже.",
    openInTelegramTitle: "Откройте в Telegram",
    openInTelegramBody:
      "Это приложение работает только внутри Telegram. Откройте его через кнопку меню в боте.",
    practiceButton: "Практика",
    examButton: "Экзамен",
    nextButton: "Дальше",
    whyButton: "Почему?",
    practiceDoneTitle: "Готово!",
    practiceDoneBody: "Вы разобрали все вопросы, доступные на данный момент. Загляните позже.",
    examFramingTitle: "Пробный экзамен",
    examFramingRules:
      "Без обратной связи до конца\nВопросы только на немецком\nОтвет сохраняется сразу; его можно изменить до завершения\n«Предыдущий» и «Дальше» переключают вопросы\nТаймер идёт, даже если вы выйдете",
    examStartButton: "Начать экзамен",
    examLastResultButton: "Последний результат",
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
    examNotSaved: "Ответ не сохранён. Нажмите на него ещё раз.",
    examLeaveTitle: "Выйти из экзамена?",
    examLeaveBody: "Ваши ответы сохранены, но таймер продолжит идти. Вы можете вернуться, пока время не истекло.",
    examLeaveButton: "Выйти из экзамена",
    examIntroTitle: "Проверьте себя.",
    examStatQuestions: "вопроса",
    examStatMinutes: "минут",
    examStatToPass: "для сдачи",
    examAnsweredFormat: "Отвечено: {count}",
    examSelectHint: "Выберите ответ и нажмите «Дальше».",
    examSavedNote: "Ответ сохранён. Его можно изменить.",
    examPreviousButton: "Предыдущий",
    examKeepButton: "Продолжить экзамен",
    examOverviewAnsweredFormat: "Отвечено: {count} из {total}",
    examOverviewAnswered: "Есть ответ",
    examOverviewUnanswered: "Нет ответа",
    examOverviewNotSaved: "Не сохранён",
    examSubmitButton: "Сдать",
    examSubmitConfirm: "Завершить экзамен? Вы ответили не на все вопросы.",
    examYesButton: "Да",
    examNoButton: "Нет",
    examBackToReviewButton: "Назад к обзору",
    feedbackLinkLabel: "Написать в поддержку",
    feedbackTitle: "Поддержка",
    feedbackHint: "Вы начинаете диалог с поддержкой. Задайте вопрос, сообщите об ошибке, предложите идею или сотрудничество. Мы ответим здесь, в чате с ботом.",
    feedbackPlaceholder: "Ваше сообщение",
    feedbackSubmitButton: "Отправить",
    feedbackSuccessTitle: "Сообщение отправлено",
    feedbackSuccessBody: "Мы ответим вам здесь, в чате с ботом.",
    feedbackErrorBody: "Не удалось отправить сообщение. Попробуйте позже.",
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
    savedTitle: "Отмеченные вопросы",
    savedSubtitle: "{count} отмечено · вами или после неверного ответа",
    savedHint: "Нажмите на вопрос, чтобы открыть его. Нажмите на закладку, чтобы убрать.",
    savedPractiseButton: "Тренировать все {count}",
    savedEmpty: "Отметьте вопрос закладкой. Если настройка включена, вопрос отмечается и после неверного ответа.",
    savedUnsaveLabel: "Убрать из отмеченных",
    savedUnsaveError: "Не удалось убрать вопрос. Попробуйте ещё раз.",
    savedDoneTitle: "На сегодня всё",
    savedDoneBody: "Сегодня не осталось отмеченных вопросов.",
    settingsAutoMarkWrongLabel: "Автоматически отмечать неправильные ответы",
    settingsAutoUnmarkLearnedLabel: "Убирать из отмеченных, когда выучено",
    browsePrevButton: "Назад",
    browseNextButton: "Далее",
    browsePositionLabel: "из",
    questionsSubtitle: "{total} вопросов · просмотрено {explored}",
    questionsSearchPlaceholder: "Поиск по вопросу или номеру",
    questionsFiltersLabel: "Фильтр",
    questionsLegendLabel: "Статус",
    filterAll: "Все",
    filterUnseen: "Новые",
    filterSeen: "Виденные",
    questionsEmpty: "Вопросы не найдены.",
    questionsLoadError: "Не удалось загрузить вопросы.",
    circlesNotStarted: "Не начато",
    circlesLastWrong: "Последний ответ неверный",
    circlesStreak: "{count} из 3 верно",
    circlesLearned: "Выучено",
  },
  tr: {
    readinessLabel: "Hazır Olma",
    bundeslandNudge: "Daha doğru sonuçlar için Ayarlar'dan eyaletinizi seçin.",
    retryButton: "Tekrar dene",
    backButton: "Geri",
    adLabel: "Reklam",
    tabHome: "Ana sayfa",
    tabQuestions: "Sorular",
    tabSaved: "Kayıtlı",
    tabSettings: "Ayarlar",
    tabBarLabel: "Ana gezinme",
    homeEyebrow: "EINBÜRGERUNGSTEST",
    homeTitle: "Hazırlığınız",
    homeStreakLabel: "Gün serisi",
    homeDueLabel: "Tekrar edilecek",
    homeExploredTitle: "Keşfedilen sorular",
    homeExploredProgress: "%{percent} keşfedildi · keşfedilecek {remaining} soru kaldı",
    homeExploredProgressOne: "%{percent} keşfedildi · keşfedilecek 1 soru kaldı",
    homeReviewDueTitle: "Tekrar bekleyen soru: {count}",
    homeReviewDueOneTitle: "Tekrar bekleyen 1 soru",
    homeReviewDueSubtitle: "Tekrar sırasını aç",
    dueTitle: "Tekrar zamanı",
    dueSubtitle: "Tekrar etmeye hazır {count} soru var.",
    dueSubtitleOne: "Tekrar etmeye hazır 1 soru var.",
    dueNote: "Tekrar planın Kayıtlı sorulardan ayrıdır.",
    dueReviewButton: "Zamanı gelen soruları tekrar et · {count}",
    dueEmptyTitle: "Şu an tekrar edilecek soru yok",
    dueEmptyBody: "Yeni sorular çözerek tekrar listeni oluştur.",
    dueErrorTitle: "Tekrar listesi yüklenemedi",
    dueDoneTitle: "Tekrarlar tamamlandı",
    dueDoneBody: "Şu an zamanı gelen başka soru yok.",
    dueTomorrowLabel: "Yarın",
    dueSubtitleTomorrow: "Bu sorular yarın geri gelecek.",
    dueDoneTodayTitle: "Bugünlük bu kadar",
    dueDoneTodayBody: "Kalanlar yarın geri gelecek.",
    scopeGeneral: "Genel",
    loading: "Yükleniyor…",
    errorTitle: "Yüklenemedi",
    errorBody: "Panonuz yüklenemedi. Lütfen daha sonra tekrar deneyin.",
    genericErrorTitle: "Bir şeyler ters gitti",
    genericErrorBody: "Lütfen daha sonra tekrar deneyin.",
    openInTelegramTitle: "Telegram'da açın",
    openInTelegramBody: "Bu uygulama yalnızca Telegram içinde çalışır. Botun menü düğmesinden açın.",
    practiceButton: "Alıştırma",
    examButton: "Sınav",
    nextButton: "Devam",
    whyButton: "Neden?",
    practiceDoneTitle: "Tamamlandı!",
    practiceDoneBody: "Şu an için sırası gelen tüm soruları çalıştın. Daha sonra tekrar bak.",
    examFramingTitle: "Deneme sınavı",
    examFramingRules:
      "Sonuna kadar geri bildirim yok\nSorular yalnızca Almanca\nSeçtiğiniz cevap hemen kaydedilir; bitirene kadar değiştirebilirsiniz\nÖnceki ve Devam ile sorular arasında geçiş yapın\nSınavdan çıksanız da süre işlemeye devam eder",
    examStartButton: "Sınava başlayın",
    examLastResultButton: "Son sonucu görüntüleyin",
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
    examNotSaved: "Cevap kaydedilmedi. Tekrar dokunun.",
    examLeaveTitle: "Sınavdan çıkılsın mı?",
    examLeaveBody: "Cevaplarınız kaydedildi, ancak süre işlemeye devam edecek. Süre dolmadan devam edebilirsiniz.",
    examLeaveButton: "Sınavdan çıkın",
    examIntroTitle: "Kendinizi sınayın.",
    examStatQuestions: "soru",
    examStatMinutes: "dakika",
    examStatToPass: "geçmek için",
    examAnsweredFormat: "{count} cevaplandı",
    examSelectHint: "Bir cevap seçin, ardından Devam'a dokunun.",
    examSavedNote: "Cevap kaydedildi. Değiştirebilirsiniz.",
    examPreviousButton: "Önceki",
    examKeepButton: "Sınava devam edin",
    examOverviewAnsweredFormat: "{total} sorudan {count} tanesi cevaplandı",
    examOverviewAnswered: "Cevaplandı",
    examOverviewUnanswered: "Cevaplanmadı",
    examOverviewNotSaved: "Kaydedilmedi",
    examSubmitButton: "Teslim edin",
    examSubmitConfirm: "Sınavı bitirmek istiyor musunuz? Tüm soruları cevaplamadınız.",
    examYesButton: "Evet",
    examNoButton: "Hayır",
    examBackToReviewButton: "Genel bakışa dönün",
    feedbackLinkLabel: "Desteğe yaz",
    feedbackTitle: "Destek",
    feedbackHint: "Destek ile bir konuşma başlatıyorsunuz. Soru sorun, hata bildirin, bir fikir ya da iş birliği önerin. Size burada, bot sohbetinde cevap veririz.",
    feedbackPlaceholder: "Mesajınız",
    feedbackSubmitButton: "Gönder",
    feedbackSuccessTitle: "Mesaj gönderildi",
    feedbackSuccessBody: "Size burada, bot sohbetinde cevap vereceğiz.",
    feedbackErrorBody: "Mesajınız gönderilemedi. Lütfen daha sonra tekrar deneyin.",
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
    savedTitle: "Kayıtlı sorular",
    savedSubtitle: "{count} kayıtlı · sizin tarafınızdan veya yanlış cevaptan sonra",
    savedHint: "Açmak için bir soruya dokunun. Kaldırmak için yer imine dokunun.",
    savedPractiseButton: "Tümünü çalış ({count})",
    savedEmpty: "Bir soruyu yer imiyle kaydedin. Ayar açıksa yanlış cevap da soruyu kaydeder.",
    savedUnsaveLabel: "Kayıtlılardan kaldır",
    savedUnsaveError: "Soru kaldırılamadı. Lütfen tekrar deneyin.",
    savedDoneTitle: "Bugünlük bu kadar",
    savedDoneBody: "Bugün kayıtlı soru kalmadı.",
    settingsAutoMarkWrongLabel: "Yanlış cevapları otomatik işaretle",
    settingsAutoUnmarkLearnedLabel: "Öğrenilince kayıtlılardan kaldır",
    browsePrevButton: "Önceki",
    browseNextButton: "Sonraki",
    browsePositionLabel: "/",
    questionsSubtitle: "{total} soru · {explored} keşfedildi",
    questionsSearchPlaceholder: "Soru veya numara ara",
    questionsFiltersLabel: "Filtre",
    questionsLegendLabel: "Durum",
    filterAll: "Tümü",
    filterUnseen: "Görülmemiş",
    filterSeen: "Görülmüş",
    questionsEmpty: "Soru bulunamadı.",
    questionsLoadError: "Sorular yüklenemedi.",
    circlesNotStarted: "Başlanmadı",
    circlesLastWrong: "Son cevap yanlış",
    circlesStreak: "3'te {count} doğru",
    circlesLearned: "Öğrenildi",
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
