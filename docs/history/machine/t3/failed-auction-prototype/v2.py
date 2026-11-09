import json, sys, time
from decimal import Decimal as D
H, DAY = 3600, 86400
inp = json.load(open(sys.argv[1])); v1 = json.load(open(sys.argv[2]))
c = {t: tuple(D(x) for x in (o, h, l, cl)) for t, o, h, l, cl, v in inp["closed"]}
vol = {t: D(v) for t, o, h, l, cl, v in inp["closed"]}
BIN = D(50)
def profile(day):
    """Estimated volume profile of a UTC day from its 24 1h candles: each
    candle's volume spread evenly over its [low, high] in $50 bins."""
    bins = {}
    for k in range(24):
        t = day + k*H
        o, h, l, cl = c[t]
        lo, hi = int(l // BIN), int(h // BIN)
        n = hi - lo + 1
        for b in range(lo, hi+1):
            bins[b] = bins.get(b, D(0)) + vol[t] / n
    poc = max(bins, key=lambda b: (bins[b], -b))
    total = sum(bins.values()); inside = bins[poc]; a = b = poc
    while inside < D("0.7") * total:
        up, dn = bins.get(b+1, D(0)), bins.get(a-1, D(0))
        if up >= dn: b += 1; inside += up
        else: a -= 1; inside += dn
    return {"poc": (poc + D("0.5")) * BIN, "val": a * BIN, "vah": (b + 1) * BIN}
res = []
for o in v1:
    if o["status"] != "setup": continue
    T = o["T"]; debut = T - 4*H; jour = debut - debut % DAY
    pr = profile(jour - DAY)
    side, p = o["side"], o["plan"]
    entry = D(o["facts"]["estimated_entry"]); stop = D(p["stop"])
    t2 = pr["poc"]
    ok_side = (t2 - entry) * side > 0
    r2 = (t2 - entry) * side / abs(entry - stop) if ok_side else D(0)
    res.append({"T": T, "utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime(T)), "side": side,
                "entry": str(entry), "stop": p["stop"], "t1": p["target"], "r1": o["facts"]["ratio"],
                "poc": str(pr["poc"]), "val": str(pr["val"]), "vah": str(pr["vah"]),
                "r2": str(r2.quantize(D("0.01"))), "v2": "card" if ok_side and r2 >= D("1.5") else "silent"})
for r in res: print(r["utc"], "side", r["side"], "entry", r["entry"], "stop", r["stop"], "t1", r["t1"], "r1", r["r1"], "| poc", r["poc"], "r2", r["r2"], r["v2"])
json.dump(res, open(sys.argv[3], "w"))
