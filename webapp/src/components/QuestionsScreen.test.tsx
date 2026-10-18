import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fetchBrowseQuestion, fetchQuestionList } from "../api";
import type { QuestionListResponse, QuestionRowData } from "../types";
import { QuestionsScreen, newQuestionsMemory } from "./QuestionsScreen";

const rowRenders = vi.hoisted(() => ({ count: 0 }));

// Counts how often the screen asks a row to render.
vi.mock("./QuestionRow", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./QuestionRow")>();
  return {
    QuestionRow: (props: React.ComponentProps<typeof actual.QuestionRow>) => {
      rowRenders.count += 1;
      return <actual.QuestionRow {...props} />;
    },
  };
});

vi.mock("../api");

function row(overrides: Partial<QuestionRowData> = {}): QuestionRowData {
  return {
    question_id: 1,
    index: 1,
    scope: "general",
    catalog_number: 1,
    text_de: "In Deutschland dürfen Menschen offen etwas gegen die Regierung sagen.",
    streak: 0,
    last_wrong: false,
    marked: false,
    ...overrides,
  };
}

const LIST: QuestionListResponse = {
  counts: { all: 310, unseen: 257, seen: 53 },
  rows: [
    row({ question_id: 1, index: 1, catalog_number: 1, streak: 3 }),
    row({ question_id: 43, index: 43, catalog_number: 43, text_de: "Welche Partei?", streak: 2 }),
    row({ question_id: 301, index: 301, scope: "BY", catalog_number: 1, text_de: "Bayern Frage" }),
  ],
};

const backHandlers = new Set<() => void>();
const backButton = {
  show: vi.fn(),
  hide: vi.fn(),
  onClick: vi.fn((h: () => void) => backHandlers.add(h)),
  offClick: vi.fn((h: () => void) => backHandlers.delete(h)),
};
const pressBack = () => act(() => [...backHandlers].forEach((h) => h()));

beforeEach(() => {
  backHandlers.clear();
  window.Telegram = { WebApp: { BackButton: backButton } as never };
  vi.mocked(fetchQuestionList).mockReset().mockResolvedValue(LIST);
  vi.mocked(fetchBrowseQuestion).mockReset().mockReturnValue(new Promise(() => {}));
});

afterEach(() => {
  vi.useRealTimers();
  delete (window as { Telegram?: unknown }).Telegram;
});

const renderScreen = (memory = newQuestionsMemory()) =>
  render(<QuestionsScreen initData="init" uiLang="en" memory={memory} />);

