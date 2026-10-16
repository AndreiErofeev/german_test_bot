// A chosen colour reaches every control and the Telegram chrome: no screen
// keeps a Telegram theme colour on a coloured page.
import { BG_COLORS } from "../src/bgColor";
import { TG_THEMES, expect, saveBgColor, test } from "./fixtures";
import { finishExam, themeLeftovers, walkScreens } from "./screens";

const CASES = [
  { key: "graphite", scheme: "light" },
  { key: "rose", scheme: "dark" },
  { key: "sky", scheme: "light" },
  { key: "mint", scheme: "light" },
  { key: "cream", scheme: "dark" },
  { key: "lavender", scheme: "dark" },
] as const;

const rgb = (hex: string) => `rgb(${[1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)).join(", ")})`;

for (const { key, scheme } of CASES) {
  test.describe(`${key} in a ${scheme} Telegram theme`, () => {
    test.use({ tgScheme: scheme, colorScheme: scheme });

    test("every screen uses only the colour tokens, and the chrome follows", async ({ page, initData }) => {
      test.setTimeout(120_000);
      const color = BG_COLORS.find((c) => c.key === key)!;
      const tokens = color[scheme];
      await page.goto("/");
      await saveBgColor(page, initData, key);
      try {
        await finishExam(page);
        const screens: string[] = [];
        await walkScreens(page, async (screen) => {
          screens.push(screen);
          expect.soft(await themeLeftovers(page, tokens), screen).toEqual([]);
          if (screen === "home") {
            // The bar follows the design: no visible border on a chosen colour.
            await expect(page.getByRole("navigation")).toHaveCSS("border-top-width", "1px");
            await expect(page.getByRole("navigation")).toHaveCSS("border-top-color", rgb(tokens.surface));
          }
          if (screen === "practice") {
            const toggle = page.getByRole("switch", { name: "Translate" });
            await expect(toggle).toHaveAttribute("aria-checked", "true");
            await expect(toggle).toHaveCSS("background-color", rgb(tokens.accent));
          }
        });
        expect(screens).toContain("exam-review");
        const chrome = await page.evaluate(() => (window as unknown as { __tgChrome: object }).__tgChrome);
        expect(chrome).toEqual({ header: tokens.bg, background: tokens.bg, bottomBar: tokens.bg });
      } finally {
        await saveBgColor(page, initData, null);
      }
    });
  });
}

test.describe("Default in a light Telegram theme", () => {
  test.use({ tgScheme: "light", colorScheme: "light" });

  test("keeps the Telegram track colour and gives the active tab the Telegram text colour", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator(".home__segment:not(.home__segment--on)").first()).toHaveCSS(
      "background-color",
      rgb(TG_THEMES.light.secondary_bg_color),
    );
    await expect(page.getByTestId("tab-home")).toHaveCSS("color", rgb(TG_THEMES.light.text_color));
  });

  test("Exam button keeps its accent outline, the streak circle uses the text colour, the tab bar has a hairline top border", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByTestId("home")).toBeVisible();
    await expect(page.locator(".btn--exam")).toHaveCSS("border-top-color", rgb(TG_THEMES.light.button_color));
    await expect(page.getByTestId("home-streak")).toHaveCSS("color", rgb(TG_THEMES.light.text_color));
    const bar = page.getByRole("navigation");
    await expect(bar).toHaveCSS("border-top-width", "1px");
    // Default has no guaranteed contrast between bar and page: a visible hairline.
    const [border, fill] = await bar.evaluate((el) => [
      getComputedStyle(el).borderTopColor,
      getComputedStyle(el).backgroundColor,
    ]);
    expect(border).not.toBe(fill);
    expect(border).not.toBe("rgba(0, 0, 0, 0)");
  });
});
