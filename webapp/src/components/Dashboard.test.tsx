import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { DashboardResponse } from "../types";
import { Dashboard } from "./Dashboard";

const noop = () => {};

const baseData: DashboardResponse = {
  ui_lang: "en",
  readiness: 0.83,
  streak_days: 4,
  due_count: 12,
  pool_size: 310,
  mastery: [{ topic: null, mastery: 0.72, attempted: 18, total: 310 }],
  weakest_questions: [{ catalog_number: 5, scope: "general", text_de: "Was ist das?" }],
  ads_enabled: false,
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
      />,
    );

    expect(screen.getByText("83%")).toBeInTheDocument();
    expect(screen.getByText("Readiness")).toBeInTheDocument();
    expect(screen.getByText("4")).toBeInTheDocument(); // streak
    expect(screen.getByText("12")).toBeInTheDocument(); // due count
    expect(screen.getByText("Overall")).toBeInTheDocument(); // topic=null fallback
    expect(screen.getByText("18/310")).toBeInTheDocument();
    expect(screen.getByText("Was ist das?")).toBeInTheDocument();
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
      />,
    );

    fireEvent.click(screen.getByTestId("feedback-link"));

    expect(onOpenFeedback).toHaveBeenCalledTimes(1);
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
      />,
    );

    fireEvent.click(screen.getByTestId("settings-link"));

    expect(onOpenSettings).toHaveBeenCalledTimes(1);
  });
});
