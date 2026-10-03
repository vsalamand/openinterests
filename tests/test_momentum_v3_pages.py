"""Rules v3 on the dashboard and in the admin: the plan page names the
signal, the plan price (never an execution price), the maximum price as a
convention and the pivot; the Journal shows the time held and the funding
so far; a fill outside the plan is declared and marked off-plan."""
from __future__ import annotations

from decimal import Decimal

from openinterests.research.momentum_breakout import pages, record
from openinterests.specialists import momentum_admin as ma
from tests.momentum_v3_example import v3_fiche
from tests.test_momentum_admin import admin, form
from tests.test_momentum_plan_pages import T, journal_with

from tests.momentum_v3_example import PID  # noqa: E402


def test_the_plan_page_names_the_structure_the_entry_at_confirm_and_its_state():
    html = pages.render_plan(v3_fiche(), rendered_ms=T)
    for text in ("pivot high 3.5000", "higher low 3.1801", "leg low 3.0500",
                 "limit order at Confirm, at 3.5333 at most", "no crossing required",
                 "waiting for a price at or under the buy limit",
                 "none — the stop or the trailing stop ends it", "PLAN · #1"):
        assert text in html, text


def test_a_plan_closed_for_good_says_why_on_its_page():
    f = v3_fiche()
    f["entry_window"] = dict(f["entry_window"], state="invalidated",
                             closed_at="2026-10-02T03:12:00.000Z", closed_price="3.17")
    assert "closed for good Fri 2 Oct, 05:12: the price reached the stop" in \
        pages.render_plan(f, rendered_ms=T)


def test_the_journal_shows_time_held_and_funding_so_far():
    f = v3_fiche(running={"plan": {"as_of": "2026-10-03T06:00:31.000Z", "held_s": 108000,
                                   "funding_usd": "0.42", "funding_hours": 29,
                                   "missing_hours": 1}, "trade": None})
    _snap, files = journal_with(f)
    page = files[f"fiche-{PID}.html"]
    assert "Plan held" in page and "1 d 6 h" in page
    assert "$0.42 over 29 h · 1 h not read yet" in page


def test_the_rules_page_follows_the_rules_in_force():
    v3 = pages.render([{"scan_id": "h4-2026-10-02T00", "session": "4h", "rules_version": 3,
                        "label": "4h close · Fri 2 Oct, 00:00 UTC (02:00 Paris)",
                        "decision_ms": T, "universe": 330, "candidates": [], "excluded": {},
                        "counts": {}, "reads": {}, "plans_issued": 0, "plans": [],
                        "withheld": {}}], rendered_ms=T)
    assert "Rules v3" in v3["strategy.html"] and "No longer in v3" in v3["strategy.html"]
    assert "not shown to be more profitable" in v3["strategy.html"]
    assert "Next scan: 4h close" in v3["screener.html"]
    assert "Rules v2" in pages.render([], rendered_ms=T)["strategy.html"]


def test_a_fill_outside_the_plan_is_declared_and_marked_off_plan(tmp_path):
    a, store, _r = admin(tmp_path, v3_fiche())
    #: Never approved, 3.60 above the maximum 3.5333: recorded, off-plan, risk at the fill.
    status, page = a.post(f"/momentum/{PID}/review", {}, form(
        a, at="2026-10-02 02:09", entry_price="3.60", size="200"))
    assert status == 200
    assert "Off-plan" in page and "above the plan&#x27;s maximum price" in page
    assert "Your +2R: <b>4.440</b>" in page
    status, _ = a.post(f"/momentum/{PID}/confirm", {}, form(
        a, at="2026-10-02 02:09", entry_price="3.60", size="200"))
    assert status == 303
    f = store.load(PID)
    assert f["execution"]["declared"]["off_plan"] == ["above the plan's maximum price",
                                                      "stop more than 10 % below the fill",
                                                      "not approved"]
    #: entering under the conditional level is off-plan too
    assert ma.off_plan(v3_fiche(), Decimal("3.45"), record.ms(v3_fiche()["entry"]["at"]))[-1] \
        == "fill under the entry level"
    assert f["execution"]["risk_taken_usd"] == "84.00" and record.validate(f) == []


def test_a_fill_inside_the_plan_is_not_off_plan(tmp_path):
    f = v3_fiche()
    f["decision"] = dict(f["decision"], choice="approved", at="2026-10-02T00:05:00.000Z")
    assert ma.off_plan(f, Decimal("3.52"), record.ms(f["entry"]["at"])) == []


def test_a_fill_after_the_plan_closed_says_so():
    f = v3_fiche()
    f["decision"] = dict(f["decision"], choice="approved", at="2026-10-02T00:05:00.000Z")
    f["entry_window"] = dict(f["entry_window"], state="target reached",
                             closed_at="2026-10-02T00:20:00.000Z", closed_price="3.62")
    assert ma.off_plan(f, Decimal("3.51"), record.ms("2026-10-02T00:30:00.000Z")) == [
        "plan closed before the fill"]
    assert ma.off_plan(f, Decimal("3.51"), record.ms("2026-10-02T00:10:00.000Z")) == []


def test_the_plan_page_names_the_target_its_level_date_and_distance():
    html = pages.render_plan(v3_fiche(), rendered_ms=T)
    #: the plan's RR, from its reference price — the detection price 3.450 — never from B
    #: (Vincent, 2026-10-03); prices at the plan's precision (its buy limit 3.5333)
    assert ("3.6200 · weekly swing high, 9 Sep 2026 · RR 0.6 from the detection price 3.4500 "
            "· sell a third there (recommended)") in html
    assert "3.5500 · previous week low, 22 Sep 2026 · +0.4R · a former support" in html
    assert "Fees to the Target" in html


def test_the_journal_says_when_the_target_sold_a_third():
    f = v3_fiche()
    f["result"] = dict(f["result"], target_sale={"at": "2026-10-02T06:00:00.000Z",
                                                 "price": "3.624", "share": "0.3333"})
    _snap, files = journal_with(f)
    assert "a third sold in the reference outcome" in files[f"fiche-{PID}.html"]


def test_the_review_gives_the_target_from_the_fill(tmp_path):
    a, _store, _r = admin(tmp_path, v3_fiche())
    _status, page = a.post(f"/momentum/{PID}/review", {}, form(
        a, at="2026-10-02 02:09", entry_price="3.52", size="200"))
    #: (3.620 − 3.52) / (3.52 − 3.180) = 0.29 R — under +2R from this fill
    assert "Target <b>3.620</b>: 0.29R from your fill" in page


def test_a_detection_whose_signals_were_withheld_renders_without_a_v2_candidate_page():
    """Measured on the VPS on 2026-10-02 at 14:25 UTC: the detection's two
    signals were withheld, and rendering the Screener raised KeyError
    'daily' — a rules-v3 signal was drawn as a v2 candidate."""
    from openinterests.research.momentum_breakout import pages as P
    from tests.test_momentum_v3_flow import detection
    from tests.momentum_v3_example import v3_fiche
    r = detection(v3_fiche())
    r.update(plans=[], plans_issued=0, rules_version=3,
             withheld={"COINA": "reference follow not running"},
             daily_qualified=["COINA"], without_structure=[])
    files = P.render([r], rendered_ms=r["decision_ms"] + 1000, fiches=())
    assert not any(name.startswith("candidate-") for name in files)
    screen = files["screener.html"]
    assert "COINA" in screen and "not a plan: reference follow not running" in screen
    assert "pivot 3.500" in screen
