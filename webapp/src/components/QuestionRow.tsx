import { memo } from "react";
import type { Strings } from "../i18n";
import { ProgressCircles, circlesLabel } from "./ProgressCircles";

export interface QuestionRowProps {
  index: number;
  label: string; // "General #43"
  note?: string; // after the label, e.g. "Tomorrow"
  preview: string;
  streak: number;
  lastWrong: boolean;
  strings: Strings;
  onOpen: (index: number) => void;
  // Saved list: a bookmark button replaces the chevron.
  questionId?: number;
  unsaveLabel?: string;
  onUnsave?: (questionId: number) => void;
}

// One question in a list: scope and number, two lines of German, the
// progress circles, a chevron (or a bookmark that unsaves the question).
// Memoised on primitives, so typing in the search field does not render the
// rows again. Reused by every list that shows question progress.
export const QuestionRow = memo(function QuestionRow({
  index,
  label,
  note,
  preview,
  streak,
  lastWrong,
  strings,
  onOpen,
  questionId,
  unsaveLabel,
  onUnsave,
}: QuestionRowProps) {
  return (
    <li className={onUnsave ? "question-row-item" : undefined}>
      <button
        className="question-row"
        aria-label={`${label}${note ? `, ${note}` : ""}. ${preview}. ${circlesLabel(streak, lastWrong, strings)}`}
        onClick={() => onOpen(index)}
        data-testid={`question-row-${index}`}
      >
        <span className="question-row__text">
          <span className="question-row__label">
            {label}
            {note && <span className="question-row__note">{note}</span>}
          </span>
          <span className="question-row__preview">{preview}</span>
        </span>
        {onUnsave ? (
          <span className="question-row__chevron" aria-hidden="true" />
        ) : (
          <svg className="question-row__chevron" viewBox="0 0 20 20" aria-hidden="true">
            <path d="m7.5 4.5 5.5 5.5-5.5 5.5" />
          </svg>
        )}
        <ProgressCircles streak={streak} lastWrong={lastWrong} strings={strings} />
      </button>
      {onUnsave && questionId !== undefined && (
        <button
          className="question-row__bookmark"
          aria-label={unsaveLabel}
          onClick={() => onUnsave(questionId)}
          data-testid={`unsave-${questionId}`}
        >
          <svg viewBox="0 0 20 20" aria-hidden="true">
            <path d="M5 2.5h10v15.83L10 15l-5 3.33z" />
          </svg>
        </button>
      )}
    </li>
  );
});
