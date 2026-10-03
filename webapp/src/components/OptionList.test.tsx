import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { QuestionOption } from "../types";
import { OptionList } from "./OptionList";

// Deliberately NOT sorted by catalog index - a real server-shuffled display
// order, e.g. perm "2031".
const shuffledOptions: QuestionOption[] = [
  { index: 2, text: "Option C" },
  { index: 0, text: "Option A" },
  { index: 3, text: "Option D" },
  { index: 1, text: "Option B" },
];

describe("OptionList", () => {
  it("renders options in the exact order they were given (server display order)", () => {
    render(<OptionList options={shuffledOptions} disabled={false} onSelect={() => {}} />);

    const buttons = screen.getAllByRole("button");
    expect(buttons.map((b) => b.textContent)).toEqual(["Option C", "Option A", "Option D", "Option B"]);
  });

  it("calls onSelect with the option's catalog index, not its display position", () => {
    const onSelect = vi.fn();
    render(<OptionList options={shuffledOptions} disabled={false} onSelect={onSelect} />);

    fireEvent.click(screen.getByText("Option A"));

    expect(onSelect).toHaveBeenCalledWith(0);
  });

  it("disables all buttons when disabled is true", () => {
    render(<OptionList options={shuffledOptions} disabled={true} onSelect={() => {}} />);

    for (const button of screen.getAllByRole("button")) {
      expect(button).toBeDisabled();
    }
  });

  it("marks the correct option and the chosen (wrong) option on reveal, in display order", () => {
    render(
      <OptionList
        options={shuffledOptions}
        disabled={true}
        onSelect={() => {}}
        reveal={{ correctIndex: 1, chosenIndex: 3 }}
      />,
    );

    const optionB = screen.getByText("Option B").closest("button")!;
    const optionD = screen.getByText("Option D").closest("button")!;
    const optionA = screen.getByText("Option A").closest("button")!;

    expect(optionB).toHaveTextContent("✅");
    expect(optionD).toHaveTextContent("❌");
    expect(optionA).not.toHaveTextContent("✅");
    expect(optionA).not.toHaveTextContent("❌");
  });

  it("marks only the correct option when the user chose correctly", () => {
    render(
      <OptionList
        options={shuffledOptions}
        disabled={true}
        onSelect={() => {}}
        reveal={{ correctIndex: 0, chosenIndex: 0 }}
      />,
    );

    const optionA = screen.getByText("Option A").closest("button")!;
    expect(optionA).toHaveTextContent("✅");
    expect(optionA).not.toHaveTextContent("❌");
  });

  // issue #31: translations render inline, one per option button. The pairing
  // must be by catalog `.index`, not by array position - `translations` here
  // is deliberately given in catalog order (0,1,2,3) while `shuffledOptions`
  // is in a different, non-identity display order (perm "2031": 2,0,3,1). A
  // naive same-position zip of the two arrays would pair button 0
  // (shuffledOptions[0], index 2, "Option C") with translations[0] (index 0,
  // "Translation A") - wrong. Correct index-based pairing must show
  // "Translation C" on that same button instead.
  const translationsInCatalogOrder: QuestionOption[] = [
    { index: 0, text: "Translation A" },
    { index: 1, text: "Translation B" },
    { index: 2, text: "Translation C" },
    { index: 3, text: "Translation D" },
  ];

  it("pairs each option with its translation by catalog index, not array position", () => {
    render(
      <OptionList
        options={shuffledOptions}
        translations={translationsInCatalogOrder}
        disabled={false}
        onSelect={() => {}}
      />,
    );

    const buttons = screen.getAllByRole("button");
    expect(buttons[0]).toHaveTextContent("Option C");
    expect(buttons[0]).toHaveTextContent("Translation C");
    expect(buttons[1]).toHaveTextContent("Option A");
    expect(buttons[1]).toHaveTextContent("Translation A");
    expect(buttons[2]).toHaveTextContent("Option D");
    expect(buttons[2]).toHaveTextContent("Translation D");
    expect(buttons[3]).toHaveTextContent("Option B");
    expect(buttons[3]).toHaveTextContent("Translation B");
  });

  it("renders with no translation line when translations is omitted (exam usage)", () => {
    render(<OptionList options={shuffledOptions} disabled={false} onSelect={() => {}} />);

    for (const button of screen.getAllByRole("button")) {
      expect(button.querySelector(".option-button__translation")).not.toBeInTheDocument();
    }
  });

  it("renders with no translation line when translations is explicitly null (show_translations off)", () => {
    render(
      <OptionList options={shuffledOptions} translations={null} disabled={false} onSelect={() => {}} />,
    );

    for (const button of screen.getAllByRole("button")) {
      expect(button.querySelector(".option-button__translation")).not.toBeInTheDocument();
    }
  });

  it("skips a translation line that only repeats the option (e.g. a year)", () => {
    // QA 2026-10-02 #18: "1949 / 1949"
    render(
      <OptionList
        options={[
          { index: 0, text: "1949" },
          { index: 1, text: "Bonn" },
        ]}
        translations={[
          { index: 0, text: "1949" },
          { index: 1, text: "Бонн" },
        ]}
        disabled={false}
        onSelect={() => {}}
      />,
    );

    const [year, city] = screen.getAllByRole("button");
    expect(year.querySelector(".option-button__translation")).not.toBeInTheDocument();
    expect(city.querySelector(".option-button__translation")).toHaveTextContent("Бонн");
  });
});
