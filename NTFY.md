# ntfy phone alerts for RED TICKET PRO

The ticket checker is already wired to publish notifications to ntfy.sh. It runs hourly through GitHub Actions and sends a phone alert when Liverpool's official ticket pages show a **new sale date**. Times in alert messages are UK local time (GMT/BST). The checker does not claim seat availability.

## One-time setup

1. Install **ntfy** on your iPhone: https://ntfy.sh (App Store link is available from the official site).
2. In ntfy, subscribe to this private-to-your-knowledge topic name:

   `red-ticket-pro-7f3c9b2e6d1a4c8f-lfc-alerts`

   Or open the topic directly: https://ntfy.sh/red-ticket-pro-7f3c9b2e6d1a4c8f-lfc-alerts
3. In GitHub, open this repository → **Settings → Secrets and variables → Actions → New repository secret**.
4. Create a secret named `NTFY_TOPIC` with this exact value:

   `red-ticket-pro-7f3c9b2e6d1a4c8f-lfc-alerts`

5. Open **Actions → Ticket alerts → Run workflow** to send a test notification to your iPhone.

## What gets sent

- New sale dates found on official Liverpool FC ticket pages.
- A tap-through link to the relevant official ticket page.
- A manual test notification when the workflow is run manually.

## Important

ntfy topic names are public channels: anyone who knows the topic name can subscribe, and anyone who knows it may be able to publish to it. This randomly named topic is intended to be difficult to guess, not a password. Do not reuse it for private information. Never put an ntfy publish token or other secret in the public app or repository.

The notification workflow can only alert on sale dates that the official-page checker successfully detects. It does not guarantee complete coverage, monitor live seat inventory, sign in, bypass queues, or buy tickets. Check the linked official Liverpool page for current eligibility and availability.
