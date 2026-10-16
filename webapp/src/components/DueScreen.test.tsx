import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchDueQuestions } from "../api";
import type { DueQuestionsResponse } from "../types";
import { DueScreen } from "./DueScreen";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, fetchDueQuestions: vi.fn() };
});

const due: DueQuestionsResponse = {
  questions: [
    { question_id: 1, catalog_number: 43, scope: "general", text_de: "Wann kann eine Partei verboten werden?", marked: false },
    { question_id: 2, catalog_number: 3, scope: "BY", text_de: "Zweite Frage?", marked: true },
  ],
};

function renderScreen(uiLang = "en", handlers: { onReview?: () => void; onPractice?: () => void } = {}) {
  return render(
    <DueScreen
      initData="init-data"
      uiLang={uiLang}
      onReview={handlers.onReview ?? (() => {})}
      onPractice={handlers.onPractice ?? (() => {})}
    />,
  );
}

beforeEach(() => {
  vi.mocked(fetchDueQuestions).mockReset();
});

describe("DueScreen", () => {
  it("lists the due questions with title, subtitle, schedule note and the review button", async () => {
    vi.mocked(fetchDueQuestions).mockResolvedValue(due);

    renderScreen();

    expect(screen.getByText("Loading…")).toBeInTheDocument();
    expect(await screen.findByText("Due for review")).toBeInTheDocument();
    expect(fetchDueQuestions).toHaveBeenCalledWith("init-data");
    expect(screen.getByText("2 questions are ready to revisit.")).toBeInTheDocument();
    expect(screen.getByText("General #43")).toBeInTheDocument();
    expect(screen.getByText("BY #3")).toBeInTheDocument();
    expect(screen.getByText("Wann kann eine Partei verboten werden?")).toBeInTheDocument();
    expect(screen.getByText("Your review schedule is separate from Saved.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Review due questions · 2" })).toBeInTheDocument();
  });

  it("uses the singular for one due question", async () => {
    vi.mocked(fetchDueQuestions).mockResolvedValue({ questions: [due.questions[0]] });

    renderScreen();

    expect(await screen.findByText("1 question is ready to revisit.")).toBeInTheDocument();
  });

  it("starts due-only practice from the review button", async () => {
    vi.mocked(fetchDueQuestions).mockResolvedValue(due);
    const onReview = vi.fn();
    renderScreen("en", { onReview });

    fireEvent.click(await screen.findByRole("button", { name: "Review due questions · 2" }));

    expect(onReview).toHaveBeenCalledTimes(1);
  });

  it("shows an empty state with a Practice button when nothing is due", async () => {
    vi.mocked(fetchDueQuestions).mockResolvedValue({ questions: [] });
    const onPractice = vi.fn();
    renderScreen("en", { onPractice });

    expect(await screen.findByText("Nothing due right now")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Review due questions/ })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Practice" }));

    expect(onPractice).toHaveBeenCalledTimes(1);
  });

  it("renders German texts", async () => {
    vi.mocked(fetchDueQuestions).mockResolvedValue(due);

    renderScreen("de");

    expect(await screen.findByText("Zur Wiederholung")).toBeInTheDocument();
    expect(screen.getByText("Allgemein #43")).toBeInTheDocument();
  });

  it("shows a review-queue error with Retry, which loads the list again", async () => {
    vi.mocked(fetchDueQuestions).mockRejectedValueOnce(new Error("offline"));
    vi.mocked(fetchDueQuestions).mockResolvedValueOnce(due);

    renderScreen();

    expect(await screen.findByText("Couldn't load your review queue")).toBeInTheDocument();
    expect(screen.queryByText("Couldn't load dashboard")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));

    expect(await screen.findByText("2 questions are ready to revisit.")).toBeInTheDocument();
    expect(fetchDueQuestions).toHaveBeenCalledTimes(2);
  });
});
