# RED TICKET PRO + Hyperbrowser (iPhone)

The iPhone app remains a static GitHub Pages site. Browser sessions run in a
separate Vercel serverless function so the Hyperbrowser API key never reaches
the public frontend.

## One-time setup (no computer required if using GitHub/Vercel mobile websites)

1. Create a Hyperbrowser API key at https://app.hyperbrowser.ai.
2. Sign in to https://vercel.com using the GitHub account that owns this repo.
3. Import `joshuakelly098x-droid/red-ticket-pro` as a Vercel project. Keep the
   project root at the repository root and use the default Node.js runtime.
4. In Vercel Project Settings -> Environment Variables, add these values for
   Production (and Preview if desired):
   - `HYPERBROWSER_API_KEY`: your Hyperbrowser API key.
   - `APP_ACCESS_TOKEN`: generate a long random secret (at least 32 characters).
   - `APP_ORIGIN`: `https://joshuakelly098x-droid.github.io`
5. Redeploy after adding the variables. Copy the deployed Vercel project URL.
6. Open RED TICKET PRO on your iPhone. In the Hyperbrowser panel, save that
   Vercel API URL and the same app access token. They are stored only in this
   browser's local storage; the API token is not committed to GitHub.
7. Tap Test connection.

The backend accepts requests only from the configured GitHub Pages origin and
requires the app access token. Treat that token as a password. If it is exposed,
rotate it in Vercel and update it in the app.

## iPhone controls

- **Start Browser** creates a cloud browser session with a 15-minute timeout
  and returns a live-view link. The session can also be stopped manually.
- **Run Task** creates a short-lived browser session, reads Liverpool FC's
  official fixtures, tickets and news pages, returns relevant excerpts, and
  always closes the Playwright connection and stops the session.
- **Stop Browser** ends the manually started session.

The research task is read-only. It does not sign in, solve CAPTCHAs, bypass
queues, buy tickets, or establish seat availability. Confirm sale dates,
eligibility and availability on the official Liverpool ticketing page.

## Local development

Install Node.js 20+, then run `npm install`. Set the three environment
variables above and run `npx vercel dev`. The app's Hyperbrowser API URL can
point to `http://localhost:3000` for local testing, but browser-origin checks
must be configured accordingly.

## CLI and sandbox workflows

Install the official CLI using the current instructions at
https://www.hyperbrowser.ai/docs/sandboxes/install. On macOS/Linux:

```sh
curl -fsSL https://www.hyperbrowser.ai/cli/install.sh | sh
hx version
hx --help
hx auth login
```

Windows installation is documented on the same official page. Common sandbox
commands:

```sh
hx vm create node
hx vm list
hx vm get <sandbox-id>
hx vm exec <sandbox-id> 'pwd'
hx vm process start <sandbox-id> 'python3 -m http.server 3000'
hx vm process list <sandbox-id>
hx vm stop <sandbox-id>
```

See https://www.hyperbrowser.ai/docs/cli/sandboxes for volumes, ports,
networking, processes and file operations. Always stop sandboxes when done.
