"""THE FACTS OF AN ORDER AND THEIR SELECTION (epic-pre-order-review, S1.3; technical design 2.0.0, §6: AT-1, AT-3, AT-5
to AT-8, AT-11, AT-19; PRD 4.3 « The selection »). Each fact is pure over a market map, so a fixture is a frozen market
(META-like, an entry near $662) and a ticket. A short's fixture is the long's world mirrored around the entry, so every
row is proved on its own side's words; the same world with the order's side flipped is the « mirrored side at the same
minute » that a market fact must stay silent on (USE-CASES criterion 1)."""
from __future__ import annotations

import copy
from decimal import Decimal as D

import pytest

from openinterests.execution import margin
from openinterests.market import horizon as hz
from openinterests.preorder import catalogue as cm
from openinterests.preorder import facts as fx
from openinterests.preorder import rules
from openinterests.preorder.select import select

H = 3_600_000
CLOSE = 1_797_242_400_000              # 2026-12-14 10:00 UTC
E = D("662")
#: S1 TO S3'S FACTS, PROVED ON THE VERSION THAT HOLDS EXACTLY THEM: v0004's delta (its thresholds, S5's rows) is proved in
#: `test_preorder_v0004.py` and S5's own files (sessions, d11, book)
CAT = cm.load("v0003")
READ = {"state": "read", "age_s": 0, "why": None}


def state(long="No 4h trend", short="No 4h trend", adx="15", stretch="0.2", name="No trend", di=None) -> dict:
    """A state as the map keeps it: the close `stretch` ATR (of 2) from its EMA 20 at 100; `di`, its +DI and −DI (map
    version 8)."""
    return {"name": name, "adx": adx, "long": long, "short": short, "close": str(100 + D(stretch) * 2), "ema20": "100",
            "atr": "2", "stretch_atr": stretch, "di": di, "why": None}


def flows(perps=None, spot=None) -> dict:
    """The facts pass's flows of a quiet market (each CVD share 0.5 %, $5M of volume a window), with `perps` and `spot`
    shares by window over it."""
    ws = ("1h", "4h", "24h")
    row = {"cvd_perps_pct": {w: "0.5" for w in ws}, "cvd_perps_volume": {w: "5000000" for w in ws},
           "spot_cvd_pct": {w: "0.5" for w in ws}, "volume_spot": {w: "5000000" for w in ws},
           "spot_cvd_volume": {w: "5000000" for w in ws}, "spot_cvd_source": {w: "Binance spot" for w in ws}}
    row["cvd_perps_pct"].update(perps or {})
    row["spot_cvd_pct"].update(spot or {})
    return row


def flowing(perps=None, spot=None) -> dict:
    return {"t_ms": CLOSE, "perps": True, "spot": True, "row": flows(perps, spot)}


def moving(**by) -> dict:
    """The map's moves, quiet but on the windows given (`{"1h": (pct, usd, volume_x)}`)."""
    out = {w: {"pct": "0.1", "usd": "0.66", "volume_x": "1.0"} for w in ("1h", "4h", "24h")}
    out.update({w.replace("w", ""): {"pct": p, "usd": u, "volume_x": v} for w, (p, u, v) in by.items()})
    return out


def oi(**by) -> dict:
    """The open interest, steady but on the windows given (`{"4h": (change %, dollars)}`)."""
    out = {"source": "Hyperliquid", "t_ms": CLOSE, "change": {w: "0.5" for w in ("1h", "4h", "24h")},
           "usd": {w: "100000" for w in ("1h", "4h", "24h")}}
    for w, (c, u) in by.items():
        out["change"][w.replace("w", "")], out["usd"][w.replace("w", "")] = c, u
    return out


def quiet_session(start_s: int) -> dict:
    """A profile session in its first unit (`current` None), its previous session's value area far under the price."""
    return {"start_s": start_s, "unit_s": 3_600, "fine_s": 300, "step": 0.5, "current": None,
            "previous": {"volume": {"val": 500.0, "vah": 510.0, "poc": 505.0, "heavy": [], "thin": []}, "tpo": None},
            "naked_poc": None}


