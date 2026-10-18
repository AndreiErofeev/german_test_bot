import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchBrowseQuestion, markQuestion, submitPracticeAnswer, unmarkQuestion } from "../api";
import type { BrowseResponse, PracticeAnswerResponse } from "../types";
import { BrowseScreen } from "./BrowseScreen";

vi.mock("../api");

function makeQuestion(overrides: Partial<BrowseResponse> = {}): BrowseResponse {
  return {
    question_id: 42,
    catalog_number: 21,
    scope: "general",
    text_de: "Wie heißt die deutsche Verfassung?",
    options: [
      { index: 2, text: "Satzung" },
      { index: 0, text: "Grundgesetz" },
      { index: 1, text: "Charta" },
      { index: 3, text: "Verordnung" },
    ],
    translation: null,
    image_url: null,
    streak: 2,
    last_wrong: false,
    marked: false,
    index: 55,
    total: 310,
    chosen_index: null,
    correct_index: null,
    ...overrides,
  };
}

beforeEach(() => {
  vi.mocked(fetchBrowseQuestion).mockReset();
  vi.mocked(submitPracticeAnswer).mockReset();
  vi.mocked(markQuestion).mockReset();
  vi.mocked(unmarkQuestion).mockReset();
});

describe("BrowseScreen", () => {
  it("fetches position 1 on mount and shows the N von TOTAL indicator", async () => {
    vi.mocked(fetchBrowseQuestion).mockResolvedValue(makeQuestion());

    render(<BrowseScreen initData="init-data" uiLang="en" />);

    await waitFor(() => expect(screen.getByText("Satzung")).toBeInTheDocument());
    expect(fetchBrowseQuestion).toHaveBeenCalledWith("init-data", 1);
    expect(screen.getByTestId("browse-position")).toHaveTextContent("55 of 310");
  });

  // --- three persisted-answer states (acceptance criterion) --------------------

  it("renders no marker for an untouched question", async () => {
    vi.mocked(fetchBrowseQuestion).mockResolvedValue(
      makeQuestion({ chosen_index: null, correct_index: null }),
    );

    render(<BrowseScreen initData="x" uiLang="en" />);

    await waitFor(() => expect(screen.getByText("Satzung")).toBeInTheDocument());
    const correctButton = screen.getByText("Grundgesetz").closest("button")!;
    const otherButton = screen.getByText("Satzung").closest("button")!;
    expect(correctButton).not.toHaveTextContent("✅");
    expect(otherButton).not.toHaveTextContent("❌");
  });

  it("restores a wrong prior answer with red on the choice and green on correct", async () => {
    vi.mocked(fetchBrowseQuestion).mockResolvedValue(
      makeQuestion({ chosen_index: 1, correct_index: 0 }), // chose Charta (1), correct is Grundgesetz (0)
    );

    render(<BrowseScreen initData="x" uiLang="en" />);

    await waitFor(() => expect(screen.getByText("Satzung")).toBeInTheDocument());
    const correctButton = screen.getByText("Grundgesetz").closest("button")!;
    const chosenButton = screen.getByText("Charta").closest("button")!;
    expect(correctButton).toHaveTextContent("✅");
    expect(chosenButton).toHaveTextContent("❌");
  });

  it("restores a correct prior answer with green on the choice", async () => {
    vi.mocked(fetchBrowseQuestion).mockResolvedValue(
      makeQuestion({ chosen_index: 0, correct_index: 0 }),
    );

    render(<BrowseScreen initData="x" uiLang="en" />);

    await waitFor(() => expect(screen.getByText("Satzung")).toBeInTheDocument());
    const correctButton = screen.getByText("Grundgesetz").closest("button")!;
    expect(correctButton).toHaveTextContent("✅");
    expect(correctButton).not.toHaveTextContent("❌");
  });

  // --- prev/next -----------------------------------------------------------------

  it("fetches index+1 on Next and index-1 on Previous", async () => {
    vi.mocked(fetchBrowseQuestion).mockResolvedValue(makeQuestion({ index: 55, total: 310 }));

    render(<BrowseScreen initData="init-data" uiLang="en" />);
    await waitFor(() => expect(screen.getByText("Satzung")).toBeInTheDocument());

    vi.mocked(fetchBrowseQuestion).mockResolvedValueOnce(
      makeQuestion({ index: 56, total: 310, text_de: "Nächste Frage?" }),
    );
    fireEvent.click(screen.getByText("Next"));
    await waitFor(() => expect(fetchBrowseQuestion).toHaveBeenCalledWith("init-data", 56));

    vi.mocked(fetchBrowseQuestion).mockResolvedValueOnce(
      makeQuestion({ index: 55, total: 310 }),
    );
    fireEvent.click(screen.getByText("Previous"));
    await waitFor(() => expect(fetchBrowseQuestion).toHaveBeenCalledWith("init-data", 55));
  });

  it("disables Previous at the first position and Next at the last", async () => {
    vi.mocked(fetchBrowseQuestion).mockResolvedValue(makeQuestion({ index: 1, total: 1 }));

    render(<BrowseScreen initData="x" uiLang="en" />);

    await waitFor(() => expect(screen.getByText("Satzung")).toBeInTheDocument());
    expect(screen.getByText("Previous")).toBeDisabled();
    expect(screen.getByText("Next")).toBeDisabled();
  });

  it("enables Previous once past the first position", async () => {
    vi.mocked(fetchBrowseQuestion).mockResolvedValue(makeQuestion({ index: 2, total: 5 }));

    render(<BrowseScreen initData="x" uiLang="en" />);

    await waitFor(() => expect(screen.getByText("Satzung")).toBeInTheDocument());
    expect(screen.getByText("Previous")).not.toBeDisabled();
    expect(screen.getByText("Next")).not.toBeDisabled();
  });

  // --- answering (reuses POST /api/practice/answer, owner decision) --------------

  it("submits the chosen catalog index via submitPracticeAnswer and reveals it", async () => {
    vi.mocked(fetchBrowseQuestion).mockResolvedValue(
      makeQuestion({ chosen_index: null, correct_index: null }),
    );
    const answerResponse: PracticeAnswerResponse = {
      is_correct: false,
      correct_index: 0,
      explanation: null,
      marked: false,
      streak: 0,
      last_wrong: true,
    };
    vi.mocked(submitPracticeAnswer).mockResolvedValue(answerResponse);

    render(<BrowseScreen initData="init-data" uiLang="en" />);
    await waitFor(() => expect(screen.getByText("Satzung")).toBeInTheDocument());

    fireEvent.click(screen.getByText("Charta")); // catalog index 1

    expect(submitPracticeAnswer).toHaveBeenCalledWith("init-data", 42, 1);
    await waitFor(() => {
      const correctButton = screen.getByText("Grundgesetz").closest("button")!;
      expect(correctButton).toHaveTextContent("✅");
    });
  });

  it("does not resubmit when tapping an option on an already-answered question", async () => {
    vi.mocked(fetchBrowseQuestion).mockResolvedValue(
      makeQuestion({ chosen_index: 0, correct_index: 0 }),
    );

    render(<BrowseScreen initData="x" uiLang="en" />);
    await waitFor(() => expect(screen.getByText("Satzung")).toBeInTheDocument());

    fireEvent.click(screen.getByText("Satzung"));

    expect(submitPracticeAnswer).not.toHaveBeenCalled();
  });

  // --- mark control (issue #32) ---------------------------------------------------

  it("shows Mark for an unmarked question and marks it on click", async () => {
    vi.mocked(fetchBrowseQuestion).mockResolvedValue(makeQuestion({ marked: false }));
    vi.mocked(markQuestion).mockResolvedValue({ marked: true });

    render(<BrowseScreen initData="init-data" uiLang="en" />);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Mark"));

    fireEvent.click(screen.getByTestId("mark-toggle"));

    expect(markQuestion).toHaveBeenCalledWith("init-data", 42);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Unmark"));
  });

  it("shows Unmark for a marked question and unmarks it on click", async () => {
    vi.mocked(fetchBrowseQuestion).mockResolvedValue(makeQuestion({ marked: true }));
    vi.mocked(unmarkQuestion).mockResolvedValue({ marked: false });

    render(<BrowseScreen initData="init-data" uiLang="en" />);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Unmark"));

    fireEvent.click(screen.getByTestId("mark-toggle"));

    expect(unmarkQuestion).toHaveBeenCalledWith("init-data", 42);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Mark"));
  });

  // --- progress circles ------------------------------------------------------

  it("shows the question's circles and updates them from the answer", async () => {
    vi.mocked(fetchBrowseQuestion).mockResolvedValue(makeQuestion());
    vi.mocked(submitPracticeAnswer).mockResolvedValue({
      is_correct: false,
      correct_index: 0,
      explanation: null,
      marked: true,
      streak: 0,
      last_wrong: true,
    });

    render(<BrowseScreen initData="x" uiLang="en" />);

    expect(await screen.findByRole("img", { name: "2 of 3 correct" })).toBeInTheDocument();
    fireEvent.click(screen.getByText("Charta"));
    expect(await screen.findByRole("img", { name: "Last answer wrong" })).toBeInTheDocument();
  });

  // --- exit --------------------------------------------------------------------

  it("has no Stop button, since Questions is a tab root", async () => {
    vi.mocked(fetchBrowseQuestion).mockResolvedValue(makeQuestion());

    render(<BrowseScreen initData="x" uiLang="en" />);
    await waitFor(() => expect(screen.getByText("Satzung")).toBeInTheDocument());

    expect(screen.queryByText("Stop")).not.toBeInTheDocument();
  });

  it("renders an error notice when the initial fetch fails", async () => {
    vi.mocked(fetchBrowseQuestion).mockRejectedValue(new Error("network error"));

    render(<BrowseScreen initData="x" uiLang="en" />);

    await waitFor(() => expect(screen.getByText("Couldn't load dashboard")).toBeInTheDocument());
  });
});
