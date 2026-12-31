#!/usr/bin/env python3
"""Refresh the public fixtures feed from Liverpool FC's official fixtures page."""
# Hourly GitHub Actions refresh; the app reads the generated fixtures.json.
import datetime as dt, html, json, re, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

URL = "https://www.liverpoolfc.com/en-us/matches/mens-team/fixtures"
OUT = Path("fixtures.json")

def get():
    req = urllib.request.Request(URL, headers={"User-Agent":"Mozilla/5.0 RED-TICKET-PRO fan fixture feed"})
    with urllib.request.urlopen(req, timeout=40) as response:
        return response.read().decode("utf-8", "replace")

def walk(value):
    if isinstance(value, dict):
        if value.get("@type") in ("SportsEvent", "Event", "FootballMatch"):
            yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)

def clean(v):
    if isinstance(v, dict):
        return v.get("name", "")
    return str(v or "")

def main():
    page = get()
    events = []
    for match in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', page, re.I | re.S):
        try:
            data = json.loads(html.unescape(match.group(1)))
        except Exception:
            continue
        for event in walk(data):
            name = clean(event.get("name"))
            start = event.get("startDate")
            if not name or not start or "Liverpool" not in name:
                continue
            events.append({
                "name": name,
                "date": start,
                "competition": clean(event.get("sport")) or clean(event.get("superEvent")),
                "venue": clean(event.get("location")),
                "url": event.get("url") or URL,
                "ticketUrl": "https://www.liverpoolfc.com/tickets",
            })
    if not events:
        # Keep the existing feed intact rather than publish an empty/false feed.
        raise SystemExit("No structured Liverpool match events found; feed not overwritten.")
    unique = { (e["name"], e["date"]): e for e in events }
    now = dt.datetime.now(dt.timezone.utc)
    upcoming = []
    for event in unique.values():
        try:
            when = dt.datetime.fromisoformat(event["date"].replace("Z", "+00:00"))
        except ValueError:
            continue
        if when >= now - dt.timedelta(days=1):
            upcoming.append(event)
    upcoming.sort(key=lambda e:e["date"])
    feed = {
        "source": URL,
        "updatedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
        "timezone": "Europe/London",
        "matches": upcoming,
        "notice": "Fixtures are sourced from Liverpool FC. Ticket sale windows and availability must be confirmed on each official ticket page."
    }
    OUT.write_text(json.dumps(feed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Published {len(upcoming)} upcoming fixtures.")

if __name__ == "__main__":
    main()
