"""Open a GitHub issue when liverpoolfc.com lists a new ticket sale date."""
import datetime as dt, html, json, os, re, sys, time, urllib.request
from zoneinfo import ZoneInfo

SITE = "https://www.liverpoolfc.com"
LISTS = ["/tickets", "/tickets/tickets-availability"]
LINK = re.compile(r"/tickets/(?:match|tickets-availability)/[a-z0-9-]+")
SALE = re.compile(r"\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]* (\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* (\d{4}),? (\d{1,2})(?:[:.](\d{2})\s?([ap]m)?|\s?([ap]m))", re.I)
KIND = re.compile(r"register|registration|on sale|ticket sale", re.I)
MEMBERS = re.compile(r"(?:additional|all) members[\u2019']? sale|all red members sale", re.I)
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
        day, mon, year, hour, minute, half, bare = m.groups()
        hour, half = int(hour), (half or bare or "").lower()
        if half == "pm" and hour < 12:
            hour += 12
        elif half == "am" and hour == 12:
            hour = 0
        try:
            when = dt.datetime(int(year), MONTHS.index(mon.lower()) + 1, int(day), hour, int(minute or 0))
        except ValueError:
            continue
        labels = KIND.findall(text[max(0, m.start() - 60):m.start()])
        kind = "date" if not labels else "register" if labels[-1].lower().startswith("regist") else "sale"
        if when >= now:
            found.add(when.strftime("%Y-%m-%d %H:%M ") + kind)
    return sorted(found)

def all_members_registration(text):
    """Latest listed opening time of the All Members sale registration, or "" if none is listed."""
    found, dates = [], list(SALE.finditer(text))
    for i, m in enumerate(dates):
        labels = KIND.findall(text[max(0, m.start() - 60):m.start()])
        if not labels or not labels[-1].lower().startswith("regist"):
            continue
        stop = dates[i + 1].start() if i + 1 < len(dates) else len(text)
        if not MEMBERS.search(text[m.end():min(stop, m.end() + 300)]):
            continue
        when = sale_dates("register " + m.group(0), dt.datetime.min)
        found += [d[:16] for d in when]
    return max(found, default="")

COMPETITION = re.compile(r"\bBack \d\d:\d\d / \w{3} \d{1,2} \w{3} .{0,120}?\b(Premier League|Carabao Cup|Champions League|Europa League|FA Cup|Community Shield|Super League|Friendly)\b", re.I)

KICKOFF = re.compile(r"\bBack (\d\d:\d\d) / \w{3} (\d{1,2}) (\w{3})\b")

def page_entry(page, sales):
    """What the app needs from one match page: kick-off (to match the fixture list), competition and sales."""
    entry = {"sales": sales} if sales else {}
    kickoff, comp = KICKOFF.search(page), COMPETITION.search(page)
    if kickoff:
        entry["kickoff"] = f"{int(kickoff[2])} {kickoff[3].upper()} {kickoff[1]}"
    if comp:
        entry["competition"] = comp.group(1)
    if kickoff:
        entry["home"] = page[kickoff.end():].lstrip().startswith("Liverpool")
    return entry

def load_profile():
    """The owner's membership, from a private Actions secret. Never print it: the logs are public."""
    try:
        profile = json.loads(os.environ.get("MEMBERSHIP") or "{}")
    except ValueError:
        print("The MEMBERSHIP secret is not valid, so the hand-checked rules are used.")
        return {}
    return profile if isinstance(profile, dict) and profile.get("type") else {}

def rules_out(title, entry, profile):
    """True only when the club's group name clearly excludes the owner. Any doubt keeps the alert."""
    t, kind = title.lower(), profile["type"]
    for word, key in (("wheelchair", "wheel"), ("priority right", "priority"), ("young adult", "young")):
        if word in t and not profile.get(key):
            return True
    if re.search(r"\blocal\b", t) and not profile.get("local"):
        return True
    if kind == "none" and re.search(r"member|season ticket", t):
        return True
    if kind == "member" and "season ticket" in t and not re.search(r"all red|member", t):
        return True
    need = re.search(r"credit balance of (\d+)", t)
    comp = {"Premier League": "League", "Carabao Cup": "League Cup", "FA Cup": "FA Cup",
            "Champions League": "European", "Europa League": "European"}.get(entry.get("competition"))
    if need and comp and "home" in entry:
        have = str(profile.get("credits", {}).get(comp + (" home" if entry["home"] else " away"), ""))
        return have.isdigit() and int(have) < int(need[1])
    return False

