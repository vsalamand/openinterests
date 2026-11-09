import json, sys, time, types
from decimal import Decimal as D
sys.path.insert(0, "/Users/vsalamand/Claude/openinterests/src")
from openinterests.specialists import range_reclaim as RR, replay
from openinterests.specialists.availability import decide
from openinterests.research.paper import engine
S = sys.argv[1]
exec(open(S + "/v2.py").read().split("res = []")[0].replace("inp = json.load(open(sys.argv[1])); v1 = json.load(open(sys.argv[2]))", f"inp = json.load(open('{S}/inputs.json'))"))
H, B, DAY = 3600, 14400, 86400
defs = {p.name: p.default for p in RR.PARAMS}

def v2_eval(candles, volumes, T, values):
    v = RR.evaluate(candles, volumes, T, values)
    if v["status"] != "setup": return v
    debut = T - 4*H; jour = debut - debut % DAY
    pr = profile(jour - DAY); side = v["side"]; p = dict(v["plan"])
    entry = D(v["facts"]["estimated_entry"]); stop = D(p["stop"]); cible = pr["poc"]
    r = (cible - entry) * side / abs(entry - stop)
    faits = {**v["facts"], "value_poc": str(cible), "ratio_value": str(r.quantize(D("0.01")))}
    if r < D(values["min_ratio"]):
        return {"status": "silent", "why": "value_too_close", "text": "yesterday's value is too close to pay the risk", "facts": faits}
    p["target"] = str(cible)
    bord = (cible + D(values["min_ratio"]) * stop) / (1 + D(values["min_ratio"])) / (1 + side * RR.ENTRY_SLIP)
    p["zone_low"], p["zone_high"] = (p["rule_exit_level"], str(bord)) if side == 1 else (str(bord), p["rule_exit_level"])
    return {"status": "setup", "side": side, "facts": faits, "plan": p}
V2 = types.SimpleNamespace(**{k: getattr(RR, k) for k in dir(RR) if not k.startswith("__")})
V2.evaluate = v2_eval
fund = {h: r for h, r in inp["funding"]}
b1 = replay.run_version(RR, defs, inp); b2 = replay.run_version(V2, defs, inp)
synth = {v: {k: b[k] for k in ("trades", "net_r", "worst_drawdown_r", "open")} for v, b in (("v1", b1), ("v2", b2))}
for v, b in (("v1", b1), ("v2", b2)):
    rs = [D(t["r"]) for t in b["list"] if t["r"]]
    synth[v]["wins"] = sum(1 for r in rs if r > 0)
synth["window"] = [min(c), max(c) + H]
print(json.dumps(synth))

def scene(T, name):
    debut = T - 4*H; jour = debut - debut % DAY; hier = jour - DAY
    vis = [[t, *map(str, c[t]), str(vol[t])] for t in range(hier, T, H) if t in c]
    fut = [[t, *map(str, c[t]), str(vol[t])] for t in range(T, T + 48*H, H) if t in c]
    y = [c[t] for t in range(hier, jour, H)]
    yh, yl = max(x[1] for x in y), min(x[2] for x in y)
    bl = [c[t] for t in range(debut, T, H)]
    b4 = {"o": str(bl[0][0]), "h": str(max(x[1] for x in bl)), "l": str(min(x[2] for x in bl)), "c": str(bl[-1][3])}
    pr = profile(hier)
    atr = RR.atr4(c, vol, T)
    out = {"name": name, "T": T, "utc": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(T)),
           "visible": vis, "future": fut, "yesterday": {"high": str(yh), "low": str(yl), "day": hier},
           "block": b4, "atr": str(atr.quantize(D("0.01"))) if atr else None,
           "value": {k: str(v) for k, v in pr.items()}}
    for tag, mod in (("v1", RR), ("v2", V2)):
        v = decide(mod, T, c, vol, defs)
        out[tag] = v
        if v["status"] == "setup":
            p = v["plan"]
            sim = engine.simulate(side=p["side"], start_ts=T, start_price=p["close_ref"], candles=c, opens={}, exit_decision_ts=None, funding=fund, fees=replay._declared_fees(T, T+49*H), horizon_ts=T+48*H, plan=p)
            out[tag + "_outcome"] = {k: sim.get(k) for k in ("status", "exit_kind", "exit_ts", "exit", "r", "net", "fill")}
    # earlier candles of the day, for the conditions trace
    avant = [c[t] for t in range(jour, debut, H) if t in c]
    out["day_before_block"] = {"max_high": str(max((x[1] for x in avant), default=D(0))), "min_low": str(min((x[2] for x in avant), default=D(0))),
                               "max_close": str(max((x[3] for x in avant), default=D(0))), "min_close": str(min((x[3] for x in avant), default=D(0))), "n": len(avant)}
    return out
sc = [scene(__import__("calendar").timegm(time.strptime(u, "%Y-%m-%d %H:%M")), n) for u, n in (("2026-09-18 04:00", "accepted"), ("2026-09-25 12:00", "failed"))]
for s in sc:
    print(s["utc"], s["name"], "v1", s["v1"]["status"], s["v1"].get("why"), "v2", s["v2"]["status"], s["v2"].get("why"), "yday", s["yesterday"], "block", s["block"], "value", s["value"], "atr", s["atr"])
    print("  facts v1", s["v1"].get("facts")); print("  plan v1", s["v1"].get("plan")); print("  outcome v1", s.get("v1_outcome"), "outcome v2", s.get("v2_outcome")); print("  before", s["day_before_block"])
json.dump({"scenes": sc, "replay": synth}, open(S + "/scenes.json", "w"), default=str)
