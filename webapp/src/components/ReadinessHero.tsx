import type { Strings } from "../i18n";

export function ReadinessHero({ readiness, strings }: { readiness: number; strings: Strings }) {
  const percent = Math.round(readiness * 100);

  return (
    <div className="readiness-hero">
      <div className="readiness-hero__value">{percent}%</div>
      <div className="readiness-hero__label">{strings.readinessLabel}</div>
      <div className="readiness-hero__subtitle">{strings.readinessSubtitle}</div>
    </div>
  );
}
