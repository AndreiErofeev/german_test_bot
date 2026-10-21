// Screenshots of the exam design states (Figma frames 07 and 11-15), light
// and dark, for review. Opt-in (npm run screenshots:exam); writes PNGs to
// e2e-screenshots/exam-frames/.
import path from "node:path";
import { fileURLToPath } from "node:url";
import { expect, pressBack, test } from "./fixtures";

const OUT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../e2e-screenshots/exam-frames");

test.skip(!process.env.SCREENSHOTS, "set SCREENSHOTS=1 (npm run screenshots:exam)");

for (const scheme of ["light", "dark"] as const) {
  test.describe(scheme, () => {
    test.use({ tgScheme: scheme, colorScheme: scheme, viewport: { width: 390, height: 844 } });

    test(`exam frames 07, 11-15 (${scheme})`, async ({ page }) => {
      const options = page.locator(".option-button");
      const shoot = async (name: string) => {
        await page.mouse.move(0, 0);
        await page.screenshot({ path: path.join(OUT, `${name}-${scheme}.png`), fullPage: true });
      };

      await page.goto("/");
      await page.getByRole("button", { name: "Exam", exact: true }).click();
      const framing = page.getByTestId("exam-framing");
      await expect(framing.or(page.locator(".exam-screen"))).toBeVisible();
      if (!(await framing.isVisible())) {
        // An exam left open by an earlier run: finish it to reach the introduction.
        for (let i = 0; i < 33 && !(await page.getByRole("button", { name: "Finish exam" }).isVisible()); i++) {
          await page.getByRole("button", { name: "Next", exact: true }).click();
        }
        await page.getByRole("button", { name: "Finish exam" }).click();
        const dialog = page.getByRole("dialog");
        if (await dialog.isVisible()) await dialog.getByRole("button", { name: "Finish exam" }).click();
        await pressBack(page);
        await page.getByRole("button", { name: "Exam", exact: true }).click();
      }
      await expect(framing).toBeVisible();
      await shoot("07-exam-introduction");

      await page.getByRole("button", { name: "Start exam" }).click();
      for (let i = 0; i < 3; i++) {
        await options.first().click();
        await expect(options.first()).toHaveAttribute("aria-pressed", "true");
        await page.getByRole("button", { name: "Next", exact: true }).click();
      }
      await expect(page.getByText("Question 4 / 33")).toBeVisible();
      await shoot("11-current-question");

      await pressBack(page);
      await expect(page.getByRole("dialog")).toBeVisible();
      await shoot("12-leave-confirmation");
      await page.getByRole("button", { name: "Keep taking exam" }).click();

      await page.getByRole("button", { name: "Previous" }).click();
      await expect(page.getByText("Answer saved. You can change it.")).toBeVisible();
      await shoot("13-earlier-saved-answer");

      await options.nth(2).click();
      await expect(options.nth(2)).toHaveAttribute("aria-pressed", "true");
      await shoot("14-changed-answer");

      await page.getByRole("button", { name: "Return to question 4" }).click();
      await expect(page.getByText("Question 4 / 33")).toBeVisible();
      await shoot("15-returned-to-current");

      // Leave the e2e user without an open exam.
      for (let i = 0; i < 29; i++) await page.getByRole("button", { name: "Next", exact: true }).click();
      await page.getByRole("button", { name: "Finish exam" }).click();
      await page.getByRole("dialog").getByRole("button", { name: "Finish exam" }).click();
      await expect(page.getByTestId("exam-result")).toBeVisible();
    });
  });
}
