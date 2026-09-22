"""Public mainnet reads only: no key, no signature."""
import json, sys, urllib.request, time
from datetime import datetime, timezone
URL = "https://api.hyperliquid.xyz/info"
M = "0x2e50af7fca1a68c990c8292b3ef8155ec76c6ba7"
A = "0x7f1384103fef7e7717046b66ea899efa437ed941"
def info(body):
    r = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=20))
t = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
ch = info({"type": "clearinghouseState", "user": M})
sp = info({"type": "spotClearinghouseState", "user": M})
oo = info({"type": "openOrders", "user": M})
fr = info({"type": "frontendOpenOrders", "user": M})
fills = info({"type": "userFills", "user": M})
role_a = info({"type": "userRole", "user": A})
role_m = info({"type": "userRole", "user": M})
abst = info({"type": "userAbstraction", "user": M})
fees = info({"type": "userFees", "user": M})
meta, ctx = info({"type": "metaAndAssetCtxs"})
uni = meta["universe"]
btc = next(i for i, u in enumerate(uni) if u["name"] == "BTC")
out = {
 "read_at": t, "network": "mainnet", "endpoint": URL, "account": M, "agent": A,
 "account_value": ch["marginSummary"]["accountValue"], "withdrawable": ch["withdrawable"],
 "positions": ch["assetPositions"], "spot_balances": sp.get("balances"),
 "open_orders": len(oo), "frontend_open_orders": len(fr), "fills": len(fills),
 "user_role_agent": role_a, "user_role_master": role_m, "user_abstraction": abst,
 "taker_rate": fees.get("userCrossRate"), "maker_rate": fees.get("userAddRate"),
 "btc": {"szDecimals": uni[btc]["szDecimals"], "maxLeverage": uni[btc]["maxLeverage"],
         "markPx": ctx[btc]["markPx"], "marginMode": uni[btc].get("marginMode")},
}
# the smallest notional-10 order of every listed perp, at leverage 1
from decimal import Decimal, ROUND_CEILING
best = None
for i, u in enumerate(uni):
    if u.get("isDelisted"): continue
    px = Decimal(ctx[i]["markPx"]); pas = Decimal(1).scaleb(-u["szDecimals"])
    q = (Decimal(10) / px / pas).to_integral_value(rounding=ROUND_CEILING) * pas
    n = q * px
    if best is None or n < best[1]: best = (u["name"], n)
out["smallest_min_notional_any_perp"] = {"coin": best[0], "notional": str(best[1])}
print(json.dumps(out, indent=1, sort_keys=True))
