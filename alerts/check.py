"""Open a GitHub issue when liverpoolfc.com lists a new ticket sale date."""
import datetime as dt, html, json, os, re, sys, time, urllib.request
from zoneinfo import ZoneInfo

SITE = "https://www.liverpoolfc.com"
LISTS = ["/tickets", "/tickets/tickets-availability"]
LINK = re.compile(r"/tickets/(?:match|tickets-availability)/[a-z0-9-]+")
SALE = re.compile(r"\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]* (\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* (\d{4}), (\d{1,2})[:.](\d{2})\s?([ap]m)?", re.I)
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "red-ticket-pro-alerts (personal fan project)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")

def text_of(page):
    page = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", page)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())

def sale_dates(text, now):
    found = set()
    for m in SALE.finditer(text):
        day, mon, year, hour, minute, half = m.groups()
        hour = int(hour)
        if half and half.lower() == "pm" and hour < 12:
            hour += 12
        try:
            when = dt.datetime(int(year), MONTHS.index(mon.lower()) + 1, int(day), hour, int(minute))
        except ValueError:
            continue
        if when >= now:
            found.add(when.strftime("%Y-%m-%d %H:%M"))
    return sorted(found)

def name_of(path):
    slug = path.rsplit("/", 1)[1]
    return slug.replace("-", " ").title().replace(" V ", " v ")

def api(method, path, body=None):
    req = urllib.request.Request(
        "https://api.github.com/repos/" + os.environ["GITHUB_REPOSITORY"] + path,
        data=json.dumps(body).encode() if body else None, method=method,
        headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def notify(title, message, link):
    """Push to the phone through ntfy. Does nothing until the NTFY_TOPIC secret is set."""
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        return
    body = {"topic": topic, "title": title, "message": message, "click": link, "priority": 4}
    req = urllib.request.Request("https://ntfy.sh/", data=json.dumps(body).encode(), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30):
            print("Phone notification sent")
    except Exception as e:
        print(f"Phone notification failed: {type(e).__name__}")

def all_issues():
    page = 1
    while True:
        batch = api("GET", f"/issues?state=all&labels=ticket-alert&per_page=100&page={page}")
        yield from batch
        if len(batch) < 100:
            return
        page += 1

def main():
    paths = set()
    for path in LISTS:
        try:
            paths |= set(LINK.findall(get(SITE + path)))
        except Exception as e:
            print(f"Could not read {path}: {e}")
    if not paths:
        sys.exit("No fixtures found. The club site may have changed or blocked the check. Check tickets yourself.")
    print(f"Found {len(paths)} fixture pages")
    issues = {i["title"]: i for i in all_issues()}
    now, failed = dt.datetime.now(ZoneInfo("Europe/London")).replace(tzinfo=None), 0
    for path in sorted(paths):
        time.sleep(2)
        try:
            dates = sale_dates(text_of(get(SITE + path)), now)
        except Exception as e:
            print(f"Could not read {path}: {e}")
            failed += 1
            continue
        print(path, dates)
        if not dates:
            continue
        title = "Ticket sale dates: " + name_of(path)
        old = issues.get(title)
        seen = set(re.findall(r"- (\d{4}-\d\d-\d\d \d\d:\d\d)", (old or {}).get("body") or ""))
        new = [d for d in dates if d not in seen]
        if not new:
            continue
        lines = "\n".join("- " + d for d in sorted(seen | set(dates)))
        owner = os.environ["GITHUB_REPOSITORY_OWNER"]
        body = f"@{owner} sale dates listed (UK time):\n\n{lines}\n\nBuy tickets and check eligibility: {SITE}{path}"
        if old:
            api("PATCH", f"/issues/{old['number']}", {"body": body, "state": "open"})
            api("POST", f"/issues/{old['number']}/comments", {"body": f"@{owner} new dates: {', '.join(new)}\n\n{SITE}{path}"})
        else:
            api("POST", "/issues", {"title": title, "body": body, "labels": ["ticket-alert"]})
        notify(name_of(path), "New sale dates (UK): " + ", ".join(new) + ". Tap to open the official page.", SITE + path)
    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
        notify("RED TICKET PRO test", "Notifications are working. Tap to see official tickets.", SITE + "/tickets")
    if failed == len(paths):
        sys.exit("Every fixture page failed to load.")

if __name__ == "__main__":
    main()
