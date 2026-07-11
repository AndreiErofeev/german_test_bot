// Shared Playwright fixture (issue #11, part B): every test gets a `page`
// with `window.Telegram.WebApp` predefined via `page.addInitScript`, using
// the initData global-setup.ts minted for the fixed e2e user (signed with
// FAKE_BOT_TOKEN - see webapp/e2e/seed_e2e.py). This is what src/telegram.ts's
// getInitData()/applyTelegramTheme() read in the real app, so specs exercise
// the exact same auth path as inside Telegram, against the real backend -
// no API mocking.
import { test as base, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
import { AUTH_STATE_PATH } from "./global-setup";

function readInitData(): string {
  const raw = readFileSync(AUTH_STATE_PATH, "utf-8");
  return (JSON.parse(raw) as { initData: string }).initData;
}

export const test = base.extend<{ initData: string }>({
  initData: async ({}, use) => {
    await use(readInitData());
  },
  page: async ({ page, initData }, use) => {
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
    await page.addInitScript((data) => {
      (window as unknown as { Telegram: unknown }).Telegram = {
        WebApp: {
          initData: data,
          themeParams: {},
          ready: () => {},
          expand: () => {},
        },
      };
    }, initData);
    await use(page);
  },
});

export { expect };
