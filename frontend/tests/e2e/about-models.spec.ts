/**
 * Risk: the UI claims data stays local while the backend uses a cloud provider.
 * Nothing is stubbed: the About page must say what the running API reports.
 */

import { test, expect } from "@playwright/test";

const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8001";

test.describe("About page — the models really in use", () => {
  let testEmail: string;
  let accessToken: string;

  test.beforeEach(async ({ page, request, baseURL }) => {
    testEmail = `about-e2e-${Date.now()}-${Math.random().toString(36).slice(2, 7)}@example.com`;
    const password = "AboutTest1!";
    const response = await request.post(`${BACKEND_URL}/api/signup`, {
      data: { email: testEmail, password, password_confirm: password },
    });
    expect(response.status()).toBe(200);
    accessToken = ((await response.json()) as { access_token: string }).access_token;
    await page.context().addCookies([{ name: "access_token", value: accessToken, url: baseURL! }]);
  });

  test.afterEach(async ({ request }) => {
    await request.delete(`${BACKEND_URL}/api/internal/test-users`, {
      data: { email: testEmail },
    });
  });

  test("names the provider and models the API reports", async ({ page, request }) => {
    const reported = (await (
      await request.get(`${BACKEND_URL}/api/llm/status`, {
        headers: { Authorization: `Bearer ${accessToken}` },
      })
    ).json()) as { external: boolean; models: Record<string, string> };

    await page.goto("/dashboard");
    await page.getByRole("button", { name: /^Account:/ }).click();
    await page.getByRole("link", { name: "About" }).click();

    const main = page.getByRole("main");
    await expect(main.getByRole("cell", { name: reported.models.vision }).first()).toBeVisible();
    await expect(
      main.getByRole("cell", { name: reported.models.embeddings }).first(),
    ).toBeVisible();
    await expect(main.getByText(/sent to external models/)).toHaveCount(reported.external ? 1 : 0);
  });
});
