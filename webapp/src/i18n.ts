// Minimal typed i18n dictionary, mirroring the bot's dictionary approach in
// backend/core/i18n.py (UI_LANG_LABELS: de, en, ru, tr) — no i18n framework.

export type Lang = "de" | "en" | "ru" | "tr";

export const UI_LANGS: Lang[] = ["de", "en", "ru", "tr"];

export interface Strings {
  readinessLabel: string;
  readinessSubtitle: string;
  streakLabel: string;
  streakUnit: string;
  dueLabel: string;
  masteryTitle: string;
  masteryOverall: string;
  weakestTitle: string;
  weakestEmpty: string;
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
  translationToggleLabel: string;
  // Practice screen
  practiceDoneTitle: string;
  practiceDoneBody: string;
  // Exam screen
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
}

const DEFAULT_LANG: Lang = "de";

export const STRINGS: Record<Lang, Strings> = {
  de: {
    readinessLabel: "Bereitschaft",
    readinessSubtitle: "Geschätzte Bestehenswahrscheinlichkeit",
    streakLabel: "Serie",
    streakUnit: "Tage",
    dueLabel: "Fällige Wiederholungen",
    masteryTitle: "Beherrschung",
    masteryOverall: "Gesamt",
    weakestTitle: "Schwächste Fragen",
    weakestEmpty: "Noch keine Schwachstellen – weiter so!",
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
    translationToggleLabel: "Übersetzung anzeigen",
    practiceDoneTitle: "Geschafft!",
    practiceDoneBody:
      "Du hast alle fälligen Fragen für jetzt geübt. Schau später wieder vorbei.",
    examOnboardingTitle: "Bitte zuerst einrichten",
    examOnboardingBody: "Schließe /start im Bot ab, um die Prüfung zu starten.",
    examQuestionLabel: "Frage",
    examTimeLeftLabel: "Verbleibende Zeit",
    examResultTitle: "Prüfungsergebnis",
    examPassedLabel: "Bestanden",
    examFailedLabel: "Nicht bestanden",
    examPassMarkLabel: "Bestehensgrenze",
    examWeakestTitle: "Schwächste Themen",
    examWeakestEmpty: "Keine offenen Punkte – sehr gut!",
  },
  en: {
    readinessLabel: "Readiness",
    readinessSubtitle: "Estimated chance of passing",
    streakLabel: "Streak",
    streakUnit: "days",
    dueLabel: "Due for review",
    masteryTitle: "Mastery",
    masteryOverall: "Overall",
    weakestTitle: "Questions to review",
    weakestEmpty: "No weak spots yet — keep practicing!",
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
    translationToggleLabel: "Show translation",
    practiceDoneTitle: "All done!",
    practiceDoneBody: "You've practiced all the questions due for now. Check back later.",
    examOnboardingTitle: "Please finish setup first",
    examOnboardingBody: "Complete /start in the bot to start the exam.",
    examQuestionLabel: "Question",
    examTimeLeftLabel: "Time left",
    examResultTitle: "Exam result",
    examPassedLabel: "Passed",
    examFailedLabel: "Not passed",
    examPassMarkLabel: "Pass mark",
    examWeakestTitle: "Weakest topics",
    examWeakestEmpty: "No weak spots – great job!",
  },
  ru: {
    readinessLabel: "Готовность",
    readinessSubtitle: "Оценка вероятности сдачи",
    streakLabel: "Серия",
    streakUnit: "дней",
    dueLabel: "Повторения на сегодня",
    masteryTitle: "Освоение",
    masteryOverall: "Всего",
    weakestTitle: "Сложные вопросы",
    weakestEmpty: "Слабых мест пока нет — продолжайте практиковаться!",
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
    translationToggleLabel: "Показать перевод",
    practiceDoneTitle: "Готово!",
    practiceDoneBody: "Вы разобрали все вопросы, доступные на данный момент. Загляните позже.",
    examOnboardingTitle: "Сначала завершите настройку",
    examOnboardingBody: "Чтобы начать экзамен, завершите команду /start в боте.",
    examQuestionLabel: "Вопрос",
    examTimeLeftLabel: "Осталось времени",
    examResultTitle: "Результат экзамена",
    examPassedLabel: "Сдано",
    examFailedLabel: "Не сдано",
    examPassMarkLabel: "Проходной балл",
    examWeakestTitle: "Слабые темы",
    examWeakestEmpty: "Слабых мест нет — отлично!",
  },
  tr: {
    readinessLabel: "Hazır Olma",
    readinessSubtitle: "Tahmini geçme olasılığı",
    streakLabel: "Seri",
    streakUnit: "gün",
    dueLabel: "Tekrar zamanı gelenler",
    masteryTitle: "Hakimiyet",
    masteryOverall: "Genel",
    weakestTitle: "Zayıf sorular",
    weakestEmpty: "Henüz zayıf nokta yok — pratiğe devam!",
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
    translationToggleLabel: "Çeviriyi göster",
    practiceDoneTitle: "Tamamlandı!",
    practiceDoneBody: "Şu an için sırası gelen tüm soruları çalıştın. Daha sonra tekrar bak.",
    examOnboardingTitle: "Önce kurulumu tamamlayın",
    examOnboardingBody: "Sınavı başlatmak için bottaki /start komutunu tamamlayın.",
    examQuestionLabel: "Soru",
    examTimeLeftLabel: "Kalan süre",
    examResultTitle: "Sınav sonucu",
    examPassedLabel: "Geçti",
    examFailedLabel: "Geçemedi",
    examPassMarkLabel: "Geçme sınırı",
    examWeakestTitle: "Zayıf konular",
    examWeakestEmpty: "Zayıf nokta yok — harika!",
  },
};

function isLang(value: string | null | undefined): value is Lang {
  return !!value && Object.prototype.hasOwnProperty.call(STRINGS, value);
}

export function stringsFor(lang: string | null | undefined): Strings {
  return STRINGS[isLang(lang) ? lang : DEFAULT_LANG];
}
