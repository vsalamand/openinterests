"""Rules v3: a partial sale actually made on the manual trade, declared and
counted on the size still held; the cumulated risk at approval with its
proposed caps (1.5 % per instrument, 3 % for the portfolio), shown, enforced
only once ratified; two plans on one contract."""
from __future__ import annotations

import copy
from decimal import ROUND_HALF_EVEN, Decimal as D

from openinterests.research.momentum_breakout import follow as fw, record, risk
from openinterests.research.paper.model import utc
from tests.momentum_v3_example import PID, v3_fiche
from tests.test_momentum_admin import admin, form
from tests.test_momentum_plan_pages import journal_with
from tests.test_momentum_v3_flow import price, scene

S = 1_000
E = record.ms("2026-10-02T00:00:31.000Z")


def leg(**over):
    kw = dict(entry_price=D("3.500"), entry_ms=E, stop=D("3.180"), size=D("234.37"),
              risk_usd=D("75.00"), activation=D("4.140"), time_limit_ms=None)
    kw.update(over)
    return fw.Leg(**kw)


def feed(lg, rows):
    out = []
    for t, m in rows:
        out += lg.observe(t, D(str(m)), D(str(m)), {})
    return out


def test_a_declared_sale_is_counted_and_the_rest_runs_to_the_stop():
    lg = leg(sales=[(E + 10 * S, "3.70", "100")])
    feed(lg, [(E + 5 * S, 3.6), (E + 12 * S, 3.65), (E + 15 * S, 3.18)])
    r = lg.result({})
    #: 100 × (3.70 − 3.50) + 134.37 × (3.18 − 3.50) = −22.9984 → per unit / 0.32
    gross = D(100) * D("0.20") + D("134.37") * D("-0.32")
    assert r["gross_r"] == str((gross / D("234.37") / D("0.32")).quantize(
        D("0.0001"), rounding=ROUND_HALF_EVEN))
    assert lg.exit["reason"] == "initial stop"


def test_selling_everything_ends_the_trade_at_the_last_sale():
    lg = leg(sales=[(E + 10 * S, "3.70", "100"), (E + 20 * S, "3.80", "134.37")])
    feed(lg, [(E + 5 * S, 3.6), (E + 25 * S, 3.82)])
    assert lg.exit == {"reason": "sold by hand", "at_ms": E + 20 * S, "price": D("3.80")}


def declared(venue="Hyperliquid Testnet", sales=()):
    f = v3_fiche()
    f["decision"] = dict(f["decision"], choice="approved", at="2026-10-02T00:05:00.000Z")
    f["execution"] = {"state": "declared", "suggested": f["execution"]["suggested"],
                      "declared": {"at": "2026-10-02T00:09:00.000Z", "entry_price": "3.512",
                                   "size": "250", "confirmed_at": "2026-10-02T00:30:00.000Z",
                                   "venue": venue, "off_plan": []},
                      "risk_taken_usd": "83.00", "risk_taken_pct": "0.83", "sales": list(sales)}
    return f


def test_the_admin_records_a_sale_actually_made(tmp_path):
    a, store, _r = admin(tmp_path, declared())
    status, page = a.post(f"/momentum/{PID}/sell-review", {}, form(
        a, at="2026-10-02 02:20", price="3.60", size="100"))
    assert status == 200 and "$8.80" in page and "still held after it: 150" in page
    status, _ = a.post(f"/momentum/{PID}/sell-confirm", {}, form(
        a, at="2026-10-02 02:20", price="3.60", size="100"))
    assert status == 303
    f = store.load(PID)
    assert f["execution"]["sales"][0]["size"] == "100" and record.validate(f) == []
    assert risk.held(f) == D(150)
    status, page = a.post(f"/momentum/{PID}/sell-review", {}, form(
        a, at="2026-10-02 02:25", price="3.60", size="151"))
    assert status == 400 and "at most the 150 still held" in page


