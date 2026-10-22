// Mini App colour themes (Settings > Color). Each key has a light and a dark
// token set; the set is the one that matches the Telegram scheme. Graphite is
// dark in both. styles.css reads the tokens as --app-* variables and falls
// back to the Telegram theme for Default. bgColor.test.ts asserts contrast.

export interface ColorTokens {
  bg: string; // page
  surface: string; // cards, inputs, selects, option buttons
  border: string; // control outlines, progress tracks
  text: string;
  hint: string; // secondary text
  accent: string; // primary buttons, checked toggles, progress fills, links
  accentText: string; // text on the accent
  statusLearned: string; // progress circles: 3:1 on the page and on a row surface
  statusUnseen: string; // drawn as an outline
  statusWrong: string; // progress circle after a wrong answer
  statusUnanswered: string; // exam review "Not answered": 4.5:1 on the page and on a row
}

export const BG_COLORS: readonly { key: string; light: ColorTokens; dark: ColorTokens }[] = [
  {
    key: "cream",
    light: {
      bg: "#f8f1e1",
      surface: "#fffcf5",
      border: "#e6d9bd",
      text: "#2b2418",
      hint: "#76674b",
      accent: "#8a5814",
      accentText: "#ffffff",
      statusLearned: "#257a51",
      statusUnseen: "#898377",
      statusWrong: "#c62f2a",
      statusUnanswered: "#9e5500",
    },
    dark: {
      bg: "#2a251c",
      surface: "#373025",
      border: "#4f4636",
      text: "#f4ede0",
      hint: "#b5a88e",
      accent: "#e0ab55",
      accentText: "#231a09",
      statusLearned: "#4cc38a",
      statusUnseen: "#9a968c",
      statusWrong: "#ff6b6b",
      statusUnanswered: "#ffa733",
    },
  },
  {
    key: "mint",
    light: {
      bg: "#e1f2e7",
      surface: "#f7fcf9",
      border: "#c2e0cd",
      text: "#13291d",
      hint: "#4d6b59",
      accent: "#1b6e4a",
      accentText: "#ffffff",
      statusLearned: "#257a51",
      statusUnseen: "#848276",
      statusWrong: "#c62f2a",
      statusUnanswered: "#9e5500",
    },
    dark: {
      bg: "#16271e",
      surface: "#203529",
      border: "#304d3d",
      text: "#e4f4ea",
      hint: "#95b6a3",
      accent: "#5cc48d",
      accentText: "#0a1f13",
      statusLearned: "#4cc38a",
      statusUnseen: "#9a968c",
      statusWrong: "#ff6b6b",
      statusUnanswered: "#ffa733",
    },
  },
  {
    key: "sky",
    light: {
      bg: "#e0edf9",
      surface: "#f7fbff",
      border: "#c3d9ef",
      text: "#11243a",
      hint: "#4b6178",
      accent: "#1f5f9b",
      accentText: "#ffffff",
      statusLearned: "#257a51",
      statusUnseen: "#817f78",
      statusWrong: "#c62f2a",
      statusUnanswered: "#9e5500",
    },
    dark: {
      bg: "#15222f",
      surface: "#1f2f40",
      border: "#2f455c",
      text: "#e3eef9",
      hint: "#94abc2",
      accent: "#6cb2f2",
      accentText: "#09192a",
      statusLearned: "#4cc38a",
      statusUnseen: "#9a968c",
      statusWrong: "#ff6b6b",
      statusUnanswered: "#ffa733",
    },
  },
  {
    key: "lavender",
    light: {
      bg: "#ebe5f6",
      surface: "#fbf9fe",
      border: "#d5caec",
      text: "#221a36",
      hint: "#625879",
      accent: "#6447ab",
      accentText: "#ffffff",
      statusLearned: "#257a51",
      statusUnseen: "#817b76",
      statusWrong: "#c62f2a",
      statusUnanswered: "#9e5500",
    },
    dark: {
      bg: "#1f1b2e",
      surface: "#2b263f",
      border: "#403959",
      text: "#ede7f8",
      hint: "#aba1c5",
      accent: "#b29cf4",
      accentText: "#170f2c",
      statusLearned: "#4cc38a",
      statusUnseen: "#9a968c",
      statusWrong: "#ff6b6b",
      statusUnanswered: "#ffa733",
    },
  },
  {
    key: "rose",
    light: {
      bg: "#f8e3e8",
      surface: "#fff8fa",
      border: "#eec7d1",
      text: "#3a1820",
      hint: "#7b5460",
      accent: "#9c3454",
      accentText: "#ffffff",
      statusLearned: "#257a51",
      statusUnseen: "#857b72",
      statusWrong: "#c62f2a",
      statusUnanswered: "#9e5500",
    },
    dark: {
      bg: "#2c1a20",
      surface: "#3b242c",
      border: "#573741",
      text: "#f9e5ea",
      hint: "#c69ca8",
      accent: "#ee84a3",
      accentText: "#2a0d16",
      statusLearned: "#4cc38a",
      statusUnseen: "#9a968c",
      statusWrong: "#ff6b6b",
      statusUnanswered: "#ffa733",
    },
  },
  {
    key: "graphite",
    light: {
      bg: "#2c2e33",
      surface: "#42454c",
      border: "#585b64",
      text: "#f2f3f5",
      hint: "#acb0b8",
      accent: "#8ab4f8",
      accentText: "#0f1f3d",
      statusLearned: "#4cc38a",
      statusUnseen: "#9c988e",
      statusWrong: "#ff6b6b",
      statusUnanswered: "#ffa733",
    },
    dark: {
      bg: "#1e1f22",
      surface: "#2b2d31",
      border: "#3f4248",
      text: "#ececee",
      hint: "#9ea1a8",
      accent: "#8ab4f8",
      accentText: "#0f1f3d",
      statusLearned: "#4cc38a",
      statusUnseen: "#9a968c",
      statusWrong: "#ff6b6b",
      statusUnanswered: "#ffa733",
    },
  },
];

