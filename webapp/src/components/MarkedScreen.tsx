import { useEffect, useState } from "react";
import { fetchMarks, unmarkQuestion } from "../api";
import { scopeLabel, stringsFor } from "../i18n";
import type { MarkedQuestion } from "../types";

type LoadState =
  | { status: "loading" }
  | { status: "ready"; marks: MarkedQuestion[] }
  | { status: "error" };

// Marked-questions list (issue #32): the review surface for the user-owned
// mark set (backend/api/routes/marks.py). Reachable from the dashboard's
// "Marked questions (N)" entry point. Unmarking here (not just from the
// practice screen) matters because auto-mark can populate this list with
// questions the user may not see again soon under SRS - marking never
// affects question selection.
export function MarkedScreen({
  initData,
  uiLang,
  onExit,
}: {
  initData: string;
  uiLang: string | null;
  onExit: () => void;
}) {
  const strings = stringsFor(uiLang);
  const [state, setState] = useState<LoadState>({ status: "loading" });

  useEffect(() => {
    fetchMarks(initData)
      .then((data) => setState({ status: "ready", marks: data.marks }))
      .catch(() => setState({ status: "error" }));
  }, [initData]);

  function handleUnmark(questionId: number) {
    unmarkQuestion(initData, questionId)
      .then(() => {
        setState((prev) =>
          prev.status === "ready"
            ? { status: "ready", marks: prev.marks.filter((m) => m.question_id !== questionId) }
            : prev,
        );
      })
      .catch(() => {});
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

  return (
    <div className="marked-screen">
      <button className="btn btn--text" onClick={onExit}>
        {strings.backToDashboardButton}
      </button>
      <p className="section-title">{strings.markedTitle}</p>

      {state.marks.length === 0 ? (
        <p className="notice__body">{strings.markedEmpty}</p>
      ) : (
        <ul className="marked-screen__list">
          {state.marks.map((mark) => (
            <li className="marked-screen__item" key={mark.question_id}>
              <span className="marked-screen__text">
                {scopeLabel(mark.scope, strings)} #{mark.catalog_number} — {mark.text_de}
              </span>
              <button
                className="btn btn--text"
                onClick={() => handleUnmark(mark.question_id)}
                data-testid={`unmark-${mark.question_id}`}
              >
                {strings.unmarkButton}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
