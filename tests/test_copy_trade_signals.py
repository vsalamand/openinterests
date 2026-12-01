"""« COPY TRADE » OF A TRADE SIGNAL, ON THE REAL ORDER PATH (framing `openinterests-reviews/81-trading-intelligence/
DECISIONS-2026-11-30.md`: « Vivante n'est pas exécutable », O59 — « le contrôle avant envoi du serveur décide, jamais
l'affichage seul » —, « Copy trade — la préparation du ticket et la confirmation explicite de l'utilisateur sont
préservées (R8) »; Vincent, 2026-12-01: « … les écrans du Copy trade, à leur tête revue, dans le respect de R8 »).

The guarantees, each by its counter-case on the desk and the relay a signed account presses through (Mainnet's only
path: `OI_ACCOUNT_MODE=session`, no trader):
- « Copy trade » prepares the ticket and sends nothing: the user's own « Place order » is the only send;
- the server's pre-send control (`hypotheses_pass.pre_send`) judges the order at the press and again at the entry's own
  step — out of the zone, after a definitive end (written by a pass, or seen on the candles since), on a price or a
  candle not read, outside the published universes, on another side: refused, nothing prepared, nothing signed;
- the display authorises nothing: a page's origin naming another signal, or a forged bound, passes nothing;
- a manual trade is never judged by it, and no trade writes anything to the engine's registry or views."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.app import signal_card
from openinterests.ideas import hypotheses as hx
from openinterests.ideas import hypotheses_pass as hp
from openinterests.orders import manual
from openinterests.orders import state as ST
from tests import signal_scene as sc
from tests.test_asset_page import scene
from tests.test_orders_desk import B, _as_b, _enabled, _signed_in
from tests.test_signed_requote import _press
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _now(s) -> int:
    return int(s.desk.clock() * 1000)


def _copied(tmp_path, monkeypatch, *, write=None, **reads):
    """A signed account, a Ready AVAX signal written by the pass, its card's « Copy trade » pressed (the change the page
    posts), the ticket quoted: `(scene, quote, identity, the calls of the server's reads)`."""
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    now = _now(s)
    ident = sc.write(s.root, now, **(write or {}))
    seen = sc.reads(monkeypatch, s.desk, now, **reads)
    sig = signal_card.read(s.root, "AVAX", now_ms=now)
    assert sig is not None and sig["state"] == hx.READY
    _as_b(s, s.desk.prepare, "AVAX", signal_card.plan_of(sig))
    v = _as_b(s, s.desk.asset_view, "AVAX")
    q = v["state"]["figures"]["quote"]
    assert q["limit_px"] == "10.6"                     # the zone's worst price, the bound
    return s, q, ident, seen


def _nothing_sent(s) -> bool:
    return s.hl.sent == [] and ST.State(s.root, B, "testnet").sequence() is None


def test_copy_trade_prepares_the_ticket_and_sends_nothing(tmp_path, monkeypatch, sdk_types):
    s, q, ident, seen = _copied(tmp_path, monkeypatch)
    d = _as_b(s, manual.draft, s.root, "AVAX")
    assert (d["direction"], d["kind"], d["entry"], d["stop"], d["target"], d["bound"]) == (
        "long", "limit", "10.6", "9.8", "11.6", "10.6")
    assert d["origin"] == {"signal": ident, "system": "break-bounce"}
    #: R8: prepared, quoted, shown — nothing signed, nothing sent, no sequence; the pre-send reads not even made
    assert _nothing_sent(s) and seen == []


def test_in_zone_the_users_press_passes_the_pre_send_control(tmp_path, monkeypatch, sdk_types):
    s, q, _ident, seen = _copied(tmp_path, monkeypatch)
    status, out, _h = _press(s, q["id"])
    assert status == 200 and out.get("id"), out
    assert seen and seen[0][0] == "AVAX"               # the server read the signal's prices itself
    assert s.hl.sent == []                             # its first step prepared; signed by the browser, not here
    #: AND AT THE ENTRY'S OWN STEP, AGAIN
    assert _as_b(s, s.desk.entry_still, "AVAX", q["id"]) == ""
    assert len(seen) == 2


@pytest.mark.parametrize("mark,why", (("10.3", "out of zone, toward the stop"),
                                      ("10.7", "out of zone, toward the target")))
def test_out_of_the_zone_the_press_is_refused_nothing_sent(tmp_path, monkeypatch, sdk_types, mark, why):
    s, q, _ident, _seen = _copied(tmp_path, monkeypatch, mark=mark)
    assert _press(s, q["id"])[:2] == (409, {"say": f"Not placed — {why}"})
    assert _nothing_sent(s)


def test_the_price_leaving_the_zone_after_the_press_refuses_the_entry_s_own_step(tmp_path, monkeypatch, sdk_types):
    s, q, _ident, _seen = _copied(tmp_path, monkeypatch)
    assert _press(s, q["id"])[0] == 200
    sc.reads(monkeypatch, s.desk, _now(s), mark="10.3")
    assert _as_b(s, s.desk.entry_still, "AVAX", q["id"]) == "Not placed — out of zone, toward the stop"


@pytest.mark.parametrize("reason", (hx.STOP, hx.LATE, hx.TARGET, hx.INVALIDATED, hx.VALIDITY))
def test_after_a_definitive_end_written_by_a_pass_it_is_refused_whatever_the_price(tmp_path, monkeypatch, sdk_types,
                                                                                    reason):
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    now = _now(s)
    ident = sc.write(s.root, now)
    sig = signal_card.read(s.root, "AVAX", now_ms=now)
    _as_b(s, s.desk.prepare, "AVAX", signal_card.plan_of(sig))
    q = _as_b(s, s.desk.asset_view, "AVAX")["state"]["figures"]["quote"]
    #: THE PASS ENDS IT AFTER THE TICKET WAS QUOTED (its card then gone: the page left open still holds the quote)
    sc.write(s.root, now, ended=reason)
    sc.reads(monkeypatch, s.desk, now)
    assert _press(s, q["id"])[:2] == (409, {"say": f"Not placed — the idea ended: {reason}"})
    assert _nothing_sent(s) and signal_card.read(s.root, "AVAX", now_ms=now) is None and ident


@pytest.mark.parametrize("touch,end", (({"l": "9.7"}, hx.STOP), ({"h": "10.7"}, hx.LATE), ({"h": "11.7"}, hx.LATE)))
def test_an_end_on_the_candles_since_the_last_pass_is_refused(tmp_path, monkeypatch, sdk_types, touch, end):
    """Not yet in the registry: the hourly candles the server reads decide (a stop touched, the far edge passed)."""
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    now = _now(s)
    sc.write(s.root, now)
    sc.reads(monkeypatch, s.desk, now, touch_at=now // hx.H * hx.H - hx.H, touch=touch)
    sig = signal_card.read(s.root, "AVAX", now_ms=now)
    _as_b(s, s.desk.prepare, "AVAX", signal_card.plan_of(sig))
    q = _as_b(s, s.desk.asset_view, "AVAX")["state"]["figures"]["quote"]
    got = _press(s, q["id"])
    assert got[0] == 409 and got[1]["say"] == f"Not placed — the idea ended: {end}", got
    assert _nothing_sent(s)


@pytest.mark.parametrize("case", ("price not read", "reads failed", "an hour missing"))
def test_a_missing_datum_refuses_never_assumed_fine(tmp_path, monkeypatch, sdk_types, case):
    kw = {"price not read": {"mark": None}, "reads failed": {"fail": True}}.get(case, {})
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    now = _now(s)
    if case == "an hour missing":
        kw = {"missing": (now // hx.H * hx.H - hx.H,)}
    sc.write(s.root, now)
    sc.reads(monkeypatch, s.desk, now, **kw)
    _as_b(s, s.desk.prepare, "AVAX", signal_card.plan_of(signal_card.read(s.root, "AVAX", now_ms=now)))
    q = _as_b(s, s.desk.asset_view, "AVAX")["state"]["figures"]["quote"]
    status, out, _h = _press(s, q["id"])
    assert status == 409 and out["say"].startswith("Not placed — not read"), out
    assert _nothing_sent(s)


@pytest.mark.parametrize("universe", ("Stocks", "Indices", None))
def test_outside_the_published_universes_it_is_refused(tmp_path, monkeypatch, sdk_types, universe):
    """O68: no card is shown for it (`signal_card.read`); a page that posts its origin all the same is refused."""
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    now = _now(s)
    ident = sc.write(s.root, now, universe=universe)
    sc.reads(monkeypatch, s.desk, now)
    assert signal_card.read(s.root, "AVAX", now_ms=now) is None
    _as_b(s, s.desk.prepare, "AVAX", {"direction": "long", "kind": "limit", "entry": "10.6", "bound": "10.6",
                                      "stop": "10.0", "target": "11.6",
                                      "origin": {"signal": ident, "system": "break-bounce"}})
    q = _as_b(s, s.desk.asset_view, "AVAX")["state"]["figures"].get("quote")
    #: THE BOUND NOT HELD BY THE SERVER (`signal_bound`: not published): the limit above the ask is the ticket's refusal
    assert q is None
    assert hp.signal_bound(s.root, "AVAX", ident, "long") is None


def test_a_page_s_origin_naming_another_signal_or_side_passes_nothing(tmp_path, monkeypatch, sdk_types):
    """The display authorises nothing: the origin is the page's — the server reads the registry and decides."""
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    now = _now(s)
    ident = sc.write(s.root, now)
    sc.reads(monkeypatch, s.desk, now)
    forged = ident.replace(":long:", ":short:")
    assert hp.signal_bound(s.root, "AVAX", forged, "long") is None
    assert hp.signal_bound(s.root, "AVAX", ident, "short") is None
    assert hp.signal_bound(s.root, "BTC", ident, "long") is None
    #: A RESTING LIMIT (under the ask: no bound needed) NAMING A SIGNAL THAT IS NOT A READY: refused at the press
    _as_b(s, s.desk.prepare, "AVAX", {"direction": "long", "kind": "limit", "entry": "10.4", "stop": "10.0",
                                      "target": "11.6", "origin": {"signal": forged, "system": "break-bounce"}})
    q = _as_b(s, s.desk.asset_view, "AVAX")["state"]["figures"]["quote"]
    status, out, _h = _press(s, q["id"])
    #: refused by the control's first reason (no signal line for it: never inside the published perimeter, O68)
    assert status == 409 and out["say"].startswith("Not placed — "), out
    assert _nothing_sent(s)


