import { STRINGS, UI_LANGS } from "../i18n";

// Shown outside Telegram (no initData) instead of crashing — the whole
// standalone-web story for this issue (design resolution #11). The user's
// language isn't known yet at this point (no authed session), so - like the
// bot's CHOOSE_UI_LANG_PROMPT - this is spelled out in every UI language.
export function OpenInTelegramNotice() {
  return (
    <div className="notice" data-testid="open-in-telegram-notice">
      {UI_LANGS.map((lang) => {
        const strings = STRINGS[lang];
        return (
          <div key={lang} className="notice__lang">
            <p className="notice__title">{strings.openInTelegramTitle}</p>
            <p className="notice__body">{strings.openInTelegramBody}</p>
          </div>
        );
      })}
    </div>
  );
}
