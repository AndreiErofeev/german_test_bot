import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchExamReview } from "../api";
import type { ExamReviewItem } from "../types";
import { ExamReview } from "./ExamReview";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, fetchExamReview: vi.fn() };
});

function reviewItem(overrides: Partial<ExamReviewItem> = {}): ExamReviewItem {
  return {
    question: {
      question_id: 1,
      catalog_number: 1,
      scope: "general",
      text_de: "Frage 1?",
      options: [
        { index: 0, text: "A" },
        { index: 1, text: "B" },
        { index: 2, text: "C" },
        { index: 3, text: "D" },
      ],
      translation: null,
      image_url: null,
    },
    chosen_index: 1,
    correct_index: 0,
    explanation: { why: "Weil A richtig ist.", hint: "Denk an A." },
    ...overrides,
  };
}

beforeEach(() => {
  vi.mocked(fetchExamReview).mockReset();
});

describe("ExamReview", () => {
  it("shows loading, then the first missed question with reveal markers and explanation", async () => {
    vi.mocked(fetchExamReview).mockResolvedValue({ items: [reviewItem()] });

    render(<ExamReview initData="x" uiLang="en" onExit={() => {}} />);

    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());
    expect(screen.getByText("1/1")).toBeInTheDocument();
    const optionA = screen.getByText("A").closest("button")!;
    const optionB = screen.getByText("B").closest("button")!;
    expect(optionA).toHaveTextContent("✅");
    expect(optionB).toHaveTextContent("❌");
    expect(screen.getByTestId("explanation")).toHaveTextContent("Weil A richtig ist.");
    expect(screen.getByTestId("explanation")).toHaveTextContent("Denk an A.");
  });

  it("shows no wrong marker when the question timed out unanswered", async () => {
    vi.mocked(fetchExamReview).mockResolvedValue({
      items: [reviewItem({ chosen_index: null })],
    });

    render(<ExamReview initData="x" uiLang="en" onExit={() => {}} />);

    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());
    expect(screen.queryByText("❌")).not.toBeInTheDocument();
    expect(screen.getByText("A").closest("button")).toHaveTextContent("✅");
  });

  it("omits the explanation block when none is available", async () => {
    vi.mocked(fetchExamReview).mockResolvedValue({
      items: [reviewItem({ explanation: null })],
    });

    render(<ExamReview initData="x" uiLang="en" onExit={() => {}} />);

    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());
    expect(screen.queryByTestId("explanation")).not.toBeInTheDocument();
  });

  it("advances through cards with Next and updates the progress counter", async () => {
    vi.mocked(fetchExamReview).mockResolvedValue({
      items: [
        reviewItem(),
        reviewItem({ question: { ...reviewItem().question, question_id: 2, text_de: "Frage 2?" } }),
      ],
    });

    render(<ExamReview initData="x" uiLang="en" onExit={() => {}} />);

    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());
    expect(screen.getByText("1/2")).toBeInTheDocument();

    fireEvent.click(screen.getByText("Next"));

    expect(screen.getByText("Frage 2?")).toBeInTheDocument();
    expect(screen.getByText("2/2")).toBeInTheDocument();
  });

  it("shows a back-to-dashboard button instead of Next on the last card, which exits", async () => {
    vi.mocked(fetchExamReview).mockResolvedValue({ items: [reviewItem()] });
    const onExit = vi.fn();

    render(<ExamReview initData="x" uiLang="en" onExit={onExit} />);
    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());

    expect(screen.queryByText("Next")).not.toBeInTheDocument();
    const exitButtons = screen.getAllByText("Back to dashboard");
    expect(exitButtons).toHaveLength(2); // persistent top exit + bottom "done" action
    fireEvent.click(exitButtons[1]);

    expect(onExit).toHaveBeenCalled();
  });

  it("has a persistent back-to-dashboard exit at the top, reachable at any point", async () => {
    vi.mocked(fetchExamReview).mockResolvedValue({
      items: [
        reviewItem(),
        reviewItem({ question: { ...reviewItem().question, question_id: 2, text_de: "Frage 2?" } }),
      ],
    });
    const onExit = vi.fn();

    render(<ExamReview initData="x" uiLang="en" onExit={onExit} />);
    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());

    fireEvent.click(screen.getAllByText("Back to dashboard")[0]);

    expect(onExit).toHaveBeenCalled();
  });

  it("shows an error screen with a back-to-dashboard exit when the fetch fails", async () => {
    vi.mocked(fetchExamReview).mockRejectedValue(new Error("boom"));

    render(<ExamReview initData="x" uiLang="en" onExit={() => {}} />);

    await waitFor(() => expect(screen.getByText("Couldn't load dashboard")).toBeInTheDocument());
    expect(screen.getByText("Back to dashboard")).toBeInTheDocument();
  });

  it("shows the error notice instead of crashing when items comes back empty", async () => {
    // GET /exam/review can legitimately return no items (e.g. a newer
    // perfect-score exam finished via the bot in the meantime) - `items[0]`
    // must not be dereferenced without a guard.
    vi.mocked(fetchExamReview).mockResolvedValue({ items: [] });

    render(<ExamReview initData="x" uiLang="en" onExit={() => {}} />);

    await waitFor(() => expect(screen.getByText("Couldn't load dashboard")).toBeInTheDocument());
    expect(screen.getByText("Back to dashboard")).toBeInTheDocument();
  });
});
