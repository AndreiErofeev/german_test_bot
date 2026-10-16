// Shared Playwright fixture (issue #11, part B): every test gets a `page`
// with `window.Telegram.WebApp` predefined via `page.addInitScript`, using
// the initData global-setup.ts minted for the fixed e2e user (signed with
// FAKE_BOT_TOKEN - see webapp/e2e/seed_e2e.py). This is what src/telegram.ts's
// getInitData()/applyTelegramTheme() read in the real app, so specs exercise
// the exact same auth path as inside Telegram, against the real backend -
// no API mocking.
import { test as base, expect, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { AUTH_STATE_PATH } from "./global-setup";

function readInitData(): string {
  const raw = readFileSync(AUTH_STATE_PATH, "utf-8");
  return (JSON.parse(raw) as { initData: string }).initData;
}

// Telegram iOS theme params, so specs can render inside a light or dark
// Telegram theme. null = no themeParams (the CSS fallbacks apply).
export const TG_THEMES = {
  light: {
    bg_color: "#ffffff",
    text_color: "#000000",
    hint_color: "#8e8e93",
    link_color: "#007aff",
    button_color: "#007aff",
    button_text_color: "#ffffff",
    secondary_bg_color: "#efeff4",
  },
  dark: {
    bg_color: "#000000",
    text_color: "#ffffff",
    hint_color: "#98989e",
    link_color: "#3e88f7",
    button_color: "#3e88f7",
    button_text_color: "#ffffff",
    secondary_bg_color: "#1c1c1d",
  },
} as const;

export type TgScheme = keyof typeof TG_THEMES | null;

// Stubs the real SDK script and defines window.Telegram.WebApp. The shim
// records the chrome colours the app sets in window.__tgChrome.
export async function installTelegramShim(page: Page, initData: string, scheme: TgScheme): Promise<void> {
  // index.html loads the real Telegram Web App SDK from telegram.org,
  // which (running outside actual Telegram) defines its own
  // window.Telegram.WebApp with an empty initData - clobbering whatever
  // addInitScript sets below, since it runs as a later <script> tag on the
  // same page load. Stub it out so our injected shim is the only thing
  // that ever defines window.Telegram.
  await page.route("https://telegram.org/js/telegram-web-app.js", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/javascript",
      body: "// stubbed for e2e - see webapp/e2e/fixtures.ts",
    }),
  );
  await page.addInitScript(
    ({ data, scheme, params }) => {
      const chrome: Record<string, string> = {};
      (window as unknown as { __tgChrome: unknown }).__tgChrome = chrome;
      // Records the native Back button: visibility and the registered handlers.
      const back = { visible: false, handlers: new Set<() => void>() };
      (window as unknown as { __tgBack: unknown }).__tgBack = back;
      (window as unknown as { Telegram: unknown }).Telegram = {
        WebApp: {
          initData: data,
          themeParams: params ?? {},
          ...(scheme ? { colorScheme: scheme } : {}),
          version: "8.0",
          isVersionAtLeast: () => true,
          setHeaderColor: (c: string) => (chrome.header = c),
          setBackgroundColor: (c: string) => (chrome.background = c),
          setBottomBarColor: (c: string) => (chrome.bottomBar = c),
          BackButton: {
            show: () => (back.visible = true),
            hide: () => (back.visible = false),
            onClick: (h: () => void) => back.handlers.add(h),
            offClick: (h: () => void) => back.handlers.delete(h),
          },
          ready: () => {},
          expand: () => {},
        },
      };
    },
    { data: initData, scheme, params: scheme ? TG_THEMES[scheme] : null },
  );
}

type BackState = { visible: boolean; handlers: Set<() => void> };

// Whether the app currently shows Telegram's Back button.
export const backVisible = (page: Page): Promise<boolean> =>
  page.evaluate(() => (window as unknown as { __tgBack: BackState }).__tgBack.visible);

// Taps Telegram's Back button: runs every registered handler.
export const pressBack = (page: Page): Promise<void> =>
  page.evaluate(() => (window as unknown as { __tgBack: BackState }).__tgBack.handlers.forEach((h) => h()));

// Saves a colour for the e2e user straight through the API.
export async function saveBgColor(page: Page, initData: string, color: string | null): Promise<void> {
  const response = await page.request.patch("/api/me/settings", {
    headers: { Authorization: `tma ${initData}` },
    data: { bg_color: color },
  });
  if (!response.ok()) throw new Error(`PATCH bg_color failed: ${response.status()}`);
}

export const test = base.extend<{ initData: string; tgScheme: TgScheme }>({
  tgScheme: [null, { option: true }],
  initData: async ({}, use) => {
    await use(readInitData());
  },
  page: async ({ page, initData, tgScheme }, use) => {
    await installTelegramShim(page, initData, tgScheme);
    await use(page);
  },
});

export { expect };