describe("QuestionsScreen", () => {
  it("shows the counts, filter pills, legend and a row per question", async () => {
    renderScreen();

    expect(await screen.findByText("General #43")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Questions" })).toBeInTheDocument();
    expect(screen.getByText("310 questions · 53 explored")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "All · 310" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Unseen · 257" })).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByRole("button", { name: "Seen · 53" })).toBeInTheDocument();
    expect(screen.getByText("BY #1")).toBeInTheDocument();
    expect(screen.getByText("Welche Partei?")).toBeInTheDocument();
    expect(fetchQuestionList).toHaveBeenCalledWith("init", "all", "");
  });

  it("explains the five circle states in the legend, from not started to learned", async () => {
    const { container } = renderScreen();
    await screen.findByText("General #43");

    const legend = screen.getByRole("list", { name: "Status" });
    const items = within(legend).getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual([
      "Not started",
      "Last answer wrong",
      "1 of 3 correct",
      "2 of 3 correct",
      "Learned",
    ]);
    const filled = [...container.querySelectorAll(".questions__legend .progress-circles")].map(
      (group) => group.querySelectorAll(".progress-circles__circle--correct, .progress-circles__circle--wrong").length,
    );
    expect(filled).toEqual([0, 1, 1, 2, 3]);
  });

  it("names the progress circles of a row for assistive technology", async () => {
    const { container } = renderScreen();

    const learned = await screen.findByRole("button", { name: /General #1\b/ });
    expect(learned).toHaveAccessibleName(expect.stringMatching(/\. Learned$/));
    expect(screen.getByRole("button", { name: /General #43/ })).toHaveAccessibleName(
      expect.stringMatching(/\. 2 of 3 correct$/),
    );
    expect(screen.getByRole("button", { name: /BY #1/ })).toHaveAccessibleName(
      expect.stringMatching(/\. Not started$/),
    );
    expect(container.querySelectorAll(".question-row .progress-circles")).toHaveLength(3);
  });

  it("refetches with the chosen filter", async () => {
    renderScreen();
    await screen.findByText("General #43");

    fireEvent.click(screen.getByRole("button", { name: "Unseen · 257" }));

    await waitFor(() => expect(fetchQuestionList).toHaveBeenLastCalledWith("init", "unseen", ""));
    expect(screen.getByRole("button", { name: "Unseen · 257" })).toHaveAttribute("aria-pressed", "true");
  });

  it("searches after a pause in typing, once", async () => {
    renderScreen();
    await screen.findByText("General #43");
    vi.mocked(fetchQuestionList).mockClear();
    vi.useFakeTimers();

    const input = screen.getByRole("searchbox", { name: "Search question or number" });
    fireEvent.change(input, { target: { value: "4" } });
    act(() => void vi.advanceTimersByTime(100));
    fireEvent.change(input, { target: { value: "43" } });
    act(() => void vi.advanceTimersByTime(100));
    expect(fetchQuestionList).not.toHaveBeenCalled();
    act(() => void vi.advanceTimersByTime(300));

    expect(fetchQuestionList).toHaveBeenCalledTimes(1);
    expect(fetchQuestionList).toHaveBeenCalledWith("init", "all", "43");
  });

  it("shows only the latest answer when responses arrive out of order", async () => {
    renderScreen();
    await screen.findByText("General #43");
    let resolveSlow!: (v: QuestionListResponse) => void;
    vi.mocked(fetchQuestionList)
      .mockReturnValueOnce(new Promise((r) => (resolveSlow = r)))
      .mockResolvedValueOnce({ ...LIST, rows: [row({ question_id: 9, catalog_number: 9, text_de: "Neu" })] });

    fireEvent.click(screen.getByRole("button", { name: "Unseen · 257" }));
    fireEvent.click(screen.getByRole("button", { name: "Seen · 53" }));
    await screen.findByText("Neu");
    await act(async () => resolveSlow(LIST));

    expect(screen.getByText("Neu")).toBeInTheDocument();
    expect(screen.queryByText("Welche Partei?")).not.toBeInTheDocument();
  });

  it("tells when nothing matches", async () => {
    vi.mocked(fetchQuestionList).mockResolvedValue({ ...LIST, rows: [] });
    renderScreen();

    expect(await screen.findByText("No questions found.")).toBeInTheDocument();
  });

  it("opens the tapped question, and Back returns to the same search, filter and scroll", async () => {
    const memory = newQuestionsMemory();
    const { container } = renderScreen(memory);
    await screen.findByText("General #43");
    fireEvent.click(screen.getByRole("button", { name: "Seen · 53" }));
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "partei" } });
    await waitFor(() => expect(fetchQuestionList).toHaveBeenLastCalledWith("init", "seen", "partei"));
    await screen.findByText("General #43");
    const list = container.querySelector(".questions__list") as HTMLElement;
    list.scrollTop = 420;
    fireEvent.scroll(list);

    fireEvent.click(screen.getByRole("button", { name: /General #43/ }));

    expect(fetchBrowseQuestion).toHaveBeenCalledWith("init", 43);
    expect(container.querySelector(".questions__list")).toBeNull();
    expect(backButton.show).toHaveBeenCalled();

    pressBack();

    await screen.findByText("General #43");
    expect(screen.getByRole("searchbox")).toHaveValue("partei");
    expect(screen.getByRole("button", { name: "Seen · 53" })).toHaveAttribute("aria-pressed", "true");
    expect((container.querySelector(".questions__list") as HTMLElement).scrollTop).toBe(420);
    expect(backHandlers.size).toBe(0);
  });

  it("keeps the view when the screen is left and opened again", async () => {
    const memory = newQuestionsMemory();
    const first = renderScreen(memory);
    await screen.findByText("General #43");
    fireEvent.click(screen.getByRole("button", { name: "Unseen · 257" }));
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "partei" } });
    await waitFor(() => expect(fetchQuestionList).toHaveBeenLastCalledWith("init", "unseen", "partei"));
    first.unmount();

    renderScreen(memory);

    expect(screen.getByRole("searchbox")).toHaveValue("partei");
    expect(screen.getByRole("button", { name: "Unseen · 257" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("General #43")).toBeInTheDocument();
  });

  it("offers an on-screen Back button when Telegram has none", async () => {
    delete (window as { Telegram?: unknown }).Telegram;
    renderScreen();
    await screen.findByText("General #43");

    fireEvent.click(screen.getByRole("button", { name: /General #43/ }));
    fireEvent.click(screen.getByRole("button", { name: "Back" }));

    expect(await screen.findByText("General #43")).toBeInTheDocument();
  });

  it("scrolls to the top when the filter changes", async () => {
    const memory = newQuestionsMemory();
    const { container } = renderScreen(memory);
    await screen.findByText("General #43");
    const list = container.querySelector(".questions__list") as HTMLElement;
    list.scrollTop = 500;
    fireEvent.scroll(list);

    fireEvent.click(screen.getByRole("button", { name: "Unseen · 257" }));

    await screen.findByText("General #43");
    expect((container.querySelector(".questions__list") as HTMLElement).scrollTop).toBe(0);
    expect(memory.scrollTop).toBe(0);
  });

  it("forgets the old scroll position after a search with no hits", async () => {
    const { container } = renderScreen();
    await screen.findByText("General #43");
    const list = container.querySelector(".questions__list") as HTMLElement;
    list.scrollTop = 500;
    fireEvent.scroll(list);
    vi.mocked(fetchQuestionList).mockResolvedValueOnce({ ...LIST, rows: [] });
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "zzz" } });
    await screen.findByText("No questions found.");
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "" } });
    await screen.findByText("General #43");

    fireEvent.click(screen.getByRole("button", { name: /General #43/ }));
    pressBack();

    await screen.findByText("General #43");
    expect((container.querySelector(".questions__list") as HTMLElement).scrollTop).toBe(0);
  });

  it("does not render the rows again while typing in the search", async () => {
    renderScreen();
    await screen.findByText("General #43");
    rowRenders.count = 0;

    for (const text of ["p", "pa", "par", "part"]) {
      fireEvent.change(screen.getByRole("searchbox"), { target: { value: text } });
    }

    expect(screen.getByRole("searchbox")).toHaveValue("part");
    expect(rowRenders.count).toBe(0);
  });

  it("drops a list response that lands while a question is open", async () => {
    const memory = newQuestionsMemory();
    memory.data = LIST;
    let resolveList!: (v: QuestionListResponse) => void;
    vi.mocked(fetchQuestionList).mockReturnValueOnce(new Promise((r) => (resolveList = r)));
    renderScreen(memory);

    fireEvent.click(screen.getByRole("button", { name: /General #43/ }));
    await act(async () => resolveList({ ...LIST, rows: [row({ question_id: 9, text_de: "Spät" })] }));

    expect(memory.data).toBe(LIST);
  });

  it("shows an error with a Retry button when the first load fails", async () => {
    vi.mocked(fetchQuestionList).mockRejectedValueOnce(new Error("down"));
    renderScreen();

    expect(await screen.findByText("Couldn't load the questions.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));

    expect(await screen.findByText("General #43")).toBeInTheDocument();
    expect(screen.queryByText("Couldn't load the questions.")).not.toBeInTheDocument();
  });

  it("shows the error instead of the old rows when a later fetch fails", async () => {
    renderScreen();
    await screen.findByText("General #43");
    vi.mocked(fetchQuestionList).mockRejectedValueOnce(new Error("down"));

    fireEvent.click(screen.getByRole("button", { name: "Unseen · 257" }));

    expect(await screen.findByText("Couldn't load the questions.")).toBeInTheDocument();
    expect(screen.queryByText("General #43")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Unseen · 257" })).toBeInTheDocument();
  });

  it("limits the search text to the 100 characters the server accepts", async () => {
    renderScreen();
    await screen.findByText("General #43");

    expect(screen.getByRole("searchbox")).toHaveAttribute("maxlength", "100");
  });

  it("keeps the scroll position when only trailing space is typed", async () => {
    const { container } = renderScreen();
    await screen.findByText("General #43");
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "partei" } });
    await waitFor(() => expect(fetchQuestionList).toHaveBeenLastCalledWith("init", "all", "partei"));
    await screen.findByText("General #43");
    const list = container.querySelector(".questions__list") as HTMLElement;
    list.scrollTop = 250;
    fireEvent.scroll(list);

    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "partei " } });
    await new Promise((resolve) => setTimeout(resolve, 400));

    expect((container.querySelector(".questions__list") as HTMLElement).scrollTop).toBe(250);
  });

  it("shows a pending state on Retry and restores the scroll when the rows return", async () => {
    const memory = newQuestionsMemory();
    memory.data = LIST;
    memory.scrollTop = 300;
    vi.mocked(fetchQuestionList).mockRejectedValueOnce(new Error("down"));
    const { container } = renderScreen(memory);
    await screen.findByText("Couldn't load the questions.");
    let resolveRetry!: (v: QuestionListResponse) => void;
    vi.mocked(fetchQuestionList).mockReturnValueOnce(new Promise((r) => (resolveRetry = r)));

    fireEvent.click(screen.getByRole("button", { name: "Try again" }));

    expect(screen.queryByText("Couldn't load the questions.")).not.toBeInTheDocument();
    expect(screen.getByText("Loading…")).toBeInTheDocument();
    await act(async () => resolveRetry(LIST));
    expect(await screen.findByText("General #43")).toBeInTheDocument();
    expect((container.querySelector(".questions__list") as HTMLElement).scrollTop).toBe(300);
  });
});
