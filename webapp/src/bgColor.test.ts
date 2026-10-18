import { afterEach, describe, expect, it, vi } from "vitest";
import { BG_COLORS, applyBgColor, contrastRatio, derivedTokens } from "./bgColor";

const TOKEN_VARS = {
  bg: "--app-bg",
  surface: "--app-surface",
  border: "--app-border",
  text: "--app-text",
  hint: "--app-hint",
  accent: "--app-accent",
  accentText: "--app-accent-text",
  statusLearned: "--app-status-learned",
  statusProgress: "--app-status-progress",
  statusUnseen: "--app-status-unseen",
  statusWrong: "--app-status-wrong",
  tint: "--app-tint",
  track: "--app-track",
} as const;

const rootVar = (name: string) => document.documentElement.style.getPropertyValue(name);

afterEach(() => {
  for (const name of Object.values(TOKEN_VARS)) document.documentElement.style.removeProperty(name);
  document.documentElement.style.removeProperty("color-scheme");
  delete (window as { Telegram?: unknown }).Telegram;
  delete document.documentElement.dataset.scheme;
});

describe("contrastRatio", () => {
  it("matches the WCAG reference values", () => {
    expect(contrastRatio("#000000", "#ffffff")).toBeCloseTo(21, 1);
    expect(contrastRatio("#777777", "#ffffff")).toBeCloseTo(4.48, 1);
  });
});

const SHADES = BG_COLORS.flatMap((color) =>
  (["light", "dark"] as const).map((scheme) => ({ key: color.key, scheme, tokens: color[scheme] })),
);

describe("BG_COLORS tokens", () => {
  it.each(SHADES)("$key/$scheme: text >= 4.5:1 and hint >= 3:1 on page and on surface", ({ tokens }) => {
    for (const ground of [tokens.bg, tokens.surface]) {
      expect(contrastRatio(tokens.text, ground)).toBeGreaterThanOrEqual(4.5);
      expect(contrastRatio(tokens.hint, ground)).toBeGreaterThanOrEqual(3);
    }
  });

  it.each(SHADES)("$key/$scheme: button text >= 4.5:1 on the accent, accent as link text >= 4.5:1", ({ tokens }) => {
    expect(contrastRatio(tokens.accentText, tokens.accent)).toBeGreaterThanOrEqual(4.5);
    for (const ground of [tokens.bg, tokens.surface]) {
      expect(contrastRatio(tokens.accent, ground)).toBeGreaterThanOrEqual(4.5);
    }
  });

  it.each(SHADES)("$key/$scheme: accent text >= 4.5:1 on the tinted pill, which stands apart from page and surface", ({ tokens }) => {
    const { tint } = derivedTokens(tokens);
    expect(contrastRatio(tokens.accent, tint)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(tint, tokens.bg)).toBeGreaterThanOrEqual(1.03);
    expect(contrastRatio(tint, tokens.surface)).toBeGreaterThanOrEqual(1.03);
  });

  it.each(SHADES)("$key/$scheme: progress track is visible on the page", ({ tokens }) => {
    expect(contrastRatio(derivedTokens(tokens).track, tokens.bg)).toBeGreaterThanOrEqual(1.5);
  });

  it.each(SHADES)("$key/$scheme: Home and tab bar - progress fill and dial arc stand out from the track", ({ tokens }) => {
    expect(contrastRatio(tokens.accent, derivedTokens(tokens).track)).toBeGreaterThanOrEqual(3);
    expect(contrastRatio(tokens.accent, tokens.border)).toBeGreaterThanOrEqual(3);
    expect(contrastRatio(tokens.border, tokens.bg)).toBeGreaterThanOrEqual(1.1);
  });

  it.each(SHADES)("$key/$scheme: Home and tab bar - inactive labels >= 3:1 on the bar, Exam button text >= 4.5:1 on its fill", ({ tokens }) => {
    expect(contrastRatio(tokens.hint, tokens.bg)).toBeGreaterThanOrEqual(3);
    expect(contrastRatio(tokens.bg, tokens.text)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(tokens.text, derivedTokens(tokens).tint)).toBeGreaterThanOrEqual(4.5);
  });

  it.each(SHADES)("$key/$scheme: status dots >= 3:1 on the page and on a row, and tell apart", ({ tokens }) => {
    const dots = [tokens.statusLearned, tokens.statusProgress, tokens.statusUnseen];
    for (const dot of dots) {
      for (const ground of [tokens.bg, tokens.surface]) {
        expect(contrastRatio(dot, ground)).toBeGreaterThanOrEqual(3);
      }
    }
    expect(new Set(dots).size).toBe(3);
  });

  it.each(SHADES)("$key/$scheme: progress circles (green, red, grey) >= 3:1 on the page and on a row, and tell apart", ({ tokens }) => {
    const circles = [tokens.statusLearned, tokens.statusWrong, tokens.statusUnseen];
    for (const circle of circles) {
      for (const ground of [tokens.bg, tokens.surface]) {
        expect(contrastRatio(circle, ground)).toBeGreaterThanOrEqual(3);
      }
    }
    expect(new Set(circles).size).toBe(3);
  });

  it.each(SHADES)("$key/$scheme: surface stands apart from the page", ({ tokens }) => {
    expect(contrastRatio(tokens.surface, tokens.bg)).toBeGreaterThanOrEqual(1.08);
  });

  it.each(BG_COLORS.filter((c) => c.key !== "graphite"))(
    "$key light page is visibly tinted, not near-white",
    ({ light }) => {
      expect(contrastRatio(light.bg, "#ffffff")).toBeGreaterThanOrEqual(1.06);
    },
  );

  it("has a Graphite colour that is a dark page with light text in both schemes", () => {
    const graphite = BG_COLORS.find((c) => c.key === "graphite")!;
    for (const tokens of [graphite.light, graphite.dark]) {
      expect(contrastRatio(tokens.bg, "#000000")).toBeLessThan(2);
      expect(contrastRatio(tokens.text, "#ffffff")).toBeLessThan(1.3);
    }
  });
});

