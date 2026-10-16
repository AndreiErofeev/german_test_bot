import { afterEach, describe, expect, it } from "vitest";
import { BG_COLORS, applyBgColor, contrastRatio } from "./bgColor";

// Fallback text colours of src/styles.css (Telegram supplies its own in-app).
const LIGHT_TEXT = "#111111";
const DARK_TEXT = "#f5f5f5";

afterEach(() => {
  document.documentElement.style.removeProperty("--app-bg");
  delete (window as { Telegram?: unknown }).Telegram;
});

describe("contrastRatio", () => {
  it("matches the WCAG reference values", () => {
    expect(contrastRatio("#000000", "#ffffff")).toBeCloseTo(21, 1);
    expect(contrastRatio("#777777", "#ffffff")).toBeCloseTo(4.48, 1);
  });
});

describe("BG_COLORS", () => {
  it.each(BG_COLORS)("$key keeps text readable in light and dark (>= 4.5:1)", ({ light, dark }) => {
    expect(contrastRatio(light, LIGHT_TEXT)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(dark, DARK_TEXT)).toBeGreaterThanOrEqual(4.5);
  });
});

describe("applyBgColor", () => {
  const cream = BG_COLORS.find((c) => c.key === "cream")!;

  it("sets the light shade on a light scheme", () => {
    window.Telegram = { WebApp: { colorScheme: "light" } as never };
    applyBgColor("cream");
    expect(document.documentElement.style.getPropertyValue("--app-bg")).toBe(cream.light);
  });

  it("sets the dark shade when Telegram reports a dark scheme", () => {
    window.Telegram = { WebApp: { colorScheme: "dark" } as never };
    applyBgColor("cream");
    expect(document.documentElement.style.getPropertyValue("--app-bg")).toBe(cream.dark);
  });

  it("removes the override for null (Default) and for an unknown key", () => {
    applyBgColor("cream");
    applyBgColor(null);
    expect(document.documentElement.style.getPropertyValue("--app-bg")).toBe("");
    applyBgColor("cream");
    applyBgColor("teal");
    expect(document.documentElement.style.getPropertyValue("--app-bg")).toBe("");
  });
});
