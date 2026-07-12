import type { Strings } from "../i18n";

export function ReadinessHero({
  readiness,
  hasAttempts,
  strings,
}: {
  readiness: number;
  hasAttempts: boolean;
  strings: Strings;
}) {
  // Cold-start empty state (issue #20, UX review F7): a brand-new user with
  // zero attempts sees an encouraging nudge instead of a demoralizing "0%".
  if (!hasAttempts) {
    return (
      <div className="readiness-hero" data-testid="readiness-empty">
        <div className="readiness-hero__value">🔒</div>
        <div className="readiness-hero__label">{strings.readinessEmptyTitle}</div>
        <div className="readiness-hero__subtitle">{strings.readinessEmptyBody}</div>
      </div>
    );
  }

  const percent = Math.round(readiness * 100);

  return (
    <div className="readiness-hero">
      <div className="readiness-hero__value">{percent}%</div>
      <div className="readiness-hero__label">{strings.readinessLabel}</div>
      <div className="readiness-hero__subtitle">{strings.readinessSubtitle}</div>
    </div>
  );
}
