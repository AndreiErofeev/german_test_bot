// Tab bar and Telegram Back button against the real backend.
import { backVisible, expect, pressBack, test } from "./fixtures";

test.describe("navigation", () => {
  test("tab roots show the bar and no Back button; the active tab is marked", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("navigation")).toBeVisible();
    await expect(page.getByTestId("tab-home")).toHaveAttribute("aria-current", "page");

    for (const tab of ["questions", "saved", "settings", "home"]) {
      await page.getByTestId(`tab-${tab}`).click();
      await expect(page.getByTestId(`tab-${tab}`)).toHaveAttribute("aria-current", "page");
      await expect(page.getByRole("navigation")).toBeVisible();
      expect(await backVisible(page)).toBe(false);
    }
  });

  test("Back from practice and from feedback returns to the tab it came from", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "Practice", exact: true }).click();
    await expect(page.getByRole("navigation")).toHaveCount(0);
    expect(await backVisible(page)).toBe(true);
    await pressBack(page);
    await expect(page.getByTestId("tab-home")).toHaveAttribute("aria-current", "page");

    await page.getByTestId("home-feedback-link").click();
    await expect(page.getByRole("textbox")).toBeVisible();
    expect(await backVisible(page)).toBe(true);
    await pressBack(page);
    await expect(page.getByTestId("tab-home")).toHaveAttribute("aria-current", "page");
    await expect(page.getByTestId("home")).toBeVisible();

    await page.getByTestId("tab-settings").click();
    await page.getByTestId("feedback-link").click();
    expect(await backVisible(page)).toBe(true);
    await pressBack(page);
    await expect(page.getByTestId("tab-settings")).toHaveAttribute("aria-current", "page");
    expect(await backVisible(page)).toBe(false);
  });

  test("the tab bar stays fixed at the bottom while the content scrolls", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 500 });
    await page.goto("/");
    await page.getByTestId("tab-settings").click();
    await expect(page.getByRole("radiogroup", { name: "Color" })).toBeVisible();
    const box = () => page.getByRole("navigation").boundingBox();
    const before = await box();

    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    const after = await box();

    expect(await page.evaluate(() => window.scrollY)).toBeGreaterThan(0);
    expect(after!.y).toBe(before!.y);
    expect(after!.y + after!.height).toBeLessThanOrEqual(500);
  });
});
