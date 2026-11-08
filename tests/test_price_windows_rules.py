"""CHOOSING A PRICE BY SEEING IT (reviews/47, R1–R10 decided by Vincent 2026-11-07): the prices a manual trade's Entry,
Stop and Target windows offer — up to three moves for the Fib, the move a price was taken on kept, the Stop and Target
on the move's two ends, each level at its own price, its normal name in the list and its short one on the chart, its RR
once the two other prices are set, the reason a price cannot serve."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research import manual
from openinterests.research.strategies import entry_options as eo
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

H4 = 14_400_000
T0 = 1_790_000_000_000 // H4 * H4


def stairs():
    """Three lower highs, each holding — 100 (candle 10), 96 (40), 92 (70) — and the lowest low of 80 (85) since: a
    Short's three moves on offer."""
    legs = [(0, 90), (10, 100), (25, 85), (40, 96), (55, 83), (70, 92), (85, 80), (100, 82)]
    out = []
    for (i0, p0), (i1, p1) in zip(legs, legs[1:]):
        for i in range(i0, i1):
            c = p0 + (p1 - p0) * (i - i0) / (i1 - i0)
            out.append({"t": T0 + i * H4, "o": c, "h": c + 0.4, "l": c - 0.4, "c": c})
    out.append({"t": T0 + 100 * H4, "o": 82, "h": 82.4, "l": 81.6, "c": 82})
    return out


def run(cs=None, **k):
    cs = cs or stairs()
    return eo.manual_options(cs, "Daily candles not read", "4h candles not read", unit=k.pop("unit", "4h"),
                             at_ms=cs[-1]["t"] + H4, direction=k.pop("direction", "short"), price=k.pop("price", 82),
                             **k)


def test_three_moves_are_offered_newest_first_and_the_first_is_the_fib_in_use():
    """R1: up to three moves, from the swing highs still holding to the lowest low since; the newest is the default."""
    got = run()
    assert [(m["high"], m["low"], m["t_high"], m["t_low"]) for m in got["moves"]] == [
        ("92.4", "79.6", T0 + 70 * H4, T0 + 85 * H4), ("96.4", "79.6", T0 + 40 * H4, T0 + 85 * H4),
        ("100.4", "79.6", T0 + 10 * H4, T0 + 85 * H4)]
    assert (got["fib"]["high"], got["fib"]["low"]) == ("92.4", "79.6")
    #: EVERY MOVE ITS FIVE LEVELS; THE ENTRY'S LIST THE MOVE IN USE'S
    for m in got["moves"]:
        hi, lo = D(m["high"]), D(m["low"])
        assert {o["label"]: D(o["price"]) for o in m["levels"]} == {
            f"Fib {x}%": lo + D(x) / 100 * (hi - lo) for x in eo.MANUAL_FIBS}
    assert sorted(o["price"] for o in got["entry"] if o.get("fib")) == sorted(o["price"] for o in got["moves"][0]["levels"])


def test_the_stop_and_the_target_are_the_move_s_two_ends_at_their_own_price():
    """R4: « Swing high » of the Stop the move's start, « Swing low » of the Target its end — the prices drawn; R7: a
    stop at its level, no price step beyond."""
    got = run(entry="88", sz=2)
    swing = next(o for o in got["stop"] if o["name"] == "Swing high · 4H")
    assert D(swing["price"]) == D("92.4") and "level" not in swing
    assert D(next(o for o in got["target"] if o["name"] == "Swing low · 4H")["price"]) == D("79.6")
    assert not [o for xs in (got["entry"], got["stop"], got["target"]) for o in xs if o["name"].startswith("Nearest ")]


def test_a_price_taken_keeps_its_move_whatever_the_unit_shown():
    """R2: a Fib's price taken keeps its move — first among the moves, ticked, with its own unit; on 1H the 4H move
    stays first, its levels named with their unit."""
    kept = {"low": "79.6", "high": "96.4", "t_low": T0 + 85 * H4, "t_high": T0 + 40 * H4, "unit": "4h"}
    got = run(frozen=kept)
    assert got["moves"][0]["frozen"] and (got["moves"][0]["high"], got["fib"]["high"]) == ("96.4", "96.4")
    assert [m["high"] for m in got["moves"]] == ["96.4", "92.4", "100.4"]      # never repeated below
    assert D(next(o for o in got["stop"] if o["name"] == "Swing high · 4H")["price"]) == D("96.4")
    h1 = run(unit="1h", frozen=kept)
    assert h1["moves"][0]["unit"] == "4h" and "Fib 50% · 4H" in {o["name"] for o in h1["entry"]}
    assert manual.frozen_move(dict(kept, low="x")) is None and manual.frozen_move(dict(kept, high="70")) is None


