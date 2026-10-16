import { stringsFor } from "../i18n";
import type { DashboardResponse } from "../types";
import { AdBanner } from "./AdBanner";

const SEGMENTS = 31;
const DIAL_RADIUS = 50;
const DIAL_LENGTH = 2 * Math.PI * DIAL_RADIUS;

function ReadinessDial({ percent, label }: { percent: number; label: string }) {
  return (
    <div className="home__dial" data-testid="home-readiness">
      <svg viewBox="0 0 120 120" aria-hidden="true">
        <circle className="home__dial-track" cx="60" cy="60" r={DIAL_RADIUS} />
        {percent > 0 && (
          <circle
            className="home__dial-arc"
            cx="60"
            cy="60"
            r={DIAL_RADIUS}
            strokeDasharray={`${(DIAL_LENGTH * percent) / 100} ${DIAL_LENGTH}`}
            transform="rotate(-90 60 60)"
          />
        )}
      </svg>
      <div className="home__dial-text">
        <span className="home__circle-value">{percent}%</span>
        <span className="home__circle-label">{label}</span>
      </div>
    </div>
  );
}

export function Home({
  data,
  onStartPractice,
  onStartExam,
  onOpenSettings,
}: {
  data: DashboardResponse;
  onStartPractice: () => void;
  onStartExam: () => void;
  onOpenSettings: () => void;
}) {
  const strings = stringsFor(data.ui_lang);
  const percent = data.has_attempts ? Math.round(data.readiness * 100) : 0;
  const total = data.pool_size;
  const explored = Math.min(data.explored_count, total);
  const exploredPercent = total ? Math.round((explored / total) * 100) : 0;
  const filled = explored > 0 ? Math.max(1, Math.round((explored / total) * SEGMENTS)) : 0;
  const dueTitle = (data.due_count === 1 ? strings.homeReviewDueOneTitle : strings.homeReviewDueTitle).replace(
    "{count}",
    String(data.due_count),
  );

  return (
    <div className="home" data-testid="home">
      <header>
        <p className="home__eyebrow">{strings.homeEyebrow}</p>
        <h1 className="home__title">{strings.homeTitle}</h1>
      </header>

      <div className="home__circles">
        <ReadinessDial percent={percent} label={strings.readinessLabel} />
        <div className="home__circle home__circle--tint" data-testid="home-streak">
          <span className="home__circle-value">{data.streak_days}</span>
          <span className="home__circle-label">{strings.homeStreakLabel}</span>
        </div>
        <div className="home__circle home__circle--accent" data-testid="home-due">
          <span className="home__circle-value">{data.due_count}</span>
          <span className="home__circle-label">{strings.homeDueLabel}</span>
        </div>
      </div>

      <section className="home__explored" data-testid="home-explored">
        <div className="home__explored-head">
          <span className="home__explored-title">{strings.homeExploredTitle}</span>
          <span className="home__explored-count">
            {explored} / {total}
          </span>
        </div>
        <div
          className="home__segments"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={total}
          aria-valuenow={explored}
          aria-label={strings.homeExploredTitle}
        >
          {Array.from({ length: SEGMENTS }, (_, i) => (
            <span key={i} className={`home__segment${i < filled ? " home__segment--on" : ""}`} />
          ))}
        </div>
        <p className="home__explored-note">
          {(total - explored === 1 ? strings.homeExploredProgressOne : strings.homeExploredProgress)
            .replace("{percent}", String(exploredPercent))
            .replace("{remaining}", String(total - explored))}
        </p>
      </section>

      {data.due_count > 0 && (
        <button className="home__review" onClick={onStartPractice} data-testid="home-review">
          <span className="home__review-body">
            <svg className="home__review-icon" viewBox="0 0 24 24" aria-hidden="true">
              <path d="M4 12a8 8 0 0 1 13.7-5.6L20 8.7M20 4v4.7h-4.7M20 12a8 8 0 0 1-13.7 5.6L4 15.3M4 20v-4.7h4.7" />
            </svg>
            <span className="home__review-text">
              <span className="home__review-title">{dueTitle}</span>
              <span className="home__review-sub">{strings.homeReviewDueSubtitle}</span>
            </span>
            <svg className="home__review-chevron" viewBox="0 0 16 16" aria-hidden="true">
              <path d="m6 3 5 5-5 5" />
            </svg>
          </span>
        </button>
      )}

      {data.bundesland === null && (
        <button className="btn btn--text" onClick={onOpenSettings} data-testid="bundesland-nudge">
          {strings.bundeslandNudge}
        </button>
      )}

      <div className="home__actions">
        <button className="btn btn--primary" onClick={onStartPractice}>
          {strings.practiceButton}
        </button>
        <button className="btn btn--exam" onClick={onStartExam}>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M7 3h8l4 4v14H7zM15 3v4h4M10 12h6M10 16h6" />
          </svg>
          {strings.examButton}
        </button>
      </div>
      <AdBanner adsEnabled={data.ads_enabled} />
    </div>
  );
}
