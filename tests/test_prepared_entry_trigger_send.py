"""THE TRADER SENDS A WAIT'S AUTHORISATION AT ITS TRIGGER (Mainnet readiness plan, M3, lot P3; review 2026-10-20), on the
strict Testnet double, the authorisation through the real paths (proposed by `propose_wait`, its figures shown then
CONFIRMED by the approval service, approved):

- not triggered: it waits, nothing said;
- triggered at a close STRICTLY AFTER the authorisation (Confirm's figures), the close current: sent ONCE, without a
  second click — B at once within its caps (an Ioc at most the cap, at most the sealed size), C a limit Gtc at its
  exact price with its stop attached; nothing doubled at a restart;
- a trigger close at or before the authorisation, or a close that has passed (a stop of the trader): nothing sent,
  said why."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research import recommendations as recs
from openinterests.research import recommendations_telegram as rt
from openinterests.research.momentum_breakout import quotes
from tests.in_service_scene import in_service
from tests.profile_scene import allocated_at, set_profile
from tests.test_momentum_testnet_trader import ACCOUNT, TN
from tests.test_recommendations_trader import a_rec
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture

HOUR = 3_600_000


class WaitTN:
    def __init__(self, tmp_path, order=None, propose=True):
        self.tn = TN(tmp_path)
        sc = self.tn.sc
        allocated_at(sc.root, "10000", "2026-09-01T08:00:00Z")
        set_profile(sc.root, "10000")
        r = a_rec(sc.t)
        self.w = dict(r, id="fade--COINA-cfg1-w", status="waiting", events=[{"at": r["issued_at"], "kind": "waiting"}],
                      configuration={"id": "cfg1", "kind": "signal", "timeframe": "4h", "invalidation": [],
                                     "confirmed_ms": sc.t * 1000 - 4 * HOUR},
                      trigger={"timeframe": "1h"}, waiting={"level": "3.45", "element": "m.breakout_high",
                                                             "at_ms": sc.t * 1000},
                      **({"order": order} if order else {}))
        recs.write_waiting(sc.root, self.w)
        in_service(sc.root, self.w["strategy"], direction="long")
        self.line = rt.propose_wait(sc.root, sc.approval, self.w, account=ACCOUNT, sz_decimals=0,
                                    now_ms=sc.t * 1000) if propose else None

    def authorise(self):
        """The service's own paths: the figures shown then CONFIRMED (`coter`, which dates Confirm), and the decision
        recorded by its own writer — the page of a wait, which has no Telegram card, is lot P4's."""
        from openinterests.research.machine.l4.approval_click import DECISION_APPROUVEE
        svc, line = self.tn.sc.service, self.line
        assert svc.coter(line, "show")["ok"]
        svc._decideur.enregistrer({"verdict": DECISION_APPROUVEE, "proposition": line})
        assert svc.coter(line, "confirm")["ok"]
        return quotes.last(self.tn.sc.approval, line["intention_id"], quotes.CONFIRMED)["at_ms"]

    def trigger(self, close_ms):
        [w] = recs.waiting(self.tn.sc.root)
        w["events"].append({"at": "t", "kind": "triggered", "close_ms": close_ms})
        recs.write_waiting(self.tn.sc.root, w)

    def entries(self):
        return [c for c in self.tn.book.calls if c["verb"] in ("order", "bulk") and not c["reduce_only"]]


def test_b_waits_then_is_sent_once_at_its_trigger_within_its_caps(tmp_path, sdk_types):
    s = WaitTN(tmp_path)
    at = s.authorise()
    for _ in range(2):
        s.tn.cycle()
    assert s.entries() == [] and not s.tn.log("no_trade")                         # not triggered: waits, silently
    s.trigger(at + 1000)
    s.tn.cycle()
    [ioc] = s.entries()
    assert ioc["verb"] == "order" and ioc["type"] == {"limit": {"tif": "Ioc"}}
    assert D(str(ioc["px"])) <= D(str(s.line["limit_px"])) and D(str(ioc["sz"])) <= D(str(s.line["quantity"]))
    assert s.tn.held() > 0
    s.tn.restart()
    for _ in range(3):
        s.tn.cycle()
    assert len(s.entries()) == 1                                                  # once: nothing doubled


