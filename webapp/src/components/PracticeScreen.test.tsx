import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchPracticeNext, markQuestion, submitPracticeAnswer, unmarkQuestion } from "../api";
import type { PracticeAnswerResponse, PracticeNextResponse } from "../types";
import { PracticeScreen } from "./PracticeScreen";

vi.mock("../api");

const question: PracticeNextResponse = {
  no_more: false,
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
  marked: false,
};

beforeEach(() => {
  vi.mocked(fetchPracticeNext).mockReset();
  vi.mocked(submitPracticeAnswer).mockReset();
  vi.mocked(markQuestion).mockReset();
  vi.mocked(unmarkQuestion).mockReset();
});

describe("PracticeScreen", () => {
  it("renders the done state (with AdBanner when enabled) when the pool is exhausted", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue({ no_more: true });

    render(
      <PracticeScreen initData="x" uiLang="en" adsEnabled={true} onExit={() => {}} />,
    );

    await waitFor(() => expect(screen.getByTestId("practice-done")).toBeInTheDocument());
    expect(screen.getByText("All done!")).toBeInTheDocument();
    expect(screen.getByTestId("ad-banner")).toBeInTheDocument();
  });

  it("does not render the AdBanner on the done state when ads are disabled", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue({ no_more: true });

    render(
      <PracticeScreen initData="x" uiLang="en" adsEnabled={false} onExit={() => {}} />,
    );

    await waitFor(() => expect(screen.getByTestId("practice-done")).toBeInTheDocument());
    expect(screen.queryByTestId("ad-banner")).not.toBeInTheDocument();
  });

  it("submits the option's catalog index and reveals correct/chosen markers", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue(question);
    const answerResponse: PracticeAnswerResponse = {
      is_correct: false,
      correct_index: 0,
      explanation: { why: "Because reasons.", hint: "Remember it." },
      marked: false,
    };
    vi.mocked(submitPracticeAnswer).mockResolvedValue(answerResponse);

    render(<PracticeScreen initData="init-data" uiLang="en" adsEnabled={false} onExit={() => {}} />);

    await waitFor(() => expect(screen.getByText("Satzung")).toBeInTheDocument());

    fireEvent.click(screen.getByText("Charta")); // catalog index 1, wrong

    expect(submitPracticeAnswer).toHaveBeenCalledWith("init-data", 42, 1);

    await waitFor(() => expect(screen.getByText("Why?")).toBeInTheDocument());
    const correctButton = screen.getByText("Grundgesetz").closest("button")!;
    const chosenButton = screen.getByText("Charta").closest("button")!;
    expect(correctButton).toHaveTextContent("✅");
    expect(chosenButton).toHaveTextContent("❌");

    fireEvent.click(screen.getByText("Why?"));
    expect(screen.getByTestId("explanation")).toHaveTextContent("Because reasons.");
    expect(screen.getByTestId("explanation")).toHaveTextContent("Remember it.");
  });

  it("fetches a fresh question on Next after a reveal", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValueOnce(question);
    vi.mocked(submitPracticeAnswer).mockResolvedValue({
      is_correct: true,
      correct_index: 2,
      explanation: null,
      marked: false,
    });

    render(<PracticeScreen initData="x" uiLang="en" adsEnabled={false} onExit={() => {}} />);
    await waitFor(() => expect(screen.getByText("Satzung")).toBeInTheDocument());
    fireEvent.click(screen.getByText("Satzung"));
    await waitFor(() => expect(screen.getByText("Next")).toBeInTheDocument());

    vi.mocked(fetchPracticeNext).mockResolvedValueOnce({ no_more: true });
    fireEvent.click(screen.getByText("Next"));

    await waitFor(() => expect(screen.getByTestId("practice-done")).toBeInTheDocument());
    expect(fetchPracticeNext).toHaveBeenCalledTimes(2);
  });

  // --- manual mark/unmark (issue #32) ------------------------------------------

  it("shows Mark for an unmarked question and marks it on click", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue({ ...question, marked: false });
    vi.mocked(markQuestion).mockResolvedValue({ marked: true });

    render(<PracticeScreen initData="init-data" uiLang="en" adsEnabled={false} onExit={() => {}} />);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Mark"));

    fireEvent.click(screen.getByTestId("mark-toggle"));

    expect(markQuestion).toHaveBeenCalledWith("init-data", 42);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Unmark"));
  });

  it("shows Unmark for a marked question and unmarks it on click", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue({ ...question, marked: true });
    vi.mocked(unmarkQuestion).mockResolvedValue({ marked: false });

    render(<PracticeScreen initData="init-data" uiLang="en" adsEnabled={false} onExit={() => {}} />);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Unmark"));

    fireEvent.click(screen.getByTestId("mark-toggle"));

    expect(unmarkQuestion).toHaveBeenCalledWith("init-data", 42);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Mark"));
  });

  it("leaves the mark state unchanged when the mark request fails", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue({ ...question, marked: false });
    vi.mocked(markQuestion).mockRejectedValue(new Error("network error"));

    render(<PracticeScreen initData="init-data" uiLang="en" adsEnabled={false} onExit={() => {}} />);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Mark"));

    fireEvent.click(screen.getByTestId("mark-toggle"));

    await waitFor(() => expect(markQuestion).toHaveBeenCalled());
    expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Mark");
  });

  it("resets the mark toggle to the new question's state after Next", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValueOnce({ ...question, marked: true });
    vi.mocked(submitPracticeAnswer).mockResolvedValue({
      is_correct: true,
      correct_index: 2,
      explanation: null,
      marked: true,
    });

    render(<PracticeScreen initData="x" uiLang="en" adsEnabled={false} onExit={() => {}} />);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Unmark"));

    fireEvent.click(screen.getByText("Satzung"));
    await waitFor(() => expect(screen.getByText("Next")).toBeInTheDocument());

    vi.mocked(fetchPracticeNext).mockResolvedValueOnce({ ...question, marked: false });
    fireEvent.click(screen.getByText("Next"));

    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Mark"));
  });

  it("reflects the answer response's marked=true after answering wrong (auto_mark_wrong)", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue({ ...question, marked: false });
    vi.mocked(submitPracticeAnswer).mockResolvedValue({
      is_correct: false,
      correct_index: 0,
      explanation: null,
      marked: true,
    });

    render(<PracticeScreen initData="init-data" uiLang="en" adsEnabled={false} onExit={() => {}} />);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Mark"));

    fireEvent.click(screen.getByText("Charta")); // catalog index 1, wrong

    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Unmark"));
  });

  it("reflects the answer response's marked=false after answering correctly (auto_unmark_correct)", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue({ ...question, marked: true });
    vi.mocked(submitPracticeAnswer).mockResolvedValue({
      is_correct: true,
      correct_index: 2,
      explanation: null,
      marked: false,
    });

    render(<PracticeScreen initData="init-data" uiLang="en" adsEnabled={false} onExit={() => {}} />);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Unmark"));

    fireEvent.click(screen.getByText("Satzung")); // catalog index 2, correct

    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Mark"));
  });
});
