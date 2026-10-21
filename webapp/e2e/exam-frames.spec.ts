// Screenshots of the exam design states (Figma frames 07 and 11-15, plus the
// review screen, Submit pop-up and Back to review), light and dark, for review. Opt-in (npm run screenshots:exam); writes PNGs to
// e2e-screenshots/exam-frames/.
import path from "node:path";
import { fileURLToPath } from "node:url";
import { expect, pressBack, test } from "./fixtures";
import { submitExam } from "./screens";

const OUT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../e2e-screenshots/exam-frames");

test.skip(!process.env.SCREENSHOTS, "set SCREENSHOTS=1 (npm run screenshots:exam)");

for (const scheme of ["light", "dark"] as const) {
  test.describe(scheme, () => {
    test.use({ tgScheme: scheme, colorScheme: scheme, viewport: { width: 390, height: 844 } });

    test(`exam frames 07, 11-18 (${scheme})`, async ({ page }) => {
      const options = page.locator(".option-button");
      const shoot = async (name: string, fullPage = true) => {
        await page.mouse.move(0, 0);
        await page.screenshot({ path: path.join(OUT, `${name}-${scheme}.png`), fullPage });
      };

      await page.goto("/");
      await page.getByRole("button", { name: "Exam", exact: true }).click();
      const framing = page.getByTestId("exam-framing");
      await expect(framing.or(page.locator(".exam-screen"))).toBeVisible();
      if (!(await framing.isVisible())) {
        // An exam left open by an earlier run: finish it to reach the introduction.
        for (let i = 0; i < 33 && !(await page.getByText("Question 33 / 33").isVisible()); i++) {
          await page.getByRole("button", { name: "Next", exact: true }).click();
        }
        await submitExam(page);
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

      await page.getByRole("button", { name: "Next", exact: true }).click();
      await expect(page.getByText("Question 4 / 33")).toBeVisible();
      await shoot("15-returned-to-current");

      // Review screen with unanswered rows, the Submit pop-up, and a
      // question with Back to review.
      for (let i = 0; i < 30; i++) await page.getByRole("button", { name: "Next", exact: true }).click();
      await expect(page.getByTestId("exam-overview")).toBeVisible();
      await expect(page.getByText("Not answered")).toHaveCount(30);
      // The viewport shows the sticky Submit where it really sits; a full-page
      // capture draws it mid-list.
      await shoot("16-review-screen", false);
      await shoot("16-review-screen-full");

      await page.getByRole("button", { name: "Submit" }).click();
      await expect(page.getByRole("dialog")).toBeVisible();
      await shoot("17-submit-confirmation", false);
      await page.getByRole("dialog").getByRole("button", { name: "No" }).click();

      await page.getByTestId("exam-overview-row").nth(5).click();
      await expect(page.getByText("Question 6 / 33")).toBeVisible();
      await expect(page.getByRole("button", { name: "Back to review" })).toBeVisible();
      await shoot("18-question-back-to-review");

      // Leave the e2e user without an open exam.
      await page.getByRole("button", { name: "Back to review" }).click();
      await page.getByRole("button", { name: "Submit" }).click();
      await page.getByRole("dialog").getByRole("button", { name: "Yes" }).click();
      await expect(page.getByTestId("exam-result")).toBeVisible();
    });
  });
}
