import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchPracticeNext, submitPracticeAnswer } from "../api";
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
};

beforeEach(() => {
  vi.mocked(fetchPracticeNext).mockReset();
  vi.mocked(submitPracticeAnswer).mockReset();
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
});
