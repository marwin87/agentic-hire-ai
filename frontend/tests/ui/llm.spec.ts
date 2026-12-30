import { test, expect, Page } from "@playwright/test";
import { signIn } from "./session";
import { openDashboard, startSearch } from "./stub";

const models = { scout: "m1", orchestrator: "m2", tailor: "m3", vision: "m4", embeddings: "m5" };
const ready = { provider: "ollama", ready: true, external: false, problem: null, models };

async function open(
  page: Page,
  baseURL: string,
  status: () => object,
  cv: object = { has_cv: false },
) {
  await signIn(page, baseURL);
  await page.route("**/api/llm/status", (route) => route.fulfill({ json: status() }));
  await page.route("**/api/cv/status", (route) => route.fulfill({ json: cv }));
  await page.goto("/dashboard");
}

test("a CV made with another model is asked for again", async ({ page, baseURL }) => {
  await open(page, baseURL!, () => ready, {
    has_cv: true,
    filename: "resume.pdf",
    ingestion_status: "failed",
    ingestion_error: "The AI model has changed. Upload your CV again.",
  });

  await expect(page.getByText("The AI model has changed.")).toBeVisible();
});

test("without a working model the page is blocked and says why", async ({ page, baseURL }) => {
  let status: object = { ...ready, ready: false, problem: "Cannot reach Ollama." };
  await open(page, baseURL!, () => status);

  await expect(page.getByRole("alert").filter({ hasText: "Cannot reach Ollama." })).toBeVisible();
  await expect(page.locator("[inert]")).toHaveCount(1);

  status = ready;
  await expect(page.locator("[inert]")).toHaveCount(0, { timeout: 15_000 });
  await expect(page.getByText("Cannot reach Ollama.")).toHaveCount(0);
});

test("My Jobs is blocked as well", async ({ page, baseURL }) => {
  await signIn(page, baseURL!);
  await page.route("**/api/llm/status", (route) =>
    route.fulfill({ json: { ...ready, ready: false, problem: "Missing." } }),
  );
  await page.route("**/api/jobs**", (route) =>
    route.fulfill({ json: { page: 1, page_size: 10, total_count: 0, jobs: [] } }),
  );
  await page.goto("/dashboard/jobs");

  await expect(page.locator("[inert]")).toHaveCount(1);
});

test("OpenRouter is announced as external", async ({ page, baseURL }) => {
  await open(page, baseURL!, () => ({ ...ready, provider: "openrouter", external: true }));
  await expect(page.getByText(/sent to external models/)).toBeVisible();
});

test("local models show no warning", async ({ page, baseURL }) => {
  await open(page, baseURL!, () => ready);
  await expect(page.getByRole("heading", { name: /start with your CV/ })).toBeVisible();
  await expect(page.getByText(/sent to external models/)).toHaveCount(0);
});

test("About is in the user menu and names the models", async ({ page, baseURL }) => {
  await open(page, baseURL!, () => ({ ...ready, ready: false, problem: "Missing." }));
  await page.getByRole("button", { name: "Account: ui" }).click();
  await page.getByRole("link", { name: "About" }).click();

  await expect(page.getByRole("heading", { name: "About Agentic Hire AI" })).toBeVisible();
  await expect(page.getByText("Ollama (local)")).toBeVisible();
  await expect(page.getByRole("cell", { name: "m4" })).toBeVisible();
  await expect(page.getByText(/processed on the machine that runs Ollama/)).toBeVisible();
  await expect(page.locator("[inert]")).toHaveCount(0);
  // the menu closes on the way
  await expect(page.getByRole("button", { name: "Sign out" })).toBeHidden();
});

test("About says when data leaves the machine", async ({ page, baseURL }) => {
  await open(page, baseURL!, () => ({ ...ready, provider: "openrouter", external: true }));
  await page.getByRole("button", { name: "Account: ui" }).click();
  await page.getByRole("link", { name: "About" }).click();

  await expect(page.getByText("OpenRouter (cloud)")).toBeVisible();
  await expect(page.getByRole("main").getByText(/sent to external models/)).toBeVisible();
});

test("About stays closed while a search runs", async ({ page, baseURL }) => {
  await openDashboard(page, baseURL!);
  await startSearch(page);
  await page.getByRole("button", { name: "Account: ui" }).click();

  await expect(page.getByRole("button", { name: "About (after the search)" })).toBeDisabled();
});

// The API restarts whenever .env is fixed, so single requests do fail.
// The test moves the API between states instead of counting requests.
async function openWithApi(page: Page, baseURL: string, start: "down" | "broken") {
  let state: "down" | "broken" | "ready" = start;
  await signIn(page, baseURL);
  await page.route("**/api/llm/status", (route) => {
    if (state === "down")
      return route.fulfill({ status: 503, json: { error: "backend_unreachable" } });
    return route.fulfill({
      json: state === "ready" ? ready : { ...ready, ready: false, problem: "Broken." },
    });
  });
  await page.route("**/api/cv/status", (route) => route.fulfill({ json: { has_cv: false } }));
  const failure = page.waitForResponse(
    (response) => response.url().includes("/api/llm/status") && response.status() === 503,
    { timeout: 20_000 },
  );
  await page.goto("/dashboard");
  return { failure, set: (next: typeof state) => (state = next) };
}

