import { test, expect, type BrowserContext } from "@playwright/test";
async function login(context: BrowserContext, email: string) {
  const page = await context.newPage();
  await page.goto("/login");
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("BidoraDemo!2026");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL("/");
  return page;
}
test("discovery is responsive and local assets load", async ({
  page,
}, info) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: /Your next favourite/ }),
  ).toBeVisible();
  await expect(page.locator(".product").first()).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: `../docs/screenshots/${info.project.name}.png`,
    fullPage: true,
  });
  await page.goto("/catalogue");
  // Select an available category; demo inventory can change between test runs.
  const available = await (
    await page.request.get("/api/products?size=1")
  ).json();
  const category = available.items[0].category;
  await page.getByLabel("Category", { exact: true }).selectOption(category);
  await expect(page.locator(".product .eyebrow").first()).toHaveText(category);
});
test("two independent buyers see committed bids live", async ({
  browser,
}, info) => {
  const one = await browser.newContext({
    viewport: info.project.use.viewport,
    colorScheme: "light",
  });
  const two = await browser.newContext({
    viewport: info.project.use.viewport,
    colorScheme: "dark",
  });
  const p1 = await login(one, "aanya@bidora.example.com");
  const p2 = await login(two, "rohan@bidora.example.com");
  const adminContext = await browser.newContext();
  const adminPage = await login(adminContext, "admin@bidora.example.com");
  const categories = await (
    await adminPage.request.get("/api/categories")
  ).json();
  const csrf = (await adminContext.cookies()).find(
    (c) => c.name === "csrf",
  )!.value;
  const created = await adminPage.request.post("/api/admin/products", {
    headers: { Origin: new URL(adminPage.url()).origin, "X-CSRF-Token": csrf },
    data: {
      title: "Live browser test " + Date.now(),
      description: "Isolated live bidding browser fixture",
      category_id: categories.find(
        (c: { name: string }) => c.name === "Electronics",
      ).id,
      price: "1000",
      stock: 1,
      listing_type: "AUCTION",
      image: "/images/electronics.jpg",
      start_time: new Date(Date.now() - 60000).toISOString(),
      end_time: new Date(Date.now() + 3600000).toISOString(),
      starting_price: "100",
      minimum_increment: "10",
      specifications: { Condition: "New" },
      tags: ["browser-test"],
    },
  });
  expect(created.status()).toBe(201);
  const createdBody = await created.json();
  const product = await (
    await p1.request.get("/api/products/" + createdBody.id)
  ).json();
  await adminContext.close();
  await Promise.all([
    p1.goto("/products/" + product.id),
    p2.goto("/products/" + product.id),
  ]);
  const before = await (
    await p1.request.get("/api/auctions/" + product.auction.id)
  ).json();
  await expect(p1.getByRole("button", { name: /Quick bid/ })).toBeVisible();
  await p1.getByRole("button", { name: /Quick bid/ }).click();
  await expect(
    p1.getByText("You’re currently winning this auction."),
  ).toBeVisible();
  await expect(p2.locator(".bid-panel")).toContainText(
    new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: 0,
    }).format(Number(before.minimum_bid)),
  );
  await expect(p2.locator(".history tbody tr").first()).toContainText("A***");
  await one.close();
  await two.close();
});
test("mock decline preserves bag and successful checkout creates an order", async ({
  browser,
}, info) => {
  const context = await browser.newContext({
    viewport: info.project.use.viewport,
    colorScheme: "dark",
  });
  const page = await login(context, "aanya@bidora.example.com");
  await page.goto("/catalogue");
  const data = await (
    await page.request.get("/api/products?listing_type=FIXED_PRICE")
  ).json();
  const p = data.items.find((p: { stock: number }) => p.stock > 0);
  await page.goto("/products/" + p.id);
  await page.getByRole("button", { name: "Add to bag", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("Added");
  await page.goto("/checkout");
  await page.getByLabel("Simulate declined payment").check();
  await page.getByRole("button", { name: /^Pay / }).click();
  await expect(page.getByRole("alert")).toContainText("declined");
  await page.getByLabel("Simulate declined payment").uncheck();
  await page.getByRole("button", { name: /^Pay / }).click();
  await expect(
    page.getByRole("heading", { name: "Your find is confirmed." }),
  ).toBeVisible();
  await context.close();
});

test("bundled storefront requires no external asset requests", async ({
  page,
}) => {
  const external: string[] = [];
  await page.route("**/*", (route) => {
    const url = new URL(route.request().url());
    if (url.hostname !== "localhost" && url.hostname !== "frontend") {
      external.push(url.href);
      return route.abort();
    }
    return route.continue();
  });
  await page.goto("/");
  await expect(page.locator(".product").first()).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  expect(external).toEqual([]);
});

test("catalogue service failure has a recovery action and no false result count", async ({
  page,
}) => {
  let unavailable = true;
  await page.route("**/api/products?*", (route) =>
    unavailable
      ? route.fulfill({
          status: 502,
          contentType: "text/html",
          body: "Bad gateway",
        })
      : route.continue(),
  );
  await page.goto("/catalogue");
  await expect(page.getByRole("alert")).toContainText(
    "service is temporarily unavailable",
  );
  await expect(
    page.getByText("finds in the collection", { exact: false }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("heading", { name: "No finds just yet" }),
  ).toHaveCount(0);
  unavailable = false;
  await page.getByRole("button", { name: "Try again", exact: true }).click();
  await expect(page.locator(".product").first()).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("theme follows system preference and remembers an explicit choice", async ({
  page,
}, info) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await expect(page.locator(".product").first()).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({
    path: `../docs/screenshots/${info.project.name}-dark.png`,
    fullPage: true,
  });
  const darkBackground = await page.evaluate(
    () => getComputedStyle(document.body).backgroundColor,
  );
  await page.getByRole("button", { name: "Switch to light theme" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  expect(
    await page.evaluate(() => getComputedStyle(document.body).backgroundColor),
  ).not.toBe(darkBackground);
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.goto("/catalogue");
  const toggle = page.getByRole("button", { name: "Switch to dark theme" });
  await toggle.focus();
  await page.keyboard.press("Enter");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  expect(await page.evaluate(() => localStorage.getItem("bidora-theme"))).toBe(
    "dark",
  );
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
});

test("dark theme stays readable and responsive across marketplace pages", async ({
  page,
}) => {
  await page.emulateMedia({ colorScheme: "dark" });
  for (const path of [
    "/",
    "/catalogue",
    "/auctions",
    "/products/1",
    "/login",
    "/register",
    "/cart",
    "/checkout",
    "/orders",
    "/bids",
    "/wins",
    "/admin",
    "/admin/new",
  ]) {
    await page.goto(path);
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await expect(
      page.getByRole("button", { name: "Switch to light theme" }),
    ).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      path,
    ).toBeTruthy();
    expect(
      await page.evaluate(() => getComputedStyle(document.body).color),
    ).toBe("rgb(245, 245, 247)");
  }
});

test("API documentation loads without external assets", async ({
  page,
  baseURL,
}) => {
  const external: string[] = [];
  await page.route("**/*", (route) => {
    const url = new URL(route.request().url());
    if (url.origin !== new URL(baseURL!).origin) {
      external.push(url.href);
      return route.abort();
    }
    return route.continue();
  });
  await page.goto("/docs");
  await expect(page.locator(".swagger-ui .opblock").first()).toBeVisible();
  await expect(page.locator(".swagger-ui .info .title")).toContainText(
    "Bidora",
  );
  expect(external).toEqual([]);
});

test("My Wins shows the won item, Pay Now action and correct empty state", async ({
  page,
}) => {
  const regularOrder = {
    id: 4566,
    title: null,
    total: "200.00",
    auction_id: null,
    status: "PAID",
    created_at: "2026-12-21T00:00:00Z",
  };
  let orders = [
    regularOrder,
    {
      id: 4567,
      title: "Won heritage watch",
      total: "100.00",
      auction_id: 321,
      status: "PENDING_PAYMENT",
      created_at: "2026-12-21T00:00:00Z",
    },
  ];
  await page.route("**/api/orders", (route) => route.fulfill({ json: orders }));
  await page.goto("/wins");
  await expect(
    page.getByRole("heading", { name: "Won heritage watch", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Pay Now", exact: true }),
  ).toHaveAttribute("href", "/orders/4567");
  await expect(
    page.getByRole("link", { name: "Pay Now", exact: true }),
  ).toHaveCSS("color", "rgb(255, 255, 255)");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  await expect(page.getByText("Order #4566", { exact: true })).toHaveCount(0);
  orders = [regularOrder];
  await page.reload();
  await expect(
    page.getByText("Your next favourite is still out there."),
  ).toBeVisible();
});
