import { memo } from "react";
import type { Strings } from "../i18n";
import { ProgressCircles, circlesLabel } from "./ProgressCircles";

export interface QuestionRowProps {
  index: number;
  label: string; // "General #43"
  preview: string;
  streak: number;
  lastWrong: boolean;
  strings: Strings;
  onOpen: (index: number) => void;
}

// One question in a list: scope and number, two lines of German, the
// progress circles, a chevron. Memoised on primitives, so typing in the search
// field does not render the rows again. Reused by every list that shows
// question progress.
export const QuestionRow = memo(function QuestionRow({
  index,
  label,
  preview,
  streak,
  lastWrong,
  strings,
  onOpen,
}: QuestionRowProps) {
  return (
    <li>
      <button
        className="question-row"
        aria-label={`${label}. ${preview}. ${circlesLabel(streak, lastWrong, strings)}`}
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
        <ProgressCircles streak={streak} lastWrong={lastWrong} strings={strings} />
      </button>
    </li>
  );
});
