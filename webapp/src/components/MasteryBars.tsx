import type { Strings } from "../i18n";
import type { MasteryEntry } from "../types";

// Ticket #28: the bar shows the same metric as the label (questions seen
// out of the pool), not accuracy.
export function MasteryBars({
  mastery,
  strings,
}: {
  mastery: MasteryEntry[];
  strings: Strings;
}) {
  return (
    <section className="mastery">
      <h2 className="section-title">{strings.masteryTitle}</h2>
      {mastery.map((entry) => (
        <div className="mastery__row" key={entry.topic ?? "__overall__"}>
          <div className="mastery__row-header">
            <span>{entry.topic ?? strings.masteryOverall}</span>
            <span className="mastery__row-count">
              {entry.attempted}/{entry.total}
            </span>
          </div>
          <div className="mastery__bar-track">
            <div
              className="mastery__bar-fill"
              style={{ width: `${Math.round((entry.attempted / entry.total) * 100)}%` }}
            />
          </div>
        </div>
      ))}
    </section>
  );
}
