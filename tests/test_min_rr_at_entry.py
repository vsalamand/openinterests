"""A STRATEGY'S MINIMUM RR AT ENTRY (Vincent, 2026-10-16): an OPTIONAL risk rule of the strategy document,
`risk.min_rr_at_entry`, typed in the Builder's Risk section (« Minimum RR at entry »; empty = no control). A version
without it — every version saved before — is not controlled, and is never rewritten for it: setting it is a new
version. The engine writes it on the recommendation it issues; the plan view (`recommendations.as_plan`, `as_fiche`)
carries it to the approval service, the page and the trader; a former Momentum plan, whose version has none, is not
controlled.

ONE RULE, ONE FUNCTION (`entry_rr.rr_refusal`): the RR of an order at a price — to the Target over to the stop, the
maths of the RR the screens show (`ui.rr_now`) — compared with the minimum BEFORE ANY ROUNDING (1.99 is under 2,
though shown 2.0). It refuses where the stop and the Target refuse — the card, the Telegram press and the page beside
Approve (`telegram.approval_refusal`), the Testnet refusal and the trader at the send (`testnet.why_no_trade`), each
at the price it reads — and AT THE QUOTE'S EXACT LIMIT, the price the order is sent at (`quotes.quote` at Approve,
`quotes.sendable` at Confirm and at the send): a confirmed quote under the minimum is never sent, never modified.
« RR 1.78 under this strategy's minimum 2 », the RR to two decimals, cut, never rounded up to the minimum (Vincent,
2026-10-16: the reason's two decimals; every other screen keeps its RR's own rounding).
A Markets row under its minimum stays listed, greyed like a row Testnet cannot take."""
from __future__ import annotations

import html
import json
from decimal import Decimal as D

import pytest

from openinterests.research import recommendations as recs
from openinterests.research.momentum_breakout import entry_rr, quotes, ui
from openinterests.research.momentum_breakout import telegram as tg
from openinterests.research.momentum_breakout import testnet as tn
from openinterests.research.strategies import document as doc
from openinterests.research.strategies import editor as ed
from openinterests.research.strategies import edit_page, momentum, store, words
from tests.test_strategies_builder_v4 import page  # noqa: F401 — the Builder in a browser
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

T = "2026-10-16T10:00:00.000Z"


def plan(stop="100", target="120", minimum=None, short=False):
    return {"initial_stop": stop, "target": {"price": target}, **({"direction": "short"} if short else {}),
            **({"min_rr_at_entry": minimum} if minimum is not None else {})}


# -- the rule ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("short, stop, target, price", [
    (False, "100", "120", "110"), (False, "100", "120", "119.9"), (True, "120", "100", "110"), (True, "120", "100", "100.1")])
def test_no_minimum_no_control_at_any_price(short, stop, target, price):
    assert entry_rr.rr_refusal(plan(stop, target, short=short), price) is None


@pytest.mark.parametrize("short, stop, target", [(False, "100", "120"), (True, "120", "100")])
def test_under_the_minimum_before_rounding_refuses_though_shown_at_it(short, stop, target):
    """1.99 at the limit: the screens show RR 2.0; the minimum 2 refuses it, and says 1.99, never 2.0."""
    p = plan(stop, target, minimum="2", short=short)
    under = D("106.6833") if not short else D("113.3167")         # 13.3167 / 6.6833 = 1.9925…
    assert ui.rr_now(p, under) == D("2.0")
    assert entry_rr.rr_refusal(p, under) == "RR 1.99 under this strategy's minimum 2"
    at = D("106.6666666666") if not short else D("113.3333333334")  # 2.0000000…: at the minimum, taken
    assert entry_rr.rr_refusal(p, D(str(at))) is None
    assert entry_rr.rr_refusal(p, "105" if not short else "115") is None                    # RR 3
    #: exactly at the minimum: taken
    exact = plan(stop, "130" if not short else "90", minimum="2", short=short)
    assert entry_rr.rr_at(exact, "110") == 2 and entry_rr.rr_refusal(exact, "110") is None