test("the page unlocks although a re-check failed", async ({ page, baseURL }) => {
  const api = await openWithApi(page, baseURL!, "broken");
  await expect(page.getByText("Broken.")).toBeVisible();

  api.set("down");
  await api.failure;
  api.set("ready");

  await expect(page.getByText("Broken.")).toHaveCount(0, { timeout: 15_000 });
  await expect(page.locator("[inert]")).toHaveCount(0);
});

test("a failed first check is repeated", async ({ page, baseURL }) => {
  const api = await openWithApi(page, baseURL!, "down");
  await api.failure;
  api.set("broken");

  await expect(page.getByText("Broken.")).toBeVisible({ timeout: 15_000 });
});

test("a refused search says why", async ({ page, baseURL }) => {
  await page.route("**/api/workflow/stream", (route) =>
    route.fulfill({
      status: 409,
      json: { detail: "The AI model has changed. Upload your CV again." },
    }),
  );
  await open(page, baseURL!, () => ready, {
    has_cv: true,
    ingestion_status: "completed",
    filename: "cv.pdf",
  });
  await startSearch(page);

  await expect(page.getByText("The AI model has changed.").first()).toBeVisible();
});

test("external models under Ollama are not called local", async ({ page, baseURL }) => {
  await open(page, baseURL!, () => ({ ...ready, external: true }));
  await expect(page.getByText("External models are in use.")).toBeVisible();
  await expect(page.getByText(/OpenRouter/)).toHaveCount(0);

  await page.getByRole("button", { name: "Account: ui" }).click();
  await page.getByRole("link", { name: "About" }).click();
  await expect(page.getByRole("main").getByText(/sent to external models/)).toBeVisible();
  await expect(page.getByText(/processed on the machine/)).toHaveCount(0);
});

for (const [name, status, shown] of [
  ["connected", ready, "Ollama connection: Connected"],
  ["not ready", { ...ready, ready: false, problem: "Down." }, "Ollama connection: Not ready"],
] as const) {
  test(`About shows Ollama as ${name}`, async ({ page, baseURL }) => {
    await open(page, baseURL!, () => status);
    await page.goto("/dashboard/about");

    await expect(page.getByRole("main").getByText(shown)).toBeVisible();
  });
}

test("About claims no Ollama connection under OpenRouter", async ({ page, baseURL }) => {
  await open(page, baseURL!, () => ({ ...ready, provider: "openrouter", external: true }));
  await page.goto("/dashboard/about");

  await expect(page.getByText("OpenRouter (cloud)")).toBeVisible();
  await expect(page.getByText(/Ollama connection/)).toHaveCount(0);
});

test("Ollama stopping is noticed on an open page", async ({ page, baseURL }) => {
  let status: object = ready;
  await open(page, baseURL!, () => status);
  await expect(page.getByRole("heading", { name: /start with your CV/ })).toBeVisible();

  status = { ...ready, ready: false, problem: "Cannot reach Ollama." };

  await expect(page.getByText("Cannot reach Ollama.")).toBeVisible({ timeout: 15_000 });
  await expect(page.locator("[inert]")).toHaveCount(1);
});

test("a running search can still be stopped when Ollama goes away", async ({ page, baseURL }) => {
  await openDashboard(page, baseURL!);
  await startSearch(page);
  await page.evaluate(() => {
    const realFetch = window.fetch;
    window.fetch = async (input, init) =>
      String(input).includes("/api/llm/status")
        ? Response.json({ provider: "ollama", ready: false, problem: "Down.", models: {} })
        : realFetch(input, init);
  });

  await expect(page.getByText("Down.")).toBeVisible({ timeout: 15_000 });
  await expect(page.locator("[inert]")).toHaveCount(0);
});

// e.g. the database was wiped while the browser kept the cookie of a deleted account
test("a session the API rejects ends on the login page", async ({ page, baseURL }) => {
  await signIn(page, baseURL!);
  await page.route("**/api/llm/status", (route) =>
    route.fulfill({ status: 401, json: { detail: "User not found" } }),
  );
  await page.route("**/api/jobs**", (route) =>
    route.fulfill({ status: 401, json: { detail: "User not found" } }),
  );
  await page.route("**/api/auth/logout", async (route) => {
    await page.context().clearCookies();
    await route.fulfill({ json: {} });
  });
  await page.goto("/dashboard/jobs");

  await expect(page).toHaveURL(/\/login/);
});
