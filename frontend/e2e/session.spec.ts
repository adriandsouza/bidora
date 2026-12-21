import { test, expect } from "@playwright/test";

test("guest browsing does not request the current-user endpoint", async ({
  page,
}) => {
  const requests: string[] = [];
  page.on("request", (request) => {
    if (new URL(request.url()).pathname === "/api/auth/me")
      requests.push(request.url());
  });
  await page.goto("/");
  await expect(
    page.locator("header").getByRole("link", { name: "Sign in", exact: true }),
  ).toBeVisible();
  const menu = page.getByRole("button", { name: "Toggle navigation" });
  if (await menu.isVisible()) await menu.click();
  await page.getByRole("link", { name: "Discover", exact: true }).click();
  await expect(page).toHaveURL(/\/catalogue$/);
  await page.goto("/products/1");
  await expect(
    page.getByRole("heading", { name: "Marlow leather lounge chair" }),
  ).toBeVisible();
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  expect(requests).toHaveLength(0);
});

test("an expired session becomes cached guest state", async ({
  context,
  page,
  baseURL,
}) => {
  await context.addCookies([
    { name: "csrf", value: "expired-session-hint", url: baseURL! },
  ]);
  let checks = 0;
  await page.route("**/api/auth/me", async (route) => {
    checks += 1;
    await route.fulfill({
      status: 401,
      json: { detail: "Authentication required" },
    });
  });
  await page.goto("/");
  await expect.poll(() => checks).toBe(1);
  const menu = page.getByRole("button", { name: "Toggle navigation" });
  if (await menu.isVisible()) await menu.click();
  await page.getByRole("link", { name: "Discover", exact: true }).click();
  await expect(page).toHaveURL(/\/catalogue$/);
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await expect(
    page.locator("header").getByRole("link", { name: "Sign in", exact: true }),
  ).toBeVisible();
  expect(checks).toBe(1);
});

test("login refreshes guest state and logout stops session checks", async ({
  page,
}) => {
  const responses: number[] = [];
  page.on("response", (response) => {
    if (new URL(response.url()).pathname === "/api/auth/me")
      responses.push(response.status());
  });
  await page.goto("/login");
  await page.getByLabel("Email address").fill("rohan@bidora.example.com");
  await page.getByLabel("Password", { exact: true }).fill("BidoraDemo!2026");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL("/");
  await expect(page.getByRole("button", { name: "Log out" })).toBeVisible();
  expect(responses).toEqual([200]);
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(
    page.locator("header").getByRole("link", { name: "Sign in", exact: true }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.locator("header").getByRole("link", { name: "Sign in", exact: true }),
  ).toBeVisible();
  expect(responses).toEqual([200]);
});
