// Capture a scroll-through of the running viewer as PNG frames.
// Frames are real screenshots of the real app against real findings.json —
// nothing here composites or fakes UI. ffmpeg turns them into the clip.
//
//   node scripts/record_demo.mjs [outDir] [url]

import { mkdir, rm } from "node:fs/promises";
import path from "node:path";
import { chromium } from "playwright";

const OUT = process.argv[2] ?? "/tmp/scribecheck-frames";
const URL = process.argv[3] ?? "http://localhost:4311";

const W = 1080;
const H = 1350; // LinkedIn portrait
const FPS = 25;
const SECONDS = 15;
const TOTAL = FPS * SECONDS;

const HOLD_TOP = Math.round(TOTAL * 0.16); // let the counters land
const HOLD_END = Math.round(TOTAL * 0.18); // rest on the clean encounter
const SCROLL = TOTAL - HOLD_TOP - HOLD_END;

const easeInOut = (t) => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2);

const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage({ viewportSize: { width: W, height: H }, deviceScaleFactor: 2 });

await page.goto(URL, { waitUntil: "networkidle" });
await page.waitForSelector(".stat .v");

await rm(OUT, { recursive: true, force: true });
await mkdir(OUT, { recursive: true });

const maxScroll = await page.evaluate(
  () => document.documentElement.scrollHeight - window.innerHeight,
);

let n = 0;
const shoot = async () =>
  page.screenshot({ path: path.join(OUT, `f${String(n++).padStart(4, "0")}.png`) });

for (let i = 0; i < HOLD_TOP; i++) await shoot();

for (let i = 0; i < SCROLL; i++) {
  const y = Math.round(easeInOut(i / (SCROLL - 1)) * maxScroll);
  await page.evaluate((v) => window.scrollTo(0, v), y);
  await shoot();
}

await page.evaluate((v) => window.scrollTo(0, v), maxScroll);
for (let i = 0; i < HOLD_END; i++) await shoot();

await browser.close();
console.log(`${n} frames -> ${OUT} (scrollable height ${maxScroll}px)`);
