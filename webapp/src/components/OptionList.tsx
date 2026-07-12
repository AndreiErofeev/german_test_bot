import type { QuestionOption } from "../types";

// Renders answer options as buttons in exactly the order the server sent
// them (`options` already carries the per-presentation shuffle, issue #15) -
// never reorder client-side. Shared by PracticeScreen (which passes `reveal`
// after answering) and ExamScreen (which never reveals - `reveal` stays
// null/undefined and exam just advances to the next question).
export function OptionList({
  options,
  disabled,
  onSelect,
  reveal,
}: {
  options: QuestionOption[];
  disabled: boolean;
  onSelect: (index: number) => void;
  reveal?: { correctIndex: number; chosenIndex: number | null } | null;
}) {
  return (
    <div className="option-list" role="group">
      {options.map((option) => {
        let marker = "";
        let markerClass = "";
        if (reveal) {
          if (option.index === reveal.correctIndex) {
            marker = "✅";
            markerClass = "option-button--correct";
          } else if (option.index === reveal.chosenIndex) {
            marker = "❌";
            markerClass = "option-button--incorrect";
          }
        }
        return (
          <button
            key={option.index}
            type="button"
            className={`option-button ${markerClass}`.trim()}
            disabled={disabled}
            onClick={() => onSelect(option.index)}
          >
            <span className="option-button__text">{option.text}</span>
            {marker && <span className="option-button__marker">{marker}</span>}
          </button>
        );
      })}
    </div>
  );
}