def unknown_credits(title, entry, profile):
    """True when a sale needs credits that the membership settings don't give."""
    comp = {"Premier League": "League", "Carabao Cup": "League Cup", "FA Cup": "FA Cup",
            "Champions League": "European", "Europa League": "European"}.get(entry.get("competition"))
    if not re.search(r"(?i)credit balance of \d+", title):
        return False
    if not comp or "home" not in entry:
        return True
    return not str(profile.get("credits", {}).get(comp + (" home" if entry["home"] else " away"), "")).isdigit()

def own_rule(rule, entry, profile):
    """The hand-checked rule, updated by what the club page and the owner's membership say."""
    sales = entry.get("sales", {})
    if not profile or not sales:
        return rule
    out = {d for d, groups in sales.items() if all(rules_out(g["title"], entry, profile) for g in groups)}
    mine = {**rule, "skip": sorted((set(rule.get("skip", [])) - set(sales)) | out)}
    # A blank credit box is not a reason to overturn a hand-checked "no".
    known = [d for d, groups in sales.items() if any(
        not rules_out(g["title"], entry, profile) and not unknown_credits(g["title"], entry, profile) for g in groups)]
    if rule.get("status") == "no" and known:
        del mine["status"]
    elif set(sales) == out:
        mine["status"] = "no"
    return mine

# Groups the owner can never join, so their dates are never worth a notification.
EVERYDAY = {"type": "member"}
UNTIL = re.compile(r"regist.{0,100}?\buntil (\d{1,2})(?:[.:](\d{2}))?\s?(am|pm|noon) \w+day (\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)", re.I)

def never_for_me(sales):
    """Times where every group on sale is young adult, local, wheelchair or Priority Right only."""
    return {d for d, groups in sales.items() if all(rules_out(g["title"], {}, EVERYDAY) for g in groups)}

def registration_closes(sales, entry, profile):
    """Earliest "registration open until" time among the groups the owner may be in, or ""."""
    found = []
    for opens, groups in sales.items():
        start = dt.datetime.strptime(opens, "%Y-%m-%d %H:%M")
        for g in groups:
            m = UNTIL.search(" ".join(g["details"].split()))
            if not m or rules_out(g["title"], entry, profile or EVERYDAY):
                continue
            hour, minute, half, day, month = m.groups()
            hour = int(hour) % 12 + (12 if half.lower() in ("pm", "noon") else 0)
            month = MONTHS.index(month.lower()) + 1
            try:
                # The club gives no year: a month earlier than the opening month is next year.
                end = dt.datetime(start.year + (month < start.month), month, int(day), hour, int(minute or 0))
            except ValueError:
                continue
            if end > start:
                found.append(f"{end:%Y-%m-%d %H:%M}")
    return min(found, default="")

def summary_of(details):
    """The facts that decide whether to act: closing time, guarantee and who may buy. Quoted from the club."""
    flat = " ".join(details.split())
    sentences = [re.sub(r"^(?:(?:ELIGIBILITY|TICKET SALE|IMPORTANT|ONLY IN THE EVENT TICKETS REMAIN)\s+)+", "", s)
                 for s in re.split(r"(?<=\.)\s+", flat)]
    out = [s for s in sentences if re.search(r"\buntil\b|^From \d|^Ballot:", s)][:2]
    if re.search(r"non[- ]{1,2}guaranteed", flat, re.I):
        out.append("Not guaranteed.")
    elif re.search(r"\bguaranteed sale\b|\btickets in this sale are guaranteed", flat, re.I):
        out.append("Guaranteed.")
    if re.search(r"in the event tickets remain|only take place if tickets remain", flat, re.I):
        out.append("Only if tickets are left.")
    out += [s for s in sentences if s not in out and re.search(r"^Only (?!in the event)|\bmust have\b", s)]
    return " ".join(out)

