"""A MANUAL TRADE'S ASSISTED PRICES (manual trade process mandate §1.3, lot 2b; reviews/47): each option's price
equals its definition recomputed from the scene's candles on the chart's unit — Fib from the move in use, EMA on the
unit, the stop at its level — admissible on its side only, the others greyed with their reason;
15m and 1W « not available on this unit »."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.paper.strategy_ema import ema
from openinterests.research.strategies import entry_options as eo

H4 = 14_400_000
T0 = 1_790_000_000_000 // H4 * H4


def candles(n=260, low_at=200):
    """Down from 120 to a swing low of 90 at `low_at`, then up to 110: one clear pivot low, its highs above."""
    out = []
    for i in range(n):
        c = 120 - 30 * i / low_at if i <= low_at else 90 + 20 * (i - low_at) / (n - 1 - low_at)
        out.append({"t": T0 + i * H4, "o": c, "h": c + 0.5, "l": c - 0.5 if i != low_at else 89.0, "c": c})
    return out


def run(**k):
    cs = candles()
    at = cs[-1]["t"] + H4
    return cs, eo.manual_options(cs, "Daily candles not read", "4h candles not read", unit="4h", at_ms=at,
                                 direction=k.pop("direction", "long"), price=k.pop("price", 110), **k)


def test_fib_is_its_definition_from_the_confirmed_swing_low_on_the_unit():
    cs, got = run()
    low, high = D("89.0"), max(D(str(k["h"])) for k in cs[200:])
    fibs = {o["name"]: D(o["price"]) for o in got["entry"] if o["name"].startswith("Fib")}
    for x in ("38.2", "50", "61.8"):
        assert fibs[f"Fib {x}% · 4H"] == high - D(x) / 100 * (high - low)


def test_ema_is_the_unit_s_and_its_side_is_said():
    cs, got = run()
    e50 = next(o for o in got["entry"] if o["name"] == "EMA 50 · 4H")
    assert D(e50["price"]) == D(str(ema([D(str(k["c"])) for k in cs], 50)[-1]))
    _cs, got = run(price=100)
    e200 = next(o for o in got["entry"] if o["name"] == "EMA 200 · 4H")
    assert D(e200["price"]) > 100 and e200.get("why") == "above the price"     # above the price: that is Market
    assert got["entry"][-1].get("why")                                          # the greyed after the others


def test_the_stop_is_at_its_level_and_admissible_under_the_entry_only():
    """R7 (reviews/47, ratified by Vincent 2026-11-07): a stop taken on a level sits AT it — no price step beyond; R4:
    the Swing low is the move's start, the one the Fib is drawn from."""
    _cs, got = run(entry="100")
    swing = next(o for o in got["stop"] if o["name"] == "Swing low · 4H")
    assert D(swing["price"]) == D("89.0") and "why" not in swing and D(swing["price"]) == D(got["fib"]["low"])
    _cs, got = run(entry="88")
    assert next(o for o in got["stop"] if o["name"] == "Swing low · 4H")["why"] == "above the entry"
    #: A STOP ON THE ENTRY'S OWN LEVEL is no stop (UX-M2 scene, 2026-11-02): the level itself must be beyond the entry
    _cs, got = run(entry="89.0")
    assert next(o for o in got["stop"] if o["name"] == "Swing low · 4H")["why"] == "at the entry"


def test_a_short_mirrors_and_a_target_says_its_rr():
    """A Short's Target: the move's end (R4), its RR from the entry and the stop set."""
    cs = _waves()
    got = eo.manual_options(cs, "Daily candles not read", "4h candles not read", unit="4h", at_ms=cs[-1]["t"] + H4,
                            direction="short", price=83.2, entry="90", stop="99")
    assert all(o.get("why") != "under the price" for o in got["entry"] if D(o["price"]) > D("83.2"))
    swing_low = next(o for o in got["target"] if o["name"] == "Swing low · 4H")
    assert D(swing_low["price"]) == D("82.6") and swing_low["rr"] == str(((D("82.6") - 90) / (90 - D(99))).copy_abs().quantize(D("0.1")))


def test_fifteen_minutes_and_a_week_are_not_available():
    for unit in ("15m", "1w"):
        got = eo.manual_options([], [], [], unit=unit, at_ms=0, direction="long", price=1)
        assert got == {"entry": [], "stop": [], "target": [], "unknown": {"*": "not available on this unit"}}


def test_every_price_is_one_the_contract_can_send_and_a_position_s_reference_is_the_price():
    """UX-M2 pass (2026-11-02): an EMA or a Fib is no price an order can carry — each option at the contract's grid, as
    the Builder's own (`representable_price`: a buy rounded down, a sell up); a position's Move stop greys what sits on
    the wrong side of the price now, said so."""
    from openinterests.research.machine.l4.intention import BUY, SELL, representable_price
    _cs, got = run(entry="100.123456", sz=2)
    sides = {"entry": BUY, "stop": SELL, "target": SELL}
    for key, side in sides.items():
        for o in got[key]:
            assert D(o["price"]) == D(str(representable_price(float(D(o["price"])), side=side, sz_decimals=2, ecart=D(0)))), (key, o)
    assert any(D(o["price"]) != D(o["price"]).quantize(D("0.0001")) or "." in o["price"] for o in got["entry"])
    _cs, got = run(sz=2, reference="price")
    assert {o["why"] for o in got["stop"] if o.get("why")} <= {"above the price", "at the price"}


