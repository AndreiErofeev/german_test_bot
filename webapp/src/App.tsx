import { useCallback, useEffect, useRef, useState } from "react";
import { fetchDashboard } from "./api";
import { applyBgColor } from "./bgColor";
import { DueScreen, newDueMemory } from "./components/DueScreen";
import { Home } from "./components/Home";
import { ExamScreen } from "./components/ExamScreen";
import { FeedbackScreen } from "./components/FeedbackScreen";
import { MarkedScreen } from "./components/MarkedScreen";
import { OpenInTelegramNotice } from "./components/OpenInTelegramNotice";
import { QuestionsScreen, newQuestionsMemory } from "./components/QuestionsScreen";
import { PracticeScreen } from "./components/PracticeScreen";
import { SettingsScreen } from "./components/SettingsScreen";
import { TabBar, type Tab } from "./components/TabBar";
import { stringsFor } from "./i18n";
import { applyTelegramTheme, applyThemeVars, getInitData, getTelegramWebApp } from "./telegram";
import type { DashboardResponse, PracticeSource } from "./types";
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
  const [practiceSource, setPracticeSource] = useState<PracticeSource>("mixed");
  // The reviews-due queue is a sub-screen of the Home tab, not a flow: the tab
  // bar stays (Home active) and Telegram's Back button returns to Home.
  const [dueOpen, setDueOpen] = useState(false);
  // A question opened from the queue (browse index), and the queue's list and scroll.
  const [dueDetail, setDueDetail] = useState<number | null>(null);
  const dueMemory = useRef(newDueMemory());
  // The Questions tab keeps its search, filter and scroll while other tabs are open.
  const questionsMemory = useRef(newQuestionsMemory());
  // Settings-owned page background; null = Telegram theme (Default).
  const [bgColor, setBgColor] = useState<string | null>(null);

  // Counts colour changes made in Settings. A dashboard load that started
  // before the latest change must not overwrite it with its older value.
  const bgEpoch = useRef(0);
  function changeBgColor(key: string | null) {
    bgEpoch.current += 1;
    setBgColor(key);
  }

  // Same for the interface language.
  const langEpoch = useRef(0);
  // Only the latest dashboard request may change the state.
  const requestSeq = useRef(0);

  const loadDashboard = useCallback(() => {
    if (!initData) return;
    const epochAtStart = bgEpoch.current;
    const langEpochAtStart = langEpoch.current;
    const seq = ++requestSeq.current;
    fetchDashboard(initData)
      .then((data) => {
        if (seq !== requestSeq.current) return;
        setState((prev) =>
          prev.status === "ready" && langEpoch.current !== langEpochAtStart
            ? { status: "ready", data: { ...data, ui_lang: prev.data.ui_lang } }
            : { status: "ready", data },
        );
        // The colour rides on the dashboard payload, which App loads anyway.
        if (bgEpoch.current === epochAtStart) setBgColor(data.bg_color);
      })
      .catch(() => {
        if (seq !== requestSeq.current) return;
        // A failed refresh keeps what is already shown.
        setState((prev) => (prev.status === "ready" ? prev : { status: "error" }));
      });
  }, [initData]);

  function retryLoad() {
    setState({ status: "loading" });
    loadDashboard();
  }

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

  // A double tap on Back must leave the flow once.
  const flowRef = useRef<Flow | null>(null);
  flowRef.current = flow;
  const exitFlow = useCallback(() => {
    if (flowRef.current === null) return;
    flowRef.current = null;
    setFlow(null);
    loadDashboard();
  }, [loadDashboard]);

  // The Saved tab owns the live count: unsaving there updates the tab label.
  const changeSavedCount = useCallback((count: number) => {
    setState((prev) =>
      prev.status === "ready" && prev.data.marked_count !== count
        ? { status: "ready", data: { ...prev.data, marked_count: count } }
        : prev,
    );
  }, []);

  function startPractice(source: PracticeSource) {
    setPracticeSource(source);
    setFlow("practice");
  }

  const closeDue = useCallback(() => {
    setDueOpen(false);
    setDueDetail(null);
    dueMemory.current = newDueMemory();
    loadDashboard();
  }, [loadDashboard]);
  const closeDueDetail = useCallback(() => setDueDetail(null), []);

  function selectTab(next: Tab) {
    if (next === tab) {
      if (dueOpen) closeDue();
      return;
    }
    setDueOpen(false);
    setDueDetail(null);
    dueMemory.current = newDueMemory();
    setTab(next);
    loadDashboard();
  }

  // Hooks run before any early return.
  // The exam owns Back itself: during an active exam it asks before leaving.
  const hasNativeBack = useBackButton(
    flow === "exam"
      ? null
      : flow
        ? exitFlow
        : dueOpen
          ? dueDetail !== null
            ? closeDueDetail
            : closeDue
          : null,
  );

  if (!initData) {
    return <OpenInTelegramNotice />;
  }

  if (flow && state.status === "ready") {
    const { ui_lang: uiLang, ads } = state.data;
    return (
      <>
        {!hasNativeBack && flow !== "exam" && (
          <button className="btn btn--text flow-back" onClick={exitFlow}>
            {stringsFor(uiLang).backButton}
          </button>
        )}
        {flow === "practice" && (
          <PracticeScreen
            initData={initData}
            uiLang={uiLang}
            ad={ads?.practice_banner}
            source={practiceSource}
          />
        )}
        {flow === "exam" && <ExamScreen initData={initData} uiLang={uiLang} onExit={exitFlow} />}
        {flow === "feedback" && <FeedbackScreen initData={initData} uiLang={uiLang} />}
      </>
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
        <button className="btn btn--primary" onClick={retryLoad}>
          {strings.retryButton}
        </button>
      </div>
    );
  }

  const { data } = state;
  return (
    <>
      {tab === "home" && dueOpen && (
        <>
          {!hasNativeBack && (
            <button
              className="btn btn--text flow-back"
              onClick={dueDetail !== null ? closeDueDetail : closeDue}
            >
              {stringsFor(data.ui_lang).backButton}
            </button>
          )}
          <DueScreen
            initData={initData}
            uiLang={data.ui_lang}
            memory={dueMemory.current}
            detailIndex={dueDetail}
            onOpen={setDueDetail}
            onReview={() => startPractice("due")}
            onPractice={() => startPractice("mixed")}
          />
        </>
      )}
      {tab === "home" && !dueOpen && (
        <Home
          data={data}
          onStartPractice={() => startPractice("mixed")}
          onStartExam={() => setFlow("exam")}
          onOpenSettings={() => selectTab("settings")}
          onOpenDue={() => setDueOpen(true)}
          onOpenFeedback={() => setFlow("feedback")}
        />
      )}
      {tab === "questions" && (
        <QuestionsScreen initData={initData} uiLang={data.ui_lang} memory={questionsMemory.current} />
      )}
      {tab === "saved" && (
        <MarkedScreen
          initData={initData}
          uiLang={data.ui_lang}
          onPractice={() => startPractice("saved")}
          dashboardCount={data.marked_count}
          onCountChange={changeSavedCount}
        />
      )}
      {tab === "settings" && (
        <SettingsScreen
          initData={initData}
          uiLang={data.ui_lang}
          onOpenFeedback={() => setFlow("feedback")}
          onBgColorChange={changeBgColor}
          onUiLangChange={(lang) => {
            langEpoch.current += 1;
            setState((prev) =>
              prev.status === "ready" ? { status: "ready", data: { ...prev.data, ui_lang: lang } } : prev,
            );
          }}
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
