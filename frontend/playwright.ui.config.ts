import { defineConfig, devices } from "@playwright/test";

// Every backend call is stubbed: no API or database is needed
export default defineConfig({
  testDir: "tests/ui",
  retries: process.env.CI ? 2 : 0,
  use: { baseURL: "http://localhost:3100" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command: "npm run dev -- -p 3100",
    url: "http://localhost:3100/login",
    reuseExistingServer: true,
    timeout: 120_000,
  },
});
