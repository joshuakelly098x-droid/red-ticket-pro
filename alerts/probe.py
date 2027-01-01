import datetime as dt, check
for slug in ("nottingham-forest-v-liverpool-english-fa-cup-20270109", "manchester-united-v-liverpool-english-premier-league-20270124"):
    raw = check.get(check.SITE + "/tickets/match/" + slug)
    sales = check.sale_conditions(raw, dt.datetime(2027, 1, 1))
    for when, groups in sales.items():
        for g in groups:
            print(when, g["title"])
    entry = check.page_entry(check.text_of(raw), sales)
    for label, credits in (("blank", {}), ("zero", {"FA Cup away": "0", "League away": "0"})):
        print(slug[:10], label, check.own_rule({"status": "no"}, entry, {"type": "member", "credits": credits}).get("status"))
