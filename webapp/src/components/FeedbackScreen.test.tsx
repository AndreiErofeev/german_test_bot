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
    render(<FeedbackScreen initData="x" uiLang="en" />);

    expect(screen.getByText("Send")).toBeDisabled();

    fireEvent.change(screen.getByPlaceholderText("Your message"), {
      target: { value: "The Why button is broken" },
    });

    expect(screen.getByText("Send")).not.toBeDisabled();
  });

  it("submits trimmed text with the dashboard context and shows the success state", async () => {
    vi.mocked(submitFeedback).mockResolvedValue({ ok: true });

    render(<FeedbackScreen initData="init-data" uiLang="en" />);
    fireEvent.change(screen.getByPlaceholderText("Your message"), {
      target: { value: "  Great app!  " },
    });

    fireEvent.click(screen.getByText("Send"));

    expect(submitFeedback).toHaveBeenCalledWith("init-data", "Great app!", "miniapp:dashboard");
    await waitFor(() => expect(screen.getByTestId("feedback-success")).toBeInTheDocument());
    expect(screen.getByText("Message sent")).toBeInTheDocument();
  });

  it("shows an error message and keeps the form when submission fails", async () => {
    vi.mocked(submitFeedback).mockRejectedValue(new Error("network error"));

    render(<FeedbackScreen initData="x" uiLang="en" />);
    fireEvent.change(screen.getByPlaceholderText("Your message"), {
      target: { value: "hello" },
    });
    fireEvent.click(screen.getByText("Send"));

    await waitFor(() =>
      expect(screen.getByText("Couldn't send your message. Please try again later.")).toBeInTheDocument(),
    );
    expect(screen.getByPlaceholderText("Your message")).toBeInTheDocument();
  });

  it("tells the user that this starts a conversation with support", () => {
    render(<FeedbackScreen initData="x" uiLang="en" />);

    expect(screen.getByTestId("feedback-hint")).toHaveTextContent(
      "You are starting a conversation with support. Ask a question, report a bug, suggest an idea or a partnership. We reply here in the bot chat.",
    );
  });

  it("has no in-page back button", () => {
    render(<FeedbackScreen initData="x" uiLang="en" />);

    expect(screen.queryByText("Back to dashboard")).not.toBeInTheDocument();
  });

  it("renders localized strings for a non-English uiLang", () => {
    render(<FeedbackScreen initData="x" uiLang="de" />);

    expect(screen.getByText("Support")).toBeInTheDocument();
    expect(screen.getByPlaceholderText("Deine Nachricht")).toBeInTheDocument();
    expect(screen.getByText("Senden")).toBeInTheDocument();
  });
});
