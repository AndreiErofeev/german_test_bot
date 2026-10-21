import type { Strings } from "../i18n";

// Exam header: "Exam simulation · N answered · Question k / 33 · mm:ss",
// plus a bar filled by the answered share. `index` is the 0-based question
// on screen; the countdown is display only.
export function ExamProgress({
  index,
  answered,
  total,
  timeLeft,
  strings,
}: {
  index: number;
  answered: number;
  total: number;
  timeLeft: string;
  strings: Strings;
}) {
  const percent = total > 0 ? Math.round((answered / total) * 100) : 0;

  return (
    <div className="exam-progress">
      <div className="exam-progress__row exam-progress__row--title">
        <span className="exam-progress__title">{strings.examFramingTitle}</span>
        <span className="exam-progress__time" title={strings.examTimeLeftLabel}>
          {timeLeft}
        </span>
      </div>
      <div className="exam-progress__row">
        <span>
          {strings.examQuestionLabel} {index + 1} / {total}
        </span>
        <span>{strings.examAnsweredFormat.replace("{count}", String(answered))}</span>
      </div>
      <div className="exam-progress__bar-track">
        <div className="exam-progress__bar-fill" style={{ width: `${percent}%` }} />
      </div>
    </div>
  );
}
