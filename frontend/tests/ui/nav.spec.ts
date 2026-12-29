import { test, expect, Page } from "@playwright/test";
import { signIn } from "./session";

test.beforeEach(async ({ page, baseURL }) => {
  await signIn(page, baseURL!);
  await page.route("**/api/jobs**", (route) =>
    route.fulfill({ json: { page: 1, page_size: 10, total_count: 0, jobs: [] } }),
  );
  await page.goto("/dashboard/jobs");
});

const account = (page: Page) => page.getByRole("button", { name: "Account: ui" });

test("the user is named, and sign out sits in their menu", async ({ page }) => {
  const signOut = page.getByRole("button", { name: "Sign out" });
  await expect(account(page)).toContainText("ui");
  await expect(signOut).toBeHidden();

  await account(page).click();
  await expect(page.getByText("ui@test.dev")).toBeVisible();
  await expect(signOut).toBeInViewport();

  await page.keyboard.press("Escape");
  await expect(signOut).toBeHidden();
});

test("sign out leaves the app", async ({ page }) => {
  await page.route("**/api/auth/logout", async (route) => {
    await page.context().clearCookies();
    await route.fulfill({ json: {} });
  });
  await account(page).click();
  await page.getByRole("button", { name: "Sign out" }).click();

  await expect(page).toHaveURL(/\/login/);
});

test("the theme is an icon button that shows what it switches to", async ({ page }) => {
  const toggle = page.getByRole("button", { name: "Dark mode" });
  await expect(toggle).toHaveText("");
  await toggle.click();

  await expect(page.getByRole("button", { name: "Light mode" })).toBeVisible();
});

test("on a phone only the avatar shows and the menu fits", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByText("ui", { exact: true }).first()).toBeHidden();
  await account(page).click();

  await expect(page.getByRole("button", { name: "Sign out" })).toBeInViewport({ ratio: 1 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});
