import type { QuestionOption } from "../types";

// Renders answer options as buttons in exactly the order the server sent
// them (`options` already carries the per-presentation shuffle, issue #15) -
// never reorder client-side. Shared by PracticeScreen (which passes `reveal`
// after answering) and ExamScreen (which never reveals - `reveal` stays
// null/undefined; exam passes `selectedIndex` to mark the saved answer).
//
// `translations` (issue #31), when supplied, renders as a second, secondary
// line under each option's German text - the incumbent's inline treatment,
// replacing the old collapsible translated-options list. Paired to `options`
// by `.index` (a lookup, not array position): the two arrays are built from
// the same permutation server-side today, but the button-to-translation
// pairing is asserted here rather than assumed from array order.
export function OptionList({
  options,
  translations,
  disabled,
  onSelect,
  reveal,
  selectedIndex,
}: {
  options: QuestionOption[];
  translations?: QuestionOption[] | null;
  disabled: boolean;
  onSelect: (index: number) => void;
  reveal?: { correctIndex: number; chosenIndex: number | null } | null;
  // Exam only: the saved answer (null = none). Marks the selection, never correctness.
  selectedIndex?: number | null;
}) {
  const translationByIndex = new Map(translations?.map((t) => [t.index, t.text]));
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
        // A translation equal to the German (years, numbers) is noise (QA #18).
        const translated = translationByIndex.get(option.index);
        const translationText = translated !== option.text ? translated : undefined;
        const selectable = selectedIndex !== undefined;
        if (selectable && option.index === selectedIndex) markerClass = "option-button--selected";
        return (
          <button
            key={option.index}
            type="button"
            className={`option-button ${markerClass}`.trim()}
            aria-pressed={selectable ? option.index === selectedIndex : undefined}
            disabled={disabled}
            onClick={() => onSelect(option.index)}
          >
            <span className="option-button__content">
              <span className="option-button__text">{option.text}</span>
              {translationText && <span className="option-button__translation">{translationText}</span>}
            </span>
            {marker && <span className="option-button__marker">{marker}</span>}
          </button>
        );
      })}
    </div>
  );
}
