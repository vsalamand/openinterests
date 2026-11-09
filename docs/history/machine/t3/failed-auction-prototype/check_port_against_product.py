import json, sys
from playwright.sync_api import sync_playwright
S = sys.argv[1]
py = json.load(open(S + "/../proto/v2.json"))
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("file://" + S + "/check.html")
    for name, js in (("product day 4h", "PRODUCT"), ("product + value target", "{...PRODUCT, target:'poc'}"),
                     ("default day 1h", "DEF"), ("week 4h", "{...PRODUCT, ref:'week'}"), ("day value edges 1h", "{...DEF, ref:'dayValue'}")):
        r = pg.evaluate("(() => { const r = replay(" + js + "); const w = {}; for (const d of r.decisions.values()) { const k = d.why || 'setup'; w[k] = (w[k] || 0) + 1; } return {n: r.closed, net: r.net, wins: r.wins, Ts: r.trades.map(x => x.T), why: w}; })()")
        extra = ""
        if name == "product day 4h": extra = " same trades as Python: %s" % (r["Ts"] == [x["T"] for x in py])
        if name == "product + value target": extra = " same trades as Python: %s" % (r["Ts"] == [x["T"] for x in py if x["v2"] == "card"])
        print(name, r["n"], r["net"], r["wins"], extra, {k: v for k, v in r["why"].items() if k != "no_attempt"})
    b.close()
print("errors", errs)
