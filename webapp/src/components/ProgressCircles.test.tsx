import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { stringsFor } from "../i18n";
import { ProgressCircles } from "./ProgressCircles";

const fills = (container: HTMLElement) =>
  [...container.querySelectorAll(".progress-circles__circle")].map((el) =>
    el.classList.contains("progress-circles__circle--correct")
      ? "green"
      : el.classList.contains("progress-circles__circle--wrong")
        ? "red"
        : "grey",
  );

describe("ProgressCircles", () => {
  it.each([
    { streak: 0, lastWrong: false, circles: ["grey", "grey", "grey"], label: "Not started" },
    { streak: 0, lastWrong: true, circles: ["red", "grey", "grey"], label: "Last answer wrong" },
    { streak: 1, lastWrong: false, circles: ["green", "grey", "grey"], label: "1 of 3 correct" },
    { streak: 2, lastWrong: false, circles: ["green", "green", "grey"], label: "2 of 3 correct" },
    { streak: 3, lastWrong: false, circles: ["green", "green", "green"], label: "Learned" },
  ])("streak $streak, last wrong $lastWrong: $circles, labelled '$label'", ({ streak, lastWrong, circles, label }) => {
    const { container } = render(<ProgressCircles streak={streak} lastWrong={lastWrong} strings={stringsFor("en")} />);

    expect(fills(container)).toEqual(circles);
    expect(screen.getByRole("img")).toHaveAccessibleName(label);
  });

  it.each([
    ["de", "2 von 3 richtig"],
    ["ru", "2 из 3 верно"],
    ["tr", "3'te 2 doğru"],
  ])("labels the group in %s", (lang, label) => {
    render(<ProgressCircles streak={2} lastWrong={false} strings={stringsFor(lang)} />);

    expect(screen.getByRole("img")).toHaveAccessibleName(label);
  });
});
