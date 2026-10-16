import type { ReactNode } from "react";

// One question in a list: scope label above a two-line German preview.
export function QuestionRow({ label, text }: { label: string; text: ReactNode }) {
  return (
    <li className="question-row">
      <span className="question-row__label">{label}</span>
      <span className="question-row__text">{text}</span>
    </li>
  );
}
