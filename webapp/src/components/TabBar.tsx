import type { ReactNode } from "react";
import type { Strings } from "../i18n";

export type Tab = "home" | "questions" | "saved" | "settings";

const ICONS: Record<Tab, ReactNode> = {
  home: <path d="M3 11 12 4l9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z" />,
  questions: (
    <path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3zM5 17a3 3 0 0 1 3-3h11" />
  ),
  saved: <path d="M7 3h10a1 1 0 0 1 1 1v17l-6-4-6 4V4a1 1 0 0 1 1-1z" />,
  settings: (
    <>
      <circle cx="12" cy="12" r="3" />
      <path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9 7 7M17 17l2.1 2.1M4.9 19.1 7 17M17 7l2.1-2.1" />
    </>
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
          <svg viewBox="0 0 24 24" aria-hidden="true">
            {ICONS[tab]}
          </svg>
          <span>{label}</span>
        </button>
      ))}
    </nav>
  );
}
