import { test, expect } from "@playwright/test";

// Frontend only: no account and no backend call is needed.
for (const [path, labels] of [
  ["/login", ["Password"]],
  ["/signup", ["Password", "Confirm Password"]],
] as const) {
  test(`${path}: the eye button shows and hides each password`, async ({ page }) => {
    await page.goto(path);

    for (const label of labels) {
      const input = page.getByLabel(label, { exact: true });
      await input.fill("Secret123");
      await expect(input).toHaveAttribute("type", "password");

      await page.getByRole("button", { name: `Show ${label.toLowerCase()}`, exact: true }).click();
      await expect(input).toHaveAttribute("type", "text");
      await expect(input).toHaveValue("Secret123");

      await page.getByRole("button", { name: `Hide ${label.toLowerCase()}`, exact: true }).click();
      await expect(input).toHaveAttribute("type", "password");
    }
  });
}