def test_each_level_says_its_normal_name_in_the_list_and_its_short_one_on_the_chart():
    """R6 (Vincent's comments, 2026-11-07): « Weekly Open » in the list, « WO » on the chart."""
    assert [eo.level_label(p, e) for p, e in (("Weekly", "open"), ("Daily", "prev_high"), ("4H", "prev_low"),
                                              ("Yearly", "prev_low"))] == [
        "Weekly Open", "Previous Day High", "Previous 4H Low", "Previous Year Low"]
    assert [eo.level_short(p, e) for p, e in (("Weekly", "open"), ("Daily", "prev_high"), ("4H", "prev_low"),
                                              ("4H", "open"), ("Quarterly", "prev_high"))] == [
        "WO", "PDH", "P4HL", "4HO", "PQH"]
    got = run()
    f50 = next(o for o in got["entry"] if o["name"] == "Fib 50% · 4H")
    assert f50["label"] == "Fib 50%" and f50["words"] == "Fib 50% · 4H · 92.4 → 79.6"


def test_every_price_says_its_rr_once_the_two_others_are_set_and_why_it_cannot_serve():
    """R5: each Entry its RR with a stop and a Target set, each Stop with an Entry and a Target, each Target with an
    Entry and a stop; an Entry at or beyond the stop or the Target set cannot serve, said so."""
    got = run(entry="88", stop="93", target="83")
    e = next(o for o in got["entry"] if o["name"] == "Fib 50% · 4H")              # 86, between the target and the stop
    assert e["rr"] == str(((D("83") - D(e["price"])) / (D(e["price"]) - 93)).copy_abs().quantize(D("0.1")))
    whys = {o["name"]: o.get("why") for o in got["entry"]}
    assert whys["Fib 23.6% · 4H"] == "under the target"                           # 82.62, under the target
    s = next(o for o in got["stop"] if o["name"] == "Swing high · 4H")
    assert s["rr"] == str(((D("83") - 88) / (88 - D("92.4"))).copy_abs().quantize(D("0.1")))
    t = next(o for o in got["target"] if o["name"] == "Swing low · 4H")
    assert t["rr"] == str(((D("79.6") - 88) / (88 - D("93"))).copy_abs().quantize(D("0.1")))
    above = run(entry="88", stop="86", target="80")
    assert next(o for o in above["entry"] if o["name"] == "Fib 61.8% · 4H")["why"] == "above the stop"


def test_the_draft_keeps_a_fib_s_move_with_its_price(tmp_path):
    """R2: the move travels with the Fib's price taken, checked — a bad one dropped."""
    kept = {"low": "79.6", "high": "96.4", "t_low": T0 + 85 * H4, "t_high": T0 + 40 * H4, "unit": "4h"}
    d = manual.save_draft(tmp_path, "AVAX", {"direction": "short", "kind": "limit", "entry": "88.02",
                                             "entry_from": "Fib 50% · 4H · 96.4 → 79.6",
                                             "entry_opt": {"name": "Fib 50% · 4H", "unit": "4h", "close_ms": T0, "move": kept}},
                          now_ms=T0)
    assert d["entry_opt"]["move"] == kept
    d = manual.save_draft(tmp_path, "AVAX", {"entry": "88.02", "entry_from": "Fib 50% · 4H",
                                             "entry_opt": {"name": "Fib 50% · 4H", "unit": "4h", "close_ms": T0,
                                                           "move": dict(kept, high="1")}}, now_ms=T0)
    assert "move" not in d["entry_opt"]


def test_a_market_without_closed_candles_offers_no_move_and_says_why():
    """Found while building (2026-11-07): the moves read on no candle raised instead of saying there is none."""
    assert eo.fib_moves([], step=H4, at_ms=T0, short=True) == []
    got = eo.manual_options([], [], [], unit="4h", at_ms=T0, direction="short", price=10)
    assert got["moves"] == [] and got["fib"]["why"] == "no candle closed"


def test_every_move_s_level_carries_its_unit_and_its_close(tmp_path, sdk_types):
    """Found on the real screens (2026-11-07): a Fib touched in a move other than the first came without its unit and
    its close — Confirm's origin was refused, its move lost. Each move's levels carry their move's unit and that unit's
    last close; a 4H move kept, read on 1H, its levels 4H."""
    from tests.test_asset_page import _venue, scene
    from openinterests.research.strategies import manual_assist
    s = scene(tmp_path, mark="10.6")
    levels = manual_assist.assisted(s.root, post=_venue(s, low=10.1, moving=True), clock=lambda: s.now_ms() / 1000)
    s.desk.prepare("AVAX", {"direction": "long", "kind": "limit"})
    got = levels({"coin": "AVAX", "unit": "4h"})
    assert got["moves"]
    for m in got["moves"]:
        assert all(o["unit"] == "4h" and o["close_ms"] == manual.last_close("4h", s.now_ms()) for o in m["levels"])
    m = got["moves"][0]
    o = m["levels"][2]
    s.desk.prepare("AVAX", {"entry": o["price"], "entry_from": o["words"],
                            "entry_opt": {"name": o["name"], "unit": o["unit"], "close_ms": o["close_ms"],
                                          "move": {k: m[k] for k in ("low", "high", "t_low", "t_high", "unit")}}})
    h1 = levels({"coin": "AVAX", "unit": "1h"})
    assert h1["moves"][0]["frozen"] and all(o["unit"] == "4h" for o in h1["moves"][0]["levels"])
    assert {o["unit"] for o in h1["entry"] if o.get("fib")} == {"4h"}


