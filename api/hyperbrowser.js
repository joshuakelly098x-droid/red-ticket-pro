import { Hyperbrowser } from "@hyperbrowser/sdk";
import { chromium } from "playwright-core";
import { timingSafeEqual } from "node:crypto";

export const config = { maxDuration: 60 };

const OFFICIAL_PAGES = [
  "https://www.liverpoolfc.com/en-us/matches/mens-team/fixtures",
  "https://www.liverpoolfc.com/tickets",
  "https://www.liverpoolfc.com/news",
];

function send(res, status, payload) {
  res.status(status).setHeader("Cache-Control", "no-store").json(payload);
}

function allowedOrigin(req) {
  const expected = process.env.APP_ORIGIN;
  const origin = req.headers.origin;
  return !!expected && origin === expected;
}

function authorized(req) {
  const expected = process.env.APP_ACCESS_TOKEN || "";
  const supplied = req.headers["x-app-token"] || "";
  if (!expected || typeof supplied !== "string") return false;
  const a = Buffer.from(expected);
  const b = Buffer.from(supplied);
  return a.length === b.length && timingSafeEqual(a, b);
}

function client() {
  const apiKey = process.env.HYPERBROWSER_API_KEY;
  if (!apiKey) throw new Error("Hyperbrowser is not configured on the server.");
  return new Hyperbrowser({ apiKey });
}

export default async function handler(req, res) {
  res.setHeader("Vary", "Origin");
  if (req.method === "OPTIONS") {
    if (!allowedOrigin(req)) return send(res, 403, { error: "Origin not allowed." });
    res.setHeader("Access-Control-Allow-Origin", process.env.APP_ORIGIN);
    res.setHeader("Access-Control-Allow-Headers", "Content-Type, X-App-Token");
    res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
    return res.status(204).end();
  }
  if (!allowedOrigin(req)) return send(res, 403, { error: "This app origin is not allowed." });
  res.setHeader("Access-Control-Allow-Origin", process.env.APP_ORIGIN);
  if (!authorized(req)) return send(res, 401, { error: "Add the correct app access token in RED TICKET PRO settings." });
  if (req.method === "GET") return send(res, 200, { ok: true, service: "RED TICKET PRO Hyperbrowser API" });
  if (req.method !== "POST") return send(res, 405, { error: "Use GET or POST." });

  const { action, sessionId, task } = req.body || {};
  let hb;
  try {
    hb = client();
    if (action === "start") {
      let session;
      let browser;
      let handedOff = false;
      try {
        session = await hb.sessions.create({
          timeoutMinutes: 15,
          screen: { width: 1280, height: 800 },
        });
        if (!session?.id || !session?.liveUrl) throw new Error("Hyperbrowser did not return a usable session.");
        browser = await chromium.connectOverCDP(`${session.wsEndpoint}&keepAlive=true`);
        const context = browser.contexts()[0];
        const page = context.pages()[0] ?? await context.newPage();
        await page.goto(OFFICIAL_PAGES[0], { waitUntil: "domcontentloaded", timeout: 15000 });
        handedOff = true;
        return send(res, 200, {
          ok: true,
          status: "active",
          sessionId: session.id,
          liveUrl: session.liveUrl,
          expiresInMinutes: 15,
        });
      } finally {
        try {
          await browser?.close();
        } finally {
          if (session?.id && !handedOff) await hb.sessions.stop(session.id).catch(() => {});
        }
      }
    }

    if (action === "stop") {
      if (typeof sessionId !== "string" || !/^[a-zA-Z0-9-]{8,100}$/.test(sessionId)) {
        return send(res, 400, { error: "A valid session ID is required." });
      }
      await hb.sessions.stop(sessionId);
      return send(res, 200, { ok: true, status: "stopped" });
    }

    if (action === "run") {
      const requestText = typeof task === "string" ? task.trim().slice(0, 300) : "";
      if (!requestText) return send(res, 400, { error: "Tell the agent what Liverpool ticket information to look for." });
      let session;
      let browser;
      const results = [];
      try {
        session = await hb.sessions.create({ timeoutMinutes: 3 });
        browser = await chromium.connectOverCDP(session.wsEndpoint);
        const context = browser.contexts()[0];
        for (const url of OFFICIAL_PAGES) {
          const page = await context.newPage();
          try {
            await page.goto(url, { waitUntil: "domcontentloaded", timeout: 10000 });
            await page.locator("details > summary").evaluateAll(nodes => nodes.forEach(node => node.click())).catch(() => {});\n            const title = await page.title();
            const body = await page.locator("body").innerText({ timeout: 5000 }).catch(() => "");
            const lines = body.split(/\r?\n/).map(x => x.trim()).filter(Boolean);
            const terms = requestText.toLowerCase().split(/[^a-z0-9]+/).filter(x => x.length > 3);
            const relevant = lines.filter(line => {
              const lower = line.toLowerCase();
              return /ticket|sale|ballot|members|availability|fixture|kick.?off|hospitality|exchange|deadline|register|on sale/.test(lower)
                || terms.some(term => lower.includes(term));
            }).slice(0, 45);
            results.push({ url, title, excerpts: relevant.length ? relevant : lines.slice(0, 20) });
          } catch {
            results.push({ url, title: "Page could not be read", excerpts: ["The official page did not load in time. Open the source link to check it directly."] });
          } finally {
            await page.close().catch(() => {});
          }
        }
        return send(res, 200, {
          ok: true,
          status: "completed",
          task: requestText,
          checkedAt: new Date().toISOString(),
          timezone: "Europe/London",
          availabilityVerified: false,
          note: "Read-only research from official Liverpool FC pages. These excerpts do not confirm live seat inventory or ticket availability; verify sale status and eligibility on the official page.",
          results,
        });
      } finally {
        try {
          await browser?.close();
        } finally {
          if (session?.id) await hb.sessions.stop(session.id).catch(() => {});
        }
      }
    }

    return send(res, 400, { error: "Unknown action. Use start, stop or run." });
  } catch (error) {
    // Deliberately omit provider error details and credentials from client responses.
    const message = error?.message?.includes("not configured")
      ? "The Hyperbrowser API key has not been configured on the backend."
      : "Hyperbrowser could not complete that request. Check backend setup and try again.";
    return send(res, 502, { error: message });
  }
}
