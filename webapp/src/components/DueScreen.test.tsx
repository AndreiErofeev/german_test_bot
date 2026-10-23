import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchDueQuestions } from "../api";
import type { DueQuestionsResponse } from "../types";
import { DueScreen, newDueMemory } from "./DueScreen";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, fetchDueQuestions: vi.fn() };
});

const due: DueQuestionsResponse = {
  questions: [
    { question_id: 1, index: 43, catalog_number: 43, scope: "general", text_de: "Wann kann eine Partei verboten werden?", streak: 3, last_wrong: false, marked: false, capped_today: false },
    { question_id: 2, index: 303, catalog_number: 3, scope: "BY", text_de: "Zweite Frage?", streak: 0, last_wrong: true, marked: true, capped_today: false },
  ],
};

function renderScreen(
  uiLang = "en",
  handlers: { onReview?: () => void; onPractice?: () => void; onOpen?: (index: number) => void } = {},
) {
  return render(
    <DueScreen
      initData="init-data"
      uiLang={uiLang}
      memory={newDueMemory()}
      detailIndex={null}
      onOpen={handlers.onOpen ?? (() => {})}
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

  it("labels a question capped today Tomorrow and counts only the others", async () => {
    vi.mocked(fetchDueQuestions).mockResolvedValue({
      questions: [due.questions[0], { ...due.questions[1], capped_today: true }],
    });
    const onOpen = vi.fn();
    renderScreen("en", { onOpen });

    expect(await screen.findByText("1 question is ready to revisit.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Review due questions · 1" })).toBeInTheDocument();
    expect(screen.getByTestId("question-row-303")).toHaveAccessibleName(expect.stringMatching(/^BY #3, Tomorrow\./));
    expect(screen.getByTestId("question-row-43")).not.toHaveAccessibleName(expect.stringMatching(/Tomorrow/));
    fireEvent.click(screen.getByTestId("question-row-303"));
    expect(onOpen).toHaveBeenCalledWith(303);
  });

  it.each([
    ["de", "Morgen"],
    ["en", "Tomorrow"],
    ["ru", "Завтра"],
    ["tr", "Yarın"],
  ])("shows the tomorrow label in %s", async (lang, label) => {
    vi.mocked(fetchDueQuestions).mockResolvedValue({ questions: [{ ...due.questions[0], capped_today: true }] });
    renderScreen(lang);

    expect(await screen.findByText(label)).toBeInTheDocument();
  });

  it("has no review button when every due question is capped today", async () => {
    vi.mocked(fetchDueQuestions).mockResolvedValue({
      questions: due.questions.map((q) => ({ ...q, capped_today: true })),
    });
    renderScreen();

    expect(await screen.findByText("These questions come back tomorrow.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Review due questions/ })).not.toBeInTheDocument();
    expect(screen.getAllByText("Tomorrow")).toHaveLength(2);
  });

  it("offers normal practice when every due question is capped today", async () => {
    vi.mocked(fetchDueQuestions).mockResolvedValue({
      questions: due.questions.map((q) => ({ ...q, capped_today: true })),
    });
    const onPractice = vi.fn();
    renderScreen("en", { onPractice });

    fireEvent.click(await screen.findByRole("button", { name: "Practice" }));

    expect(onPractice).toHaveBeenCalledTimes(1);
  });

  it("shows the progress circles per row, and a tap opens the question by its pool index", async () => {
    vi.mocked(fetchDueQuestions).mockResolvedValue(due);
    const onOpen = vi.fn();
    const { container } = renderScreen("en", { onOpen });

    await screen.findByText("Due for review");
    expect(screen.getByTestId("question-row-43")).toHaveAccessibleName(expect.stringMatching(/\. Learned$/));
    expect(screen.getByTestId("question-row-303")).toHaveAccessibleName(expect.stringMatching(/\. Last answer wrong$/));
    expect(container.querySelectorAll(".question-row .progress-circles")).toHaveLength(2);
    fireEvent.click(screen.getByTestId("question-row-303"));

    expect(onOpen).toHaveBeenCalledWith(303);
  });

  it("ignores an older response that arrives after a newer one", async () => {
    const resolvers: ((value: DueQuestionsResponse) => void)[] = [];
    vi.mocked(fetchDueQuestions).mockImplementation(
      () => new Promise<DueQuestionsResponse>((resolve) => resolvers.push(resolve)),
    );
    const memory = newDueMemory();
    const props = { initData: "init-data", uiLang: "en", memory, onOpen: () => {}, onReview: () => {}, onPractice: () => {} };
    const { rerender } = render(<DueScreen {...props} detailIndex={null} />);
    rerender(<DueScreen {...props} detailIndex={5} />);
    rerender(<DueScreen {...props} detailIndex={null} />);
    expect(resolvers).toHaveLength(2);

    await act(async () => resolvers[1]({ questions: [due.questions[1]] })); // newer
    await act(async () => resolvers[0](due)); // older, late

    expect(screen.getByText("1 question is ready to revisit.")).toBeInTheDocument();
    expect(memory.questions).toEqual([due.questions[1]]);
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
