"""THE « NO END » MARKER OF A PROPOSAL IN THE CONTRACT'S FORM (Builder cadrage 42, § 2; independent review of the
Builder's closure, 2026-11-01): its `valid_until_ms` is `recommendations.NO_END_MS`, 1 January 2100 — a compatibility
convention, never a deadline. Every comparison of it with the clock stays true for it, so:

(a) time alone never ends such a proposal: only its events do (its Setup or its Confirmation failed, a newer Setup,
    its invalidation, its price past its stop or its Target, Dismiss — `tests/test_contract_ends.py`,
    `tests/test_conventions_without_a_field.py`, `tests/test_detection_confirmation_watching_page.py`);
(b) no deadline is shown anywhere: cards, lists, pages, Telegram, the sealed objective, the confirmation, the trader's
    cycle messages;
(c) the controls at send still hold on a proposal several days old: the price band at Approve, Confirm refused on
    figures not the ones shown, the order the trader sends read at its own instant.

Over the four journeys' scene (`tests/journey_scene.py`), every record in the contract's form before it is proposed."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.research import recommendations as recs
from openinterests.research import recommendations_telegram as rt
from tests.test_entry_choice_desk import OPTIONS
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture

DAY = 86_400
#: WHAT A DEADLINE OF 2100 WOULD READ AS, in any surface's words: the year, Paris's « 1 Jan 01:00 », « Valid until »
DEADLINE = re.compile(r"2100|1 Jan|01/01|[Vv]alid until|[Uu]ntil 1 |expires 2100")
#: ON THE SITE, the marker's own traces: the scene's former Momentum plan pages keep their real « Valid until 4 Oct »
MARKER = re.compile(r"2100|1 Jan|4102444800")


def _endless(r: dict) -> dict:
    return dict(r, ends={"contract": True, "fails": []}, valid_until_ms=recs.NO_END_MS,
                valid_until="2100-01-01T00:00:00.000Z")


@pytest.fixture
def ejs(tmp_path, sdk_types, monkeypatch):  # noqa: F811
    from tests import journey_scene as jsm
    hook = jsm.JourneyScene._hook

    def endless_then_hook(self):
        root = self.sc.root
        for r in recs.read(root):
            r = _endless(r)
            if r["id"] == self.ids["immediate"]:
                r["entry_options"] = {"at_ms": self.sc.t * 1000, "options": OPTIONS}
            recs.path_of(root, r["id"]).write_text(json.dumps(r))
        for w in recs.waiting(root):
            recs.write_waiting(root, _endless(w))
        hook(self)
    monkeypatch.setattr(jsm.JourneyScene, "_hook", endless_then_hook)
    js = jsm.JourneyScene(tmp_path)
    assert all(recs.endless(r) for r in recs.read(js.sc.root))
    return js


def _later(js, days: int) -> None:
    """The scene's clock `days` later, nothing else moved: the market where it was."""
    from tests.test_parcours_common import _capture
    js.sc.t += days * DAY
    _capture(js.sc.root, js.sc.t * 1000 - 30_000, COINA="3.45", COINB="3.45", COINC="3.45", COIND="3.45")
    js.cycle()                                           # the trader running at that instant, as in production


def _rec(js, key="immediate") -> dict:
    return json.loads(recs.path_of(js.sc.root, js.ids[key]).read_text())


# -- (a) time alone never ends it -------------------------------------------------------------------------------------

def test_thirty_days_later_every_comparison_of_the_marker_still_holds_it_open(ejs):
    """Each place that compares `valid_until_ms` with the clock (the review's list), 30 days after its issue."""
    from openinterests.research.momentum_breakout import pages
    from openinterests.research.strategies import engine
    root, rid = ejs.sc.root, ejs.ids["immediate"]
    later = (ejs.sc.t + 30 * DAY) * 1000
    r = _rec(ejs)
    assert rid in {x["id"] for x in recs.open_ones(root, later)}                         # recommendations.py:53
    assert recs.as_plan(r, later)["status"] == "active"                                   # recommendations.py:239
    assert rt._state(r, later) == "to decide"                                             # recommendations_telegram.py:283
    assert rt.again_refusal(r, [], decided=None, trades=[], now_ms=later, attempt="x") == rt.TO_DECIDE   # :809
    assert rid in {x["id"] for x in engine.live_recommendations(root, later)}             # engine.py:1019
    engine._expire(root, later)                                                           # engine.py:1151
    assert _rec(ejs)["status"] == "open"
    assert rid in {f["plan_id"] for f in pages.rec_fiches(root, ejs.sc.approval, later)}  # pages.py:856
    assert rid not in {f["plan_id"] for f in pages.rec_ended(root, ejs.sc.approval, later, set())
                       if f["entry_window"]["state"] == "expired"}                        # pages.py:958


def test_a_week_later_it_is_still_to_decide_and_approvable(ejs):
    _later(ejs, 7)
    rid = ejs.ids["immediate"]
    s = ejs.desk.state(rid)
    assert s["panel"] == "to_decide" and not s.get("refusal"), s.get("refusal")
    assert ejs.desk.press(rid, "approve")["ok"]


# -- (b) no deadline shown anywhere -----------------------------------------------------------------------------------

def _site_text(js) -> str:
    js.render()
    return "\n".join(p.read_text(errors="ignore") for p in Path(js.site).rglob("*.html"))


