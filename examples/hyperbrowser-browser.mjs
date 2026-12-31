import { Hyperbrowser } from "@hyperbrowser/sdk";
import { chromium } from "playwright-core";

const apiKey = process.env.HYPERBROWSER_API_KEY;
if (!apiKey) {
  throw new Error("HYPERBROWSER_API_KEY is required. Set it in your shell environment.");
}

const client = new Hyperbrowser({ apiKey });
let session;
let browser;

try {
  session = await client.sessions.create();
  browser = await chromium.connectOverCDP(session.wsEndpoint);

  const context = browser.contexts()[0];
  const page = context.pages()[0] ?? await context.newPage();
  await page.goto("https://example.com", { waitUntil: "domcontentloaded" });

  console.log("Page title:", await page.title());
} finally {
  try {
    await browser?.close();
  } finally {
    if (session?.id) {
      await client.sessions.stop(session.id);
    }
  }
}
