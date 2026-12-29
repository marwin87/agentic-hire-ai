import { test, expect } from "@playwright/test";
import { openDashboard } from "./stub";

test.beforeEach(async ({ page, baseURL }) => {
  await openDashboard(page, baseURL!);
  await page.getByRole("heading", { name: /let agents do the searching/i }).waitFor();
});

for (const width of [1920, 1344, 1000, 390]) {
  test(`at ${width}px the crew do not stand in each other`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    const boxes = [];
    for (const figure of await page.locator(".crew-art img").all()) {
      boxes.push((await figure.boundingBox())!);
    }
    for (let index = 1; index < boxes.length; index++) {
      const left = boxes[index - 1];
      expect(boxes[index].x).toBeGreaterThanOrEqual(left.x + left.width - 0.5);
    }
    const art = (await page.locator(".crew-art").boundingBox())!;
    expect(boxes[0].x).toBeGreaterThanOrEqual(art.x - 0.5);
    expect(boxes[3].x + boxes[3].width).toBeLessThanOrEqual(art.x + art.width + 0.5);
  });
}

test("the photo shows its floor", async ({ page }) => {
  await expect(page.locator(".hero")).toHaveCSS("background-position", /50% 100%$/);
});

test("the crew stand without shadows", async ({ page }) => {
  await expect(page.locator(".crew-art .figure i")).toHaveCount(0);
  for (const image of await page.locator(".crew-art img").all()) {
    await expect(image).toHaveCSS("filter", "none");
  }
});
