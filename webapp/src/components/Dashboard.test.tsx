import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { DashboardResponse } from "../types";
import { Dashboard } from "./Dashboard";

const noop = () => {};
const noopOnOpenMarked = () => {};

const baseData: DashboardResponse = {
  ui_lang: "en",
  readiness: 0.83,
  streak_days: 4,
  due_count: 12,
  pool_size: 310,
  mastery: [{ topic: null, mastery: 0.72, attempted: 18, total: 310 }],
  weakest_questions: [{ catalog_number: 5, scope: "general", text_de: "Was ist das?" }],
  ads_enabled: false,
  has_attempts: true,
  bundesland: "BY",
  marked_count: 5,
  bg_color: null,
};

describe("Dashboard", () => {
  it("renders readiness, stats, mastery, and weakest questions in the user's language", () => {
    render(
      <Dashboard
        data={baseData}
        onStartPractice={noop}
        onStartExam={noop}
        onOpenFeedback={noop}
        onOpenSettings={noop}
        onOpenMarked={noopOnOpenMarked}
        onOpenBrowse={noop}
      />,
    );

    expect(screen.getByText("83%")).toBeInTheDocument();
    expect(screen.getByText("Readiness")).toBeInTheDocument();
    expect(screen.getByText("4")).toBeInTheDocument(); // streak
    expect(screen.getByText("12")).toBeInTheDocument(); // due count
    expect(screen.getByText("Overall")).toBeInTheDocument(); // topic=null fallback
    expect(screen.getByText("18/310")).toBeInTheDocument();
    expect(screen.getByText("Was ist das?")).toBeInTheDocument();
    expect(screen.getByText("General #5")).toBeInTheDocument(); // QA #19: localized scope
    expect(screen.queryByTestId("ad-banner")).not.toBeInTheDocument();
  });

  it("renders a topic label and the ad banner when present/enabled", () => {
    render(
      <Dashboard
        data={{
          ...baseData,
          ui_lang: "de",
          mastery: [{ topic: "Grundrechte", mastery: 1, attempted: 2, total: 2 }],
          ads_enabled: true,
        }}
        onStartPractice={noop}
        onStartExam={noop}
        onOpenFeedback={noop}
        onOpenSettings={noop}
        onOpenMarked={noopOnOpenMarked}
        onOpenBrowse={noop}
      />,
    );

    expect(screen.getByText("Grundrechte")).toBeInTheDocument();
    expect(screen.getByTestId("ad-banner")).toBeInTheDocument();
  });

  it("shows the empty-state message when there are no weak questions", () => {
    render(
      <Dashboard
        data={{ ...baseData, weakest_questions: [] }}
        onStartPractice={noop}
        onStartExam={noop}
        onOpenFeedback={noop}
        onOpenSettings={noop}
        onOpenMarked={noopOnOpenMarked}
        onOpenBrowse={noop}
      />,
    );

    expect(screen.getByText("No weak spots yet — keep practicing!")).toBeInTheDocument();
  });

  it("calls onStartPractice/onStartExam when the nav buttons are clicked", () => {
    const onStartPractice = vi.fn();
    const onStartExam = vi.fn();
    render(
      <Dashboard
        data={baseData}
        onStartPractice={onStartPractice}
        onStartExam={onStartExam}
        onOpenFeedback={noop}
        onOpenSettings={noop}
        onOpenMarked={noopOnOpenMarked}
        onOpenBrowse={noop}
      />,
    );

    fireEvent.click(screen.getByText("Practice"));
    fireEvent.click(screen.getByText("Exam"));

    expect(onStartPractice).toHaveBeenCalledTimes(1);
    expect(onStartExam).toHaveBeenCalledTimes(1);
  });

  it("calls onOpenFeedback when the feedback link is clicked", () => {
    const onOpenFeedback = vi.fn();
    render(
      <Dashboard
        data={baseData}
        onStartPractice={noop}
        onStartExam={noop}
        onOpenFeedback={onOpenFeedback}
        onOpenSettings={noop}
        onOpenMarked={noopOnOpenMarked}
        onOpenBrowse={noop}
      />,
    );

    fireEvent.click(screen.getByTestId("feedback-link"));

    expect(onOpenFeedback).toHaveBeenCalledTimes(1);
  });

  it("shows the marked questions entry point with its count and calls onOpenMarked when clicked", () => {
    const onOpenMarked = vi.fn();
    render(
      <Dashboard
        data={baseData}
        onStartPractice={noop}
        onStartExam={noop}
        onOpenFeedback={noop}
        onOpenSettings={noop}
        onOpenMarked={onOpenMarked}
        onOpenBrowse={noop}
      />,
    );

    const link = screen.getByTestId("marked-link");
    expect(link).toHaveTextContent("Marked questions (5)");

    fireEvent.click(link);

    expect(onOpenMarked).toHaveBeenCalledTimes(1);
  });

  it("shows the browse entry point with the pool size and calls onOpenBrowse when clicked", () => {
    const onOpenBrowse = vi.fn();
    render(
      <Dashboard
        data={baseData}
        onStartPractice={noop}
        onStartExam={noop}
        onOpenFeedback={noop}
        onOpenSettings={noop}
        onOpenMarked={noopOnOpenMarked}
        onOpenBrowse={onOpenBrowse}
      />,
    );

    const link = screen.getByTestId("browse-link");
    expect(link).toHaveTextContent("All questions (310)");

    fireEvent.click(link);

    expect(onOpenBrowse).toHaveBeenCalledTimes(1);
  });

  it("calls onOpenSettings when the settings link is clicked", () => {
    const onOpenSettings = vi.fn();
    render(
      <Dashboard
        data={baseData}
        onStartPractice={noop}
        onStartExam={noop}
        onOpenFeedback={noop}
        onOpenSettings={onOpenSettings}
        onOpenMarked={noopOnOpenMarked}
        onOpenBrowse={noop}
      />,
    );

    fireEvent.click(screen.getByTestId("settings-link"));

    expect(onOpenSettings).toHaveBeenCalledTimes(1);
  });

  // --- cold-start empty state + Bundesland nudge (issue #20, UX review F7) ---

  it("shows the readiness percentage hero when the user has attempts", () => {
    render(
      <Dashboard
        data={baseData}
        onStartPractice={noop}
        onStartExam={noop}
        onOpenFeedback={noop}
        onOpenSettings={noop}
        onOpenMarked={noopOnOpenMarked}
        onOpenBrowse={noop}
      />,
    );

    expect(screen.getByText("83%")).toBeInTheDocument();
    expect(screen.queryByTestId("readiness-empty")).not.toBeInTheDocument();
  });

  it("shows an encouraging empty state instead of the readiness hero at zero attempts", () => {
    render(
      <Dashboard
        data={{ ...baseData, has_attempts: false }}
        onStartPractice={noop}
        onStartExam={noop}
        onOpenFeedback={noop}
        onOpenSettings={noop}
        onOpenMarked={noopOnOpenMarked}
        onOpenBrowse={noop}
      />,
    );

    expect(screen.queryByText("83%")).not.toBeInTheDocument();
    expect(screen.getByTestId("readiness-empty")).toBeInTheDocument();
    expect(screen.getByText("No practice yet")).toBeInTheDocument();
    expect(
      screen.getByText("Practice a few questions to unlock your pass-chance estimate."),
    ).toBeInTheDocument();
  });

  it("hides the Bundesland nudge once a Bundesland is set", () => {
    render(
      <Dashboard
        data={baseData}
        onStartPractice={noop}
        onStartExam={noop}
        onOpenFeedback={noop}
        onOpenSettings={noop}
        onOpenMarked={noopOnOpenMarked}
        onOpenBrowse={noop}
      />,
    );

    expect(screen.queryByTestId("bundesland-nudge")).not.toBeInTheDocument();
  });

  it("shows a Bundesland nudge linking to settings when Bundesland is unset", () => {
    const onOpenSettings = vi.fn();
    render(
      <Dashboard
        data={{ ...baseData, bundesland: null }}
        onStartPractice={noop}
        onStartExam={noop}
        onOpenFeedback={noop}
        onOpenSettings={onOpenSettings}
        onOpenMarked={noopOnOpenMarked}
        onOpenBrowse={noop}
      />,
    );

    const nudge = screen.getByTestId("bundesland-nudge");
    expect(nudge).toHaveTextContent("Choose your federal state in Settings for more accurate results.");

    fireEvent.click(nudge);

    expect(onOpenSettings).toHaveBeenCalledTimes(1);
  });
});
