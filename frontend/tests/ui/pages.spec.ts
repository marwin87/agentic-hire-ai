import { test, expect } from "@playwright/test";
import { signIn } from "./session";

for (const path of ["/login", "/signup"]) {
  test(`${path} carries the brand heading`, async ({ page }) => {
    await page.goto(path);
    await expect(page.getByRole("heading", { name: "Agentic Hire AI" })).toBeVisible();
  });
}

test("removing a job confirms it", async ({ page, baseURL }) => {
  await signIn(page, baseURL!);
  let jobs = [
    { id: "1", title: "Python Dev", company: "Acme", url: "https://example.com", match_score: 0.8 },
  ];
  await page.route("**/api/jobs**", (route) => {
    if (route.request().method() === "DELETE") {
      jobs = [];
      return route.fulfill({ status: 204 });
    }
    return route.fulfill({ json: { page: 1, page_size: 10, total_count: jobs.length, jobs } });
  });
  await page.goto("/dashboard/jobs");

  await page.getByRole("button", { name: "Remove Python Dev" }).click();

  await expect(page.getByText("Removed from My Jobs.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Go to search" })).toBeVisible();
});
