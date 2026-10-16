import { useEffect, useState } from "react";
import { fetchSettings, patchSettings } from "../api";
import { BG_COLORS, type ColorTokens, colorTokens } from "../bgColor";
import { TRANSLATION_LANG_CODES, UI_LANGS, UI_LANG_NATIVE_LABELS, stringsFor } from "../i18n";
import { getTelegramWebApp } from "../telegram";
import type { SettingsPatch, SettingsResponse } from "../types";

type LoadState =
  | { status: "loading" }
  | { status: "ready"; data: SettingsResponse }
  | { status: "error" };

type SaveState = "idle" | "saving" | "saved" | "error";

// Mirrors backend/core/bundesland.py BUNDESLAENDER (code -> German name);
// shown as-is in every UI language, same as the bot's Bundesland keyboard.
const BUNDESLAND_OPTIONS: { code: string; name: string }[] = [
  { code: "BW", name: "Baden-Württemberg" },
  { code: "BY", name: "Bayern" },
  { code: "BE", name: "Berlin" },
  { code: "BB", name: "Brandenburg" },
  { code: "HB", name: "Bremen" },
  { code: "HH", name: "Hamburg" },
  { code: "HE", name: "Hessen" },
  { code: "MV", name: "Mecklenburg-Vorpommern" },
  { code: "NI", name: "Niedersachsen" },
  { code: "NW", name: "Nordrhein-Westfalen" },
  { code: "RP", name: "Rheinland-Pfalz" },
  { code: "SL", name: "Saarland" },
  { code: "SN", name: "Sachsen" },
  { code: "ST", name: "Sachsen-Anhalt" },
  { code: "SH", name: "Schleswig-Holstein" },
  { code: "TH", name: "Thüringen" },
];

// Swatch circle: the page colour with a wedge of the accent, so the dark
// shades stay distinguishable.
function swatchStyle(tokens: ColorTokens) {
  return { background: `linear-gradient(135deg, ${tokens.bg} 55%, ${tokens.accent} 55%)` };
}

function reminderOptionValue(hour: number): string {
  return `${String(hour).padStart(2, "0")}:00`;
}

