"""THE CATALOGUE v0004 (epic-pre-order-review, technical design 2.7.0, S5.5: AD-99, AD-100; AT-41, AT-42). The S5 rows
join the packaged version: G7 (swing, trace only), G9, D11, I5 (intraday only), D5 and T3 (trace only), words as
`CATALOGUE.md` writes them; D2 and G4 read the predicted rate; the version carries its own thresholds (the project
lead's decisions of 2026-12-20 on Mary's measure, `FIRE-RATES-S5.md`): I1 swing under 0.45 ATR 14 1h, I7 at a
Volatility multiple of 2.0 on both horizons. A person's moved threshold is read first, the version's packaged value
beneath it, the rule's constant last; v0001 to v0003 carry none, so their reviews are unchanged."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.market import horizon as hz
from openinterests.preorder import catalogue as cm
from openinterests.preorder import facts as fx
from openinterests.preorder import rules
from scripts import catalogue_build as cb
from tests.test_preorder_facts import account, evaluate, ticket, world

V3, V4 = cm.load("v0003"), cm.load("v0004")
SWING = (hz.SWING, hz.DEFAULT)
INTRADAY = (hz.INTRADAY, hz.TARGET_NEAR)


def fact(fid, order, m, cat, h=SWING) -> dict:
    return next(f for f in evaluate(order, m, account(), h, cat) if f["id"] == fid)


# -- AT-41: the version's thresholds ------------------------------------------------------------------------------------

def test_at41_v0004_carries_its_packaged_thresholds_and_v0003_none():
    assert V4.threshold("I1_ATR_1H", "swing", rules.I1_ATR_1H) == D("0.45")
    assert V4.threshold("I1_ATR_1H", "intraday", rules.I1_ATR_1H) == rules.I1_ATR_1H
    for h in ("intraday", "swing"):
        assert V4.threshold("I7_VOLATILITY_X", h, rules.WIDE) == D("2.0")
        assert V3.threshold("I7_VOLATILITY_X", h, rules.WIDE) == rules.WIDE
    assert V3.threshold("I1_ATR_1H", "swing", rules.I1_ATR_1H) == rules.I1_ATR_1H


def test_at41_a_person_s_moved_threshold_is_read_over_the_packaged_one_which_bounds_its_steps():
    own = cm._overlay(V4.doc, {"version": "v0004.0001", "thresholds": {"I1_ATR_1H@swing": "0.7"}})
    person = cm.Catalogue(own)
    assert person.threshold("I1_ATR_1H", "swing", rules.I1_ATR_1H) == D("0.7")
    assert person.packaged_threshold("I1_ATR_1H", "swing", rules.I1_ATR_1H) == D("0.45")
    assert person.threshold("I7_VOLATILITY_X", "swing", rules.WIDE) == D("2.0")
    #: A PERSON'S FILE NEVER MOVES A PACKAGED VALUE IT HAS NO RIGHT TO (`thresholds_packaged` read from the base only)
    forged = cm._overlay(V4.doc, {"version": "v0004.0001", "thresholds_packaged": {"I7_VOLATILITY_X@swing": "9"}})
    assert cm.Catalogue(forged).threshold("I7_VOLATILITY_X", "swing", rules.WIDE) == D("2.0")
    #: THE STEPS BOUNDED AROUND THE VERSION'S VALUE (`threshold_step`'s `packaged`): at 1.45, a step to 1.70 that his
    #: trades favour is 5 steps of 0.25 from 0.45, refused; around the rule's 1 it would be kept
    from openinterests.coach import versions as V
    now_ms, day = 1_800_000_000_000, 86_400_000
    vals = [D(x) for x in ("1.5", "1.6", "1.8", "1.9", "2.0")]
    pts = [{"value": vals[i % 5], "r": D(-1) if vals[i % 5] < D("1.65") else D("0.5"),
            "closed_ms": now_ms - 9 * 7 * day if i // 5 % 2 else now_ms, "account": "A"} for i in range(100)]
    packaged = person.packaged_threshold("I1_ATR_1H", "swing", rules.I1_ATR_1H)

    def step(around):
        return V.threshold_step("I1_ATR_1H", "swing", pts, now=D("1.45"), packaged=around, now_ms=now_ms,
                                moved_ms=None)
    assert step(packaged) is None and step(rules.I1_ATR_1H)["after"] == "1.70"


def test_at41_i1_swing_fires_under_0_45_of_an_hour_s_move_from_v0004():
    #: ATR 14 1h $2: a stop $1 from the entry is 0.5×, fired at v0003's 1×, silent at v0004's 0.45×; $0.80, 0.4×, both
    assert fact("I1", ticket(stop="661"), world(), V3)["fired"]
    assert not fact("I1", ticket(stop="661"), world(), V4)["fired"]
    assert fact("I1", ticket(stop="661.2"), world(), V4)["fired"]


def test_at41_i7_fires_at_a_volatility_of_2_from_v0004_the_tile_s_expanding_unchanged():
    #: SWING: the Volatility tile's multiple over 90 days, « Expanding » from 1.5× (`readings.EXPANDING`, untouched)
    assert rules.WIDE == D("1.5")
    assert fact("I7", ticket(stop="655"), world(volatility_x_90d="1.6"), V3)["fired"]
    assert not fact("I7", ticket(stop="655"), world(volatility_x_90d="1.6"), V4)["fired"]
    assert fact("I7", ticket(stop="655"), world(volatility_x_90d="2.1"), V4)["fired"]
    #: INTRADAY: the hour's ATR over its 30-day median, 3 / 2 = 1.5× fired at v0003, silent at v0004; 4 / 2 = 2.0×, both
    atr = {"1h": "3", "4h": "4", "1d": "8.6", "1w": "20"}
    order = ticket(stop="659", target="666")
    assert fact("I7", order, world(atr=atr, atr1h_median_30d="2"), V3, INTRADAY)["fired"]
    assert not fact("I7", order, world(atr=atr, atr1h_median_30d="2"), V4, INTRADAY)["fired"]
    assert fact("I7", ticket(stop="657", target="666"), world(atr=dict(atr, **{"1h": "4"}), atr1h_median_30d="2"), V4,
                INTRADAY)["fired"]


# -- AT-42: the version's rows ------------------------------------------------------------------------------------------

def test_at42_v0004_is_v0003_with_the_s5_rows_g7_and_t3_trace_only_i5_intraday():
    #: SERVED UNTIL v0005 (S6, S7: `tests/test_preorder_v0005.py`), kept so that a record naming it is read again
    assert V4.version == "v0004" and not {"I6", "T6", "D10", "G13", "I8", "G8"} & {r["id"] for r in V4.rows}
    ids3 = {(r["id"], tuple(r["horizons"])) for r in V3.rows}
    ids4 = {(r["id"], tuple(r["horizons"])) for r in V4.rows}
    assert ids4 - ids3 == {("G7", ("swing",)), ("G9", ("intraday",)), ("D11", ("intraday", "swing")),
                           ("I5", ("intraday",)), ("D5", ("intraday",)), ("T3", ("intraday",))}
    assert ids3 <= ids4
    trace = {r["id"] for r in V4.rows if r["trace_only"]} - {r["id"] for r in V3.rows if r["trace_only"]}
    assert trace == set(cb.TRACE_V0004) == {"G7", "T3"}
    #: A v0003 ROW KEEPS ITS PLACE, WORDS AND COLOUR (PO-INV-3)
    old = {(r["id"], tuple(r["horizons"])): r for r in V3.rows}
    for r in V4.rows:
        k = (r["id"], tuple(r["horizons"]))
        if k in old:
            assert {x: r[x] for x in ("colour", "trace_only", "left", "right", "family")} == \
                   {x: old[k][x] for x in ("colour", "trace_only", "left", "right", "family")}, k
    assert V4.doc["thresholds_packaged"] == {"I1_ATR_1H@swing": "0.45", "I7_VOLATILITY_X@intraday": "2.0",
                                             "I7_VOLATILITY_X@swing": "2.0"}
    assert V4.reads("predicted_funding") and not V3.reads("predicted_funding")
    assert all(not r.get("thresholds_packaged") for r in V3.rows) and "thresholds_packaged" not in V3.doc


def test_at42_the_s5_rows_give_the_table_s_words_back_with_their_figures():
    words = {("I5", "long"): ({"usd": "$42K", "order": "$60K"}, ("Stop may fill worse", "$42K bids for $60K")),
             ("I5", "short"): ({"usd": "$38K", "order": "$60K"}, ("Stop may fill worse", "$38K asks for $60K")),
             ("D5", "long"): ({"x": "2.4"}, ("Sellers stacked above", "2.4× the bids")),
             ("D5", "short"): ({"x": "2.4"}, ("Buyers stacked below", "2.4× the asks")),
             ("T3", "long"): ({"usd": "$1.1M", "price": "$669.40"}, ("Wall before target", "$1.1M sell at $669.40")),
             ("G7", "long"): ({"h": "30"}, ("Weekend gap ahead", "Closes in 30h")),
             ("G9", "short"): ({"min": "40"}, ("Volatile open ahead", "US open in 40 min")),
             ("D11", "long"): ({}, ("Buyers fading", "New high, less buying"))}
    for (fid, side), (figures, said) in words.items():
        h = V4.row(fid, "intraday") or V4.row(fid, "swing")
        assert V4.words(h, side, figures) == said, (fid, side)


def test_at42_a_trace_row_is_recorded_never_shown():
    """G7 fires on a swing order held across the weekend: in the record's facts, never among the rows shown."""
    from openinterests.preorder import select as sl
    from tests.test_preorder_sessions import ny, stock
    order = ticket(coin="xyz:MSTR", at_ms=ny("2026-12-16T15:00"))
    facts = fx.evaluate(order, stock(), None, SWING, V4)
    g7 = next(f for f in facts if f["id"] == "G7")
    assert g7["fired"] and g7["figures"] == {"h": "49"}
    assert all(r["id"] != "G7" for r in sl.select(facts, V4)["rows"])
