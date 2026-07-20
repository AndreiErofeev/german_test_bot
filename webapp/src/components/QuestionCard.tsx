import type { QuestionPayload } from "../types";

// The German stem, an optional image, and - only when the payload carries
// one (practice with translations enabled; exam never does, issue #11 part
// A) - the translated stem, rendered inline directly beneath the German text
// (issue #31 - no more collapsible `<details>`, always-on within the
// existing show_translations opt-in). The translation's *options* are no
// longer rendered here - OptionList renders each one paired to its own
// German option button.
export function QuestionCard({ question }: { question: QuestionPayload }) {
  return (
    <div className="question-card">
      {question.image_url && (
        <img className="question-card__image" src={question.image_url} alt={question.text_de} />
      )}
      <p className="question-card__text">{question.text_de}</p>
      {question.translation && (
        <p className="question-card__translation-text">{question.translation.text}</p>
      )}
    </div>
  );
}
