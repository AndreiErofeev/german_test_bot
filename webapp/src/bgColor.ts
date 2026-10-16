// Mini App page background colours (Settings > Color). Each key has a light
// and a dark shade. The shade is the one with more contrast against the
// theme's text colour. Contrast of every shade against the fallback text
// colours in styles.css and the extremes (black, white) is >= 4.5:1, and against
// the fallback hint colours >= 3:1; bgColor.test.ts asserts it.

export const BG_COLORS = [
  { key: "cream", light: "#fdf6e3", dark: "#3a3426" },
  { key: "mint", light: "#dff3e6", dark: "#1f3a2c" },
  { key: "sky", light: "#dcecf8", dark: "#1d3347" },
  { key: "lavender", light: "#e9e2f5", dark: "#2f2a45" },
  { key: "rose", light: "#f8e1e6", dark: "#44262f" },
] as const;

function luminance(hex: string): number {
  const channels = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
}

// WCAG contrast ratio of two #rrggbb colours.
export function contrastRatio(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

// Light or dark: from the theme's text colour when Telegram supplies one
// (light text -> dark scheme), else Telegram's colorScheme, else the OS.
function resolveScheme(): "light" | "dark" {
  const webApp = window.Telegram?.WebApp;
  const text = webApp?.themeParams?.text_color;
  if (text && /^#[0-9a-f]{6}$/i.test(text)) {
    return contrastRatio(text, "#000000") > contrastRatio(text, "#ffffff") ? "dark" : "light";
  }
  if (webApp?.colorScheme) return webApp.colorScheme;
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

// The shade of one colour for the current scheme.
export function bgShade(color: (typeof BG_COLORS)[number]): string {
  return color[resolveScheme()];
}

// Sets (or, for null/unknown = Default, clears) the --app-bg override that
// styles.css puts on the body; without it the Telegram theme background shows.
// Also records the scheme as data-scheme on the root for scheme-keyed CSS.
export function applyBgColor(key: string | null): void {
  const color = BG_COLORS.find((c) => c.key === key);
  const root = document.documentElement;
  root.dataset.scheme = resolveScheme();
  if (!color) {
    root.style.removeProperty("--app-bg");
    return;
  }
  root.style.setProperty("--app-bg", bgShade(color));
}
