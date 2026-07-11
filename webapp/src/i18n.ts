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
  },
};

function isLang(value: string | null | undefined): value is Lang {
  return !!value && Object.prototype.hasOwnProperty.call(STRINGS, value);
}

export function stringsFor(lang: string | null | undefined): Strings {
  return STRINGS[isLang(lang) ? lang : DEFAULT_LANG];
}
