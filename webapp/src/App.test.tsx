import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { fetchDashboard, fetchSettings, patchSettings } from "./api";
import { BG_COLORS } from "./bgColor";
import type { DashboardResponse, SettingsResponse } from "./types";

vi.mock("./api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./api")>();
  return { ...actual, fetchDashboard: vi.fn(), fetchSettings: vi.fn(), patchSettings: vi.fn() };
});

const dashboard: DashboardResponse = {
  ui_lang: "en",
  readiness: 0.5,
  streak_days: 1,
  due_count: 0,
  pool_size: 10,
  mastery: [],
  weakest_questions: [],
  ads_enabled: false,
  has_attempts: true,
  bundesland: "BY",
  marked_count: 0,
};

const settings: SettingsResponse = {
  ui_lang: "en",
  translation_lang: "none",
  show_translations: true,
  bundesland: "BY",
  reminder_time: null,
  reminder_hour_choices: [7],
  auto_mark_wrong: true,
  auto_unmark_correct: true,
  bg_color: null,
};

const appBg = () => document.documentElement.style.getPropertyValue("--app-bg");

describe("App outside Telegram", () => {
  afterEach(() => {
    delete (window as { Telegram?: unknown }).Telegram;
  });

  it("shows the open-in-Telegram notice instead of crashing when initData is absent", () => {
    // jsdom never executes the external telegram-web-app.js script tag, so
    // window.Telegram is undefined here by default - this is the real
    // "standalone browser" case, not a mock standing in for it.
    render(<App />);

    expect(screen.getByTestId("open-in-telegram-notice")).toBeInTheDocument();
  });
});

describe("App background colour", () => {
  const mint = BG_COLORS.find((c) => c.key === "mint")!;

  beforeEach(() => {
    window.Telegram = {
      WebApp: {
        initData: "init",
        themeParams: {},
        colorScheme: "light",
        ready: () => {},
        expand: () => {},
      },
    };
    vi.mocked(fetchDashboard).mockResolvedValue(dashboard);
  });

  afterEach(() => {
    delete (window as { Telegram?: unknown }).Telegram;
    document.documentElement.style.removeProperty("--app-bg");
    vi.mocked(fetchSettings).mockReset();
    vi.mocked(patchSettings).mockReset();
  });

  it("applies the saved colour on load, before any settings screen is opened", async () => {
    vi.mocked(fetchSettings).mockResolvedValue({ ...settings, bg_color: "mint" });

    render(<App />);

    await waitFor(() => expect(appBg()).toBe(mint.light));
  });

  it("leaves the Telegram background alone for the Default colour", async () => {
    vi.mocked(fetchSettings).mockResolvedValue(settings);

    render(<App />);

    await screen.findByText("Settings");
    expect(appBg()).toBe("");
  });

  it("applies a newly picked colour at once without a reload", async () => {
    vi.mocked(fetchSettings).mockResolvedValue(settings);
    vi.mocked(patchSettings).mockResolvedValue({ ...settings, bg_color: "mint" });

    render(<App />);
    fireEvent.click(await screen.findByText("Settings"));
    fireEvent.click(await screen.findByRole("radio", { name: "Mint" }));

    await waitFor(() => expect(appBg()).toBe(mint.light));
  });
});
