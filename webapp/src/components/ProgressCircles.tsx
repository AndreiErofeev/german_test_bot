import type { Strings } from "../i18n";

const CIRCLES = 3;

/** Returns the spoken label of a circle group, e.g. "2 of 3 correct". */
export function circlesLabel(streak: number, lastWrong: boolean, strings: Strings): string {
  if (lastWrong) return strings.circlesLastWrong;
  if (streak >= CIRCLES) return strings.circlesLearned;
  if (streak > 0) return strings.circlesStreak.replace("{count}", String(streak));
  return strings.circlesNotStarted;
}

/**
 * Three progress circles for one question: a red first circle after a wrong
 * answer, else one green circle per streak step, the rest grey.
 *
 * @param streak practice streak, 0 to 3.
 * @param lastWrong true when the last practice answer was wrong.
 */
export function ProgressCircles({
  streak,
  lastWrong,
  strings,
}: {
  streak: number;
  lastWrong: boolean;
  strings: Strings;
}) {
  return (
    <span className="progress-circles" role="img" aria-label={circlesLabel(streak, lastWrong, strings)}>
      {Array.from({ length: CIRCLES }, (_, i) => {
        const fill =
          lastWrong && i === 0
            ? " progress-circles__circle--wrong"
            : !lastWrong && i < streak
              ? " progress-circles__circle--correct"
              : "";
        return <span key={i} className={`progress-circles__circle${fill}`} />;
      })}
    </span>
  );
}
