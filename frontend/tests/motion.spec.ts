import { test, expect, type Page } from "playwright/test";
import { createRequire } from "node:module";
const req = createRequire(process.cwd() + "/package.json");

async function fits(page: Page) {
  await page.evaluate(() => document.fonts.ready);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth - innerWidth,
    ),
  ).toBeLessThanOrEqual(0);
}

for (const width of [360, 768, 1440]) {
  test(
    "public guide, request and inventory fit " + width,
    async ({ page }, info) => {
      await page.setViewportSize({ width, height: width === 360 ? 800 : 900 });
      await page.goto("/welcome.html");
      await expect(page.locator("html")).toHaveAttribute("data-still", "");
      await fits(page);
      await expect(page.locator(".gate-login")).toHaveAttribute(
        "href",
        "/auth/login",
      );
      await page.screenshot({
        path: info.outputPath("sign-in.png"),
        fullPage: true,
      });
      await page.getByRole("button", { name: "How it works" }).click();
      await expect(page.locator("#guide")).toBeFocused();
      const review = page.getByRole("button", { name: /Review and plan/ });
      await review.focus();
      await page.keyboard.press("Enter");
      await expect(page.locator("#stage-1")).toBeVisible();
      await expect(page.locator(".guide-label")).toHaveText("Coordinator");
      await fits(page);
      await page.goto("/request.html");
      await fits(page);
      await page.screenshot({
        path: info.outputPath("request.png"),
        fullPage: true,
      });
      await page.goto("/");
      await expect(page.locator(".inventory-table")).toBeVisible();
      await page
        .getByRole("group", { name: "Dashboard sections" })
        .getByRole("button", { name: "Inventory" })
        .press("Enter");
      await expect(page.locator("#inventory")).toBeFocused();
      await fits(page);
      expect(
        await page
          .locator(".inventory-table")
          .evaluate((el) => el.scrollWidth - el.clientWidth),
      ).toBeLessThanOrEqual(1);
      await page.screenshot({ path: info.outputPath("inventory.png") });
      await page.getByRole("button", { name: "Back to controls" }).click();
      await expect(page.locator("#dispatch")).toBeFocused();
    },
  );
}
test("parallax moves at a different rate and pause persists", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.goto("/welcome.html");
  const photo = page.locator(".lake-photo");
  await expect
    .poll(() =>
      page
        .locator(".horizon-scene")
        .evaluate((el) => el.style.getPropertyValue("--travel")),
    )
    .toBe("0.0000");
  const start = (await photo.boundingBox())!.y;
  await page.evaluate(() => window.scrollTo(0, 300));
  await expect
    .poll(() =>
      page
        .locator(".horizon-scene")
        .evaluate((el) => parseFloat(el.style.getPropertyValue("--travel"))),
    )
    .toBeGreaterThan(0.1);
  const dy = start - (await photo.boundingBox())!.y;
  expect(dy).toBeGreaterThan(0);
  expect(dy).toBeLessThan(await page.evaluate(() => scrollY));
  await page.getByRole("button", { name: "Pause effects" }).click();
  await expect(photo).toHaveCSS("translate", "none");
  await page.goto("/request.html");
  await expect(
    page.getByRole("button", { name: "Resume effects" }),
  ).toBeVisible();
  await expect(page.locator(".snow")).toBeHidden();
  await page.getByRole("button", { name: "Resume effects" }).click();
  await expect(page.locator(".snow")).toBeVisible();
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(page.locator(".snow")).toBeHidden();
  await expect(page.locator(".lake-photo")).toHaveCSS("translate", "none");
});
test("NGO total and copyable reference with an isolated response", async ({
  page,
  context,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.route("**/v1/ngo-requests", (r) =>
    r.fulfill({ json: { reference: "WS-TEST-992" } }),
  );
  await page.goto("/request.html");
  await expect(page.locator("html")).toHaveAttribute("data-still", "");
  await page.locator("[name=organization]").fill("Delhi shelter");
  await page.locator("[name=contact]").fill("help@example.org");
  await page.locator("select").selectOption("S01");
  await page.locator("[name=blanket]").fill("24");
  await page.locator("[name=jacket]").fill("6");
  await expect(page.locator("output")).toContainText("30 items");
  await page.getByRole("button", { name: /Submit request/ }).click();
  await expect(page.locator("#request-status")).toBeFocused();
  await page.getByRole("button", { name: "Copy reference" }).click();
  await expect(page.locator(".copy-reference")).toContainText(
    "Reference copied",
  );
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(
    "WS-TEST-992",
  );
  await page
    .getByRole("button", { name: "Request for another shelter" })
    .click();
  await expect(page.locator("[name=organization]")).toBeFocused();
  await expect(page.locator("output b")).toHaveText("0 items");
});
for (const file of ["welcome", "request"])
  test("axe public " + file, async ({ page }) => {
    await page.goto("/" + file + ".html");
    await page.addScriptTag({ path: req.resolve("axe-core/axe.min.js") });
    const errors = await page.evaluate(async () => {
      const axe = (window as unknown as { axe: typeof import("axe-core") }).axe;
      const result = await axe.run(document, {
        runOnly: {
          type: "tag",
          values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"],
        },
      });
      return result.violations.map((x) => [x.id, x.nodes.map((n) => n.target)]);
    });
    expect(errors).toEqual([]);
  });
