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
  await expect(
    page.locator("form, .step").getByRole("button", { name: "Try again" }),
  ).toBeVisible();
  await page.locator(".step").getByRole("button", { name: "Back to settings" }).click();
  await expect(page.getByRole("button", { name: "Find my next job" })).toBeVisible();
});

test("stop returns to the filled form", async ({ page }) => {
  await page.locator(".step").getByRole("button", { name: "Stop search" }).click();

  await expect(page.getByRole("button", { name: "Find my next job" })).toBeVisible();
  await expect(page.getByText("Search stopped. Your settings are kept.")).toBeVisible();
});

test("the leave dialog covers the window", async ({ page }) => {
  await page.getByRole("button", { name: "My Jobs" }).first().click();

  const keep = page.getByRole("button", { name: "Keep running" });
  await expect(keep).toBeInViewport();
  expect((await keep.boundingBox())!.y).toBeGreaterThan(200);
});

test("the activity log spans the whole content width", async ({ page }) => {
  await page.setViewportSize({ width: 1344, height: 800 });
  await complete(page);
  const log = (await page
    .getByRole("group")
    .filter({ hasText: "Team activity log" })
    .boundingBox())!;
  const team = (await page.getByRole("region", { name: "Your AI team" }).boundingBox())!;

  expect(log.width).toBeCloseTo(team.width, 0);
  expect(log.y).toBeGreaterThanOrEqual(team.y + team.height);
});

test("the team block keeps its height whatever the agents report", async ({ page }) => {
  await page.setViewportSize({ width: 1344, height: 800 });
  const team = page.getByRole("region", { name: "Your AI team" });
  const height = async () => (await team.boundingBox())!.height;
  const idle = await height();

  for (const node of ["scout", "validate_jobs", "orchestrator", "tailor"]) {
    await page.evaluate((from) => {
      window.emit(from, "log", { message: "x".repeat(200) });
      window.emit(from, "complete");
    }, node);
    expect(await height()).toBe(idle);
  }
});