def test_c_is_placed_at_its_trigger_a_limit_at_its_exact_price_with_its_stop_attached(tmp_path, sdk_types):
    s = WaitTN(tmp_path, order={"kind": "limit", "price": "3.30"})
    at = s.authorise()
    s.trigger(at + 1000)
    s.tn.cycle()
    [bulk] = s.entries()
    assert bulk["verb"] == "bulk" and bulk["type"] == {"limit": {"tif": "Gtc"}} and D(str(bulk["px"])) == D("3.3")
    assert D(str(bulk["sz"])) == D(str(s.line["quantity"])) and bulk["child"]["reduce_only"]


def test_a_trigger_at_or_before_the_authorisation_sends_nothing(tmp_path, sdk_types):
    s = WaitTN(tmp_path)
    at = s.authorise()
    s.trigger(at)                                                                 # not strictly after
    s.tn.cycle()
    assert s.entries() == [] and s.tn.log("no_trade")[0]["why"] == "the trigger close came before its authorisation"


def test_a_trigger_close_that_has_passed_sends_nothing(tmp_path, sdk_types):
    s = WaitTN(tmp_path)
    at = s.authorise()
    s.trigger(at + 1000)
    s.tn.sc.t += 3601                                                             # the trader saw it an hour late
    s.tn.cycle(dt=0)
    assert s.entries() == [] and s.tn.log("no_trade")[0]["why"] == "the trigger close has passed"


def test_b_authorised_while_the_trader_was_stopped_is_sent_at_its_trigger(tmp_path, sdk_types):
    """« Confirmed while the trader was not running » is the immediate path's rule; a wait's authorisation is kept."""
    s = WaitTN(tmp_path)
    s.tn.trader.close()
    at = s.authorise()
    s.tn.sc.t += 600
    s.tn.trader = s.tn.new_trader()
    s.tn.trader.open_campaign()
    s.trigger(s.tn.sc.t * 1000 - 1000)
    s.tn.trader.cycle()
    assert len(s.entries()) == 1 and s.tn.sc.t * 1000 - 1000 > at


def test_b_beyond_its_cap_at_the_trigger_is_refused_said(tmp_path, sdk_types):
    s = WaitTN(tmp_path)
    at = s.authorise()
    s.tn.tick("3.60", main="3.60")                                                  # the ask past the cap 3.5333
    s.trigger(at + 1000)
    s.tn.cycle(dt=2)                                                          # the close, passed
    assert s.entries() == [] and "beyond the cap" in s.tn.log("no_trade")[0]["why"]


# -- independent review of #1083 (2026-10-20) ---------------------------------------------------------------------------

def test_b_s_rr_is_checked_at_the_exact_limit_sent(tmp_path, sdk_types):
    """Objection 1: the RR minimum at the limit ACTUALLY SENT. Its record changed since Confirm (a minimum raised),
    the order at the book's limit is refused at that exact price — never on the mark."""
    import json
    s = WaitTN(tmp_path)
    at = s.authorise()
    path = recs.path_of(s.tn.sc.root, s.w["id"])
    w = json.loads(path.read_text())
    w["risk"]["min_rr_at_entry"] = "0.61"                                       # 0.63 at the mark 3.45, 0.59 at 3.4569
    path.write_text(json.dumps(w))
    s.trigger(at + 1000)
    s.tn.cycle(dt=2)                                                          # the close, passed
    assert s.entries() == [] and s.tn.log("no_trade")[0]["why"].startswith("RR 0.58")


