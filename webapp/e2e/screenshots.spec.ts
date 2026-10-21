// Screenshots of every screen x every colour x Telegram light/dark, for
// review. Opt-in (npm run screenshots); writes PNGs to e2e-screenshots/ and
// one contact sheet per screen and scheme to e2e-screenshots/sheets/.
import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { BG_COLORS } from "../src/bgColor";
import { expect, installTelegramShim, saveBgColor, test } from "./fixtures";
import { finishExam, themeLeftovers, walkScreens } from "./screens";

const OUT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../e2e-screenshots");
const SCHEMES = ["light", "dark"] as const;
const COLORS = ["default", ...BG_COLORS.map((c) => c.key)];

test.skip(!process.env.SCREENSHOTS, "set SCREENSHOTS=1 (npm run screenshots)");

test("every screen x colour x scheme", async ({ browser, initData, baseURL, request }) => {
  test.setTimeout(20 * 60_000);
  const shots = new Map<string, string[]>(); // "screen/scheme" -> files
  const patch = (data: object) =>
    request.patch("/api/me/settings", { headers: { Authorization: `tma ${initData}` }, data });
  const originalUiLang = (
    await (await request.get("/api/me/settings", { headers: { Authorization: `tma ${initData}` } })).json()
  ).ui_lang;
  // One switch off, so the settings shots show both switch states.
  expect((await patch({ auto_unmark_correct: false })).ok()).toBe(true);
  try {
    for (const scheme of SCHEMES) {
      for (const key of COLORS) {
        const context = await browser.newContext({
          colorScheme: scheme,
          viewport: { width: 390, height: 844 },
          baseURL,
        });
        const page = await context.newPage();
        await installTelegramShim(page, initData, scheme);
        await page.goto("/");
        const color = BG_COLORS.find((c) => c.key === key);
        await saveBgColor(page, initData, color ? key : null);
        if (shots.size === 0) await finishExam(page);

        const shoot = async (screen: string) => {
          await page.mouse.move(0, 0);
          const file = path.join(OUT, scheme, key, `${screen}.png`);
          await page.screenshot({ path: file, fullPage: true });
          const id = `${screen}/${scheme}`;
          shots.set(id, [...(shots.get(id) ?? []), file]);
          if (color) {
            const leftovers = await themeLeftovers(page, color[scheme]);
            expect.soft(leftovers, `${scheme}/${key}/${screen}`).toEqual([]);
          }
        };
        await walkScreens(page, shoot);
        await context.close();
      }
    }

    // Active exam for every combination, now that one is in progress (it
    // replaces the framing until it ends).
    const starter = await browser.newPage({ baseURL });
    await installTelegramShim(starter, initData, null);
    await starter.goto("/");
    await starter.getByRole("button", { name: "Exam", exact: true }).click();
    await starter.getByRole("button", { name: "Start exam" }).click();
    await expect(starter.locator(".exam-screen")).toBeVisible();
    await starter.close();

    for (const scheme of SCHEMES) {
      for (const key of COLORS) {
        const context = await browser.newContext({
          colorScheme: scheme,
          viewport: { width: 390, height: 844 },
          baseURL,
        });
        const page = await context.newPage();
        await installTelegramShim(page, initData, scheme);
        await page.goto("/");
        await saveBgColor(page, initData, key === "default" ? null : key);
        await page.goto("/");
        await page.getByRole("button", { name: "Exam", exact: true }).click();
        await expect(page.locator(".exam-screen")).toBeVisible();
        const file = path.join(OUT, scheme, key, "exam-active.png");
        await page.screenshot({ path: file, fullPage: true });
        shots.set(`exam-active/${scheme}`, [...(shots.get(`exam-active/${scheme}`) ?? []), file]);
        const color = BG_COLORS.find((c) => c.key === key);
        if (color) {
          expect.soft(await themeLeftovers(page, color[scheme]), `${scheme}/${key}/exam-active`).toEqual([]);
        }
        await context.close();
      }
    }

    // One Home, Reviews-due and Questions sheet in Russian, so the owner sees a non-English layout.
    expect((await patch({ ui_lang: "ru" })).ok()).toBe(true);
    for (const key of COLORS) {
      const context = await browser.newContext({
        colorScheme: "light",
        viewport: { width: 390, height: 844 },
        baseURL,
      });
      const page = await context.newPage();
      await installTelegramShim(page, initData, "light");
      await page.goto("/");
      await saveBgColor(page, initData, key === "default" ? null : key);
      await page.goto("/");
      await expect(page.getByTestId("home")).toBeVisible();
      const file = path.join(OUT, "light", key, "home-ru.png");
      await page.screenshot({ path: file, fullPage: true });
      shots.set("home-ru/light", [...(shots.get("home-ru/light") ?? []), file]);
      // The same for the reviews-due screen.
      await page.getByTestId("home-review").click();
      await expect(page.getByTestId("due-screen")).toBeVisible();
      const dueFile = path.join(OUT, "light", key, "due-ru.png");
      await page.screenshot({ path: dueFile, fullPage: true });
      shots.set("due-ru/light", [...(shots.get("due-ru/light") ?? []), dueFile]);
      await page.getByTestId("tab-questions").click();
      await expect(page.locator(".questions__list li").first()).toBeVisible();
      const questionsFile = path.join(OUT, "light", key, "questions-ru.png");
      await page.screenshot({ path: questionsFile, fullPage: true });
      shots.set("questions-ru/light", [...(shots.get("questions-ru/light") ?? []), questionsFile]);
      await context.close();
    }

    // Contact sheets: one row of all colours per screen and scheme.
    const sheet = await browser.newPage({
      viewport: { width: 390 * COLORS.length + 8 * (COLORS.length + 1), height: 900 },
    });
    for (const [id, files] of shots) {
      const cells = files
        .map((file) => {
          const label = path.basename(path.dirname(file));
          const data = readFileSync(file).toString("base64");
          return `<figure><figcaption>${label}</figcaption><img src="data:image/png;base64,${data}"></figure>`;
        })
        .join("");
      await sheet.setContent(
        `<style>body{margin:0;padding:8px;display:flex;gap:8px;align-items:flex-start;background:#808080;font:14px sans-serif}
         figure{margin:0;width:390px}figcaption{color:#fff;padding:2px 0}img{width:390px;display:block}</style>${cells}`,
      );
      await sheet.screenshot({ path: path.join(OUT, "sheets", `${id.replace("/", "-")}.png`), fullPage: true });
    }
  } finally {
    // Leave the e2e user as the other specs expect it.
    await patch({ auto_unmark_correct: true, bg_color: null, ui_lang: originalUiLang });
  }
});
