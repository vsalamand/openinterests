"""The admin's Momentum Breakout section — mandate §3 (reference capital),
§7 (declared execution), UX review v4 (suggestions, explicit confirmation).

Written before the code. The reference capital is entered, with no
default; a plan approved in Telegram waits for its execution: time, entry
price and size are SUGGESTED from the plan and become a declared execution
only on an explicit confirmation, after which the risk actually taken at
the stop is computed from the declared entry and size:
(3.512 − 3.180) × 250 = 0.332 × 250 = $83.00, 0.83 % of $10 000.
Every POST carries the admin's token.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import record
from openinterests.specialists.admin import Admin

FIX = Path(__file__).parent / "fixtures" / "momentum"
EXAMPLE = json.loads((FIX / "plan_example.json").read_text())
PID = "mbs-asia-2026-10-02-COINA"
NOW = record.ms("2026-10-02T00:30:00.000Z") / 1000


def admin(tmp_path, *fiches):
    root = tmp_path / "momentum"
    store = record.Store(root)
    for f in fiches:
        store.save(f)
    a = Admin(agents_dir=tmp_path / "agents", paper_dir=tmp_path / "paper", market=None,
              clock=lambda: NOW, momentum_root=root)
    return a, store, root


def form(a, **fields):
    return {"t": [a.token], **{k: [v] for k, v in fields.items()}}


def approved():
    f = copy.deepcopy(EXAMPLE)
    f["decision"] = dict(f["decision"], choice="approved", at="2026-10-02T00:07:10.000Z")
    return f


# -- the reference capital -----------------------------------------------------------

def test_there_is_no_default_capital(tmp_path):
    a, _s, _r = admin(tmp_path)
    page = a.get("/momentum", {})[1]
    assert "No reference capital" in page and "no priced plan is issued" in page
    assert 'name="capital" value=""' in page


def test_the_capital_is_entered_and_shown_with_its_date(tmp_path):
    a, _s, root = admin(tmp_path)
    assert a.post("/momentum/capital", {}, form(a, capital="10000"))[0] == 303
    assert record.read_capital(root)["reference_usd"] == "10000"
    page = a.get("/momentum", {})[1]
    assert "$10,000" in page and "Fri 2 Oct, 02:30" in page


@pytest.mark.parametrize("bad", ["0", "-10", "abc", "", "NaN"])
def test_a_capital_that_is_not_a_positive_amount_is_refused(tmp_path, bad):
    a, _s, root = admin(tmp_path)
    status, page = a.post("/momentum/capital", {}, form(a, capital=bad))
    assert status == 400 and record.read_capital(root) is None


def test_a_forged_or_stale_token_changes_nothing(tmp_path):
    a, store, root = admin(tmp_path, approved())
    assert a.post("/momentum/capital", {}, {"t": ["stale"], "capital": ["5"]})[0] == 403
    assert record.read_capital(root) is None
    assert a.post(f"/momentum/{PID}/confirm", {}, {"t": ["x"], "at": ["2026-10-02 02:09"],
                  "entry_price": ["3.512"], "size": ["250"]})[0] == 403
    assert store.load(PID)["execution"]["state"] == "not entered"


# -- the declared execution ------------------------------------------------------------

def test_a_plan_approved_and_not_executed_is_listed(tmp_path):
    a, _s, _r = admin(tmp_path, approved())
    page = a.get("/momentum", {})[1]
    assert "COINA" in page and f"/momentum/{PID}/declare" in page


def test_a_pending_plan_cannot_be_declared(tmp_path):
    a, store, _r = admin(tmp_path, copy.deepcopy(EXAMPLE))
    assert a.get(f"/momentum/{PID}/declare", {})[0] == 400
    assert a.post(f"/momentum/{PID}/confirm", {}, form(
        a, at="2026-10-02 02:09", entry_price="3.512", size="250"))[0] == 400
    assert store.load(PID)["execution"]["state"] == "not entered"


def test_the_form_is_prefilled_with_the_suggestions(tmp_path):
    a, _s, _r = admin(tmp_path, approved())
    page = a.get(f"/momentum/{PID}/declare", {})[1]
    assert 'value="2026-10-02 02:00"' in page         # suggested.at, Paris time
    assert 'value="3.500"' in page and 'value="234.37"' in page
    assert "suggested from the plan" in page.lower()


def test_reviewing_the_values_declares_nothing(tmp_path):
    a, store, _r = admin(tmp_path, approved())
    status, page = a.post(f"/momentum/{PID}/review", {}, form(
        a, at="2026-10-02 02:09", entry_price="3.512", size="250"))
    assert status == 200
    assert "0.83 % of reference capital · $83.00" in page
    assert "Confirm execution" in page
    assert store.load(PID)["execution"]["state"] == "not entered"


def test_confirmation_declares_and_computes_the_risk_actually_taken(tmp_path):
    a, store, _r = admin(tmp_path, approved())
    status, target = a.post(f"/momentum/{PID}/confirm", {}, form(
        a, at="2026-10-02 02:09", entry_price="3.512", size="250"))
    assert status == 303
    f = store.load(PID)
    ex = f["execution"]
    assert ex["state"] == "declared"
    assert ex["declared"] == {"at": "2026-10-02T00:09:00.000Z", "entry_price": "3.512",
                              "size": "250", "confirmed_at": "2026-10-02T00:30:00.000Z",
                              "venue": "Hyperliquid Testnet", "off_plan": []}
    assert ex["risk_taken_usd"] == "83.00" and ex["risk_taken_pct"] == "0.83"
    assert f["events"][-1]["kind"] == "execution_declared"
    #: A Testnet execution is never measured: no trade result is opened.
    assert f["trade_result"] is None
    assert record.validate(f) == []


@pytest.mark.parametrize("fields,why", [
    ({"at": "2026-10-02 02:09", "entry_price": "3.100", "size": "250"}, "above the stop"),
    ({"at": "2026-10-02 02:09", "entry_price": "3.512", "size": "0"}, "size"),
    ({"at": "yesterday", "entry_price": "3.512", "size": "250"}, "time"),
    ({"at": "2026-10-02 03:00", "entry_price": "3.512", "size": "250"}, "future"),
])
def test_impossible_declarations_are_refused_with_their_reason(tmp_path, fields, why):
    a, store, _r = admin(tmp_path, approved())
    status, page = a.post(f"/momentum/{PID}/confirm", {}, form(a, **fields))
    assert status == 400 and why in page
    assert store.load(PID)["execution"]["state"] == "not entered"


def test_a_declared_execution_is_not_declared_twice(tmp_path):
    a, store, _r = admin(tmp_path, approved())
    a.post(f"/momentum/{PID}/confirm", {}, form(a, at="2026-10-02 02:09",
                                                 entry_price="3.512", size="250"))
    status, _page = a.post(f"/momentum/{PID}/confirm", {}, form(
        a, at="2026-10-02 02:10", entry_price="3.6", size="10"))
    assert status == 400
    assert store.load(PID)["execution"]["declared"]["entry_price"] == "3.512"


def test_the_admin_home_links_the_section(tmp_path):
    a, _s, _r = admin(tmp_path)
    assert 'href="/momentum"' in a.get("/", {})[1]


def test_without_momentum_data_the_section_says_so(tmp_path):
    a = Admin(agents_dir=tmp_path / "agents", paper_dir=tmp_path / "paper", market=None,
              clock=lambda: NOW, momentum_root=None)
    assert "not installed" in a.get("/momentum", {})[1]


def test_an_execution_in_the_plans_own_minute_can_be_declared():
    """Found by the end-to-end demonstration (2026-09-29): the form reads the
    time to the minute, so a trade taken within the minute the plan was issued
    (issued 00:00:31 UTC, declared « 02:00 » Paris) was refused as « before
    the plan was issued »."""
    from openinterests.specialists import momentum_admin as MA
    values = MA.parse_declaration(copy.deepcopy(EXAMPLE), "2026-10-02 02:00", "3.512", "250",
                                  now_ms=int(NOW * 1000))
    assert values["at_ms"] == record.ms("2026-10-02T00:00:00.000Z")


def test_an_execution_in_the_minute_before_the_plan_is_still_refused():
    from openinterests.specialists import momentum_admin as MA
    with pytest.raises(MA.Refused):
        MA.parse_declaration(copy.deepcopy(EXAMPLE), "2026-10-02 01:59", "3.512", "250",
                             now_ms=int(NOW * 1000))



def test_the_review_names_the_venue_frozen_on_the_declaration(tmp_path):
    a, store, _r = admin(tmp_path, approved())
    page = a.post(f"/momentum/{PID}/review", {}, form(
        a, at="2026-10-02 02:09", entry_price="3.512", size="250"))[1]
    assert "Hyperliquid Testnet" in page
