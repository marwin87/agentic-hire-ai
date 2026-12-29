import { test, expect } from "@playwright/test";
import { openDashboard } from "./stub";

test.beforeEach(async ({ page, baseURL }) => {
  await openDashboard(page, baseURL!);
});

test("guides through three steps and sends one criteria sentence", async ({ page }) => {
  await expect(page.getByRole("heading", { name: /let agents do the searching/i })).toBeVisible();
  await page.getByRole("button", { name: /continue to preferences/i }).click();
  await page.getByRole("button", { name: /continue to search settings/i }).click();
  await expect(page.getByText("Tell us the job title first.")).toBeVisible();

  await page.getByLabel("Job title").fill("Python Developer");
  await page
    .getByRole("group", { name: "Work mode" })
    .getByRole("button", { name: "Remote" })
    .click();
  await page.getByRole("button", { name: /continue to search settings/i }).click();
  await page.getByRole("button", { name: /highly relevant/i }).click();
  await page.getByRole("button", { name: "Find my next job" }).click();

  await expect
    .poll(() => page.evaluate(() => window.sent))
    .toEqual({
      criteria: "Python Developer, remote",
      score_threshold: 0.8,
    });
});

const photo = { name: "photo.png", mimeType: "image/png", buffer: Buffer.from("x") };

test("a wrong file is refused", async ({ page }) => {
  await page.addInitScript(() => {
    window.cv = { has_cv: false, ingestion_status: "none", log: [] };
  });
  await page.reload();
  await page.getByLabel(/drop your cv here/i).setInputFiles(photo);

  await expect(page.getByText("Only PDF or DOCX files are accepted.")).toBeVisible();
});

test("a wrong replacement keeps the current CV", async ({ page }) => {
  await page.getByLabel("Replace").setInputFiles(photo);

  await expect(page.getByText(/still using this cv/i)).toBeVisible();
  await expect(page.getByRole("button", { name: /continue to preferences/i })).toBeEnabled();
});

test("a failed replacement keeps the previous CV usable", async ({ page }) => {
  await page.addInitScript(() => {
    window.cv = {
      has_cv: true,
      ingestion_status: "failed",
      ingestion_error: "Text too short.",
      previous_filename: "old.pdf",
      log: [],
    };
  });
  await page.reload();

  await expect(page.getByText("old.pdf")).toBeVisible();
  await expect(page.getByText(/still using this cv/i)).toBeVisible();
  await expect(page.getByRole("button", { name: /continue to preferences/i })).toBeEnabled();
});

test("no sideways scrolling on a phone", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByRole("button", { name: /continue to preferences/i })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test("while the CV is processed the latest log line is shown", async ({ page }) => {
  await page.addInitScript(() => {
    window.cv = {
      has_cv: true,
      ingestion_status: "processing",
      filename: "cv.pdf",
      log: [{ at: 1, message: "Page 1/2 transcribed" }],
    };
  });
  await page.reload();

  await expect(page.getByRole("status")).toHaveText("Page 1/2 transcribed");
});

test("the hero has no button of its own", async ({ page }) => {
  await expect(page.getByRole("heading", { name: /let agents do the searching/i })).toBeVisible();
  await expect(page.getByRole("link", { name: /start with your cv/i })).toHaveCount(0);
});

test("in the team tile the Scout faces the same way as the others", async ({ page }) => {
  const scout = page.getByRole("listitem", { name: "Scout" }).locator(".face");

  await expect(scout).toHaveCSS("transform", "matrix(-1, 0, 0, 1, 0, 0)");
});

test("in the hero the Tailor is mirrored", async ({ page }) => {
  await expect(page.locator('.crew-art img[src*="tailor"]')).toHaveCSS(
    "transform",
    "matrix(-1, 0, 0, 1, 0, 0)",
  );
});

for (const width of [1344, 390]) {
  test(`at ${width}px there is floor under the crew's feet`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    const hero = (await page.locator(".hero").boundingBox())!;
    for (const figure of await page.locator(".crew-art img").all()) {
      const box = (await figure.boundingBox())!;
      expect(hero.y + hero.height - (box.y + box.height)).toBeGreaterThanOrEqual(12);
    }
  });
}

test("several options can be chosen, No preference stands alone", async ({ page }) => {
  await page.getByRole("button", { name: /continue to preferences/i }).click();
  await page.getByLabel("Job title").fill("Developer");
  for (const [group, options] of [
    ["Work mode", ["Remote", "Hybrid"]],
    ["Experience level", ["Mid", "Senior"]],
    ["Employment type", ["B2B", "Permanent"]],
    ["Anything we should avoid?", ["No relocation", "No on-site jobs"]],
  ] as const) {
    const buttons = page.getByRole("group", { name: group });
    for (const option of options) await buttons.getByRole("button", { name: option }).click();
    for (const option of options) {
      await expect(buttons.getByRole("button", { name: option })).toHaveAttribute(
        "aria-pressed",
        "true",
      );
    }
  }

  const mode = page.getByRole("group", { name: "Work mode" });
  await mode.getByRole("button", { name: "No preference" }).click();
  await expect(mode.getByRole("button", { name: "Remote" })).toHaveAttribute(
    "aria-pressed",
    "false",
  );
  await mode.getByRole("button", { name: "Hybrid" }).click();
  await expect(mode.getByRole("button", { name: "No preference" })).toHaveAttribute(
    "aria-pressed",
    "false",
  );
});

test("Back and Edit preferences are not underlined and line up with the text", async ({ page }) => {
  await page.getByRole("button", { name: /continue to preferences/i }).click();
  const back = page.getByRole("button", { name: "← Back" });
  await expect(back).toHaveCSS("text-decoration-line", "none");

  await page.getByLabel("Job title").fill("Developer");
  await page.getByRole("button", { name: /continue to search settings/i }).click();
  const edit = page.getByRole("button", { name: "Edit preferences" });
  await expect(edit).toHaveCSS("text-decoration-line", "none");
  await expect(edit).toHaveCSS("padding-left", "0px");
  const summary = (await page.getByText("Developer", { exact: true }).boundingBox())!;
  expect((await edit.boundingBox())!.x).toBeCloseTo(summary.x, 0);
});

test("the activity log is there on every step, even before anything happens", async ({ page }) => {
  const log = page.getByText("Activity log", { exact: true });
  await expect(log).toBeVisible();
  await page.getByRole("button", { name: /continue to preferences/i }).click();
  await expect(log).toBeVisible();
  await page.getByLabel("Job title").fill("Developer");
  await page.getByRole("button", { name: /continue to search settings/i }).click();
  await expect(log).toBeVisible();
  await log.click();
  await expect(page.getByText("Nothing yet. Upload a CV or start a search.")).toBeVisible();
});