def test_another_side_than_the_signal_s_is_refused(tmp_path, monkeypatch, sdk_types):
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    now = _now(s)
    ident = sc.write(s.root, now)
    sc.reads(monkeypatch, s.desk, now)
    d = {"direction": "long", "kind": "limit", "entry": "10.4", "stop": "10.0", "target": "11.6",
         "origin": {"signal": ident, "system": "break-bounce"}}
    _as_b(s, s.desk.prepare, "AVAX", d)
    #: the draft's side changed by a page in the same change as the origin (a side change drops an origin it holds)
    import json
    p = _as_b(s, manual.draft_path, s.root, "AVAX")
    got = json.loads(p.read_text())
    got.update(direction="short", stop="11", target="9", entry="10.8")
    p.write_text(json.dumps(got))
    q = _as_b(s, s.desk.asset_view, "AVAX")["state"]["figures"]["quote"]
    assert _press(s, q["id"])[:2] == (409, {"say": "Not placed — not the signal's side"})


def test_a_manual_trade_is_never_judged_by_the_signal_s_control(tmp_path, monkeypatch, sdk_types):
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    now = _now(s)
    sc.write(s.root, now)
    monkeypatch.setattr(hp, "pre_send", lambda *a, **k: pytest.fail("a manual trade judged by the signal's control"))
    _as_b(s, s.desk.prepare, "AVAX", {"kind": "limit", "entry": "10.4", "stop": "10", "target": "12"})
    q = _as_b(s, s.desk.asset_view, "AVAX")["state"]["figures"]["quote"]
    assert _press(s, q["id"])[0] == 200


