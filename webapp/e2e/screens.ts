// Walks every Mini App screen for the colour specs, and finds elements that
// still show a Telegram theme colour on a coloured page.
import type { Page } from "@playwright/test";
import { expect } from "./fixtures";

export type Shot = (name: string) => Promise<void>;

async function home(page: Page) {
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Practice", exact: true })).toBeVisible();
}

// Opens each screen from the dashboard and calls shot(name) on it. The exam
// result and review need a finished exam (finishExam).
export async function walkScreens(page: Page, shot: Shot): Promise<void> {
  await home(page);
  await shot("dashboard");

  await page.getByTestId("settings-link").click();
  await expect(page.getByRole("radiogroup", { name: "Color" })).toBeVisible();
  await shot("settings");
  await page.getByTestId("feedback-link").click();
  await expect(page.getByRole("textbox")).toBeVisible();
  await shot("feedback");

  await home(page);
  await page.getByRole("button", { name: "Practice", exact: true }).click();
  await expect(page.locator(".option-button")).toHaveCount(4);
  await shot("practice");
  await page.locator(".option-button").first().click();
  await expect(page.locator(".option-button--correct")).toHaveCount(1);
  await page.getByRole("button", { name: "Why?" }).click();
  await expect(page.getByTestId("explanation")).toBeVisible();
  await shot("practice-reveal");

  await home(page);
  await page.getByTestId("browse-link").click();
  await expect(page.locator(".browse-screen")).toBeVisible();
  await shot("browse");

  await home(page);
  await page.getByTestId("marked-link").click();
  await expect(page.locator(".marked-screen")).toBeVisible();
  await shot("marked");

  await home(page);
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
  if (await framing.isVisible()) await page.getByRole("button", { name: "Start" }).click();
  for (let i = 0; i < 40; i++) {
    const outcome = await Promise.race([
      page.getByTestId("exam-result").waitFor({ state: "visible" }).then(() => "result" as const),
      page
        .locator(".option-button:not([disabled])")
        .first()
        .waitFor({ state: "visible" })
        .then(() => "question" as const),
    ]);
    if (outcome === "result") return;
    await page.locator(".option-button").first().click();
  }
  throw new Error("exam did not finish");
}

// Telegram theme colours that must not show on a coloured page: the
// injected theme and the CSS fallbacks of styles.css.
const THEME_BACKGROUNDS = ["#ffffff", "#000000", "#efeff4", "#1c1c1d", "#f0f0f0", "#1c1c1e", "#2c2c2e"];
const THEME_FOREGROUNDS = ["#000000", "#8e8e93", "#98989e", "#007aff", "#3e88f7", "#111111", "#707579", "#2481cc", "#6ab7ff"];

/**
 * Lists visible elements whose background, border or text colour is a
 * Telegram theme colour. Swatch circles are skipped: they show other colours
 * on purpose.
 *
 * @param allowed token colours of the active swatch; never reported.
 */
export async function themeLeftovers(page: Page, allowed: string[]): Promise<string[]> {
  return page.evaluate(
    ({ backgrounds, foregrounds, allowed }) => {
      const rgb = (hex: string) =>
        `rgb(${[1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)).join(", ")})`;
      const ok = new Set(allowed.map(rgb));
      const badBg = new Set(backgrounds.map(rgb).filter((c) => !ok.has(c)));
      const badFg = new Set(foregrounds.map(rgb).filter((c) => !ok.has(c)));
      const badLine = new Set([...badBg, ...badFg]);
      const found: string[] = [];
      for (const el of [document.body, ...document.querySelectorAll("body *")]) {
        if (el.closest(".swatches")) continue;
        const rect = el.getBoundingClientRect();
        if (!rect.width || !rect.height) continue;
        const cs = getComputedStyle(el);
        if (cs.visibility === "hidden") continue;
        const name = `${el.tagName.toLowerCase()}.${[...el.classList].join(".")}`;
        if (badBg.has(cs.backgroundColor)) found.push(`${name} background ${cs.backgroundColor}`);
        if (parseFloat(cs.borderTopWidth) > 0 && cs.borderTopStyle !== "none" && badLine.has(cs.borderTopColor)) {
          found.push(`${name} border ${cs.borderTopColor}`);
        }
        const hasText = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent!.trim());
        const isControl = ["SELECT", "INPUT", "TEXTAREA", "BUTTON"].includes(el.tagName);
        if ((hasText || isControl) && badFg.has(cs.color)) found.push(`${name} color ${cs.color}`);
      }
      return found;
    },
    { backgrounds: THEME_BACKGROUNDS, foregrounds: THEME_FOREGROUNDS, allowed },
  );
}
