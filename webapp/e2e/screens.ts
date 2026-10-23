// Walks every Mini App screen for the colour specs, and finds elements that
// still show a Telegram theme colour on a coloured page.
import type { Page } from "@playwright/test";
import type { ColorTokens } from "../src/bgColor";
import { expect, pressBack } from "./fixtures";

export type Shot = (name: string) => Promise<void>;

// Makes at least `count` questions due: answers fresh ones wrongly (a wrong
// answer is due again at once). Runs inside the page, so it uses the shim's
// initData like the app does.
export async function ensureDue(page: Page, count = 4): Promise<void> {
  await page.evaluate(async (count) => {
    const headers = {
      Authorization: `tma ${(window as unknown as { Telegram: { WebApp: { initData: string } } }).Telegram.WebApp.initData}`,
      "Content-Type": "application/json",
    };
    const answer = async (question_id: number, chosen_index: number) =>
      (await (await fetch("/api/practice/answer", { method: "POST", headers, body: JSON.stringify({ question_id, chosen_index }) })).json()) as {
        is_correct: boolean;
        correct_index: number;
      };
    for (let guard = 0; guard < 60; guard++) {
      const due = (await (await fetch("/api/practice/due", { headers })).json()) as {
        questions: { capped_today: boolean }[];
      };
      // Home counts only the due questions not capped today.
      if (due.questions.filter((q) => !q.capped_today).length >= count) return;
      const next = (await (await fetch("/api/practice/next", { headers })).json()) as { question_id: number };
      const first = await answer(next.question_id, 0);
      if (first.is_correct) await answer(next.question_id, 1);
    }
  }, count);
}

// Saves the questions at the given browse positions through the API, so the
// Saved tab has rows with different progress circles.
export async function ensureSaved(page: Page, indexes = [1, 2, 3, 4]): Promise<void> {
  await page.evaluate(async (indexes) => {
    const headers = {
      Authorization: `tma ${(window as unknown as { Telegram: { WebApp: { initData: string } } }).Telegram.WebApp.initData}`,
    };
    const list = (await (await fetch("/api/questions/list?filter=all&q=", { headers })).json()) as {
      rows: { question_id: number; index: number }[];
    };
    for (const row of list.rows.filter((r) => indexes.includes(r.index))) {
      await fetch(`/api/me/marks/${row.question_id}`, { method: "POST", headers });
    }
  }, indexes);
}

async function home(page: Page) {
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Practice", exact: true })).toBeVisible();
}

