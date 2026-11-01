"""THE LIMITS A TRADE CAN BE ENTERED AT, PRICED AT THE RECOMMENDATION'S CLOSE (Builder cadrage 42, § 2; R4, R5 ratified by
Vincent 2026-11-01): Fib on the Setup's swing low and the entry unit's high since, the levels the strategy names, the
nearest key reference under the price, the EMA on the Setup's whole history read — each figure derived by hand below."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.strategies import entry_options as eo
from openinterests.research.strategies import evaluate as ev
from openinterests.research.strategies import levels as lv
from tests.test_strategies_hourly_engine import root  # noqa: F401 - fixture

H, DAY = 3_600_000, 86_400_000
START = 1_785_542_400_000          # 2026-08-01 00:00 UTC
SETUP_CLOSE = START + 65 * DAY     # the Setup's close: Daily candles 0 … 64 closed
AT = START + 66 * DAY              # the recommendation's close: 1H candles of days 0 … 65 closed
LOW_DAY, HIGH_DAY = 60, 63
PAST = 600                         # Daily history from 2024-12-09: every period's previous one covered


def daily_close(i: int) -> D:
    return D("3.30") + D(i % 7) * D("0.02")


def scene():
    """70 Daily candles, lows 3.30 except the swing low of day 60 (3.00, its neighbours 3.20); 1H candles 3.35 – 3.45,
    the hour 10:00 of day 60 down to 3.00 and the hour 05:00 of day 63 up to 3.60 — the highest since."""
    days = []
    for i in range(-PAST, 70):
        lo = {LOW_DAY: D("3.00"), 58: D("3.20"), 59: D("3.20"), 61: D("3.20"), 62: D("3.20")}.get(i, D("3.30"))
        hi = D("3.60") if i == HIGH_DAY else D("3.50")
        days.append({"t": START + i * DAY, "o": D("3.40"), "h": hi, "l": lo, "c": daily_close(i)})
    hours = []
    for k in range(70 * 24):
        t = START + k * H
        lo = D("3.00") if t == START + LOW_DAY * DAY + 10 * H else D("3.35")
        hi = D("3.60") if t == START + HIGH_DAY * DAY + 5 * H else D("3.45")
        hours.append({"t": t, "o": D("3.40"), "h": hi, "l": lo, "c": D("3.41")})
    fours = [{"t": hours[i]["t"], "o": hours[i]["o"], "h": max(x["h"] for x in hours[i:i + 4]),
              "l": min(x["l"] for x in hours[i:i + 4]), "c": hours[i + 3]["c"]} for i in range(0, len(hours), 4)]
    return days, hours, fours


def reading():
    days, hours, fours = scene()
    return ev.Reading(coin="COIN", signal_candle_ms=AT - 4 * H, at_ms=AT, daily=days, four_hours=fours,
                      candles={"1h": hours}, closed_at_ms=AT)


def doc(*criteria):
    from tests.test_strategies_arming import b_doc
    d = b_doc()
    d["selection"]["criteria"] += list(criteria)
    return d


def record(direction="long"):
    return {"direction": direction, "entry": {"reference_price": "3.41", "worst_entry": "3.44"},
            "configuration": {"confirmed_ms": SETUP_CLOSE}}


def by_name(got):
    return {o["name"]: o for o in got["options"]}


def ema_by_hand(closes, n):
    """The standard EMA: seeded by the SMA of the first n closes, then k = 2 / (n + 1)."""
    e = sum(closes[:n]) / n
    k = D(2) / (n + 1)
    for c in closes[n:]:
        e = c * k + e * (1 - k)
    return e


def test_the_fib_reads_the_setup_swing_low_and_the_entry_unit_high_since():
    got = by_name(eo.compute(doc(), reading(), record(), at_ms=AT))
    #: low 3.00 (Daily swing low of day 60), high 3.60 (the 1H high of day 63): High − x × 0.60
    assert (got["Fib 38.2 %"]["price"], got["Fib 50 %"]["price"], got["Fib 61.8 %"]["price"]) == ("3.3708", "3.3", "3.2292")
    assert got["Fib 50 %"]["words"] == "Fib 50 % · 3 → 3.6"


def test_a_short_fib_is_the_mirror():
    days, hours, fours = scene()
    flip = lambda k: {"t": k["t"], "o": 7 - k["o"], "h": 7 - k["l"], "l": 7 - k["h"], "c": 7 - k["c"]}   # noqa: E731
    r = ev.Reading(coin="COIN", signal_candle_ms=AT - 4 * H, at_ms=AT, daily=[flip(k) for k in days],
                   four_hours=[flip(k) for k in fours], candles={"1h": [flip(k) for k in hours]}, closed_at_ms=AT)
    rec = dict(record("short"), entry={"reference_price": "3.59", "worst_entry": "3.56"})
    got = by_name(eo.compute(doc(), r, rec, at_ms=AT))
    #: high 4.00 (the swing high), low 3.40 (the lowest since): Low + x × 0.60
    assert (got["Fib 38.2 %"]["price"], got["Fib 50 %"]["price"], got["Fib 61.8 %"]["price"]) == ("3.6292", "3.7", "3.7708")
    assert got["Fib 50 %"]["words"] == "Fib 50 % · 4 → 3.4"
    assert "Nearest resistance" in got or "Nearest resistance" in eo.compute(doc(), r, rec, at_ms=AT).get("unknown", {})


def test_the_ema_is_on_the_setup_unit_whole_history_read_and_unknown_when_too_short():
    got = by_name(eo.compute(doc(), reading(), record(), at_ms=AT))
    closes = [daily_close(i) for i in range(-PAST, 66)]
    for n in (20, 50, 200):
        assert D(got[f"EMA {n}"]["price"]) == ema_by_hand(closes, n).normalize(), n
        assert got[f"EMA {n}"]["words"] == f"EMA {n} · Daily"
    days, hours, fours = scene()
    #: ITS CURVE, DRAWN WHEN IT IS CHOSEN (maquette j6): the EMA at each Daily candle, its last point the option's price
    closed = [k for k in days if k["t"] + 86_400_000 <= AT]
    curve = got["EMA 50"]["curve"]
    assert len(curve) == eo.CURVE and curve[-1] == [closed[-1]["t"] // 1000, float(D(got["EMA 50"]["price"]))]
    assert curve[-2] == [closed[-2]["t"] // 1000, float(ema_by_hand(closes[:-1], 50))]
    short = ev.Reading(coin="COIN", signal_candle_ms=AT - 4 * H, at_ms=AT, daily=days[-120:], four_hours=fours,
                       candles={"1h": hours}, closed_at_ms=AT)
    out = eo.compute(doc(), short, record(), at_ms=AT)
    assert "EMA 200" not in by_name(out) and out["unknown"]["EMA 200"] == "Daily history too short for EMA 200"


def test_a_key_reference_not_known_chooses_no_nearest_support_and_says_why():
    days, hours, fours = scene()
    r = ev.Reading(coin="COIN", signal_candle_ms=AT - 4 * H, at_ms=AT, daily=days[-120:], four_hours=fours,
                   candles={"1h": hours}, closed_at_ms=AT)
    out = eo.compute(doc(), r, record(), at_ms=AT)
    assert "Nearest support" not in by_name(out)
    assert out["unknown"]["Nearest support"] == lv.key_references(days[-120:], fours, at_ms=AT, setup_unit="Daily")[1]


def test_a_level_the_strategy_names_is_listed_at_its_value_and_never_one_it_does_not():
    named = {"element": "level.condition", "params": {"kind": "period", "period": "Weekly", "level": "prev_low",
                                                       "candle": "1H"}, "comparison": "closes_above", "values": [],
             "role": "entry"}
    days, _hours, fours = scene()
    want = lv.matrix(days, fours, at_ms=AT)["Weekly"]["prev_low"]["value"]
    got = by_name(eo.compute(doc(named), reading(), record(), at_ms=AT))
    assert got["Weekly · Previous low"]["price"] == format(D(str(want)).normalize(), "f")
    assert not any(n.startswith("Monthly") for n in got)


def test_the_nearest_support_is_the_closest_reference_under_the_price_longest_period_on_a_tie():
    days, _hours, fours = scene()
    refs, why = lv.key_references(days, fours, at_ms=AT, setup_unit="Daily")
    assert why is None
    under = [x for x in refs if x[0] < D("3.41")]
    near = max(x[0] for x in under)
    rank = {tf: i for i, tf in enumerate(lv.TIMEFRAMES)}
    value, period, element, _o = max([x for x in under if x[0] == near], key=lambda x: rank[x[1]])
    got = by_name(eo.compute(doc(), reading(), record(), at_ms=AT))["Nearest support"]
    assert (D(got["price"]), got["words"]) == (value, eo.level_name(period, element))


def test_the_nearest_support_named_by_the_strategy_appears_once_under_its_name():
    days, _hours, fours = scene()
    refs, _why = lv.key_references(days, fours, at_ms=AT, setup_unit="Daily")
    rank = {tf: i for i, tf in enumerate(lv.TIMEFRAMES)}
    under = [x for x in refs if x[0] < D("3.41")]
    _v, period, element, _o = max([x for x in under if x[0] == max(y[0] for y in under)], key=lambda x: rank[x[1]])
    level = {"period": period, "level": element} if element != "open" else {"period": period, "level": "open"}
    same = {"element": "level.condition", "params": dict(level, kind="period", candle="1H"),
            "comparison": "closes_above", "values": [], "role": "entry"}
    got = by_name(eo.compute(doc(same), reading(), record(), at_ms=AT))
    assert eo.level_name(period, element) in got and "Nearest support" not in got


def test_each_option_on_the_grid_with_its_target_in_r_from_its_own_price():
    rec = dict(record(), stop="3.18", target={"price": "3.7", "kind": "2 R"})
    got = by_name(eo.compute(doc(), reading(), rec, at_ms=AT, sz=0))
    #: Fib 38.2 % at 3.3708: 3.3708 + 2 × (3.3708 − 3.18) = 3.7524; a buy on the grid of 5 significant figures
    assert (got["Fib 38.2 %"]["price"], got["Fib 38.2 %"]["target"]) == ("3.3708", "3.7524")
    level = dict(rec, target={"price": "3.62", "kind": "weekly swing high"})
    assert by_name(eo.compute(doc(), reading(), level, at_ms=AT, sz=0))["Fib 50 %"]["target"] == "3.62"


def test_the_engine_issues_an_entry_at_once_with_its_limits(root):
    """The hourly scene (A–B–C Daily confirmed, the first 1H close above the 6-candle high): the recommendation issued at
    once carries the limits priced at its close, each on the grid with its Target."""
    from tests.test_strategies_arming import BREAK, CONF
    from tests.test_strategies_hourly_engine import pass_at, put_in_service
    from openinterests.research.strategies import engine
    put_in_service(root)
    pass_at(root, CONF)
    assert pass_at(root, BREAK)["issued"] == 1
    [r] = engine.recommendations(root)
    got = r["entry_options"]
    assert got["at_ms"] == BREAK and "order" not in r
    names = [o["name"] for o in got["options"]] + list(got.get("unknown") or {})
    for n in ("Fib", "EMA 20", "EMA 50", "EMA 200", "Nearest support"):
        assert any(x.startswith(n) for x in names), (n, names)
    assert all(set(o) >= {"name", "price", "words", "target"} for o in got["options"])


def test_no_swing_low_confirmed_names_why_and_prices_no_fib():
    days, hours, fours = scene()
    days = [dict(k, l=D("3.30")) for k in days]
    r = ev.Reading(coin="COIN", signal_candle_ms=AT - 4 * H, at_ms=AT, daily=days, four_hours=fours,
                   candles={"1h": hours}, closed_at_ms=AT)
    out = eo.compute(doc(), r, record(), at_ms=AT)
    assert not any(o["name"].startswith("Fib") for o in out["options"])
    assert out["unknown"]["Fib"] == "no swing low confirmed on the Setup's unit"


def test_the_limits_are_priced_again_at_each_close_until_a_limit_is_chosen(root):
    """Builder cadrage 42, § 2, « Instant de calcul » (lot B3's review: the limits stayed those of the issuing close): at
    each close of the shortest unit, an open recommendation still at Market has its limits priced again — a new 1H high
    moves its Fib (`compute` at that close, derived above); once a limit is chosen, its options stay the ones it was
    chosen among."""
    from openinterests.research import recommendations as recs
    from tests.test_strategies_arming import BREAK, CONF
    from tests.test_strategies_hourly_engine import pass_at, put_in_service
    from openinterests.research.strategies import engine
    put_in_service(root)
    pass_at(root, CONF)
    assert pass_at(root, BREAK)["issued"] == 1
    [r] = engine.recommendations(root)
    assert r["entry_options"]["at_ms"] == BREAK
    pass_at(root, BREAK + H, ups=(BREAK - H, BREAK))
    [r] = engine.recommendations(root)
    assert r["entry_options"]["at_ms"] == BREAK + H and r["entry_options"]["options"]
    o = r["entry_options"]["options"][0]
    recs.note(root, r["id"], {"kind": recs.ENTRY_CHOICE, "name": o["name"], "price": o["price"],
                              "at_ms": BREAK + H + 60_000})
    pass_at(root, BREAK + 2 * H, ups=(BREAK - H, BREAK, BREAK + H))
    [r] = engine.recommendations(root)
    assert r["entry_options"]["at_ms"] == BREAK + H
