import { test, expect } from "@playwright/test";
import { date, istInput, istToUtc } from "../src/lib/datetime";

test("IST dates cross UTC day and year boundaries correctly", () => {
  expect(date("2026-12-31T19:00:00Z")).toBe("01-01-2027, 00:30 IST");
  expect(istInput("2026-12-31T19:00:00Z")).toBe("01-01-2027 00:30");
  expect(istToUtc("01-01-2027 00:30")).toBe("2026-12-31T19:00:00.000Z");
  expect(istToUtc("29-02-2028 18:45")).toBe("2028-02-29T13:15:00.000Z");
  for (const value of [
    "31-02-2027 12:00",
    "29-02-2027 12:00",
    "01-01-2027 24:00",
    "01-01-2027 12:60",
    "2027-01-01T12:00",
  ])
    expect(() => istToUtc(value)).toThrow("Enter a valid IST date");
});

test("admin enters auction times in IST on a device outside India", async ({
  browser,
}, info) => {
  const context = await browser.newContext({
    timezoneId: "America/New_York",
    viewport: info.project.use.viewport,
  });
  try {
    const page = await context.newPage();
    await page.goto("/login");
    await page.getByLabel("Email address").fill("admin@bidora.example.com");
    await page.getByLabel("Password", { exact: true }).fill("BidoraDemo!2026");
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    await expect(page).toHaveURL("/");
    await page.goto("/admin/new");
    await page.getByLabel("Listing type").selectOption("AUCTION");
    await page.getByLabel("Title", { exact: true }).fill("IST scheduling test");
    await page
      .getByLabel("Description", { exact: true })
      .fill("Auction scheduling timezone regression test.");
    await page.getByLabel("Price in INR").fill("1000");
    await page.getByLabel("start time (IST)").fill("31-12-2030 18:30");
    await page.getByLabel("end time (IST)").fill("01-01-2031 01:00");
    await page.getByLabel("starting price (INR)").fill("100");
    await page.getByLabel("minimum increment (INR)").fill("10");
    // Intercept the write to verify the exact UTC payload without adding demo inventory.
    let payload: Record<string, unknown> | undefined;
    await page.route("**/api/admin/products", async (route) => {
      if (route.request().method() !== "POST") return route.continue();
      payload = route.request().postDataJSON();
      await route.fulfill({ json: { id: 999999 } });
    });
    await page.getByRole("button", { name: "Save product" }).click();
    await expect(page).toHaveURL("/admin");
    expect(payload?.start_time).toBe("2030-12-31T13:00:00.000Z");
    expect(payload?.end_time).toBe("2030-12-31T19:30:00.000Z");
  } finally {
    await context.close();
  }
});