describe("applyBgColor", () => {
  const cream = BG_COLORS.find((c) => c.key === "cream")!;
  const graphite = BG_COLORS.find((c) => c.key === "graphite")!;

  function expectTokens(base: (typeof BG_COLORS)[number]["light"]) {
    const tokens = { ...base, ...derivedTokens(base) };
    for (const [field, name] of Object.entries(TOKEN_VARS)) {
      expect(rootVar(name)).toBe(tokens[field as keyof typeof TOKEN_VARS]);
    }
  }

  it("sets every token of the light shade on a light scheme", () => {
    window.Telegram = { WebApp: { colorScheme: "light" } as never };
    applyBgColor("cream");
    expectTokens(cream.light);
    expect(document.documentElement.dataset.scheme).toBe("light");
  });

  it("sets every token of the dark shade when Telegram reports a dark scheme", () => {
    window.Telegram = { WebApp: { colorScheme: "dark" } as never };
    applyBgColor("cream");
    expectTokens(cream.dark);
    expect(document.documentElement.style.colorScheme).toBe("dark");
  });

  it("follows the text colour of the Telegram theme over colorScheme", () => {
    window.Telegram = {
      WebApp: { colorScheme: "dark", themeParams: { text_color: "#000000" } } as never,
    };
    applyBgColor("cream");
    expect(rootVar("--app-bg")).toBe(cream.light.bg);

    window.Telegram = {
      WebApp: { colorScheme: "light", themeParams: { text_color: "#ffffff" } } as never,
    };
    applyBgColor("cream");
    expect(rootVar("--app-bg")).toBe(cream.dark.bg);
    expect(document.documentElement.dataset.scheme).toBe("dark");
  });

  it("marks Graphite as a dark page also in a light Telegram theme", () => {
    window.Telegram = { WebApp: { colorScheme: "light" } as never };
    applyBgColor("graphite");
    expectTokens(graphite.light);
    expect(document.documentElement.dataset.scheme).toBe("dark");
    expect(document.documentElement.style.colorScheme).toBe("dark");
  });

  it("records the scheme on the root element, also for Default", () => {
    window.Telegram = { WebApp: { colorScheme: "dark" } as never };
    applyBgColor(null);
    expect(document.documentElement.dataset.scheme).toBe("dark");
  });

  it("removes every token for null (Default) and for an unknown key", () => {
    applyBgColor("cream");
    applyBgColor(null);
    for (const name of Object.values(TOKEN_VARS)) expect(rootVar(name)).toBe("");
    expect(document.documentElement.style.colorScheme).toBe("");
    applyBgColor("cream");
    applyBgColor("teal");
    for (const name of Object.values(TOKEN_VARS)) expect(rootVar(name)).toBe("");
  });
});

