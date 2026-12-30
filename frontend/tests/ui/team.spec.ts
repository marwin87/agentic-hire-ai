import { test, expect, Page } from "@playwright/test";
import { openDashboard, startSearch } from "./stub";

const team = (page: Page) => page.getByRole("region", { name: "Your AI team" });
const card = (page: Page, name: string) => team(page).getByRole("listitem", { name });
const message = (page: Page) => team(page).locator(".says-team p");

test.beforeEach(async ({ page, baseURL }) => {
  await openDashboard(page, baseURL!);
});

test("the team leads through the steps with the app's own actions", async ({ page }) => {
  await expect(card(page, "Scout")).toContainText("Talking");
  await expect(message(page)).toContainText("Got your CV");
  await team(page).getByRole("button", { name: "Continue", exact: true }).click();

  await expect(card(page, "Orchestrator")).toContainText("Talking");
  await page.getByLabel("Job title").fill("Developer");
  await team(page).getByRole("button", { name: "Continue", exact: true }).click();

  await expect(message(page)).toContainText("60% or better");
  await team(page).getByRole("button", { name: "Change threshold" }).click();
  await expect(page.getByRole("slider")).toBeFocused();
  await team(page).getByRole("button", { name: "Sounds good, start" }).click();

  await expect(card(page, "Scout")).toContainText("Working");
  await expect(card(page, "Tailor")).toContainText("Waiting");
});

test("without a CV the Scout asks for one", async ({ page }) => {
  await page.addInitScript(() => {
    window.cv = { has_cv: false, ingestion_status: "none", log: [] };
  });
  await page.reload();
  await expect(message(page)).toContainText("start with your CV");

  const chooser = page.waitForEvent("filechooser");
  await team(page).getByRole("button", { name: "Choose CV file" }).click();
  await chooser;
});

test("clicking an agent explains it without changing who works", async ({ page }) => {
  await startSearch(page);
  await card(page, "Tailor").getByRole("button").click();

  await expect(message(page)).toContainText("worth applying for and what is missing");
  await expect(message(page)).toContainText("Right now: waiting.");
  await expect(card(page, "Scout")).toContainText("Working");
  await team(page).getByRole("button", { name: "Back to the team update" }).click();
  await expect(message(page)).toContainText("searching job boards");
});

test("finished work is listed round by round and survives a reload", async ({ page }) => {
  await startSearch(page);
  await page.evaluate(() => {
    const offer = { stage: "found", title: "Offer", company: "Acme", url: "https://e.com/1" };
    window.emit("scout", "job", offer);
    window.emit("scout", "complete");
    window.emit("validate_jobs", "job", { ...offer, stage: "active" });
    window.emit("validate_jobs", "complete");
    window.emit("scout", "log", { message: "again" });
    window.emit("scout", "job", { ...offer, url: "https://e.com/2" });
    window.emit("scout", "complete");
    window.emit("orchestrator", "job", { ...offer, stage: "scored", score: 0.9 });
    window.emit("orchestrator", "complete");
    window.emit("tailor", "job", { ...offer, stage: "ready", score: 0.9 });
    window.emit("tailor", "complete");
    window.emit("workflow", "complete", {
      all_jobs: [],
      shortlisted_jobs: [],
      rejected_jobs: [],
      status: "ok",
      error_count: 0,
    });
    window.finish();
  });
  const lines = [
    "Scout discovered 1 offer.",
    "Validator checked offers: 1 live, 0 expired.",
    "Scout discovered 2 offers.",
    "Orchestrator scored 1 offer.",
    "Tailor prepared 1 verdict.",
  ];
  const activity = team(page).getByRole("list", { name: "Team activity" });

  await expect(activity.getByRole("listitem")).toHaveText(lines);
  await page.reload();
  await expect(activity.getByRole("listitem")).toHaveText(lines);
});

test("the pointer of the message sits under whoever speaks", async ({ page }) => {
  await page.setViewportSize({ width: 1344, height: 860 });
  await startSearch(page);
  for (const [node, name] of [
    ["orchestrator", "Orchestrator"],
    ["tailor", "Tailor"],
  ]) {
    await page.evaluate((from) => window.emit(from, "log", { message: "x" }), node);
    await expect(card(page, name)).toContainText("Working");
    // the bubble holds each message for 5 s before it moves to the next speaker
    await expect
      .poll(
        async () => {
          const box = (await card(page, name).boundingBox())!;
          const pointer = await team(page)
            .locator(".says-team")
            .evaluate(
              (panel) =>
                panel.getBoundingClientRect().left +
                parseFloat(getComputedStyle(panel, "::before").left) +
                6,
            );
          return Math.abs(pointer - (box.x + box.width / 2));
        },
        { timeout: 10_000 },
      )
      .toBeLessThan(3);
  }
});

test("on a phone the team fits and comes before the form", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(card(page, "Scout")).toBeVisible();
  const box = (await team(page).boundingBox())!;
  const form = (await page.getByRole("list", { name: "Progress" }).boundingBox())!;

  expect(box.y + box.height).toBeLessThanOrEqual(form.y);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test("the newest finished work stays in view", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await startSearch(page);
  await page.evaluate(() => {
    for (let round = 0; round < 8; round++) window.emit("scout", "complete");
    window.emit("validate_jobs", "complete");
  });
  const activity = team(page).getByRole("list", { name: "Team activity" });

  await expect(activity.getByRole("listitem")).toHaveCount(9);
  await expect(activity.getByRole("listitem").last()).toBeInViewport({ ratio: 1 });
});
