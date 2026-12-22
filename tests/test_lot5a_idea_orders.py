"""LOT 5a, THE ORDER BORN FROM AN IDEA (framing 61 §5.2, §5.5, §5.7, C1; ratified by Vincent 2026-11-14).

- « Use this plan » records with the idea's origin, immutably, its validity end, its Stop and Target and the network
  that judges it; the order ends at the idea's end — the remainder cancelled by the trader, said once, what filled kept
  as a managed position. Ticket edits, a modify on the book and a restart never move that end. A free trade, and an
  order prepared before the rule (an origin without an end), keep the order without end.
- The Target touched while the entry still fills: the remainder is cancelled in the same cycle and the Target covers the
  whole remaining position at the same price — one sale on the book, placed again after a restart. A remainder under
  Hyperliquid's minimum gets no Target: an alert, the stop stays.
- The ticket of an idea says « Limit · until <time> » and its two ⓘ; a free trade keeps « Good till cancelled »."""
from __future__ import annotations

import html
import os
from datetime import datetime, timezone
from decimal import Decimal as D

import pytest

from openinterests.orders import manual
from openinterests.ideas import recommendations as recs
from openinterests.app import idea_card
from openinterests.app import ui
from tests.test_asset_page import browser, scene  # noqa: F401 — the browser fixture
from tests.test_ideas_asset import _idea
from tests.test_trader_modify import _ask
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

H = 3_600_000
ENDED, TOUCHED = "the idea ended", "the Target was reached while the entry filled"
NEW_KEYS = ("valid_until_ms", "stop", "target", "network")


def _plan(s, short=False, hours=10):
    """« Use this plan » of an AVAX idea ending `hours` from now — long 10.2 · 10 · 12, short 10.8 · 11 · 9 (mark 10.5)."""
    p = {"entry": "10.8", "stop": "11", "target": "9", "r": "2"} if short else \
        {"entry": "10.2", "stop": "10", "target": "12", "r": "2"}
    return idea_card.plan_of(_idea("short" if short else "long", coin="AVAX", id="spot-bid-breakout-AVAX-1",
                                   name="Spot bid · Breakout", strategy="spot-bid-breakout", plan=p,
                                   valid_until_ms=s.now_ms() + hours * H))


def _placed(s, plan, *edits):
    assert s.desk.prepare("AVAX", plan)["ok"]
    for e in edits:                                     # the ticket edited before Place order
        assert s.desk.prepare("AVAX", e)["ok"]
    st = s.desk.approve_asset("AVAX")["state"]
    assert s.desk.press(st["plan_id"], "confirm", quote_at=st["quote"]["id"])["ok"]
    s.tn.cycle(dt=2)
    s.tn.cycle()
    [entry] = [o for o in s.tn.book.resting.values() if not o["reduce_only"] and o["coin"] == "AVAX"]
    return st["plan_id"], entry["cloid"]


def _rests(s, cloid):
    return any(o["cloid"] == cloid for o in s.tn.book.resting.values())


def _cancels(s):
    return [l["why"] for l in s.log("entry_cancel")]


def _sales(s):
    return [o for o in s.tn.book.resting.values() if o["coin"] == "AVAX" and o["reduce_only"] and o["trigger"] is None]


def _stops(s):
    return [o for o in s.tn.book.resting.values() if o["coin"] == "AVAX" and o["trigger"] is not None
            and o.get("parent") is None]


def _cycles(s, n=3, dt=11):
    for _ in range(n):
        s.tn.cycle(dt=dt)


# -- the order ends with its idea --------------------------------------------------------------------------------

@pytest.mark.parametrize("short", [False, True])
def test_the_order_born_from_an_idea_is_cancelled_at_the_idea_s_end_said_once(tmp_path, sdk_types, short):
    s = scene(tmp_path)
    _pid, entry = _placed(s, _plan(s, short, hours=1))
    s.tn.cycle(dt=1800)
    assert _rests(s, entry) and _cancels(s) == []
    s.tn.cycle(dt=1800)                                 # the idea's end passed
    _cycles(s)
    assert _cancels(s) == [ENDED] and not _rests(s, entry) and s.held() == 0