def test_the_reason_reads_two_decimals_cut_and_the_minimum_as_typed():
    p = plan(minimum="2.50")
    assert entry_rr.rr_refusal(p, "107.5") == "RR 1.66 under this strategy's minimum 2.5"     # 12.5 / 7.5 = 1.666…
    assert entry_rr.is_rr_refusal("RR 1.66 under this strategy's minimum 2.5")
    assert not entry_rr.is_rr_refusal("the Testnet ask $1.0 is above the buy limit $0.9")
    assert not entry_rr.is_rr_refusal(None)


@pytest.mark.parametrize("short", [False, True])
def test_the_reason_never_rounds_up_to_the_minimum(short):
    """1.995 exactly: said 1.99, never the 2.00 it would round to; 0.5 exactly keeps its two decimals."""
    p = plan("100", "399.5", minimum="2") if not short else plan("400", "100.5", minimum="2", short=True)
    price = "200" if not short else "300"
    assert entry_rr.rr_at(p, price) == D("1.995")
    assert entry_rr.rr_refusal(p, price) == "RR 1.99 under this strategy's minimum 2"
    half = plan("100", "115", minimum="0.6") if not short else plan("120", "105", minimum="0.6", short=True)
    assert entry_rr.rr_refusal(half, "110") == "RR 0.50 under this strategy's minimum 0.6"


def test_past_the_stop_the_stop_s_own_refusal_decides():
    assert entry_rr.rr_refusal(plan(minimum="2"), "99") is None
    assert entry_rr.rr_refusal(plan(minimum="2", stop="120", target="100", short=True), "121") is None


def test_the_screens_rr_and_the_rule_are_one_maths():
    p = plan(minimum="1")
    for price in ("101", "105.5", "110", "113.37"):
        assert ui.rr_now(p, price) == entry_rr.rr_at(p, price).quantize(D("0.1"), rounding="ROUND_HALF_UP")


# -- the document, the Builder, the versions ----------------------------------------------------------------

def _doc(**risk):
    d = momentum.version(6)
    d["risk"] = dict(d["risk"], **risk)
    return d


def test_the_field_is_optional_and_any_positive_number():
    assert doc.validate(momentum.version(6)) == []
    assert doc.validate(_doc(min_rr_at_entry="2")) == []
    for bad in ("0", "-1", "abc"):
        assert any("min_rr_at_entry" in e for e in doc.validate(_doc(min_rr_at_entry=bad))), bad


def test_every_version_written_before_is_unchanged_and_uncontrolled(tmp_path):
    store.seed(tmp_path)
    for ident, v in store.running(tmp_path).items():
        d = store.load(tmp_path, ident, v)
        #: read as written: no field added, the fingerprint it was saved with, valid as it is
        assert "min_rr_at_entry" not in d["risk"] and doc.fingerprint(d) == d["sha256"]
        assert doc.validate({k: x for k, x in d.items() if k != "sha256"}) == []
    for v in momentum.versions():
        assert "min_rr_at_entry" not in v["risk"]
    #: the initial configurations in service carry none either
    from pathlib import Path
    configs = sorted((Path(__file__).resolve().parents[1] / "docs/strategies/configs").glob("*.json"))
    assert configs and all("min_rr_at_entry" not in json.loads(p.read_text())["risk"] for p in configs)


