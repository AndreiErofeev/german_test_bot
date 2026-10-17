// Questions tab against the real backend: list, search, filter, and Back.
import { backVisible, expect, pressBack, test } from "./fixtures";

test.describe("questions tab", () => {
  test("lists the whole pool and finds a question by number and by text", async ({ page }) => {
    await page.goto("/");
    await page.getByTestId("tab-questions").click();
    await expect(page.getByText("310 questions ·")).toBeVisible();
    await expect(page.getByRole("button", { name: /^All · 310$/ })).toBeVisible();
    expect(await page.locator(".questions__list li").count()).toBe(310);

    const search = page.getByRole("searchbox");
    await search.fill("#43");
    await expect(page.getByTestId("question-row-43")).toBeVisible();
    await expect(page.locator(".questions__list li")).toHaveCount(1);

    await search.fill("partei");
    await expect(page.locator(".questions__list li").first()).toContainText(/partei/i);
    const hits = await page.locator(".questions__list li").count();
    expect(hits).toBeGreaterThan(0);
    expect(hits).toBeLessThan(310);

    await search.fill("");
    await expect(page.locator(".questions__list li")).toHaveCount(310);
  });

  test("Back from a question returns to the same search, filter and scroll", async ({ page }) => {
    await page.goto("/");
    await page.getByTestId("tab-questions").click();
    await expect(page.locator(".questions__list li").first()).toBeVisible();
    await page.getByRole("searchbox").fill("die");
    await page.getByRole("button", { name: /^All ·/ }).click();
    await expect(page.locator(".questions__list li").nth(8)).toBeVisible();
    await page.locator(".questions__list").evaluate((el) => (el.scrollTop = 300));
    const row = page.locator(".questions__list li button").nth(6);
    await row.scrollIntoViewIfNeeded();
    const before = await page.locator(".questions__list").evaluate((el) => el.scrollTop);
    await row.click();

    await expect(page.locator(".browse-screen")).toBeVisible();
    expect(await backVisible(page)).toBe(true);
    await expect(page.getByRole("navigation")).toBeVisible();
    await pressBack(page);

    await expect(page.getByRole("searchbox")).toHaveValue("die");
    await expect(page.locator(".questions__list")).toBeVisible();
    const after = await page.locator(".questions__list").evaluate((el) => el.scrollTop);
    expect(after).toBe(before);
    expect(after).toBeGreaterThan(0);
    expect(await backVisible(page)).toBe(false);
  });

  test("an answered question moves from Unseen to Seen", async ({ page }) => {
    await page.goto("/");
    await page.getByTestId("tab-questions").click();
    // other specs answer random questions, so take the first one still unseen
    await page.getByRole("button", { name: /^Unseen ·/ }).click();
    const first = page.locator(".questions__list li button").first();
    await expect(first).toBeVisible();
    const rowId = await first.getAttribute("data-testid");
    await first.click();
    await page.locator(".option-button").first().click();
    await expect(page.locator(".option-button--correct")).toHaveCount(1);
    await pressBack(page);

    await page.getByRole("button", { name: /^Seen ·/ }).click();
    await expect(page.getByTestId(rowId!)).toBeVisible();
  });

  test("the list scrolls inside while the tab bar stays", async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 700 });
    await page.goto("/");
    await page.getByTestId("tab-questions").click();
    await expect(page.locator(".questions__list li").first()).toBeVisible();
    const bar = () => page.getByRole("navigation").boundingBox();
    const before = await bar();

    await page.locator(".questions__list").evaluate((el) => (el.scrollTop = 2000));

    expect((await bar())!.y).toBe(before!.y);
    expect(await page.evaluate(() => window.scrollY)).toBe(0);
  });
});

// Default theme: the status dot colours follow Telegram's scheme, not the OS.
const DOT_COLOURS = {
  light: { learned: "rgb(37, 122, 81)", progress: "rgb(166, 108, 10)" },
  dark: { learned: "rgb(76, 195, 138)", progress: "rgb(224, 166, 58)" },
} as const;

for (const [telegram, os] of [["dark", "light"], ["light", "dark"]] as const) {
  test.describe(`status dots, Telegram ${telegram} on an OS in ${os} mode`, () => {
    test.use({ tgScheme: telegram, colorScheme: os });

    test("use the Telegram scheme's colours", async ({ page }) => {
      await page.goto("/");
      await page.getByTestId("tab-questions").click();
      const dot = (status: string) =>
        page.locator(`.questions__legend .status-dot--${status}`).evaluate((el) => getComputedStyle(el).backgroundColor);
      await expect(page.locator(".questions__legend")).toBeVisible();

      expect(await dot("learned")).toBe(DOT_COLOURS[telegram].learned);
      expect(await dot("in_progress")).toBe(DOT_COLOURS[telegram].progress);
    });
  });
}
