// Exam smoke test against the real backend + DB - no API mocking. Starts
// the exam from its introduction, saves and changes answers with Previous/
// Next, leaves with Telegram Back and resumes (same question and option
// order), answers the rest, and submits from the review screen. Then
// (issue #26) reopens that result + its review from the introduction.
import { expect, pressBack, test } from "./fixtures";
import { answerThroughExam } from "./screens";

test.describe("exam", () => {
  test("browse, change answers, leave and resume, finish, and reopen the result", async ({ page }) => {
    test.setTimeout(120_000);
    const options = page.locator(".option-button");
    const optionTexts = () => options.allTextContents();

    await page.goto("/");
    await page.getByRole("button", { name: "Exam", exact: true }).click();

    // Introduction: nothing is drawn before Start exam.
    await expect(page.getByTestId("exam-framing")).toBeVisible();
    await expect(page.getByRole("heading", { name: "Put yourself to the test." })).toBeVisible();
    await page.getByRole("button", { name: "Start exam" }).click();

    await expect(page.getByText("Question 1 / 33")).toBeVisible();
    await expect(options).toHaveCount(4);
    await expect(page.getByText("0 answered")).toBeVisible();
    const firstOrder = await optionTexts();

    // A tap saves and stays; the highlight is the selection, no feedback.
    await options.nth(0).click();
    await expect(options.nth(0)).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByText("1 answered")).toBeVisible();
    await expect(page.getByText("Question 1 / 33")).toBeVisible();
    await expect(page.locator(".option-button--correct, .option-button--incorrect")).toHaveCount(0);

    // Next, then back: the answer is kept and can be changed.
    await page.getByRole("button", { name: "Next", exact: true }).click();
    await expect(page.getByText("Question 2 / 33")).toBeVisible();
    await page.getByRole("button", { name: "Previous" }).click();
    await expect(options.nth(0)).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByText("Answer saved. You can change it.")).toBeVisible();
    await options.nth(1).click();
    await expect(options.nth(1)).toHaveAttribute("aria-pressed", "true");
    await expect(options.nth(0)).toHaveAttribute("aria-pressed", "false");
    await expect(page.getByText("1 answered")).toBeVisible();
    expect(await optionTexts()).toEqual(firstOrder);

    await expect(page.getByRole("button", { name: /Return to question/ })).toHaveCount(0);
    await page.getByRole("button", { name: "Next", exact: true }).click();
    await expect(page.getByText("Question 2 / 33")).toBeVisible();

    // Back asks first; Keep stays, Leave goes Home with the exam open.
    await pressBack(page);
    await expect(page.getByRole("dialog")).toContainText("Leave this exam?");
    await page.getByRole("button", { name: "Keep taking exam" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expect(page.getByText("Question 2 / 33")).toBeVisible();
    await pressBack(page);
    await page.getByRole("button", { name: "Leave exam" }).click();
    await expect(page.getByRole("button", { name: "Practice", exact: true })).toBeVisible();

    // Resume: first unanswered question, saved answer and option order kept.
    await page.getByRole("button", { name: "Exam", exact: true }).click();
    await expect(page.getByText("Question 2 / 33")).toBeVisible();
    await page.getByRole("button", { name: "Previous" }).click();
    expect(await optionTexts()).toEqual(firstOrder);
    await expect(options.nth(1)).toHaveAttribute("aria-pressed", "true");
    await page.getByRole("button", { name: "Next", exact: true }).click();

    // Answering question 33 does not finish; Next opens the review screen,
    // and with all answered Submit shows the result at once.
    await answerThroughExam(page);
    await expect(page.getByText("Question 33 / 33")).toBeVisible();
    await expect(page.getByText("33 answered")).toBeVisible();
    await expect(page.getByTestId("exam-result")).toHaveCount(0);
    await page.getByRole("button", { name: "Next", exact: true }).click();
    await expect(page.getByText("33 of 33 answered")).toBeVisible();
    await expect(page.getByTestId("exam-overview-row")).toHaveCount(33);
    await expect(page.getByText("Not answered")).toHaveCount(0);
    await page.getByRole("button", { name: "Submit" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);

    await expect(page.getByTestId("exam-result")).toBeVisible();
    await expect(page.locator(".exam-result__score")).toContainText(/\d+\/33/);
    await expect(page.locator(".exam-result__pass-mark")).toContainText("17/33");

    await pressBack(page);
    await expect(page.getByRole("button", { name: "Practice", exact: true })).toBeVisible();

    // Leave-and-return (issue #26): the finished exam's result and review
    // stay reachable from the introduction, without starting a new exam.
    await page.getByRole("button", { name: "Exam", exact: true }).click();
    await expect(page.getByTestId("exam-framing")).toBeVisible();
    await page.getByRole("button", { name: "View last result" }).click();
    await expect(page.getByTestId("exam-result")).toBeVisible();
    await expect(page.locator(".exam-result__score")).toContainText(/\d+\/33/);

    // Always tapping the first (shuffled) option misses some questions
    // (all 33 right has odds of ~4^-33), so the review entry is present.
    await page.getByRole("button", { name: "Review mistakes" }).click();
    await expect(page.getByTestId("exam-review")).toBeVisible();
  });

  test("Submit with unanswered questions asks first; No stays, Yes counts them as wrong", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "Exam", exact: true }).click();
    await page.getByRole("button", { name: "Start exam" }).click();
    await expect(page.getByText("Question 1 / 33")).toBeVisible();

    // Out of order without answering, then back to question 1: the header
    // names question 1 and there is no second counter to disagree with it.
    const next = page.getByRole("button", { name: "Next", exact: true });
    const previous = page.getByRole("button", { name: "Previous" });
    for (let i = 0; i < 6; i++) await next.click();
    for (let i = 0; i < 3; i++) await previous.click();
    for (let i = 0; i < 2; i++) await next.click();
    for (let i = 0; i < 5; i++) await previous.click();
    await expect(page.getByText("Question 1 / 33")).toBeVisible();
    await expect(page.locator(".exam-nav")).not.toContainText("/ 33");

    for (let i = 0; i < 33; i++) await next.click();
    await expect(page.getByTestId("exam-overview")).toBeVisible();
    await expect(page.getByText("Not answered")).toHaveCount(33);

    // A lower row opens its question at the top; Back to review returns to
    // the list where it was left.
    await page.getByTestId("exam-overview-row").nth(29).scrollIntoViewIfNeeded();
    const listY = await page.evaluate(() => window.scrollY);
    expect(listY).toBeGreaterThan(0);
    await page.getByTestId("exam-overview-row").nth(29).click();
    await expect(page.getByText("Question 30 / 33")).toBeVisible();
    expect(await page.evaluate(() => window.scrollY)).toBe(0);
    await page.getByRole("button", { name: "Back to review" }).click();
    await expect(page.getByTestId("exam-overview")).toBeVisible();
    await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(listY);

    await page.getByRole("button", { name: "Submit" }).click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toContainText("Do you want to finish the test? You have not answered all questions.");
    await dialog.getByRole("button", { name: "No" }).click();
    await expect(dialog).toHaveCount(0);
    await expect(page.getByTestId("exam-overview")).toBeVisible();

    await page.getByRole("button", { name: "Submit" }).click();
    await dialog.getByRole("button", { name: "Yes" }).click();

    await expect(page.getByTestId("exam-result")).toBeVisible();
    await expect(page.locator(".exam-result__score")).toHaveText("0/33");
  });
});
