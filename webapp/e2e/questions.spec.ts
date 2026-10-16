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
    await page.getByTestId("question-row-5").click();
    await page.locator(".option-button").first().click();
    await expect(page.locator(".option-button--correct")).toHaveCount(1);
    await pressBack(page);

    await page.getByRole("button", { name: /^Seen ·/ }).click();
    await expect(page.getByTestId("question-row-5")).toBeVisible();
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
