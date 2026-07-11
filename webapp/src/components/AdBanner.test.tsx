import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AdBanner } from "./AdBanner";

describe("AdBanner", () => {
  it("renders nothing when ads are disabled", () => {
    const { container } = render(<AdBanner adsEnabled={false} />);
    expect(container).toBeEmptyDOMElement();
    expect(screen.queryByTestId("ad-banner")).not.toBeInTheDocument();
  });

  it("renders the placeholder container when ads are enabled", () => {
    render(<AdBanner adsEnabled={true} />);
    expect(screen.getByTestId("ad-banner")).toBeInTheDocument();
  });
});
