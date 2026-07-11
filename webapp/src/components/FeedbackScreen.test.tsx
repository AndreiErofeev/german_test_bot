import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { submitFeedback } from "../api";
import { FeedbackScreen } from "./FeedbackScreen";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, submitFeedback: vi.fn() };
});

beforeEach(() => {
  vi.mocked(submitFeedback).mockReset();
});

describe("FeedbackScreen", () => {
  it("disables submit until text is entered", () => {
    render(<FeedbackScreen initData="x" uiLang="en" onExit={() => {}} />);

    expect(screen.getByText("Send")).toBeDisabled();

    fireEvent.change(screen.getByPlaceholderText("What would you like to tell us?"), {
      target: { value: "The Why button is broken" },
    });

    expect(screen.getByText("Send")).not.toBeDisabled();
  });

  it("submits trimmed text with the dashboard context and shows the success state", async () => {
    vi.mocked(submitFeedback).mockResolvedValue({ ok: true });

    render(<FeedbackScreen initData="init-data" uiLang="en" onExit={() => {}} />);
    fireEvent.change(screen.getByPlaceholderText("What would you like to tell us?"), {
      target: { value: "  Great app!  " },
    });

    fireEvent.click(screen.getByText("Send"));

    expect(submitFeedback).toHaveBeenCalledWith("init-data", "Great app!", "miniapp:dashboard");
    await waitFor(() => expect(screen.getByTestId("feedback-success")).toBeInTheDocument());
    expect(screen.getByText("Thanks!")).toBeInTheDocument();
  });

  it("shows an error message and keeps the form when submission fails", async () => {
    vi.mocked(submitFeedback).mockRejectedValue(new Error("network error"));

    render(<FeedbackScreen initData="x" uiLang="en" onExit={() => {}} />);
    fireEvent.change(screen.getByPlaceholderText("What would you like to tell us?"), {
      target: { value: "hello" },
    });
    fireEvent.click(screen.getByText("Send"));

    await waitFor(() =>
      expect(screen.getByText("Couldn't send your feedback. Please try again later.")).toBeInTheDocument(),
    );
    expect(screen.getByPlaceholderText("What would you like to tell us?")).toBeInTheDocument();
  });

  it("calls onExit when the back button (or success back button) is clicked", async () => {
    const onExit = vi.fn();
    render(<FeedbackScreen initData="x" uiLang="en" onExit={onExit} />);

    fireEvent.click(screen.getByText("Back to dashboard"));
    expect(onExit).toHaveBeenCalledTimes(1);
  });

  it("renders localized strings for a non-English uiLang", () => {
    render(<FeedbackScreen initData="x" uiLang="de" onExit={() => {}} />);

    expect(screen.getByText("Dein Feedback")).toBeInTheDocument();
    expect(screen.getByPlaceholderText("Was möchtest du uns mitteilen?")).toBeInTheDocument();
    expect(screen.getByText("Senden")).toBeInTheDocument();
  });
});
