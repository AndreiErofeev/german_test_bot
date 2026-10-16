import { memo } from "react";
import type { QuestionStatus } from "../types";

export interface QuestionRowProps {
  index: number;
  label: string; // "General #43"
  preview: string;
  status: QuestionStatus;
  statusLabel: string;
  onOpen: (index: number) => void;
}

// One question in a list: scope and number, two lines of German, the status
// dot, a chevron. Memoised on primitives, so typing in the search field does
// not render the rows again. Reused by every list that shows question status.
export const QuestionRow = memo(function QuestionRow({
  index,
  label,
  preview,
  status,
  statusLabel,
  onOpen,
}: QuestionRowProps) {
  return (
    <li>
      <button
        className="question-row"
        aria-label={`${label}. ${preview}. ${statusLabel}`}
        onClick={() => onOpen(index)}
        data-testid={`question-row-${index}`}
      >
        <span className="question-row__text">
          <span className="question-row__label">{label}</span>
          <span className="question-row__preview">{preview}</span>
        </span>
        <svg className="question-row__chevron" viewBox="0 0 20 20" aria-hidden="true">
          <path d="m7.5 4.5 5.5 5.5-5.5 5.5" />
        </svg>
        <span className={`status-dot status-dot--${status}`} aria-hidden="true" />
      </button>
    </li>
  );
});
