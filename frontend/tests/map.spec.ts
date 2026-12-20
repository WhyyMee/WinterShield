import { expect, test, type Page } from "playwright/test";

const url = "https://tile.openstreetmap.org/**";
const pixel = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAQAAAAEACAIAAADTED8xAAACwUlEQVR4nO3TMQ0AMAzAsPInOQIDsHMwesSSAeTJnPsga9YLYJEBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5BmANIMQJoBSDMAaQYgzQCkGYA0A5D2AdurKW6FoTYyAAAAAElFTkSuQmCC",
  "base64",
);
const headers = { "access-control-allow-origin": "*", "content-type": "image/png" };
async function openMap(page: Page, policy: string) {
  await page.route("**/?scenario=private", async r => {
    const response = await r.fetch();
    await r.fulfill({ response, headers: { ...response.headers(), "referrer-policy": policy } });
  });
  await page.goto("/?scenario=private");
  await expect(page.getByText("Inventory flow")).toBeVisible();
  await page.getByRole("navigation").getByRole("button", { name: "Map" }).click();
}

for (const policy of ["same-origin", "no-referrer"]) {
  test("only the site origin reaches tiles with document policy " + policy, async ({page}) => {
    const refs: (string | undefined)[] = [];
    await page.route(url, async r => {
      refs.push((await r.request().allHeaders()).referer);
      await r.fulfill({ status: 200, headers, body: pixel });
    });
    await openMap(page, policy);
    await expect(page.locator(".leaflet-tile-loaded").first()).toBeVisible();
    await expect(page.locator(".leaflet-control-attribution")).toContainText("OpenStreetMap");
    await expect(page.locator(".mapPin")).toHaveCount(10);
    await expect(page.locator("path.route").first()).toBeAttached();
    expect(refs.length).toBeGreaterThan(0);
    expect([...new Set(refs)]).toEqual([new URL(page.url()).origin + "/"]);
  });
}

for (const status of [403, 429, 503, 200]) {
  test("reject tile " + status + (status === 200 ? " invalid data" : " with image body"), async ({page}) => {
    await page.setViewportSize({width: 360, height: 790});
    let count = 0, retry = false;
    await page.route(url, async r => {
      ++count;
      await r.fulfill({status: retry ? 200 : status, headers,
        body: !retry && status === 200 ? Buffer.from("broken") : pixel});
    });
    await openMap(page, "same-origin");
    await expect(page.getByText(/Map tiles unavailable/)).toBeVisible();
    await expect(page.locator(".leaflet-tile")).toHaveCount(0);
    expect(count).toBeGreaterThan(0);
    await page.getByRole("button", {name: /S02 · Yamuna/}).press("Enter");
    await expect(page.getByRole("dialog")).toContainText("Yamuna East");
    await page.keyboard.press("Escape");
    const previous = count;
    await page.getByRole("button", {name: "Show route diagram"}).click();
    await expect(page.locator(".mapPin")).toHaveCount(10);
    await expect(page.locator(".depot")).toHaveCount(3);
    await expect(page.locator("path.route").first()).toBeAttached();
    expect(count).toBe(previous);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
    retry = true;
    await page.getByRole("button", {name: "Retry map"}).click();
    await expect(page.locator(".leaflet-tile-loaded").first()).toBeVisible();
    await expect(page.getByText(/Map tiles unavailable/)).toHaveCount(0);
  });
}