def world(**over) -> dict:
    """A quiet market: nothing fires on an order with a wide stop and no level near."""
    m = {"v": 1, "coin": "ETH", "close_ms": CLOSE, "built_ms": CLOSE,
         "atr": {"1h": "2", "4h": "4", "1d": "8.6", "1w": "20"}, "atr1h_median_30d": "2", "volatility_x_90d": "1.0",
         "day": {"open_ms": CLOSE // 86_400_000 * 86_400_000, "range": "4"},
         "levels": [], "pivots": {"1h": [], "4h": []}, "averages": [], "events": [],
         "state": {"4h": state(), "1d": state("No 1D trend", "No 1D trend")},
         "btc_state": {"4h": state(), "1d": state("No 1D trend", "No 1D trend")},
         "funding_in_force": {"rate": "0.0000125", "hour_ms": CLOSE},
         #: S2 (design 2.1.0): quiet flows — no clear CVD side, the OI steady, usual volume, a calm premium
         "moves": {w: {"pct": "0.1", "usd": "0.66", "volume_x": "1.0"} for w in ("1h", "4h", "24h")},
         "flow": {"t_ms": CLOSE, "perps": True, "spot": True, "row": flows()},
         "perps_market": True, "spot_market": True,
         "oi": {"source": "Hyperliquid", "t_ms": CLOSE, "change": {w: "0.5" for w in ("1h", "4h", "24h")},
                "usd": {w: "100000" for w in ("1h", "4h", "24h")}},
         "funding_mean_24h": "0.0000125",
         "premium": {"now": "0.0001", "p90": "0.0004", "p10": "-0.0002", "hours": 168},
         #: S5 (map version 4, D11): the last 24 closed candles of each unit, flat — no new extreme
         "flow_hours": {"t_ms": CLOSE, **{u: [{"t": CLOSE - (24 - i) * step, "h": "650", "l": "640", "delta": "1"}
                                              for i in range(24)] for u, step in (("1h", 3_600_000),
                                                                                  ("4h", 14_400_000))}},
         #: S6 (map version 6, v0005): the day's and the week's profiles in their first unit (I6 and T6 not applicable),
         #: their previous sessions far under the price (no node ahead)
         "profiles": {"day": quiet_session(CLOSE // 86_400_000 * 86_400_000 // 1000),
                      "week": quiet_session((CLOSE // 1000 - 345_600) // 604_800 * 604_800 + 345_600)},
         #: S8 (map version 8): no RSI divergence on any unit
         "momentum": {"1h": None, "4h": None, "1d": None},
         "inputs": {n: dict(READ) for n in ("Candles", "4h candles", "Daily candles", "Funding", "Levels", "BTC",
                                            "Flows", "Open interest", "Premium", "Flow hours", "Profile")}}
    m.update(over)
    if "extremes_72h" not in over:
        #: THE 72 HOURS' CANDLES REACH NO FURTHER THAN THEIR 1H PIVOTS, unless a fixture says otherwise
        ps = m["pivots"]["1h"]
        highs = [D(p["price"]) for p in ps if p["side"] == "high"]
        lows = [D(p["price"]) for p in ps if p["side"] == "low"]
        m["extremes_72h"] = {"high": str(max(highs, default=E + 100)), "low": str(min(lows, default=E - 100))}
    return m


def level(name, price, swept=False, reclaimed=False) -> dict:
    return {"name": name, "price": str(price), "swept": swept, "reclaimed": reclaimed}


def ticket(**over) -> dict:
    o = {"coin": "ETH", "side": "long", "type": "limit", "entry": "662", "stop": "650", "target": None, "size": "1",
         "leverage": 3, "max_leverage": 25}
    o.update(over)
    return o


def account(**over) -> dict:
    a = {"entries_today": 0, "trades_opened_today": 0, "closed_today_net": D(0), "position": None,
         "record": {"trades": [], "profiles": {"costs": [], "pays": []}}, "limits": {},
         "inputs": {"Fills": dict(READ), "History": dict(READ), "Positions": dict(READ)}}
    a.update(over)
    return a


def priced(order: dict) -> dict:
    """The ticket's « Liq. price », as its caller gives it (`margin.liquidation`, AD-71)."""
    if order.get("leverage") is None or "liquidation" in order:
        return order
    liq = margin.liquidation(D(order["entry"]), order["leverage"], order["max_leverage"], short=order["side"] == "short")
    return dict(order, liquidation=str(liq))


def evaluate(order, m, acc, h, cat) -> list:
    return fx.evaluate(priced(order), m, acc, h, cat)


def run(order, m=None, acc=None) -> dict:
    """Every fact by id."""
    m = world() if m is None else m
    h = hz.read(order.get("target"), order["entry"], m["atr"]["1d"], order.get("style"))
    return {f["id"]: f for f in evaluate(order, m, account() if acc is None else acc, h, CAT)}


# -- the mirror: a short's world is the long's turned over the entry ---------------------------------------------------

SWAP = {"PDH": "PDL", "PDL": "PDH", "PWH": "PWL", "PWL": "PWH", "PMH": "PML", "PML": "PMH"}


def _px(p):
    return str(2 * E - D(str(p)))


def mirror_world(m: dict) -> dict:
    m = copy.deepcopy(m)
    m["levels"] = [dict(x, name=SWAP[x["name"]], price=_px(x["price"])) for x in m["levels"]]
    m["pivots"] = {u: [dict(p, side="low" if p["side"] == "high" else "high", price=_px(p["price"])) for p in ps]
                   for u, ps in m["pivots"].items()}
    m["averages"] = [dict(a, price=_px(a["price"])) for a in m["averages"]]
    if m.get("extremes_72h"):
        m["extremes_72h"] = {"high": _px(m["extremes_72h"]["low"]), "low": _px(m["extremes_72h"]["high"])}
    m["events"] = [dict(e, level=SWAP[e["level"]], price=_px(e["price"])) for e in m["events"]]
    for key in ("state", "btc_state"):
        for st in (m.get(key) or {}).values():
            st["long"], st["short"] = st["short"], st["long"]
            st["stretch_atr"] = str(-D(st["stretch_atr"]))
            st["close"] = str(2 * D(st["ema20"]) - D(st["close"]))
    if m.get("funding_in_force"):
        m["funding_in_force"]["rate"] = str(-D(m["funding_in_force"]["rate"]))
    #: S2: the moves and the CVD shares turn over, the funding's mean and the premium too; the open interest has no side
    for mv in (m.get("moves") or {}).values():
        mv["pct"], mv["usd"] = str(-D(mv["pct"])), str(-D(mv["usd"]))
    for metric in ("cvd_perps_pct", "spot_cvd_pct"):
        for w, x in ((m.get("flow") or {}).get("row") or {}).get(metric, {}).items():
            m["flow"]["row"][metric][w] = str(-D(x))
    if m.get("funding_mean_24h") is not None:
        m["funding_mean_24h"] = str(-D(m["funding_mean_24h"]))
    if m.get("premium"):
        p = m["premium"]
        p["now"], p["p90"], p["p10"] = str(-D(p["now"])), str(-D(p["p10"])), str(-D(p["p90"]))
    return m


def mirror_order(o: dict) -> dict:
    o = dict(o, side="short" if o["side"] == "long" else "long")
    for k in ("stop", "target"):
        if o.get(k) is not None:
            o[k] = _px(o[k])
    return o


# -- one fixture per row of the packaged version (v0002, S1 and S2): (order, world, account) on the long side -----------

ID_TARGET = "668"             # under one ATR 14 1D (8.6) from the entry: an intraday reading
SW_TARGET = "690"             # 28, past one ATR 14 1D: a swing reading
QUIET_TARGET = "679"          # 17: a swing reading, under a week's move (T5 silent)


def _liq_stop(o: dict, gap: D) -> str:
    """A stop `gap` in front of the order's own liquidation, on its side."""
    liq = margin.liquidation(D(o["entry"]), o["leverage"], o["max_leverage"], short=o["side"] == "short")
    return str(liq + gap if o["side"] == "long" else liq - gap)


FIXTURES = {
    ("I1", "intraday"): (ticket(stop="661", target=ID_TARGET), world(), None),
    ("I1", "swing"): (ticket(stop="661"), world(), None),
    ("I2", "intraday"): (ticket(stop="657", target=ID_TARGET), world(levels=[level("PDL", "656.6")]), None),
    ("I2", "swing"): (ticket(stop="642"), world(levels=[level("PWL", "641.3")]), None),
    ("I3", "intraday"): (ticket(stop="656", target=ID_TARGET), world(levels=[level("PDL", "656.6")]), None),
    ("I3", "swing"): (ticket(stop="641"), world(levels=[level("PWL", "641.3")]), None),
    ("T1", "intraday"): (ticket(target=ID_TARGET), world(levels=[level("PDH", "664")]), None),
    ("T1", "swing"): (ticket(target=SW_TARGET), world(levels=[level("PWH", "670")]), None),
    ("T2", "intraday"): (ticket(target=ID_TARGET),
                         world(pivots={"1h": [{"side": "high", "price": "664.5", "open_ms": CLOSE - 10 * H,
                                               "equal_with": None}], "4h": []}), None),
    ("T2", "swing"): (ticket(target=SW_TARGET), world(averages=[{"name": "EMA 50 · 1D", "price": "671"}]), None),
    ("T5", "intraday"): (ticket(target=ID_TARGET), world(), None),
    ("T5", "swing"): (ticket(target=SW_TARGET), world(), None),
    ("NO-TARGET", "intraday"): (ticket(style="intraday"), world(), None),
    ("NO-TARGET", "swing"): (ticket(), world(), None),
    ("I7", "intraday"): (ticket(stop="659", target=ID_TARGET), world(atr={"1h": "3", "4h": "4", "1d": "8.6",
                                                                          "1w": "20"}), None),
    ("I7", "swing"): (ticket(stop="655"), world(volatility_x_90d="1.6"), None),
    ("G12", "swing"): (ticket(stop="659.5"), world(volatility_x_90d="0.6", atr1h_median_30d="3"), None),
    ("D7", "intraday"): (ticket(target=ID_TARGET),
                         world(state={"4h": state("Against 4h trend", "With 4h trend", adx="25"),
                                      "1d": state("No 1D trend", "No 1D trend")}), None),
    ("D7", "swing"): (ticket(), world(state={"4h": state(), "1d": state("Against 1D trend", "With 1D trend",
                                                                        adx="25")}), None),
    ("G10", "intraday"): (ticket(target=ID_TARGET),
                          world(btc_state={"4h": state("Against 4h trend", "With 4h trend", adx="30"),
                                           "1d": state("No 1D trend", "No 1D trend")}), None),
    ("G10", "swing"): (ticket(), world(btc_state={"4h": state(), "1d": state("Against 1D breakout", "1D breakout",
                                                                             adx="27")}), None),
    ("G5", "intraday"): (ticket(target=ID_TARGET), world(state={"4h": state(stretch="2.3"),
                                                                 "1d": state("No 1D trend", "No 1D trend")}), None),
    ("G5", "swing"): (ticket(), world(state={"4h": state(), "1d": state("No 1D trend", "No 1D trend",
                                                                        stretch="2.1")}), None),
    ("D3", "intraday"): (ticket(style="intraday"), world(levels=[level("PDH", "663.5")]), None),
    ("D3", "swing"): (ticket(), world(levels=[level("PWH", "665")]), None),
    ("G6", "intraday"): (ticket(style="intraday"),
                         world(events=[{"kind": "break_hold", "level": "PDL", "price": "663", "close_ms": CLOSE - H}]),
                         None),
    ("G6", "swing"): (ticket(), world(events=[{"kind": "break_hold", "level": "PWL", "price": "664",
                                               "close_ms": CLOSE - 10 * H}]), None),
    ("Y1", "intraday"): (ticket(stop="655", target=ID_TARGET), world(),
                         account(entries_today=3, closed_today_net=D("-6.62"))),
    ("Y1", "swing"): (ticket(stop="655"), world(), account(entries_today=1, closed_today_net=D("2.50"))),
    ("G1", "swing"): (ticket(target="667.16"), world(), None),
    ("UR-1", "intraday"): (ticket(stop=None, target=ID_TARGET), world(),
                           account(record={"trades": [{"stop": "without a stop", "net": "-50.00"},
                                                      {"stop": "without a stop", "net": "-34.00"},
                                                      {"stop": "stop known", "net": "20.00"}]})),
    ("UR-1", "swing"): (ticket(stop=None), world(), None),
    ("UR-3", "intraday"): (ticket(target=ID_TARGET), world(),
                           account(position={"side": "long", "size": D(1), "entry": D(670), "unrealized": D(-8)},
                                   record={"trades": [], "profiles": {"costs": [
                                       {"key": [["added", "Added to losers"]], "n": 5, "dollars": "-61.00"}],
                                       "pays": []}})),
    ("UR-3", "swing"): (ticket(), world(), account(position={"side": "long", "size": D(1), "entry": D(670),
                                                             "unrealized": D(-8)})),
    ("UR-4", "intraday"): (ticket(target=ID_TARGET), world(),
                           account(trades_opened_today=5, limits={"trades_per_day": 5})),
    ("UR-4", "swing"): (ticket(), world(), account(trades_opened_today=5, limits={"trades_per_day": 5})),
    # -- S2 (design 2.1.0): the catalogue's examples, figure for figure ------------------------------------------------
    ("D1", "intraday"): (ticket(target=ID_TARGET), world(flow=flowing({"1h": "-3.1"}), oi=oi(w4h=("2.5", "1900000"))),
                         None),
    ("D1", "swing"): (ticket(), world(flow=flowing({"4h": "-2.4"}), oi=oi(w24h=("3.0", "4200000"))), None),
    ("D4", "intraday"): (ticket(target=ID_TARGET), world(flow=flowing({"1h": "-3.1"})), None),
    ("D4", "swing"): (ticket(), world(flow=flowing({"24h": "-2.4"})), None),
    ("D8", "intraday"): (ticket(target=ID_TARGET), world(flow=flowing({"1h": "-2.5"}, {"1h": "-2.5"})), None),
    ("D8", "swing"): (ticket(), world(flow=flowing({"4h": "-2.5"}, {"4h": "-2.5"})), None),
    ("D9", "intraday"): (ticket(target=ID_TARGET), world(moves=moving(w1h=("-0.5", "-3.6", "2.3"))), None),
    ("D9", "swing"): (ticket(), world(moves=moving(w24h=("-2.0", "-13.76", "2.1"))), None),
    ("G3", "intraday"): (ticket(target=ID_TARGET), world(moves=moving(w1h=("0.5", "3.3", "1.0")),
                                                         flow=flowing({"1h": "2.5"}, {"1h": "-2.5"})), None),
    ("G3", "swing"): (ticket(), world(moves=moving(w4h=("1.2", "7.9", "1.0")),
                                      flow=flowing({"4h": "2.5"}, {"4h": "-2.5"})), None),
    ("G4", "intraday"): (ticket(target=ID_TARGET), world(oi=oi(w4h=("2.5", "4200000")),
                                                         funding_in_force={"rate": "0.00005", "hour_ms": CLOSE}), None),
    ("G4", "swing"): (ticket(), world(oi=oi(w24h=("4.0", "9800000")), funding_mean_24h="0.00005"), None),
    ("D2", "intraday"): (ticket(stop="661", target=ID_TARGET),
                         world(funding_in_force={"rate": "0.00012", "hour_ms": CLOSE}), None),
    ("D2", "swing"): (ticket(stop="655"), world(funding_in_force={"rate": "0.000132", "hour_ms": CLOSE}), None),
    ("D6", "intraday"): (ticket(target=ID_TARGET),
                         world(premium={"now": "0.0012", "p90": "0.0010", "p10": "-0.0010", "hours": 168}), None),
    ("D6", "swing"): (ticket(), world(premium={"now": "0.0012", "p90": "0.0010", "p10": "-0.0010", "hours": 168}), None),
    ("G2", "intraday"): (ticket(target=ID_TARGET), world(moves=moving(w1h=("0.5", "3.3", "1.0")),
                                                         oi=oi(w1h=("-2.5", "-2100000")), flow=flowing({"1h": "2.5"})),
                         None),
    ("G2", "swing"): (ticket(), world(moves=moving(w24h=("2.0", "13.0", "1.0")), oi=oi(w24h=("-3.0", "-6400000")),
                                      flow=flowing({"24h": "2.5"})), None),
}
WEEK = 7 * 86_400_000


def profile_record(coin="ETH", *, n=20, others=20, r_in="-1", r_out="0.5", r_trades=None, dollars="-259.38",
                   within_from=0) -> dict:
    """AN ACCOUNT'S RECORD WITH ONE WHAT COSTS PROFILE on `coin` (any side: the mirror's order matches it too): its `n`
    trades at `r_in` R, the account's `others` at `r_out`; alternately before and within the last 8 weeks."""
    trades = [{"k": f"p{i}", "r": r_in, "closed_ms": CLOSE - (10 * WEEK if i % 2 else WEEK), "stop": "stop known"}
              for i in range(n)]
    trades += [{"k": f"o{i}", "r": r_out, "closed_ms": CLOSE - (10 * WEEK if i % 2 else WEEK), "stop": "stop known"}
               for i in range(others)]
    p = {"key": [["market", coin]], "name": coin, "n": n, "dollars": dollars, "r": str(D(r_in) * n),
         "r_trades": n if r_trades is None else r_trades, "trades": [f"p{i}" for i in range(n)]}
    return {"trades": trades, "profiles": {"costs": [p], "pays": []}}


FIXTURES[("PROFILE", "intraday")] = (ticket(target=ID_TARGET), world(), account(record=profile_record(), now_ms=CLOSE))
FIXTURES[("PROFILE", "swing")] = (ticket(), world(), account(record=profile_record(), now_ms=CLOSE))
#: THE ORDER'S OWN FACTS, the stop's liquidation read per side (`margin.liquidation` is not symmetric)
LIQ = {("G11", "intraday"): (ID_TARGET, "0.6", "0.0000125"), ("G11", "swing"): (None, "0.6", "0.0000125"),
       ("UR-2", "intraday"): (ID_TARGET, "1", "0.0001"), ("UR-2", "swing"): (None, "1", "0.00003")}
#: THE FACTS READ FROM THE MARKET ON THE ORDER'S SIDE: silent when only the side flips (USE-CASES criterion 1)
MARKET = ("I2", "I3", "T1", "T2", "D7", "G10", "G5", "D3", "G6", "D1", "D4", "D8", "D9", "G3", "G4", "D2", "D6", "G2")


def fixture(fid: str, h: str, side: str):
    if (fid, h) in LIQ:
        target, gap, rate = LIQ[(fid, h)]
        o = ticket(side=side, leverage=20, target=None if target is None else (target if side == "long"
                                                                              else _px(target)))
        o["stop"] = _liq_stop(o, D(gap))
        m = world(funding_in_force={"rate": rate if side == "long" else str(-D(rate)), "hour_ms": CLOSE})
        return o, m, None
    o, m, acc = FIXTURES[(fid, h)]
    if side == "short":
        o, m = mirror_order(o), mirror_world(m)
        if acc is not None and acc.get("position"):
            acc = dict(acc, position=dict(acc["position"], side="short", entry=2 * E - acc["position"]["entry"]))
    return o, m, acc


ROWS = [(r["id"], h) for r in CAT.rows if r["family"] != "Checks" for h in r["horizons"]]


def test_every_row_of_the_packaged_version_has_its_fixture():
    assert sorted(ROWS) == sorted(set(FIXTURES) | set(LIQ))
    #: EVERY FACT IS v0003'S, S5'S, S6'S, S7'S OR S8'S, EACH IN THE SERVED VERSION (v0006); NONE BUILT AHEAD (AD-62); I4
    #: IN NONE (design 2.8.0: epic-positioning's bins not served); S8'S G14 AND C1 PROVED BELOW (AT-65)
    from scripts import catalogue_build as cb
    ids = {r["id"] for r in CAT.rows if r["family"] != "Checks"}
    served = {r["id"] for r in cm.load().rows if r["family"] != "Checks"}
    new = set(cb.S5) | set(cb.S6) | set(cb.S7) | set(cb.S8)
    assert set(fx.FACTS) == ids | new == served and fx.AHEAD == () and "I4" not in fx.FACTS


# -- AT-3: each row long and short, per horizon, mirrored silent --------------------------------------------------------

@pytest.mark.parametrize("fid,h", ROWS)
@pytest.mark.parametrize("side", ["long", "short"])
def test_at3_each_row_fires_on_its_fixture_with_its_words(fid, h, side):
    o, m, acc = fixture(fid, h, side)
    got = run(o, m, acc)
    f = got[fid]
    assert (f["horizon"], f["applicable"], f["read"], f["fired"]) == (h if fid != "G1" else hz.INTRADAY, True, True,
                                                                        True), f
    row = CAT.row(fid, h)
    left, right = CAT.words(row, side, f["figures"], left_kind=f["left_kind"])
    assert left
    #: EVERY SLOT OF THE ROW FILLED (a rule without a past apart, PO-REQ-29: its own test)
    assert set(row["example"][side]) <= set(f["figures"]) or fid in ("UR-1", "UR-3"), (f["figures"], row["example"])


@pytest.mark.parametrize("fid,h", [r for r in ROWS if r[0] in MARKET])
def test_at3_a_market_fact_is_silent_on_the_mirrored_side_at_the_same_minute(fid, h):
    o, m, acc = fixture(fid, h, "long")
    got = run(mirror_order(o), m, acc)
    assert got[fid]["applicable"] and not got[fid]["fired"], got[fid]


def test_at3_the_words_are_the_catalogue_s_filled_with_the_order_s_figures():
    got = run(*fixture("I2", "intraday", "long")[:2])
    assert CAT.words(CAT.row("I2", "intraday"), "long", got["I2"]["figures"]) == ("Stop likely hit",
                                                                                  "Yesterday's low at $656.60")
    got = run(*fixture("I2", "intraday", "short")[:2])
    assert CAT.words(CAT.row("I2", "intraday"), "short", got["I2"]["figures"]) == ("Stop likely hit",
                                                                                   "Yesterday's high at $667.40")
    o, m, acc = fixture("Y1", "intraday", "long")
    y1 = run(o, m, acc)["Y1"]
    #: −$6.62 closed today, then this order's worst fill: $7 to the stop and the taker on both legs
    worst = D(7) + D("0.00045") * (D(662) + D(655))
    assert CAT.words(CAT.row("Y1", "intraday"), "long", y1["figures"]) == (
        "4th order today", fx.money_text(D("-6.62") - worst) + " today if stopped")
    assert CAT.words(CAT.row("UR-1", "intraday"), "long", run(*fixture("UR-1", "intraday", "long"))["UR-1"]["figures"]) \
        == ("No stop", "−$84 on 2 trades")
    assert CAT.words(CAT.row("UR-3", "intraday"), "long", run(*fixture("UR-3", "intraday", "long"))["UR-3"]["figures"]) \
        == ("Adding to a loser", "−$61 on 5 adds")
    t2 = run(*fixture("T2", "swing", "long")[:2])["T2"]
    #: v0003 (PRD 4.5): the average named by its days, the proof the price alone
    assert CAT.words(CAT.row("T2", "swing"), "long", t2["figures"], left_kind=t2["left_kind"]) == (
        "50-day average before target", "$671.00")
    assert cm.load("v0002").words(cm.load("v0002").row("T2", "swing"), "long", t2["figures"],
                                  left_kind=t2["left_kind"]) == ("Average before target", "$671.00, 32% along")
    t2 = run(*fixture("T2", "intraday", "long")[:2])["T2"]
    assert CAT.words(CAT.row("T2", "intraday"), "long", t2["figures"], left_kind=t2["left_kind"]) == (
        "High before target", "$664.50")
    #: PROFILE: the profile's name, its proof in R when every trade of it has *stop known*, else What costs' dollars
    o, m, acc = fixture("PROFILE", "swing", "long")
    p = run(o, m, acc)["PROFILE"]
    assert CAT.words(CAT.row("PROFILE", "swing"), "long", p["figures"], right_kind=p["right_kind"]) == (
        "ETH", "−20.0R on 20 trades")
    p = run(o, m, dict(acc, record=profile_record(r_trades=19)))["PROFILE"]
    assert CAT.words(CAT.row("PROFILE", "swing"), "long", p["figures"], right_kind=p["right_kind"]) == (
        "ETH", "−$259.38 on 20 trades")


def test_a_rule_without_a_past_fires_with_its_left_words_and_no_proof():
    """PO-REQ-29: no trade without a stop in the history: « No stop » alone."""
    f = run(*fixture("UR-1", "swing", "long"))["UR-1"]
    assert f["fired"] and CAT.words(CAT.row("UR-1", "swing"), "long", f["figures"]) == ("No stop", "")


def test_the_history_not_read_still_fires_ur1_without_its_proof_and_names_history():
    """PO-REQ-67."""
    acc = account(record=None, inputs={"Fills": dict(READ), "History": {"state": "not_read"},
                                        "Positions": dict(READ)})
    f = run(ticket(stop=None), world(), acc)["UR-1"]
    assert f["fired"] and f["figures"] == {} and f["unread"] == ["History"]


# -- AT-5: G1's market proof ---------------------------------------------------------------------------------------------

def test_at5_g1_on_a_swing_profile_says_the_target_in_a_day_s_move():
    t = str(E + D("0.6") * D("8.6"))
    f = run(ticket(target=t))["G1"]
    assert f["fired"] and CAT.words(CAT.row("G1", "swing"), "long", f["figures"], right_kind=f["right_kind"]) == (
        "Target too close", "0.6× a day's move")
    assert hz.read(t, E, "8.6", hz.INTRADAY) == (hz.INTRADAY, hz.TARGET_NEAR)
    f = run(ticket(target=t, style=hz.INTRADAY))["G1"]
    assert not f["applicable"] and not f["fired"]
    #: A TARGET ONE DAY AWAY OR MORE: no G1
    assert not run(ticket(target=SW_TARGET))["G1"]["fired"]


# -- AT-6: D7 on the daily trend, ADX 25 a qualifier ---------------------------------------------------------------------

@pytest.mark.parametrize("adx,side,fires", [("25", "long", True), ("24", "long", False), ("25", "short", False),
                                            ("24.96", "long", True)])
def test_at6_d7_against_a_strong_daily_downtrend(adx, side, fires):
    down = world(state={"4h": state(), "1d": state("Against 1D trend", "With 1D trend", adx=adx, name="Downtrend")})
    o = ticket() if side == "long" else mirror_order(ticket())
    f = run(o, down)["D7"]
    assert f["horizon"] == hz.SWING and f["fired"] is fires
    assert f["values"]["name"] == ("Against 1D trend" if side == "long" else "With 1D trend")


# -- AT-7: no stop, no stop facts ----------------------------------------------------------------------------------------

def test_at7_without_a_stop_nothing_reading_a_stop_runs_and_ur1_fires():
    m = world(levels=[level("PDL", "656.6")], volatility_x_90d="1.6",
              inputs={**world()["inputs"], "Candles": {"state": "not_read"}})
    got = run(ticket(stop=None), m)
    for fid in ("I1", "I2", "I3", "G11", "G12", "I7", "UR-2"):
        assert not got[fid]["applicable"] and not got[fid]["fired"] and got[fid]["unread"] == [], fid
    assert got["UR-1"]["fired"]
    rows = select(list(got.values()), CAT, side="long")["rows"]
    assert [r["id"] for r in rows][0] == "UR-1"


# -- AT-8: I2's bands, spent levels, one level once ----------------------------------------------------------------------

@pytest.mark.parametrize("stop,colour", [("657.0", "red"), ("657.8", "amber")])
def test_at8_i2_red_within_a_quarter_hour_s_move_of_its_pool_amber_beyond(stop, colour):
    f = run(ticket(stop=stop, target=ID_TARGET), world(levels=[level("PDL", "656.6")]))["I2"]
    assert f["fired"] and f["colour"] == colour


def test_at8_a_level_swept_or_reclaimed_is_no_pool():
    o = ticket(stop="657", target=ID_TARGET)
    assert not run(o, world(levels=[level("PDL", "656.6", swept=True, reclaimed=True)]))["I2"]["fired"]
    assert not run(o, world(levels=[level("PDL", "656.6", swept=True)]))["I2"]["fired"]
    #: ITS SWEEP NOT JUDGED: not read, never silent
    f = run(o, world(levels=[level("PDL", "656.6", swept=None)]))["I2"]
    assert not f["read"] and f["unread"] == ["Candles"]


def test_at8_a_level_fired_by_a_target_fact_is_not_repeated_by_d3():
    got = run(ticket(target=ID_TARGET), world(levels=[level("PDH", "663.5")]))
    assert got["T1"]["fired"] and got["T1"]["levels"] == ["PDH"]
    assert not got["D3"]["fired"]
    #: WITHOUT A TARGET, THE SAME HIGH IS D3'S
    got = run(ticket(style="intraday"), world(levels=[level("PDH", "663.5")]))
    assert got["D3"]["fired"] and got["D3"]["levels"] == ["PDH"]


def test_equal_lows_are_one_pool_at_the_lower_low_named_by_their_count():
    ps = [{"side": "low", "price": "656.6", "open_ms": CLOSE - 20 * H, "equal_with": CLOSE - 9 * H},
          {"side": "low", "price": "656.75", "open_ms": CLOSE - 9 * H, "equal_with": CLOSE - 20 * H}]
    f = run(ticket(stop="657", target=ID_TARGET), world(pivots={"1h": ps, "4h": []}))["I2"]
    assert f["fired"] and f["figures"] == {"level": "2 lows", "price": "$656.60"}


# -- AT-19: UR-2 and G11 on the order's own liquidation -------------------------------------------------------------------

def test_at19_funding_moving_the_liquidation_past_the_stop():
    o = ticket(leverage=20)
    liq = margin.liquidation(E, 20, 25)
    o["stop"] = str(liq + D("1"))
    #: 0.00003 an hour on $662: $0.48 in 24 h, $1.43 in 72 h — past the stop only over the swing's 72 h
    m = world(funding_in_force={"rate": "0.00003", "hour_ms": CLOSE})
    swing = run(o, m)["UR-2"]
    assert swing["horizon"] == hz.SWING and swing["fired"] and swing["colour"] == "red"
    intraday = run(dict(o, target=ID_TARGET), m)["UR-2"]
    assert intraday["horizon"] == hz.INTRADAY and not intraday["fired"]
    #: 0.0001 AN HOUR: $1.59 in 24 h, past the stop within the intraday's day
    assert run(dict(o, target=ID_TARGET), world(funding_in_force={"rate": "0.0001", "hour_ms": CLOSE}))["UR-2"]["fired"]
    #: PAID TO THE LONG: it never moves the liquidation toward the stop
    assert not run(o, world(funding_in_force={"rate": "-0.001", "hour_ms": CLOSE}))["UR-2"]["fired"]


def test_at19_a_liquidation_before_the_stop_fires_neither_and_leaves_the_refusal():
    o = ticket(leverage=20)
    o["stop"] = str(margin.liquidation(E, 20, 25) - D("1"))
    got = run(o, world(funding_in_force={"rate": "0.001", "hour_ms": CLOSE}))
    assert not got["UR-2"]["fired"] and not got["G11"]["fired"]
    assert got["UR-2"]["values"]["refused"] is True and got["G11"]["values"]["refused"] is True


def test_without_the_ticket_s_liquidation_neither_applies():
    o = dict(ticket(), liquidation=None)
    got = run(o)
    assert not got["G11"]["applicable"] and not got["UR-2"]["applicable"]


def test_g11_within_half_an_hour_s_move_beyond_the_stop():
    o = ticket(leverage=20)
    liq = margin.liquidation(E, 20, 25)
    assert run(dict(o, stop=str(liq + D("0.9"))))["G11"]["fired"]
    assert not run(dict(o, stop=str(liq + D("1.1"))))["G11"]["fired"]


# -- AT-11: one R ---------------------------------------------------------------------------------------------------------

def test_at11_the_order_s_one_r_is_size_times_entry_to_stop():
    assert fx.one_r(ticket(size="3", stop="655")) == D(21)
    assert fx.one_r(ticket(stop=None)) is None
    worst = fx.worst_fill(ticket(type="market", size="2", stop="655"))
    bound = E * D("1.01")
    assert worst["usd"] == 2 * (bound - 655) + D("0.00045") * 2 * (bound + 655)
    assert worst["r"] == worst["usd"] / D(14)


# -- the selection (PRD « The selection »; AT-1) -------------------------------------------------------------------------

def test_at1_three_rows_one_per_family_reds_on_top_in_the_families_order():
    """I2 (red), D7, D3, Y1 and UR-3 fire: I2, then D7 and D3 in the families' order; Y1 and UR-3 dropped at « three »."""
    m = world(levels=[level("PDL", "654.7"), level("PWH", "665")],
              state={"4h": state(), "1d": state("Against 1D trend", "With 1D trend", adx="26")})
    acc = account(entries_today=1, position={"side": "long", "size": D(1), "entry": D(670), "unrealized": D(-5)})
    facts = evaluate(ticket(stop="655"), m, acc, (hz.SWING, hz.DEFAULT), CAT)
    fired = {f["id"] for f in facts if f["fired"]}
    assert {"I2", "D7", "D3", "Y1", "UR-3"} <= fired
    got = select(facts, CAT, side="long")
    assert [r["id"] for r in got["rows"]] == ["I2", "D7", "D3"]
    assert [r["colour"] for r in got["rows"]] == ["red", "amber", "amber"]
    assert {"id": "Y1", "step": "three"} in got["dropped"] and {"id": "UR-3", "step": "three"} in got["dropped"]
    assert got["rows"][0]["left"] == "Stop likely hit"
    assert len(got["rows"]) <= 3


def test_a_red_always_shows_even_after_the_families_order():
    """UR-2 (Rules, red) beats three ambers of earlier families and is drawn first."""
    o = ticket(leverage=20)
    o["stop"] = str(margin.liquidation(E, 20, 25) + D("1"))
    m = world(levels=[level("PWH", "665")], volatility_x_90d="1.6", funding_in_force={"rate": "0.0001", "hour_ms": CLOSE},
              state={"4h": state(), "1d": state("Against 1D trend", "With 1D trend", adx="26")})
    got = select(evaluate(o, m, account(), (hz.SWING, hz.DEFAULT), CAT), CAT, side="long")
    assert got["rows"][0]["id"] == "UR-2" and got["rows"][0]["colour"] == "red"
    assert len(got["rows"]) == 3


def test_one_row_per_family_the_first_by_rank():
    """I1 and I2 fire (Stop): I2, red, takes the family's row; amber, the earlier row I1 does."""
    def stop_family(pool):
        return select(evaluate(ticket(stop="660.5", target=ID_TARGET), world(levels=[level("PDL", pool)]),
                                  account(), (hz.INTRADAY, hz.TARGET_NEAR), CAT), CAT, side="long")
    got = stop_family("660.2")
    assert got["rows"][0]["id"] == "I2" and got["dropped"] == [{"id": "I1", "step": "family"}]
    got = stop_family("659.5")
    assert got["rows"][0]["id"] == "I1" and got["dropped"] == [{"id": "I2", "step": "family"}]


def test_nothing_flagged_only_with_a_target_every_series_read_and_no_flag():
    o = ticket(target=QUIET_TARGET)
    got = select(evaluate(o, world(), account(), hz.read(QUIET_TARGET, E, "8.6", None), CAT), CAT, side="long")
    assert got["rows"] == [{"id": "NOTHING", "left": "✓ Nothing flagged", "right": "", "colour": "white"}]
    #: NO TARGET: « No target | Path not checked », never the tick
    got = select(evaluate(ticket(), world(), account(), (hz.SWING, hz.DEFAULT), CAT), CAT, side="long")
    assert got["rows"] == [{"id": "NO-TARGET", "left": "No target", "right": "Path not checked", "colour": "white"}]
    #: A SERIES NOT READ: « Not read | Candles », never the tick
    m = world(inputs={**world()["inputs"], "Candles": {"state": "not_read"}})
    got = select(evaluate(o, m, account(), hz.read(QUIET_TARGET, E, "8.6", None), CAT), CAT, side="long")
    assert got["rows"][0]["id"] == "NOT-READ" and got["rows"][0]["left"] == "Not read"
    assert "Candles" in got["rows"][0]["right"]


def test_a_fact_not_applicable_is_never_named_nor_withholds_the_tick():
    """G10 on BTC, a stock perp's BTC: not applicable, the tick shows."""
    o = ticket(coin="BTC", target=QUIET_TARGET)
    m = world(coin="BTC", btc_state=None, inputs={k: v for k, v in world()["inputs"].items() if k != "BTC"})
    facts = evaluate(o, m, account(), hz.read(QUIET_TARGET, E, "8.6", None), CAT)
    assert not {f["id"]: f for f in facts}["G10"]["applicable"]
    assert select(facts, CAT, side="long")["rows"][0]["id"] == "NOTHING"


def test_checking_alone_while_nothing_is_computed():
    assert select(None, CAT) == {"rows": [{"id": "CHECKING", "left": "Checking…", "right": "", "colour": "white"}],
                                 "dropped": []}


def test_a_trace_row_is_recorded_never_shown():
    facts = evaluate(ticket(target=ID_TARGET), world(), account(), (hz.INTRADAY, hz.TARGET_NEAR), CAT)
    t5 = {f["id"]: f for f in facts}["T5"]
    assert t5["fired"] and t5["colour"] == "trace"
    assert "T5" not in [r["id"] for r in select(facts, CAT, side="long")["rows"]]


def _synthetic(fid, family, order, colour="amber") -> dict:
    return {"id": fid, "family": family, "horizons": ["intraday", "swing"], "colour": colour, "trace_only": False,
            "order": order, "left": {"long": fid, "short": fid}, "right": {"long": "", "short": ""},
            "example": {"long": {}, "short": {}}, "text": {"long": {"left": fid, "right": ""},
                                                            "short": {"left": fid, "right": ""}}}


def _fired(fid) -> dict:
    return {"id": fid, "horizon": "swing", "applicable": True, "read": True, "fired": True, "colour": "amber",
            "figures": {}, "values": {}, "unit": "", "levels": [], "unread": [], "left_kind": None, "right_kind": None}


def test_combined_over_simple_and_a_repeat_dropped_with_their_steps():
    """Steps 2 and 3 on the PRD's rules (G4 over D2, D2 a repeat of the ticket's Funding row): D2 alone fired shows no
    row and no tick; with G4, D2 is dropped as combined."""
    doc = dict(CAT.doc, rows=list(CAT.doc["rows"]) + [_synthetic("D2", "Positioning", 90),
                                                     _synthetic("G4", "Positioning", 89)])
    cat = cm.Catalogue(doc)
    base = evaluate(ticket(target=QUIET_TARGET), world(), account(), (hz.SWING, hz.TARGET_FAR), CAT)
    got = select(base + [_fired("D2")], cat, side="long")
    assert got == {"rows": [], "dropped": [{"id": "D2", "step": "repeat"}]}
    got = select(base + [_fired("D2"), _fired("G4")], cat, side="long")
    assert [r["id"] for r in got["rows"]] == ["G4"] and got["dropped"] == [{"id": "D2", "step": "combined"}]


def _decided_catalogue(decided: dict) -> "cm.Catalogue":
    doc = copy.deepcopy(cm.load().doc)
    cm.split_decided(doc, decided)
    cm.apply_decided(doc, decided)
    return cm.Catalogue(doc)


def _as_served(cat, *ids) -> list:
    """Each fact fired on swing in the colour `cat` serves it (`facts.evaluate` takes the row's)."""
    return [dict(_fired(fid), colour=cat.row(fid, "swing")["colour"]) for fid in ids]


@pytest.mark.parametrize("combined, simple, start", [("D8", "D4", "shown"), ("D1", "D10", "shown"),
                                                     ("G4", "D2", "shown"), ("D1", "D4", "trace")])
def test_an_answer_on_a_combined_fact_changes_only_its_own_line(combined, simple, start):
    """GUARANTEE 7 of the week's question (adversarial review of #1792 c7225082): his answer on a unit changes that
    unit's line and no other. A combined fact that fired covers its simple facts whatever its own state, trace or
    shown: hiding D8 never brings D4 back, showing D1 never hides D10 it did not already hide."""
    lines = {}
    for state in ("shown", "trace"):
        cat = _decided_catalogue({f"{simple}@swing": {"state": start}, f"{combined}@swing": {"state": state}})
        got = select(_as_served(cat, combined, simple), cat, side="long")
        lines[state] = {r["id"] for r in got["rows"]} - cm.STATUS_IDS
        assert simple not in lines[state] and (start == "trace" or {"id": simple, "step": "combined"} in got["dropped"])
    assert lines["shown"] - lines["trace"] == {combined} and lines["trace"] == set()


def test_the_rank_takes_the_effect_before_the_catalogue_s_row():
    """From S3 the loop's effects rank the ambers: the costlier family takes the last slot, drawn in its family's
    place."""
    m = world(levels=[level("PWH", "665")], state={"4h": state(), "1d": state("Against 1D trend", "With 1D trend",
                                                                                adx="26")})
    acc = account(entries_today=1, position={"side": "long", "size": D(1), "entry": D(670), "unrealized": D(-5)},
                  trades_opened_today=6, limits={"trades_per_day": 5})
    facts = evaluate(ticket(stop="661"), m, acc, (hz.SWING, hz.DEFAULT), CAT)
    plain = [r["id"] for r in select(facts, CAT, side="long")["rows"]]
    assert plain == ["I1", "D7", "D3"]
    ranked = [r["id"] for r in select(facts, CAT, {"UR-4": -1}, side="long")["rows"]]
    assert ranked == ["I1", "D7", "UR-4"]


# -- the record's values: Decimals as text, every fact computed ----------------------------------------------------------

def test_every_fact_of_the_version_is_computed_fired_or_not_and_holds_text_values():
    facts = evaluate(ticket(stop="655", target=SW_TARGET), world(), account(), (hz.SWING, hz.TARGET_FAR), CAT)
    assert [f["id"] for f in facts] == [i for i in CAT.ids if i in fx.FACTS]
    import json
    json.dumps(facts)
    assert all(set(f) >= {"id", "applicable", "read", "fired", "colour", "figures", "values", "unit", "levels"}
               for f in facts)


def test_the_facts_and_the_selection_read_no_clock_file_nor_network_and_send_nothing():
    """Isolation (S1.3), by DIRECT imports: the facts, the selection and the rules name no reader of the venue, no file,
    no clock, nothing of the orders, the execution or the account's keys module; the catalogue reads its own packaged
    file; the account's inputs read kept files only, their account named once by `history.folder`. Modules loaded in
    turn (`market.chart` for its price format) are called for pure formulas only: the next test proves it at run time."""
    import ast
    from pathlib import Path
    src = Path(fx.__file__).parent
    reads = ("socket", "urllib", "requests", "http", "subprocess", "openinterests.market.hl_info",
             "openinterests.market.candles", "openinterests.market.kept_candles", "openinterests.orders",
             "openinterests.execution", "openinterests.app.wallet", "openinterests.app.web_decide",
             "openinterests.account.files", "openinterests.account.agent")
    pure = ("time", "datetime", "os", "io", "pathlib", "json")
    for name, extra in (("facts.py", pure), ("select.py", pure), ("rules.py", pure), ("catalogue.py", ("time", "socket")),
                        ("account.py", ("time",))):
        text = (src / name).read_text(encoding="utf-8")
        names = set()
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Import):
                names |= {a.name for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                names |= {node.module or ""} | {f"{node.module}.{a.name}" for a in node.names}
        for banned in reads + extra:
            assert not any(n == banned or n.startswith(banned + ".") for n in names), (name, banned)
        if name in ("facts.py", "select.py", "rules.py"):
            assert "open(" not in text, name


def test_the_facts_open_no_file_and_read_no_clock_when_they_run(monkeypatch):
    """At run time, every fact and the selection on a busy order: no file opened, no clock read (the network is sealed
    for every test, `conftest`)."""
    import builtins
    import io
    import pathlib
    import time

    def refused(*_a, **_k):
        raise AssertionError("a file or the clock read by the facts")
    o = priced(ticket(stop=None, target=ID_TARGET))
    acc = account(entries_today=2, closed_today_net=None, record={"trades": [{"stop": "without a stop", "net": "-5"}]})
    monkeypatch.setattr(builtins, "open", refused)
    monkeypatch.setattr(io, "open", refused)
    for name in ("read_text", "read_bytes", "open", "exists", "is_file", "stat"):
        monkeypatch.setattr(pathlib.Path, name, refused)
    for name in ("time", "time_ns", "monotonic", "localtime", "gmtime"):
        monkeypatch.setattr(time, name, refused)
    #: `datetime.now` cannot be patched on the C type: the direct-import scan above bans `datetime` from the facts
    facts = fx.evaluate(o, world(levels=[level("PDH", "664")]), acc, (hz.INTRADAY, hz.TARGET_NEAR), CAT)
    select(facts, CAT, side="long")


def test_the_named_constants_equal_their_sources():
    from openinterests.account import insights
    from openinterests.orders import fees, manual
    assert fx.MARKET_CAP == D(str(manual.MARKET_CAP)) and fx.TAKER == D(str(fees.BASE_TAKER))
    assert fx.WITHOUT_STOP == insights.WITHOUT_STOP


def test_stale_1h_candles_take_i1_out_as_i2_and_i3():
    """AT-17's case on the Stop family: the map's 1h series two closes old, its ATR still there."""
    m = world(inputs={**world()["inputs"], "Candles": {"state": "not_read"}})
    got = run(ticket(stop="661", target=ID_TARGET), m)
    for fid in ("I1", "I2", "I3"):
        assert not got[fid]["read"] and not got[fid]["fired"] and "Candles" in got[fid]["unread"], fid


def test_ur4_with_the_positions_not_given_is_not_read_never_flat():
    acc = account(trades_opened_today=5, limits={"trades_per_day": 5},
                  inputs={"Fills": dict(READ), "History": dict(READ), "Positions": {"state": "not_read"}})
    f = run(ticket(), world(), acc)["UR-4"]
    assert not f["read"] and not f["fired"] and f["unread"] == ["Positions"]


def test_a_silent_y1_names_no_series_not_read():
    acc = account(entries_today=0, closed_today_net=None)
    f = run(ticket(), world(), acc)["Y1"]
    assert not f["fired"] and f["unread"] == []


def test_g5_judges_the_stretch_unrounded_as_the_state_does():
    """Close 104.9992, EMA 20 at 100, ATR 2.5: 1.99968 ATR, quantized 2.000 in the map; not stretched (review)."""
    st = dict(state(), close="104.9992", ema20="100", atr="2.5", stretch_atr="2.000", adx="15")
    m = world(state={"4h": state(), "1d": st})
    assert not run(ticket(), m)["G5"]["fired"]
    assert run(ticket(), world(state={"4h": state(), "1d": dict(st, close="105")}))["G5"]["fired"]


def test_i7_intraday_judges_the_multiple_as_shown():
    """2.92 against a usual 2.00: 1.46, shown 1.5 as the Volatility tile writes it: wide."""
    m = world(atr={"1h": "2.92", "4h": "4", "1d": "8.6", "1w": "20"}, atr1h_median_30d="2")
    f = run(ticket(stop="660", target=ID_TARGET), m)["I7"]
    assert f["fired"] and f["figures"] == {"x": "1.5"}
    assert fx.ratio_text(D("1.65")) == "1.6" and fx.ratio_text(D("1.75")) == "1.8"


# -- real pools and major obstacles (catalogue « Pools and obstacles »; Mary, FIRE-RATES.md, 2026-12-18) -----------------

def _pivot(side, price, hours_ago, equal_with=None) -> dict:
    return {"side": side, "price": str(price), "open_ms": CLOSE - hours_ago * H, "equal_with": equal_with}


def test_a_single_1h_pivot_is_a_pool_only_as_the_3_day_extreme_named_so():
    o = ticket(stop="657", target=ID_TARGET)
    alone = run(o, world(pivots={"1h": [_pivot("low", "656.6", 20)], "4h": []}))["I2"]
    assert alone["fired"] and alone["figures"] == {"level": "3-day low", "price": "$656.60"}
    #: A LOWER LOW IN THE 72 HOURS: the higher one is no reservoir
    lower = world(pivots={"1h": [_pivot("low", "656.6", 20), _pivot("low", "650", 50)], "4h": []})
    assert not run(o, lower)["I2"]["fired"]
    #: THE WINDOW'S LOW IN ITS FIRST CANDLES, NO PIVOT THERE: the pivot is not the 3-day low (review of 71b1a348)
    edge = world(pivots={"1h": [_pivot("low", "656.6", 20)], "4h": []}, extremes_72h={"high": "700", "low": "640"})
    assert not run(o, edge)["I2"]["fired"]
    #: TWO EQUAL LOWS STAY A POOL, wherever the extreme lies
    pair = world(pivots={"1h": [_pivot("low", "656.6", 20, CLOSE - 9 * H), _pivot("low", "656.7", 9, CLOSE - 20 * H),
                                _pivot("low", "650", 50)], "4h": []})
    assert run(o, pair)["I2"]["figures"] == {"level": "2 lows", "price": "$656.60"}


def test_a_single_4h_pivot_is_never_a_pool_equal_4h_lows_are():
    o = ticket(stop="642")
    single = world(pivots={"1h": [], "4h": [_pivot("low", "641.3", 40)]})
    assert not run(o, single)["I2"]["fired"]
    pair = world(pivots={"1h": [], "4h": [_pivot("low", "641.3", 40, CLOSE - 16 * H),
                                          _pivot("low", "641.4", 16, CLOSE - 40 * H)]})
    f = run(o, pair)["I2"]
    assert f["horizon"] == hz.SWING and f["fired"] and f["figures"] == {"level": "2 lows", "price": "$641.30"}


def test_t2_skips_an_obstacle_in_d3_s_zone_which_d3_then_says():
    got = run(ticket(target=ID_TARGET), world(pivots={"1h": [_pivot("high", "663", 10)], "4h": []}))
    assert not got["T2"]["fired"] and got["D3"]["fired"] and got["D3"]["figures"]["level"] == "3-day high"


def test_t2_swing_reads_the_week_s_structure_never_the_day_s_pivots():
    o = ticket(target=SW_TARGET)
    day = world(pivots={"1h": [_pivot("high", "675", 10)], "4h": []})
    assert not run(o, day)["T2"]["fired"]
    week = world(pivots={"1h": [], "4h": [_pivot("high", "675", 40, CLOSE - 16 * H),
                                          _pivot("high", "675.2", 16, CLOSE - 40 * H)]})
    f = run(o, week)["T2"]
    assert f["fired"] and CAT.words(CAT.row("T2", "swing"), "long", f["figures"], left_kind=f["left_kind"]) == (
        "High before target", "$675.20")
    #: AN AVERAGE IN D3'S ZONE (1 ATR 4h = 4 from the entry) IS NOT T2'S
    near = world(averages=[{"name": "VWAP 7D", "price": "665"}])
    assert not run(o, near)["T2"]["fired"]


# -- the novelty step (PRD 4.4 « The selection », step 4; PO-REQ-111) -----------------------------------------------------

def _said(review: dict, side: str = "long") -> list:
    """The flag rows of a sent order's settled review, as S1.4 keeps them."""
    return [dict(r, side=side) for r in review["rows"] if r["colour"] in ("red", "amber")]


def _rows(order, m, acc=None, horizon=None, said=None) -> dict:
    h = horizon or hz.read(order.get("target"), order["entry"], m["atr"]["1d"], order.get("style"))
    return select(evaluate(order, m, acc or account(), h, CAT), CAT, side=order["side"], said=said)


DOWN_1D = world(state={"4h": state(), "1d": state("Against 1D trend", "With 1D trend", adx="26")})


def test_an_amber_already_said_today_on_this_market_side_and_level_is_dropped():
    first = _rows(ticket(target=QUIET_TARGET), DOWN_1D)
    assert [r["id"] for r in first["rows"]] == ["D7"] and first["rows"][0]["levels"] == []
    #: THE SAME ORDER SENT AGAIN: all dropped as already said, no row and no tick
    again = _rows(ticket(target=QUIET_TARGET), DOWN_1D, said=_said(first))
    assert again == {"rows": [], "dropped": [{"id": "D7", "step": "already said"}]}
    #: SAID FOR THE OTHER SIDE, NOT THIS ONE: shown
    assert [r["id"] for r in _rows(ticket(target=QUIET_TARGET), DOWN_1D, said=_said(first, "short"))["rows"]] == ["D7"]


def test_the_other_horizon_s_row_of_the_same_fact_is_news():
    """D7 intraday said « Strong 4h downtrend » in the morning; the swing order's « Strong daily downtrend » is not."""
    both = world(state={"4h": state("Against 4h trend", "With 4h trend", adx="26"),
                        "1d": state("Against 1D trend", "With 1D trend", adx="26")})
    morning = _rows(ticket(target=ID_TARGET, style=hz.INTRADAY), both)
    assert "D7" in [r["id"] for r in morning["rows"]]
    later = _rows(ticket(target=QUIET_TARGET), both, said=_said(morning))
    assert "D7" in [r["id"] for r in later["rows"]]


def test_a_drifted_figure_is_still_already_said():
    """PO-REQ-111 keys on the market, side and level, never the words: I1 said « 0.5× an hour's move », the same fact at
    0.1× is already said (a live figure drifts between two sends; review of db3bb20f)."""
    morning = _rows(ticket(stop="661", target=QUIET_TARGET), world())
    assert morning["rows"][0]["right"] == "0.5× an hour's move"
    assert _rows(ticket(stop="661", target=QUIET_TARGET), world(), said=_said(morning))["rows"] == []
    tighter = _rows(ticket(stop="661.8", target=QUIET_TARGET), world(), said=_said(morning))
    assert tighter["rows"] == [] and {"id": "I1", "step": "already said"} in tighter["dropped"]


def test_a_level_already_said_drops_its_row_another_level_shows():
    o = ticket(stop="657.8", target=ID_TARGET)
    pdl = world(levels=[level("PDL", "656.6")])
    first = _rows(o, pdl)
    assert first["rows"][0]["id"] == "I2" and first["rows"][0]["colour"] == "amber"
    assert first["rows"][0]["levels"] == ["PDL"]
    got = _rows(o, pdl, said=_said(first))
    assert {"id": "I2", "step": "already said"} in got["dropped"] and "I2" not in [r["id"] for r in got["rows"]]
    #: ANOTHER LEVEL, THE 3-DAY LOW, IS NEWS
    low = world(levels=[], pivots={"1h": [_pivot("low", "656.6", 20)], "4h": []})
    other = _rows(o, low, said=_said(first))
    assert other["rows"][0]["id"] == "I2" and other["rows"][0]["levels"] != ["PDL"]


def test_reds_your_day_and_rules_always_show():
    o = ticket(stop="657", target=ID_TARGET, style=hz.INTRADAY)
    acc = account(entries_today=2, trades_opened_today=6, limits={"trades_per_day": 5})
    m = world(levels=[level("PDL", "656.6")])
    first = _rows(o, m, acc)
    assert [r["id"] for r in first["rows"]] == ["I2", "Y1", "UR-4"] and first["rows"][0]["colour"] == "red"
    assert [r["id"] for r in _rows(o, m, acc, said=_said(first))["rows"]] == ["I2", "Y1", "UR-4"]


def test_the_review_s_thresholds_are_its_own_or_the_tiles():
    from openinterests.market import readings
    assert (rules.PIVOT_STRENGTH, rules.PIVOT_BACK, rules.EQUAL_ATR_1H, rules.STRONG_ADX, rules.I2_ZONE_ATR_1H,
            rules.I2_RED_ATR_1H, rules.G11_ATR_1H) == (2, 72, D("0.1"), D(25), D(1), D("0.25"), D("0.5"))
    assert (rules.NO_TREND_ADX, rules.STRETCH, rules.WIDE, rules.CALM) == (
        readings.TREND_ADX, D(str(readings.STRETCH_ATR)), D(readings.EXPANDING), D(readings.COMPRESSED))
    assert rules.T2_SWING_AVERAGES == ("EMA 50 · 1D", "SMA 200 · 1D", "VWAP 7D", "VWAP 30D")
    #: S2: the spot floor is the tile's; D2's day in R and D6's tenth and floor are the review's own (CATALOGUE.md §2)
    assert rules.SPOT_FLOOR == readings.spot_floor()
    assert (rules.D2_DAY_R, rules.D6_TENTH, rules.D6_MIN_PCT) == (D("0.1"), D("0.9"), D("0.03"))


# -- S2: flows and positioning (design 2.1.0, AD-72 to AD-75) -------------------------------------------------------------

S2_ROWS = [(fid, h) for fid, h in ROWS if fid in ("D1", "D4", "D8", "D9", "G3", "G4", "D2", "D6", "G2")]


@pytest.mark.parametrize("fid,h", S2_ROWS)
@pytest.mark.parametrize("side", ["long", "short"])
def test_s2_each_row_says_the_catalogue_s_example_on_its_fixture(fid, h, side):
    """The table's example figures are the fixture's, so each row's words come out word for word, long and short."""
    o, m, acc = fixture(fid, h, side)
    f = run(o, m, acc)[fid]
    row = CAT.row(fid, h)
    assert CAT.words(row, side, f["figures"]) == (row["text"][side]["left"], row["text"][side]["right"]), f


def test_s2_the_catalogue_s_two_s2_selection_rules():
    """PO-REQ-75 and PO-REQ-72: G4 shows over D2; D2 alone is a repeat of the ticket's Funding row, no row and no
    tick; D4 is recorded only."""
    o = ticket(target=QUIET_TARGET)
    h = hz.read(QUIET_TARGET, E, "8.6", None)
    #: 0.01 %/h PAID BY LONGS: 24 × 0.0001 × 662 ÷ 12 = 0.13 R a day at the stop
    hot = world(funding_in_force={"rate": "0.0001", "hour_ms": CLOSE})
    facts = {f["id"]: f for f in evaluate(o, hot, account(), h, CAT)}
    assert facts["D2"]["fired"] and not facts["G4"]["fired"]
    assert select(list(facts.values()), CAT, side="long") == {"rows": [], "dropped": [{"id": "D2", "step": "repeat"}]}
    crowded = dict(hot, oi=oi(w24h=("4.0", "9800000")))
    got = select(evaluate(o, crowded, account(), h, CAT), CAT, side="long")
    assert [r["id"] for r in got["rows"]] == ["G4"] and {"id": "D2", "step": "combined"} in got["dropped"]
    traced = evaluate(ticket(target=QUIET_TARGET), world(flow=flowing({"24h": "-2.4"})), account(), h, CAT)
    assert {f["id"]: f for f in traced}["D4"]["fired"]
    assert select(traced, CAT, side="long")["rows"][0]["id"] == "NOTHING"


def test_s2_d8_shows_only_when_perps_sell_too():
    """Mary, round 28 (UC5): spot selling alone is recorded in D8's values, not fired."""
    alone = run(ticket(), world(flow=flowing(None, {"4h": "-2.5"})))["D8"]
    assert not alone["fired"] and alone["read"] and alone["values"]["spot_side"] == -1


def test_s2_a_condition_already_false_decides_a_fact_read_the_unknown_one_names_its_series():
    """AD-75: the flows not read, D1 with the OI steady is decided, read; with the OI rising it hangs on the flows."""
    unread = dict(world()["inputs"], Flows={"state": "not_read"})
    steady = run(ticket(), world(inputs=unread))["D1"]
    assert steady["read"] and not steady["fired"] and steady["unread"] == []
    rising = run(ticket(), world(inputs=unread, oi=oi(w24h=("3.0", "4200000"))))["D1"]
    assert not rising["read"] and rising["unread"] == ["Flows"]
    got = select(evaluate(ticket(target=QUIET_TARGET), world(inputs=unread, oi=oi(w24h=("3.0", "4200000"))), account(),
                          hz.read(QUIET_TARGET, E, "8.6", None), CAT), CAT, side="long")
    assert got["rows"][0]["id"] == "NOT-READ" and "Flows" in got["rows"][0]["right"]


def test_s2_a_stock_perp_s_spot_facts_and_an_unlisted_market_s_flows_are_not_applicable():
    """PO-REQ-68: no spot market (a stock perp), D8 and G3 are not run and never named; no Binance contract, every
    perps flow fact too; the tick shows."""
    o, h = ticket(coin="xyz:MSTR", target=QUIET_TARGET), hz.read(QUIET_TARGET, E, "8.6", None)
    stock = world(coin="xyz:MSTR", spot_market=False)
    facts = {f["id"]: f for f in evaluate(o, stock, account(), h, CAT)}
    assert not facts["D8"]["applicable"] and not facts["G3"]["applicable"] and facts["D1"]["applicable"]
    unlisted = world(coin="xyz:MSTR", spot_market=False, perps_market=False, flow=None,
                     inputs=dict(world()["inputs"], Flows={"state": "not_read"}))
    facts = evaluate(o, unlisted, account(), h, CAT)
    assert not any(f["applicable"] for f in facts if f["id"] in ("D1", "D4", "D8", "G3", "G2"))
    assert select(facts, CAT, side="long")["rows"][0]["id"] == "NOTHING"


def test_s2_a_flow_under_its_volume_floor_stays_silent_read():
    """PO-REQ-38: each flow fact only above its volume floor, the tile's « Perps volume too thin to read »."""
    thin = flowing({"1h": "-3.1"})
    thin["row"]["cvd_perps_volume"]["1h"] = "900000"
    f = run(ticket(target=ID_TARGET), world(flow=thin, oi=oi(w4h=("2.5", "1900000"))))["D1"]
    assert f["read"] and not f["fired"] and f["values"]["perps_side"] == 0


def test_s2_shares_and_moves_are_judged_as_the_tiles_show_them():
    """AT-12's rule on S2: a perps share of −1.96 % is shown −2.0 % and the tile says « Perps selling »; an OI change of
    1.96 % shown 2.0 % is « OI rising »."""
    f = run(ticket(target=ID_TARGET), world(flow=flowing({"1h": "-1.96"}), oi=oi(w4h=("1.96", "1000000"))))["D1"]
    assert f["fired"] and f["figures"] == {"usd": "+$1.0M"}
    f = run(ticket(target=ID_TARGET), world(flow=flowing({"1h": "-1.94"}), oi=oi(w4h=("2.5", "1000000"))))["D1"]
    assert not f["fired"]


def test_s2_g4_fires_on_the_24h_mean_and_names_the_funding_when_neither_rate_is_read():
    m = world(oi=oi(w24h=("4.0", "9800000")), funding_mean_24h="0.00005")
    assert run(ticket(), m)["G4"]["fired"]
    unread = dict(m, funding_mean_24h=None, inputs=dict(m["inputs"], Funding={"state": "not_read"}))
    g4 = run(ticket(), unread)["G4"]
    assert not g4["read"] and g4["unread"] == ["Funding"]


def test_s2_d2_and_d6_need_their_inputs_d2_a_stop():
    assert not run(ticket(stop=None))["D2"]["applicable"]
    m = world(premium=None, inputs=dict(world()["inputs"], Premium={"state": "not_read"}))
    assert run(ticket(), m)["D6"]["unread"] == ["Premium"]
    #: UNDER 0.03 %, A TOP TENTH IS NO PREMIUM PAID UP (Mary, round 28)
    low = world(premium={"now": "0.0002", "p90": "0.0001", "p10": "-0.0001", "hours": 168})
    assert not run(ticket(), low)["D6"]["fired"]
    #: FEWER THAN NINE IN TEN OF THE 7 DAYS (a new market): under the floor, decided read; over it, not read
    young = {"now": "0.0001", "p90": None, "p10": None, "hours": 40}
    d6 = run(ticket(), world(premium=young))["D6"]
    assert d6["read"] and not d6["fired"] and d6["unread"] == []
    d6 = run(ticket(), world(premium=dict(young, now="0.0012")))["D6"]
    assert not d6["read"] and d6["unread"] == ["Premium"]


def test_s2_figures_are_written_as_the_rows_write_them():
    assert [fx.usd_change_text(x) for x in ("1900000", "-2100000", "9849999", "-950", "1234567890")] == [
        "+$1.9M", "−$2.1M", "+$9.8M", "−$950", "+$1.2B"]
    assert fx.signed_pct_text(D("-3.1")) == "−3.1%" and fx.signed_pct_text(D("2.4")) == "+2.4%"


# -- S8: the RSI divergence, G14 and C1 (design 2.9.0, AD-123, AT-65; PRD 4.6, PO-REQ-114 to PO-REQ-119) ---------------
#: Vincent, 2026-12-22: « Le rsi divergence est important. Et c'est quelque chose que je regarde pour confirmer un
#: trade », then « Et la divergence sur les bougies 4h ? »

V6 = cm.load("v0006")
ID_H, SW_H = (hz.INTRADAY, hz.TARGET_NEAR), (hz.SWING, hz.TARGET_FAR)


def standing(side: str, price, *, t: int = CLOSE - 20 * H, ended: bool = False) -> dict:
    """The map's `momentum` of a unit (`divergence.standing`, cache strings): a `side` divergence whose second pivot is
    at `price`, opened at `t`."""
    up = side == "bearish"
    return {"side": side, "first": {"t": t - 30 * H, "price": str(D(str(price)) - (2 if up else -2)), "rsi": "71.2"},
            "second": {"t": t, "price": str(price), "rsi": "64.8" if up else "35.2", "index": 180},
            "ended": ended, "ended_t": t + 5 * H if ended else None, "hidden": None, "candles": 200}


def diverging(*, unit: str = "4h", adx: str = "15", di=("20", "20"), **momentum) -> dict:
    """A quiet market whose map holds `momentum` (by unit, « 1h », « 4h », « 1d »; the rest none), D7's state on `unit`
    with its ADX and +DI, −DI."""
    m = world()
    m["momentum"] = {"1h": None, "4h": None, "1d": None, **momentum}
    for u in ("4h", "1d"):
        m["state"][u] = dict(m["state"][u], di=["20", "20"])
    m["state"][unit] = dict(m["state"][unit], adx=adx, di=list(di))
    return m


def momentum_of(order, m, h) -> dict:
    return {f["id"]: f for f in fx.evaluate(priced(order), m, account(), h, V6) if f["id"] in ("G14", "C1")}


def test_at65_a_long_under_a_standing_bearish_4h_divergence_fires_g14_amber_with_the_catalogue_s_words():
    got = momentum_of(ticket(target=ID_TARGET), diverging(**{"4h": standing("bearish", "668.40")}), ID_H)
    g14, c1 = got["G14"], got["C1"]
    assert g14["fired"] and g14["colour"] == "amber" and not c1["fired"]
    assert V6.words(V6.row("G14", "intraday"), "long", g14["figures"]) == ("Bearish RSI div 4h", "Higher high $668.40")
    assert g14["levels"] == [f"rsi_4h@{CLOSE - 20 * H}"] and g14["values"]["said"] == "4h"


def test_at65_the_short_s_mirror_under_a_bullish_4h_divergence():
    got = momentum_of(ticket(side="short", stop="674", target="656"),
                      diverging(**{"4h": standing("bullish", "655.10")}), ID_H)
    assert got["G14"]["fired"] and not got["C1"]["fired"]
    assert V6.words(V6.row("G14", "intraday"), "short", got["G14"]["figures"]) == (
        "Bullish RSI div 4h", "Lower low $655.10")


@pytest.mark.parametrize("adx, di, fires", [("25", ("30", "15"), False), ("24", ("30", "15"), True),
                                            ("25", ("15", "30"), True)])
def test_at65_a_strong_trend_against_the_divergence_silences_it_recorded_strong_trend(adx, di, fires):
    """PO-REQ-116: ADX 14 on D7's unit (4h intraday) as D7 reads it, 25 or more, +DI over −DI against a bearish
    divergence: silent, recorded « strong trend »; at 24, or with −DI over +DI, it fires."""
    m = diverging(adx=adx, di=di, **{"4h": standing("bearish", "668.40")})
    g14 = momentum_of(ticket(target=ID_TARGET), m, ID_H)["G14"]
    assert g14["read"] and g14["fired"] is fires
    units = g14["values"]["units"]
    assert units["4h"]["state"] == ("standing" if fires else "strong trend")
    assert g14["values"]["silence"] == ([] if fires else ["4h"])
    #: RECORDED WHOLE (PO-REQ-119): each unit's detection, the trend unit's ADX, +DI and −DI
    assert units["4h"]["standing"]["second"]["price"] == "668.40" and units["1h"]["standing"] is None
    assert (g14["values"]["trend_unit"], g14["values"]["adx"], g14["values"]["di_plus"], g14["values"]["di_minus"]) == (
        "4h", adx, di[0], di[1])


def test_at65_a_silenced_higher_unit_leaves_the_word_to_the_lower_one():
    m = diverging(adx="30", di=("30", "15"), **{"4h": standing("bearish", "668.40"),
                                                "1h": standing("bullish", "655.10", t=CLOSE - 8 * H)})
    got = momentum_of(ticket(target=ID_TARGET), m, ID_H)
    assert got["C1"]["fired"] and got["C1"]["figures"] == {"unit": "1h", "price": "$655.10"}
    assert not got["G14"]["fired"]


def test_at65_swing_a_bullish_1d_and_a_bearish_4h_for_a_long_says_c1_on_the_1d_and_records_the_4h():
    """PO-REQ-115: the higher unit said whatever the lower's side; C1 fired, white, drawn last under the tick (round
    29)."""
    m = diverging(unit="1d", **{"1d": standing("bullish", "650.80"), "4h": standing("bearish", "668.40")})
    got = momentum_of(ticket(target=SW_TARGET), m, SW_H)
    c1, g14 = got["C1"], got["G14"]
    assert c1["fired"] and not g14["fired"] and c1["values"]["said"] == "1d"
    assert V6.words(V6.row("C1", "swing"), "long", c1["figures"]) == ("Bullish RSI div 1D", "Lower low $650.80")
    assert c1["values"]["units"]["4h"]["state"] == "standing" and c1["values"]["units"]["1d"]["state"] == "standing"
    #: C1 SHOWN WHITE (round 29, PRD 4.7 rules 2 to 5): the tick names its scope, the reading under it, last
    assert c1["colour"] == "white"
    assert select(list(got.values()), V6, side="long")["rows"] == [
        {"id": cm.NOTHING, "left": "✓ Nothing against your long", "right": "", "colour": "white"},
        {"id": "C1", "left": "Bullish RSI div 1D", "right": "Lower low $650.80", "colour": "white", "horizon": "swing",
         "levels": [f"rsi_1d@{CLOSE - 20 * H}"]}]


def test_at65_an_ended_divergence_says_nothing_and_never_hands_the_word_on():
    m = diverging(**{"4h": standing("bearish", "668.40", ended=True)})
    got = momentum_of(ticket(target=ID_TARGET), m, ID_H)
    assert not got["G14"]["fired"] and not got["C1"]["fired"] and got["G14"]["read"]
    assert got["G14"]["values"]["units"]["4h"]["state"] == "ended"


def test_at65_thirty_daily_candles_swing_the_1d_not_applicable_and_the_tick_not_withheld():
    """PO-REQ-114: a young market's unit is not applicable, never « Not read »: nothing withholds the tick."""
    m = diverging(unit="1d", **{"1d": "not applicable"})
    got = momentum_of(ticket(target=SW_TARGET), m, SW_H)
    for f in got.values():
        assert f["applicable"] and f["read"] and not f["fired"] and f["unread"] == []
        assert f["values"]["units"]["1d"]["state"] == "not applicable"
    assert [r["id"] for r in select(list(got.values()), V6)["rows"]] == [cm.NOTHING]
    #: EVERY UNIT TOO YOUNG: the facts are not applicable at all
    young = diverging(unit="1d", **{"1d": "not applicable", "4h": "not applicable"})
    assert not any(f["applicable"] for f in momentum_of(ticket(target=SW_TARGET), young, SW_H).values())


def test_at65_a_unit_or_d7_s_state_not_read_leaves_the_divergence_unread_as_d7():
    """PO-REQ-116: D7's state not read under a standing divergence: unread, its series named; the higher unit not
    read: unread, since it would be said first."""
    m = diverging(**{"4h": standing("bearish", "668.40")})
    m["state"]["4h"] = dict(m["state"]["4h"], name=None, adx=None, di=None)
    g14 = momentum_of(ticket(target=ID_TARGET), m, ID_H)["G14"]
    assert not g14["read"] and g14["unread"] == ["4h candles"]
    m = diverging(**{"1h": standing("bearish", "668.40")})
    m["inputs"]["4h candles"] = {"state": "not_read", "age_s": None, "why": "down"}
    assert momentum_of(ticket(target=ID_TARGET), m, ID_H)["G14"]["unread"] == ["4h candles"]
    #: THE LOWER UNIT NOT READ UNDER A STANDING HIGHER ONE: the higher is said
    m = diverging(**{"4h": standing("bearish", "668.40")})
    m["inputs"]["Candles"] = {"state": "not_read", "age_s": None, "why": "down"}
    assert momentum_of(ticket(target=ID_TARGET), m, ID_H)["G14"]["fired"]


def test_at65_older_versions_never_run_g14_nor_c1():
    ids = [f["id"] for f in fx.evaluate(priced(ticket()), diverging(**{"4h": standing("bearish", "668.40")}),
                                        account(), SW_H, cm.load("v0005"))]
    assert "G14" not in ids and "C1" not in ids
