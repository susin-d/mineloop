import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";

const OUT_DIR = path.resolve(import.meta.dirname, "public");
fs.mkdirSync(OUT_DIR, { recursive: true });

const CHROME_PATH = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";

const PAGES = [
  { name: "landing", url: "http://localhost:3000/", waitMs: 1800 },
  { name: "dashboard", url: "http://localhost:3000/dashboard", waitMs: 2600 },
  { name: "overview", url: "http://localhost:3000/hubs", waitMs: 2600 },
];

const browser = await chromium.launch({
  executablePath: CHROME_PATH,
  headless: true,
  args: ["--no-sandbox", "--disable-gpu-sandbox"],
});

const context = await browser.newContext({
  viewport: { width: 1536, height: 864 },
  deviceScaleFactor: 1.25,
});

const meta = {};

try {
  for (const p of PAGES) {
    const page = await context.newPage();
    console.log(`Capturing ${p.name}: ${p.url}`);
    await page.goto(p.url, { waitUntil: "networkidle", timeout: 60000 });
    await page.waitForTimeout(p.waitMs);

    const dims = await page.evaluate(() => ({
      scrollWidth: Math.round(document.documentElement.scrollWidth * window.devicePixelRatio),
      scrollHeight: Math.round(document.documentElement.scrollHeight * window.devicePixelRatio),
    }));

    const outPath = path.join(OUT_DIR, `${p.name}.png`);
    await page.screenshot({ path: outPath, fullPage: true, type: "png" });
    meta[p.name] = dims;
    console.log(`  saved ${outPath} (${dims.scrollWidth}x${dims.scrollHeight})`);
    await page.close();
  }
  fs.writeFileSync(path.join(OUT_DIR, "meta.json"), JSON.stringify(meta, null, 2));
} finally {
  await browser.close();
}
