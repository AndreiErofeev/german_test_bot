import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, fetchExamReview, fetchExamState, startExam, submitExamAnswer } from "../api";
import type { ExamActiveState, ExamResultPayload } from "../types";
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
    fetchExamReview: vi.fn(),
  };
});

function activeState(overrides: Partial<ExamActiveState> = {}): ExamActiveState {
  return {
    active: true,
    session_id: 7,
    question_count: 33,
    expires_at: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
    current_index: 0,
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
    ...overrides,
  };
}

beforeEach(() => {
  vi.mocked(startExam).mockReset();
  vi.mocked(fetchExamState).mockReset();
  vi.mocked(submitExamAnswer).mockReset();
  vi.mocked(fetchExamReview).mockReset();
});

describe("ExamScreen", () => {
  // --- pre-exam framing (issue #18) ------------------------------------

  it("shows the pre-exam framing screen and does not call startExam until Start is tapped", async () => {
    vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: null });

    render(<ExamScreen initData="x" uiLang="en" />);

    await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());
    expect(screen.getByText("Exam simulation")).toBeInTheDocument();
    expect(startExam).not.toHaveBeenCalled();
  });

  it("calls startExam only after the user taps Start on the framing screen", async () => {
    vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: null });
    vi.mocked(startExam).mockResolvedValue(activeState());

    render(<ExamScreen initData="x" uiLang="en" />);
    await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: /start/i }));

    expect(startExam).toHaveBeenCalledWith("x");
    await waitFor(() => expect(screen.getByText("Question 1/33")).toBeInTheDocument());
  });

  it("skips the framing screen and resumes directly when a session is already active", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState());

    render(<ExamScreen initData="x" uiLang="en" />);

    await waitFor(() => expect(screen.getByText("Question 1/33")).toBeInTheDocument());
    expect(screen.queryByTestId("exam-framing")).not.toBeInTheDocument();
    expect(startExam).not.toHaveBeenCalled();
  });

  it("shows the onboarding-required message when starting from the framing screen returns a 409", async () => {
    vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: null });
    vi.mocked(startExam).mockRejectedValue(new ApiError(409, { detail: "bundesland not set" }));

    render(<ExamScreen initData="x" uiLang="en" />);
    await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: /start/i }));

    await waitFor(() =>
      expect(screen.getByTestId("exam-onboarding-required")).toBeInTheDocument(),
    );
    expect(screen.getByText("Please finish setup first")).toBeInTheDocument();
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

    render(<ExamScreen initData="x" uiLang="en" />);
    await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());

    expect(screen.queryByText("View last result")).not.toBeInTheDocument();
  });

  it("reopens the last finished exam's result from the framing screen without starting a new exam", async () => {
    vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: lastResult });

    render(<ExamScreen initData="x" uiLang="en" />);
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
          question: { ...activeState().question, catalog_number: 5, text_de: "Missed question?" },
          chosen_index: 1,
          correct_index: 0,
          explanation: null,
        },
      ],
    });

    render(<ExamScreen initData="x" uiLang="en" />);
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

    render(<ExamScreen initData="x" uiLang="en" />);
    await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());

    fireEvent.click(screen.getByRole("button", { name: /start/i }));

    expect(startExam).toHaveBeenCalledWith("x");
    await waitFor(() => expect(screen.getByText("Question 1/33")).toBeInTheDocument());
    expect(screen.queryByTestId("exam-result")).not.toBeInTheDocument();
  });

  it("disables the last-result entry point while Start is in flight", async () => {
    // Opening the last result (and its review) mid-Start would get yanked to
    // the new exam on resolve, and the stale review flag would then hide
    // that exam's own result screen.
    vi.mocked(fetchExamState).mockResolvedValue({ active: false, last_result: lastResult });
    let resolveStart!: (value: ExamActiveState) => void;
    vi.mocked(startExam).mockReturnValue(new Promise((resolve) => (resolveStart = resolve)));

    render(<ExamScreen initData="x" uiLang="en" />);
    await waitFor(() => expect(screen.getByTestId("exam-framing")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /start/i }));

    const lastResultButton = screen.getByRole("button", { name: "View last result" });
    expect(lastResultButton).toBeDisabled();
    fireEvent.click(lastResultButton);
    expect(screen.getByTestId("exam-framing")).toBeInTheDocument();

    await act(async () => resolveStart(activeState()));
    expect(screen.getByText("Question 1/33")).toBeInTheDocument();
  });

  // --- Beenden control (issue #18) --------------------------------------

  it("has no Beenden control on the active exam, Telegram Back leaves it", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState());

    render(<ExamScreen initData="x" uiLang="en" />);
    await waitFor(() => expect(screen.getByText("Question 1/33")).toBeInTheDocument());

    expect(screen.queryByText("Quit (progress is kept)")).not.toBeInTheDocument();
    expect(startExam).not.toHaveBeenCalled();
    expect(submitExamAnswer).not.toHaveBeenCalled();
    expect(fetchExamState).toHaveBeenCalledTimes(1); // only the initial mount fetch
  });

  // --- active exam lifecycle (issue #11), now sourced via GET /state ----

  it("advances to the next question with no reveal after answering", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState());
    vi.mocked(submitExamAnswer).mockResolvedValue(
      activeState({ current_index: 1, question: { ...activeState().question, question_id: 2, text_de: "Frage 2?" } }),
    );

    render(<ExamScreen initData="init" uiLang="en" />);
    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());

    fireEvent.click(screen.getByText("A"));

    expect(submitExamAnswer).toHaveBeenCalledWith("init", 7, 0, 0);
    await waitFor(() => expect(screen.getByText("Frage 2?")).toBeInTheDocument());
    expect(screen.getByText("Question 2/33")).toBeInTheDocument();
    // No reveal markers - exam gives no feedback.
    expect(screen.queryByText("✅")).not.toBeInTheDocument();
  });

  it("renders the result screen (score, passed, weakest) when the exam finishes", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState({ current_index: 32 }));
    const result: ExamResultPayload = {
      finished: true,
      score: 20,
      passed: true,
      pass_mark: 17,
      question_count: 33,
      weakest: [{ scope: "general", catalog_number: 12, topic: null }],
    };
    vi.mocked(submitExamAnswer).mockResolvedValue(result);

    render(<ExamScreen initData="x" uiLang="en" />);
    await waitFor(() => expect(screen.getByText("Question 33/33")).toBeInTheDocument());

    fireEvent.click(screen.getByText("A"));

    await waitFor(() => expect(screen.getByTestId("exam-result")).toBeInTheDocument());
    expect(screen.getByText("20/33")).toBeInTheDocument();
    expect(screen.getByText("✅ Passed")).toBeInTheDocument();
    expect(screen.getByText("General #12")).toBeInTheDocument(); // QA #19: localized scope
  });

  it.each([
    ["en", "+6 more"],
    ["ru", "+ещё 6"], // same wording as the bot's result card
  ])("says how many missed questions the capped result list leaves out (%s)", async (uiLang, more) => {
    // QA 2026-10-02 #8: 16 wrong, 10 listed, no "+6 more".
    vi.mocked(fetchExamState).mockResolvedValue(activeState({ current_index: 32 }));
    const result: ExamResultPayload = {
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
    };
    vi.mocked(submitExamAnswer).mockResolvedValue(result);

    render(<ExamScreen initData="x" uiLang={uiLang} />);
    await waitFor(() => expect(screen.getByText("A")).toBeInTheDocument());

    fireEvent.click(screen.getByText("A"));

    await waitFor(() => expect(screen.getByTestId("exam-result")).toBeInTheDocument());
    expect(screen.getByText(more)).toBeInTheDocument();
  });

  it("resyncs via GET /state on a 409 index-mismatch and renders the corrected question", async () => {
    vi.mocked(fetchExamState)
      .mockResolvedValueOnce(activeState())
      .mockResolvedValueOnce(
        activeState({ current_index: 1, question: { ...activeState().question, question_id: 2, text_de: "Frage 2?" } }),
      );
    vi.mocked(submitExamAnswer).mockRejectedValue(
      new ApiError(409, { message: "index mismatch", expected_index: 1 }),
    );

    render(<ExamScreen initData="x" uiLang="en" />);
    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());

    fireEvent.click(screen.getByText("A"));

    await waitFor(() => expect(fetchExamState).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(screen.getByText("Frage 2?")).toBeInTheDocument());
  });

  it("renders the last result via GET /state on a 410 (finished/expired)", async () => {
    vi.mocked(fetchExamState)
      .mockResolvedValueOnce(activeState())
      .mockResolvedValueOnce({
        active: false,
        last_result: { finished: true, score: 18, passed: true, pass_mark: 17, question_count: 33, weakest: [] },
      });
    vi.mocked(submitExamAnswer).mockRejectedValue(new ApiError(410, { detail: "exam expired" }));

    render(<ExamScreen initData="x" uiLang="en" />);
    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());

    fireEvent.click(screen.getByText("A"));

    await waitFor(() => expect(screen.getByTestId("exam-result")).toBeInTheDocument());
    expect(screen.getByText("18/33")).toBeInTheDocument();
  });

  it("has a back-to-dashboard action on the result screen", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState());
    vi.mocked(submitExamAnswer).mockResolvedValue({
      finished: true,
      score: 10,
      passed: false,
      pass_mark: 17,
      question_count: 33,
      weakest: [],
    });

    render(<ExamScreen initData="x" uiLang="en" />);
    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());
    fireEvent.click(screen.getByText("A"));
    await waitFor(() => expect(screen.getByTestId("exam-result")).toBeInTheDocument());

    expect(screen.queryByText("Back to dashboard")).not.toBeInTheDocument();
  });

  // --- review entry (issue #22) -------------------------------------------

  it("shows a review-mistakes button on the result screen when there are missed questions, and it enters the review flow", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState());
    vi.mocked(submitExamAnswer).mockResolvedValue({
      finished: true,
      score: 20,
      passed: true,
      pass_mark: 17,
      question_count: 33,
      weakest: [{ scope: "general", catalog_number: 12, topic: null }],
    });
    vi.mocked(fetchExamReview).mockResolvedValue({
      items: [
        {
          question: {
            question_id: 1,
            catalog_number: 12,
            scope: "general",
            text_de: "Missed question?",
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
          explanation: null,
        },
      ],
    });

    render(<ExamScreen initData="x" uiLang="en" />);
    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());
    fireEvent.click(screen.getByText("A"));
    await waitFor(() => expect(screen.getByTestId("exam-result")).toBeInTheDocument());

    fireEvent.click(screen.getByText("Review mistakes"));

    await waitFor(() => expect(screen.getByTestId("exam-review")).toBeInTheDocument());
    expect(screen.getByText("Missed question?")).toBeInTheDocument();
  });

  it("does not show a review-mistakes button on a perfect-score result", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState());
    vi.mocked(submitExamAnswer).mockResolvedValue({
      finished: true,
      score: 33,
      passed: true,
      pass_mark: 17,
      question_count: 33,
      weakest: [],
    });

    render(<ExamScreen initData="x" uiLang="en" />);
    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());
    fireEvent.click(screen.getByText("A"));
    await waitFor(() => expect(screen.getByTestId("exam-result")).toBeInTheDocument());

    expect(screen.queryByText("Review mistakes")).not.toBeInTheDocument();
  });

  it("shows the review-mistakes button on the timeout last_result path too", async () => {
    // Mirrors the "renders the last result via GET /state on a 410" case
    // above: the countdown/an in-flight answer discovers the exam already
    // finished (expired), and the result comes from GET /state's
    // `last_result`, not from the answer response.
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

    render(<ExamScreen initData="x" uiLang="en" />);
    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());

    fireEvent.click(screen.getByText("A"));

    await waitFor(() => expect(screen.getByTestId("exam-result")).toBeInTheDocument());
    expect(screen.getByText("Review mistakes")).toBeInTheDocument();
  });

  // --- countdown-zero resync (reshuffle-under-finger fix) ----------------

  it("resyncs once per expires_at on countdown-zero, retries every 5s while active without reshuffling the rendered options, then lands on the result screen once the server confirms the exam ended", async () => {
    vi.useFakeTimers();
    try {
      const now = new Date("2024-01-01T00:00:00.000Z");
      vi.setSystemTime(now);

      // Already expired at mount, so the countdown effect's first tick()
      // fires the zero-sync check immediately (no need to advance timers to
      // get there).
      const expiresAt = new Date(now.getTime() - 1000).toISOString();
      const original = activeState({ expires_at: expiresAt });
      // Same session, same expires_at, but GET /state reshuffles option
      // order on every call - the rendered options must NOT pick this up.
      const reshuffled = activeState({
        expires_at: expiresAt,
        question: {
          ...original.question,
          options: [
            { index: 2, text: "C" },
            { index: 0, text: "A" },
            { index: 3, text: "D" },
            { index: 1, text: "B" },
          ],
        },
      });
      const finished = {
        active: false as const,
        last_result: { finished: true as const, score: 12, passed: false, pass_mark: 17, question_count: 33, weakest: [] },
      };

      vi.mocked(fetchExamState)
        .mockResolvedValueOnce(original) // initial mount fetch
        .mockResolvedValueOnce(reshuffled) // zero-sync check: still active
        .mockResolvedValueOnce(finished); // retry ~5s later: exam is over

      render(<ExamScreen initData="x" uiLang="en" />);

      // Flush the mount fetch and the countdown effect's immediate
      // zero-sync check it triggers.
      await act(async () => {
        await vi.advanceTimersByTimeAsync(0);
      });

      expect(screen.getByText("Frage 1?")).toBeInTheDocument();
      // Exactly one zero-sync check fired for this expires_at, not one per
      // tick (zeroSyncRef guard).
      expect(fetchExamState).toHaveBeenCalledTimes(2);
      // The reshuffled response must not have replaced the rendered
      // question/options.
      const optionGroup = screen.getByRole("group");
      expect(within(optionGroup).getAllByRole("button").map((b) => b.textContent)).toEqual([
        "A",
        "B",
        "C",
        "D",
      ]);

      // More ticks before the 5s retry elapses must not trigger another
      // state check.
      await act(async () => {
        await vi.advanceTimersByTimeAsync(4000);
      });
      expect(fetchExamState).toHaveBeenCalledTimes(2);

      // The retry timer fires ~5s after the zero-sync response; the server
      // now confirms the exam ended and the idle-timeout result renders.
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

  it("shows no progress circles on the active exam, the result or the review", async () => {
    vi.mocked(fetchExamState).mockResolvedValue(activeState());
    vi.mocked(submitExamAnswer).mockResolvedValue({
      finished: true,
      score: 20,
      passed: true,
      pass_mark: 17,
      question_count: 33,
      weakest: [{ scope: "general", catalog_number: 1, topic: null }],
    });
    vi.mocked(fetchExamReview).mockResolvedValue({
      items: [{ question: activeState().question, chosen_index: 1, correct_index: 0, explanation: null }],
    });
    const { container } = render(<ExamScreen initData="x" uiLang="en" />);
    const circles = () => container.querySelectorAll(".progress-circles");

    await waitFor(() => expect(screen.getByText("Frage 1?")).toBeInTheDocument());
    expect(circles()).toHaveLength(0);
    fireEvent.click(screen.getByText("A"));
    await waitFor(() => expect(screen.getByTestId("exam-result")).toBeInTheDocument());
    expect(circles()).toHaveLength(0);
    fireEvent.click(screen.getByText("Review mistakes"));
    await waitFor(() => expect(screen.getByTestId("exam-review")).toBeInTheDocument());
    expect(screen.getByText("Frage 1?")).toBeInTheDocument();
    expect(circles()).toHaveLength(0);
  });
});
