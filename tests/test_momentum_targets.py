"""The Target of a rules-v3 plan (`targets.py`), judged against the entry
zone: every observed obstacle shown with its credibility; the Target the
nearest credible resistance above the zone's top; else the structure's own
projection on its confirmed anchors; else none — never invented."""
from decimal import Decimal as D

from openinterests.research.momentum_breakout import record as rec, targets

DAY = 86_400_000
MON = rec.ms("2026-08-03T00:00:00.000Z")           # a Monday: ISO weeks on the days
DECISION = MON + 42 * DAY
STRUCTURE = {"origin": D(90), "origin_at": MON, "entry": D(100), "entry_at": MON + DAY,
             "low": D(95), "low_at": MON + 2 * DAY}


def day(i, h, l=None, c=None):
    h = D(str(h))
    return {"t": MON + i * DAY, "o": h - 1, "h": h, "l": D(str(l)) if l is not None else h - 2,
            "c": D(str(c)) if c is not None else h - 1, "v": D(1)}


def history(**days):
    cs = [day(i, 98) for i in range(42)]
    for i, kw in days.items():
        cs[int(i)] = day(int(i), **kw)
    return cs


def select(cs, entry="100", top="102", stop="96", structure=STRUCTURE):
    return targets.select(cs, decision_ms=DECISION, entry=entry, zone_top=top, stop=stop,
                          structure=structure)


def test_the_nearest_credible_resistance_above_the_zone_even_if_near():
    #: the previous ISO week (days 35–41) made a high of 103, never closed above
    t = select(history(**{"37": {"h": 103}, "5": {"h": 130, "c": 98}}))
    assert (t["price"], t["kind"], t["r_from_plan"]) == ("103", "previous week high", "0.75")
    assert t["source"] == "Hyperliquid Daily candles" and t["anchors"] is None


def test_a_level_inside_the_entry_zone_is_shown_never_the_target():
    t = select(history(**{"37": {"h": 101.5}, "10": {"h": 120, "c": 98}}))
    assert t["price"] == "120"
    assert [o["price"] for o in t["obstacles"]] == ["101.5", "120"]


def test_a_former_support_or_a_broken_high_is_shown_with_why_never_chosen():
    week = {str(i): {"h": 106, "l": 102.5, "c": 104} for i in range(35, 42)}
    cs = history(**week, **{"21": {"h": 112, "c": 98}, "30": {"h": 113, "c": 112.5}})
    obs = {o["price"]: (o["credible"], o["why"]) for o in
           targets.obstacles(cs, decision_ms=DECISION, entry="100", stop="96")}
    assert obs["102.5"] == (False, "a former support, not a resistance")
    assert obs["106"][0] is True
    assert obs["112"] == (False, "closed above on 2026-09-02: no longer a resistance")
    assert obs["113"][0] is True
    t = select(cs)
    assert t["price"] == "106" and [o["price"] for o in t["obstacles"]] == ["102.5", "106"]


def test_without_a_credible_level_the_structure_s_own_projection():
    #: C 95 + 1.0 × (B 100 − A 90) = 105, the first above the zone's top 102
    t = select(history())
    assert (t["kind"], t["price"], t["source"]) == ("structure projection 1.0", "105",
                                                   "Hyperliquid 4h structure")
    assert t["anchors"]["a"] == "90" and t["anchors"]["c"] == "95"


def test_without_a_structure_to_project_there_is_no_target():
    assert select(history(), structure=None) == \
        "no defensible Target: no credible level above the entry zone, no structure to project"


def test_r_and_fees_from_another_price():
    t = {"price": "108"}
    assert targets.r_from(t, "104", "99") == "0.80"
    #: 0.045 % × (104 + 108) / (104 − 99) = 0.019 R
    assert targets.fees_r(t, "104", "99", "0.00045") == "0.02"
