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
  onOpenDue,
  onOpenFeedback,
}: {
  data: DashboardResponse;
  onStartPractice: () => void;
  onStartExam: () => void;
  onOpenSettings: () => void;
  onOpenDue: () => void;
  onOpenFeedback: () => void;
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
        <button className="home__circle home__circle--accent" onClick={onOpenDue} data-testid="home-due">
          <span className="home__circle-value">{data.due_count}</span>
          <span className="home__circle-label">{strings.homeDueLabel}</span>
        </button>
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
        <button className="home__review" onClick={onOpenDue} data-testid="home-review">
          <span className="home__review-body">
            <svg className="home__review-icon" viewBox="0 0 22 22" aria-hidden="true">
              <path d="M15.58 1.83 19.25 5.5M2.75 10.08C2.14 7.9 2.43 5.56 3.55 3.58 4.66 1.6 6.52.15 8.71-.46c2.19-.61 4.53-.32 6.5.8 1.98 1.12 3.43 2.97 4.04 5.16l-3.67 3.67M6.42 20.17 2.75 16.5m16.5-4.58c.61 2.19.32 4.53-.8 6.5a8.3 8.3 0 0 1-2.18 2.53c-.89.7-1.9 1.2-2.98 1.5-2.19.61-4.53.32-6.51-.8a8.2 8.2 0 0 1-4.03-5.16l3.67-3.67" />
            </svg>
            <span className="home__review-text">
              <span className="home__review-title">{dueTitle}</span>
              <span className="home__review-sub">{strings.homeReviewDueSubtitle}</span>
            </span>
            <svg className="home__review-chevron" viewBox="0 0 16 16" aria-hidden="true">
              <path d="m6 3.33 4.67 4.67L6 12.67" />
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
          <svg viewBox="0 0 20 20" aria-hidden="true">
            <path d="M7.5 6.67h5M7.5 10h5m-5 3.33h3.33M5 2.5h10v15H5z" />
          </svg>
          {strings.examButton}
        </button>
      </div>
      <button className="btn btn--text" onClick={onOpenFeedback} data-testid="home-feedback-link">
        {strings.feedbackLinkLabel}
      </button>
      <AdBanner ad={data.ads?.home_banner} uiLang={data.ui_lang} />
    </div>
  );
}
