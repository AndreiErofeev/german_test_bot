// Settings background colour against the real backend: pick a swatch, the
// page background changes at once and survives a reload.
import { BG_COLORS } from "../src/bgColor";
import { expect, test } from "./fixtures";

function rgb(hex: string): string {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  return `rgb(${r}, ${g}, ${b})`;
}

const bodyBackground = (page: import("@playwright/test").Page) =>
  page.evaluate(() => getComputedStyle(document.body).backgroundColor);

test.describe("settings", () => {
  test("picking a colour changes the page background and survives a reload", async ({ page }) => {
    const mint = BG_COLORS.find((c) => c.key === "mint")!;
    await page.goto("/");
    await page.getByRole("button", { name: "Settings", exact: true }).click();

    await page.getByRole("radio", { name: "Mint" }).click();
    await expect(page.getByRole("radio", { name: "Mint" })).toHaveAttribute("aria-checked", "true");
    await expect.poll(() => bodyBackground(page)).toBe(rgb(mint.light.bg));

    await page.reload();
    await expect.poll(() => bodyBackground(page)).toBe(rgb(mint.light.bg));

    // back to Default so reruns start clean
    await page.getByRole("button", { name: "Settings", exact: true }).click();
    await page.getByRole("radio", { name: "Default" }).click();
    await expect(page.getByRole("radio", { name: "Default" })).toHaveAttribute("aria-checked", "true");
    await expect.poll(() => bodyBackground(page)).not.toBe(rgb(mint.light.bg));
  });

  test("the Saved confirmation does not move the swatches", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "Settings", exact: true }).click();
    const sky = page.getByRole("radio", { name: "Sky" });
    await expect(sky).toBeVisible();
    const before = await sky.boundingBox();
    // The live region stays in the accessibility tree while empty.
    await expect(page.getByTestId("settings-save-status")).toHaveCSS("display", "block");

    await page.getByRole("radio", { name: "Mint" }).click();
    await expect(page.getByTestId("settings-save-status")).toBeVisible();

    expect(await sky.boundingBox()).toEqual(before);

    await page.getByRole("radio", { name: "Default" }).click();
    await expect(page.getByRole("radio", { name: "Default" })).toHaveAttribute("aria-checked", "true");
  });
});
