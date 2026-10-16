import type { ReactNode } from "react";
import type { Strings } from "../i18n";

export type Tab = "home" | "questions" | "saved" | "settings";

const ICONS: Record<Tab, ReactNode> = {
  home: <path d="M2.5 8.33 10 2.5l7.5 5.83v8.34h-5v-5h-5v5h-5z" />,
  questions: <path d="m10 18.33 1.67-1.67h5.83V3.33h-5.83L10 5 8.33 3.33H2.5v13.33h5.83zM10 5v13.33" />,
  saved: <path d="M5 2.5h10v15.83L10 15l-5 3.33z" />,
  settings: (
    <path d="M7.5 2.5h5l.83 2.5 2.5.83L17.5 10l-1.67 4.17-2.5.83-.83 2.5h-5L6.67 15l-2.5-.83L2.5 10l1.67-4.17L6.67 5zM12.5 10a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0z" />
  ),
};

export function TabBar({
  active,
  savedCount,
  strings,
  onSelect,
}: {
  active: Tab;
  savedCount: number;
  strings: Strings;
  onSelect: (tab: Tab) => void;
}) {
  const tabs: { tab: Tab; label: string }[] = [
    { tab: "home", label: strings.tabHome },
    { tab: "questions", label: strings.tabQuestions },
    { tab: "saved", label: savedCount > 0 ? `${strings.tabSaved} · ${savedCount}` : strings.tabSaved },
    { tab: "settings", label: strings.tabSettings },
  ];

  return (
    <nav className="tab-bar" aria-label={strings.tabBarLabel}>
      {tabs.map(({ tab, label }) => (
        <button
          key={tab}
          className={`tab-bar__tab${tab === active ? " tab-bar__tab--active" : ""}`}
          aria-current={tab === active ? "page" : undefined}
          onClick={() => onSelect(tab)}
          data-testid={`tab-${tab}`}
        >
          <svg viewBox="0 0 20 20" aria-hidden="true">
            {ICONS[tab]}
          </svg>
          <span>{label}</span>
        </button>
      ))}
    </nav>
  );
}
