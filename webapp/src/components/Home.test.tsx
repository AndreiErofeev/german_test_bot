import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { DashboardResponse } from "../types";
import { Home } from "./Home";

const noop = () => {};

const baseData: DashboardResponse = {
  ui_lang: "en",
  readiness: 0.83,
  streak_days: 4,
  due_count: 12,
  pool_size: 310,
  mastery: [],
  weakest_questions: [],
  has_attempts: true,
  explored_count: 53,
  bundesland: "BY",
  marked_count: 5,
  bg_color: null,
};

function renderHome(data: Partial<DashboardResponse> = {}, handlers: Partial<Record<string, () => void>> = {}) {
  return render(
    <Home
      data={{ ...baseData, ...data }}
      onStartPractice={handlers.onStartPractice ?? noop}
      onStartExam={handlers.onStartExam ?? noop}
      onOpenSettings={handlers.onOpenSettings ?? noop}
      onOpenDue={handlers.onOpenDue ?? noop}
      onOpenFeedback={handlers.onOpenFeedback ?? noop}
    />,
  );
}

describe("Home", () => {
  it("shows the title, the three circles and the explored progress", () => {
    renderHome();

    expect(screen.getByText("Your preparation")).toBeInTheDocument();
    expect(screen.getByTestId("home-readiness")).toHaveTextContent("83%Readiness");
    expect(screen.getByTestId("home-streak")).toHaveTextContent("4Day streak");
    expect(screen.getByTestId("home-due")).toHaveTextContent("12Review due");
    expect(screen.getByText("Questions explored")).toBeInTheDocument();
    expect(screen.getByText("53 / 310")).toBeInTheDocument();
    expect(screen.getByText("17% explored · 257 questions still to discover")).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "53");
  });

  it("shows 0% readiness before the first attempt", () => {
    renderHome({ has_attempts: false, readiness: 0.4, due_count: 0, explored_count: 0 });

    expect(screen.getByTestId("home-readiness")).toHaveTextContent("0%Readiness");
    expect(screen.getByText("0 / 310")).toBeInTheDocument();
  });

  it("renders the German texts for a German user", () => {
    renderHome({ ui_lang: "de" });

    expect(screen.getByText("Deine Vorbereitung")).toBeInTheDocument();
    expect(screen.getByText("12 Fragen zur Wiederholung fällig")).toBeInTheDocument();
  });

  it("opens the reviews-due screen from the review row and the due circle", () => {
    const onOpenDue = vi.fn();
    const onStartPractice = vi.fn();
    renderHome({}, { onOpenDue, onStartPractice });

    expect(screen.getByText("12 questions due for review")).toBeInTheDocument();
    expect(screen.getByText("Open your review queue")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("home-review"));
    fireEvent.click(screen.getByTestId("home-due"));

    expect(onOpenDue).toHaveBeenCalledTimes(2);
    expect(onStartPractice).not.toHaveBeenCalled();
  });

  it("starts practice from Practice and the exam from Exam", () => {
    const onStartPractice = vi.fn();
    const onStartExam = vi.fn();
    renderHome({}, { onStartPractice, onStartExam });

    fireEvent.click(screen.getByRole("button", { name: "Practice" }));
    fireEvent.click(screen.getByRole("button", { name: "Exam" }));

    expect(onStartPractice).toHaveBeenCalledTimes(1);
    expect(onStartExam).toHaveBeenCalledTimes(1);
  });

  it("uses the singular for one due question and hides the row at zero", () => {
    const { rerender } = renderHome({ due_count: 1 });
    expect(screen.getByText("1 question due for review")).toBeInTheDocument();

    rerender(<Home data={{ ...baseData, due_count: 0 }} onStartPractice={noop} onStartExam={noop} onOpenSettings={noop} onOpenDue={noop} onOpenFeedback={noop} />);
    expect(screen.queryByTestId("home-review")).not.toBeInTheDocument();
  });

  it("no longer shows mastery, weakest questions or the text links", () => {
    renderHome();

    expect(screen.queryByText("Overall")).not.toBeInTheDocument();
    expect(screen.queryByTestId("browse-link")).not.toBeInTheDocument();
    expect(screen.queryByTestId("marked-link")).not.toBeInTheDocument();
    expect(screen.queryByTestId("settings-link")).not.toBeInTheDocument();
    expect(screen.queryByTestId("feedback-link")).not.toBeInTheDocument();
  });

  it("renders the ad banner container only when the home slot is on, below the buttons", () => {
    const { container, rerender } = renderHome();
    expect(screen.queryByTestId("ad-banner")).not.toBeInTheDocument();

    rerender(<Home data={{ ...baseData, ads: { home_banner: { text: "Hi", link_url: null, image_url: null } } }} onStartPractice={noop} onStartExam={noop} onOpenSettings={noop} onOpenDue={noop} onOpenFeedback={noop} />);
    const actions = container.querySelector(".home__actions")!;
    expect(actions.compareDocumentPosition(screen.getByTestId("ad-banner"))).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
  });

  it("shows no ad trace when only the practice slot is on", () => {
    const { container } = renderHome({ ads: { practice_banner: { text: "P", link_url: null, image_url: null } } });
    expect(screen.queryByTestId("ad-banner")).not.toBeInTheDocument();
    expect(screen.queryByTestId("ad-label")).not.toBeInTheDocument();
    expect(container.querySelector("img")).toBeNull();
  });

  it("shows the home ad with its text and label", () => {
    renderHome({ ads: { home_banner: { text: "Home ad", link_url: null, image_url: null } } });
    expect(screen.getByText("Home ad")).toBeInTheDocument();
    expect(screen.getByTestId("ad-label")).toHaveTextContent("Ad");
  });

  it("shows a feedback link between the actions and the ad banner", () => {
    const onOpenFeedback = vi.fn();
    const { container } = renderHome({ ads: { home_banner: { text: "Hi", link_url: null, image_url: null } } }, { onOpenFeedback });
    const link = screen.getByTestId("home-feedback-link");

    expect(link).toHaveTextContent("Write to support");
    expect(container.querySelector(".home__actions")!.compareDocumentPosition(link)).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
    expect(link.compareDocumentPosition(screen.getByTestId("ad-banner"))).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    fireEvent.click(link);
    expect(onOpenFeedback).toHaveBeenCalledTimes(1);
  });

  it("nudges to Settings while the Bundesland is unset", () => {
    const onOpenSettings = vi.fn();
    renderHome({ bundesland: null }, { onOpenSettings });

    fireEvent.click(screen.getByTestId("bundesland-nudge"));

    expect(onOpenSettings).toHaveBeenCalledTimes(1);
  });

  it.each([
    [53, 5],
    [1, 1],
    [0, 0],
    [310, 31],
  ])("fills the progress bar proportionally: %i explored of 310 lights %i of 31 segments", (explored, lit) => {
    const { container } = renderHome({ explored_count: explored });

    expect(container.querySelectorAll(".home__segment--on")).toHaveLength(lit);
    expect(container.querySelectorAll(".home__segment")).toHaveLength(31);
  });

  it("clamps explored to the pool size", () => {
    const { container } = renderHome({ explored_count: 400 });

    expect(screen.getByText("310 / 310")).toBeInTheDocument();
    expect(screen.getByText("100% explored · 0 questions still to discover")).toBeInTheDocument();
    expect(container.querySelectorAll(".home__segment--on")).toHaveLength(31);
  });

  it("uses the singular when one question is left to discover", () => {
    renderHome({ explored_count: 309 });

    expect(screen.getByText("100% explored · 1 question still to discover")).toBeInTheDocument();
  });
});
