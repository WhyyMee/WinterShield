import { defineConfig } from "playwright/test";
export default defineConfig({
  testDir: "tests",
  workers: 1,
  timeout: 30000,
  expect: { timeout: 8000 },
  reporter: "list",
  use: {
    baseURL: process.env.UI_URL || "http://127.0.0.1:8000",
    channel: process.env.CHROME_BIN ? undefined : process.env.CHROME_CHANNEL || "chrome",
    launchOptions: { executablePath: process.env.CHROME_BIN },
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
    contextOptions: { reducedMotion: "reduce" },
  },
});