def sale_conditions(page, now):
    """{"YYYY-MM-DD HH:MM": [{title, summary, details}]} from each dated section of a match page."""
    found = {}
    for chunk in page.split('<section aria-label="')[1:]:
        when = re.search(r'sale-date[^>]*?dateTime="(\d{4}-\d\d-\d\d)T(\d\d:\d\d)|dateTime="(\d{4}-\d\d-\d\d)T(\d\d:\d\d)[^>]*sale-date', chunk, re.I)
        body = re.search(r"(?s)<article\b[^>]*>(.*?)</article>", chunk)
        if not when or not body:
            continue
        day, clock = [g for g in when.groups() if g]
        if f"{day} {clock}" < f"{now:%Y-%m-%d %H:%M}":
            continue
        # The credit requirement sits under the title, outside the aria-label and the article.
        extra = re.search(r'(?s)__assistive-text"[^>]*>(.*?)</span>', chunk[:body.start()])
        title = " ".join(filter(None, (html.unescape(chunk.split('"', 1)[0]), extra and text_of(extra[1]))))
        details = "\n".join(filter(None, map(text_of, re.split(r"</p>|</li>|<br\s*/?>", body.group(1)))))
        found.setdefault(f"{day} {clock}", []).append(
            {"title": title, "summary": summary_of(details), "details": details})
    return found

def save_conditions(path, fresh, paths):
    """Keep the last good reading for a page that could not be loaded; drop pages no longer listed."""
    try:
        with open(path) as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {}
    slugs = {p.rsplit("/", 1)[1] for p in paths}
    merged = {k: v for k, v in {**old, **fresh}.items() if k in slugs and v}
    with open(path, "w") as f:
        json.dump(merged, f, indent=1, ensure_ascii=False, sort_keys=True)

def fetch_pages(paths):
    """Read every page, then give the ones that failed another go after a pause."""
    pages, waiting = {}, sorted(paths)
    for pause in (0, 60, 180):
        if not waiting:
            break
        time.sleep(pause)
        failed = []
        for path in waiting:
            time.sleep(2)
            try:
                pages[path] = get(SITE + path)
            except Exception as e:
                print(f"Could not read {path}: {e}")
                failed.append(path)
                if len(failed) >= 3 and failed[-3:] == waiting[waiting.index(path) - 2:waiting.index(path) + 1]:
                    # Three in a row: the site has stopped answering, so wait before asking again.
                    failed += waiting[waiting.index(path) + 1:]
                    break
        waiting = failed
    return pages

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

def notify(title, message, link, at=None):
    """Push to the phone through ntfy. Does nothing until the NTFY_TOPIC secret is set."""
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        return False
    body = {"topic": topic, "title": title, "message": message, "click": link, "priority": 4}
    if at:
        body["delay"] = str(at)  # ntfy holds the message until this Unix time (3 days at most)
    req = urllib.request.Request("https://ntfy.sh/", data=json.dumps(body).encode(), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30):
            print("Phone notification scheduled" if at else "Phone notification sent")
            return True
    except Exception as e:
        print(f"Phone notification failed: {type(e).__name__}")
        return False

def remind(name, date, link, now):
    """Schedule a phone alert 15 minutes before a listed time. False means try again next run."""
    when = dt.datetime.strptime(date[:16], "%Y-%m-%d %H:%M")
    send = when - dt.timedelta(minutes=15)
    if send - now > dt.timedelta(hours=71):
        return False
    at = None
    if send - now > dt.timedelta(minutes=1):
        at = int(send.replace(tzinfo=ZoneInfo("Europe/London")).timestamp())
    what = {"register": "Registration opens", "sale": "Sale opens"}.get(date[17:], "Ticket time")
    return notify(name, f"{what} at {when:%H:%M} UK on {when:%a %d %b}. Tap to open Mail, then tap the Liverpool link.", "message://", at)

def members_alerts(name, allreg, link, listed, opening, now):
    """Alert once when an All Members registration date is listed, and once at the time it opens.
    Returns the dates each alert has been sent for; a failed or too-early one is tried next run."""
    if not allreg:
        return listed, opening
    when = dt.datetime.strptime(allreg, "%Y-%m-%d %H:%M")
    shown = f"{when:%H:%M} UK on {when:%a %d %b}"
    if allreg != listed and when > now:
        if notify(name, f"All Members registration date listed: opens {shown}.", link):
            listed = allreg
    wait = when - now
    if allreg != opening and dt.timedelta(hours=-1) < wait <= dt.timedelta(hours=71):
        at = None
        if wait > dt.timedelta(minutes=1):
            at = int(when.replace(tzinfo=ZoneInfo("Europe/London")).timestamp())
        if notify(name, f"All Members registration is OPEN ({shown}). Tap to register.", link, at):
            opening = allreg
    return listed, opening

