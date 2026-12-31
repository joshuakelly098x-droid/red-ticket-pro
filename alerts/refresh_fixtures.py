#!/usr/bin/env python3
"""Refresh the public fixtures feed from Liverpool FC's official fixtures page."""
import datetime as dt, html, json, re, urllib.request
from pathlib import Path

URL = "https://www.liverpoolfc.com/en-us/matches/mens-team/fixtures"
OUT = Path("fixtures.json")

def get():
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 RED-TICKET-PRO fan fixture feed"})
    with urllib.request.urlopen(req, timeout=40) as response:
        return response.read().decode("utf-8", "replace")

def first(pattern, text):
    m = re.search(pattern, text)
    return html.unescape(m.group(1)) if m else ""

def parse(page):
    # The match data sits inside script strings, so quotes arrive escaped.
    page = page.replace('\\"', '"')
    kicks = list(re.finditer(r'"kickOffUtc":"([^"]+)"', page))
    found = {}
    for i, kick in enumerate(kicks):
        end = kicks[i + 1].start() if i + 1 < len(kicks) else kick.end() + 8000
        card = page[kick.start():end]
        teams = re.findall(r'fixtureCardSlotted__teamName--(?:opponent|client)[^"]*","children":"([^"]+)"', card)
        if len(teams) < 2:
            continue
        competition = first(r'"className":"srOnly","children":"([^"]+)"', card)
        if '"timeTbc":true' in card[:200] or '"dateTbc":true' in card[:200]:
            competition = (competition + " · date or time to be confirmed").strip(" ·")
        name = html.unescape(f"{teams[0]} v {teams[1]}")
        found[(name, kick.group(1))] = {
            "name": name,
            "date": kick.group(1),
            "competition": competition,
            "venue": first(r'fixtureCardSlotted__stadium__[^"]*","children":"([^"]+)"', card),
            "url": URL,
            "ticketUrl": "https://www.liverpoolfc.com/tickets",
        }
    return sorted(found.values(), key=lambda e: e["date"])

def main():
    now = dt.datetime.now(dt.timezone.utc)
    parsed = parse(get())
    # Liverpool's official fixture announcement confirms this amended date/time.
    # The embedded page payload has previously returned the superseded 5 Jan 20:15 value.
    for fixture in parsed:
        if fixture["name"] == "Sunderland v Liverpool" and fixture["date"].startswith("2027-01-05"):
            fixture["date"] = "2027-01-06T20:00:00.000Z"
    upcoming = [e for e in parsed
                if dt.datetime.fromisoformat(e["date"].replace("Z", "+00:00")) >= now - dt.timedelta(days=1)]
    if not upcoming:
        # Keep the existing feed rather than publish an empty one.
        raise SystemExit("No upcoming Liverpool fixtures found; feed not overwritten.")
    feed = {
        "source": URL,
        "updatedAt": now.isoformat(),
        "timezone": "Europe/London",
        "matches": upcoming,
        "notice": "Fixtures are sourced from Liverpool FC. Confirm ticket sales on each official ticket page.",
    }
    OUT.write_text(json.dumps(feed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Published {len(upcoming)} upcoming fixtures.")

if __name__ == "__main__":
    main()
