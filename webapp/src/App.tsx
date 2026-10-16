import { useCallback, useEffect, useState } from "react";
import { fetchDashboard } from "./api";
import { applyBgColor } from "./bgColor";
import { BrowseScreen } from "./components/BrowseScreen";
import { Dashboard } from "./components/Dashboard";
import { ExamScreen } from "./components/ExamScreen";
import { FeedbackScreen } from "./components/FeedbackScreen";
import { MarkedScreen } from "./components/MarkedScreen";
import { OpenInTelegramNotice } from "./components/OpenInTelegramNotice";
import { PracticeScreen } from "./components/PracticeScreen";
import { SettingsScreen } from "./components/SettingsScreen";
import { stringsFor } from "./i18n";
import { applyTelegramTheme, applyThemeVars, getInitData, getTelegramWebApp } from "./telegram";
import type { DashboardResponse } from "./types";

type LoadState =
  | { status: "loading" }
  | { status: "ready"; data: DashboardResponse }
  | { status: "error" };

// No router library (issue #11 resolution): a single view switch. Leaving
// practice/exam/feedback/settings/marked/browse always returns to
// "dashboard" and refetches it, so it reflects attempts (or feedback,
// settings, or mark changes) just recorded by the flow the user was in.
type View = "dashboard" | "practice" | "exam" | "feedback" | "settings" | "marked" | "browse";

export default function App() {
  const initData = getInitData();
  const [state, setState] = useState<LoadState>({ status: "loading" });
  const [view, setView] = useState<View>("dashboard");
  // Settings-owned page background; null = Telegram theme (Default).
  const [bgColor, setBgColor] = useState<string | null>(null);

  const loadDashboard = useCallback(() => {
    if (!initData) return;
    fetchDashboard(initData)
      .then((data) => setState({ status: "ready", data }))
      .catch(() => setState({ status: "error" }));
  }, [initData]);

  useEffect(() => {
    if (!initData) return;
    applyTelegramTheme();
    loadDashboard();
  }, [initData, loadDashboard]);

  // The colour rides on the dashboard payload, which App loads anyway.
  const dashboardBgColor = state.status === "ready" ? state.data.bg_color : null;
  useEffect(() => {
    setBgColor(dashboardBgColor);
  }, [dashboardBgColor]);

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

  if (!initData) {
    return <OpenInTelegramNotice />;
  }

  function exitToDashboard() {
    setView("dashboard");
    loadDashboard();
  }

  if (view === "practice" && state.status === "ready") {
    return (
      <PracticeScreen
        initData={initData}
        uiLang={state.data.ui_lang}
        adsEnabled={state.data.ads_enabled}
        onExit={exitToDashboard}
      />
    );
  }

  if (view === "exam" && state.status === "ready") {
    return <ExamScreen initData={initData} uiLang={state.data.ui_lang} onExit={exitToDashboard} />;
  }

  if (view === "feedback" && state.status === "ready") {
    return (
      <FeedbackScreen initData={initData} uiLang={state.data.ui_lang} onExit={exitToDashboard} />
    );
  }

  if (view === "marked" && state.status === "ready") {
    return (
      <MarkedScreen initData={initData} uiLang={state.data.ui_lang} onExit={exitToDashboard} />
    );
  }

  if (view === "browse" && state.status === "ready") {
    return (
      <BrowseScreen initData={initData} uiLang={state.data.ui_lang} onExit={exitToDashboard} />
    );
  }

  if (view === "settings" && state.status === "ready") {
    return (
      <SettingsScreen
        initData={initData}
        uiLang={state.data.ui_lang}
        onExit={exitToDashboard}
        onOpenFeedback={() => setView("feedback")}
        onBgColorChange={setBgColor}
        onUiLangChange={(lang) =>
          setState((prev) =>
            prev.status === "ready" ? { status: "ready", data: { ...prev.data, ui_lang: lang } } : prev,
          )
        }
      />
    );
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

  return (
    <Dashboard
      data={state.data}
      onStartPractice={() => setView("practice")}
      onStartExam={() => setView("exam")}
      onOpenFeedback={() => setView("feedback")}
      onOpenSettings={() => setView("settings")}
      onOpenMarked={() => setView("marked")}
      onOpenBrowse={() => setView("browse")}
    />
  );
}
