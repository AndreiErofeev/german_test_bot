// Exam smoke test (issue #11, part B) against the real backend + DB - no API
// mocking. Starts the exam, confirms progress advances with NO reveal
// (exam gives no feedback, unlike practice), then answers through to the
// result screen (33 questions is fast enough over local REST calls to run
// in full) and returns to the dashboard.
import { expect, test } from "./fixtures";

test.describe("exam", () => {
  test("start, answer through the exam with no reveal, progress advances, and a result screen renders", async ({
    page,
  }) => {
    test.setTimeout(120_000);

    await page.goto("/");
    await page.getByRole("button", { name: "Exam", exact: true }).click();

    // Pre-exam framing (issue #18): rendered before any exam is drawn -
    // Start is what actually calls POST /start and anchors the clock.
    await expect(page.getByTestId("exam-framing")).toBeVisible();
    await page.getByRole("button", { name: "Start" }).click();

    await expect(page.getByText("Question 1/33")).toBeVisible();
    await expect(page.locator(".option-button")).toHaveCount(4);

    // Answer two questions and confirm the progress line genuinely advances,
    // with no correct/incorrect marker ever shown (exam parity: no feedback
    // mid-exam, unlike practice).
    await page.locator(".option-button").first().click();
    await expect(page.getByText("Question 2/33")).toBeVisible();
    await expect(page.locator(".option-button--correct")).toHaveCount(0);
    await expect(page.locator(".option-button--incorrect")).toHaveCount(0);

    await page.locator(".option-button").first().click();
    await expect(page.getByText("Question 3/33")).toBeVisible();

    // Finish the remaining 31 questions. Race the result screen against the
    // NEXT question's ENABLED option buttons (not just "visible" - right
    // after a click, the just-answered question's buttons are still visible
    // but disabled for the round trip). A plain isVisible() snapshot check
    // can race past the final answer's transition and then hang forever
    // trying to click a button that has unmounted for good (no reveal,
    // straight to the result screen after the 33rd answer).
    for (let i = 0; i < 40; i++) {
      const outcome = await Promise.race([
        page
          .getByTestId("exam-result")
          .waitFor({ state: "visible" })
          .then(() => "result" as const),
        page
          .locator(".option-button:not([disabled])")
          .first()
          .waitFor({ state: "visible" })
          .then(() => "question" as const),
      ]);
      if (outcome === "result") break;
      await page.locator(".option-button").first().click();
    }

    await expect(page.getByTestId("exam-result")).toBeVisible({ timeout: 30_000 });
    await expect(page.locator(".exam-result__score")).toContainText(/\d+\/33/);
    await expect(page.locator(".exam-result__pass-mark")).toContainText("17/33");

    await page.getByRole("button", { name: "Back to dashboard" }).click();
    await expect(page.getByRole("button", { name: "Practice", exact: true })).toBeVisible();
  });
});
