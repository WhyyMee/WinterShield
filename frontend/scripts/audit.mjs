import { writeFileSync } from "node:fs";
import lighthouse from "lighthouse";
import { launch } from "chrome-launcher";
const chrome = await launch({
  chromeFlags: ["--headless", "--disable-extensions"],
});
try {
  const { lhr } = await lighthouse(
    process.env.UI_URL || "http://127.0.0.1:8000/",
    { port: chrome.port, onlyCategories: ["accessibility"], output: "json" },
  );
  const score = lhr.categories.accessibility.score * 100;
  writeFileSync(
    "lighthouse-" + (process.env.NEXT_PUBLIC_MODE || "MOCK") + ".json",
    JSON.stringify(lhr, null, 2),
  );
  console.log(
    "Lighthouse dashboard accessibility",
    score,
    score >= 95 ? "MET" : "MISSED",
  );
  if (score < 95) process.exitCode = 1;
} finally {
  await chrome.kill();
}
