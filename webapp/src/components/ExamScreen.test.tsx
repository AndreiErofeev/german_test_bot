import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  ApiError,
  fetchExamReview,
  fetchExamState,
  finishExam,
  startExam,
  submitExamAnswer,
} from "../api";
import type { ExamActiveState, ExamResultPayload, QuestionPayload } from "../types";
import { STRINGS, type Lang } from "../i18n";
import { ExamScreen } from "./ExamScreen";

// Partial-mock so the real ApiError class (used for `instanceof` checks in
// ExamScreen) stays intact - only the network functions are replaced.
// fetchExamReview is mocked too since it's called by the ExamReview
// component ExamScreen renders once the review flow is entered (issue #22).
vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return {
    ...actual,
    startExam: vi.fn(),
    fetchExamState: vi.fn(),
    submitExamAnswer: vi.fn(),
    finishExam: vi.fn(),
    fetchExamReview: vi.fn(),
  };
});

function examQuestion(index: number): QuestionPayload {
  return {
    question_id: index + 1,
    catalog_number: index + 1,
    scope: "general",
    text_de: `Frage ${index + 1}?`,
    options: [
      { index: 0, text: "A" },
      { index: 1, text: "B" },
      { index: 2, text: "C" },
      { index: 3, text: "D" },
    ],
    translation: null,
    image_url: null,
  };
}

function activeState(overrides: Partial<ExamActiveState> = {}): ExamActiveState {
  return {
    active: true,
    session_id: 7,
    question_count: 33,
    expires_at: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
    current_index: 0,
    answers: {},
    questions: Array.from({ length: 33 }, (_, i) => examQuestion(i)),
    ...overrides,
  };
}

// Answers for every index except `skip`.
function answeredAllBut(...skip: number[]): Record<string, number> {
  const answers: Record<string, number> = {};
  for (let i = 0; i < 33; i++) if (!skip.includes(i)) answers[String(i)] = 0;
  return answers;
}

const noop = () => {};

const pressed = (name: string) => screen.getByRole("button", { name }).getAttribute("aria-pressed");

beforeEach(() => {
  vi.mocked(startExam).mockReset();
  vi.mocked(fetchExamState).mockReset();
  vi.mocked(submitExamAnswer).mockReset();
  vi.mocked(fetchExamReview).mockReset();
  vi.mocked(finishExam).mockReset();
  localStorage.clear();
});

