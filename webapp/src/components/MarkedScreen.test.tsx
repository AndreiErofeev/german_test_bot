import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fetchBrowseQuestion, fetchQuestionList, unmarkQuestion } from "../api";
import type { QuestionListResponse, QuestionRowData } from "../types";
import { MarkedScreen } from "./MarkedScreen";

vi.mock("../api");

function row(overrides: Partial<QuestionRowData> = {}): QuestionRowData {
  return {
    question_id: 1,
    index: 5,
    scope: "general",
    catalog_number: 5,
    text_de: "Erste Frage?",
    streak: 1,
    last_wrong: false,
    marked: true,
    ...overrides,
  };
}

const LIST: QuestionListResponse = {
  counts: { all: 310, unseen: 250, seen: 60 },
  rows: [
    row(),
    row({ question_id: 2, index: 3, scope: "BY", catalog_number: 3, text_de: "Zweite Frage?", last_wrong: true }),
    row({ question_id: 3, index: 9, catalog_number: 9, text_de: "Nicht gespeichert", marked: false }),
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
  vi.mocked(unmarkQuestion).mockReset();
  vi.mocked(fetchBrowseQuestion).mockReset().mockReturnValue(new Promise(() => {}));
});

afterEach(() => {
  delete (window as { Telegram?: unknown }).Telegram;
});

const renderScreen = (props: Partial<React.ComponentProps<typeof MarkedScreen>> = {}) =>
  render(
    <MarkedScreen initData="init-data" uiLang="en" onPractice={vi.fn()} dashboardCount={0} onCountChange={vi.fn()} {...props} />,
  );

