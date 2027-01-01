import importlib.util, pathlib, re
spec = importlib.util.spec_from_file_location("c", pathlib.Path(__file__).with_name("check 3.py"))
c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
for slug in ["liverpool-v-crystal-palace-english-league-cup-20270113", "liverpool-v-crystal-palace-2026-27"]:
    page = c.get(c.SITE + "/tickets/match/" + slug)
    body = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", page)
    text = c.text_of(page)
    print("=== TEXT", slug, len(page), len(text))
    first = c.SALE.search(text)
    print(text[max(0, first.start() - 1500):][:9000] if first else text[:3000])
    m = c.SALE.search(body)
    print("=== HTML", slug)
    print(body[max(0, m.start() - 2500):m.start() + 3500] if m else "no date")
