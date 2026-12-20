const fs = require("fs"),
  esbuild = require("esbuild");
const manual = process.argv.includes("--manual");
const base = "./mock-out",
  template = fs.readFileSync(base + (manual ? "/design.html" : "/index.html"), "utf8");
const style = [...template.matchAll(/<link rel="stylesheet" href="([^"]+)"/g)]
  .map((m) => fs.readFileSync(base + m[1], "utf8"))
  .join("\n")
  .replace(
    /url\((\/[^)]+)\)/g,
    (_, p) =>
      "url(data:" +
      { woff2: "font/woff2", webp: "image/webp", png: "image/png" }[
        p.split(".").pop()
      ] +
      ";base64," +
      fs.readFileSync(base + p).toString("base64") +
      ")",
  );
const code = esbuild.buildSync({
  stdin: {
    contents:
      "import React from 'react';import {createRoot} from 'react-dom/client';import Site from './app/" + (manual ? "design/manual" : "page") + "'; createRoot(document.getElementById('root')).render(<Site/>)",
    resolveDir: process.cwd(),
    loader: "tsx",
  },
  jsx: "automatic",
  define: {
    "process.env.NODE_ENV": '"production"',
    "process.env.NEXT_PUBLIC_MODE": '"MOCK"',
  },
  minify: true,
  bundle: true,
  write: false,
}).outputFiles[0].text;
const html =
  "<!doctype html>" +
  template.match(/<html [^>]+>/)[0] +
  '<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WinterShield · ' + (manual ? 'Field manual' : 'Delhi relief · Mock data') + '</title><style>' +
  style +
  '</style></head><body><div id="root"></div><script>' +
  code.replace(/<\/script/gi, "<\\/script") +
  "</script></body></html>";
fs.writeFileSync(manual ? "../WinterShield-Field-Manual.html" : "../WinterShield-Preview.html", html);