def test_the_builder_sets_it_on_a_draft_only_and_the_version_in_service_keeps_none(tmp_path):
    store.seed(tmp_path)
    e = ed.Editor(tmp_path, clock=lambda: 1_792_000_000)
    e.create("mine", "Mine")
    store.edit(tmp_path, "mine", rules=doc.rules(momentum.version(6)), now=T)
    store.save(tmp_path, "mine", now=T)
    store.activate(tmp_path, "mine", now=T)
    got = e.edit("mine", {"op": "risk", "field": "min_rr_at_entry", "value": "2"})
    assert got["draft"]["risk"]["min_rr_at_entry"] == "2" and got["draft"]["version"] == 2
    assert "min_rr_at_entry" not in store.load(tmp_path, "mine", 1)["risk"]
    assert store.running(tmp_path)["mine"] == 1                               # nothing activated
    assert "minimum RR at entry 2" in words.risk(got["draft"]) and "minimum RR" not in words.risk(
        store.load(tmp_path, "mine", 1))
    #: emptied: no control, the field gone from the draft
    got = e.edit("mine", {"op": "risk", "field": "min_rr_at_entry", "value": ""})
    assert "min_rr_at_entry" not in got["draft"]["risk"]
    with pytest.raises(ed.Refused, match="Minimum RR at entry"):
        e.edit("mine", {"op": "risk", "field": "min_rr_at_entry", "value": "0"})
    e.edit("mine", {"op": "risk", "field": "min_rr_at_entry", "value": "1.5"})
    v2 = store.save(tmp_path, "mine", now=T)
    assert v2["version"] == 2 and v2["risk"]["min_rr_at_entry"] == "1.5"
    assert store.running(tmp_path)["mine"] == 1


def test_the_builder_s_risk_section_has_the_row():
    [row] = [r for r in edit_page.RISK if r[0] == "min_rr_at_entry"]
    assert row[1:3] == ["Minimum RR at entry", "number"]


@pytest.mark.render
@pytest.mark.parametrize("page", [400, 1280], indirect=True)
def test_the_builder_types_it_into_the_draft_and_empties_it(page):
    from tests.test_strategies_builder_v4 import closed, draft, sec
    p, root, _width = page
    row = '#brisk [data-row="min_rr_at_entry"]'
    sec(p, "risk")
    assert p.locator(row).inner_text().split("\n")[:2] == ["Minimum RR at entry", "Off"]
    p.click(row)
    assert p.input_value("#blayer [data-num=v]") == ""                                  # typed empty, never « null »
    p.fill("#blayer [data-num=v]", "2")
    p.click("#blayer [data-sa='1']")
    closed(p)
    assert draft(root)["risk"]["min_rr_at_entry"] == "2" and "Off" not in p.locator(row).inner_text()
    assert "min_rr_at_entry" not in store.load(root, momentum.ID, 6)["risk"]          # the version: untouched
    p.click(row)
    p.fill("#blayer [data-num=v]", "")
    p.click("#blayer [data-sa='1']")
    closed(p)
    assert "min_rr_at_entry" not in draft(root)["risk"] and "Off" in p.locator(row).inner_text()


# -- carried: the record, the plan view, the page's fiche ---------------------------------------------------

def a_rec(**risk):
    from tests.test_recommendations_trader import a_rec as base
    r = base(0)
    r["risk"] = dict(r["risk"], **risk)
    return r


def test_the_plan_view_and_the_page_carry_it_and_none_when_absent():
    assert recs.as_plan(a_rec(min_rr_at_entry="2"))["min_rr_at_entry"] == "2"
    assert recs.as_fiche(a_rec(min_rr_at_entry="2"))["min_rr_at_entry"] == "2"
    assert "min_rr_at_entry" not in recs.as_plan(a_rec()) and "min_rr_at_entry" not in recs.as_fiche(a_rec())


def test_the_engine_writes_the_version_s_minimum_on_its_recommendation(tmp_path):
    from tests.test_strategies_engine import copy_of_momentum, run
    store.seed(tmp_path)
    (tmp_path / "capital.json").write_text(json.dumps({"reference_usd": "500", "set_at": "2026-10-02T10:00:00.000Z"}))
    store.deactivate(tmp_path, momentum.ID, now="2026-10-09T15:00:00.000Z")
    copy_of_momentum(tmp_path, "with", mutate=lambda r: r["risk"].update(min_rr_at_entry="1.5"))
    copy_of_momentum(tmp_path, "without")
    run(tmp_path)
    from openinterests.research.strategies import engine
    got = {r["strategy"]["id"]: r for r in engine.recommendations(tmp_path)}
    assert got["with"]["risk"]["min_rr_at_entry"] == "1.5"
    assert "min_rr_at_entry" not in got["without"]["risk"]


def test_a_former_momentum_plan_is_not_controlled():
    from tests.momentum_v3_example import v3_fiche
    f = v3_fiche()
    assert entry_rr.rr_refusal(f, "3.5") is None
    assert tg.approval_refusal(f, ("3.45", 0), testnet=True) is None