const TOKEN_VARS: Record<keyof ColorTokens, string> = {
  bg: "--app-bg",
  surface: "--app-surface",
  border: "--app-border",
  text: "--app-text",
  hint: "--app-hint",
  accent: "--app-accent",
  accentText: "--app-accent-text",
  statusLearned: "--app-status-learned",
  statusUnseen: "--app-status-unseen",
  statusWrong: "--app-status-wrong",
  statusUnanswered: "--app-status-unanswered",
};

const DERIVED_VARS = { tint: "--app-tint", track: "--app-track" };

// Per-channel mix of two #rrggbb colours, like CSS color-mix in srgb.
function mix(a: string, b: string, share: number): string {
  const channel = (hex: string, i: number) => parseInt(hex.slice(i, i + 2), 16);
  return `#${[1, 3, 5]
    .map((i) => Math.round(channel(a, i) * share + channel(b, i) * (1 - share)))
    .map((v) => v.toString(16).padStart(2, "0"))
    .join("")}`;
}

/**
 * Colours derived from a token set: tint (secondary-button fill, accent on
 * surface) and track (progress-bar track, hint on page).
 */
export function derivedTokens(tokens: ColorTokens): { tint: string; track: string } {
  return { tint: mix(tokens.accent, tokens.bg, 0.12), track: mix(tokens.hint, tokens.bg, 0.35) };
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

// A colour is dark when white text on it reads better than black text.
function isDark(hex: string): boolean {
  return contrastRatio(hex, "#ffffff") > contrastRatio(hex, "#000000");
}

// Light or dark: from the theme's text colour when Telegram supplies one
// (light text -> dark scheme), else Telegram's colorScheme, else the OS.
function resolveScheme(): "light" | "dark" {
  const webApp = window.Telegram?.WebApp;
  const text = webApp?.themeParams?.text_color;
  if (text && /^#[0-9a-f]{6}$/i.test(text)) {
    return isDark(text) ? "light" : "dark";
  }
  if (webApp?.colorScheme) return webApp.colorScheme;
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

// The token set of one colour for the current scheme.
export function colorTokens(color: (typeof BG_COLORS)[number]): ColorTokens {
  return color[resolveScheme()];
}

// True while the chrome shows a custom colour, so Default only restores the
// Telegram keys after a custom colour and leaves the chrome alone otherwise.
let chromePainted = false;

// Runs one chrome call; an unsupported call must not stop the others.
function tryCall(call: () => void): void {
  try {
    call();
  } catch {
    // older clients throw WebAppMethodUnsupported or reject the value
  }
}

// Paints the Telegram header, window background and bottom bar. Hex colours
// need Bot API 6.9 for the header and 7.10 for the bottom bar.
function paintChrome(color: string | null): void {
  const webApp = window.Telegram?.WebApp;
  const atLeast = (v: string) => webApp?.isVersionAtLeast?.(v) ?? false;
  if (!webApp || !atLeast("6.1")) return;
  if (color === null && !chromePainted) return;
  chromePainted = color !== null;
  if (color === null || atLeast("6.9")) tryCall(() => webApp.setHeaderColor?.(color ?? "bg_color"));
  tryCall(() => webApp.setBackgroundColor?.(color ?? "bg_color"));
  if (atLeast("7.10")) tryCall(() => webApp.setBottomBarColor?.(color ?? "bottom_bar_bg_color"));
}

/**
 * Applies a colour theme to the whole Mini App.
 *
 * Sets the --app-* token variables on the root element and paints the
 * Telegram chrome. For null or an unknown key (Default) it removes the
 * tokens, so styles.css falls back to the Telegram theme, and gives the
 * chrome back to the theme. Records the effective scheme as data-scheme.
 *
 * @param key colour key from BG_COLORS, or null for Default.
 */
export function applyBgColor(key: string | null): void {
  const color = BG_COLORS.find((c) => c.key === key);
  const root = document.documentElement;
  if (!color) {
    root.dataset.scheme = resolveScheme();
    for (const name of [...Object.values(TOKEN_VARS), ...Object.values(DERIVED_VARS)]) {
      root.style.removeProperty(name);
    }
    root.style.removeProperty("color-scheme");
    paintChrome(null);
    return;
  }
  const tokens = colorTokens(color);
  const scheme = isDark(tokens.bg) ? "dark" : "light";
  root.dataset.scheme = scheme;
  root.style.colorScheme = scheme;
  for (const [field, name] of Object.entries(TOKEN_VARS)) {
    root.style.setProperty(name, tokens[field as keyof ColorTokens]);
  }
  const derived = derivedTokens(tokens);
  root.style.setProperty(DERIVED_VARS.tint, derived.tint);
  root.style.setProperty(DERIVED_VARS.track, derived.track);
  paintChrome(tokens.bg);
}
