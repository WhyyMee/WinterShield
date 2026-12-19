// Isolated component tests with the real React components, no browser/server required.
const { test, after } = require("node:test");
const assert = require("node:assert/strict");
const { JSDOM } = require("jsdom");
const fs = require("node:fs");
const ts = require("typescript");
const dom = new JSDOM(
  '<!doctype html><html lang="en"><head><title>WinterShield tests</title></head><body><div id="app"></div></body></html>',
  { url: "http://localhost/", pretendToBeVisual: true },
);
const win = dom.window;
for (const name of [
  "window",
  "document",
  "HTMLElement",
  "Element",
  "SVGElement",
  "Node",
  "Event",
  "MutationObserver",
  "localStorage",
  "getComputedStyle",
  "HTMLInputElement",
  "HTMLSelectElement",
  "NodeFilter",
  "CustomEvent",
  "DocumentFragment",
  "FormData",
  "HTMLButtonElement",
])
  global[name] = win[name];
global.requestAnimationFrame = win.requestAnimationFrame.bind(win);
global.cancelAnimationFrame = win.cancelAnimationFrame.bind(win);
win.matchMedia = () => ({
  matches: true,
  addListener() {},
  removeListener() {},
  addEventListener() {},
  removeEventListener() {},
});
global.ResizeObserver = win.ResizeObserver = class {
  observe() {}
  unobserve() {}
  disconnect() {}
};
global.IS_REACT_ACT_ENVIRONMENT = true;
require.extensions[".ts"] = require.extensions[".tsx"] = (mod, path) =>
  mod._compile(
    ts.transpileModule(fs.readFileSync(path, "utf8"), {
      compilerOptions: {
        jsx: ts.JsxEmit.ReactJSX,
        target: ts.ScriptTarget.ES2022,
        module: ts.ModuleKind.CommonJS,
        esModuleInterop: true,
      },
    }).outputText,
    path,
  );
const React = require("react"),
  { act, createElement: h } = React;
const { createRoot } = require("react-dom/client");
const lucide = require.resolve("lucide-react");
if (lucide.endsWith("/cjs/lucide-react.js"))
  require.cache[lucide] = {
    loaded: true,
    exports: require(lucide.replace("/cjs/", "/esm/")),
  };
const { Count, Pipeline, Walkthrough } = require("../components/common.tsx");
const container = document.querySelector("#app");
const root = createRoot(container);
const render = (c, p) =>
  act(() => {
    root.render(h(c, p));
  });
const text = () =>
  [...container.querySelectorAll("strong")].map((x) => Number(x.textContent));
after(() => {
  act(() => root.unmount());
  win.close();
});
test("counter reflects whole units, zero and decimals with reduced motion", () => {
  for (const [n, decimals] of [
    [500, 0],
    [0, 0],
    [71.25, 2],
  ]) {
    render(Count, { n, decimals });
    assert.equal(container.textContent, n.toFixed(decimals));
  }
});
test("pipeline conserves 50 units on every handoff and return", () => {
  for (const values of [
    [50, 0, 0, 0],
    [20, 30, 0, 0],
    [20, 0, 30, 0],
    [20, 0, 10, 20],
    [20, 0, 0, 30],
    [30, 0, 0, 20],
  ]) {
    render(Pipeline, { values });
    assert.deepEqual(text(), values);
    assert.equal(
      text().reduce((a, b) => a + b),
      50,
    );
    assert.equal(container.querySelector(".flow"), null);
  }
});
test("walkthrough keeps ten in transit until origin receipt", () => {
  render(Walkthrough, {});
  const click = (name) =>
    act(() => {
      [...container.querySelectorAll("button")]
        .find((b) => b.textContent === name)
        .click();
    });
  click("B declines");
  click("6");
  assert.deepEqual(text(), [20, 0, 10, 20]);
  click("7");
  assert.deepEqual(text(), [30, 0, 0, 20]);
  click("B accepts");
  assert.deepEqual(text(), [20, 0, 0, 30]);
});
test("frozen adapter handles an isolated race, pickup and demand reduction", async () => {
  const { api, command, summary } = require("../lib/api.ts");
  const { generate, approve } = require("../components/optimizer.tsx");
  const s = { item: "blanket", run: "component", weather: false },
    a = api(s);
  const b = await a("/v1/board"),
    p = await generate(a, "blanket", b.snapshot_version);
  const task = (await approve(a, p)).tasks[0];
  const vols = [api(s, "V01"), api(s, "V04")];
  const results = await Promise.allSettled(
    vols.map((v) =>
      v("/v1/tasks/claim", { ...command(1, "claim"), task_id: task.task_id }),
    ),
  );
  assert.deepEqual(
    results.map((x) => x.status),
    ["fulfilled", "rejected"],
  );
  assert.equal(results[1].reason.status, 409);
  await vols[0]("/v1/tasks/pickup", {
    ...command(2, "pickup"),
    task_id: task.task_id,
  });
  await a("/v1/requests/revise", {
    ...command(1, "revise"),
    shelter_id: "S01",
    requested_total: 40,
  });
  assert.deepEqual(summary(await a("/v1/board")).buckets, [25, 425, 50, 0]);
  assert.equal((await a("/v1/reconcile")).ok, true);
});
