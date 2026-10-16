// Home circle labels and tab labels fit in every UI language at the narrowest
// phone width. The dashboard response is overridden with worst-case numbers.
import type { Page } from "@playwright/test";
import { expect, test } from "./fixtures";

async function openHome(page: Page, uiLang: string) {
  await page.route("**/api/me/dashboard", async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    await route.fulfill({
      response,
      json: { ...body, ui_lang: uiLang, marked_count: 99, due_count: 99, explored_count: 310, has_attempts: true },
    });
  });
  await page.goto("/");
  await expect(page.getByTestId("home")).toBeVisible();
}

for (const lang of ["de", "ru", "tr"]) {
  test(`${lang}: labels fit at 320px`, async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 640 });
    await openHome(page, lang);

    const problems = await page.evaluate(() => {
      const found: string[] = [];
      for (const label of document.querySelectorAll<HTMLElement>(".home__circle-label")) {
        const circle = label.closest<HTMLElement>(".home__dial, .home__circle")!.getBoundingClientRect();
        const r = label.getBoundingClientRect();
        const cx = circle.left + circle.width / 2;
        const cy = circle.top + circle.height / 2;
        const radius = circle.width / 2;
        for (const [x, y] of [[r.left, r.top], [r.right, r.top], [r.left, r.bottom], [r.right, r.bottom]]) {
          if (Math.hypot(x - cx, y - cy) > radius) found.push(`circle label "${label.textContent}" leaves its circle`);
        }
        if (label.scrollWidth > label.clientWidth) found.push(`circle label "${label.textContent}" overflows`);
      }
      for (const label of document.querySelectorAll<HTMLElement>(".tab-bar__tab span")) {
        if (label.scrollWidth > label.clientWidth) found.push(`tab label "${label.textContent}" is cut off ${pill.scrollWidth}/${pill.clientWidth}`);
        if (label.getClientRects()[0].height > parseFloat(getComputedStyle(label).fontSize) * 1.6) {
          found.push(`tab label "${label.textContent}" wraps`);
        }
      }
      if (document.documentElement.scrollWidth > document.documentElement.clientWidth) {
        found.push("page scrolls sideways");
      }
      return found;
    });

    await page.unrouteAll({ behavior: "ignoreErrors" });
    expect(problems).toEqual([]);
  });

  test(`${lang}: Questions filter pills fit at 320px`, async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 640 });
    // widest digits the pool can show, so the check does not depend on the seeded history
    await page.route("**/api/questions/list**", async (route) => {
      const response = await route.fetch();
      const body = await response.json();
      await route.fulfill({ response, json: { ...body, counts: { all: 310, unseen: 288, seen: 288 } } });
    });
    await openHome(page, lang);
    await page.getByTestId("tab-questions").click();
    await expect(page.locator(".questions__pill").first()).toBeVisible();

    const problems = await page.evaluate(() => {
      const found: string[] = [];
      const pills = [...document.querySelectorAll<HTMLElement>(".questions__pill")];
      for (const pill of pills) {
        if (pill.scrollWidth > pill.clientWidth + 1) found.push(`pill "${pill.textContent}" is cut off ${pill.scrollWidth}/${pill.clientWidth}`);
        if (pill.getClientRects()[0].height > 40) found.push(`pill "${pill.textContent}" wraps`);
      }
      if (new Set(pills.map((p) => Math.round(p.getBoundingClientRect().top))).size > 1) {
        found.push("pills use more than one row");
      }
      if (document.documentElement.scrollWidth > document.documentElement.clientWidth) {
        found.push("page scrolls sideways");
      }
      return found;
    });

    await page.unrouteAll({ behavior: "ignoreErrors" });
    expect(problems).toEqual([]);
  });
}
