import { useState } from "react";
import { submitFeedback } from "../api";
import { stringsFor } from "../i18n";

type SubmitState = "idle" | "submitting" | "error" | "success";

// Feedback form (issue #12, design §5): its own route reachable from a
// small link on the dashboard (the settings screen linking here is #16).
// `context` is fixed to "miniapp:dashboard" since that's the only entry
// point today.
export function FeedbackScreen({
  initData,
  uiLang,
  onExit,
}: {
  initData: string;
  uiLang: string | null;
  onExit: () => void;
}) {
  const strings = stringsFor(uiLang);
  const [text, setText] = useState("");
  const [state, setState] = useState<SubmitState>("idle");

  function handleSubmit() {
    const trimmed = text.trim();
    if (!trimmed) return;
    setState("submitting");
    submitFeedback(initData, trimmed, "miniapp:dashboard")
      .then(() => setState("success"))
      .catch(() => setState("error"));
  }

  if (state === "success") {
    return (
      <div className="notice" data-testid="feedback-success">
        <p className="notice__title">{strings.feedbackSuccessTitle}</p>
        <p className="notice__body">{strings.feedbackSuccessBody}</p>
        <button className="btn btn--primary" onClick={onExit}>
          {strings.backToDashboardButton}
        </button>
      </div>
    );
  }

  return (
    <div className="feedback-screen">
      <button className="btn btn--text" onClick={onExit}>
        {strings.backToDashboardButton}
      </button>
      <p className="section-title">{strings.feedbackTitle}</p>
      <textarea
        className="feedback-screen__textarea"
        value={text}
        placeholder={strings.feedbackPlaceholder}
        onChange={(event) => setText(event.target.value)}
        disabled={state === "submitting"}
      />
      {state === "error" && <p className="notice__body">{strings.feedbackErrorBody}</p>}
      <button
        className="btn btn--primary"
        onClick={handleSubmit}
        disabled={state === "submitting" || !text.trim()}
      >
        {strings.feedbackSubmitButton}
      </button>
    </div>
  );
}
