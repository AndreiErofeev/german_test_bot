// Mini App page background colours (Settings > Color). Each key has a light
// and a dark shade; the shade is picked from Telegram's colour scheme.
// Contrast of every shade against the fallback text colours in styles.css
// (#111111 light, #f5f5f5 dark) is >= 4.5:1, asserted in bgColor.test.ts.

export const BG_COLORS = [
  { key: "cream", light: "#fdf6e3", dark: "#3a3426" },
  { key: "mint", light: "#dff3e6", dark: "#1f3a2c" },
  { key: "sky", light: "#dcecf8", dark: "#1d3347" },
  { key: "lavender", light: "#e9e2f5", dark: "#2f2a45" },
  { key: "rose", light: "#f8e1e6", dark: "#44262f" },
] as const;

function isDarkScheme(): boolean {
  const scheme = window.Telegram?.WebApp?.colorScheme;
  if (scheme) return scheme === "dark";
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false;
}

// The shade of one colour for the current colour scheme.
export function bgShade(color: (typeof BG_COLORS)[number]): string {
  return isDarkScheme() ? color.dark : color.light;
}

// Sets (or, for null/unknown = Default, clears) the --app-bg override that
// styles.css puts on the body; without it the Telegram theme background shows.
export function applyBgColor(key: string | null): void {
  const color = BG_COLORS.find((c) => c.key === key);
  const root = document.documentElement.style;
  if (!color) {
    root.removeProperty("--app-bg");
    return;
  }
  root.setProperty("--app-bg", bgShade(color));
}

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
