import { test, expect, Page } from "@playwright/test";
import { openDashboard, startSearch } from "./stub";

async function reloadWithCv(page: Page, cv: object): Promise<void> {
  await page.addInitScript((value) => {
    window.cv = value;
  }, cv);
  await page.reload();
}

const PROCESSING = { has_cv: true, ingestion_status: "processing", filename: "new.pdf", log: [] };

async function goToPreferences(page: Page): Promise<void> {
  await page.getByRole("button", { name: /continue to preferences/i }).click();
}

test.beforeEach(async ({ page, baseURL }) => {
  await openDashboard(page, baseURL!);
});

test("a long log line does not widen a phone screen", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await startSearch(page);
  await page.evaluate(() =>
    window.emit("scout", "log", { message: `Scraping: https://example.com/${"a1b2".repeat(60)}` }),
  );

  await expect(page.getByRole("listitem", { name: "Scout" })).toContainText("Scraping");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test("a CV stuck in processing can still be replaced", async ({ page }) => {
  await reloadWithCv(page, PROCESSING);

  await expect(page.getByText("new.pdf")).toBeVisible();
  await expect(page.getByLabel("Replace")).toBeAttached();
});

test("a failed replacement is not announced as ready", async ({ page }) => {
  await reloadWithCv(page, PROCESSING);
  await expect(page.getByText("new.pdf")).toBeVisible();
  await page.evaluate(() => {
    window.cv = {
      has_cv: true,
      ingestion_status: "failed",
      ingestion_error: "Text too short.",
      previous_filename: "old.pdf",
      log: [],
    };
  });

  await expect(page.getByText("The new CV could not be used.")).toBeVisible();
  await expect(page.getByText("CV ready.")).toHaveCount(0);
});

test("preferences survive a reload before the search is started", async ({ page }) => {
  await goToPreferences(page);
  await page.getByLabel("Job title").fill("Data Engineer");
  await page.reload();
  await goToPreferences(page);

  await expect(page.getByLabel("Job title")).toHaveValue("Data Engineer");
});

test("on a phone the fields stack and the page keeps its spacing", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await goToPreferences(page);
  const title = (await page.getByLabel("Job title").boundingBox())!;
  const location = (await page.getByLabel("Location").boundingBox())!;
  const padding = await page
    .locator("#workspace")
    .evaluate((element) => getComputedStyle(element).paddingTop);

  expect(location.y).toBeGreaterThan(title.y + title.height);
  expect(padding).not.toBe("0px");
});

test("a new CV can be dropped on the current one", async ({ page }) => {
  const data = await page.evaluateHandle(() => {
    const transfer = new DataTransfer();
    transfer.items.add(new File(["x"], "photo.png", { type: "image/png" }));
    return transfer;
  });
  await page.getByText("cv.pdf").dispatchEvent("drop", { dataTransfer: data });

  await expect(page.getByText(/still using this cv/i)).toBeVisible();
});

test("Replace shows keyboard focus", async ({ page }) => {
  await page.getByLabel("Replace").focus();

  await expect(page.getByText("Replace", { exact: true })).toHaveCSS("outline-style", "solid");
});

test("Enter moves on from the preferences step", async ({ page }) => {
  await goToPreferences(page);
  await page.getByLabel("Job title").fill("Data Engineer");
  await page.getByLabel("Job title").press("Enter");

  await expect(page.getByRole("button", { name: "Find my next job" })).toBeVisible();
});

test("the Validator counts only offers it checked", async ({ page }) => {
  await startSearch(page);
  await page.evaluate(() => {
    for (const [index, stage] of ["found", "found", "active", "expired"].entries()) {
      window.emit("validate_jobs", "job", {
        stage: index === 3 ? "found" : stage,
        title: `Offer ${index}`,
        company: "Acme",
        url: `https://example.com/${index}`,
      });
    }
    window.emit("validate_jobs", "job", {
      stage: "expired",
      title: "Offer 3",
      company: "Acme",
      url: "https://example.com/3",
    });
    window.emit("validate_jobs", "complete");
  });

  await expect(page.getByRole("listitem", { name: "Validator" })).toContainText(
    "1 live, 1 expired",
  );
});

test("no offers at all is not blamed on the threshold", async ({ page }) => {
  await startSearch(page);
  await page.evaluate(() => {
    window.emit("workflow", "complete", {
      all_jobs: [],
      shortlisted_jobs: [],
      rejected_jobs: [],
      status: "ok",
      error_count: 0,
    });
    window.finish();
  });

  await expect(page.getByText(/no offers to score/i)).toBeVisible();
});
