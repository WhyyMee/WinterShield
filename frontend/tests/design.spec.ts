import { test, expect } from "playwright/test";
type AxeStatic = typeof import("axe-core");
import { createRequire } from "node:module";
const req = createRequire(process.cwd() + "/package.json");
const modes = [
  "Default",
  "Hover",
  "Focus",
  "Disabled",
  "Loading",
  "Error",
  "Reduced motion",
];
for (const width of [360, 768, 1440])
  test(
    "Field manual · " + width + "px at 4x slowdown",
    async ({ page }, info) => {
      test.setTimeout(100000);
      await page.setViewportSize({ width, height: 900 });
      const session = await page.context().newCDPSession(page);
      await session.send("Emulation.setCPUThrottlingRate", { rate: 4 });
      await page.emulateMedia({ reducedMotion: "no-preference" });
      await page.goto("/design");
      await page.evaluate(() => document.fonts.ready);
      const state = page.getByRole("combobox", { name: "Component state" });
      await page.getByRole("button", { name: "Jackets", exact: true }).click();
      await expect(page.locator(".fb-qty").first()).toHaveText("132");
      await page.getByRole("button", { name: "Blankets", exact: true }).click();
      await expect(page.locator(".fb-qty").first()).toHaveText("440");
      await page.addScriptTag({ path: req.resolve("axe-core/axe.min.js") });
      for (const theme of ["day", "night"]) {
        if (theme === "night")
          await page.getByRole("button", { name: "Night shift" }).click();
        await expect(page.locator(".fieldbook")).toHaveAttribute(
          "data-shift",
          theme,
        );
        await page.screenshot({
          path: info.outputPath(theme + "-" + width + ".png"),
          fullPage: true,
        });
        const report = await page.evaluate(async () => {
          const axe = (window as unknown as { axe: AxeStatic }).axe;
          const result = await axe.run(document, {
            runOnly: {
              type: "tag",
              values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"],
            },
          });
          return result.violations.map((v) => [
            v.id,
            v.nodes.map((n) => n.target),
          ]);
        });
        expect(report).toEqual([]);
        for (const mode of modes) {
          await state.selectOption(mode);
          await expect(page.locator(".fieldbook")).toHaveAttribute(
            "data-state",
            mode,
          );
          expect(
            await page.evaluate(() => document.documentElement.scrollWidth),
          ).toBeLessThanOrEqual(width);
          if (mode === "Disabled")
            await expect(
              page.getByRole("button", { name: "Details" }),
            ).toBeDisabled();
          if (mode === "Error")
            await expect(
              page.getByText("Hold", { exact: true }).last(),
            ).toBeVisible();
          if (mode === "Loading")
            await expect(page.locator(".fb-loading")).toHaveCount(8);
        }
        await state.selectOption("Default");
      }
      await page.emulateMedia({ reducedMotion: "reduce" });
      await expect(page.locator(".fieldbook")).toHaveAttribute(
        "data-reduce",
        "true",
      );
      await page
        .getByRole("button", { name: "Details", exact: true })
        .press("Enter");
      await expect(page.getByRole("dialog")).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(page.getByRole("dialog")).toHaveCount(0);
      await page.getByRole("button", { name: "Replay claims" }).click();
      await expect(page.locator(".fieldbook").getByRole("alert")).toContainText("409");
    },
  );