// Opens each screen from Home and calls shot(name) on it. The exam result and
// review need a finished exam (finishExam).
export async function walkScreens(page: Page, shot: Shot): Promise<void> {
  await page.goto("/");
  await ensureDue(page, 3);
  await home(page);
  await expect(page.getByRole("navigation")).toBeVisible();
  await shot("home");

  await page.getByTestId("home-review").click();
  await expect(page.getByTestId("due-screen")).toBeVisible();
  await shot("due");
  await pressBack(page);
  // The empty state, with the due list answered empty.
  await page.route("**/api/practice/due", (route) => route.fulfill({ json: { questions: [] } }));
  await page.getByTestId("home-due").click();
  await expect(page.getByTestId("due-empty")).toBeVisible();
  await shot("due-empty");
  await pressBack(page);
  await page.unroute("**/api/practice/due");

  await page.getByTestId("tab-settings").click();
  await expect(page.getByRole("radiogroup", { name: "Color" })).toBeVisible();
  await shot("settings");
  await page.getByTestId("feedback-link").click();
  await expect(page.getByRole("textbox")).toBeVisible();
  await shot("feedback");
  await pressBack(page);

  await page.getByTestId("tab-questions").click();
  await expect(page.getByTestId("questions")).toBeVisible();
  await expect(page.locator(".questions__list li").first()).toBeVisible();
  await shot("questions");
  await page.getByRole("searchbox").fill("partei");
  await expect(page.locator(".questions__list li").first()).toContainText(/partei/i);
  await shot("questions-search");
  await page.getByRole("searchbox").fill("");
  await page.getByTestId("question-row-3").click();
  await expect(page.locator(".browse-screen")).toBeVisible();
  await shot("browse");
  await pressBack(page);

  // Practice: the card before an answer, then after a correct and after a
  // wrong answer (the first option each time, until both happened).
  await page.getByTestId("tab-home").click();
  await page.getByRole("button", { name: "Practice", exact: true }).click();
  await expect(page.locator(".option-button")).toHaveCount(4);
  await shot("practice");
  const wanted = new Set(["practice-correct", "practice-wrong"]);
  for (let i = 0; i < 30 && wanted.size > 0; i++) {
    await expect(page.locator(".option-button:not([disabled])")).toHaveCount(4);
    const first = page.locator(".option-button").first();
    await first.click();
    await expect(page.locator(".option-button--correct")).toHaveCount(1);
    const name = (await first.evaluate((el) => el.classList.contains("option-button--correct")))
      ? "practice-correct"
      : "practice-wrong";
    if (wanted.delete(name)) {
      await page.getByRole("button", { name: "Why?" }).click();
      await expect(page.getByTestId("explanation")).toBeVisible();
      await shot(name);
    }
    if (wanted.size > 0) await page.getByRole("button", { name: "Next" }).click();
  }
  expect(wanted.size).toBe(0);
  await pressBack(page);

  await ensureSaved(page);
  await page.getByTestId("tab-saved").click();
  await expect(page.getByTestId("saved")).toBeVisible();
  await expect(page.locator(".saved-screen__list li").first()).toBeVisible();
  await shot("saved");
  // Practise all N, with the saved round answered empty.
  await page.route("**/api/practice/next?source=saved", (route) => route.fulfill({ json: { no_more: true } }));
  await page.getByRole("button", { name: /^Practise all \d+$/ }).click();
  await expect(page.getByTestId("practice-done")).toBeVisible();
  await shot("saved-done");
  await pressBack(page);
  await page.unroute("**/api/practice/next?source=saved");
  // The empty state, with the list answered without saved questions.
  await page.route("**/api/questions/list*", (route) =>
    route.fulfill({ json: { rows: [], counts: { all: 0, unseen: 0, seen: 0 } } }),
  );
  await page.getByTestId("tab-home").click();
  await page.getByTestId("tab-saved").click();
  await expect(page.getByTestId("saved-empty")).toBeVisible();
  await shot("saved-empty");
  await page.unroute("**/api/questions/list*");

  await page.getByTestId("tab-home").click();
  await page.getByRole("button", { name: "Exam", exact: true }).click();
  await expect(page.getByTestId("exam-framing")).toBeVisible();
  await shot("exam-framing");
  const lastResult = page.getByRole("button", { name: "View last result" });
  if (await lastResult.isVisible()) {
    await lastResult.click();
    await expect(page.getByTestId("exam-result")).toBeVisible();
    await shot("exam-result");
    await page.getByRole("button", { name: "Review mistakes" }).click();
    await expect(page.getByTestId("exam-review")).toBeVisible();
    await shot("exam-review");
  }
}

// Answers a whole exam (first option each time) so a last result exists.
export async function finishExam(page: Page): Promise<void> {
  await home(page);
  await page.getByRole("button", { name: "Exam", exact: true }).click();
  const framing = page.getByTestId("exam-framing");
  await expect(framing.or(page.locator(".exam-screen"))).toBeVisible();
  if (await framing.isVisible()) await page.getByRole("button", { name: "Start exam" }).click();
  await answerThroughExam(page);
  await submitExam(page);
  await expect(page.getByTestId("exam-result")).toBeVisible();
}