@pytest.mark.parametrize("short", [False, True])
def test_what_filled_before_the_end_stays_a_managed_position_with_its_stop_and_target(tmp_path, sdk_types, short):
    s = scene(tmp_path)
    _pid, entry = _placed(s, _plan(s, short, hours=1))
    s.tn.book.fill_part(entry, 100)
    _cycles(s, 2)
    s.tn.cycle(dt=3600)
    _cycles(s)
    assert _cancels(s) == [ENDED] and not _rests(s, entry)
    _cycles(s, 3, dt=3600)                              # never closed by the idea's end
    assert s.held() == (-100 if short else 100)
    assert [D(str(o["sz"])) for o in _stops(s)] == [100]
    assert [(D(str(o["sz"])), D(str(o["limit"]))) for o in _sales(s)] == [(100, D(9 if short else 12))]


def test_the_end_holds_through_a_ticket_edit_a_book_modify_and_a_restart(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan = _plan(s, hours=2)
    pid, entry = _placed(s, plan, {"stop": "9.9"})      # the ticket's stop changed before Place order
    [m] = manual.read(s.root)
    end = plan["origin"]["valid_until_ms"]
    assert {k: m["idea"][k] for k in NEW_KEYS} == {"valid_until_ms": end, "stop": "10", "target": "12",
                                                   "network": "mainnet"}
    assert m["stop"] == "9.9"                           # the trade's own level, apart from the idea's
    _ask(s, pid, stop="9.8", quantity="125")            # modified on the book
    s.tn.cycle()
    assert s.log("entry_modified")
    s.tn.restart()
    _cycles(s)
    assert _rests(s, entry) and _cancels(s) == []
    plan_now = recs.as_plan(m, s.now_ms(), recs.events_of(s.root, m["id"]))
    assert plan_now["idea_end_ms"] == end and D(plan_now["initial_stop"]) == D("9.8")
    s.tn.cycle(dt=2 * 3600)
    _cycles(s)
    assert _cancels(s) == [ENDED] and not _rests(s, entry)


@pytest.mark.parametrize("which", ["free", "before"])
def test_a_free_trade_and_an_order_prepared_before_the_rule_keep_no_end(tmp_path, sdk_types, which):
    s = scene(tmp_path)
    plan = _plan(s, hours=1)
    if which == "free":
        plan = {k: v for k, v in plan.items() if k != "origin"}
    else:                                               # an origin written before this lot: no end recorded
        plan = dict(plan, origin={k: v for k, v in plan["origin"].items() if k not in NEW_KEYS})
    _pid, entry = _placed(s, plan)
    assert recs.as_plan(manual.read(s.root)[0]).get("idea_end_ms") is None
    _cycles(s, 3, dt=86_400)
    assert _rests(s, entry) and _cancels(s) == []


def test_an_idea_s_end_is_a_whole_instant_or_refused(tmp_path):
    o = dict(_plan(scene(tmp_path))["origin"])
    for bad in ("soon", None, True, o["close_ms"]):
        with pytest.raises(manual.Refused):
            manual.save_draft(tmp_path, "AVAX", {"origin": dict(o, valid_until_ms=bad)}, now_ms=1)


# -- the Target touched while the entry still fills ----------------------------------------------------------------

def _target_partly(tmp_path, short):
    s = scene(tmp_path)
    _pid, entry = _placed(s, _plan(s, short, hours=10))
    s.tn.book.fill_part(entry, 100)
    _cycles(s, 2)
    [sale] = _sales(s)
    assert D(str(sale["sz"])) == 100
    s.tn.book.cancel_noop.add(entry)                    # the remainder's cancel takes effect later
    return s, entry, sale


@pytest.mark.parametrize("short", [False, True])
def test_the_target_touched_cancels_the_remainder_and_covers_the_whole_position_at_the_same_price(
        tmp_path, sdk_types, short):
    s, entry, sale = _target_partly(tmp_path, short)
    price = D(str(sale["limit"]))
    s.tn.book.fill_part(sale["cloid"], 40)              # the Target executes in part, the entry still rests
    s.tn.cycle()
    assert _cancels(s) == [TOUCHED]                     # in the same cycle
    assert any(c["verb"] == "cancel" and c["cloid"] == entry for c in s.tn.book.calls)
    s.tn.book.fill_part(entry, 4)                       # four units more before the cancel takes effect
    _cycles(s)
    assert abs(s.held()) == 64
    assert [(D(str(o["sz"])), D(str(o["limit"]))) for o in _sales(s)] == [(64, price)]
    s.tn.book.cancel_noop.discard(entry)                # the remainder's cancel takes effect: the entry ends
    _cycles(s, 2, dt=61)
    assert not _rests(s, entry) and s.log("entry_end")
    s.tn.book.cancel("AVAX", _sales(s)[0]["cloid"])     # the sale gone from the book, the trader restarted
    s.tn.restart()
    _cycles(s)
    assert [(D(str(o["sz"])), D(str(o["limit"]))) for o in _sales(s)] == [(64, price)]
    assert sum(D(str(o["sz"])) for o in _stops(s)) >= 64


@pytest.mark.parametrize("short", [False, True])
def test_the_target_then_the_entry_s_end_between_two_passes_still_cover_the_whole_position(tmp_path, sdk_types, short):
    """By the exchange's chronology, not the order the trader reads them (Codex, 2026-11-14): the sale executed in part,
    then the entry filled to its end, both before the next pass — one sale covers the whole position, also after a
    restart."""
    s, entry, sale = _target_partly(tmp_path, short)
    price = D(str(sale["limit"]))
    s.tn.book.fill_part(sale["cloid"], 40)              # the Target executes in part, the entry still rests …
    s.tn.book.fill_part(entry, 150)                     # … then fills to its end: 210 held
    _cycles(s)
    assert s.log("entry_end") and s.log("target_touched") and abs(s.held()) == 210
    assert [(D(str(o["sz"])), D(str(o["limit"]))) for o in _sales(s)] == [(210, price)]
    s.tn.book.cancel("AVAX", _sales(s)[0]["cloid"])     # the sale gone from the book, the trader restarted
    s.tn.restart()
    _cycles(s)
    assert [(D(str(o["sz"])), D(str(o["limit"]))) for o in _sales(s)] == [(210, price)]


def test_the_target_touched_written_holds_after_the_remainder_s_cancel_and_a_restart(tmp_path, sdk_types):
    """The entry ended by the remainder's cancel, then the exchange's fills no longer served (its window rolled): only
    the line written says the Target was touched while it filled — the sale is placed again after a restart."""
    s, entry, sale = _target_partly(tmp_path, False)
    price = D(str(sale["limit"]))
    s.tn.book.fill_part(sale["cloid"], 40)
    s.tn.cycle()
    s.tn.book.cancel_noop.discard(entry)                # the remainder's cancel takes effect: the entry ends
    _cycles(s, 2, dt=61)
    assert s.log("entry_end") and abs(s.held()) == 60
    s.tn.book.cancel("AVAX", _sales(s)[0]["cloid"])
    s.tn.restart()
    s.tn.book.fills = [f for f in s.tn.book.fills if f["oid"] not in {o["oid"] for o in s.tn.trader.ex.orders().values()
                                                                       if o.get("kind") == "take_profit"}]
    _cycles(s)
    assert [(D(str(o["sz"])), D(str(o["limit"]))) for o in _sales(s)] == [(60, price)]


def _cancelled_at_the_exchange(s, entry):
    s.tn.book.cancel_noop.discard(entry)
    s.tn.book.cancel("AVAX", entry)


@pytest.mark.parametrize("short", [False, True])
def test_the_target_then_the_remainder_s_cancel_between_two_passes_still_cover_the_whole_position(
        tmp_path, sdk_types, short):
    """An entry ended by a cancel ends when its end is seen (Codex, 2026-11-14): the sale executed in part after the
    entry's last fill, then the remainder cancelled, both before the next pass — the Target was touched while it filled;
    the sale gone, it is placed again for the whole remaining position, also after a restart."""
    s, entry, sale = _target_partly(tmp_path, short)
    price = D(str(sale["limit"]))
    s.tn.book.fill_part(sale["cloid"], 40)
    _cancelled_at_the_exchange(s, entry)
    _cycles(s)
    assert s.log("entry_end") and s.log("target_touched") and abs(s.held()) == 60
    for restart in (False, True):
        s.tn.book.cancel("AVAX", _sales(s)[0]["cloid"])
        if restart:
            s.tn.restart()
        _cycles(s)
        assert [(D(str(o["sz"])), D(str(o["limit"]))) for o in _sales(s)] == [(60, price)]


def test_the_remainder_s_cancel_seen_then_the_target_keep_today_s_rule(tmp_path, sdk_types):
    """Control: the entry's end by a cancel seen first, then the sale executed in part — never replaced."""
    s, entry, sale = _target_partly(tmp_path, False)
    _cancelled_at_the_exchange(s, entry)
    _cycles(s)
    assert s.log("entry_end")
    s.tn.book.fill_part(sale["cloid"], 40)
    _cycles(s)
    s.tn.book.cancel("AVAX", sale["cloid"])
    _cycles(s)
    assert _sales(s) == [] and not s.log("target_touched")


def test_the_entry_s_end_then_the_target_between_two_passes_keep_today_s_rule(tmp_path, sdk_types):
    """Control: the entry filled to its end first, then the sale executed in part — never replaced (today's rule)."""
    s, entry, sale = _target_partly(tmp_path, False)
    s.tn.book.fill_part(entry, 150)
    s.tn.book.fill_part(sale["cloid"], 40)
    _cycles(s)
    assert [D(str(o["sz"])) for o in _sales(s)] == [60] and not s.log("target_touched")


def test_without_the_target_touched_a_sale_executed_is_never_replaced(tmp_path, sdk_types):
    """Control: the entry ended first (filled whole), the Target executed in part — the sale left rests as it is, and
    gone from the book it is not placed again (today's rule, unchanged)."""
    s = scene(tmp_path)
    _pid, entry = _placed(s, _plan(s, hours=10))
    s.tn.book.fill_part(entry, 250)
    _cycles(s, 2)
    [sale] = _sales(s)
    s.tn.book.fill_part(sale["cloid"], 40)
    _cycles(s)
    assert [D(str(o["sz"])) for o in _sales(s)] == [210] and _cancels(s) == []
    s.tn.book.cancel("AVAX", sale["cloid"])
    _cycles(s)
    assert _sales(s) == [] and not s.log("target_touched")


def test_a_remainder_under_hyperliquid_s_minimum_gets_no_target_an_alert_and_keeps_its_stop(tmp_path, sdk_types):
    s, entry, sale = _target_partly(tmp_path, False)
    s.tn.book.fill_part(sale["cloid"], "99.5")          # 0.5 left on the sale
    s.tn.cycle()
    s.tn.book.fill_part(entry, "0.25")                  # 0.75 held: $9 at the Target, under $10
    _cycles(s, 4)
    assert _sales(s) == [] and s.held() == D("0.75")
    said = [html.unescape(m) for m in s.tn.sent if "Target not placed" in html.unescape(m)]
    assert len(said) == 1 and "Target not placed: under Hyperliquid's minimum" in said[0]
    assert sum(D(str(o["sz"])) for o in _stops(s)) >= D("0.75")


# -- the ticket (C1, the default entry) -------------------------------------------------------------------------

ORDER_TIP = "Cancelled at the end of the idea · not while the app is stopped"
STOP_TIP = "With the order · a partial fill is protected by the app, not while it is stopped"


def _row(page, name):
    panel = page.split('id="oiprep"')[1].split('<div class="bact">')[0]
    #: ITS ⓘ BESIDE ITS NAME (review 85's next lot: never before the figure)
    return panel.split(f"<span>{name}")[1].split('<div class="hr')[0]


def test_the_ticket_of_an_idea_says_until_its_end_with_its_two_infos(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan = _plan(s, hours=10)
    s.desk.prepare("AVAX", plan)
    page = s.desk.asset_page("avax")
    end = plan["origin"]["valid_until_ms"]
    shown = datetime.fromtimestamp(end / 1000, timezone.utc).astimezone(ui.PARIS).strftime("%a %H:%M")
    #: NO ORDER ROW (Vincent, 2026-12-08, framing 88 §6: « le type d'ordre, pas besoin d'avoir ici »; its duration shown
    #: nowhere); NO ⓘ BESIDE THE STOP (framing 88, C17, « Tu mets des i partout »)
    panel = page.split('id="oiprep"')[1].split('<div class="bact">')[0]
    assert "<span>Order" not in panel and ORDER_TIP not in page and f'data-at="{end}"' not in panel
    assert shown and "Good till cancelled" not in page
    #: THE LIMIT'S UNCOVERED CASE STILL NAMED BEFORE IT IS SENT (BETA-MAINNET-MANDATE §6.3): the Stop's one ⓘ, on a
    #: limit; a Market's none (framing 88, C17)
    assert ui.info(STOP_TIP) in _row(page, "Stop")
    s.desk.prepare("AVAX", dict(plan, kind="market"))
    market = s.desk.asset_page("avax")
    assert STOP_TIP not in market and 'class="oii"' not in _row(market, "Stop")


def test_the_ticket_of_a_free_trade_has_no_order_row(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "long", "kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    page = s.desk.asset_page("avax")
    assert "<span>Order" not in page and "Good till cancelled" not in page
    assert ORDER_TIP not in page and STOP_TIP not in page


def test_the_end_s_day_is_said_only_when_it_is_not_today():
    end = 1_790_000_000_000                             # Mon 16:13 in Paris
    assert ui.until(end, end - H) == f'<time data-at="{end}" data-f="hm">16:13</time>'
    assert ui.until(end, end - 20 * H) == f'<time data-at="{end}" data-f="dhm">Mon 16:13</time>'


@pytest.mark.render
@pytest.mark.parametrize("width", [1280, 400])
@pytest.mark.journey
def test_the_idea_ticket_s_rows_hold_on_one_line_its_stop_s_one_i_opens(tmp_path, sdk_types, browser, width):
    import re
    from tests.test_asset_page import Served
    s = scene(tmp_path)
    s.desk.prepare("AVAX", _plan(s, hours=10))
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": width, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    #: A LIMIT'S PRICE ROW « PRICE » (framing 106, lot 6)
    rows = {k: p.locator(f'#oiprep .hr:has(> span:text-is("{k}"))') for k in ("Price", "Stop")}
    h = {k: r.bounding_box()["height"] for k, r in rows.items()}
    assert h["Stop"] <= h["Price"] + 1, h                                         # no row wraps, its risk beside it
    assert p.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    if os.environ.get("OI_SHOTS"):                     # the designer's look, on demand
        p.locator("#oiprep").screenshot(path=os.path.join(os.environ["OI_SHOTS"], f"idea-ticket-{width}.png"))
    #: ITS ONE ⓘ, THE STOP'S, ON AN IDEA'S LIMIT (BETA-MAINNET-MANDATE §6.3); none other (framing 88, C17)
    assert p.locator("#oiprep .oii").count() == 1
    rows["Stop"].locator(".oii").click()
    assert p.get_by_text(STOP_TIP).is_visible()
    srv.server.shutdown()
