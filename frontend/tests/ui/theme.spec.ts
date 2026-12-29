import { test, expect } from "@playwright/test";
import { signIn } from "./session";

test("light is the default and a stored cyber theme falls back to it", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("theme", "cyber"));
  await page.goto("/login");

  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
});

test("headings are bold, as in the approved design", async ({ page }) => {
  await page.goto("/login");

  await expect(page.getByRole("heading", { name: "Agentic Hire AI" })).toHaveCSS(
    "font-weight",
    "700",
  );
});

test("plain section headings are bold too", async ({ page, baseURL }) => {
  await signIn(page, baseURL!);
  await page.route("**/api/jobs**", (route) =>
    route.fulfill({ json: { page: 1, page_size: 10, total_count: 0, jobs: [] } }),
  );
  await page.goto("/dashboard/jobs");

  await expect(page.getByRole("heading", { name: "My Jobs" })).toHaveCSS("font-weight", "700");
});

test("a choice saved by the old app is ignored, a new one is kept", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("theme", "dark"));
  await page.goto("/login");

  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
});

test("the chosen theme survives a reload", async ({ page, baseURL }) => {
  await signIn(page, baseURL!);
  await page.route("**/api/jobs**", (route) =>
    route.fulfill({ json: { page: 1, page_size: 10, total_count: 0, jobs: [] } }),
  );
  await page.goto("/dashboard/jobs");
  await page.getByRole("button", { name: "Dark mode" }).click();
  await page.reload();

  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
});
