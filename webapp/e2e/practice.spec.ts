// Practice smoke test (issue #11, part B) against the real backend + DB -
// no API mocking. Answers two questions, checking the reveal (correct/chosen
// markers) and the Why? explanation (every seeded question has one for
// every language - backend/core/explanations.py), then returns to the
// Home via Telegram's Back button.
import { backVisible, expect, pressBack, test } from "./fixtures";

test.describe("practice", () => {
  test("answer two questions, see a reveal and an explanation, then go Back to Home", async ({
    page,
  }) => {
    await page.goto("/");

    await page.getByRole("button", { name: "Practice", exact: true }).click();

    for (let i = 0; i < 2; i++) {
      await expect(page.locator(".option-button")).toHaveCount(4);
      await page.locator(".option-button").first().click();

      // Reveal: exactly one option marked correct (never reordered - the
      // OptionList renders whatever order the server sent).
      await expect(page.locator(".option-button--correct")).toHaveCount(1);

      await page.getByRole("button", { name: "Why?" }).click();
      await expect(page.getByTestId("explanation")).toContainText("💡");
      await expect(page.getByTestId("explanation")).toContainText("🧠");

      await page.getByRole("button", { name: "Next" }).click();
    }

    expect(await backVisible(page)).toBe(true);
    await pressBack(page);
    await expect.poll(() => backVisible(page)).toBe(false);
    await expect(page.getByRole("button", { name: "Practice", exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Exam", exact: true })).toBeVisible();
  });
});

test.describe("practice progress circles", () => {
  test("the card shows the circles before the answer and the answer's circles after it", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "Practice", exact: true }).click();
    await expect(page.locator(".option-button")).toHaveCount(4);
    await expect(page.locator(".practice-screen .progress-circles")).toBeVisible();

    const first = page.locator(".option-button").first();
    await first.click();
    await expect(page.locator(".option-button--correct")).toHaveCount(1);
    const correct = await first.evaluate((el) => el.classList.contains("option-button--correct"));

    await expect(page.locator(".practice-screen .progress-circles")).toHaveAccessibleName(
      correct ? /^(1 of 3 correct|2 of 3 correct|Learned)$/ : "Last answer wrong",
    );
  });
});

test.describe("practice translate toggle", () => {
  test("Translate on shows the translation on the current card, off hides it", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "Practice", exact: true }).click();
    await expect(page.locator(".option-button")).toHaveCount(4);

    const toggle = page.getByRole("switch", { name: "Translate" });
    const translation = page.locator(".question-card__translation-text");
    await expect(toggle).toHaveAttribute("aria-checked", "true");
    await expect(translation).toBeVisible();

    await toggle.click();
    await expect(toggle).toHaveAttribute("aria-checked", "false");
    await expect(translation).toHaveCount(0);

    await toggle.click();
    await expect(toggle).toHaveAttribute("aria-checked", "true");
    await expect(translation).toBeVisible();
  });
});