describe("applyBgColor and the Telegram chrome", () => {
  const mint = BG_COLORS.find((c) => c.key === "mint")!;

  function installWebApp(version: string) {
    const webApp = {
      colorScheme: "light",
      version,
      isVersionAtLeast: (v: string) => {
        const [a, b] = [version, v].map((s) => s.split(".").map(Number));
        return a[0] !== b[0] ? a[0] > b[0] : (a[1] ?? 0) >= (b[1] ?? 0);
      },
      setHeaderColor: vi.fn(),
      setBackgroundColor: vi.fn(),
      setBottomBarColor: vi.fn(),
    };
    window.Telegram = { WebApp: webApp as never };
    return webApp;
  }

  it("paints header, background and bottom bar with the page colour", () => {
    const webApp = installWebApp("8.0");
    applyBgColor("mint");
    expect(webApp.setHeaderColor).toHaveBeenLastCalledWith(mint.light.bg);
    expect(webApp.setBackgroundColor).toHaveBeenLastCalledWith(mint.light.bg);
    expect(webApp.setBottomBarColor).toHaveBeenLastCalledWith(mint.light.bg);
  });

  it("gives the chrome back to the Telegram theme for Default", () => {
    const webApp = installWebApp("8.0");
    applyBgColor("mint");
    applyBgColor(null);
    expect(webApp.setHeaderColor).toHaveBeenLastCalledWith("bg_color");
    expect(webApp.setBackgroundColor).toHaveBeenLastCalledWith("bg_color");
    expect(webApp.setBottomBarColor).toHaveBeenLastCalledWith("bottom_bar_bg_color");
  });

  it("leaves the chrome alone for Default when no colour was painted before", () => {
    const webApp = installWebApp("8.0");
    applyBgColor(null); // restores the chrome if an earlier test painted it
    webApp.setHeaderColor.mockClear();
    webApp.setBackgroundColor.mockClear();
    webApp.setBottomBarColor.mockClear();

    applyBgColor(null);

    expect(webApp.setHeaderColor).not.toHaveBeenCalled();
    expect(webApp.setBackgroundColor).not.toHaveBeenCalled();
    expect(webApp.setBottomBarColor).not.toHaveBeenCalled();
  });

  it("calls the chrome setters as methods of WebApp", () => {
    const painted: Record<string, string> = {};
    window.Telegram = {
      WebApp: {
        colorScheme: "light",
        isVersionAtLeast: () => true,
        setHeaderColor(this: { header?: string }, color: string) {
          painted.header = color;
          this.header = color;
        },
      } as never,
    };
    applyBgColor("mint");
    expect(painted.header).toBe(mint.light.bg);
    expect((window.Telegram.WebApp as unknown as { header?: string }).header).toBe(mint.light.bg);
  });

  it("still paints the rest of the chrome when one call throws", () => {
    const webApp = installWebApp("8.0");
    webApp.setHeaderColor.mockImplementation(() => {
      throw new Error("WebAppMethodUnsupported");
    });

    expect(() => applyBgColor("mint")).not.toThrow();
    expect(webApp.setBackgroundColor).toHaveBeenLastCalledWith(mint.light.bg);
    expect(webApp.setBottomBarColor).toHaveBeenLastCalledWith(mint.light.bg);
  });

  it("skips the bottom bar before Bot API 7.10 and a hex header before 6.9", () => {
    const webApp = installWebApp("6.2");
    applyBgColor("mint");
    expect(webApp.setBackgroundColor).toHaveBeenLastCalledWith(mint.light.bg);
    expect(webApp.setHeaderColor).not.toHaveBeenCalled();
    expect(webApp.setBottomBarColor).not.toHaveBeenCalled();
  });

  it("calls nothing on a client older than 6.1 or without the methods", () => {
    const webApp = installWebApp("6.0");
    applyBgColor("mint");
    expect(webApp.setHeaderColor).not.toHaveBeenCalled();
    expect(webApp.setBackgroundColor).not.toHaveBeenCalled();
    expect(webApp.setBottomBarColor).not.toHaveBeenCalled();

    window.Telegram = { WebApp: { colorScheme: "light" } as never };
    expect(() => applyBgColor("mint")).not.toThrow();
  });
});
