import { useEffect, useState } from "react";
import { fetchExamReview } from "../api";
import { stringsFor } from "../i18n";
import type { ExamReviewItem } from "../types";
import { OptionList } from "./OptionList";
import { QuestionCard } from "./QuestionCard";

type ReviewState =
  | { status: "loading" }
  | { status: "ready"; items: ExamReviewItem[] }
  | { status: "error" };

// Step-through-mistakes flow (issue #22), reached from the exam result
// screen (both the finish path and the timeout `last_result` path share the
// same result rendering in ExamScreen, so wiring the entry button once there
// covers both). Fetches the full missed-question list for the user's most
// recent finished exam up front - unlike the bot's paginated messages, the
// Mini App just steps an index through the already-fetched array. Exiting
// (at any point, or after the last card) always returns straight to the
// dashboard, matching the exam screen's own exit affordance.
export function ExamReview({
  initData,
  uiLang,
}: {
  initData: string;
  uiLang: string | null;
}) {
  const strings = stringsFor(uiLang);
  const [state, setState] = useState<ReviewState>({ status: "loading" });
  const [index, setIndex] = useState(0);

  useEffect(() => {
    fetchExamReview(initData)
      .then((response) => setState({ status: "ready", items: response.items }))
      .catch(() => setState({ status: "error" }));
  }, [initData]);

  if (state.status === "loading") {
    return <div className="notice">{strings.loading}</div>;
  }

  if (state.status === "error") {
    return (
      <div className="notice">
        <p className="notice__title">{strings.genericErrorTitle}</p>
        <p className="notice__body">{strings.genericErrorBody}</p>
      </div>
    );
  }

  const { items } = state;
  const item = items[index];

  // GET /exam/review returns the most recent finished exam, which can
  // differ from the result screen the user is looking at (e.g. a newer
  // perfect-score exam finished via the bot in the meantime) - `items` can
  // come back empty. Mirrors the bot's own page-index guard for the same
  // endpoint (backend/bot/handlers/exam.py).
  if (!item) {
    return (
      <div className="notice">
        <p className="notice__title">{strings.genericErrorTitle}</p>
        <p className="notice__body">{strings.genericErrorBody}</p>
      </div>
    );
  }

  const isLast = index + 1 >= items.length;

  return (
    <div className="exam-review" data-testid="exam-review">
      <p className="exam-review__progress">
        {index + 1}/{items.length}
      </p>
      <QuestionCard question={item.question} />
      <OptionList
        options={item.question.options}
        disabled={true}
        onSelect={() => {}}
        reveal={{ correctIndex: item.correct_index, chosenIndex: item.chosen_index }}
      />
      {item.explanation && (
        <div className="explanation" data-testid="explanation">
          <p>💡 {item.explanation.why}</p>
          <p>🧠 {item.explanation.hint}</p>
        </div>
      )}
      {!isLast && (
        <button className="btn btn--primary" onClick={() => setIndex(index + 1)}>
          {strings.nextButton}
        </button>
      )}
    </div>
  );
}
