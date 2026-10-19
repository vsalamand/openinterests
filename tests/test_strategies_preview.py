"""THE PREVIEW (mandate §1.4): AVAX, SUI and DOGE at the 12:00 UTC close of 7 Oct, read as the
engine read them — AVAX selected with the plan the engine issued (AVAX #24), SUI failing its
structure, DOGE its RSI — every verdict dated, the base version beside, nothing written."""
from __future__ import annotations

import gzip
import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.research.strategies import momentum, preview

HERE = Path(__file__).parent / "fixtures" / "strategies" / "momentum"
INPUTS = json.loads(gzip.open(HERE / "inputs.json.gz").read())
DET = next(d for d in INPUTS["detections"] if d["scan_id"] == "h4-2026-10-07T12")
_k = lambda r: {"t": r[0], "o": D(r[1]), "h": D(r[2]), "l": D(r[3]), "c": D(r[4]), "v": D(r[5])}  # noqa: E731
NOW = DET["decision_ms"]
AVAX = DET["reads"]["AVAX"]
CTX = {"AVAX": (AVAX["oi_now"], AVAX["mark"], AVAX["mark"], AVAX["funding"], AVAX["day_notional"]),
       "SUI": ("70000000", "1.12", "1.12", "0.0000125", "26000000"),
       "DOGE": ("3000000000", "0.094", "0.094", "0.0000125", "20000000")}
READS = []


def read(coin, interval, start, end, pacer=None):
    READS.append((coin, interval))
    return [_k(r) for r in INPUTS["candles"]["1d" if interval == "1d" else "4h"][coin]]


def contexts(pacer=None, sizes=False):
    return {"t_ms": NOW, "ctx": CTX, "sizes": {c: INPUTS["sz_decimals"].get(c, 0) for c in CTX}}


def oi_at(coin, t):
    return ((D(AVAX["oi_d3"]), int(AVAX["oi_d3_at_ms"])) if coin == "AVAX" else None), None


def test_avax_selected_with_the_plan_the_engine_issued_sui_and_doge_not(tmp_path):
    out = preview.run(momentum.version(4), ["AVAX", "SUI", "DOGE"], root=tmp_path, now_ms=NOW,
                      base=momentum.version(3), capital={"reference": {"amount": "500", "at": "2026-10-02"}},
                      read=read, contexts=contexts, oi_at=oi_at)
    rows = {r["coin"]: r for r in out["instruments"]}
    assert rows["AVAX"]["selected"] and rows["AVAX"]["passed"] == 9
    plan = rows["AVAX"]["plan"]
    assert (plan["buy_limit"], plan["initial_stop"], plan["target"]["price"], plan["size_ref"]) == \
        ("11.295", "10.933", "12.019", "13.81")                         # AVAX #24, as issued
    assert rows["SUI"]["first"] == "no confirmed structure (pivot high, then a higher low, price between)"
    assert rows["DOGE"]["first"] == "RSI out of band"
    assert rows["AVAX"]["base"] == {"selected": True, "first": None}
    assert out["instants"] == {"four_hours": NOW - NOW % (4 * 3_600_000), "daily": 1791331200000, "read": NOW}
    trend = next(v for v in rows["AVAX"]["verdicts"] if v["label"] == "Trend")
    assert (trend["state"], trend["at_ms"], trend["rule"]) == ("pass", 1791331200000, "close above EMA 50")
    assert not any(tmp_path.iterdir())                                  # a preview writes nothing
    assert rows["AVAX"]["mark"] == "10.998" and trend["shown"] == "11.615 › EMA 9.162"
    #: TWO PRICES (Builder v3 §1bis.4): B at 11.74 lies ABOVE the maximum buy price —
    #: it recognises the structure, it is not the execution price
    assert rows["AVAX"]["plan_rows"] == [
        ["Reference price", "10.998", "the mark at detection"],
        ["Maximum buy price", "11.295", "2R to the Target · the worst allowed entry price"],
        ["B (structure high)", "11.74", "recognises the structure; not the execution price"],
        ["Stop", "10.933", "one step under C"], ["Target", "12.019", "previous month high · 29 Sep"],
        ["Risk-reward", "2.0 R", "at the maximum buy price"],
        ["Size", "13.81", "AVAX · $156 · at the maximum buy price"],
        ["Loss at the stop", "$5.00", "1 % of $500 allocated capital, set 2 Oct · at the maximum buy price"]]
    assert "plan_rows" not in rows["SUI"] and rows["SUI"]["plan"] is None


