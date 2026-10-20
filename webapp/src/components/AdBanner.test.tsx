import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AdBanner } from "./AdBanner";

afterEach(() => {
  delete window.Telegram;
});

const ad = { text: "Learn German fast", link_url: "https://example.com/home", image_url: "/api/ads/home_banner/image/abc" };

describe("AdBanner", () => {
  it("renders nothing when the slot has no ad", () => {
    const { container } = render(<AdBanner ad={undefined} uiLang="en" />);
    expect(container).toBeEmptyDOMElement();
  });

  it.each([
    ["de", "Anzeige"],
    ["en", "Ad"],
    ["ru", "Реклама"],
    ["tr", "Reklam"],
  ])("shows the label in %s", (lang, label) => {
    render(<AdBanner ad={ad} uiLang={lang} />);
    expect(screen.getByTestId("ad-label")).toHaveTextContent(new RegExp(`^${label}$`));
  });

  it("shows the text and the image from the ad", () => {
    render(<AdBanner ad={ad} uiLang="en" />);
    expect(screen.getByText("Learn German fast")).toBeInTheDocument();
    expect(screen.getByRole("img")).toHaveAttribute("src", "/api/ads/home_banner/image/abc");
    expect(screen.queryByText("Sponsored")).not.toBeInTheDocument();
  });

  it("renders text as text, not HTML", () => {
    render(<AdBanner ad={{ ...ad, text: "<b>bold</b>", image_url: null }} uiLang="en" />);
    expect(screen.getByText("<b>bold</b>")).toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });

  it("opens the link with Telegram openLink on tap", () => {
    const openLink = vi.fn();
    window.Telegram = { WebApp: { openLink } as never };
    render(<AdBanner ad={ad} uiLang="en" />);
    fireEvent.click(screen.getByRole("button"));
    expect(openLink).toHaveBeenCalledWith("https://example.com/home");
  });

  it("falls back to window.open without Telegram", () => {
    const open = vi.spyOn(window, "open").mockReturnValue(null);
    render(<AdBanner ad={ad} uiLang="en" />);
    fireEvent.click(screen.getByRole("button"));
    expect(open).toHaveBeenCalledWith("https://example.com/home", "_blank", "noopener");
    open.mockRestore();
  });

  it("is not clickable without a link", () => {
    render(<AdBanner ad={{ ...ad, link_url: null }} uiLang="en" />);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(screen.getByTestId("ad-banner")).toBeInTheDocument();
  });

  it("hides the image if it fails to load", () => {
    render(<AdBanner ad={ad} uiLang="en" />);
    fireEvent.error(screen.getByRole("img"));
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(screen.getByText("Learn German fast")).toBeInTheDocument();
  });

  it("renders nothing when an image-only ad fails to load", () => {
    const { container } = render(<AdBanner ad={{ text: null, link_url: ad.link_url, image_url: ad.image_url }} uiLang="en" />);
    fireEvent.error(container.querySelector("img")!);
    expect(container).toBeEmptyDOMElement();
  });

  it("tries the new image after the image_url changes following a failure", () => {
    const first = { text: null, link_url: null, image_url: "/api/ads/home_banner/image/one" };
    const { container, rerender } = render(<AdBanner ad={first} uiLang="en" />);
    fireEvent.error(container.querySelector("img")!);
    rerender(<AdBanner ad={{ ...first, image_url: "/api/ads/home_banner/image/two" }} uiLang="en" />);
    expect(container.querySelector("img")).toHaveAttribute("src", "/api/ads/home_banner/image/two");
  });
});
