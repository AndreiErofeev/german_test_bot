import { useCallback, useEffect, useRef, useState } from "react";
import { fetchDashboard } from "./api";
import { applyBgColor } from "./bgColor";
import { BrowseScreen } from "./components/BrowseScreen";
import { Home } from "./components/Home";
import { ExamScreen } from "./components/ExamScreen";
import { FeedbackScreen } from "./components/FeedbackScreen";
import { MarkedScreen } from "./components/MarkedScreen";
import { OpenInTelegramNotice } from "./components/OpenInTelegramNotice";
import { PracticeScreen } from "./components/PracticeScreen";
import { SettingsScreen } from "./components/SettingsScreen";
import { TabBar, type Tab } from "./components/TabBar";
import { stringsFor } from "./i18n";
import { applyTelegramTheme, applyThemeVars, getInitData, getTelegramWebApp } from "./telegram";
import type { DashboardResponse } from "./types";
import { useBackButton } from "./useBackButton";

type LoadState =
  | { status: "loading" }
  | { status: "ready"; data: DashboardResponse }
  | { status: "error" };

// No router library: a tab (Home, Questions, Saved, Settings) plus an optional
// full-screen flow on top of it. Telegram's Back button closes the flow and
// returns to the tab it was opened from; the dashboard is refetched then, so
// it reflects attempts, feedback, settings and mark changes just made.
type Flow = "practice" | "exam" | "feedback";

export default function App() {
  const initData = getInitData();
  const [state, setState] = useState<LoadState>({ status: "loading" });
  const [tab, setTab] = useState<Tab>("home");
  const [flow, setFlow] = useState<Flow | null>(null);
  // Settings-owned page background; null = Telegram theme (Default).
  const [bgColor, setBgColor] = useState<string | null>(null);

  // Counts colour changes made in Settings. A dashboard load that started
  // before the latest change must not overwrite it with its older value.
  const bgEpoch = useRef(0);
  function changeBgColor(key: string | null) {
    bgEpoch.current += 1;
    setBgColor(key);
  }

  const loadDashboard = useCallback(() => {
    if (!initData) return;
    const epochAtStart = bgEpoch.current;
    fetchDashboard(initData)
      .then((data) => {
        setState({ status: "ready", data });
        // The colour rides on the dashboard payload, which App loads anyway.
        if (bgEpoch.current === epochAtStart) setBgColor(data.bg_color);
      })
      .catch(() => setState({ status: "error" }));
  }, [initData]);

  useEffect(() => {
    if (!initData) return;
    applyTelegramTheme();
    loadDashboard();
  }, [initData, loadDashboard]);

  useEffect(() => {
    applyBgColor(bgColor);
    const webApp = getTelegramWebApp();
    if (!webApp?.onEvent) return;
    const onThemeChanged = () => {
      applyThemeVars();
      applyBgColor(bgColor);
    };
    webApp.onEvent("themeChanged", onThemeChanged);
    return () => webApp.offEvent?.("themeChanged", onThemeChanged);
  }, [bgColor]);

  const exitFlow = useCallback(() => {
    setFlow(null);
    loadDashboard();
  }, [loadDashboard]);

  function selectTab(next: Tab) {
    setTab(next);
    loadDashboard();
  }

  // Hooks run before any early return.
  useBackButton(flow ? exitFlow : null);

  if (!initData) {
    return <OpenInTelegramNotice />;
  }

  if (flow && state.status === "ready") {
    const { ui_lang: uiLang, ads_enabled: adsEnabled } = state.data;
    if (flow === "practice") {
      return <PracticeScreen initData={initData} uiLang={uiLang} adsEnabled={adsEnabled} />;
    }
    if (flow === "exam") return <ExamScreen initData={initData} uiLang={uiLang} />;
    return <FeedbackScreen initData={initData} uiLang={uiLang} />;
  }

  // ui_lang isn't known yet during loading/error (it arrives with the
  // dashboard payload), so these transient states fall back to German like
  // the rest of the app's pre-auth chrome.
  const strings = stringsFor(null);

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

  const { data } = state;
  return (
    <>
      {tab === "home" && (
        <Home
          data={data}
          onStartPractice={() => setFlow("practice")}
          onStartExam={() => setFlow("exam")}
          onOpenSettings={() => selectTab("settings")}
        />
      )}
      {tab === "questions" && <BrowseScreen initData={initData} uiLang={data.ui_lang} />}
      {tab === "saved" && <MarkedScreen initData={initData} uiLang={data.ui_lang} />}
      {tab === "settings" && (
        <SettingsScreen
          initData={initData}
          uiLang={data.ui_lang}
          onOpenFeedback={() => setFlow("feedback")}
          onBgColorChange={changeBgColor}
          onUiLangChange={(lang) =>
            setState((prev) =>
              prev.status === "ready" ? { status: "ready", data: { ...prev.data, ui_lang: lang } } : prev,
            )
          }
        />
      )}
      <TabBar
        active={tab}
        savedCount={data.marked_count}
        strings={stringsFor(data.ui_lang)}
        onSelect={selectTab}
      />
    </>
  );
}