def load_rules():
    """What the owner can buy, checked by hand. A match that isn't listed still gets every alert."""
    try:
        with open("rules.json") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        print(f"Could not read rules.json: {e}")
        return {}

def timed_alert(name, date, before, message, link, now):
    """Send (or queue with ntfy) an alert `before` the given time. False means try again next run."""
    when = dt.datetime.strptime(date[:16], "%Y-%m-%d %H:%M")
    send = when - before
    if when <= now or send - now > dt.timedelta(hours=71):
        return False
    at = None
    if send - now > dt.timedelta(minutes=1):
        at = int(send.replace(tzinfo=ZoneInfo("Europe/London")).timestamp())
    return notify(name, message.format(when=f"{when:%H:%M} UK on {when:%a %d %b}"), link, at)

def health(problem):
    """Warn once when the checker stops reading the club site, and clear the warning when it works again."""
    open_ones = api("GET", "/issues?state=open&labels=checker-broken")
    if problem and not open_ones:
        if notify("Ticket checker problem", problem + " Check the club site yourself.", SITE + "/tickets"):
            api("POST", "/issues", {"title": "Ticket checker problem", "body": problem, "labels": ["checker-broken"]})
    elif not problem:
        for issue in open_ones:
            api("PATCH", f"/issues/{issue['number']}", {"state": "closed"})

APP = "https://joshuakelly098x-droid.github.io/red-ticket-pro/"

def registered_slugs():
    """Matches the owner has marked as registered, by opening an issue from the app."""
    issues = api("GET", f"/issues?state=all&creator={os.environ['GITHUB_REPOSITORY_OWNER']}&per_page=100")
    found = (re.fullmatch(r"registered: ([a-z0-9-]+)", i.get("title", "").strip())
             for i in issues if i.get("author_association") == "OWNER")
    return {m[1] for m in found if m}

def week_lines(issues, rules, start, now):
    """What to do in the seven days from `start`, from the saved alerts, so a page that failed today still counts."""
    end, found = start + dt.timedelta(days=7), set()
    for issue in issues:
        body = issue.get("body") or ""
        link = re.search(r"/tickets/(?:match|tickets-availability)/([a-z0-9-]+)", body)
        if issue.get("state") != "open" or not link or "women" in link.group(1):
            continue
        rule = rules.get(link.group(1), {})
        if rule.get("status") == "no":
            continue
        name = rule.get("name") or name_of(link.group(0))
        note = {"yes": "", "maybe": " (only if you registered)"}.get(rule.get("status"), " (check you can apply)")
        entries = [(d, "Registration opens" if k == "register" else "Sale opens" if k == "sale" else "Ticket date")
                   for d, k in re.findall(r"^- (\d{4}-\d\d-\d\d \d\d:\d\d) (\w+)", body, re.M)
                   if d not in rule.get("skip", []) and d not in rule.get("optional", [])]
        if rule.get("done"):
            entries = [e for e in entries if e[1] != "Registration opens"]
        if rule.get("closes") and not rule.get("done"):
            entries.append((rule["closes"], "Registration CLOSES"))
        for date, what in entries:
            when = dt.datetime.strptime(date, "%Y-%m-%d %H:%M")
            if max(start, now) <= when < end:
                found.add((when, f"{when:%a %d %b %H:%M} {what}: {name}{note}"))
    return [line for _, line in sorted(found)]

