import { stringsFor } from "../i18n";
import type { DashboardResponse } from "../types";
import { AdBanner } from "./AdBanner";
import { MasteryBars } from "./MasteryBars";
import { ReadinessHero } from "./ReadinessHero";
import { StatRow } from "./StatRow";
import { WeakestQuestions } from "./WeakestQuestions";

export function Dashboard({ data }: { data: DashboardResponse }) {
  const strings = stringsFor(data.ui_lang);

  return (
    <div className="dashboard">
      <ReadinessHero readiness={data.readiness} strings={strings} />
      <StatRow streakDays={data.streak_days} dueCount={data.due_count} strings={strings} />
      <MasteryBars mastery={data.mastery} strings={strings} />
      <WeakestQuestions questions={data.weakest_questions} strings={strings} />
      <AdBanner adsEnabled={data.ads_enabled} />
    </div>
  );
}
