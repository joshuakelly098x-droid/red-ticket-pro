import re, refresh_fixtures
page = refresh_fixtures.get()
i = [m.start() for m in re.finditer(r"kickOffUtc", page)]
print("COUNT", len(i))
for k in i[1:3]:
    print("CHUNK", page[k-1500:k+3000].replace("\n", " "))
cards = [m.start() for m in re.finditer(r'fixtureCardSlotted_fixtureCardSlotted__details__', page)]
print("CARDS", len(cards))
if len(cards) > 1:
    print("CARD", page[cards[1]-1500:cards[1]+2500])
