import { test, expect } from "@playwright/test";
import { openDashboard } from "./stub";

// where the team stands in public/images/hero.jpg
const PHOTO = { width: 1344, height: 756, headTop: 345 };

test.beforeEach(async ({ page, baseURL }) => {
  await openDashboard(page, baseURL!);
  await page.getByRole("heading", { name: /let agents do the searching/i }).waitFor();
});

test("the team is one photo, with no figures laid over it", async ({ page }) => {
  await expect(page.locator(".hero")).toHaveCSS("background-image", /images\/hero\.jpg/);
  await expect(page.locator(".hero img")).toHaveCount(0);
});

for (const width of [1101, 1344, 1920, 2560]) {
  test(`at ${width}px nobody's head is cut off`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    const hero = (await page.locator(".hero").boundingBox())!;
    const scale = Math.max(hero.width / PHOTO.width, hero.height / PHOTO.height);
    const cutFromTop = PHOTO.height * scale - hero.height;

    expect(PHOTO.headTop * scale).toBeGreaterThanOrEqual(cutFromTop);
  });
}

test("on a phone the team is shown under the text", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 });
  const under = await page.locator(".hero").evaluate((node) => {
    const style = getComputedStyle(node, "::after");
    return { image: style.backgroundImage, height: parseFloat(style.height) };
  });

  expect(under.image).toContain("images/hero.jpg");
  expect(under.height).toBeGreaterThan(200);
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth),
  ).toBeLessThanOrEqual(0);
});
