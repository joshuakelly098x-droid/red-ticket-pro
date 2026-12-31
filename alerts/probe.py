import json, re, check, refresh_fixtures
paths = set()
for p in check.LISTS:
    try: paths |= set(check.LINK.findall(check.get(check.SITE + p)))
    except Exception as e: print("list fail", p, e)
for path in sorted(paths):
    if "women" in path: continue
    try: t = check.text_of(check.get(check.SITE + path))
    except Exception as e: print("fail", path, e); continue
    print("PAGE", path, "|", t[:0])
    last = -999
    for m in re.finditer(r"(?i)egist|credit balance|credit of", t):
        if m.start() - last > 220:
            print("   >", t[max(0, m.start()-90):m.start()+200]); last = m.start()
try:
    page = refresh_fixtures.get()
    print("FIX len", len(page), "ld", page.count("ld+json"), "next", page.count("__NEXT_DATA__"), "apollo", page.count("__APOLLO"), "preload", page.count("__PRELOADED"))
    print("SCRIPTS", re.findall(r"<script[^>]{0,120}>", page)[:25])
    for k in ["Inter", "Crystal Palace", "kickoff", "kickOff", "Sunderland", "api"]:
        for m in list(re.finditer(k, page))[:3]:
            print("HIT", k, page[max(0, m.start()-150):m.start()+250].replace("\n", " "))
except Exception as e:
    print("fixtures fail", e)
