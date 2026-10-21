import type { Strings } from "../i18n";
import type { ExamActiveState } from "../types";

// Review screen after question 33: every question in exam order with a
// preview of its German text and whether it has an answer (never whether
// the answer is correct), and Submit. A tap on a row opens that question.
export function ExamOverview({
  data,
  strings,
  submitDisabled,
  onSubmit,
  onOpen,
}: {
  data: ExamActiveState;
  strings: Strings;
  submitDisabled: boolean;
  onSubmit: () => void;
  onOpen: (index: number) => void;
}) {
  return (
    <div className="exam-overview" data-testid="exam-overview">
      <ol className="exam-overview__list">
        {data.questions.map((question, i) => {
          const answered = data.answers[String(i)] !== undefined;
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
                <span
                  className={`exam-overview__status exam-overview__status--${answered ? "answered" : "unanswered"}`}
                >
                  {answered ? strings.examOverviewAnswered : strings.examOverviewUnanswered}
                </span>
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