def test_b_s_rr_at_any_limit_under_its_cap_is_at_least_its_rr_at_the_cap():
    """Why Confirm's check at the cap already holds at the limit sent, with a Target that does not move: the RR only
    rises as the limit moves from the cap towards the market — a Long under its cap, a Short above its floor."""
    from openinterests.research.momentum_breakout import entry_rr
    long_ = {"direction": "long", "initial_stop": "3.18", "target": {"price": "3.62"}}
    short = {"direction": "short", "initial_stop": "3.80", "target": {"price": "3.20"}}
    for plan, cap, better in ((long_, "3.5333", ("3.50", "3.4569", "3.30")), (short, "3.40", ("3.45", "3.55", "3.70"))):
        at_cap = entry_rr.rr_at(plan, D(cap))
        assert all(entry_rr.rr_at(plan, D(p)) >= at_cap for p in better)


def test_a_trigger_close_in_the_future_sends_nothing(tmp_path, sdk_types):
    """Objection 2: an event dated after now is no close that happened."""
    s = WaitTN(tmp_path)
    at = s.authorise()
    s.trigger(s.tn.sc.t * 1000 + 60_000)
    s.tn.cycle(dt=0)
    assert s.entries() == [] and s.tn.log("no_trade")[0]["why"] == "the trigger close is in the future"
    assert s.tn.sc.t * 1000 + 60_000 > at


def test_the_unit_s_exact_bound_one_millisecond_inside_is_sent_at_the_unit_is_passed(tmp_path, sdk_types):
    for age, sent in ((HOUR - 1000, True), (HOUR, False)):
        s = WaitTN(tmp_path / str(age))
        at = s.authorise()
        close = s.tn.sc.t * 1000 - age
        if close <= at:                                                            # keep it after the authorisation
            s.tn.sc.t += (at - close) // 1000 + 2
            close = s.tn.sc.t * 1000 - age
        s.trigger(close)
        s.tn.cycle(dt=0)
        assert bool(s.entries()) is sent, (age, s.tn.log("no_trade"))


# -- B's Target, 2R from the fill (M3, lot P3) --------------------------------------------------------------------------

def test_b_s_target_is_its_r_multiple_from_the_fill_not_from_its_cap(tmp_path, sdk_types):
    s = WaitTN(tmp_path)
    at = s.authorise()
    s.trigger(at + 1000)
    s.tn.cycle()
    s.tn.cycle()
    avg = D("3.45")                                                                   # the Ioc filled at the ask
    [sale] = [o for o in s.tn.book.resting.values() if o["trigger"] is None and o["reduce_only"]]
    assert sale["limit"] == avg + 2 * (avg - D("3.18"))                               # 2 R from the fill: 3.99
    assert s.w["target"]["kind"] == "2 R" and sale["limit"] != D(s.w["target"]["price"])


# -- Cancel (M3, lot P3): revoked before the trigger, nothing sent; after the placing, the order cancelled --------------

def test_a_wait_revoked_before_its_trigger_is_never_sent(tmp_path, sdk_types):
    s = WaitTN(tmp_path)
    at = s.authorise()
    recs.revoke(s.tn.sc.root, s.w["id"], at_ms=at + 500)
    assert recs.authorised(s.tn.sc.root, s.tn.sc.approval, s.w) is None
    s.trigger(at + 1000)
    s.tn.cycle()
    assert s.entries() == [] and s.tn.log("no_trade")[0]["why"] == "cancelled by you"


def test_c_revoked_after_its_placing_is_cancelled_verified(tmp_path, sdk_types):
    s = WaitTN(tmp_path, order={"kind": "limit", "price": "3.30"})
    at = s.authorise()
    s.trigger(at + 1000)
    s.tn.cycle()
    entry = s.line["cloid"]
    assert any(o["cloid"] == entry for o in s.tn.book.resting.values())
    recs.revoke(s.tn.sc.root, s.w["id"], at_ms=s.tn.sc.t * 1000)
    for _ in range(3):
        s.tn.cycle()
    assert "cancelled by you" in s.tn.log("entry_cancel")[0]["why"]
    assert not s.tn.book.resting and s.tn.log("closed")                                # its child with it


# -- the margin of the authorisations nothing holds yet; C's rest from its placing (M3, lot P3) --------------------------

