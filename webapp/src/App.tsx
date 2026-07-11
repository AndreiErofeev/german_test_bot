import { useEffect, useState } from "react";
import { fetchDashboard } from "./api";
import { Dashboard } from "./components/Dashboard";
import { OpenInTelegramNotice } from "./components/OpenInTelegramNotice";
import { stringsFor } from "./i18n";
import { applyTelegramTheme, getInitData } from "./telegram";
import type { DashboardResponse } from "./types";

type LoadState =
  | { status: "loading" }
  | { status: "ready"; data: DashboardResponse }
  | { status: "error" };

export default function App() {
  const initData = getInitData();
  const [state, setState] = useState<LoadState>({ status: "loading" });

  useEffect(() => {
    if (!initData) return;
    applyTelegramTheme();
    fetchDashboard(initData)
      .then((data) => setState({ status: "ready", data }))
      .catch(() => setState({ status: "error" }));
  }, [initData]);

  if (!initData) {
    return <OpenInTelegramNotice />;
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

  return <Dashboard data={state.data} />;
}
