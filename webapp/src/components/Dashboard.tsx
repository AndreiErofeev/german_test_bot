import { stringsFor } from "../i18n";
import type { DashboardResponse } from "../types";
import { AdBanner } from "./AdBanner";
import { MasteryBars } from "./MasteryBars";
import { ReadinessHero } from "./ReadinessHero";
import { StatRow } from "./StatRow";
import { WeakestQuestions } from "./WeakestQuestions";

export function Dashboard({
  data,
  onStartPractice,
  onStartExam,
  onOpenFeedback,
  onOpenSettings,
  onOpenMarked,
  onOpenBrowse,
}: {
  data: DashboardResponse;
  onStartPractice: () => void;
  onStartExam: () => void;
  onOpenFeedback: () => void;
  onOpenSettings: () => void;
  onOpenMarked: () => void;
  onOpenBrowse: () => void;
}) {
  const strings = stringsFor(data.ui_lang);

  return (
    <div className="dashboard">
      <div className="dashboard__actions">
        <button className="btn btn--primary" onClick={onStartPractice}>
          {strings.practiceButton}
        </button>
        <button className="btn btn--primary" onClick={onStartExam}>
          {strings.examButton}
        </button>
      </div>
      <button className="btn" onClick={onOpenBrowse} data-testid="browse-link">
        {strings.browseButton} ({data.pool_size})
      </button>
      {data.bundesland === null && (
        <button
          className="btn btn--text"
          onClick={onOpenSettings}
          data-testid="bundesland-nudge"
        >
          {strings.bundeslandNudge}
        </button>
      )}
      <ReadinessHero readiness={data.readiness} hasAttempts={data.has_attempts} strings={strings} />
      <StatRow streakDays={data.streak_days} dueCount={data.due_count} strings={strings} />
      <MasteryBars mastery={data.mastery} strings={strings} />
      <WeakestQuestions questions={data.weakest_questions} strings={strings} />
      <AdBanner adsEnabled={data.ads_enabled} />
      <button className="btn btn--text" onClick={onOpenMarked} data-testid="marked-link">
        {strings.markedLinkLabel} ({data.marked_count})
      </button>
      <button className="btn btn--text" onClick={onOpenSettings} data-testid="settings-link">
        {strings.settingsLinkLabel}
      </button>
      <button className="btn btn--text" onClick={onOpenFeedback} data-testid="feedback-link">
        {strings.feedbackLinkLabel}
      </button>
    </div>
  );
}