def test_no_deadline_on_any_page_card_or_message_from_proposal_to_resting_order(ejs):
    """Telegram (lists, cards, the trader's cycle), every page of the site, the sealed objective and the order type of
    each proposal — a limit chosen at the trade approved, confirmed and resting, three days old."""
    rid = ejs.ids["immediate"]
    _later(ejs, 3)
    assert ejs.desk.press(rid, "entry_choose", value="Fib 50 %")["ok"]
    out = ejs.desk.press(rid, "approve")
    assert out["ok"], out
    assert ejs.desk.press(rid, "confirm", quote_at=out["state"]["quote"]["id"])["ok"]
    ejs.cycle(2)
    assert ejs.s.tn.log("sent"), "the limit was not sent"
    from openinterests.research.machine.l4 import registry
    lines = [l for l in registry.read(ejs.sc.approval / "intentions.jsonl")["lines"] if l.get("event") == "proposée"]
    assert lines
    for p in lines:
        for field in ("objective", "order_type"):
            assert not DEADLINE.search(str(p.get(field, ""))), (p["intention_id"], field, p.get(field))
    texts = [ejs.sc.double.envoyes[m]["text"] if who == "service" else ejs.s.tn.sent[m] for who, m in ejs.arrivals]
    assert texts and not [t for t in texts if DEADLINE.search(t)]
    state = json.dumps(ejs.desk.state(rid), ensure_ascii=False)
    assert not DEADLINE.search(state) and "4102444800" not in state
    site = _site_text(ejs)
    assert not MARKER.search(site), MARKER.search(site).group(0)


def test_no_deadline_on_a_prepared_limit_resting_from_confirm(ejs):
    """A (a limit placed at Confirm): its page, its card and the trader's « Order resting » carry no « until »."""
    rid = ejs.ids["A"]
    _later(ejs, 2)
    out = ejs.desk.press(rid, "approve")
    assert out["ok"], out
    assert ejs.desk.press(rid, "confirm", quote_at=(out["state"].get("quote") or {}).get("id"))["ok"]
    ejs.cycle(2)
    [sent] = [l for l in ejs.s.tn.log("sent") if l.get("intention_id") == ejs.s.proposal(rid)["intention_id"]]
    assert "until_ms" not in sent
    state = ejs.desk.state(rid)
    assert not DEADLINE.search(json.dumps(state, ensure_ascii=False)) and not state.get("until_ms")
    texts = [ejs.s.tn.sent[m] for who, m in ejs.arrivals if who == "trader"]
    assert not [t for t in texts if DEADLINE.search(t)]
    assert not MARKER.search(_site_text(ejs))


# -- (c) the controls at send still hold, several days old ------------------------------------------------------------

def test_five_days_old_the_price_band_still_refuses_approve(ejs):
    """Testnet's price above the entry's maximum (≤ 3.4569): Approve refused for the price now, never for its age."""
    rid = ejs.ids["immediate"]
    _later(ejs, 5)
    ejs.s.tn.book.marks["COIND"] = D("3.60")
    ejs.s.tn.main.mids["COIND"] = "3.60"
    s = ejs.desk.state(rid)
    assert s["refusal"] and "expired" not in s["refusal"]
    assert not ejs.desk.press(rid, "approve")["ok"]


def test_five_days_old_confirm_on_figures_not_shown_is_refused(ejs):
    """Confirm submits exactly the figures Approve showed: a quote the page did not show is refused (`quote_at`)."""
    rid = ejs.ids["immediate"]
    _later(ejs, 5)
    out = ejs.desk.press(rid, "approve")
    assert out["ok"], out
    got = ejs.desk.press(rid, "confirm", quote_at="not-the-one-shown")
    assert not got["ok"]
    assert not ejs.s.tn.log("sent")


def test_five_days_old_the_limit_chosen_is_recomputed_on_the_engine_close_never_frozen_at_issue(ejs):
    """The limits are priced again at each close (#1128): an entry chosen reads the price of the options now."""
    rid = ejs.ids["immediate"]
    _later(ejs, 5)
    r = _rec(ejs)
    r["entry_options"] = {"at_ms": ejs.sc.t * 1000, "options": [dict(OPTIONS[0], price="3.31")] + OPTIONS[1:]}
    recs.path_of(ejs.sc.root, rid).write_text(json.dumps(r))
    assert ejs.desk.press(rid, "entry_choose", value="Fib 50 %")["ok"]
    [e] = [x for x in recs.events_of(ejs.sc.root, rid) if x["kind"] == recs.ENTRY_CHOICE]
    assert D(e["price"]) == D("3.31")


def test_no_deadline_on_the_telegram_card_and_confirmation_of_a_proposal_days_old(ejs):
    """Three days after the list was sent: its card opened, Approve pressed — the card and the confirmation say its
    60 s, never 2100."""
    _later(ejs, 3)
    double = ejs.sc.double

    def button(start):
        return next((mid, b["callback_data"]) for mid, m in reversed(list(double.envoyes.items()))
                    for row in ((m.get("reply_markup") or {}).get("inline_keyboard") or ())
                    for b in row if b.get("callback_data") and b["text"].startswith(start))
    before = len(double.envoyes)
    ejs.tap(*button("Open COIND"))
    ejs.tap(*button("Review"))
    texts = [m.get("text") or "" for m in list(double.envoyes.values())[before:]]
    texts += [str(c) for c in double.appels[-6:]]
    assert any("Confirm #" in t for t in texts), texts                  # its screen; its button « Place order »
    assert not [t for t in texts if DEADLINE.search(t)]
