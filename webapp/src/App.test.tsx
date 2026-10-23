import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import {
  fetchBrowseQuestion,
  fetchDashboard,
  fetchDueQuestions,
  fetchExamState,
  fetchPracticeNext,
  fetchQuestionList,
  fetchSettings,
  patchSettings,
  unmarkQuestion,
} from "./api";
import { BG_COLORS } from "./bgColor";
import type { DashboardResponse, QuestionListResponse, SettingsResponse } from "./types";

vi.mock("./api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./api")>();
  return {
    ...actual,
    fetchBrowseQuestion: vi.fn(),
    fetchDashboard: vi.fn(),
    fetchDueQuestions: vi.fn(),
    fetchExamState: vi.fn(),
    fetchPracticeNext: vi.fn(),
    fetchQuestionList: vi.fn(),
    fetchSettings: vi.fn(),
    patchSettings: vi.fn(),
    unmarkQuestion: vi.fn(),
  };
});

const dashboard: DashboardResponse = {
  ui_lang: "en",
  readiness: 0.5,
  streak_days: 1,
  due_count: 0,
  pool_size: 10,
  mastery: [],
  weakest_questions: [],
  has_attempts: true,
  explored_count: 4,
  bundesland: "BY",
  marked_count: 0,
  bg_color: null,
};

