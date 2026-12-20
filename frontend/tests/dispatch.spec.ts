import { test, expect, type Page } from "playwright/test";
import { createRequire } from "node:module";
const req = createRequire(process.cwd() + "/package.json");
const live = process.env.NEXT_PUBLIC_MODE === "LIVE";
const btn = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true });
const screen = async (p: Page, name: string) => {
  await p.getByRole("navigation").getByRole("button", { name }).click();
  await p.waitForTimeout(250);
};
async function start(p: Page) {
  await p.goto("/");
  await expect(p.getByTestId("mode")).toHaveText(live ? "LIVE" : "MOCK DATA");
  await expect(p.getByText("Inventory flow")).toBeVisible();
  await screen(p, "Demo");
  await btn(p, "Reset scenario").click();
  await expect(p.getByText("Fresh isolated blanket run")).not.toHaveCount(0);
  await expect(btn(p, "Load shortage")).toBeEnabled();
}
async function prepare(p: Page) {
  await start(p);
  await screen(p, "Optimizer");
  await btn(p, "Generate optimized plan").click();
  await expect(p.getByText("OPTIMAL", { exact: true })).toBeVisible();
  await expect(p.locator(".spot")).toContainText("0 → 39");
}
async function approve(p: Page) {
  await prepare(p);
  await btn(p, "Approve plan").click();
  await expect(p.getByText(/Approved · reservations created/)).toBeVisible();
}
test("mode badge, item isolation, coordinator approval and reconciliation", async ({
  page: p,
}) => {
  await approve(p);
  await screen(p, "Dashboard");
  await expect(p.locator(".b1 strong")).toHaveText("500");
  await btn(p, "Reconcile").click();
  await expect(
    p.getByRole("status").filter({ hasText: "verified" }),
  ).toContainText("verified");
  await btn(p, "Jackets").click();
  await expect(p.locator(".b0 strong")).toHaveText("180");
});
test("360 px volunteer claim, release, pickup, handoff without overflow", async ({
  page: p,
}) => {
  await p.setViewportSize({ width: 360, height: 800 });
  await approve(p);
  await p.getByLabel("Acting as").selectOption("V01");
  const fits = async () =>
    expect(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBeTruthy();
  await btn(p, "Task details").first().click();
  await fits();
  await p.keyboard.press("Escape");
  await btn(p, "Claim").first().click();
  await btn(p, "Release").click();
  await btn(p, "Claim").first().click();
  await btn(p, "Confirm pickup").click();
  await expect(btn(p, "Release")).toHaveCount(0);
  await fits();
  await btn(p, "Confirm handoff").click();
  await expect(p.getByText(/Handoff confirmed/)).toBeVisible();
  await fits();
});
test("race two claims and review reduction", async ({ page: p }) => {
  await start(p);
  const statuses: number[] = [];
  p.on("response", (r) => {
    if (r.url().endsWith("/tasks/claim")) statuses.push(r.status());
  });
  await btn(p, "Run demo").click();
  await expect(p.getByRole("heading", { name: /Ledger ·/ })).toBeVisible({
    timeout: 18000,
  });
  await expect(p.getByText("Winner", { exact: true })).toHaveCount(1);
  await expect(
    p.locator("main .error[role=alert]"),
  ).toContainText("409 · CLAIMED");
  if (live) expect(statuses.sort()).toEqual([200, 409]);
  await p.screenshot({path:'captures/'+process.env.NEXT_PUBLIC_MODE+'-Race.png',fullPage:true});
  await screen(p, "Replanning");
  await expect(p.getByText(/10 surplus · in transit/)).toBeVisible();
  await p.screenshot({path:'captures/'+process.env.NEXT_PUBLIC_MODE+'-Affected.png',fullPage:true});
  await btn(p, "Mark return pending").click();
  await p.getByLabel(/count all/).fill("50");
  await btn(p, "Confirm physical receipt").click();
  await expect(p.getByText("No pending receipts.")).toBeVisible();
});
test("stale approval shows latest state and recovery", async ({ page: p }) => {
  test.skip(!live, "Requires live writes");
  await prepare(p);
  await screen(p, "Dashboard");
  await btn(p, "Add donation").click();
  await p.getByLabel("Additional blankets").fill("1");
  await p.getByLabel("Reason").fill("New supply");
  await btn(p, "Record donation").click();
  await expect(p.getByText(/Recorded\./)).toBeVisible();
  await p.keyboard.press("Escape");
  await screen(p, "Optimizer");
  await btn(p, "Approve plan").click();
  await expect(
    p.locator("main .error[role=alert]"),
  ).toContainText("Stale plan");
  await expect(
    p.locator("main .error[role=alert]"),
  ).toContainText("501 available");
  await btn(p, "Refresh and re-plan").click();
  await expect(btn(p, "Approve plan")).toBeEnabled();
});
test("blocked tiles keep list and keyboard drawer usable", async ({
  page: p,
}) => {
  await p.route("**/tile.openstreetmap.org/**", (r) => r.abort());
  await start(p);
  await screen(p, "Map");
  await expect(p.getByText(/Map tiles unavailable/)).toBeVisible({
    timeout: 12000,
  });
  await p.getByRole("button", { name: /S02 · Yamuna/ }).press("Enter");
  await expect(p.getByRole("dialog")).toContainText("Yamuna East");
  await p.keyboard.press("Escape");
});
test("hold reason, blank note rejection and reduced motion", async ({
  page: p,
}) => {
  await start(p);
  expect(
    await p.locator(".snow").evaluate((el) => getComputedStyle(el).display),
  ).toBe("none");
  if (live)
    await p.route("**/v1/board", async (r) => {
      const res = await r.fetch(),
        b = await res.json();
      Object.assign(b.zones[0], {
        status: "held",
        priority: null,
        issues: ["Missing 12-hour forecast."],
      });
      await r.fulfill({ response: res, json: b });
    });
  if (live) {
    await screen(p, "Dashboard");
    await btn(p, "Refresh data").click();
    await expect(p.getByText("HOLD", { exact: true })).toBeVisible();
  }
  await screen(p, "Held zones");
  if (!live) await btn(p, "View missing forecast example").click();
  await expect(p.getByText("HOLD", { exact: true })).toBeVisible();
  await expect(p.getByText("Missing 12-hour forecast.")).toBeVisible();
  expect(
    await p
      .getByLabel("Reason")
      .evaluate((e: HTMLInputElement) => e.checkValidity()),
  ).toBe(false);
});
test("counter and stock pipeline walkthrough · both branches", async ({
  page: p,
}) => {
  await start(p);
  await btn(p, "Walkthrough").click();
  const box = p.getByRole("dialog"),
    values = box.locator("strong");
  for (const row of [
    [50, 0, 0, 0],
    [20, 30, 0, 0],
    [20, 0, 30, 0],
    [20, 0, 30, 0],
    [20, 0, 10, 20],
    [20, 0, 10, 20],
    [20, 0, 0, 30],
  ]) {
    await expect(values).toHaveText(row.map(String));
    if (row[3] !== 30) await btn(p, "Next step").click();
  }
  await btn(p, "B declines").click();
  await expect(values).toHaveText(["30", "0", "0", "20"]);
  await btn(p, "Previous").click();
  await expect(values).toHaveText(["20", "0", "10", "20"]);
});
for (const view of [
  "Dashboard",
  "Map",
  "Optimizer",
  "Replanning",
  "Held zones",
  "Demo",
  "Volunteer",
])
  test("axe · " + view, async ({ page: p }) => {
    await p.route("**/tile.openstreetmap.org/**", (r) => r.abort());
    await start(p);
    if (view === "Volunteer") {
      await screen(p, "Optimizer");
      await btn(p, "Generate optimized plan").click();
      await btn(p, "Approve plan").click();
      await expect(p.getByText(/Approved ·/)).toBeVisible();
      await p.setViewportSize({ width: 360, height: 800 });
      await p.getByLabel("Acting as").selectOption("V04");
      await expect(p.getByText("My tasks")).toBeVisible();
    } else if (view !== "Demo") await screen(p, view);
    if (view === "Optimizer") {
      await btn(p, "Generate optimized plan").click();
      await expect(btn(p, "Approve plan")).toBeVisible();
    }
    if (view === "Map")
      await expect(p.getByText(/Map tiles unavailable/)).toBeVisible({
        timeout: 12000,
      });
    await p.addScriptTag({ path: req.resolve("axe-core/axe.min.js") });
    for (const theme of ["dark", "light"]) {
      if (theme === "light") await btn(p, "Light theme").click();
      await p.waitForTimeout(250);
      if (theme === "dark")
        await p.screenshot({
          path:
            "captures/" + process.env.NEXT_PUBLIC_MODE + "-" + view + ".png",
          fullPage: true,
        });
      const violations = await p.evaluate(async () => {
        const axe = (window as unknown as { axe: typeof import("axe-core") })
          .axe;
        return (
          await axe.run(document, {
            runOnly: {
              type: "tag",
              values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"],
            },
          })
        ).violations.map((v) => [v.id, v.nodes.map((n) => n.target)]);
      });
      console.log(view, theme, JSON.stringify(violations));
      expect.soft(violations).toEqual([]);
    }
  });

test("map pins, dashed proposals and drawer with deterministic tiles",async({page:p})=>{
 await p.route("**/tile.openstreetmap.org/**",r=>r.fulfill({headers:{"access-control-allow-origin":"*"},contentType:"image/svg+xml",body:'<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256"><rect width="256" height="256" fill="#dfecf8"/></svg>'}))
 await start(p);await screen(p,"Map")
 await expect(p.locator(".mapPin")).toHaveCount(10)
 await expect(p.locator(".depot")).toHaveCount(3)
 await expect(p.locator("path.route").first()).toBeAttached()
 await p.locator(".mapPin").filter({hasText:"S02"}).press("Enter")
 await expect(p.getByRole("dialog")).toContainText("Yamuna East")
})
test("motion enabled · dashboard main-thread sample",async({page:p})=>{
 await p.emulateMedia({reducedMotion:'no-preference'})
 await p.goto("/")
 await expect(p.getByText("Inventory flow")).toBeVisible()
 const c=await p.context().newCDPSession(p)
 await c.send("Performance.enable")
 await p.waitForTimeout(1100)
 const read=async()=>Object.fromEntries((await c.send("Performance.getMetrics")).metrics.map(m=>[m.name,m.value]))
 const a=await read()
 const frames=await p.evaluate(()=>new Promise<number>(resolve=>{const begin=performance.now();let count=0;function next(t:number){if(t-begin>=2500)resolve(1000*count/(t-begin));else{count++;requestAnimationFrame(next)}}requestAnimationFrame(next)}))
 const b=await read()
 console.log("Dashboard renderer main-thread busy %",((b.TaskDuration-a.TaskDuration)*100/(b.Timestamp-a.Timestamp)).toFixed(2),"RAF fps",frames.toFixed(1))
 await expect(p.locator(".snow")).toHaveCSS("animation-play-state","running")
})