def test_the_fib_says_its_two_ends_and_their_candles():
    """D2 (Vincent, 2026-11-07): the window shows the move a Fib is drawn on — its low and its high, each with its candle."""
    cs, got = run()
    f = got["fib"]
    high_k = max(cs[200:], key=lambda k: k["h"])
    assert (D(f["low"]), f["t_low"]) == (D("89.0"), cs[200]["t"])
    assert (D(f["high"]), f["t_high"]) == (D(str(high_k["h"])), high_k["t"])


def test_no_fib_on_a_one_candle_move_nor_on_a_broken_start():
    """D3 (Vincent, 2026-11-07): the rule stays — the last confirmed swing and the extreme reached since — but no Fib is
    proposed when that move is one candle (its low and its high the same candle) or when its start is broken (a lower
    low since a Long's low); the window says why."""
    cs = candles()
    for k in cs[201:]:                                         # nothing higher since the low's own candle
        k["h"] = min(k["h"], 89.4)
        k["o"] = k["c"] = min(k["c"], 89.3)
        k["l"] = min(k["l"], k["c"] - 0.1)
    cs[200]["h"] = 95.0
    got = eo.manual_options(cs, "Daily candles not read", "4h candles not read", unit="4h", at_ms=cs[-1]["t"] + H4,
                            direction="long", price=89.35)
    assert not [o for o in got["entry"] if o["name"].startswith("Fib")] and got["moves"] == []
    assert got["fib"]["why"].startswith("one-candle move")
    #: NO MOVE, NO SWING (R4: the Stop's and the Target's swings are the move's ends): why said
    assert not [o for o in got["stop"] if o["name"].startswith("Swing")] and got["unknown"]["Swing"].startswith("one-candle")
    cs = candles(n=260, low_at=200)
    cs[-1]["l"] = 88.0                                         # a lower low since, not yet a confirmed pivot
    got = eo.manual_options(cs, "Daily candles not read", "4h candles not read", unit="4h", at_ms=cs[-1]["t"] + H4,
                            direction="long", price=95)
    assert not [o for o in got["entry"] if o["name"].startswith("Fib")] and got["fib"]["why"] == "start broken"


def _waves():
    """100 → a low of 80 (candle 40) → 95 (60) → a higher low of 85 (75) → 98 (95) → 83 now (110), below 85, above 80:
    the 4h candles of a move whose last low broke and whose start holds."""
    legs = [(0, 100), (40, 80), (60, 95), (75, 85), (95, 98), (110, 83)]
    out = []
    for (i0, p0), (i1, p1) in zip(legs, legs[1:]):
        for i in range(i0, i1):
            c = p0 + (p1 - p0) * (i - i0) / (i1 - i0)
            out.append({"t": T0 + i * H4, "o": c, "h": c + 0.4, "l": c - 0.4, "c": c})
    out.append({"t": T0 + 110 * H4, "o": 83, "h": 83.4, "l": 82.6, "c": 83})
    return out


def test_the_fib_is_drawn_on_the_last_move_whose_start_holds():
    """D4 (Vincent, 2026-11-07: « les règles de calcul pour le Fib ne sont pas les bonnes […] regarder les standards »):
    swings as TradingView's Auto Fib Retracement finds them — a ZigZag, a pivot over 10 candles, a turn of at least
    3 × ATR(10) — and the Fib of a Long from its last swing low still holding to the highest high since: the higher low
    of 85, broken (83 now), gives way to the low of 80. The five standard levels."""
    cs = _waves()
    got = eo.manual_options(cs, "Daily candles not read", "4h candles not read", unit="4h", at_ms=cs[-1]["t"] + H4,
                            direction="long", price=83.2)
    f = got["fib"]
    assert (D(f["low"]), D(f["high"])) == (D("79.6"), D("98.4")) and f["t_low"] == T0 + 40 * H4 and f["t_high"] == T0 + 95 * H4
    fibs = {o["name"]: D(o["price"]) for o in got["entry"] if o["name"].startswith("Fib")}
    assert sorted(fibs) == ["Fib 23.6% · 4H", "Fib 38.2% · 4H", "Fib 50% · 4H", "Fib 61.8% · 4H", "Fib 78.6% · 4H"]
    assert fibs["Fib 78.6% · 4H"] == D("98.4") - D("0.786") * (D("98.4") - D("79.6"))
    #: a Short: its last swing high still holding, the lowest low since
    got = eo.manual_options(cs, "Daily candles not read", "4h candles not read", unit="4h", at_ms=cs[-1]["t"] + H4,
                            direction="short", price=83.2)
    assert (D(got["fib"]["high"]), D(got["fib"]["low"])) == (D("98.4"), D("82.6"))


def test_the_zigzag_turns_on_the_volatility_of_the_candle_that_confirms_it():
    """Independent check of the ZigZag (2026-11-07): TradingView reads ta.atr(10) — Wilder's — and the close on the
    candle that confirms a pivot, five after it. A low after calm candles, confirmed by five wild ones: its turn is
    measured against their volatility, not the calm one's, and is not kept."""
    cs = []
    for i in range(40):
        #: rising to the high of 103 (candle 20), gently down to the low of 97 (30), five wild candles, rising again —
        #: no two equal prices, so no other pivot than these
        c = (100 + 0.01 * i if i < 20 else 100.2 - 0.02 * (i - 20) if i < 30 else 100 + 0.01 * (i - 36) if i > 35 else 100)
        k = {"t": T0 + i * H4, "o": c, "h": c + 0.1, "l": c - 0.1, "c": c}
        if i == 20:
            k["h"] = 103
        if i == 30:
            k["l"] = 97
        if 31 <= i <= 35:
            k["h"], k["l"] = 108 + 0.01 * i, 98 + 0.01 * i
        cs.append(k)
    zz = eo.zigzag(cs)
    assert (20, D("103"), "H") in zz and not any(z[0] == 30 for z in zz), zz
