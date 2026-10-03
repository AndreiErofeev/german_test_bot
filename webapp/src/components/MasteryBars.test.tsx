import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { stringsFor } from "../i18n";
import { MasteryBars } from "./MasteryBars";

describe("MasteryBars", () => {
  // Ticket #28: the bar and the label show the same metric (coverage).
  it("fills the bar by questions seen, matching the label, not by accuracy", () => {
    const { container } = render(
      <MasteryBars
        mastery={[{ topic: null, mastery: 0.5, attempted: 2, total: 310 }]}
        strings={stringsFor("en")}
      />,
    );

    expect(screen.getByText("Questions seen")).toBeInTheDocument();
    expect(screen.getByText("2/310")).toBeInTheDocument();
    const fill = container.querySelector(".mastery__bar-fill") as HTMLElement;
    expect(fill.style.width).toBe("1%");
  });
});
