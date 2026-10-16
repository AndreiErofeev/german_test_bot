// A chosen colour reaches every control and the Telegram chrome: no screen
// keeps a Telegram theme colour on a coloured page.
import { BG_COLORS } from "../src/bgColor";
import { expect, saveBgColor, test } from "./fixtures";
import { themeLeftovers, walkScreens } from "./screens";

const CASES = [
  { key: "graphite", scheme: "light" },
  { key: "rose", scheme: "dark" },
  { key: "sky", scheme: "light" },
] as const;

for (const { key, scheme } of CASES) {
  test.describe(`${key} in a ${scheme} Telegram theme`, () => {
    test.use({ tgScheme: scheme, colorScheme: scheme });

    test("every screen uses only the colour tokens, and the chrome follows", async ({ page, initData }) => {
      const color = BG_COLORS.find((c) => c.key === key)!;
      const tokens = color[scheme];
      await page.goto("/");
      await saveBgColor(page, initData, key);
      try {
        await walkScreens(page, async (screen) => {
          expect.soft(await themeLeftovers(page, Object.values(tokens)), screen).toEqual([]);
        });
        const chrome = await page.evaluate(() => (window as unknown as { __tgChrome: object }).__tgChrome);
        expect(chrome).toEqual({ header: tokens.bg, background: tokens.bg, bottomBar: tokens.bg });
      } finally {
        await saveBgColor(page, initData, null);
      }
    });
  });
}
