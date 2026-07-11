import type { Strings } from "../i18n";
import type { QuestionPayload } from "../types";

// The German stem, an optional image, and - only when the payload carries
// one (practice with translations enabled; exam never does, issue #11 part
// A) - a collapsible translation, parity with the bot's `<blockquote
// expandable>`. The translation's options are already index-aligned to the
// same display permutation as `question.options`, so rendering them in
// array order lines up with the OptionList buttons above/below.
export function QuestionCard({ question, strings }: { question: QuestionPayload; strings: Strings }) {
  return (
    <div className="question-card">
      {question.image_url && (
        <img className="question-card__image" src={question.image_url} alt={question.text_de} />
      )}
      <p className="question-card__text">{question.text_de}</p>
      {question.translation && (
        <details className="question-card__translation">
          <summary>{strings.translationToggleLabel}</summary>
          <p className="question-card__translation-text">{question.translation.text}</p>
          <ol className="question-card__translation-options">
            {question.translation.options.map((option) => (
              <li key={option.index}>{option.text}</li>
            ))}
          </ol>
        </details>
      )}
    </div>
  );
}