def test_a_plan_the_template_refuses_reads_as_its_reason():
    assert preview.plan_rows("the price is at or under the stop", {"reference": {"amount": "500", "at": "2026-10-02"}},
                             "AVAX", momentum.version(4), 2) == [["No plan", "", "the price is at or under the stop"]]
    plan = {"buy_limit": "2.5", "limit_basis": "10 % stop limit", "initial_stop": "2.25", "size_ref": "20",
            "risk_ref_usd": "5.004", "target": {"price": "3", "kind": "all-time high"}}
    doc = momentum.version(4)
    doc["risk"] = dict(doc["risk"], risk_per_plan="0.015")
    assert preview.plan_rows(plan, {"reference": {"amount": "333.5", "at": "2026-10-05T08:00:00.000Z"}}, "SUI", doc, 1)[3:] == [
        ["Target", "3", "all-time high"], ["Risk-reward", "2.0 R", "at the maximum buy price"],
        ["Size", "20.0", "SUI · $50.0 · at the maximum buy price"],
        ["Loss at the stop", "$5.00", "1.5 % of $333.5 allocated capital, set 5 Oct · at the maximum buy price"]]


def test_more_than_ten_instruments_are_refused_before_any_read(tmp_path):
    READS.clear()
    with pytest.raises(ValueError, match="1 to 10"):
        preview.run(momentum.version(4), [f"C{i}" for i in range(11)], root=tmp_path, now_ms=NOW,
                    read=read, contexts=contexts)
    assert READS == []


def test_an_unlisted_instrument_is_undecidable_never_selected(tmp_path):
    out = preview.run(momentum.version(4), ["AVAX"], root=tmp_path, now_ms=NOW, read=read,
                      contexts=lambda pacer=None, sizes=False: {"t_ms": NOW, "ctx": {}}, oi_at=oi_at)
    row = out["instruments"][0]
    assert not row["selected"] and row["first"] == "Hyperliquid context unreadable" and row["plan"] is None


def test_the_readings_hold_no_forming_candle(tmp_path):
    """The 12:00 candle of 7 Oct is still forming at 12:00:09: no reading holds it."""
    rs, _instants, _ctx = preview.readings(["AVAX"], root=tmp_path, now_ms=NOW, read=read, contexts=contexts, oi_at=oi_at)
    r = rs["AVAX"]
    assert r.four_hours[-1]["t"] + preview.H4 <= NOW and r.daily[-1]["t"] + preview.DAY <= NOW


#: The execution account at the read (mandate §6's golden: 90.60 USDC, 2026-10-07).
ACCOUNT = {"value": "90.60", "withdrawable": "90.60", "at_ms": NOW, "network": "Testnet"}
REFERENCE = {"amount": "500", "at": "2026-10-02T10:00:00.000Z"}


def _avax(tmp_path, doc, capital):
    out = preview.run(doc, ["AVAX"], root=tmp_path, now_ms=NOW, capital=capital, read=read, contexts=contexts, oi_at=oi_at)
    return out, out["instruments"][0]