def test_no_trade_writes_to_the_engine_s_registry_or_views(tmp_path, monkeypatch, sdk_types):
    """« Un trade manuel anticipé ne contamine pas les résultats théoriques »: a manual trade during the Watching, a
    « Copy trade » pressed — the registry and the views byte for byte."""
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    now = _now(s)
    sc.write(s.root, now, state="watching")
    before = (sc.registry_bytes(s.root), sc.views_json(s.root))
    _as_b(s, s.desk.prepare, "AVAX", {"kind": "limit", "entry": "10.4", "stop": "10", "target": "12"})
    q = _as_b(s, s.desk.asset_view, "AVAX")["state"]["figures"]["quote"]
    assert _press(s, q["id"])[0] == 200
    assert (sc.registry_bytes(s.root), sc.views_json(s.root)) == before


def test_an_origin_is_a_known_shape_or_refused():
    ok = {"signal": "xyz:GOLD:long:break:1795276800000", "system": "break-bounce"}
    assert manual._origin(ok) == ok
    for bad in ({**ok, "system": "other"}, {**ok, "extra": 1}, {"signal": "GOLD"}, {**ok, "signal": "a:b:up:break:1"},
                {**ok, "signal": 3}):
        with pytest.raises(manual.Refused):
            manual._origin(bad)


def test_the_unsigned_path_judges_a_signal_s_order_too(tmp_path, monkeypatch, sdk_types):
    """The trader's own path (« single » mode, never Mainnet's): the press is judged before anything is approved."""
    s = scene(tmp_path)
    now = _now(s)
    sc.write(s.root, now)
    sc.reads(monkeypatch, s.desk, now, mark="10.3")
    s.desk.prepare("AVAX", signal_card.plan_of(signal_card.read(s.root, "AVAX", now_ms=now)))
    st = s.desk.asset("AVAX")
    q = (st.get("figures") or {}).get("quote")
    assert q is not None, st
    got = s.desk.place("AVAX", q["id"])
    assert got["ok"] is False and got["say"] == "Not placed — out of zone, toward the stop"
    assert got["state"].get("plan_id") is None