def test_an_authorisation_engages_its_margin_until_sent_or_revoked(tmp_path, sdk_types):
    s = WaitTN(tmp_path)
    s.authorise()
    root, approval = s.tn.sc.root, s.tn.sc.approval
    q = quotes.last(approval, s.line["intention_id"], quotes.CONFIRMED)
    assert quotes.engaged_margin(approval, root=root) == D(q["notional_usd"]) / D(str(q["leverage"])) > 0
    assert quotes.engaged_margin(approval, root=root, exclude=s.line["intention_id"]) == 0
    recs.revoke(root, s.w["id"], at_ms=s.tn.sc.t * 1000)
    assert quotes.engaged_margin(approval, root=root) == 0


def _second_wait(s):
    """A second wait, on COINB, proposed; the book knows COINB."""
    root, approval, book = s.tn.sc.root, s.tn.sc.approval, s.tn.book
    book.marks["COINB"], book.szd["COINB"], book.max_leverage["COINB"] = D("3.45"), 0, 10
    s.tn.main.mids["COINB"] = "3.45"
    w2 = dict(s.w, id="fade--COINB-cfg2-w", instrument="COINB", configuration=dict(s.w["configuration"], id="cfg2"))
    recs.write_waiting(root, w2)
    return w2, rt.propose_wait(root, approval, w2, account=ACCOUNT, sz_decimals=0, now_ms=s.tn.sc.t * 1000)


def test_a_second_confirm_counts_the_first_authorisation_s_margin(tmp_path, sdk_types):
    s = WaitTN(tmp_path)
    s.authorise()
    engaged = quotes.engaged_margin(s.tn.sc.approval, root=s.tn.sc.root)
    w2, line2 = _second_wait(s)
    svc = s.tn.sc.service
    first = svc.coter(line2, "show")
    assert first["ok"]                                                              # 1,000 free: room for both
    need = D(first["quote"]["notional_usd"]) / D(str(first["quote"]["leverage"]))
    s.tn.book.withdrawable = engaged + need / 2                                     # enough without the first, not with
    got = svc.coter(line2, "show")
    assert not got["ok"] and got["quote"] is None


def test_a_send_counts_the_other_authorisations_margin(tmp_path, sdk_types):
    from openinterests.research.machine.l4.approval_click import DECISION_APPROUVEE
    s = WaitTN(tmp_path)
    s.authorise()
    engaged = quotes.engaged_margin(s.tn.sc.approval, root=s.tn.sc.root)
    w2, line2 = _second_wait(s)
    svc = s.tn.sc.service
    shown = svc.coter(line2, "show")
    svc._decideur.enregistrer({"verdict": DECISION_APPROUVEE, "proposition": line2})
    assert svc.coter(line2, "confirm")["ok"]
    need = D(shown["quote"]["notional_usd"]) / D(str(shown["quote"]["leverage"]))
    s.tn.book.withdrawable = engaged + need / 2
    [w] = [x for x in recs.waiting(s.tn.sc.root) if x["id"] == w2["id"]]
    w["events"].append({"at": "t", "kind": "triggered", "close_ms": s.tn.sc.t * 1000 + 1000})
    recs.write_waiting(s.tn.sc.root, w)
    s.tn.cycle(dt=2)
    assert not [c for c in s.tn.book.calls if c["verb"] in ("order", "bulk") and c.get("coin") == "COINB"
                and not c["reduce_only"]]
    assert s.tn.log("no_trade")


def test_c_rests_for_its_version_s_validity_from_its_placing(tmp_path, sdk_types):
    s = WaitTN(tmp_path, order={"kind": "limit", "price": "3.30", "rests_ms": 2 * HOUR})
    at = s.authorise()
    s.trigger(at + 1000)
    s.tn.cycle()
    entry = s.line["cloid"]
    s.tn.sc.t += 7100                                                               # 1 h 58 after the placing
    s.tn.cycle(dt=0)
    assert any(o["cloid"] == entry for o in s.tn.book.resting.values()) and not s.tn.log("entry_cancel")
    s.tn.sc.t += 200                                                                # past 2 h
    for _ in range(3):
        s.tn.cycle()
    assert "validity ended" in s.tn.log("entry_cancel")[0]["why"]
