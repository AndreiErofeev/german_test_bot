import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { STRINGS } from "../i18n";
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
    render(<QuestionCard question={baseQuestion} strings={STRINGS.en} />);

    expect(screen.getByText("Wie heißt die deutsche Verfassung?")).toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(screen.queryByText(STRINGS.en.translationToggleLabel)).not.toBeInTheDocument();
  });

  it("renders the image when image_url is present", () => {
    render(
      <QuestionCard
        question={{ ...baseQuestion, image_url: "/images/general_021.png" }}
        strings={STRINGS.en}
      />,
    );

    expect(screen.getByRole("img")).toHaveAttribute("src", "/images/general_021.png");
  });

  it("renders a collapsible translation, index-aligned with the German options, only when present", () => {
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
        strings={STRINGS.en}
      />,
    );

    expect(screen.getByText(STRINGS.en.translationToggleLabel)).toBeInTheDocument();
    expect(screen.getByText("What is the German constitution called?")).toBeInTheDocument();
    expect(screen.getByText("Basic Law")).toBeInTheDocument();
    expect(screen.getByText("Statute")).toBeInTheDocument();
  });
});