describe("MarkedScreen", () => {
  it("lists only the saved questions with the header, count and hint", async () => {
    const onCountChange = vi.fn();
    renderScreen({ onCountChange });

    expect(screen.getByText("Loading…")).toBeInTheDocument();
    expect(await screen.findByText("Erste Frage?")).toBeInTheDocument();
    expect(fetchQuestionList).toHaveBeenCalledWith("init-data", "all", "");
    expect(screen.getByText("Zweite Frage?")).toBeInTheDocument();
    expect(screen.queryByText("Nicht gespeichert")).not.toBeInTheDocument();
    expect(screen.getByText("General #5")).toBeInTheDocument();
    expect(screen.getByText("BY #3")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Saved questions" })).toBeInTheDocument();
    expect(screen.getByText("2 saved · by you or after a wrong answer")).toBeInTheDocument();
    expect(screen.getByText("Tap a question to open it. Tap its bookmark to remove.")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Remove from Saved" })).toHaveLength(2);
    await waitFor(() => expect(onCountChange).toHaveBeenLastCalledWith(2));
  });

  it("unsaves at once, updates the count and keeps the row gone on success", async () => {
    vi.mocked(unmarkQuestion).mockResolvedValue({ marked: false });
    const onCountChange = vi.fn();
    renderScreen({ onCountChange });
    await screen.findByText("Erste Frage?");

    fireEvent.click(screen.getByTestId("unsave-1"));

    expect(unmarkQuestion).toHaveBeenCalledWith("init-data", 1);
    expect(screen.queryByText("Erste Frage?")).not.toBeInTheDocument();
    expect(screen.getByText("1 saved · by you or after a wrong answer")).toBeInTheDocument();
    expect(screen.getByText("Practise all 1")).toBeInTheDocument();
    await waitFor(() => expect(onCountChange).toHaveBeenLastCalledWith(1));
    await waitFor(() => expect(unmarkQuestion).toHaveBeenCalledTimes(1));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("rolls back the row and the count and shows an error when the unsave fails", async () => {
    vi.mocked(unmarkQuestion).mockRejectedValue(new Error("network error"));
    const onCountChange = vi.fn();
    renderScreen({ onCountChange });
    await screen.findByText("Erste Frage?");

    fireEvent.click(screen.getByTestId("unsave-1"));

    expect(await screen.findByRole("alert")).toHaveTextContent("Couldn't remove the question. Please try again.");
    expect(screen.getByText("Erste Frage?")).toBeInTheDocument();
    expect(screen.getByText("2 saved · by you or after a wrong answer")).toBeInTheDocument();
    await waitFor(() => expect(onCountChange).toHaveBeenLastCalledWith(2));
  });

  it("opens the question when its row is tapped, and Back returns to the list", async () => {
    renderScreen();
    fireEvent.click(await screen.findByTestId("question-row-3"));

    await waitFor(() => expect(fetchBrowseQuestion).toHaveBeenCalledWith("init-data", 3));
    expect(screen.queryByText("Zweite Frage?")).not.toBeInTheDocument();

    pressBack();
    expect(await screen.findByText("Zweite Frage?")).toBeInTheDocument();
  });

  it("does not open the question when the bookmark is tapped", async () => {
    vi.mocked(unmarkQuestion).mockResolvedValue({ marked: false });
    renderScreen();
    fireEvent.click(await screen.findByTestId("unsave-2"));

    expect(fetchBrowseQuestion).not.toHaveBeenCalled();
  });

  it("starts the saved round from Practise all N", async () => {
    const onPractice = vi.fn();
    renderScreen({ onPractice });

    fireEvent.click(await screen.findByRole("button", { name: "Practise all 2" }));

    expect(onPractice).toHaveBeenCalledTimes(1);
  });

  it("explains how questions get saved when nothing is saved", async () => {
    vi.mocked(fetchQuestionList).mockResolvedValue({ ...LIST, rows: [row({ marked: false })] });
    const onCountChange = vi.fn();
    renderScreen({ onCountChange });

    expect(await screen.findByTestId("saved-empty")).toHaveTextContent(
      "Save a question with its bookmark. With the setting on, a wrong answer saves it too.",
    );
    expect(screen.queryByRole("button", { name: /Practise all/ })).not.toBeInTheDocument();
    await waitFor(() => expect(onCountChange).toHaveBeenLastCalledWith(0));
  });

  it("shows the generic error when the list fails to load", async () => {
    vi.mocked(fetchQuestionList).mockRejectedValue(new Error("network error"));
    renderScreen();

    expect(await screen.findByText("Something went wrong")).toBeInTheDocument();
    expect(screen.getByText("Please try again later.")).toBeInTheDocument();
  });

  function deferred<T>() {
    let resolve!: (value: T) => void;
    let reject!: (reason: unknown) => void;
    const promise = new Promise<T>((res, rej) => {
      resolve = res;
      reject = rej;
    });
    return { promise, resolve, reject };
  }

  async function openAndCloseSecondRow() {
    fireEvent.click(await screen.findByTestId("question-row-3"));
    await waitFor(() => expect(fetchBrowseQuestion).toHaveBeenCalled());
    pressBack();
  }

  it("ignores a list response that started before an unsave", async () => {
    vi.mocked(unmarkQuestion).mockReturnValue(new Promise(() => {}));
    renderScreen();
    fireEvent.click(await screen.findByTestId("question-row-3"));
    await waitFor(() => expect(fetchBrowseQuestion).toHaveBeenCalled());
    const refetch = deferred<QuestionListResponse>();
    vi.mocked(fetchQuestionList).mockReturnValue(refetch.promise);
    pressBack();
    fireEvent.click(await screen.findByTestId("unsave-1"));

    await act(async () => refetch.resolve(LIST));

    expect(screen.queryByText("Erste Frage?")).not.toBeInTheDocument();
    expect(screen.getByText("1 saved · by you or after a wrong answer")).toBeInTheDocument();
  });

  it("does not show a row twice when a failed unsave comes after a refetch restored it", async () => {
    const unsave = deferred<{ marked: boolean }>();
    vi.mocked(unmarkQuestion).mockReturnValue(unsave.promise);
    renderScreen();
    fireEvent.click(await screen.findByTestId("unsave-1"));
    fireEvent.click(await screen.findByTestId("question-row-3"));
    await waitFor(() => expect(fetchBrowseQuestion).toHaveBeenCalled());
    pressBack();
    await act(async () => {});

    await act(async () => unsave.reject(new Error("network error")));

    expect(await screen.findByText("Erste Frage?")).toBeInTheDocument();
    expect(screen.getAllByText("Erste Frage?")).toHaveLength(1);
    expect(screen.getByText("2 saved · by you or after a wrong answer")).toBeInTheDocument();
  });

  it("restores rows in their original order when failed unsaves come back out of order", async () => {
    const three: QuestionListResponse = {
      ...LIST,
      rows: [
        row({ question_id: 1, index: 1, catalog_number: 1, text_de: "Eins?" }),
        row({ question_id: 2, index: 2, catalog_number: 2, text_de: "Zwei?" }),
        row({ question_id: 3, index: 3, catalog_number: 3, text_de: "Drei?" }),
      ],
    };
    vi.mocked(fetchQuestionList).mockResolvedValue(three);
    const calls = [1, 2, 3].map(() => deferred<{ marked: boolean }>());
    calls.forEach((call) => vi.mocked(unmarkQuestion).mockReturnValueOnce(call.promise));
    renderScreen();
    for (const id of [1, 2, 3]) fireEvent.click(await screen.findByTestId(`unsave-${id}`));

    for (const call of calls) await act(async () => call.reject(new Error("x")));

    expect(screen.getAllByText(/\?$/).map((el) => el.textContent)).toEqual(["Eins?", "Zwei?", "Drei?"]);
  });

  it("clears the unsave error when the list loads again", async () => {
    vi.mocked(unmarkQuestion).mockRejectedValue(new Error("network error"));
    renderScreen();
    fireEvent.click(await screen.findByTestId("unsave-1"));
    await screen.findByRole("alert");

    await openAndCloseSecondRow();

    await screen.findByText("Erste Frage?");
    await waitFor(() => expect(screen.queryByRole("alert")).not.toBeInTheDocument());
  });

  it("clears the unsave error after the next successful unsave", async () => {
    vi.mocked(unmarkQuestion).mockRejectedValueOnce(new Error("x")).mockResolvedValueOnce({ marked: false });
    renderScreen();
    fireEvent.click(await screen.findByTestId("unsave-1"));
    await screen.findByRole("alert");

    fireEvent.click(screen.getByTestId("unsave-2"));

    await waitFor(() => expect(screen.queryByRole("alert")).not.toBeInTheDocument());
  });

  it("loads the list again after a dropped stale response, once the unsave has settled", async () => {
    const unsave = deferred<{ marked: boolean }>();
    vi.mocked(unmarkQuestion).mockReturnValue(unsave.promise);
    renderScreen();
    fireEvent.click(await screen.findByTestId("question-row-3"));
    await waitFor(() => expect(fetchBrowseQuestion).toHaveBeenCalled());
    const stale = deferred<QuestionListResponse>();
    vi.mocked(fetchQuestionList).mockReset().mockReturnValueOnce(stale.promise);
    pressBack();
    fireEvent.click(await screen.findByTestId("unsave-2"));
    // The server state after the unmark in the detail and the unsave here: nothing saved.
    const settled: QuestionListResponse = { ...LIST, rows: LIST.rows.map((r) => ({ ...r, marked: false })) };
    vi.mocked(fetchQuestionList).mockResolvedValue(settled);

    await act(async () => stale.resolve(LIST));
    expect(screen.getByText("Erste Frage?")).toBeInTheDocument();
    await act(async () => unsave.resolve({ marked: false }));

    expect(await screen.findByTestId("saved-empty")).toBeInTheDocument();
  });

  it("shows the list under StrictMode, where the first load runs twice", async () => {
    render(
      <StrictMode>
        <MarkedScreen initData="init-data" uiLang="en" onPractice={vi.fn()} dashboardCount={0} onCountChange={vi.fn()} />
      </StrictMode>,
    );

    expect(await screen.findByText("Erste Frage?")).toBeInTheDocument();
  });

  it("treats a list request that started during an unsave as stale", async () => {
    const unsave = deferred<{ marked: boolean }>();
    vi.mocked(unmarkQuestion).mockReturnValue(unsave.promise);
    renderScreen();
    fireEvent.click(await screen.findByTestId("unsave-1"));
    fireEvent.click(await screen.findByTestId("question-row-3"));
    await waitFor(() => expect(fetchBrowseQuestion).toHaveBeenCalled());
    // The server still has the row when this request is answered.
    pressBack();
    await act(async () => {});

    expect(screen.queryByText("Erste Frage?")).not.toBeInTheDocument();
    expect(screen.getByText("1 saved · by you or after a wrong answer")).toBeInTheDocument();
  });

  it("keeps the unsave error when the reload after a failed unsave succeeds", async () => {
    const unsave = deferred<{ marked: boolean }>();
    vi.mocked(unmarkQuestion).mockReturnValue(unsave.promise);
    renderScreen();
    fireEvent.click(await screen.findByTestId("unsave-1"));
    fireEvent.click(await screen.findByTestId("question-row-3"));
    await waitFor(() => expect(fetchBrowseQuestion).toHaveBeenCalled());
    pressBack();
    await act(async () => {});

    await act(async () => unsave.reject(new Error("network error")));

    expect(await screen.findByText("Erste Frage?")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Couldn't remove the question. Please try again.");
    expect(screen.getAllByText("Erste Frage?")).toHaveLength(1);
    expect(screen.getByText("2 saved · by you or after a wrong answer")).toBeInTheDocument();
  });
});
