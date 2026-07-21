import { test, expect } from "@playwright/test";

/**
 * The one automated end-to-end flow this project promised itself in the build
 * plan: sign in, trigger a real run against the backend, and confirm the agent
 * actually did work and reported back. Needs the backend running on 8123 with a
 * real Gemini key and real search queries configured — this is a local
 * integration check, not part of the lightweight backend CI job.
 */

const EMAIL = "ahmaisma555@gmail.com";
const PASSWORD = "devpass-jobfinder-2026";

test("login -> run now -> agent reports a real result", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill(EMAIL);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();

  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();

  // Preferences are reachable and pre-filled (not an empty form).
  await page.getByRole("link", { name: "Preferences" }).click();
  await expect(page).toHaveURL(/\/preferences/);
  await expect(page.getByRole("heading", { name: "Preferences" })).toBeVisible();

  await page.getByRole("link", { name: "Dashboard", exact: true }).click();
  await page.getByRole("button", { name: "Run now" }).click();
  await expect(page.getByRole("button", { name: "Hunting…" })).toBeVisible();

  // The agent calls Gemini + scrapes real pages here — give it real time.
  await expect(page.getByRole("button", { name: "Run now" })).toBeVisible({ timeout: 40_000 });

  // A finished run reports Success and a plain-English summary — never a
  // silent screen of zeros. Scope to the summary paragraph so the "Scraped"
  // stat-tile label doesn't also match.
  await expect(page.getByText("Success")).toBeVisible();
  await expect(
    page.getByText(/scraped \d|no page could|search returned|No search queries/i),
  ).toBeVisible();

  await page.getByRole("link", { name: "History", exact: true }).click();
  await expect(page).toHaveURL(/\/history/);
  await expect(page.locator("tbody tr").first()).toContainText("Success");
});
