import { useState } from "react";
import { submitFeedback } from "../api";
import { stringsFor } from "../i18n";

type SubmitState = "idle" | "submitting" | "error" | "success";

// Support message form: its own flow, opened from a link on Home or in Settings.
// `context` is fixed to "miniapp:dashboard" for both entry points.
export function FeedbackScreen({
  initData,
  uiLang,
}: {
  initData: string;
  uiLang: string | null;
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
      </div>
    );
  }

  return (
    <div className="feedback-screen">
      <p className="section-title">{strings.feedbackTitle}</p>
      <p className="feedback-screen__hint" data-testid="feedback-hint">
        {strings.feedbackHint}
      </p>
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
