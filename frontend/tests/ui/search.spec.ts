import { test, expect, Page } from "@playwright/test";
import { openDashboard, startSearch } from "./stub";

async function complete(page: Page, url = "https://example.com/1"): Promise<void> {
  await page.evaluate((link) => {
    const match = {
      id: "1",
      title: "Senior Python Engineer",
      company: "Acme",
      url: link,
      match_score: 0.87,
      analysis: "Core stack aligns.",
      strengths: ["Python"],
      gaps: ["Kubernetes"],
      evaluation: "portal -> x\n\nStrong fit.",
      error: null,
    };
    const weak = { ...match, id: "2", title: "iOS Developer", match_score: 0.3, evaluation: null };
    window.emit("workflow", "complete", {
      all_jobs: [match, weak],
      shortlisted_jobs: [match],
      rejected_jobs: [weak],
      status: "ok",
      error_count: 0,
    });
    window.finish();
  }, url);
}

test.beforeEach(async ({ page, baseURL }) => {
  await openDashboard(page, baseURL!);
  await startSearch(page);
});

test("groups the offers and lets the Tailor explain", async ({ page }) => {
  await complete(page);

  await expect(
    page.getByRole("heading", { name: "Your AI team found 2 opportunities." }),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name: "Highly relevant" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Other opportunities" })).toBeVisible();
  await expect(page.getByText("Why we recommend this job")).toBeVisible();
  await expect(page.getByText("Strong fit.")).toBeVisible();
  await page.getByRole("button", { name: "View details" }).click();
  await expect(page.getByText("Core stack aligns.").first()).toBeVisible();

  await page.reload();
  await expect(page.getByRole("heading", { name: /found 2 opportunities/ })).toBeVisible();
});

test("an unsafe offer url is not linked", async ({ page }) => {
  await complete(page, "javascript:alert(1)");

  await expect(page.getByRole("heading", { name: /found 2 opportunities/ })).toBeVisible();
  await expect(page.getByRole("link", { name: /open posting/i })).toHaveCount(0);
});

test("a failure between two steps marks the last speaker and offers a way out", async ({
  page,
}) => {
  await page.evaluate(() => {
    window.emit("scout", "log", { message: "searching" });
    window.emit("scout", "complete");
    window.finish();
  });

  await expect(page.getByRole("listitem", { name: "Scout" })).toContainText("Error");
  await expect(page.getByRole("button", { name: "Try again" })).toBeVisible();
  await page.getByRole("button", { name: "Back to settings" }).click();
  await expect(page.getByRole("button", { name: "Find my next job" })).toBeVisible();
});

test("stop returns to the filled form", async ({ page }) => {
  await page.getByRole("button", { name: "Stop search" }).click();

  await expect(page.getByRole("button", { name: "Find my next job" })).toBeVisible();
  await expect(page.getByText("Search stopped. Your settings are kept.")).toBeVisible();
});

test("the leave dialog covers the window", async ({ page }) => {
  await page.getByRole("button", { name: "My Jobs" }).first().click();

  const keep = page.getByRole("button", { name: "Keep running" });
  await expect(keep).toBeInViewport();
  expect((await keep.boundingBox())!.y).toBeGreaterThan(200);
});

test("the activity log spans the whole content width, under the team", async ({ page }) => {
  await page.setViewportSize({ width: 1344, height: 800 });
  await page.evaluate(() => window.emit("scout", "log", { message: "Searching" }));
  await complete(page);
  const log = (await page.getByRole("group").filter({ hasText: "Activity log" }).boundingBox())!;
  const team = (await page.getByRole("complementary").boundingBox())!;

  expect(log.x + log.width).toBeCloseTo(team.x + team.width, 0);
  expect(log.y).toBeGreaterThanOrEqual(team.y + team.height);
});

test("the team panel keeps its height whatever an agent reports", async ({ page }) => {
  await page.setViewportSize({ width: 1344, height: 800 });
  const panel = page.getByRole("complementary");
  const height = async () => (await panel.boundingBox())!.height;
  const idle = await height();

  await page.evaluate(() => window.emit("scout", "log", { message: "Searching" }));
  await expect(panel).toContainText("Working · Searching");
  expect(await height()).toBe(idle);

  const long = "Scraping: https://example.com/jobs/senior-python-developer-warsaw-remote-b2b-1234";
  await page.evaluate((message) => window.emit("scout", "log", { message }), long.repeat(3));
  await expect(panel).toContainText("Scraping");
  expect(await height()).toBe(idle);

  const rows = await panel.getByRole("listitem").all();
  for (let index = 1; index < rows.length; index++) {
    const above = (await rows[index - 1].boundingBox())!;
    const gap = (await rows[index].boundingBox())!.y - (above.y + above.height);
    expect(gap).toBeGreaterThanOrEqual(6);
    expect(gap).toBeLessThanOrEqual(8);
  }
});