def test_a_testnet_journal_never_shows_a_mainnet_result_as_realised():
    f = declared(sales=[{"at": "2026-10-02T00:20:00.000Z", "price": "3.60", "size": "100",
                         "confirmed_at": "2026-10-02T00:30:00.000Z"}])
    _snap, files = journal_with(f)
    page = files[f"fiche-{PID}.html"]
    assert "$8.80 on that part, from your declared prices, before fees" in page
    assert "Testnet result not measured for what is still held" in page
    assert "Still held" in page


def test_a_target_under_your_plus_2r_is_said_so():
    _snap, files = journal_with(declared())
    #: (3.620 − 3.512) / (3.512 − 3.180) = 0.33 R
    assert "0.33R · sell a third there (recommended) — under your +2R" in \
        files[f"fiche-{PID}.html"]


def approved(pid, coin="COINA", risk_usd="75.00"):
    f = v3_fiche(plan_id=pid, instrument=coin, risk_ref_usd=risk_usd)
    f["decision"] = dict(f["decision"], choice="approved", at="2026-10-02T00:05:00.000Z")
    return f


def test_two_plans_on_one_contract_and_the_caps_at_approval():
    first, second = approved("mbs-COINA-a"), approved("mbs-COINA-b")
    third = v3_fiche(plan_id="mbs-COINA-c")
    x = risk.exposure([first, second, third], third)
    #: 3 × $75 on a $10 000 reference: 2.25 % on COINA, over the proposed 1.5 %
    assert (x["instrument_pct"], x["portfolio_pct"]) == (D("2.25"), D("2.25"))
    assert x["over"].startswith("COINA would carry 2.25 %") and x["refusal"] is None
    assert risk.exposure([first, second, third], third, enforce=True)["refusal"] == \
        "Risk cap: COINA would carry 2.25 % (cap 1.5 %); Approve is refused."
    #: one plan alone stays under both caps
    assert risk.exposure([third], third, enforce=True)["refusal"] is None


def test_the_portfolio_cap():
    others = [approved(f"mbs-C{i}", coin=f"C{i}") for i in range(4)]
    plan = v3_fiche(plan_id="mbs-C9", instrument="C9")
    x = risk.exposure(others + [plan], plan, enforce=True)
    assert x["portfolio_pct"] == D("3.75") and "the portfolio would carry 3.75 %" in x["refusal"]


def test_a_mainnet_trade_sold_frees_its_risk_a_testnet_one_changes_nothing():
    f = declared(venue="Hyperliquid Mainnet",
                 sales=[{"at": "2026-10-02T00:20:00.000Z", "price": "3.60", "size": "250",
                         "confirmed_at": "2026-10-02T00:30:00.000Z"}])
    f["trade_result"] = {"state": "open", "exit": None}
    assert risk.residual(f) == 0
    g = declared(venue="Hyperliquid Mainnet")
    g["trade_result"] = {"state": "open", "exit": None}
    assert risk.residual(g) == (D("3.512") - D("3.180")) * 250
    assert risk.residual(declared()) == D("75.00")       # Testnet: the planned risk stays


def test_enforced_caps_refuse_approve_at_the_press(tmp_path):
    sc = scene(tmp_path, mark="3.450")
    for pid in ("mbs-COINA-a", "mbs-COINA-b"):
        sc.store.save(approved(pid))
    from openinterests.research.machine.l4 import service as S
    from tests.test_momentum_notify import CHAT, JETON
    sc.service.fermer()
    sc.service = S.Service({"jeton": JETON, "chat": CHAT, "approbateur": CHAT,
                            "repertoire": str(sc.approval), "momentum": str(sc.root),
                            "risk_caps": True}, transport=sc.double, now=lambda: utc(sc.t))
    sc.run()
    out = sc.press("a", PID)
    assert out["condition"] == "entree" and out["reponse"].startswith("Risk cap: COINA would carry")