def test_latest_says_the_market_s_last_move_even_when_it_is_the_one_kept():
    """Independent review of the built windows (IMPORTANT): the last move taken and kept moved « Latest » onto the next
    one — the trader read a new move that is not. « Latest » is the market's last move, kept or not."""
    kept = {"low": "79.6", "high": "92.4", "t_low": T0 + 85 * H4, "t_high": T0 + 70 * H4, "unit": "4h"}
    got = run(frozen=kept)
    assert [(m["high"], bool(m.get("latest"))) for m in got["moves"]] == [("92.4", True), ("96.4", False), ("100.4", False)]
    got = run(frozen=dict(kept, high="96.4", t_high=T0 + 40 * H4))
    assert [(m["high"], bool(m.get("latest"))) for m in got["moves"]] == [("96.4", False), ("92.4", True), ("100.4", False)]


def test_an_rr_reads_the_same_on_its_row_and_in_the_field():
    """Independent review (MINOR): the rows rounded half to even (1.25 → « 1.2 »), the field half up (« 1.3 »)."""
    got = eo.manual_options(stairs(), "Daily candles not read", "4h candles not read", unit="4h",
                            at_ms=stairs()[-1]["t"] + H4, direction="short", price=82, entry="90", stop="98")
    t = next(o for o in got["target"] if o["name"] == "Swing low · 4H")       # 79.6: (90 − 79.6)/(98 − 90) = 1.3
    assert t["rr"] == "1.3"
    from decimal import ROUND_HALF_UP
    assert str(D("1.25").quantize(D("0.1"), rounding=ROUND_HALF_UP)) == "1.3"
    got = eo.manual_options(stairs(), "Daily candles not read", "4h candles not read", unit="4h",
                            at_ms=stairs()[-1]["t"] + H4, direction="short", price=82, entry="85", stop="89",
                            target="80")
    s = next(o for o in got["stop"] if o["name"] == "Swing high · 4H")          # (85 − 80)/(92.4 − 85) = 0.676
    assert s["rr"] == "0.7"
    assert eo._rr(D("85"), D("90"), D("78.75")) == "1.3"                        # 6.25 / 5 = 1.25 → 1.3, half up


def test_a_stop_at_the_entry_is_said_at_the_entry_at_the_close(tmp_path, sdk_types):
    """Independent review (MINOR): at its unit's close a stop equal to the entry read « under the entry » — the window
    says « at the entry »; a stop beyond the entry passes, its price kept."""
    from tests.test_asset_page import scene
    from openinterests.research.strategies import manual_assist
    s = scene(tmp_path, mark="10.6")
    levels = manual_assist.assisted(s.root, post=s.desk.service._testnet_info, clock=lambda: s.now_ms() / 1000)
    close = manual.last_close("4h", s.now_ms())
    for stop, want in (("10.2", "at the entry"), ("10.3", "above the entry"), ("10.1", None)):
        s.desk.prepare("AVAX", {"direction": "long", "kind": "limit", "entry": "10.2", "stop": stop,
                                "stop_from": "Swing low · 4H", "stop_opt": {"name": "Swing low · 4H", "unit": "4h", "close_ms": close}})
        got = levels({"coin": "AVAX", "refresh": True})["refresh"]["stop"]
        assert got.get("why") == want and (want or got["price"] == stop), (stop, got)


def test_the_stop_and_the_target_offer_the_emas_too():
    """Vincent's test, 2026-11-08 (BTC, a Short's Target): « pas non plus les EMAs » — an EMA serves a stop or a Target
    as well as an entry: the same EMA 20 · 50 · 200 on the unit, each judged against the entry like any level."""
    cs = stairs()
    got = run(cs, entry="88", stop="93", target="80")
    from openinterests.research.paper.strategy_ema import ema
    for n in (20, 50):
        want = D(str(ema([D(str(k["c"])) for k in cs], n)[-1]))
        for key in ("stop", "target"):
            o = next(o for o in got[key] if o["name"] == f"EMA {n} · 4H")
            assert D(o["price"]) == want and o["label"] == f"EMA {n} · 4H", (key, o)
            beyond = want > 88 if key == "stop" else want < 88
            assert bool(o.get("why")) != beyond, (key, o)
