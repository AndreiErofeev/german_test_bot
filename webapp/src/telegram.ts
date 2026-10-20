// Thin wrapper around window.Telegram.WebApp (loaded via the
// telegram-web-app.js script tag in index.html). Outside Telegram the
// script still loads but WebApp is undefined/initData is empty — App.tsx
// uses getInitData() to decide whether to show the dashboard or the
// "open via Telegram" notice.

export interface TelegramThemeParams {
  bg_color?: string;
  text_color?: string;
  hint_color?: string;
  link_color?: string;
  button_color?: string;
  button_text_color?: string;
  secondary_bg_color?: string;
}

export interface TelegramBackButton {
  show: () => void;
  hide: () => void;
  onClick: (handler: () => void) => void;
  offClick: (handler: () => void) => void;
}

export interface TelegramWebApp {
  initData: string;
  themeParams: TelegramThemeParams;
  colorScheme?: "light" | "dark";
  onEvent?: (event: string, handler: () => void) => void;
  offEvent?: (event: string, handler: () => void) => void;
  ready: () => void;
  expand: () => void;
  isVersionAtLeast?: (version: string) => boolean;
  setHeaderColor?: (color: string) => void;
  setBackgroundColor?: (color: string) => void;
  setBottomBarColor?: (color: string) => void;
  BackButton?: TelegramBackButton;
  openLink?: (url: string) => void;
}

declare global {
  interface Window {
    Telegram?: {
      WebApp?: TelegramWebApp;
    };
  }
}

export function getTelegramWebApp(): TelegramWebApp | undefined {
  return window.Telegram?.WebApp;
}

export function getInitData(): string {
  return getTelegramWebApp()?.initData ?? "";
}

// Maps themeParams keys to the CSS custom properties src/styles.css reads
// (with light/dark fallbacks) via var(--tg-theme-x, fallback).
const THEME_VAR_MAP: Record<keyof TelegramThemeParams, string> = {
  bg_color: "--tg-theme-bg-color",
  text_color: "--tg-theme-text-color",
  hint_color: "--tg-theme-hint-color",
  link_color: "--tg-theme-link-color",
  button_color: "--tg-theme-button-color",
  button_text_color: "--tg-theme-button-text-color",
  secondary_bg_color: "--tg-theme-secondary-bg-color",
};

export function applyTelegramTheme(): void {
  const webApp = getTelegramWebApp();
  if (!webApp) return;

  webApp.ready();
  webApp.expand();
  applyThemeVars();
}

// Copies Telegram's themeParams onto the CSS variables; also re-run when
// Telegram reports a theme change.
export function applyThemeVars(): void {
  const webApp = getTelegramWebApp();
  if (!webApp) return;

  const root = document.documentElement.style;
  (Object.keys(THEME_VAR_MAP) as (keyof TelegramThemeParams)[]).forEach((key) => {
    const value = webApp.themeParams[key];
    if (value) root.setProperty(THEME_VAR_MAP[key], value);
  });
}

// Telegram's native Back button exists from Bot API 6.1.
export function getBackButton(): TelegramBackButton | undefined {
  const webApp = getTelegramWebApp();
  if (!webApp?.BackButton) return undefined;
  if (webApp.isVersionAtLeast && !webApp.isVersionAtLeast("6.1")) return undefined;
  return webApp.BackButton;
}