describe("ExamScreen", () => {
  // --- pre-exam framing (issue #18) ------------------------------------

  it("shows the pre-exam framing screen and does not call startExam until Start is tapped", async () => {
    vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: null });

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);

    await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());
    expect(screen.getByText("Exam simulation")).toBeInTheDocument();
    expect(startExam).not.toHaveBeenCalled();
  });

  it("introduces the exam: title, 33 questions, 60 minutes, 17 to pass, the rules, and Start exam", async () => {
    vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: null });

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());

    expect(screen.getByRole("heading", { name: "Put yourself to the test." })).toBeInTheDocument();
    const stats = screen.getAllByTestId("exam-intro-stat").map((el) => el.textContent);
    expect(stats).toEqual(["33Questions", "60Minutes", "17To pass"]);
    const rules = within(screen.getByRole("list")).getAllByRole("listitem");
    expect(rules.map((r) => r.textContent)).toContain("No feedback until the end");
    expect(rules.map((r) => r.textContent)).toContain("The timer keeps running if you leave");
    expect(screen.getByRole("button", { name: "Start exam" })).toBeInTheDocument();
  });

  it("calls startExam only after the user taps Start on the framing screen", async () => {
    vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: null });
    vi.mocked(startExam).mockResolvedValue(activeState());

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: /start/i }));

    expect(startExam).toHaveBeenCalledWith("x");
    await waitFor(() => expect(screen.getByText("Question 1 / 33")).toBeInTheDocument());
  });

  it("skips the framing screen and resumes directly when a session is already active", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState());

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);

    await waitFor(() => expect(screen.getByText("Question 1 / 33")).toBeInTheDocument());
    expect(screen.queryByTestId("exam-framing")).not.toBeInTheDocument();
    expect(startExam).not.toHaveBeenCalled();
  });

  it("shows the onboarding-required message when starting from the framing screen returns a 409", async () => {
    vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: null });
    vi.mocked(startExam).mockRejectedValue(new ApiError(409, { detail: "bundesland not set" }));

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: /start/i }));

    await waitFor(() =>
      expect(screen.getByTestId("exam-onboarding-required")).toBeInTheDocument(),
    );
    expect(screen.getByText("Please finish setup first")).toBeInTheDocument();
  });

  it("shows the generic error when the exam state fails to load", async () => {
    vi.mocked(fetchExamState).mockRejectedValue(new Error("network error"));

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);

    expect(await screen.findByText("Something went wrong")).toBeInTheDocument();
    expect(screen.getByText("Please try again later.")).toBeInTheDocument();
  });

  // --- last-result entry point (issue #26) -------------------------------

  const lastResult: ExamResultPayload = {
    finished: true,
    score: 18,
    passed: true,
    pass_mark: 17,
    question_count: 33,
    weakest: [{ scope: "general", catalog_number: 5, topic: null }],
  };

  it("hides the last-result entry point when the user has never finished an exam", async () => {
    vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: null });

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());

    expect(screen.queryByText("View last result")).not.toBeInTheDocument();
  });

  it("reopens the last finished exam's result from the framing screen without starting a new exam", async () => {
    vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: lastResult });

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());

    fireEvent.click(screen.getByText("View last result"));

    expect(screen.getByTestId("exam-result")).toBeInTheDocument();
    // No active payload was ever seen - the count comes from the result.
    expect(screen.getByText("18/33")).toBeInTheDocument();
    expect(screen.getByText("Pass mark: 17/33")).toBeInTheDocument();
    expect(startExam).not.toHaveBeenCalled();
    expect(fetchExamState).toHaveBeenCalledTimes(1);
  });

  it("reaches the review of the reopened last result", async () => {
    vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: lastResult });
    vi.mocked(fetchExamReview).mockResolvedValue({
      items: [
        {
          question: { ...examQuestion(0), catalog_number: 5, text_de: "Missed question?" },
          chosen_index: 1,
          correct_index: 0,
          explanation: null,
        },
      ],
    });

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());
    fireEvent.click(screen.getByText("View last result"));
    fireEvent.click(screen.getByText("Review mistakes"));

    await waitFor(() => expect(screen.getByTestId("exam-review")).toBeInTheDocument());
    expect(screen.getByText("Missed question?")).toBeInTheDocument();
    expect(startExam).not.toHaveBeenCalled();
  });

  it("still starts a fresh exam from the framing screen when a last result exists", async () => {
    vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: lastResult });
    vi.mocked(startExam).mockResolvedValue(activeState());

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: /start/i }));

    expect(startExam).toHaveBeenCalledWith("x");
    await waitFor(() => expect(screen.getByText("Question 1 / 33")).toBeInTheDocument());
    expect(screen.queryByTestId("exam-result")).not.toBeInTheDocument();
  });

  it("disables the last-result entry point while Start is in flight", async () => {
    // Opening the last result (and its review) mid-Start would get yanked to
    // the new exam on resolve, and the stale review flag would then hide
    // that exam's own result screen.
    vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: lastResult });
    let resolveStart!: (value: ExamActiveState) => void;
    vi.mocked(startExam).mockReturnValue(new Promise((resolve) => (resolveStart = resolve)));

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /start/i }));

    const lastResultButton = screen.getByRole("button", { name: "View last result" });
    expect(lastResultButton).toBeDisabled();
    fireEvent.click(lastResultButton);
    expect(screen.getByTestId("exam-framing")).toBeInTheDocument();

    await act(async () => resolveStart(activeState()));
    expect(screen.getByText("Question 1 / 33")).toBeInTheDocument();
  });

  // --- question screen: free navigation -------------------------------

  it("saves a selection at once and stays on the question; the highlight means selected", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState());
    vi.mocked(submitExamAnswer).mockResolvedValue({ session_id: 7, answers: { "0": 1 } });

    render(<ExamScreen initData="init" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());
    expect(screen.getByText("0 answered")).toBeInTheDocument();
    expect(screen.getByText("Select an answer, then tap Next.")).toBeInTheDocument();

    fireEvent.click(screen.getByText("B"));

    expect(submitExamAnswer).toHaveBeenCalledWith("init", 7, 0, 1);
    await waitFor(() => expect(pressed("B")).toBe("true"));
    expect(pressed("A")).toBe("false");
    expect(screen.getByText("Frage 1?")).toBeInTheDocument();
    expect(screen.getByText("1 answered")).toBeInTheDocument();
    // No correctness feedback.
    expect(document.querySelector(".option-button--correct, .option-button--incorrect")).toBeNull();
  });

  it("Previous and Next browse without clearing answers or reordering options", async () => {
    const state = activeState({ current_index: 1, answers: { "0": 2 } });
    state.questions[0] = {
      ...state.questions[0],
      options: [
        { index: 2, text: "C" },
        { index: 0, text: "A" },
        { index: 3, text: "D" },
        { index: 1, text: "B" },
      ],
    };
    vi.mocked(fetchExamState).mockResolvedValue(state);

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Question 2 / 33")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: "Previous" }));
    expect(screen.getByText("Frage 1?")).toBeInTheDocument();
    expect(pressed("C")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    fireEvent.click(screen.getByRole("button", { name: "Previous" }));

    const optionGroup = screen.getByRole("group");
    expect(within(optionGroup).getAllByRole("button").map((b) => b.textContent)).toEqual([
      "C",
      "A",
      "D",
      "B",
    ]);
    expect(pressed("C")).toBe("true");
    expect(screen.getByText("1 answered")).toBeInTheDocument();
    expect(submitExamAnswer).not.toHaveBeenCalled();
  });

  it("after Previous and Next out of order without answering, back on question 1 the header names it and there is no bottom counter", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState());

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Question 1 / 33")).toBeInTheDocument());
    const tap = (name: string, times: number) => {
      for (let i = 0; i < times; i++) fireEvent.click(screen.getByRole("button", { name }));
    };
    tap("Next", 6);
    tap("Previous", 3);
    tap("Next", 2);
    tap("Previous", 5);

    expect(screen.getByText("Question 1 / 33")).toBeInTheDocument();
    expect(screen.getByText("Frage 1?")).toBeInTheDocument();
    expect(document.querySelector(".exam-nav")?.textContent).not.toMatch(/\d+ \/ 33/);
    expect(submitExamAnswer).not.toHaveBeenCalled();
  });

  it("keeps the exam when an answer fails to save, and says to tap again", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState());
    vi.mocked(submitExamAnswer)
      .mockRejectedValueOnce(new TypeError("Failed to fetch"))
      .mockResolvedValueOnce({ session_id: 7, answers: { "0": 1 } });

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());
    fireEvent.click(screen.getByText("B"));

    await waitFor(() =>
      expect(screen.getByText("Answer not saved. Tap it again.")).toBeInTheDocument(),
    );
    expect(screen.getByText("Frage 1?")).toBeInTheDocument();
    expect(pressed("B")).toBe("false");

    fireEvent.click(screen.getByText("B"));

    await waitFor(() => expect(pressed("B")).toBe("true"));
    expect(screen.queryByText("Answer not saved. Tap it again.")).not.toBeInTheDocument();
  });

  it("on question 33 the hint names Next again", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState({ current_index: 32 }));

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Frage 33?")).toBeInTheDocument());

    expect(screen.getByText("Select an answer, then tap Next.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Finish exam" })).not.toBeInTheDocument();
  });

  it("disables Previous on the first question", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState());

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());

    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
  });

  it("on an earlier question says the answer is saved; no Return to question button shows", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(
      activeState({ current_index: 2, answers: { "0": 1, "1": 0 } }),
    );
    const returnButton = () => screen.queryByRole("button", { name: /Return to question/ });

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Question 3 / 33")).toBeInTheDocument());
    expect(screen.queryByText("Answer saved. You can change it.")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Previous" }));

    expect(screen.getByText("Question 2 / 33")).toBeInTheDocument();
    expect(screen.getByText("Answer saved. You can change it.")).toBeInTheDocument();
    expect(screen.queryByText("Select an answer, then tap Next.")).not.toBeInTheDocument();
    expect(returnButton()).not.toBeInTheDocument();

    for (const name of ["Previous", "Next", "Next", "Next", "Previous", "Previous", "Previous"]) {
      fireEvent.click(screen.getByRole("button", { name }));
      expect(returnButton()).not.toBeInTheDocument();
    }
    expect(screen.getByText("Question 1 / 33")).toBeInTheDocument();
  });

  it("a changed answer replaces only that question's answer and the count does not go down", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(
      activeState({ current_index: 2, answers: { "0": 1, "1": 0 } }),
    );
    vi.mocked(submitExamAnswer).mockResolvedValue({ session_id: 7, answers: { "0": 3, "1": 0 } });

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Question 3 / 33")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "Previous" }));
    fireEvent.click(screen.getByRole("button", { name: "Previous" }));
    expect(pressed("B")).toBe("true");

    fireEvent.click(screen.getByText("D"));

    expect(submitExamAnswer).toHaveBeenCalledWith("x", 7, 0, 3);
    await waitFor(() => expect(pressed("D")).toBe("true"));
    expect(pressed("B")).toBe("false");
    expect(screen.getByText("2 answered")).toBeInTheDocument();
    expect(screen.getByText("Answer saved. You can change it.")).toBeInTheDocument();
  });

  // --- review screen and Submit --------------------------------------------

  const openReview = async (overrides: Partial<ExamActiveState> = {}) => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState({ current_index: 32, ...overrides }));
    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Frage 33?")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByTestId("exam-overview")).toBeInTheDocument();
  };

  it("answering question 33 does not finish; Next there opens the review screen", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(
      activeState({ current_index: 32, answers: answeredAllBut(32) }),
    );
    vi.mocked(submitExamAnswer).mockResolvedValue({ session_id: 7, answers: answeredAllBut() });

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Question 33 / 33")).toBeInTheDocument());

    fireEvent.click(screen.getByText("A"));

    await waitFor(() => expect(screen.getByText("33 answered")).toBeInTheDocument());
    expect(screen.queryByTestId("exam-result")).not.toBeInTheDocument();
    expect(finishExam).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByTestId("exam-overview")).toBeInTheDocument();
    expect(finishExam).not.toHaveBeenCalled();
  });

  it("the review screen lists all 33 questions in exam order with number, German preview and answered status", async () => {
    await openReview({ answers: { "0": 1, "5": 2 } });

    expect(screen.getByText("Exam simulation")).toBeInTheDocument();
    expect(screen.getByTitle("Time left")).toHaveTextContent(/^(59:5\d|60:00)$/);
    expect(screen.getByText("2 of 33 answered")).toBeInTheDocument();
    expect(screen.queryByText(/Question \d+ \/ 33/)).not.toBeInTheDocument();
    expect(document.querySelector(".exam-progress__bar-fill")).toHaveStyle({ width: "6%" });
    const rows = screen.getAllByTestId("exam-overview-row");
    expect(rows).toHaveLength(33);
    expect(rows.map((r) => within(r).getByText(/^Frage \d+\?$/).textContent)).toEqual(
      Array.from({ length: 33 }, (_, i) => `Frage ${i + 1}?`),
    );
    expect(within(rows[0]).getByText("1")).toBeInTheDocument();
    expect(within(rows[0]).getByText("Answered")).toBeInTheDocument();
    expect(within(rows[1]).getByText("2")).toBeInTheDocument();
    expect(within(rows[1]).getByText("Not answered")).toHaveClass("exam-overview__status--unanswered");
    expect(within(rows[5]).getByText("Answered")).not.toHaveClass("exam-overview__status--unanswered");
    expect(screen.getAllByText("Not answered")).toHaveLength(31);
    // No correctness on the review screen.
    expect(screen.queryByText(/correct|wrong/i)).not.toBeInTheDocument();
  });

  it("a tap on a row opens that question; Previous/Next still work; Back to review returns to the list", async () => {
    await openReview({ answers: { "0": 1 } });

    fireEvent.click(screen.getAllByTestId("exam-overview-row")[5]);

    expect(screen.queryByTestId("exam-overview")).not.toBeInTheDocument();
    expect(screen.getByText("Question 6 / 33")).toBeInTheDocument();
    expect(screen.getByText("Frage 6?")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByText("Question 7 / 33")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Previous" }));
    fireEvent.click(screen.getByRole("button", { name: "Previous" }));
    expect(screen.getByText("Question 5 / 33")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Back to review" }));

    expect(screen.getByTestId("exam-overview")).toBeInTheDocument();
    expect(screen.getAllByTestId("exam-overview-row")).toHaveLength(33);
  });

  describe("scroll position", () => {
    let scrollTo: ReturnType<typeof vi.spyOn>;
    const setScrollY = (y: number) => Object.defineProperty(window, "scrollY", { value: y, configurable: true });

    beforeEach(() => {
      scrollTo = vi.spyOn(window, "scrollTo").mockImplementation(() => {});
      setScrollY(0);
    });

    afterEach(() => {
      scrollTo.mockRestore();
      setScrollY(0);
    });

    it("Previous and Next show the new question from the top", async () => {
      vi.mocked(fetchExamState).mockResolvedValue(activeState({ current_index: 3 }));
      render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
      await waitFor(() => expect(screen.getByText("Frage 4?")).toBeInTheDocument());

      scrollTo.mockClear();
      fireEvent.click(screen.getByRole("button", { name: "Next" }));
      expect(scrollTo).toHaveBeenLastCalledWith(0, 0);

      scrollTo.mockClear();
      fireEvent.click(screen.getByRole("button", { name: "Previous" }));
      expect(scrollTo).toHaveBeenLastCalledWith(0, 0);
    });

    it("a row tap opens its question from the top; Back to review restores the list position", async () => {
      await openReview();

      setScrollY(1200);
      scrollTo.mockClear();
      fireEvent.click(screen.getAllByTestId("exam-overview-row")[29]);
      expect(screen.getByText("Question 30 / 33")).toBeInTheDocument();
      expect(scrollTo).toHaveBeenLastCalledWith(0, 0);

      setScrollY(0);
      fireEvent.click(screen.getByRole("button", { name: "Next" }));
      scrollTo.mockClear();
      fireEvent.click(screen.getByRole("button", { name: "Back to review" }));
      expect(screen.getByTestId("exam-overview")).toBeInTheDocument();
      expect(scrollTo).toHaveBeenLastCalledWith(0, 1200);
    });

    it("the result opens from the top after Submit from a scrolled review list", async () => {
      vi.mocked(finishExam).mockResolvedValue({
        finished: true, score: 20, passed: true, pass_mark: 17, question_count: 33, weakest: [],
      });
      await openReview({ answers: answeredAllBut() });

      setScrollY(3000);
      scrollTo.mockClear();
      fireEvent.click(screen.getByRole("button", { name: "Submit" }));

      await waitFor(() => expect(screen.getByTestId("exam-result")).toBeInTheDocument());
      expect(scrollTo).toHaveBeenLastCalledWith(0, 0);
    });

    it("the result opens from the top when time runs out on a scrolled review list", async () => {
      vi.useFakeTimers();
      try {
        const now = new Date("2024-01-01T00:00:00.000Z");
        vi.setSystemTime(now);
        const expiresAt = new Date(now.getTime() + 3000).toISOString();
        vi.mocked(fetchExamState)
          .mockResolvedValueOnce(activeState({ current_index: 32, expires_at: expiresAt }))
          .mockResolvedValueOnce({
            active: false,
            last_result: { finished: true, score: 4, passed: false, pass_mark: 17, question_count: 33, weakest: [] },
          });
        render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
        await act(async () => {
          await vi.advanceTimersByTimeAsync(0);
        });
        fireEvent.click(screen.getByRole("button", { name: "Next" }));
        setScrollY(3000);
        scrollTo.mockClear();

        await act(async () => {
          await vi.advanceTimersByTimeAsync(3000);
        });

        expect(screen.getByTestId("exam-result")).toBeInTheDocument();
        expect(scrollTo).toHaveBeenLastCalledWith(0, 0);
      } finally {
        vi.useRealTimers();
      }
    });

    it("after Back to review, Next on question 33 opens the list from the top, not at the saved position", async () => {
      await openReview();
      setScrollY(1200);
      fireEvent.click(screen.getAllByTestId("exam-overview-row")[29]);
      setScrollY(0);
      fireEvent.click(screen.getByRole("button", { name: "Back to review" }));
      setScrollY(1200); // the restored list position
      fireEvent.click(screen.getAllByTestId("exam-overview-row")[32]);
      setScrollY(0);
      expect(screen.getByText("Question 33 / 33")).toBeInTheDocument();

      scrollTo.mockClear();
      fireEvent.click(screen.getByRole("button", { name: "Next" }));

      expect(screen.getByTestId("exam-overview")).toBeInTheDocument();
      expect(scrollTo).toHaveBeenLastCalledWith(0, 0);
    });

    it("Next on question 33 shows the review list from the top", async () => {
      vi.mocked(fetchExamState).mockResolvedValue(activeState({ current_index: 32 }));
      render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
      await waitFor(() => expect(screen.getByText("Frage 33?")).toBeInTheDocument());

      setScrollY(400);
      scrollTo.mockClear();
      fireEvent.click(screen.getByRole("button", { name: "Next" }));
      expect(scrollTo).toHaveBeenLastCalledWith(0, 0);
    });
  });

  it("shows no Back to review before the review screen is reached", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState({ current_index: 31 }));

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Frage 32?")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "Next" }));

    expect(screen.getByText("Question 33 / 33")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Back to review" })).not.toBeInTheDocument();
  });

  it("Back to review survives Leave and resume of the same exam; a new exam starts without it", async () => {
    await openReview();
    fireEvent.click(screen.getByRole("button", { name: "Back" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Leave exam" }));
    cleanup();

    vi.mocked(fetchExamState).mockResolvedValue(activeState({ current_index: 4 }));
    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Question 5 / 33")).toBeInTheDocument());
    expect(screen.getByRole("button", { name: "Back to review" })).toBeInTheDocument();
    cleanup();

    vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: null });
    vi.mocked(startExam).mockResolvedValue(activeState({ session_id: 8 }));
    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "Start exam" }));
    await waitFor(() => expect(screen.getByText("Question 1 / 33")).toBeInTheDocument());
    expect(screen.queryByRole("button", { name: "Back to review" })).not.toBeInTheDocument();
  });

  it("the review screen and Back to review work when the device storage throws", async () => {
    const getItem = vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("SecurityError");
    });
    const setItem = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("QuotaExceededError");
    });
    try {
      await openReview();
      fireEvent.click(screen.getAllByTestId("exam-overview-row")[0]);
      expect(screen.getByText("Question 1 / 33")).toBeInTheDocument();
      fireEvent.click(screen.getByRole("button", { name: "Back to review" }));
      expect(screen.getByTestId("exam-overview")).toBeInTheDocument();
      expect(setItem).toHaveBeenCalled();
    } finally {
      getItem.mockRestore();
      setItem.mockRestore();
    }
  });

  it("on the review screen a row whose answer failed to save says so", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState({ current_index: 32 }));
    vi.mocked(submitExamAnswer).mockRejectedValue(new TypeError("Failed to fetch"));
    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Frage 33?")).toBeInTheDocument());
    fireEvent.click(screen.getByText("B"));
    await waitFor(() => expect(screen.getByText("Answer not saved. Tap it again.")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: "Next" }));

    const rows = screen.getAllByTestId("exam-overview-row");
    expect(within(rows[32]).getByText("Not saved")).toHaveClass("exam-overview__status--not-saved");
    expect(within(rows[32]).queryByText("Not answered")).not.toBeInTheDocument();
    expect(within(rows[31]).getByText("Not answered")).toBeInTheDocument();
  });

  it("Submit with unanswered questions asks first; No stays on the review screen, Yes shows the result", async () => {
    vi.mocked(finishExam).mockResolvedValue({
      finished: true, score: 15, passed: false, pass_mark: 17, question_count: 33, weakest: [],
    });
    await openReview({ answers: answeredAllBut(3, 10, 20) });

    fireEvent.click(screen.getByRole("button", { name: "Submit" }));
    const dialog = screen.getByRole("dialog");
    expect(
      within(dialog).getByText("Do you want to finish the test? You have not answered all questions."),
    ).toBeInTheDocument();

    fireEvent.click(within(dialog).getByRole("button", { name: "No" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByTestId("exam-overview")).toBeInTheDocument();
    expect(finishExam).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Submit" }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Yes" }));

    expect(finishExam).toHaveBeenCalledWith("x", 7);
    await waitFor(() => expect(screen.getByTestId("exam-result")).toBeInTheDocument());
    expect(screen.getByText("15/33")).toBeInTheDocument();
  });

  it("Submit waits for an answer still being saved", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(
      activeState({ current_index: 32, answers: answeredAllBut(32) }),
    );
    let resolveAnswer!: (value: { session_id: number; answers: Record<string, number> }) => void;
    vi.mocked(submitExamAnswer).mockReturnValue(new Promise((resolve) => (resolveAnswer = resolve)));
    vi.mocked(finishExam).mockResolvedValue({
      finished: true, score: 33, passed: true, pass_mark: 17, question_count: 33, weakest: [],
    });

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Frage 33?")).toBeInTheDocument());
    fireEvent.click(screen.getByText("A"));
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    fireEvent.click(screen.getByRole("button", { name: "Submit" }));

    expect(screen.getByRole("button", { name: "Submit" })).toBeDisabled();
    expect(finishExam).not.toHaveBeenCalled();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    await act(async () => resolveAnswer({ session_id: 7, answers: answeredAllBut() }));
    fireEvent.click(screen.getByRole("button", { name: "Submit" }));

    expect(finishExam).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(screen.getByTestId("exam-result")).toBeInTheDocument());
  });

  it("when time runs out on the review screen, the result shows", async () => {
    vi.useFakeTimers();
    try {
      const now = new Date("2024-01-01T00:00:00.000Z");
      vi.setSystemTime(now);
      const expiresAt = new Date(now.getTime() + 3000).toISOString();
      vi.mocked(fetchExamState)
        .mockResolvedValueOnce(activeState({ current_index: 32, expires_at: expiresAt }))
        .mockResolvedValueOnce({
          active: false,
          last_result: { finished: true, score: 4, passed: false, pass_mark: 17, question_count: 33, weakest: [] },
        });

      render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
      await act(async () => {
        await vi.advanceTimersByTimeAsync(0);
      });
      fireEvent.click(screen.getByRole("button", { name: "Next" }));
      expect(screen.getByTestId("exam-overview")).toBeInTheDocument();

      await act(async () => {
        await vi.advanceTimersByTimeAsync(3000);
      });

      expect(screen.getByTestId("exam-result")).toBeInTheDocument();
      expect(screen.getByText("4/33")).toBeInTheDocument();
      expect(finishExam).not.toHaveBeenCalled();
    } finally {
      vi.useRealTimers();
    }
  });

  // Renders an exam with every question answered and submits it from the review screen.
  async function finishWith(result: ExamResultPayload, uiLang = "en") {
    vi.mocked(fetchExamState).mockResolvedValue(
      activeState({ current_index: 32, answers: answeredAllBut() }),
    );
    vi.mocked(finishExam).mockResolvedValue(result);
    const view = render(<ExamScreen initData="x" uiLang={uiLang} onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Frage 33?")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: STRINGS[uiLang as Lang].nextButton }));
    fireEvent.click(screen.getByRole("button", { name: STRINGS[uiLang as Lang].examSubmitButton }));
    await waitFor(() => expect(screen.getByTestId("exam-result")).toBeInTheDocument());
    return view;
  }

  it("Submit with all questions answered shows the result at once (score, passed, weakest)", async () => {
    await finishWith({
      finished: true,
      score: 20,
      passed: true,
      pass_mark: 17,
      question_count: 33,
      weakest: [{ scope: "general", catalog_number: 12, topic: null }],
    });

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByText("20/33")).toBeInTheDocument();
    expect(screen.getByText("✅ Passed")).toBeInTheDocument();
    expect(screen.getByText("General #12")).toBeInTheDocument(); // QA #19: localized scope
  });

  it.each([
    ["en", "+6 more"],
    ["ru", "+ещё 6"], // same wording as the bot's result card
  ])("says how many missed questions the capped result list leaves out (%s)", async (uiLang, more) => {
    // QA 2026-10-02 #8: 16 wrong, 10 listed, no "+6 more".
    await finishWith(
      {
        finished: true,
        score: 17,
        passed: true,
        pass_mark: 17,
        question_count: 33,
        weakest: Array.from({ length: 10 }, (_, i) => ({
          scope: "general",
          catalog_number: i + 1,
          topic: null,
        })),
      },
      uiLang,
    );

    expect(screen.getByText(more)).toBeInTheDocument();
  });

  it("renders the last result via GET /state on a 410 (finished/expired)", async () => {
    vi.mocked(fetchExamState)
      .mockResolvedValueOnce(activeState())
      .mockResolvedValueOnce({
        active: false,
        last_result: { finished: true, score: 18, passed: true, pass_mark: 17, question_count: 33, weakest: [] },
      });
    vi.mocked(submitExamAnswer).mockRejectedValue(new ApiError(410, { detail: "exam expired" }));

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());

    fireEvent.click(screen.getByText("A"));

    await waitFor(() => expect(screen.getByTestId("exam-result")).toBeInTheDocument());
    expect(screen.getByText("18/33")).toBeInTheDocument();
  });

  it("renders the last result via GET /state when Submit gets a 410", async () => {
    vi.mocked(fetchExamState)
      .mockResolvedValueOnce(activeState({ current_index: 32, answers: answeredAllBut() }))
      .mockResolvedValueOnce({
        active: false,
        last_result: { finished: true, score: 21, passed: true, pass_mark: 17, question_count: 33, weakest: [] },
      });
    vi.mocked(finishExam).mockRejectedValue(new ApiError(410, { detail: "exam already finished" }));

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Frage 33?")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    fireEvent.click(screen.getByRole("button", { name: "Submit" }));

    await waitFor(() => expect(screen.getByTestId("exam-result")).toBeInTheDocument());
    expect(screen.getByText("21/33")).toBeInTheDocument();
  });

  it("has no back-to-dashboard action on the result screen", async () => {
    await finishWith({ finished: true, score: 10, passed: false, pass_mark: 17, question_count: 33, weakest: [] });

    expect(screen.queryByText("Back to dashboard")).not.toBeInTheDocument();
  });

  // --- review entry (issue #22) -------------------------------------------

  it("shows a review-mistakes button on the result screen when there are missed questions, and it enters the review flow", async () => {
    vi.mocked(fetchExamReview).mockResolvedValue({
      items: [
        {
          question: { ...examQuestion(0), catalog_number: 12, text_de: "Missed question?" },
          chosen_index: 1,
          correct_index: 0,
          explanation: null,
        },
      ],
    });
    await finishWith({
      finished: true,
      score: 20,
      passed: true,
      pass_mark: 17,
      question_count: 33,
      weakest: [{ scope: "general", catalog_number: 12, topic: null }],
    });

    fireEvent.click(screen.getByText("Review mistakes"));

    await waitFor(() => expect(screen.getByTestId("exam-review")).toBeInTheDocument());
    expect(screen.getByText("Missed question?")).toBeInTheDocument();
  });

  it("does not show a review-mistakes button on a perfect-score result", async () => {
    await finishWith({ finished: true, score: 33, passed: true, pass_mark: 17, question_count: 33, weakest: [] });

    expect(screen.queryByText("Review mistakes")).not.toBeInTheDocument();
  });

  it("shows the review-mistakes button on the timeout last_result path too", async () => {
    // The countdown/an in-flight answer discovers the exam already finished
    // (expired), and the result comes from GET /state's `last_result`.
    vi.mocked(fetchExamState)
      .mockResolvedValueOnce(activeState())
      .mockResolvedValueOnce({
        active: false,
        last_result: {
          finished: true,
          score: 10,
          passed: false,
          pass_mark: 17,
          question_count: 33,
          weakest: [{ scope: "general", catalog_number: 3, topic: null }],
        },
      });
    vi.mocked(submitExamAnswer).mockRejectedValue(new ApiError(410, { detail: "exam expired" }));

    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());

    fireEvent.click(screen.getByText("A"));

    await waitFor(() => expect(screen.getByTestId("exam-result")).toBeInTheDocument());
    expect(screen.getByText("Review mistakes")).toBeInTheDocument();
  });

  // --- countdown-zero resync -----------------------------------------------

  it("resyncs once per expires_at on countdown-zero, retries every 5s while active without replacing the shown exam, then lands on the result screen once the server confirms the exam ended", async () => {
    vi.useFakeTimers();
    try {
      const now = new Date("2024-01-01T00:00:00.000Z");
      vi.setSystemTime(now);

      // Already expired at mount, so the countdown effect's first tick()
      // fires the zero-sync check immediately.
      const expiresAt = new Date(now.getTime() - 1000).toISOString();
      const original = activeState({ expires_at: expiresAt });
      // A still-active response must not replace what is shown (it could
      // drop a selection that is still in flight).
      const stillActive = activeState({ expires_at: expiresAt, current_index: 5 });
      const finished = {
        active: false as const,
        last_result: { finished: true as const, score: 12, passed: false, pass_mark: 17, question_count: 33, weakest: [] },
      };

      vi.mocked(fetchExamState)
        .mockResolvedValueOnce(original) // initial mount fetch
        .mockResolvedValueOnce(stillActive) // zero-sync check: still active
        .mockResolvedValueOnce(finished); // retry ~5s later: exam is over

      render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);

      await act(async () => {
        await vi.advanceTimersByTimeAsync(0);
      });

      expect(screen.getByText("Frage 1?")).toBeInTheDocument();
      expect(fetchExamState).toHaveBeenCalledTimes(2);

      await act(async () => {
        await vi.advanceTimersByTimeAsync(4000);
      });
      expect(fetchExamState).toHaveBeenCalledTimes(2);
      expect(screen.getByText("Frage 1?")).toBeInTheDocument();

      await act(async () => {
        await vi.advanceTimersByTimeAsync(1000);
      });
      expect(fetchExamState).toHaveBeenCalledTimes(3);
      expect(screen.getByTestId("exam-result")).toBeInTheDocument();
      expect(screen.getByText("12/33")).toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });

  it("shows no progress circles on the active exam, the review screen, the result or the mistakes review", async () => {
    vi.mocked(fetchExamReview).mockResolvedValue({
      items: [{ question: examQuestion(0), chosen_index: 1, correct_index: 0, explanation: null }],
    });
    const circles = () => document.querySelectorAll(".progress-circles");
    vi.mocked(fetchExamState).mockResolvedValue(
      activeState({ current_index: 32, answers: answeredAllBut() }),
    );
    vi.mocked(finishExam).mockResolvedValue({
      finished: true,
      score: 20,
      passed: true,
      pass_mark: 17,
      question_count: 33,
      weakest: [{ scope: "general", catalog_number: 1, topic: null }],
    });
    render(<ExamScreen initData="x" uiLang="en" onExit={noop} />);

    await waitFor(() => expect(screen.getByText("Frage 33?")).toBeInTheDocument());
    expect(circles()).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(circles()).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "Submit" }));
    await waitFor(() => expect(screen.getByTestId("exam-result")).toBeInTheDocument());
    expect(circles()).toHaveLength(0);
    fireEvent.click(screen.getByText("Review mistakes"));
    await waitFor(() => expect(screen.getByTestId("exam-review")).toBeInTheDocument());
    expect(screen.getByText("Frage 1?")).toBeInTheDocument();
    expect(circles()).toHaveLength(0);
  });

  // --- leave confirmation (Telegram Back) ----------------------------------

  describe("Telegram Back", () => {
    const backHandlers = new Set<() => void>();
    const pressBack = () => act(() => [...backHandlers].forEach((h) => h()));

    beforeEach(() => {
      backHandlers.clear();
      window.Telegram = {
        WebApp: {
          BackButton: {
            show: vi.fn(),
            hide: vi.fn(),
            onClick: (h: () => void) => backHandlers.add(h),
            offClick: (h: () => void) => backHandlers.delete(h),
          },
        } as never,
      };
    });

    afterEach(() => {
      delete (window as { Telegram?: unknown }).Telegram;
    });

    it("leaves the introduction at once", async () => {
      vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: null });
      const onExit = vi.fn();
      render(<ExamScreen initData="x" uiLang="en" onExit={onExit} />);
      await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());

      pressBack();

      expect(onExit).toHaveBeenCalledTimes(1);
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });

    it("asks before leaving an active exam; Keep returns to the same question", async () => {
      vi.mocked(fetchExamState).mockResolvedValue(activeState());
      const onExit = vi.fn();
      render(<ExamScreen initData="x" uiLang="en" onExit={onExit} />);
      await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());
      fireEvent.click(screen.getByRole("button", { name: "Next" }));
      fireEvent.click(screen.getByRole("button", { name: "Next" }));

      pressBack();

      const dialog = screen.getByRole("dialog");
      expect(within(dialog).getByText("Leave this exam?")).toBeInTheDocument();
      expect(
        within(dialog).getByText(
          "Your answers are saved, but the timer will keep running. You can resume before time runs out.",
        ),
      ).toBeInTheDocument();
      expect(onExit).not.toHaveBeenCalled();

      fireEvent.click(within(dialog).getByRole("button", { name: "Keep taking exam" }));

      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
      expect(screen.getByText("Question 3 / 33")).toBeInTheDocument();
      expect(onExit).not.toHaveBeenCalled();
    });

    it("Leave exam leaves without finishing it, so the timer keeps running", async () => {
      vi.mocked(fetchExamState).mockResolvedValue(activeState());
      const onExit = vi.fn();
      render(<ExamScreen initData="x" uiLang="en" onExit={onExit} />);
      await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());

      pressBack();
      fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Leave exam" }));

      expect(onExit).toHaveBeenCalledTimes(1);
      expect(finishExam).not.toHaveBeenCalled();
      expect(submitExamAnswer).not.toHaveBeenCalled();
    });

    it("a second Back while the dialog is open keeps the exam", async () => {
      vi.mocked(fetchExamState).mockResolvedValue(activeState());
      const onExit = vi.fn();
      render(<ExamScreen initData="x" uiLang="en" onExit={onExit} />);
      await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());

      pressBack();
      pressBack();

      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
      expect(screen.getByText("Frage 1?")).toBeInTheDocument();
      expect(onExit).not.toHaveBeenCalled();
    });

    it("closes the Leave dialog when the exam ends under it; Back on the result then leaves", async () => {
      vi.mocked(fetchExamState)
        .mockResolvedValueOnce(activeState())
        .mockResolvedValueOnce({ active: false, last_result: lastResult });
      let rejectAnswer!: (error: unknown) => void;
      vi.mocked(submitExamAnswer).mockReturnValue(new Promise((_, reject) => (rejectAnswer = reject)));
      const onExit = vi.fn();
      render(<ExamScreen initData="x" uiLang="en" onExit={onExit} />);
      await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());
      fireEvent.click(screen.getByText("A"));
      pressBack();
      expect(screen.getByRole("dialog")).toBeInTheDocument();

      await act(async () => rejectAnswer(new ApiError(410, { detail: "exam expired" })));

      await waitFor(() => expect(screen.getByTestId("exam-result")).toBeInTheDocument());
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
      pressBack();
      expect(onExit).toHaveBeenCalledTimes(1);
    });

    it("on the review screen opens the leave dialog", async () => {
      vi.mocked(fetchExamState).mockResolvedValue(activeState({ current_index: 32 }));
      const onExit = vi.fn();
      render(<ExamScreen initData="x" uiLang="en" onExit={onExit} />);
      await waitFor(() => expect(screen.getByText("Frage 33?")).toBeInTheDocument());
      fireEvent.click(screen.getByRole("button", { name: "Next" }));

      pressBack();

      expect(within(screen.getByRole("dialog")).getByText("Leave this exam?")).toBeInTheDocument();
      expect(onExit).not.toHaveBeenCalled();
      fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Keep taking exam" }));
      expect(screen.getByTestId("exam-overview")).toBeInTheDocument();
    });

    it("Back closes the Submit pop-up and stays on the review screen", async () => {
      vi.mocked(fetchExamState).mockResolvedValue(
        activeState({ current_index: 32, answers: answeredAllBut(0) }),
      );
      const onExit = vi.fn();
      render(<ExamScreen initData="x" uiLang="en" onExit={onExit} />);
      await waitFor(() => expect(screen.getByText("Frage 33?")).toBeInTheDocument());
      fireEvent.click(screen.getByRole("button", { name: "Next" }));
      fireEvent.click(screen.getByRole("button", { name: "Submit" }));
      expect(screen.getByRole("dialog")).toBeInTheDocument();

      pressBack();

      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
      expect(screen.getByTestId("exam-overview")).toBeInTheDocument();
      expect(onExit).not.toHaveBeenCalled();
      expect(finishExam).not.toHaveBeenCalled();
    });

    it("leaves the result screen at once", async () => {
      vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: lastResult });
      const onExit = vi.fn();
      render(<ExamScreen initData="x" uiLang="en" onExit={onExit} />);
      await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());
      fireEvent.click(screen.getByText("View last result"));

      pressBack();

      expect(onExit).toHaveBeenCalledTimes(1);
    });
  });

  it("shows an in-page Back button when Telegram has none; in an active exam it asks first", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState());
    const onExit = vi.fn();
    render(<ExamScreen initData="x" uiLang="en" onExit={onExit} />);
    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: "Back" }));

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(onExit).not.toHaveBeenCalled();
  });
});
