import { scopeLabel, type Strings } from "../i18n";
import type { WeakQuestion } from "../types";

export function WeakestQuestions({
  questions,
  strings,
}: {
  questions: WeakQuestion[];
  strings: Strings;
}) {
  return (
    <section className="weakest">
      <h2 className="section-title">{strings.weakestTitle}</h2>
      {questions.length === 0 ? (
        <p className="weakest__empty">{strings.weakestEmpty}</p>
      ) : (
        <ul className="weakest__list">
          {questions.map((q) => (
            <li className="weakest__item" key={`${q.scope}-${q.catalog_number}`}>
              <span className="weakest__number">
                {scopeLabel(q.scope, strings)} #{q.catalog_number}
              </span>
              <span className="weakest__text">{q.text_de}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
