import { Page } from "@playwright/test";

// The proxy only checks that the cookie exists; the layout reads the email from it
export async function signIn(page: Page, baseURL: string): Promise<void> {
  // a real backend would reject the made-up token; tests override this to say otherwise
  await page.route("**/api/llm/status", (route) =>
    route.fulfill({ json: { provider: "ollama", ready: true, external: false, models: {} } }),
  );
  await page
    .context()
    .addCookies([
      { name: "access_token", value: "x.eyJlbWFpbCI6InVpQHRlc3QuZGV2In0.x", url: baseURL },
    ]);
}
