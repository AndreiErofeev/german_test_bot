import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { QuestionPayload } from "../types";
import { QuestionCard } from "./QuestionCard";

const baseQuestion: QuestionPayload = {
  question_id: 1,
  catalog_number: 1,
  scope: "general",
  text_de: "Wie heißt die deutsche Verfassung?",
  options: [
    { index: 0, text: "Grundgesetz" },
    { index: 1, text: "Satzung" },
  ],
  translation: null,
  image_url: null,
};

describe("QuestionCard", () => {
  it("renders the German text and no image/translation when neither is present", () => {
    render(<QuestionCard question={baseQuestion} />);

    expect(screen.getByText("Wie heißt die deutsche Verfassung?")).toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(document.querySelector("details")).not.toBeInTheDocument();
  });

  it("renders the image when image_url is present", () => {
    render(<QuestionCard question={{ ...baseQuestion, image_url: "/images/general_021.png" }} />);

    expect(screen.getByRole("img")).toHaveAttribute("src", "/images/general_021.png");
  });

  it("renders the translated stem inline beneath the German text, with no expander", () => {
    render(
      <QuestionCard
        question={{
          ...baseQuestion,
          translation: {
            text: "What is the German constitution called?",
            options: [
              { index: 0, text: "Basic Law" },
              { index: 1, text: "Statute" },
            ],
          },
        }}
      />,
    );

    expect(screen.getByText("What is the German constitution called?")).toBeInTheDocument();
    // No <details>/<summary> expander left - the translation is always-on.
    expect(document.querySelector("details")).not.toBeInTheDocument();
    expect(document.querySelector("summary")).not.toBeInTheDocument();
    // The translated options moved to OptionList - QuestionCard no longer
    // renders an <ol> of them.
    expect(screen.queryByText("Basic Law")).not.toBeInTheDocument();
    expect(screen.queryByText("Statute")).not.toBeInTheDocument();
  });
});
