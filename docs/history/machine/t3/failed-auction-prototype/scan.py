import json, sys, time, types
from decimal import Decimal as D
sys.path.insert(0, "/Users/vsalamand/Claude/openinterests/src")
from openinterests.research.paper.market import Market
from openinterests.specialists import range_reclaim as RR, replay
from openinterests.specialists.availability import decide
H, B, DAY = 3600, 14400, 86400
now = int(time.time())
inp = replay.read_inputs(Market(), now)
json.dump(inp, open(sys.argv[1], "w"))
c = {t: tuple(D(x) for x in (o, h, l, cl)) for t, o, h, l, cl, v in inp["closed"]}
vol = {t: D(v) for t, o, h, l, cl, v in inp["closed"]}
defs = {p.name: p.default for p in RR.PARAMS}
first, last = min(c), max(c)
out = []
T = first + 3*DAY; T -= T % B
while T <= last + H:
    v = decide(RR, T, c, vol, defs)
    out.append({"T": T, "status": v["status"], "why": v.get("why"), "side": v.get("side"), "facts": v.get("facts"), "plan": v.get("plan")})
    T += B
from collections import Counter
print(len(c), "candles", time.strftime("%Y-%m-%d", time.gmtime(first)), "->", time.strftime("%Y-%m-%d %H:%M", time.gmtime(last+H)))
print(Counter(o["why"] or "setup" for o in out))
json.dump(out, open(sys.argv[2], "w"))
