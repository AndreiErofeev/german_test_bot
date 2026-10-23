import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  fetchPracticeNext,
  markQuestion,
  patchSettings,
  submitPracticeAnswer,
  unmarkQuestion,
} from "../api";
import type { PracticeAnswerResponse, PracticeNextResponse, SettingsResponse } from "../types";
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
  streak: 1,
  last_wrong: false,
  marked: false,
  show_translations: true,
  translation_lang: "none",
};

const translatedQuestion: PracticeNextResponse = {
  ...question,
  translation_lang: "ru",
  translation: {
    text: "Как называется конституция?",
    options: [
      { index: 2, text: "Устав" },
      { index: 0, text: "Основной закон" },
      { index: 1, text: "Хартия" },
      { index: 3, text: "Постановление" },
    ],
  },
};

beforeEach(() => {
  vi.mocked(fetchPracticeNext).mockReset();
  vi.mocked(submitPracticeAnswer).mockReset();
  vi.mocked(markQuestion).mockReset();
  vi.mocked(unmarkQuestion).mockReset();
  vi.mocked(patchSettings).mockReset();
});

describe("PracticeScreen", () => {
  it("renders the done state (with the practice ad when set) when the pool is exhausted", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue({ no_more: true });

    render(
      <PracticeScreen initData="x" uiLang="en" ad={{ text: "Hi", link_url: null, image_url: null }} />,
    );

    await waitFor(() => expect(screen.getByTestId("practice-done")).toBeInTheDocument());
    expect(screen.getByText("All done!")).toBeInTheDocument();
    expect(screen.getByTestId("ad-banner")).toBeInTheDocument();
  });

  it("shows the practice ad text and label on the done state", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue({ no_more: true });
    render(<PracticeScreen initData="x" uiLang="en" ad={{ text: "Practice ad", link_url: null, image_url: null }} />);
    await waitFor(() => expect(screen.getByText("Practice ad")).toBeInTheDocument());
    expect(screen.getByTestId("ad-label")).toHaveTextContent("Ad");
  });

  it("asks only for due questions with source due and ends with the done state", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue({ no_more: true });

    render(<PracticeScreen initData="x" uiLang="en" source="due" />);

    await waitFor(() => expect(screen.getByTestId("practice-done")).toBeInTheDocument());
    expect(fetchPracticeNext).toHaveBeenCalledWith("x", "due");
    expect(screen.getByText("Reviews cleared")).toBeInTheDocument();
    expect(screen.getByText("Nothing else is due right now.")).toBeInTheDocument();
    expect(screen.queryByText("All done!")).not.toBeInTheDocument();
  });

  it("shows the generic error when the question fails to load", async () => {
    vi.mocked(fetchPracticeNext).mockRejectedValue(new Error("network error"));

    render(<PracticeScreen initData="x" uiLang="en" />);

    expect(await screen.findByText("Something went wrong")).toBeInTheDocument();
    expect(screen.getByText("Please try again later.")).toBeInTheDocument();
  });

  it("asks for the saved round with source saved and ends with the saved done texts", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue({ no_more: true });

    render(<PracticeScreen initData="x" uiLang="en" source="saved" />);

    await waitFor(() => expect(screen.getByTestId("practice-done")).toBeInTheDocument());
    expect(fetchPracticeNext).toHaveBeenCalledWith("x", "saved");
    expect(screen.getByText("Done for today")).toBeInTheDocument();
    expect(screen.getByText("No saved question is left for today.")).toBeInTheDocument();
  });

  it.each([
    ["de", "Das war's für heute", "Der Rest kommt morgen wieder."],
    ["en", "That's all for today", "The rest comes back tomorrow."],
    ["ru", "На сегодня всё", "Остальное вернётся завтра."],
    ["tr", "Bugünlük bu kadar", "Kalanlar yarın geri gelecek."],
  ])("ends due practice with the for-today texts in %s when the rest is capped", async (lang, title, body) => {
    vi.mocked(fetchPracticeNext).mockResolvedValue({ no_more: true, capped_today: true });

    render(<PracticeScreen initData="x" uiLang={lang} source="due" />);

    await waitFor(() => expect(screen.getByTestId("practice-done")).toBeInTheDocument());
    expect(screen.getByText(title)).toBeInTheDocument();
    expect(screen.getByText(body)).toBeInTheDocument();
  });

  it("does not render the AdBanner on the done state when there is no ad", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue({ no_more: true });

    render(
      <PracticeScreen initData="x" uiLang="en" />,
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
      streak: 0,
      last_wrong: true,
    };
    vi.mocked(submitPracticeAnswer).mockResolvedValue(answerResponse);

    render(<PracticeScreen initData="init-data" uiLang="en" />);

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

  it.each([
    { is_correct: false, streak: 0, last_wrong: true, after: "Last answer wrong" },
    { is_correct: true, streak: 2, last_wrong: false, after: "2 of 3 correct" },
  ])("shows the circles before the answer and the answer's circles after it ($after)", async (answer) => {
    vi.mocked(fetchPracticeNext).mockResolvedValue(question);
    vi.mocked(submitPracticeAnswer).mockResolvedValue({
      is_correct: answer.is_correct,
      correct_index: 0,
      explanation: null,
      marked: false,
      streak: answer.streak,
      last_wrong: answer.last_wrong,
    });

    render(<PracticeScreen initData="x" uiLang="en" />);

    expect(await screen.findByRole("img", { name: "1 of 3 correct" })).toBeInTheDocument();
    fireEvent.click(screen.getByText("Grundgesetz"));
    expect(await screen.findByRole("img", { name: answer.after })).toBeInTheDocument();
    expect(screen.queryByRole("img", { name: "1 of 3 correct" })).not.toBeInTheDocument();
  });

  it("fetches a fresh question on Next after a reveal", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValueOnce(question);
    vi.mocked(submitPracticeAnswer).mockResolvedValue({
      is_correct: true,
      correct_index: 2,
      explanation: null,
      marked: false,
      streak: 1,
      last_wrong: false,
    });

    render(<PracticeScreen initData="x" uiLang="en" />);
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

    render(<PracticeScreen initData="init-data" uiLang="en" />);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Mark"));

    fireEvent.click(screen.getByTestId("mark-toggle"));

    expect(markQuestion).toHaveBeenCalledWith("init-data", 42);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Unmark"));
  });

  it("shows Unmark for a marked question and unmarks it on click", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue({ ...question, marked: true });
    vi.mocked(unmarkQuestion).mockResolvedValue({ marked: false });

    render(<PracticeScreen initData="init-data" uiLang="en" />);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Unmark"));

    fireEvent.click(screen.getByTestId("mark-toggle"));

    expect(unmarkQuestion).toHaveBeenCalledWith("init-data", 42);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Mark"));
  });

  it("leaves the mark state unchanged when the mark request fails", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue({ ...question, marked: false });
    vi.mocked(markQuestion).mockRejectedValue(new Error("network error"));

    render(<PracticeScreen initData="init-data" uiLang="en" />);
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
      streak: 1,
      last_wrong: false,
    });

    render(<PracticeScreen initData="x" uiLang="en" />);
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
      streak: 0,
      last_wrong: true,
    });

    render(<PracticeScreen initData="init-data" uiLang="en" />);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Mark"));

    fireEvent.click(screen.getByText("Charta")); // catalog index 1, wrong

    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Unmark"));
  });

  it("reflects the answer response's marked=false after the question becomes Learned (auto_unmark_learned)", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue({ ...question, marked: true });
    vi.mocked(submitPracticeAnswer).mockResolvedValue({
      is_correct: true,
      correct_index: 2,
      explanation: null,
      marked: false,
      streak: 1,
      last_wrong: false,
    });

    render(<PracticeScreen initData="init-data" uiLang="en" />);
    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Unmark"));

    fireEvent.click(screen.getByText("Satzung")); // catalog index 2, correct

    await waitFor(() => expect(screen.getByTestId("mark-toggle")).toHaveTextContent("Mark"));
  });

  // --- translate toggle -----------------------------------------------------------

  it("hides the Translate toggle when the translation language is none", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue(question);

    render(<PracticeScreen initData="x" uiLang="en" />);
    await waitFor(() => expect(screen.getByText("Satzung")).toBeInTheDocument());

    expect(screen.queryByRole("switch", { name: "Translate" })).not.toBeInTheDocument();
  });

  it("shows the toggle on when show_translations is true, off when false", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue(translatedQuestion);
    const { unmount } = render(
      <PracticeScreen initData="x" uiLang="en" />,
    );
    const toggle = await screen.findByRole("switch", { name: "Translate" });
    expect(toggle).toHaveAttribute("aria-checked", "true");
    expect(screen.getByText("Как называется конституция?")).toBeInTheDocument();
    unmount();

    vi.mocked(fetchPracticeNext).mockResolvedValue({ ...translatedQuestion, show_translations: false });
    render(<PracticeScreen initData="x" uiLang="en" />);
    expect(await screen.findByRole("switch", { name: "Translate" })).toHaveAttribute(
      "aria-checked",
      "false",
    );
    expect(screen.queryByText("Как называется конституция?")).not.toBeInTheDocument();
    expect(screen.queryByText("Устав")).not.toBeInTheDocument();
  });

  it("PATCHes show_translations and shows the stem and option translations at once", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue({ ...translatedQuestion, show_translations: false });
    vi.mocked(patchSettings).mockResolvedValue({ show_translations: true } as SettingsResponse);

    render(<PracticeScreen initData="init-data" uiLang="en" />);
    fireEvent.click(await screen.findByRole("switch", { name: "Translate" }));

    expect(patchSettings).toHaveBeenCalledWith("init-data", { show_translations: true });
    await waitFor(() => expect(screen.getByText("Как называется конституция?")).toBeInTheDocument());
    expect(screen.getByText("Устав")).toBeInTheDocument();
    expect(screen.getByRole("switch", { name: "Translate" })).toHaveAttribute("aria-checked", "true");
    expect(fetchPracticeNext).toHaveBeenCalledTimes(1);
  });

  it("keeps the answered state of the card when the toggle is flipped", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue(translatedQuestion);
    vi.mocked(submitPracticeAnswer).mockResolvedValue({
      is_correct: false,
      correct_index: 0,
      explanation: null,
      marked: false,
      streak: 0,
      last_wrong: true,
    });
    vi.mocked(patchSettings).mockResolvedValue({ show_translations: false } as SettingsResponse);

    render(<PracticeScreen initData="x" uiLang="en" />);
    fireEvent.click(await screen.findByText("Charta"));
    await waitFor(() => expect(screen.getByText("Next")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("switch", { name: "Translate" }));
    await waitFor(() =>
      expect(screen.queryByText("Как называется конституция?")).not.toBeInTheDocument(),
    );

    expect(screen.getByText("Grundgesetz").closest("button")).toHaveTextContent("✅");
    expect(screen.getByText("Charta").closest("button")).toHaveTextContent("❌");
    expect(screen.getByText("Next")).toBeInTheDocument();
  });

  it("returns the toggle to the previous value when the PATCH fails", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue(translatedQuestion);
    vi.mocked(patchSettings).mockRejectedValue(new Error("network error"));

    render(<PracticeScreen initData="x" uiLang="en" />);
    fireEvent.click(await screen.findByRole("switch", { name: "Translate" }));

    await waitFor(() => expect(patchSettings).toHaveBeenCalled());
    await waitFor(() =>
      expect(screen.getByRole("switch", { name: "Translate" })).toHaveAttribute("aria-checked", "true"),
    );
    expect(screen.getByText("Как называется конституция?")).toBeInTheDocument();
  });

  it("labels the toggle in German", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue(translatedQuestion);
    render(<PracticeScreen initData="x" uiLang="de" />);
    expect(await screen.findByRole("switch", { name: "Übersetzen" })).toBeInTheDocument();
  });

  it("applies the show_translations value the server echoes, not the local guess", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValue(translatedQuestion);
    vi.mocked(patchSettings).mockResolvedValue({ show_translations: true } as SettingsResponse);

    render(<PracticeScreen initData="x" uiLang="en" />);
    fireEvent.click(await screen.findByRole("switch", { name: "Translate" }));

    await waitFor(() => expect(patchSettings).toHaveBeenCalled());
    await waitFor(() => expect(screen.getByRole("switch", { name: "Translate" })).not.toBeDisabled());
    expect(screen.getByRole("switch", { name: "Translate" })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByText("Как называется конституция?")).toBeInTheDocument();
  });

  it("does not let a /next response overwrite a toggle PATCH that is still pending", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValueOnce(translatedQuestion);
    vi.mocked(submitPracticeAnswer).mockResolvedValue({
      is_correct: true,
      correct_index: 2,
      explanation: null,
      marked: false,
      streak: 1,
      last_wrong: false,
    });
    let resolvePatch: (value: SettingsResponse) => void = () => {};
    vi.mocked(patchSettings).mockReturnValue(
      new Promise<SettingsResponse>((resolve) => {
        resolvePatch = resolve;
      }),
    );

    render(<PracticeScreen initData="x" uiLang="en" />);
    fireEvent.click(await screen.findByRole("switch", { name: "Translate" })); // on -> off, PATCH pending
    fireEvent.click(screen.getByText("Satzung"));
    await waitFor(() => expect(screen.getByText("Next")).toBeInTheDocument());

    // The server read this before the PATCH landed, so it still says "on".
    vi.mocked(fetchPracticeNext).mockResolvedValueOnce({ ...translatedQuestion, question_id: 43 });
    fireEvent.click(screen.getByText("Next"));
    await waitFor(() => expect(fetchPracticeNext).toHaveBeenCalledTimes(2));
    await screen.findByRole("switch", { name: "Translate" });

    expect(screen.getByRole("switch", { name: "Translate" })).toHaveAttribute("aria-checked", "false");
    expect(screen.queryByText("Как называется конституция?")).not.toBeInTheDocument();
    resolvePatch({ show_translations: false } as SettingsResponse);
  });

  it("ignores a /next that started while a toggle PATCH was in flight, even after the PATCH lands", async () => {
    vi.mocked(fetchPracticeNext).mockResolvedValueOnce(translatedQuestion);
    vi.mocked(submitPracticeAnswer).mockResolvedValue({
      is_correct: true,
      correct_index: 2,
      explanation: null,
      marked: false,
      streak: 1,
      last_wrong: false,
    });
    let resolvePatch: (value: SettingsResponse) => void = () => {};
    vi.mocked(patchSettings).mockReturnValue(
      new Promise<SettingsResponse>((resolve) => {
        resolvePatch = resolve;
      }),
    );
    let resolveNext: (value: PracticeNextResponse) => void = () => {};
    render(<PracticeScreen initData="x" uiLang="en" />);
    fireEvent.click(await screen.findByRole("switch", { name: "Translate" })); // on -> off
    fireEvent.click(screen.getByText("Satzung"));
    await waitFor(() => expect(screen.getByText("Next")).toBeInTheDocument());

    vi.mocked(fetchPracticeNext).mockReturnValueOnce(
      new Promise<PracticeNextResponse>((resolve) => {
        resolveNext = resolve;
      }),
    );
    fireEvent.click(screen.getByText("Next")); // /next starts while the PATCH is pending
    resolvePatch({ show_translations: false } as SettingsResponse);
    await waitFor(() => expect(patchSettings).toHaveBeenCalled());
    await new Promise((r) => setTimeout(r, 0));
    resolveNext({ ...translatedQuestion, question_id: 43 }); // read before the commit: still "on"

    await screen.findByRole("switch", { name: "Translate" });
    expect(screen.getByRole("switch", { name: "Translate" })).toHaveAttribute("aria-checked", "false");
  });
});
