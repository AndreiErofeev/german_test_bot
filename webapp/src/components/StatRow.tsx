import type { Strings } from "../i18n";

export function StatRow({
  streakDays,
  dueCount,
  strings,
}: {
  streakDays: number;
  dueCount: number;
  strings: Strings;
}) {
  return (
    <div className="stat-row">
      <div className="stat-row__item">
        <div className="stat-row__value">
          {streakDays} <span className="stat-row__unit">{strings.streakUnit}</span>
        </div>
        <div className="stat-row__label">{strings.streakLabel}</div>
      </div>
      <div className="stat-row__item">
        <div className="stat-row__value">{dueCount}</div>
        <div className="stat-row__label">{strings.dueLabel}</div>
      </div>
    </div>
  );
}
