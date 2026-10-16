import { useCallback, useEffect, useState } from "react";
import { fetchDueQuestions } from "../api";
import { scopeLabel, stringsFor } from "../i18n";
import type { DueQuestion } from "../types";
import { QuestionRow } from "./QuestionRow";

type LoadState =
  | { status: "loading" }
  | { status: "ready"; questions: DueQuestion[] }
  | { status: "error" };

// Reviews-due queue: the questions whose SRS review is due now, a button to
// practise only those, and an empty state that points at normal practice.
export function DueScreen({
  initData,
  uiLang,
  onReview,
  onPractice,
}: {
  initData: string;
  uiLang: string | null;
  onReview: () => void;
  onPractice: () => void;
}) {
  const strings = stringsFor(uiLang);
  const [state, setState] = useState<LoadState>({ status: "loading" });

  const load = useCallback(() => {
    setState({ status: "loading" });
    fetchDueQuestions(initData)
      .then((data) => setState({ status: "ready", questions: data.questions }))
      .catch(() => setState({ status: "error" }));
  }, [initData]);

  useEffect(() => {
    load();
  }, [load]);

  if (state.status === "loading") {
    return <div className="notice">{strings.loading}</div>;
  }

  if (state.status === "error") {
    return (
      <div className="notice">
        <p className="notice__title">{strings.dueErrorTitle}</p>
        <button className="btn btn--primary" onClick={load}>
          {strings.retryButton}
        </button>
      </div>
    );
  }

  const count = state.questions.length;
  if (count === 0) {
    return (
      <div className="due-screen due-screen--empty" data-testid="due-empty">
        <h1 className="due-screen__title">{strings.dueTitle}</h1>
        <div className="notice">
          <p className="notice__title">{strings.dueEmptyTitle}</p>
          <p className="notice__body">{strings.dueEmptyBody}</p>
        </div>
        <button className="btn btn--primary due-screen__action" onClick={onPractice}>
          {strings.practiceButton}
        </button>
      </div>
    );
  }

  const subtitle = (count === 1 ? strings.dueSubtitleOne : strings.dueSubtitle).replace(
    "{count}",
    String(count),
  );
  return (
    <div className="due-screen" data-testid="due-screen">
      <header>
        <h1 className="due-screen__title">{strings.dueTitle}</h1>
        <p className="due-screen__subtitle">{subtitle}</p>
      </header>
      <ul className="due-screen__list">
        {state.questions.map((q) => (
          <QuestionRow
            key={q.question_id}
            label={`${scopeLabel(q.scope, strings)} #${q.catalog_number}`}
            text={q.text_de}
          />
        ))}
      </ul>
      <p className="due-screen__note">{strings.dueNote}</p>
      <button className="btn btn--primary due-screen__action" onClick={onReview}>
        {strings.dueReviewButton.replace("{count}", String(count))}
      </button>
    </div>
  );
}