// Settings screen (issue #16, design §6): its own route reachable from a
// link on the dashboard. Each control PATCHes on change (no separate save
// button) and is optimistic-free - the displayed value only ever reflects
// `state.data`, which is only replaced by a server-confirmed PATCH response,
// never updated ahead of the request.
export function SettingsScreen({
  initData,
  uiLang,
  onExit,
  onOpenFeedback,
  onUiLangChange,
  onBgColorChange,
}: {
  initData: string;
  uiLang: string | null;
  onExit: () => void;
  onOpenFeedback: () => void;
  onUiLangChange: (lang: string | null) => void;
  onBgColorChange: (key: string | null) => void;
}) {
  const [state, setState] = useState<LoadState>({ status: "loading" });
  const [saveState, setSaveState] = useState<SaveState>("idle");
  // Bumped on Telegram themeChanged so the swatches redraw in the new shade.
  const [, setThemeEpoch] = useState(0);

  useEffect(() => {
    const webApp = getTelegramWebApp();
    if (!webApp?.onEvent) return;
    const onThemeChanged = () => setThemeEpoch((epoch) => epoch + 1);
    webApp.onEvent("themeChanged", onThemeChanged);
    return () => webApp.offEvent?.("themeChanged", onThemeChanged);
  }, []);

  useEffect(() => {
    fetchSettings(initData)
      .then((data) => {
        setState({ status: "ready", data });
        onBgColorChange(data.bg_color);
      })
      .catch(() => setState({ status: "error" }));
  }, [initData]);

  // Once loaded, the fetched settings' own ui_lang is the freshest known
  // value (controller resolution #2: a UI-language change must re-render
  // immediately) - the `uiLang` prop (from the dashboard payload) is only a
  // fallback while settings are still loading/erroring.
  const effectiveUiLang = state.status === "ready" ? state.data.ui_lang : uiLang;
  const strings = stringsFor(effectiveUiLang);

  function save(patch: SettingsPatch) {
    setSaveState("saving");
    patchSettings(initData, patch)
      .then((data) => {
        setState({ status: "ready", data });
        setSaveState("saved");
        if ("ui_lang" in patch) onUiLangChange(data.ui_lang);
        if ("bg_color" in patch) onBgColorChange(data.bg_color);
      })
      .catch(() => setSaveState("error"));
  }

  if (state.status === "loading") {
    return <div className="notice">{strings.loading}</div>;
  }

  if (state.status === "error") {
    return (
      <div className="notice">
        <p className="notice__title">{strings.errorTitle}</p>
        <p className="notice__body">{strings.errorBody}</p>
      </div>
    );
  }

  const data = state.data;
  const colorNames: Record<string, string> = {
    cream: strings.colorCream,
    mint: strings.colorMint,
    sky: strings.colorSky,
    lavender: strings.colorLavender,
    rose: strings.colorRose,
    graphite: strings.colorGraphite,
  };
  // With translation language "none" there is nothing to show, so the toggle
  // reads off and is disabled (the stored flag is kept for a later pick).
  const hasTranslationLang = (TRANSLATION_LANG_CODES as readonly string[]).includes(
    data.translation_lang ?? "",
  );

  return (
    <div className="settings-screen">
      <button className="btn btn--text" onClick={onExit}>
        {strings.backToDashboardButton}
      </button>
      <p className="section-title">{strings.settingsTitle}</p>

      {saveState !== "idle" && (
        <p className="notice__body" data-testid="settings-save-status">
          {saveState === "saving" && strings.settingsSavingLabel}
          {saveState === "saved" && strings.settingsSavedLabel}
          {saveState === "error" && strings.settingsSaveErrorLabel}
        </p>
      )}

      <label className="settings-screen__field">
        <span>{strings.settingsUiLangLabel}</span>
        <select
          value={data.ui_lang ?? UI_LANGS[0]}
          onChange={(event) => save({ ui_lang: event.target.value })}
        >
          {UI_LANGS.map((code) => (
            <option key={code} value={code}>
              {UI_LANG_NATIVE_LABELS[code]}
            </option>
          ))}
        </select>
      </label>

      <label className="settings-screen__field">
        <span>{strings.settingsTranslationLangLabel}</span>
        <select
          value={data.translation_lang ?? "none"}
          onChange={(event) => save({ translation_lang: event.target.value })}
        >
          {TRANSLATION_LANG_CODES.map((code) => (
            <option key={code} value={code}>
              {UI_LANG_NATIVE_LABELS[code]}
            </option>
          ))}
          <option value="none">{strings.settingsTranslationLangNoneOption}</option>
        </select>
      </label>

      <label className="settings-screen__field settings-screen__field--checkbox">
        <span>{strings.settingsShowTranslationsLabel}</span>
        <input
          type="checkbox"
          checked={hasTranslationLang && data.show_translations}
          disabled={!hasTranslationLang}
          onChange={(event) => save({ show_translations: event.target.checked })}
        />
      </label>

      <label className="settings-screen__field settings-screen__field--checkbox">
        <span>{strings.settingsAutoMarkWrongLabel}</span>
        <input
          type="checkbox"
          checked={data.auto_mark_wrong}
          onChange={(event) => save({ auto_mark_wrong: event.target.checked })}
        />
      </label>

      <label className="settings-screen__field settings-screen__field--checkbox">
        <span>{strings.settingsAutoUnmarkCorrectLabel}</span>
        <input
          type="checkbox"
          checked={data.auto_unmark_correct}
          onChange={(event) => save({ auto_unmark_correct: event.target.checked })}
        />
      </label>

      <div className="settings-screen__field">
        <span>{strings.settingsColorLabel}</span>
        <div className="swatches" role="radiogroup" aria-label={strings.settingsColorLabel}>
          <button
            type="button"
            role="radio"
            aria-checked={data.bg_color === null}
            aria-label={strings.colorDefault}
            disabled={saveState === "saving"}
            title={strings.colorDefault}
            className="swatch swatch--default"
            onClick={() => save({ bg_color: null })}
          />
          {BG_COLORS.map((color) => (
            <button
              key={color.key}
              type="button"
              role="radio"
              aria-checked={data.bg_color === color.key}
              aria-label={colorNames[color.key]}
              disabled={saveState === "saving"}
              title={colorNames[color.key]}
              className="swatch"
              style={swatchStyle(colorTokens(color))}
              onClick={() => save({ bg_color: color.key })}
            />
          ))}
        </div>
      </div>

      <label className="settings-screen__field">
        <span>{strings.settingsBundeslandLabel}</span>
        <select
          value={data.bundesland ?? ""}
          onChange={(event) => {
            // the disabled placeholder can't be picked, but guard anyway -
            // the empty value must never be PATCHed.
            if (event.target.value) save({ bundesland: event.target.value });
          }}
        >
          {data.bundesland === null && (
            // A never-onboarded user (get_current_user creates a bare row
            // on first Mini App contact) has no Bundesland yet; showing a
            // real Land here would fabricate a choice they never made and
            // misrepresent their question pool (general-only until set).
            <option value="" disabled>
              {strings.settingsBundeslandNotSetOption}
            </option>
          )}
          {BUNDESLAND_OPTIONS.map((option) => (
            <option key={option.code} value={option.code}>
              {option.name}
            </option>
          ))}
        </select>
      </label>

      <label className="settings-screen__field">
        <span>{strings.settingsReminderLabel}</span>
        <select
          value={data.reminder_time ?? "off"}
          onChange={(event) => {
            const value = event.target.value;
            save({ reminder_time: value === "off" ? null : value });
          }}
        >
          <option value="off">{strings.settingsReminderOffOption}</option>
          {data.reminder_hour_choices.map((hour) => (
            <option key={hour} value={reminderOptionValue(hour)}>
              {reminderOptionValue(hour)}
            </option>
          ))}
        </select>
      </label>

      <button className="btn btn--text" onClick={onOpenFeedback} data-testid="feedback-link">
        {strings.feedbackLinkLabel}
      </button>

      {/* Settings save on change; Done just leaves, same as the top back link. */}
      <button className="btn btn--primary" onClick={onExit}>
        {strings.settingsDoneButton}
      </button>
    </div>
  );
}
