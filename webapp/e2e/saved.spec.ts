// Saved tab against the real backend: save a question, find it in Saved,
// open it, practise the saved round, unsave it.
import { expect, pressBack, test } from "./fixtures";

test.describe("saved tab", () => {
  test.beforeEach(async ({ page, initData }) => {
    // Earlier specs leave wrong answers saved: start from an empty list.
    const headers = { Authorization: `tma ${initData}` };
    const { marks } = await (await page.request.get("/api/me/marks", { headers })).json();
    for (const mark of marks) await page.request.delete(`/api/me/marks/${mark.question_id}`, { headers });
  });

  test("an empty list explains how questions get saved", async ({ page }) => {
    await page.goto("/");
    await page.getByTestId("tab-saved").click();

    await expect(page.getByTestId("saved-empty")).toContainText("Save a question with its bookmark");
    await expect(page.getByRole("button", { name: /Practise all/ })).toHaveCount(0);
  });

  test("save, open, practise all, unsave", async ({ page }) => {
    await page.goto("/");
    await page.getByTestId("tab-questions").click();
    await page.getByRole("searchbox").fill("#43");
    await page.getByTestId("question-row-43").click();
    await page.getByRole("button", { name: "Mark", exact: true }).click();
    await expect(page.getByRole("button", { name: "Unmark", exact: true })).toBeVisible();
    await pressBack(page);

    const tab = page.getByTestId("tab-saved");
    await tab.click();
    await expect(page.getByText("1 saved · by you or after a wrong answer")).toBeVisible();
    await expect(page.locator(".saved-screen__list li")).toHaveCount(1);
    await expect(tab).toContainText("1");

    // A tap on the row opens the question; Back returns to the list.
    await page.getByTestId("question-row-43").click();
    await expect(page.locator(".browse-screen")).toBeVisible();
    await pressBack(page);
    await expect(page.getByTestId("saved")).toBeVisible();

    // The saved round serves the saved question, and ends with the done screen.
    await page.getByRole("button", { name: "Practise all 1" }).click();
    const done = page.getByTestId("practice-done");
    for (let i = 0; i < 4 && !(await done.isVisible()); i++) {
      await expect(page.locator(".option-button").first().or(done)).toBeVisible();
      if (await done.isVisible()) break;
      await expect(page.locator(".practice-screen .progress-circles")).toBeVisible();
      await page.locator(".option-button").first().click();
      await expect(page.locator(".option-button--correct")).toHaveCount(1);
      await page.getByRole("button", { name: "Next" }).click();
    }
    await expect(done).toContainText("No saved question is left for today.");
    await pressBack(page);
    await expect(page.getByTestId("saved")).toBeVisible();

    // Unsave: the row goes and the tab count with it.
    await page.locator(".question-row__bookmark").first().click();
    await expect(page.getByTestId("saved-empty")).toBeVisible();
    await expect(tab).not.toContainText("1");
  });
});
