import { afterEach, describe, expect, it } from "vitest";
import { BG_COLORS, applyBgColor, contrastRatio } from "./bgColor";

// Fallback text colours of src/styles.css (Telegram supplies its own in-app),
// the extremes a theme could use, and the fallback hint colours.
const LIGHT_TEXTS = ["#111111", "#000000"];
const DARK_TEXTS = ["#f5f5f5", "#ffffff"];
const LIGHT_HINT = "#707579";
const DARK_HINT = "#8e8e93";

afterEach(() => {
  document.documentElement.style.removeProperty("--app-bg");
  delete (window as { Telegram?: unknown }).Telegram;
  delete document.documentElement.dataset.scheme;
});

describe("contrastRatio", () => {
  it("matches the WCAG reference values", () => {
    expect(contrastRatio("#000000", "#ffffff")).toBeCloseTo(21, 1);
    expect(contrastRatio("#777777", "#ffffff")).toBeCloseTo(4.48, 1);
  });
});

describe("BG_COLORS", () => {
  it.each(BG_COLORS)("$key keeps text >= 4.5:1 and hints >= 3:1 in light and dark", ({ light, dark }) => {
    for (const text of LIGHT_TEXTS) {
      expect(contrastRatio(light, text)).toBeGreaterThanOrEqual(4.5);
    }
    for (const text of DARK_TEXTS) {
      expect(contrastRatio(dark, text)).toBeGreaterThanOrEqual(4.5);
    }
    expect(contrastRatio(light, LIGHT_HINT)).toBeGreaterThanOrEqual(3);
    expect(contrastRatio(dark, DARK_HINT)).toBeGreaterThanOrEqual(3);
  });

  it.each(BG_COLORS)("$key light shade is visibly tinted, not near-white", ({ light }) => {
    expect(contrastRatio(light, "#ffffff")).toBeGreaterThanOrEqual(1.06);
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

  it("follows the text colour of the Telegram theme over colorScheme", () => {
    window.Telegram = {
      WebApp: { colorScheme: "dark", themeParams: { text_color: "#000000" } } as never,
    };
    applyBgColor("cream");
    expect(document.documentElement.style.getPropertyValue("--app-bg")).toBe(cream.light);

    window.Telegram = {
      WebApp: { colorScheme: "light", themeParams: { text_color: "#ffffff" } } as never,
    };
    applyBgColor("cream");
    expect(document.documentElement.style.getPropertyValue("--app-bg")).toBe(cream.dark);
    expect(document.documentElement.dataset.scheme).toBe("dark");
  });

  it("records the scheme on the root element, also for Default", () => {
    window.Telegram = { WebApp: { colorScheme: "dark" } as never };
    applyBgColor(null);
    expect(document.documentElement.dataset.scheme).toBe("dark");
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
