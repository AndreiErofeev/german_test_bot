import type { Strings } from "../i18n";

// "Frage X/33"-style progress line + bar (bot parity, backend/bot/handlers/
// exam.py's `_send_exam_question`), plus the display-only countdown.
// `current` is the 0-based index of the question being shown, i.e. the
// number of questions already answered.
export function ExamProgress({
  current,
  total,
  timeLeft,
  strings,
}: {
  current: number;
  total: number;
  timeLeft: string;
  strings: Strings;
}) {
  const percent = total > 0 ? Math.round((current / total) * 100) : 0;

  return (
    <div className="exam-progress">
      <div className="exam-progress__row">
        <span>
          {strings.examQuestionLabel} {current + 1}/{total}
        </span>
        <span className="exam-progress__time" title={strings.examTimeLeftLabel}>
          {timeLeft}
        </span>
      </div>
      <div className="exam-progress__bar-track">
        <div className="exam-progress__bar-fill" style={{ width: `${percent}%` }} />
      </div>
    </div>
  );
}