const settings: SettingsResponse = {
  ui_lang: "en",
  translation_lang: "none",
  show_translations: true,
  bundesland: "BY",
  reminder_time: null,
  reminder_hour_choices: [7],
  auto_mark_wrong: true,
  auto_unmark_learned: true,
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

function installTelegram(extra: Record<string, unknown> = {}) {
  window.Telegram = {
    WebApp: {
      initData: "init",
      themeParams: {},
      colorScheme: "light",
      ready: () => {},
      expand: () => {},
      ...extra,
    } as never,
  };
}

const backHandlers = new Set<() => void>();
const backButton = {
  show: vi.fn(),
  hide: vi.fn(),
  onClick: vi.fn((h: () => void) => backHandlers.add(h)),
  offClick: vi.fn((h: () => void) => backHandlers.delete(h)),
};
const pressBack = () => act(() => [...backHandlers].forEach((h) => h()));

describe("App background colour", () => {
  const mint = BG_COLORS.find((c) => c.key === "mint")!;

  beforeEach(() => {
    installTelegram();
    vi.mocked(fetchDashboard).mockResolvedValue(dashboard);
  });

  afterEach(() => {
    delete (window as { Telegram?: unknown }).Telegram;
    document.documentElement.style.removeProperty("--app-bg");
    vi.mocked(fetchSettings).mockReset();
    vi.mocked(patchSettings).mockReset();
  });

  it("applies the colour from the dashboard payload on load, without a settings request", async () => {
    vi.mocked(fetchDashboard).mockResolvedValue({ ...dashboard, bg_color: "mint" });

    render(<App />);

    await waitFor(() => expect(appBg()).toBe(mint.light.bg));
    expect(fetchSettings).not.toHaveBeenCalled();
  });

  it("leaves the Telegram background alone for the Default colour", async () => {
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

    await waitFor(() => expect(appBg()).toBe(mint.light.bg));
  });

  it("repaints from the settings screen when the dashboard colour was stale", async () => {
    vi.mocked(fetchSettings).mockResolvedValue({ ...settings, bg_color: "mint" });

    render(<App />);
    fireEvent.click(await screen.findByText("Settings"));

    await waitFor(() => expect(appBg()).toBe(mint.light.bg));
  });

  it("keeps the colour and the app when the dashboard reload after leaving Settings fails", async () => {
    vi.mocked(fetchDashboard).mockResolvedValueOnce({ ...dashboard, bg_color: "mint" });
    vi.mocked(fetchSettings).mockResolvedValue({ ...settings, bg_color: "mint" });

    render(<App />);
    fireEvent.click(await screen.findByText("Settings"));
    await screen.findByRole("radiogroup", { name: "Color" });
    vi.mocked(fetchDashboard).mockRejectedValueOnce(new Error("offline"));
    fireEvent.click(screen.getByRole("button", { name: "Home" }));

    await act(async () => {});
    expect(screen.queryByText(/Fehler beim Laden/)).not.toBeInTheDocument();
    expect(appBg()).toBe(mint.light.bg);
  });

  it("ignores a late dashboard response that started before a newer pick in Settings", async () => {
    const sky = BG_COLORS.find((c) => c.key === "sky")!;
    vi.mocked(fetchSettings).mockResolvedValue(settings);
    vi.mocked(patchSettings)
      .mockResolvedValueOnce({ ...settings, bg_color: "mint" })
      .mockResolvedValueOnce({ ...settings, bg_color: "sky" });

    render(<App />);
    fireEvent.click(await screen.findByText("Settings"));
    fireEvent.click(await screen.findByRole("radio", { name: "Mint" }));
    await waitFor(() => expect(appBg()).toBe(mint.light.bg));
    let resolveDashboard: (value: DashboardResponse) => void = () => {};
    vi.mocked(fetchDashboard).mockReturnValueOnce(
      new Promise<DashboardResponse>((resolve) => {
        resolveDashboard = resolve;
      }),
    );
    fireEvent.click(screen.getByRole("button", { name: "Home" })); // reload starts, will say mint
    fireEvent.click(await screen.findByText("Settings")); // old dashboard data still shown
    fireEvent.click(await screen.findByRole("radio", { name: "Sky" }));
    await waitFor(() => expect(appBg()).toBe(sky.light.bg));

    await act(async () => resolveDashboard({ ...dashboard, bg_color: "mint" }));

    expect(appBg()).toBe(sky.light.bg);
  });

  it("re-applies the theme variables and the matching shade on Telegram themeChanged", async () => {
    let handler: () => void = () => {};
    const webApp = {
      onEvent: (_event: string, fn: () => void) => {
        handler = fn;
      },
      offEvent: () => {},
    };
    installTelegram(webApp);
    vi.mocked(fetchDashboard).mockResolvedValue({ ...dashboard, bg_color: "mint" });

    render(<App />);
    await waitFor(() => expect(appBg()).toBe(mint.light.bg));

    Object.assign(window.Telegram!.WebApp!, {
      colorScheme: "dark",
      themeParams: { text_color: "#ffffff" },
    });
    handler();

    expect(appBg()).toBe(mint.dark.bg);
    expect(document.documentElement.style.getPropertyValue("--tg-theme-text-color")).toBe("#ffffff");
  });

  it("repaints the Telegram header with the new shade on themeChanged", async () => {
    let handler: () => void = () => {};
    const setHeaderColor = vi.fn();
    installTelegram({
      onEvent: (_event: string, fn: () => void) => {
        handler = fn;
      },
      offEvent: () => {},
      isVersionAtLeast: () => true,
      setHeaderColor,
    });
    vi.mocked(fetchDashboard).mockResolvedValue({ ...dashboard, bg_color: "mint" });

    render(<App />);
    await waitFor(() => expect(setHeaderColor).toHaveBeenLastCalledWith(mint.light.bg));

    Object.assign(window.Telegram!.WebApp!, { colorScheme: "dark" });
    handler();

    expect(setHeaderColor).toHaveBeenLastCalledWith(mint.dark.bg);
  });
});

describe("App practice translate toggle and Settings", () => {
  afterEach(() => {
    delete (window as { Telegram?: unknown }).Telegram;
    vi.mocked(fetchSettings).mockReset();
    vi.mocked(patchSettings).mockReset();
  });

  it("shows in Settings the value set with the practice toggle", async () => {
    installTelegram({ BackButton: backButton, isVersionAtLeast: () => true });
    vi.mocked(fetchDashboard).mockResolvedValue(dashboard);
    let server: SettingsResponse = { ...settings, translation_lang: "ru", show_translations: true };
    vi.mocked(fetchSettings).mockImplementation(async () => server);
    vi.mocked(patchSettings).mockImplementation(async (_init, patch) => {
      server = { ...server, ...patch } as SettingsResponse;
      return server;
    });
    vi.mocked(fetchPracticeNext).mockResolvedValue({
      no_more: false,
      question_id: 1,
      catalog_number: 1,
      scope: "general",
      text_de: "Frage?",
      options: [{ index: 0, text: "A" }],
      translation: { text: "Вопрос?", options: [{ index: 0, text: "Б" }] },
      image_url: null,
      streak: 0,
      last_wrong: false,
      marked: false,
      show_translations: true,
      translation_lang: "ru",
    });

    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Practice" }));
    fireEvent.click(await screen.findByRole("switch", { name: "Translate" }));
    await waitFor(() => expect(patchSettings).toHaveBeenCalled());
    await waitFor(() => expect(screen.getByRole("switch", { name: "Translate" })).not.toBeDisabled());
    pressBack();
    fireEvent.click(await screen.findByText("Settings"));

    expect(await screen.findByLabelText("Show translation on questions")).not.toBeChecked();
  });
});

const savedList: QuestionListResponse = {
  counts: { all: 10, unseen: 6, seen: 4 },
  rows: [
    { question_id: 1, index: 1, scope: "general", catalog_number: 1, text_de: "Erste?", streak: 1, last_wrong: false, marked: true },
    { question_id: 2, index: 2, scope: "general", catalog_number: 2, text_de: "Zweite?", streak: 0, last_wrong: true, marked: true },
  ],
};

describe("App navigation", () => {
  const tab = (name: RegExp | string) =>
    within(screen.getByRole("navigation")).getByRole("button", { name });

  beforeEach(() => {
    backHandlers.clear();
    backButton.show.mockClear();
    backButton.hide.mockClear();
    installTelegram({ BackButton: backButton, isVersionAtLeast: () => true });
    vi.mocked(fetchDashboard).mockResolvedValue({ ...dashboard, marked_count: 5 });
    vi.mocked(fetchSettings).mockResolvedValue(settings);
    vi.mocked(fetchBrowseQuestion).mockReturnValue(new Promise(() => {}));
    vi.mocked(fetchQuestionList).mockReturnValue(new Promise(() => {}));
    vi.mocked(fetchPracticeNext).mockReturnValue(new Promise(() => {}));
  });

  afterEach(() => {
    delete (window as { Telegram?: unknown }).Telegram;
  });

  it("shows the tab bar on Home with the Home tab active and the saved count", async () => {
    render(<App />);

    const nav = await screen.findByRole("navigation");
    expect(nav).toBeInTheDocument();
    expect(tab("Home")).toHaveAttribute("aria-current", "page");
    expect(tab("Questions")).not.toHaveAttribute("aria-current");
    expect(tab(/Saved/)).toHaveTextContent("5");
    expect(tab("Settings")).toBeInTheDocument();
    expect(backButton.show).not.toHaveBeenCalled();
  });

  it("switches to the Questions, Saved and Settings tab roots and marks the active tab", async () => {
    const { container } = render(<App />);
    await screen.findByRole("navigation");

    fireEvent.click(tab("Questions"));
    await waitFor(() => expect(container.querySelector(".questions")).not.toBeNull());
    expect(tab("Questions")).toHaveAttribute("aria-current", "page");

    vi.mocked(fetchQuestionList).mockResolvedValue(savedList);
    fireEvent.click(tab(/Saved/));
    await waitFor(() => expect(container.querySelector(".saved-screen")).not.toBeNull());
    expect(tab(/Saved/)).toHaveAttribute("aria-current", "page");

    fireEvent.click(tab("Settings"));
    await waitFor(() => expect(container.querySelector(".settings-screen")).not.toBeNull());
    expect(tab("Settings")).toHaveAttribute("aria-current", "page");
    expect(backButton.show).not.toHaveBeenCalled();
  });

  it("opens practice without the tab bar, shows Back, and Back returns to Home", async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Practice" }));

    expect(screen.queryByRole("navigation")).not.toBeInTheDocument();
    expect(backButton.show).toHaveBeenCalled();

    pressBack();

    expect(await screen.findByRole("navigation")).toBeInTheDocument();
    expect(tab("Home")).toHaveAttribute("aria-current", "page");
    expect(backHandlers.size).toBe(0);
  });

  it("shows no ad on the Practice done screen when only the home slot is on", async () => {
    vi.mocked(fetchDashboard).mockResolvedValue({
      ...dashboard,
      ads: { home_banner: { text: "Home ad", link_url: null, image_url: null } },
    });
    vi.mocked(fetchPracticeNext).mockResolvedValue({ no_more: true });
    render(<App />);
    expect(await screen.findByText("Home ad")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Practice" }));

    await screen.findByTestId("practice-done");
    expect(screen.queryByTestId("ad-banner")).not.toBeInTheDocument();
  });

  it("shows the practice ad on the Practice done screen when only the practice slot is on", async () => {
    vi.mocked(fetchDashboard).mockResolvedValue({
      ...dashboard,
      ads: { practice_banner: { text: "Practice ad", link_url: null, image_url: null } },
    });
    vi.mocked(fetchPracticeNext).mockResolvedValue({ no_more: true });
    render(<App />);
    await screen.findByRole("button", { name: "Practice" });
    expect(screen.queryByTestId("ad-banner")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Practice" }));

    await screen.findByTestId("practice-done");
    expect(screen.getByText("Practice ad")).toBeInTheDocument();
  });

  describe("reviews due", () => {
    const dueRows = {
      questions: [
        { question_id: 1, index: 43, catalog_number: 43, scope: "general", text_de: "Erste Frage?", streak: 0, last_wrong: false, marked: false, capped_today: false },
      ],
    };

    beforeEach(() => {
      vi.mocked(fetchDashboard).mockResolvedValue({ ...dashboard, due_count: 1 });
      vi.mocked(fetchDueQuestions).mockResolvedValue(dueRows);
    });

    it("opens from the Home review row with the tab bar kept and Home active; Back returns to Home", async () => {
      render(<App />);
      fireEvent.click(await screen.findByTestId("home-review"));

      expect(await screen.findByText("Due for review")).toBeInTheDocument();
      expect(screen.getByRole("navigation")).toBeInTheDocument();
      expect(tab("Home")).toHaveAttribute("aria-current", "page");
      expect(backButton.show).toHaveBeenCalled();

      pressBack();

      expect(await screen.findByTestId("home")).toBeInTheDocument();
      expect(screen.queryByText("Due for review")).not.toBeInTheDocument();
      expect(backHandlers.size).toBe(0);
    });

    it("opens a tapped row in the browse detail; Back returns to the list with its scroll kept", async () => {
      const { container } = render(<App />);
      fireEvent.click(await screen.findByTestId("home-review"));
      fireEvent.click(await screen.findByTestId("question-row-43"));

      expect(fetchBrowseQuestion).toHaveBeenCalledWith("init", 43);
      expect(screen.queryByText("Due for review")).not.toBeInTheDocument();
      expect(screen.getByRole("navigation")).toBeInTheDocument();

      pressBack();

      expect(await screen.findByText("Due for review")).toBeInTheDocument();
      expect(screen.queryByTestId("home")).not.toBeInTheDocument();
      expect(container.querySelector(".due-screen__list")).not.toBeNull();
    });

    it("keeps the list scroll position over a detail visit", async () => {
      const { container } = render(<App />);
      fireEvent.click(await screen.findByTestId("home-review"));
      await screen.findByTestId("question-row-43");
      const list = () => container.querySelector(".due-screen__list") as HTMLElement;
      list().scrollTop = 120;
      fireEvent.scroll(list());
      fireEvent.click(screen.getByTestId("question-row-43"));

      pressBack();

      await screen.findByText("Due for review");
      expect(list().scrollTop).toBe(120);
    });

    it("opens from the due circle", async () => {
      render(<App />);
      fireEvent.click(await screen.findByTestId("home-due"));

      expect(await screen.findByText("Due for review")).toBeInTheDocument();
    });

    it("starts due-only practice; Back returns to the reviews-due screen", async () => {
      render(<App />);
      fireEvent.click(await screen.findByTestId("home-review"));
      fireEvent.click(await screen.findByRole("button", { name: "Review due questions · 1" }));

      expect(screen.queryByRole("navigation")).not.toBeInTheDocument();
      expect(fetchPracticeNext).toHaveBeenLastCalledWith("init", "due");

      pressBack();

      expect(await screen.findByText("Due for review")).toBeInTheDocument();
      expect(screen.getByRole("navigation")).toBeInTheDocument();
    });

    it("starts normal practice from the empty state", async () => {
      vi.mocked(fetchDueQuestions).mockResolvedValue({ questions: [] });
      render(<App />);
      fireEvent.click(await screen.findByTestId("home-review"));
      fireEvent.click(await screen.findByRole("button", { name: "Practice" }));

      expect(fetchPracticeNext).toHaveBeenLastCalledWith("init", "mixed");
    });

    it("leaves the screen when another tab or the Home tab is tapped", async () => {
      render(<App />);
      fireEvent.click(await screen.findByTestId("home-review"));
      await screen.findByText("Due for review");

      fireEvent.click(tab("Home"));

      expect(await screen.findByTestId("home")).toBeInTheDocument();
    });

    it("shows an in-page Back button when Telegram has none", async () => {
      installTelegram();
      render(<App />);
      fireEvent.click(await screen.findByTestId("home-review"));
      await screen.findByText("Due for review");

      fireEvent.click(screen.getByRole("button", { name: "Back" }));

      expect(await screen.findByTestId("home")).toBeInTheDocument();
    });
  });

  it("returns from Feedback to the Settings tab", async () => {
    render(<App />);
    await screen.findByRole("navigation");
    fireEvent.click(tab("Settings"));
    fireEvent.click(await screen.findByTestId("feedback-link"));
    expect(screen.queryByRole("navigation")).not.toBeInTheDocument();
    expect(backHandlers.size).toBe(1);

    pressBack();

    expect(await screen.findByRole("radiogroup", { name: "Color" })).toBeInTheDocument();
    expect(tab("Settings")).toHaveAttribute("aria-current", "page");
  });

  it("returns from Feedback opened on Home to the Home tab", async () => {
    render(<App />);
    fireEvent.click(await screen.findByTestId("home-feedback-link"));
    expect(screen.queryByRole("navigation")).not.toBeInTheDocument();
    expect(backHandlers.size).toBe(1);

    pressBack();

    expect(await screen.findByTestId("home")).toBeInTheDocument();
    expect(tab("Home")).toHaveAttribute("aria-current", "page");
  });

  it("reloads the dashboard when a flow ends so the saved count is fresh", async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Practice" }));
    vi.mocked(fetchDashboard).mockResolvedValue({ ...dashboard, marked_count: 9 });

    pressBack();

    await waitFor(() => expect(tab(/Saved/)).toHaveTextContent("9"));
  });

  it("starts the saved round from Practise all N; the done screen's Back returns to the Saved tab", async () => {
    vi.mocked(fetchQuestionList).mockResolvedValue(savedList);
    vi.mocked(fetchPracticeNext).mockResolvedValue({ no_more: true });
    render(<App />);
    await screen.findByRole("navigation");
    fireEvent.click(tab(/Saved/));

    fireEvent.click(await screen.findByRole("button", { name: "Practise all 2" }));

    await waitFor(() => expect(fetchPracticeNext).toHaveBeenCalledWith("init", "saved"));
    expect(await screen.findByTestId("practice-done")).toHaveTextContent("No saved question is left for today.");
    expect(screen.queryByRole("navigation")).not.toBeInTheDocument();

    pressBack();

    expect(await screen.findByTestId("saved")).toBeInTheDocument();
    expect(tab(/Saved/)).toHaveAttribute("aria-current", "page");
  });

  it("updates the Saved tab count when a question is unsaved", async () => {
    vi.mocked(fetchQuestionList).mockResolvedValue(savedList);
    vi.mocked(unmarkQuestion).mockResolvedValue({ marked: false });
    render(<App />);
    await screen.findByRole("navigation");
    fireEvent.click(tab(/Saved/));
    await screen.findByTestId("saved");
    await waitFor(() => expect(tab(/Saved/)).toHaveTextContent("2"));

    fireEvent.click(screen.getByTestId("unsave-1"));

    await waitFor(() => expect(tab(/Saved/)).toHaveTextContent("1"));
  });

  it("keeps the Saved tab count of the list when an older dashboard answers after an unsave", async () => {
    vi.mocked(fetchQuestionList).mockResolvedValue(savedList);
    vi.mocked(unmarkQuestion).mockResolvedValue({ marked: false });
    render(<App />);
    await screen.findByRole("navigation");
    const late = deferred();
    vi.mocked(fetchDashboard).mockReturnValueOnce(late.promise);
    fireEvent.click(tab(/Saved/));
    await screen.findByTestId("saved");
    fireEvent.click(await screen.findByTestId("unsave-1"));
    await waitFor(() => expect(tab(/Saved/)).toHaveTextContent("1"));

    await act(async () => late.resolve({ ...dashboard, marked_count: 2 }));

    expect(tab(/Saved/)).toHaveTextContent("1");
  });

  function deferred() {
    let resolve: (value: DashboardResponse) => void = () => {};
    let reject: (reason: unknown) => void = () => {};
    const promise = new Promise<DashboardResponse>((res, rej) => {
      resolve = res;
      reject = rej;
    });
    return { promise, resolve, reject };
  }

  it("keeps the tab bar and the old data when a refetch after a tab tap fails", async () => {
    render(<App />);
    await screen.findByRole("navigation");
    vi.mocked(fetchDashboard).mockRejectedValueOnce(new Error("offline"));

    fireEvent.click(tab("Questions"));
    await act(async () => {});

    expect(screen.getByRole("navigation")).toBeInTheDocument();
    expect(tab(/Saved/)).toHaveTextContent("5");
    expect(screen.queryByText(/Fehler beim Laden/)).not.toBeInTheDocument();
  });

  it("keeps the app when a refetch after leaving a flow fails", async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Practice" }));
    vi.mocked(fetchDashboard).mockRejectedValueOnce(new Error("offline"));

    pressBack();
    await act(async () => {});

    expect(screen.getByRole("navigation")).toBeInTheDocument();
  });

  it("offers a retry on the initial load error", async () => {
    vi.mocked(fetchDashboard).mockRejectedValueOnce(new Error("offline"));
    render(<App />);
    await screen.findByText(/Fehler beim Laden/);

    fireEvent.click(screen.getByRole("button", { name: "Erneut versuchen" }));

    expect(await screen.findByRole("navigation")).toBeInTheDocument();
  });

  it("ignores a late response from an older refetch", async () => {
    render(<App />);
    await screen.findByRole("navigation");
    const first = deferred();
    const second = deferred();
    vi.mocked(fetchDashboard).mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);

    fireEvent.click(tab("Questions"));
    fireEvent.click(tab(/Saved/));
    await act(async () => second.resolve({ ...dashboard, marked_count: 9 }));
    await act(async () => first.resolve({ ...dashboard, marked_count: 2 }));

    expect(tab(/Saved/)).toHaveTextContent("9");
  });

  it("keeps a language picked in Settings when an older refetch answers late", async () => {
    render(<App />);
    await screen.findByRole("navigation");
    const late = deferred();
    vi.mocked(fetchDashboard).mockReturnValueOnce(late.promise);
    vi.mocked(patchSettings).mockResolvedValue({ ...settings, ui_lang: "de" });

    fireEvent.click(tab("Settings"));
    fireEvent.change(await screen.findByLabelText("Language"), { target: { value: "de" } });
    await screen.findByRole("button", { name: "Start" });
    await act(async () => late.resolve({ ...dashboard, ui_lang: "en" }));

    expect(screen.getByRole("button", { name: "Start" })).toBeInTheDocument();
  });

  it("does not refetch when the active tab is tapped again", async () => {
    render(<App />);
    await screen.findByRole("navigation");
    const calls = vi.mocked(fetchDashboard).mock.calls.length;

    fireEvent.click(tab("Home"));

    expect(vi.mocked(fetchDashboard).mock.calls.length).toBe(calls);
  });

  it("Back on the exam introduction returns to Home", async () => {
    vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: null });
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Exam" }));
    await screen.findByTestId("exam-framing");

    pressBack();

    expect(await screen.findByRole("navigation")).toBeInTheDocument();
    expect(tab("Home")).toHaveAttribute("aria-current", "page");
  });

  it("Back in an active exam asks to leave; Leave exam returns to Home", async () => {
    vi.mocked(fetchExamState).mockResolvedValue({
      active: true,
      session_id: 7,
      question_count: 33,
      expires_at: new Date(Date.now() + 3600_000).toISOString(),
      current_index: 0,
      answers: {},
      questions: Array.from({ length: 33 }, (_, i) => ({
        question_id: i + 1,
        catalog_number: i + 1,
        scope: "general",
        text_de: `Frage ${i + 1}?`,
        options: [0, 1, 2, 3].map((index) => ({ index, text: "ABCD"[index] })),
        translation: null,
        image_url: null,
      })),
    });
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Exam" }));
    await screen.findByText("Frage 1?");

    pressBack();

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.queryByRole("navigation")).not.toBeInTheDocument();
    expect(screen.getByText("Frage 1?")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Leave exam" }));

    expect(await screen.findByRole("navigation")).toBeInTheDocument();
    expect(backHandlers.size).toBe(0);
  });

  it("handles a double tap on Back as one exit", async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Practice" }));
    const calls = vi.mocked(fetchDashboard).mock.calls.length;
    const handlers = [...backHandlers];

    act(() => {
      handlers.forEach((h) => h());
      handlers.forEach((h) => h());
    });

    expect(vi.mocked(fetchDashboard).mock.calls.length).toBe(calls + 1);
  });

  it("shows an in-page Back button in a flow when Telegram has no Back button", async () => {
    installTelegram();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Practice" }));

    fireEvent.click(screen.getByRole("button", { name: "Back" }));

    expect(await screen.findByRole("navigation")).toBeInTheDocument();
  });

  it("shows no in-page Back button when Telegram has its own", async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Practice" }));

    expect(screen.queryByRole("button", { name: "Back" })).not.toBeInTheDocument();
  });
});