# -- where it refuses ---------------------------------------------------------------------------------------

#: the plan view of the recommendation below: stop 3.180, Target 3.620; at 3.45 RR 0.6296…, at the IOC limit 3.4569 0.589…
def view(minimum):
    return recs.as_plan(a_rec(**({"min_rr_at_entry": minimum} if minimum else {})))


@pytest.mark.parametrize("testnet", [False, True])
def test_the_card_the_press_and_the_page_refuse_at_the_price_they_read(testnet):
    assert tg.approval_refusal(view(None), ("3.45", 0), testnet=testnet) is None
    assert tg.approval_refusal(view("2"), ("3.45", 0), testnet=testnet) == "RR 0.62 under this strategy's minimum 2"
    assert tg.approval_refusal(view("0.6"), ("3.45", 0), testnet=testnet) is None              # 0.6296…
    #: the stop decides before it
    assert "stop" in tg.approval_refusal(view("2"), ("3.1", 0), testnet=testnet)


def test_a_short_s_card_refuses_too():
    p = dict(view("2"), direction="short", initial_stop="3.62", target={"price": "3.18", "kind": "x"},
             entry_window=dict(view("2")["entry_window"], max_price="3.3"))
    assert tg.approval_refusal(p, ("3.45", 0), testnet=True) == "RR 1.58 under this strategy's minimum 2"   # 0.27 / 0.17 = 1.588…


def test_testnet_s_refusal_and_the_send_check_say_it():
    kw = dict(positions=[], open_orders=[], undetermined=False, in_flight=[], listed=True)
    assert tn.why_no_trade(plan=view(None), mark="3.45", **kw) is None
    assert tn.why_no_trade(plan=view("2"), mark="3.45", **kw) == "RR 0.62 under this strategy's minimum 2"


def test_the_quote_is_refused_at_its_exact_limit_and_a_confirmed_one_is_not_sendable(tmp_path):
    from tests.profile_scene import set_profile
    from openinterests.research.momentum_breakout import profile
    set_profile(tmp_path, "10000")
    kw = dict(book="3.45", sz_decimals=0, free="100000", max_leverage=10)
    q, why = quotes.quote(profile.attach(tmp_path, view(None)), limit_px="3.5333", **kw)
    assert why == "" and q["limit_px"] == "3.4569"
    #: 0.6 at the price now (0.6296), 0.589 at the limit the order is sent at: refused, never another limit
    q2, why = quotes.quote(profile.attach(tmp_path, view("0.6")), limit_px="3.5333", **kw)
    assert q2 is None and why == "RR 0.58 under this strategy's minimum 0.6"
    assert quotes.sendable(q, profile.attach(tmp_path, view(None)), **kw) == ""
    assert quotes.sendable(q, profile.attach(tmp_path, view("0.6")), **kw) == "RR 0.58 under this strategy's minimum 0.6"


def test_the_telegram_card_says_it():
    from openinterests.research import recommendations_telegram as rt
    r = a_rec(min_rr_at_entry="2")
    card = html.unescape(rt._card(r, 7, price=("3.45", 1_792_000_000_000), off=None,
                                  testnet={"plan": recs.as_plan(r), "busy": None}))
    assert "⚠️ RR 0.62 under this strategy's minimum 2" in card
    plain = html.unescape(rt._card(a_rec(), 7, price=("3.45", 1_792_000_000_000), off=None,
                                   testnet={"plan": recs.as_plan(a_rec()), "busy": None}))
    assert "minimum" not in plain


# -- end to end: Telegram's press, the trader, the page -----------------------------------------------------

def _rewrite(s, **risk):
    s.r["risk"] = dict(s.r["risk"], **risk)
    (s.tn.sc.root / "recommendations" / f"{s.r['id']}.json").write_text(json.dumps(s.r))