def test_avax_under_both_bases_the_mandate_s_figures(tmp_path):
    out, avax = _avax(tmp_path, momentum.version(4), {"reference": REFERENCE, "account": ACCOUNT})
    assert avax["plan_rows"][6:] == [
        ["Size", "13.81", "AVAX · $156 · 1.72× the account · at the maximum buy price"],
        ["Loss at the stop", "$5.00", "1 % of $500 allocated capital, set 2 Oct · at the maximum buy price"],
        ["On the account", "$0.91", "1 % of 90.60 USDC, Testnet account at 14:00:09 · 2.50 AVAX · $28.2"],
        ["Withdrawable", "90.60 USDC", "a capacity, not a base · this notional needs 1.72× leverage"]]
    assert out["capital_line"].startswith("Preview capital: the allocated capital, $500, set 2 Oct. An order's capital")
    doc = momentum.version(4)
    doc["risk"] = dict(doc["risk"], capital_base="hyperliquid_account_value")
    out, avax = _avax(tmp_path, doc, {"reference": REFERENCE, "account": ACCOUNT})
    assert avax["plan"]["size_ref"] == "2.50"                          # the template sized on the account
    assert avax["plan_rows"][6:] == [
        ["Size", "2.50", "AVAX · $28.2 · 0.31× the account · at the maximum buy price"],
        ["Loss at the stop", "$0.91", "1 % of 90.60 USDC, Testnet account at 14:00:09 · at the maximum buy price"],
        ["On the allocated capital", "$5.00", "1 % of $500 allocated capital, set 2 Oct · 13.81 AVAX · $156"],
        ["Withdrawable", "90.60 USDC", "a capacity, not a base · covers this notional without leverage"]]
    assert out["capital_line"] == ("Preview capital: the Testnet account value, 90.60 USDC, read at 14:00:09 Paris. "
                                   + preview.ORDER_RULE)


def test_an_unread_base_sizes_nothing(tmp_path):
    doc = momentum.version(4)
    doc["risk"] = dict(doc["risk"], capital_base="hyperliquid_account_value")
    out, avax = _avax(tmp_path, doc, {"reference": REFERENCE, "account": None})
    assert avax["plan_rows"] == [["No plan", "", "the Testnet account value not read: no size"]] and avax["plan"] is None
    assert out["capital_line"].startswith("Preview capital: the Testnet account value, not read — no size.")
    out, avax = _avax(tmp_path, momentum.version(4), {"reference": None, "account": None})
    assert avax["plan_rows"] == [["No plan", "", "the allocated capital not read: no size"]]


def test_under_the_ten_dollar_minimum_once_the_stop_is_past_9_06_percent_never_raised():
    """1 % of 90.60 USDC risks $0.906: the notional is under $10 once the stop is farther
    than 9.06 % below the buy limit; the size is shown as it is, never raised."""
    doc = momentum.version(4)
    doc["risk"] = dict(doc["risk"], capital_base="hyperliquid_account_value")
    plan = {"buy_limit": "10", "limit_basis": "10 % stop limit", "target": {"price": "12", "kind": "all-time high"}}
    rows = {s: preview.plan_rows(dict(plan, initial_stop=s), {"account": ACCOUNT}, "X", doc, 2) for s in ("9.0", "9.094", "9.1")}
    size = lambda rs: next(r for r in rs if r[0] == "Size")                     # noqa: E731
    assert size(rows["9.0"]) == ["Size", "0.90", "X · $9.00 · 0.10× the account · under the $10 minimum · at the maximum buy price"]
    assert size(rows["9.094"]) == ["Size", "1.00", "X · $10.0 · 0.11× the account · at the maximum buy price"]   # 9.06 %: exactly $10
    assert size(rows["9.1"]) == ["Size", "1.00", "X · $10.0 · 0.11× the account · at the maximum buy price"]
    poor = dict(ACCOUNT, withdrawable="0")
    assert preview.plan_rows(dict(plan, initial_stop="9.1"), {"account": poor}, "X", doc, 2)[-1] == [
        "Withdrawable", "0.00 USDC", "a capacity, not a base · cannot fund it"]
