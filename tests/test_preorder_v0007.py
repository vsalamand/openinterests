"""S9 OF THE PRE-ORDER REVIEW (technical design 2.10.0, AD-124): « Liquidations near stop » (I4) on the documents the OI
levels' pull keeps, and the packaged version that shows it, v0007."""
from __future__ import annotations

import json

import pytest

from openinterests.market import horizon as hz
from openinterests.market import oi_levels as L
from openinterests.preorder import catalogue as cm
from openinterests.preorder import review as rv
from openinterests.preorder import worker as wk
from scripts import catalogue_build as cb
from tests.test_preorder_facts import CLOSE, account, evaluate, ticket, world

MIN = 60_000
V6, V7 = cm.load("v0006"), cm.load("v0007")
SWING, INTRADAY = (hz.SWING, hz.DEFAULT), (hz.INTRADAY, hz.TARGET_NEAR)
#: ETH AT 662, ITS 1H ATR 2: a long's stop at 656, so the zone runs to 655
OI = 1_000_000.0


def document(*held, as_of=CLOSE, oi=OI, coin="ETH") -> dict:
    """The market's document from positions `(dollars, liquidation price)`, longs above zero, shorts under; the rest of
    the open interest held far away, so that most of it is read."""
    far = [(oi * 0.45 / 662, 662.0, 400.0, as_of), (-oi * 0.45 / 662, 662.0, 900.0, as_of)]
    return L.aggregate(coin, far + [(usd / 662, 662.0, liq, as_of) for usd, liq in held], mark=662.0, oi=oi / 662,
                       now_ms=as_of)


def i4(doc, *, h=SWING, at=CLOSE + 10 * MIN, cat=V7, m=None, **order) -> dict:
    o = dict(ticket(**{"stop": "656", **order}), at_ms=at)
    from openinterests.preorder import facts as fx
    return next(f for f in fx.evaluate(o, m or world(), account(), h, cat, live={"liquidations": doc})
                if f["id"] == "I4")


def words(f, side="long", h="swing") -> tuple:
    return V7.words(V7.row("I4", h), side, f["figures"])


@pytest.mark.parametrize("h", [SWING, INTRADAY])
def test_i4_fires_on_the_longs_liquidated_before_or_just_beyond_a_long_s_stop(h):
    for price in (659.0, 655.4):
        f = i4(document((12_000, price)), h=h)
        assert f["fired"] and f["colour"] == "amber" and f["values"]["liquidated_usd"] == 12_000
        left, right = words(f, h=h[0])
        assert left == "Liquidations near stop" and right == f"$12K at ${price:.2f}"
    #: FARTHER THAN HALF AN ATR BEYOND THE STOP, OR ABOVE THE ENTRY
    for price in (654.0, 664.0):
        assert not i4(document((12_000, price)), h=h)["fired"]


def test_i4_reads_the_shorts_for_a_short_and_never_the_other_side_s():
    doc = document((-12_000, 666.0), (12_000, 659.0))
    f = i4(doc, side="short", stop="668")
    assert f["fired"] and words(f, "short") == ("Liquidations near stop", "$12K at $666.00")
    assert not i4(document((-12_000, 659.0)))["fired"]
    assert not i4(document((12_000, 666.0)), side="short", stop="668")["fired"]


def test_i4_sums_to_one_percent_of_the_open_interest_and_says_the_fullest_row_alone():
    """The trigger is the sum; the proof never puts the sum at one price."""
    f = i4(document((6_000, 660.0), (5_000, 656.5)))
    assert f["fired"] and f["values"]["liquidated_usd"] == 11_000 and words(f)[1] == "$6K at $660.00"
    assert not i4(document((5_000, 660.0), (4_000, 656.5)))["fired"]


def test_i4_s_row_is_the_one_the_asset_s_page_says():
    doc = document((9_000, 655.3), (4_000, 657.2))
    whole = i4(doc, stop="650")
    row = max(doc["rows"]["long_liq"], key=lambda r: r[2])
    assert (whole["values"]["top_usd"], float(whole["values"]["top_price"])) == (row[2], row[6])


def test_i4_says_a_row_a_bound_cuts_whole_and_fires_on_what_the_zone_holds():
    """The zone ends at 655: 15 K$ of the row lie inside, 30 K$ under it. The row is said as the asset's page says it."""
    doc = document((15_000, 655.5), (30_000, 654.3))
    f = i4(doc)
    [row] = doc["rows"]["long_liq"]
    assert f["fired"] and f["values"]["liquidated_usd"] == 15_000 and f["values"]["top_usd"] == row[2] == 45_000


def test_i4_is_not_read_past_an_hour_and_not_applicable_without_a_stop_or_a_collected_market():
    doc = document((12_000, 659.0))
    assert i4(doc, at=CLOSE + 59 * MIN)["fired"]
    late = i4(doc, at=CLOSE + 61 * MIN)
    assert late["applicable"] and not late["read"] and not late["fired"] and late["unread"] == ["Liquidations"]
    for none in (i4(doc, stop=None), i4(None), i4(document((12_000, 659.0), oi=OI) | {"coverage": {"share": 0.3}})):
        assert not none["applicable"] and none["read"] and not none["fired"]


def test_v0006_never_reads_the_liquidations():
    o = dict(ticket(stop="656"), at_ms=CLOSE)
    assert "I4" not in {f["id"] for f in evaluate(o, world(), account(), SWING, V6)}
    assert not V6.reads("liquidations") and V7.reads("liquidations")


def test_the_review_draws_i4_from_the_document_the_pull_keeps(tmp_path):
    folder = tmp_path / "oi-levels"
    folder.mkdir()
    (folder / "ETH.json").write_text(json.dumps(document((12_000, 659.0))))
    w = wk.Worker(tmp_path)

    class Maps:
        live = staticmethod(w.live)

        def map(self, coin, now_ms):
            return world()
    got = rv.run(ticket(stop="656"), CLOSE + MIN, maps=Maps(), account=account(), catalogue=V7)
    row = next(r for r in got["shown"] if r["id"] == "I4")
    assert (row["left"], row["right"], row["colour"]) == ("Liquidations near stop", "$12K at $659.00", "amber")
    assert w.live("ZEC", CLOSE)["liquidations"] is None
    #: A DOCUMENT LATER THAN THE INSTANT (an event's typical order, read after its close): never read
    assert w.live("ETH", CLOSE)["liquidations"] and w.live("ETH", CLOSE - 1)["liquidations"] is None


def test_v0007_is_v0006_s_rows_and_i4_shown():
    assert cm.PACKAGED == cb.VERSION == "v0007" and cb.TRACE_V0007 == cb.TRACE_V0006
    new = [r for r in V7.rows if r["id"] == "I4"]
    assert [r for r in V7.rows if r["id"] != "I4"] == list(V6.rows)
    assert [(r["horizons"], r["colour"], r["trace_only"], r["family"]) for r in new] == [
        (["intraday", "swing"], "amber", False, "Liquidations")]
    assert {k: v for k, v in V7.doc.items() if k not in ("version", "rows", "reads")} == {
        k: v for k, v in V6.doc.items() if k not in ("version", "rows", "reads")}
    assert V7.doc["reads"] == dict(V6.doc["reads"], liquidations=True)
