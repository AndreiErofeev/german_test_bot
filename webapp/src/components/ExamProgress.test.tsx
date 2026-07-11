import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { STRINGS } from "../i18n";
import { ExamProgress } from "./ExamProgress";

describe("ExamProgress", () => {
  it("renders the 1-based question number out of the total, and the time left", () => {
    render(<ExamProgress current={0} total={33} timeLeft="60:00" strings={STRINGS.en} />);

    expect(screen.getByText("Question 1/33")).toBeInTheDocument();
    expect(screen.getByText("60:00")).toBeInTheDocument();
  });

  it("fills the progress bar proportionally to answered/total", () => {
    const { container } = render(
      <ExamProgress current={16} total={33} timeLeft="30:00" strings={STRINGS.en} />,
    );

    const fill = container.querySelector(".exam-progress__bar-fill") as HTMLElement;
    expect(fill.style.width).toBe("48%"); // round(16/33 * 100)
  });

  it("shows an empty bar for the first question", () => {
    const { container } = render(
      <ExamProgress current={0} total={33} timeLeft="60:00" strings={STRINGS.en} />,
    );

    const fill = container.querySelector(".exam-progress__bar-fill") as HTMLElement;
    expect(fill.style.width).toBe("0%");
  });
});
