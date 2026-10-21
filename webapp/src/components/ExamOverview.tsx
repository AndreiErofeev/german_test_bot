import type { Strings } from "../i18n";
import type { ExamActiveState } from "../types";

// Review screen after question 33: every question in exam order with a
// preview of its German text and whether it has an answer (never whether
// the answer is correct; "Not saved" when its save failed), and Submit.
// A tap on a row opens that question.
export function ExamOverview({
  data,
  notSavedIndex,
  strings,
  submitDisabled,
  onSubmit,
  onOpen,
}: {
  data: ExamActiveState;
  notSavedIndex: number | null;
  strings: Strings;
  submitDisabled: boolean;
  onSubmit: () => void;
  onOpen: (index: number) => void;
}) {
  return (
    <div className="exam-overview" data-testid="exam-overview">
      <ol className="exam-overview__list">
        {data.questions.map((question, i) => {
          const status =
            i === notSavedIndex ? "not-saved" : data.answers[String(i)] !== undefined ? "answered" : "unanswered";
          const label = {
            "not-saved": strings.examOverviewNotSaved,
            answered: strings.examOverviewAnswered,
            unanswered: strings.examOverviewUnanswered,
          }[status];
          return (
            <li key={question.question_id}>
              <button
                type="button"
                className="exam-overview__row"
                data-testid="exam-overview-row"
                onClick={() => onOpen(i)}
              >
                <span className="exam-overview__number">{i + 1}</span>
                <span className="exam-overview__text">{question.text_de}</span>
                <span className={`exam-overview__status exam-overview__status--${status}`}>{label}</span>
              </button>
            </li>
          );
        })}
      </ol>
      <div className="exam-nav">
        <button className="btn btn--primary" onClick={onSubmit} disabled={submitDisabled}>
          {strings.examSubmitButton}
        </button>
      </div>
    </div>
  );
}
