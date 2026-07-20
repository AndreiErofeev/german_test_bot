import { useCallback, useEffect, useState } from "react";
import { fetchPracticeNext, submitPracticeAnswer } from "../api";
import { stringsFor } from "../i18n";
import type { ExplanationPayload, QuestionPayload } from "../types";
import { AdBanner } from "./AdBanner";
import { OptionList } from "./OptionList";
import { QuestionCard } from "./QuestionCard";

type PracticeState =
  | { status: "loading" }
  | { status: "question"; question: QuestionPayload }
  | {
      status: "revealed";
      question: QuestionPayload;
      chosenIndex: number;
      correctIndex: number;
      explanation: ExplanationPayload | null;
      showExplanation: boolean;
    }
  | { status: "done" }
  | { status: "error" };

// Practice loop (issue #11): GET next -> render -> POST answer -> reveal
// (+ optional Why?) -> Next fetches the next question, or Stop leaves the
// flow. `no_more` renders a friendly done-state with the between-sessions
// ad placeholder (design §6); `onExit` always returns to the dashboard.
export function PracticeScreen({
  initData,
  uiLang,
  adsEnabled,
  onExit,
}: {
  initData: string;
  uiLang: string | null;
  adsEnabled: boolean;
  onExit: () => void;
}) {
  const strings = stringsFor(uiLang);
  const [state, setState] = useState<PracticeState>({ status: "loading" });
  const [submitting, setSubmitting] = useState(false);

  const loadNext = useCallback(() => {
    setState({ status: "loading" });
    fetchPracticeNext(initData)
      .then((response) => {
        setState(response.no_more ? { status: "done" } : { status: "question", question: response });
      })
      .catch(() => setState({ status: "error" }));
  }, [initData]);

  useEffect(() => {
    loadNext();
  }, [loadNext]);

  function handleSelect(question: QuestionPayload, chosenIndex: number) {
    setSubmitting(true);
    submitPracticeAnswer(initData, question.question_id, chosenIndex)
      .then((response) => {
        setState({
          status: "revealed",
          question,
          chosenIndex,
          correctIndex: response.correct_index,
          explanation: response.explanation,
          showExplanation: false,
        });
      })
      .catch(() => setState({ status: "error" }))
      .finally(() => setSubmitting(false));
  }

  function handleShowExplanation() {
    setState((prev) => (prev.status === "revealed" ? { ...prev, showExplanation: true } : prev));
  }

  if (state.status === "loading") {
    return <div className="notice">{strings.loading}</div>;
  }

  if (state.status === "error") {
    return (
      <div className="notice">
        <p className="notice__title">{strings.errorTitle}</p>
        <p className="notice__body">{strings.errorBody}</p>
        <button className="btn btn--primary" onClick={onExit}>
          {strings.backToDashboardButton}
        </button>
      </div>
    );
  }

  if (state.status === "done") {
    return (
      <div className="practice-screen practice-screen--done" data-testid="practice-done">
        <p className="notice__title">{strings.practiceDoneTitle}</p>
        <p className="notice__body">{strings.practiceDoneBody}</p>
        <button className="btn btn--primary" onClick={onExit}>
          {strings.backToDashboardButton}
        </button>
        <AdBanner adsEnabled={adsEnabled} />
      </div>
    );
  }

  const { question } = state;
  const reveal =
    state.status === "revealed"
      ? { correctIndex: state.correctIndex, chosenIndex: state.chosenIndex }
      : null;

  return (
    <div className="practice-screen">
      <button className="btn btn--text" onClick={onExit}>
        {strings.stopButton}
      </button>
      <QuestionCard question={question} />
      <OptionList
        options={question.options}
        translations={question.translation?.options}
        disabled={submitting || state.status === "revealed"}
        onSelect={(index) => handleSelect(question, index)}
        reveal={reveal}
      />
      {state.status === "revealed" && (
        <div className="practice-screen__actions">
          {state.explanation && !state.showExplanation && (
            <button className="btn" onClick={handleShowExplanation}>
              {strings.whyButton}
            </button>
          )}
          {state.showExplanation && state.explanation && (
            <div className="explanation" data-testid="explanation">
              <p>💡 {state.explanation.why}</p>
              <p>🧠 {state.explanation.hint}</p>
            </div>
          )}
          <button className="btn btn--primary" onClick={loadNext}>
            {strings.nextButton}
          </button>
        </div>
      )}
    </div>
  );
}
