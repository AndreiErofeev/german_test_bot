// Reviews-due queue against the real backend: opened from Home, tab bar kept,
// the list equals the due set, and the review button practises due questions only.
import { expect, pressBack, test } from "./fixtures";
import { ensureDue } from "./screens";

test.describe("reviews due", () => {
  test("opens from Home with the tab bar, lists due questions, Back returns to Home", async ({ page }) => {
    await page.goto("/");
    await ensureDue(page, 3);
    await page.goto("/");

    await page.getByTestId("home-review").click();

    await expect(page.getByTestId("due-screen")).toBeVisible();
    await expect(page.getByRole("navigation")).toBeVisible();
    await expect(page.getByTestId("tab-home")).toHaveAttribute("aria-current", "page");
    expect(await page.locator(".question-row").count()).toBeGreaterThanOrEqual(3);
    await expect(page.locator(".question-row .progress-circles")).toHaveCount(await page.locator(".question-row").count());

    await pressBack(page);
    await expect(page.getByTestId("home")).toBeVisible();
  });

  test("Review due questions serves a question from the due list", async ({ page }) => {
    await page.goto("/");
    await ensureDue(page, 3);
    await page.goto("/");
    await page.getByTestId("home-review").click();
    await expect(page.getByTestId("due-screen")).toBeVisible();
    const dueTexts = await page.locator(".question-row__preview").allTextContents();
    const button = page.getByRole("button", { name: /^Review due questions · \d+$/ });
    await expect(button).toBeVisible();

    await button.click();

    await expect(page.locator(".option-button")).toHaveCount(4);
    const shown = (await page.locator(".question-card").first().textContent()) ?? "";
    expect(dueTexts.some((text) => shown.includes(text))).toBe(true);
  });

  test("a long list scrolls inside the screen while the button and tab bar stay in view", async ({ page }) => {
    const rows = Array.from({ length: 20 }, (_, i) => i + 1).map((n) => ({
      question_id: n,
      index: n,
      streak: 1,
      last_wrong: false,
      catalog_number: n,
      scope: "general",
      text_de: `Frage ${n}?`,
      marked: false,
    }));
    await page.route("**/api/practice/due", (route) => route.fulfill({ json: { questions: rows } }));
    await page.setViewportSize({ width: 390, height: 640 });
    await page.goto("/");
    await page.getByTestId("home-due").click();
    await expect(page.getByTestId("due-screen")).toBeVisible();

    const scrolls = await page
      .locator(".due-screen__list")
      .evaluate((el) => el.scrollHeight > el.clientHeight);
    const button = await page.getByRole("button", { name: /^Review due questions/ }).boundingBox();
    const bar = await page.getByRole("navigation").boundingBox();

    expect(scrolls).toBe(true);
    expect(button!.y + button!.height).toBeLessThanOrEqual(bar!.y);
    expect(bar!.y + bar!.height).toBeLessThanOrEqual(640);
  });

  for (const count of [1, 3]) {
    test(`with ${count} row(s) the note and the button follow the list directly`, async ({ page }) => {
      const rows = Array.from({ length: count }, (_, i) => i + 1).map((n) => ({
        question_id: n,
        index: n,
        streak: 1,
      last_wrong: false,
        catalog_number: n,
        scope: "general",
        text_de: `Frage ${n}?`,
        marked: false,
      }));
      await page.route("**/api/practice/due", (route) => route.fulfill({ json: { questions: rows } }));
      await page.goto("/");
      await page.getByTestId("home-due").click();
      await expect(page.locator(".question-row")).toHaveCount(count);

      const last = await page.locator(".question-row").last().boundingBox();
      const button = await page.getByRole("button", { name: /^Review due questions/ }).boundingBox();

      expect(button!.y - (last!.y + last!.height)).toBeLessThanOrEqual(40);
    });
  }

  test("the empty state puts the Practice button right below the message", async ({ page }) => {
    await page.route("**/api/practice/due", (route) => route.fulfill({ json: { questions: [] } }));
    await page.goto("/");
    await page.getByTestId("home-due").click();
    await expect(page.getByTestId("due-empty")).toBeVisible();

    const message = await page.locator(".due-screen--empty .notice").boundingBox();
    const button = await page.locator(".due-screen--empty .btn--primary").boundingBox();

    expect(button!.y - (message!.y + message!.height)).toBeLessThanOrEqual(40);
  });

  test("a tapped row opens the question detail and Back returns to the list", async ({ page }) => {
    await page.goto("/");
    await ensureDue(page, 3);
    await page.goto("/");
    await page.getByTestId("home-review").click();
    const row = page.locator(".question-row").first();
    const preview = (await row.locator(".question-row__preview").textContent()) ?? "";

    await row.click();

    await expect(page.locator(".option-button")).toHaveCount(4);
    await expect(page.locator(".question-card").first()).toContainText(preview.slice(0, 20));
    await pressBack(page);
    await expect(page.getByTestId("due-screen")).toBeVisible();
    await expect(page.getByRole("navigation")).toBeVisible();
  });
});
