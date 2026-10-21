import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { STRINGS } from "../i18n";
import { ExamProgress } from "./ExamProgress";

describe("ExamProgress", () => {
  it("renders the title, the answered count, the 1-based question number and the time left", () => {
    render(<ExamProgress index={4} answered={2} total={33} timeLeft="60:00" strings={STRINGS.en} />);

    expect(screen.getByText("Exam simulation")).toBeInTheDocument();
    expect(screen.getByText("2 answered")).toBeInTheDocument();
    expect(screen.getByText("Question 5 / 33")).toBeInTheDocument();
    expect(screen.getByText("60:00")).toBeInTheDocument();
  });

  it("fills the progress bar proportionally to answered/total", () => {
    const { container } = render(
      <ExamProgress index={0} answered={16} total={33} timeLeft="30:00" strings={STRINGS.en} />,
    );

    const fill = container.querySelector(".exam-progress__bar-fill") as HTMLElement;
    expect(fill.style.width).toBe("48%"); // round(16/33 * 100)
  });

  it("shows an empty bar before the first answer", () => {
    const { container } = render(
      <ExamProgress index={3} answered={0} total={33} timeLeft="60:00" strings={STRINGS.en} />,
    );

    const fill = container.querySelector(".exam-progress__bar-fill") as HTMLElement;
    expect(fill.style.width).toBe("0%");
  });
});