// From question 33: Next opens the review screen, then Submit (and Yes when
// questions are unanswered).
export async function submitExam(page: Page): Promise<void> {
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await expect(page.getByTestId("exam-overview")).toBeVisible();
  await page.getByRole("button", { name: "Submit" }).click();
  const dialog = page.getByRole("dialog");
  const result = page.getByTestId("exam-result");
  await expect(dialog.or(result)).toBeVisible();
  if (await dialog.isVisible()) await dialog.getByRole("button", { name: "Yes" }).click();
}

// From the question on screen to the last one: picks the first option where
// none is saved yet, then taps Next. Stops on question 33, answered.
export async function answerThroughExam(page: Page): Promise<void> {
  for (let i = 0; i < 33; i++) {
    const options = page.locator(".option-button");
    await expect(options).toHaveCount(4);
    if ((await page.locator('.option-button[aria-pressed="true"]').count()) === 0) {
      await options.first().click();
      await expect(options.first()).toHaveAttribute("aria-pressed", "true");
    }
    if (await page.getByText("Question 33 / 33").isVisible()) return;
    await page.getByRole("button", { name: "Next", exact: true }).click();
  }
  throw new Error("exam has more than 33 questions");
}

// Telegram theme colours that must not show on a coloured page: the
// injected theme and the CSS fallbacks of styles.css.
const THEME_BACKGROUNDS = ["#ffffff", "#000000", "#efeff4", "#1c1c1d", "#f0f0f0", "#1c1c1e", "#2c2c2e"];
const THEME_FOREGROUNDS = ["#000000", "#8e8e93", "#98989e", "#007aff", "#3e88f7", "#111111", "#707579", "#2481cc", "#6ab7ff"];

/**
 * Lists visible elements whose background, border or text colour is a
 * Telegram theme colour. A theme colour that equals a token is still
 * reported unless the token fits the role: backgrounds and borders may use
 * bg, surface, border, hint (switch track), accent and text (Exam button); text may use text,
 * hint, accent and accentText. Swatch circles are skipped: they show other
 * colours on purpose.
 */
export async function themeLeftovers(page: Page, tokens: ColorTokens): Promise<string[]> {
  const fillOk = [tokens.bg, tokens.surface, tokens.border, tokens.hint, tokens.accent, tokens.text];
  const textOk = [tokens.text, tokens.hint, tokens.accent, tokens.accentText];
  return page.evaluate(
    ({ backgrounds, foregrounds, fillOk, textOk }) => {
      const rgb = (hex: string) =>
        `rgb(${[1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)).join(", ")})`;
      const theme = new Set([...backgrounds, ...foregrounds].map(rgb));
      const fills = new Set(fillOk.map(rgb));
      const texts = new Set(textOk.map(rgb));
      const badFill = (c: string) => theme.has(c) && !fills.has(c);
      const badText = (c: string) => theme.has(c) && !texts.has(c);
      const found: string[] = [];
      for (const el of [document.body, ...document.querySelectorAll("body *")]) {
        if (el.closest(".swatches")) continue;
        const rect = el.getBoundingClientRect();
        if (!rect.width || !rect.height) continue;
        const cs = getComputedStyle(el);
        if (cs.visibility === "hidden") continue;
        const name = `${el.tagName.toLowerCase()}.${[...el.classList].join(".")}`;
        if (badFill(cs.backgroundColor)) found.push(`${name} background ${cs.backgroundColor}`);
        if (parseFloat(cs.borderTopWidth) > 0 && cs.borderTopStyle !== "none" && badFill(cs.borderTopColor)) {
          found.push(`${name} border ${cs.borderTopColor}`);
        }
        const hasText = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent!.trim());
        const isControl = ["SELECT", "INPUT", "TEXTAREA", "BUTTON"].includes(el.tagName);
        if ((hasText || isControl) && badText(cs.color)) found.push(`${name} color ${cs.color}`);
      }
      return found;
    },
    { backgrounds: THEME_BACKGROUNDS, foregrounds: THEME_FOREGROUNDS, fillOk, textOk },
  );
}