def test_telegram_s_approve_shows_the_reason_and_nothing_is_sent(tmp_path, sdk_types):
    from openinterests.research.machine.l4 import registry
    from tests.test_recommendations_trader import RecTN
    s = RecTN(tmp_path)
    _rewrite(s, min_rr_at_entry="0.6")                    # passes at the price, not at the quote's limit
    s.tap("o", s.proposal()["message_id"])
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    got = s.tap("a", card)
    assert got["verdict"] != "confirmation_demandee" and "RR 0.58 under this strategy's minimum 0.6" in json.dumps(
        got, ensure_ascii=False)
    s.tn.cycle(dt=2)
    assert s.tn.orders(buy=True) == []


@pytest.mark.parametrize("minimum, why", [
    ("0.6", "RR 0.58 under this strategy's minimum 0.6 — confirm again"),     # the confirmed quote's limit
    ("2", "RR 0.62 under this strategy's minimum 2"),                          # Testnet's price already
])
def test_the_trader_sends_nothing_when_the_confirmed_quote_is_under(tmp_path, sdk_types, minimum, why):
    from tests.test_recommendations_trader import RecTN
    s = RecTN(tmp_path)
    s.confirm()                                            # confirmed without a minimum
    _rewrite(s, min_rr_at_entry=minimum)
    s.tn.cycle(dt=2)
    assert s.tn.orders(buy=True) == []
    assert why in [l["why"] for l in s.tn.log("no_trade")]


def _page_scene(tmp_path, minimum):
    from tests.test_parcours_common import Path_
    s = Path_(tmp_path)
    r = s.recs["other"]
    r["risk"] = dict(r["risk"], min_rr_at_entry=minimum)
    s.write(r)
    s.propose()
    return s, r


@pytest.mark.parametrize("minimum, said", [("2", "RR 0.62 under this strategy's minimum 2"),
                                           ("0.6", "RR 0.58 under this strategy's minimum 0.6")])
def test_the_page_says_not_takeable_and_why_beside_approve(tmp_path, sdk_types, minimum, said):
    s, r = _page_scene(tmp_path, minimum)
    st = s.desk().state(r["id"])
    assert st["panel"] == "to_decide" and st["refusal"] == said and st["block"] == said, st


def test_without_a_minimum_the_page_is_takeable(tmp_path, sdk_types):
    from tests.test_parcours_common import Path_
    s = Path_(tmp_path)
    s.propose()
    st = s.desk().state(s.recs["other"]["id"])
    assert st["refusal"] is None and st["block"] is None


@pytest.mark.render
def test_the_page_shows_it_and_approve_is_off(tmp_path, sdk_types, monkeypatch):
    from tests.test_rec_page_testnet_marks import _page_of, _render, _shown
    from openinterests.research.momentum_breakout import pages as mpages, web
    s, r = _page_scene(tmp_path, "2")
    monkeypatch.setenv("OI_MOMENTUM_DIR", str(s.tn.sc.root))
    monkeypatch.setenv("OI_APPROVAL_DIR", str(s.tn.sc.approval))
    monkeypatch.setattr(web, "testnet_marks", lambda **_: {"COINA": "3.45", "COINB": "3.45"})
    _live, files = _render(s, mpages.load_fiches(s.tn.sc.root), [])
    state = s.desk().state(r["id"])
    assert _shown(_page_of(s, files, r), state) == {
        "status": "Not takeable · RR 0.62 under this strategy's minimum 2", "approve": False}


# -- Markets ------------------------------------------------------------------------------------------------

def test_markets_lists_a_row_under_its_minimum_greyed():
    now_ms = 1_792_000_000_000
    rows = {}
    for minimum in (None, "2"):
        f = recs.as_fiche(a_rec(**({"min_rr_at_entry": minimum} if minimum else {})), now_ms=now_ms)
        body = ui.screener_body([f], scan=None, capture={"ctx": {"COINA": ["1000", "3.45", "3.45", "0", "1000000"]}},
                                testnet_marks={"COINA": "3.45"}, now_ms=now_ms)
        rows[minimum] = body
    assert "RR 0.6" in rows[None] and 'class="row grey"' not in rows[None]
    assert "RR 0.6" in rows["2"] and 'class="row grey"' in rows["2"]