def weekly_summary(rules, now):
    """One message for Monday 07:00 UK. Handed to ntfy up to a day early, so a late run doesn't delay it."""
    monday = now.date() + dt.timedelta(days=(7 - now.weekday()) % 7)
    send = dt.datetime.combine(monday, dt.time(7))
    if send - now > dt.timedelta(hours=24):
        return
    marker = f"<!-- week: {monday} -->"
    saved = api("GET", "/issues?state=all&labels=weekly-summary")
    if saved and marker in (saved[0].get("body") or ""):
        return
    lines = week_lines(all_issues(), rules, dt.datetime.combine(monday, dt.time()), now)
    at = None
    if send - now > dt.timedelta(minutes=1):
        at = int(send.replace(tzinfo=ZoneInfo("Europe/London")).timestamp())
    if not notify("Your ticket week", "\n".join(lines) or "No ticket dates for you this week.", APP, at):
        return
    if saved:
        api("PATCH", f"/issues/{saved[0]['number']}", {"body": marker})
    else:
        api("POST", "/issues", {"title": "Weekly ticket summary", "body": marker, "labels": ["weekly-summary"]})

def has_upcoming_alert(dates, allreg):
    """True only when a fixture has at least one upcoming date to alert on."""
    return bool(dates or allreg)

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
        health("The checker found no matches on the club site.")
        sys.exit("No fixtures found. The club site may have changed or blocked the check. Check tickets yourself.")
    # Men's matches only: never read or alert on women's pages.
    paths = {p for p in paths if "women" not in p}
    print(f"Found {len(paths)} fixture pages")
    issues = {i["title"]: i for i in all_issues()}
    for title, old in issues.items():
        if "women" in title.lower() and old.get("state") == "open":
            api("PATCH", f"/issues/{old['number']}", {"state": "closed"})
    now, failed = dt.datetime.now(ZoneInfo("Europe/London")).replace(tzinfo=None), 0
    rules, seen = load_rules(), False
    conditions, profile = {}, load_profile()
    for slug in registered_slugs():
        rules[slug] = {**rules.get(slug, {}), "done": True}
    pages = fetch_pages(paths)
    for path in sorted(paths):
        if path not in pages:
            failed += 1
            continue
        try:
            raw = pages[path]
            page = text_of(raw)
            dates, allreg = sale_dates(page, now), all_members_registration(page)
        except Exception as e:
            print(f"Could not read {path}: {e}")
            failed += 1
            continue
        print(path, dates)
        sales = sale_conditions(raw, now)
        print(path, "conditions read for", len(sales), "times")
        slug = path.rsplit("/", 1)[1]
        rules[slug] = own_rule(rules.get(slug, {}), page_entry(page, sales), profile)
        never = never_for_me(sales)
        if never:
            rules[slug] = {**rules[slug], "skip": sorted(set(rules[slug].get("skip", [])) | never)}
        # Rounded to six hours so the file doesn't change on every run.
        utc = dt.datetime.now(dt.timezone.utc)
        conditions[path.rsplit("/", 1)[1]] = {**page_entry(page, sales), "read": f"{utc:%Y-%m-%d}T{utc.hour // 6 * 6:02d}:00Z"}
        # Ignore historical registration timestamps: only future dates keep an alert open.
        if allreg and dt.datetime.strptime(allreg, "%Y-%m-%d %H:%M") < now:
            allreg = ""
        seen = seen or bool(dates or allreg)
        title = "Ticket sale dates: " + name_of(path)
        old = issues.get(title)
        if not has_upcoming_alert(dates, allreg):
            # Empty pages mean this fixture has no upcoming ticket dates. Close the
            # old issue so it no longer appears as an active alert; a later date
            # will reopen the same issue when it is detected again.
            if old and old.get("state") == "open":
                api("PATCH", f"/issues/{old['number']}", {"state": "closed", "body": (old.get("body") or "") + "\n<!-- autoclosed -->"})
                print(f"Closed stale empty alert #{old['number']}")
            continue
        text = (old or {}).get("body") or ""
        listed = set(re.findall(r"^- (\d{4}-\d\d-\d\d \d\d:\d\d \w+)", text, re.M))
        marker = re.search(r"<!-- pushed: (.*?) -->", text)
        pushed = set(marker.group(1).split("|")) if marker else set()
        pending = [d for d in dates if d not in pushed]
        marker = re.search(r"<!-- reminded: (.*?) -->", text)
        reminded = set(marker.group(1).split("|")) if marker else set()
        rule = rules.get(path.rsplit("/", 1)[1], {})
        wanted = rule.get("status") != "no"
        skip = set(rule.get("skip", []))
        if rule.get("done"):
            skip |= {d[:16] for d in dates if d.endswith("register")}
        new = {d for d in dates if wanted and d[:16] not in skip and d not in reminded and remind(name_of(path), d, SITE + path, now)}
        reminded |= new
        marker = re.search(r"<!-- allreg: (.*?) -->", text)
        old_allreg = marker.group(1) if marker else ""
        allreg = allreg or old_allreg
        marker = re.search(r"<!-- allreg_listed: (.*?) -->", text)
        old_listed = marker.group(1) if marker else ""
        marker = re.search(r"<!-- allreg_open: (.*?) -->", text)
        old_open = marker.group(1) if marker else ""
        sent_listed, sent_open = old_listed, old_open
        if wanted:
            sent_listed, sent_open = members_alerts(name_of(path), allreg, SITE + path, old_listed, old_open, now)
        marker = re.search(r"<!-- daybefore: (.*?) -->", text)
        old_day = set(marker.group(1).split("|")) - {""} if marker else set()
        day = old_day | {d for d in dates if wanted and d[:16] not in skip and d not in old_day and timed_alert(
            name_of(path), d, dt.timedelta(hours=24), "Coming up at {when}. Check you're eligible and signed in.", SITE + path, now)}
        marker = re.search(r"<!-- closing: (.*?) -->", text)
        old_closing = marker.group(1) if marker else ""
        # The registration section leaves the page once it opens, so remember its closing time.
        marker = re.search(r"<!-- closes_at: (.*?) -->", text)
        old_closes_at = marker.group(1) if marker else ""
        closes_at = registration_closes(sales, page_entry(page, sales), profile) or (
            old_closes_at if old_closes_at > f"{now:%Y-%m-%d %H:%M}" else "")
        closing, closes = old_closing, "" if rule.get("done") else rule.get("closes") or closes_at
        if wanted and closes and closes != old_closing and timed_alert(
                name_of(path), closes, dt.timedelta(hours=3), "Registration closes {when}. Register now if you haven't.", SITE + path, now):
            closing = closes
        if (not pending and not new and listed == set(dates) and allreg == old_allreg
                and sent_listed == old_listed and sent_open == old_open
                and day == old_day and closing == old_closing and closes_at == old_closes_at and "<!-- autoclosed -->" not in text):
            continue
        names = {"register": "Registration", "sale": "Sale", "date": "Date (check type)"}
        summary = ", ".join(f"{names[d[17:]]} {d[:16]}" for d in pending if d[:16] not in skip)
        if summary and wanted and notify(name_of(path), summary + " (UK). Tap for the official page.", SITE + path):
            pushed |= set(pending)
        owner = os.environ["GITHUB_REPOSITORY_OWNER"]
        lines = "\n".join("- " + d for d in dates)
        body = f"@{owner} ticket dates listed (UK time):\n\n{lines}\n\nBuy tickets and check eligibility: {SITE}{path}\n\n<!-- pushed: {'|'.join(sorted(pushed & set(dates)))} -->\n<!-- reminded: {'|'.join(sorted(reminded & set(dates)))} -->\n<!-- allreg: {allreg} -->\n<!-- allreg_listed: {sent_listed} -->\n<!-- allreg_open: {sent_open} -->\n<!-- daybefore: {'|'.join(sorted(day & set(dates)))} -->\n<!-- closing: {closing} -->\n<!-- closes_at: {closes_at} -->"
        if old:
            api("PATCH", f"/issues/{old['number']}", {"body": body, "state": "open"})
            if set(dates) - listed:
                api("POST", f"/issues/{old['number']}/comments", {"body": f"@{owner} updated dates: {', '.join(dates)}\n\n{SITE}{path}"})
        else:
            api("POST", "/issues", {"title": title, "body": body, "labels": ["ticket-alert"]})
    weekly_summary(rules, now)
    if os.environ.get("CONDITIONS_FILE"):
        save_conditions(os.environ["CONDITIONS_FILE"], conditions, paths)
    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
        notify("RED TICKET PRO test", "Notifications are working. Tap to check that Mail opens.", "message://")
    health("Every match page failed to load." if failed == len(paths) else "" if seen else "The checker found no ticket dates on any page.")
    if failed == len(paths):
        sys.exit("Every fixture page failed to load.")

if __name__ == "__main__":
    main()
