import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMarks, unmarkQuestion } from "../api";
import type { MarksResponse } from "../types";
import { MarkedScreen } from "./MarkedScreen";

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, fetchMarks: vi.fn(), unmarkQuestion: vi.fn() };
});

const noop = () => {};

const marksResponse: MarksResponse = {
  marks: [
    { question_id: 1, catalog_number: 5, scope: "general", text_de: "Erste Frage?" },
    { question_id: 2, catalog_number: 3, scope: "BY", text_de: "Zweite Frage?" },
  ],
};

beforeEach(() => {
  vi.mocked(fetchMarks).mockReset();
  vi.mocked(unmarkQuestion).mockReset();
});

describe("MarkedScreen", () => {
  it("loads and renders the marked questions", async () => {
    vi.mocked(fetchMarks).mockResolvedValue(marksResponse);

    render(<MarkedScreen initData="init-data" uiLang="en" onExit={noop} />);

    expect(screen.getByText("Loading…")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText(/Erste Frage\?/)).toBeInTheDocument());
    expect(fetchMarks).toHaveBeenCalledWith("init-data");
    expect(screen.getByText(/Zweite Frage\?/)).toBeInTheDocument();
    expect(screen.getByText(/General #5/)).toBeInTheDocument(); // QA #19: localized scope
    expect(screen.getByText(/BY #3/)).toBeInTheDocument();
    expect(screen.getAllByText("Unmark")).toHaveLength(2);
  });

  it("shows the empty state when nothing is marked", async () => {
    vi.mocked(fetchMarks).mockResolvedValue({ marks: [] });

    render(<MarkedScreen initData="init-data" uiLang="en" onExit={noop} />);

    await waitFor(() => expect(screen.getByText("No marked questions yet.")).toBeInTheDocument());
  });

  it("shows an error notice when the fetch fails", async () => {
    vi.mocked(fetchMarks).mockRejectedValue(new Error("network error"));

    render(<MarkedScreen initData="init-data" uiLang="en" onExit={noop} />);

    await waitFor(() => expect(screen.getByText("Couldn't load dashboard")).toBeInTheDocument());
  });

  it("removes an item from the list once unmarked", async () => {
    vi.mocked(fetchMarks).mockResolvedValue(marksResponse);
    vi.mocked(unmarkQuestion).mockResolvedValue({ marked: false });

    render(<MarkedScreen initData="init-data" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByTestId("unmark-1")).toBeInTheDocument());

    fireEvent.click(screen.getByTestId("unmark-1"));

    expect(unmarkQuestion).toHaveBeenCalledWith("init-data", 1);
    await waitFor(() => expect(screen.queryByText(/Erste Frage\?/)).not.toBeInTheDocument());
    expect(screen.getByText(/Zweite Frage\?/)).toBeInTheDocument();
  });

  it("leaves the list unchanged when the unmark request fails", async () => {
    vi.mocked(fetchMarks).mockResolvedValue(marksResponse);
    vi.mocked(unmarkQuestion).mockRejectedValue(new Error("network error"));

    render(<MarkedScreen initData="init-data" uiLang="en" onExit={noop} />);
    await waitFor(() => expect(screen.getByTestId("unmark-1")).toBeInTheDocument());

    fireEvent.click(screen.getByTestId("unmark-1"));

    await waitFor(() => expect(unmarkQuestion).toHaveBeenCalled());
    expect(screen.getByText(/Erste Frage\?/)).toBeInTheDocument();
  });

  it("calls onExit when the back button is clicked", async () => {
    vi.mocked(fetchMarks).mockResolvedValue(marksResponse);
    const onExit = vi.fn();

    render(<MarkedScreen initData="init-data" uiLang="en" onExit={onExit} />);
    await waitFor(() => expect(screen.getByText("Back to dashboard")).toBeInTheDocument());

    fireEvent.click(screen.getByText("Back to dashboard"));

    expect(onExit).toHaveBeenCalledTimes(1);
  });
});
