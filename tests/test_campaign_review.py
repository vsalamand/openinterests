"""THE CAMPAIGN REVIEW (scripts/machine/campaign_review.py) on a recorded snapshot of strategies-testnet-2026-10-11.

The fixture is a read-only extract of the production files and of Testnet's public reads, taken 2026-10-15
(nonces and hashes removed). Every figure asserted here was derived by hand from the fills and funding rows of the
fixture, as written in each test — never from the generator's own output.
"""
from __future__ import annotations

import importlib.util
import json
import shutil
from decimal import Decimal as D
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SNAP = ROOT / "tests" / "fixtures" / "campaign_review" / "snapshot"
CAMPAIGN = "strategies-testnet-2026-10-11"


def _load():
    spec = importlib.util.spec_from_file_location("campaign_review", ROOT / "scripts" / "machine" / "campaign_review.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cr = _load()


@pytest.fixture()
def model():
    return cr.collect(SNAP, CAMPAIGN)


@pytest.fixture()
def snap(tmp_path):
    out = tmp_path / "snap"
    shutil.copytree(SNAP, out)
    return out


def _trade(m, number):
    return next(t for t in m["trades"] if t["number"] == number)


def test_only_the_campaigns_orders_are_trades(model):
    """AAVE #3 (sent 2026-10-04, the earlier campaign) is outside the window opened by the first GO of the
    campaign (2026-10-11 07:31:30); the two trades come in the order they were sent."""
    assert [t["number"] for t in model["trades"]] == [76, 59]
    assert model["start_ms"] == 1791703890000                       # 2026-10-11T07:31:30Z
    assert cr._at(model["as_of_ms"]) == "2026-10-15 12:03:36"       # the public read, testnet-public/read.json


def test_inj_59_long_net_r_from_the_fills_and_the_funding(model):
    """INJ #59, long. Entry: 2.9 + 12.7 = 15.6 at 7.769 (fees 0.010138 + 0.044399); exit at the stop: 15.6 at
    7.4784 (fee 0.052498). Gross = 15.6 × (7.4784 − 7.769) − 0.107035 = −4.640395 → −4.64 (testnet.result rounds
    it to the cent). Funding: the 38 INJ rows between the first entry fill and the exit fill sum to −0.067639.
    Net = −4.64 − 0.067639 = −4.707639 → −4.71. Risk = 15.6 × (7.769 − 7.466) = 4.7268 → 4.73.
    R net = −4.707639 ÷ 4.7268 = −0.9959 → −1.00, the figure the trader recorded."""
    t = _trade(model, 59)
    assert (t["coin"], t["side"], t["strategy"]["name"], t["strategy"]["version"]) == (
        "INJ", "long", "Momentum Breakout Swing", 6)
    assert (t["entry_fills"], t["exit_fills"]) == (2, 1)
    assert t["entry_qty"] == D("15.6") and t["entry_avg"] == D("7.769") and t["exit_avg"] == D("7.4784")
    res = t["res"]
    assert res["pnl_usd"] == D("-4.64")
    assert res["fees_usd"] == D("0.1070")
    assert res["funding_usd"] == D("-0.07")
    assert res["net_usd"] == D("-4.71")
    assert res["risk_usd"] == D("4.73")
    assert res["r_net"] == D("-1.00")
    assert t["outcome"] == "stop" and t["recorded"]["r_net"] == "-1.00"
    assert t["anomalies"] == []


def test_inj_59_decision_times(model):
    """Proposed 2026-10-11 16:05:40 (Telegram card); Approve = the quote shown 2026-10-13 12:17:43; Confirm = the
    quote confirmed 12:17:48; the order left 12:17:53."""
    t = _trade(model, 59)
    assert cr._at(t["proposed_ms"]) == "2026-10-11 16:05:40"
    assert cr._at(t["approve_ms"]) == "2026-10-13 12:17:43"
    assert cr._at(t["confirm_ms"]) == "2026-10-13 12:17:48"
    assert cr._at(t["at_ms"]) == "2026-10-13 12:17:53"


def test_pyth_76_short_closed_by_the_margin_check_is_an_incident(model):
    """PYTH #76, short. Entry: sold 746 at 0.082808 (fee 0.027798); exit: bought back 746 at 0.085165
    (fee 0.028589) by the margin check's close, not by its stop. Gross = 746 × (0.082808 − 0.085165) − 0.056387 =
    −1.814709 → −1.81. Funding: the 12 PYTH rows of the trade sum to +0.009392 (a short received it); the 13th row,
    2026-10-13 10:00 (#77's position), is outside. Net = −1.81 + 0.009392 = −1.800608 → −1.80.
    Risk = 746 × (0.089392 − 0.082808) = 4.911664 → 4.91. R net = −1.800608 ÷ 4.911664 = −0.3666 → −0.37."""
    t = _trade(model, 76)
    assert (t["side"], t["strategy"]["name"], t["strategy"]["version"]) == ("short", "Ttttt", 4)
    res = t["res"]
    assert res["pnl_usd"] == D("-1.81")
    assert res["funding_usd"] == D("0.01")
    assert res["net_usd"] == D("-1.80")
    assert res["risk_usd"] == D("4.91")
    assert res["r_net"] == D("-0.37")
    assert t["outcome"] == "cross margin"
    joined = " | ".join(t["anomalies"])
    assert "vérification de marge" in joined
    assert "the position is in cross margin, not isolated" in joined
    assert "avant la première ligne `margin`" in joined                  # #77's margin line, 2026-10-13 09:29:39
    assert "R brut" in joined                                              # the trader recorded no net R then
    #: its stop was placed at 0.08939, under the plan's 0.089392: tighter for a short, never looser
    assert not any("plus loin" in a for a in t["anomalies"])
    text = cr.render(model, draft=True)
    assert "### PYTH #76 — cross margin" in text
    assert "c'est la première vérification de marge" in text


def test_a_fill_of_another_trade_is_never_attributed(model):
    """The fixture holds #77's entry fill (oid 62590137897): no trade of the review counts it — the orders are
    attributed by their journal boundary, never by coin or side."""
    assert all(62590137897 not in {o["oid"] for o in t["orders"]} for t in model["trades"])
    assert _trade(model, 76)["entry_fills"] == 1


def test_confirm_without_an_order(model):
    (t,) = model["no_trades"]
    assert (t["number"], t["coin"], t["strategy"]["name"]) == (78, "RENDER", "Ttttt")
    assert "free margin" in t["why"]


def test_per_strategy_counts(model):
    """Ttttt v4: #76 and #78 proposed and approved, one sent, one Confirm without an order. Momentum v6: four
    proposals — #59 approved, #52 (ATOM) whose window passed without a decision, #61 (CHIP) replaced, #95 (ZK)
    still open at the read."""
    rows = {(s["id"], s["version"]): s for s in model["strategies"]}
    t4 = rows[("ttttt", 4)]
    assert (t4["proposed"], t4["approved"], t4["sent"], t4["no_trade"], t4["filled"]) == (2, 2, 1, 1, 1)
    mb = rows[("momentum-breakout-swing", 6)]
    assert (mb["proposed"], mb["approved"], mb["expired"], mb["replaced"], mb["pending"], mb["declined"]) == (
        4, 1, 1, 1, 1, 0)
    assert mb["sent"] == 1 and mb["filled"] == 1
    #: one done pass in the window (2026-10-13 00:00); the 2026-10-10 one is before the first GO
    assert mb["passes"] == 1
    #: that pass names PONS and xyz:SNXX, each « daily history too short »: one reason, two markets
    assert mb["not_issued"] == {"daily.close_vs_ema: daily history too short": 2}


def test_a_declined_proposal_is_counted(snap):
    with (snap / "approval" / "decisions.jsonl").open("a") as f:
        f.write(json.dumps({"event": "refusée", "intention_id": "paper-rec-95-20261015T1109Z"}) + "\n")
    rows = {(s["id"], s["version"]): s for s in cr.collect(snap, CAMPAIGN)["strategies"]}
    mb = rows[("momentum-breakout-swing", 6)]
    assert (mb["declined"], mb["pending"]) == (1, 0)


def test_a_silent_family_is_counted_never_judged_failing(snap):
    """Vincent, 2026-10-15: « aucune famille sans signal ne doit être déclarée défaillante pour cette seule
    raison ». A pass where Expansion after compression · Long was active and issued nothing is counted, and the
    review says it is not a failure."""
    line = {"close": "2026-10-15T12:00:00.000Z", "close_ms": 1792065600000 - 3_600_000, "issued": 0,
            "status": "done", "not_issued": {"expansion-compression-long": {}},
            "strategies": [{"id": "expansion-compression-long", "version": 1, "sha256": "x"}]}
    with (snap / "momentum-breakout" / "recommendations" / "closes.jsonl").open("a") as f:
        f.write(json.dumps(line) + "\n")
    m = cr.collect(snap, CAMPAIGN)
    row = next(s for s in m["strategies"] if s["id"] == "expansion-compression-long")
    assert (row["passes"], row["issued"]) == (1, 0)
    text = cr.render(m, draft=True)
    assert "**Expansion after compression · Long v1** :" in text
    assert "compté, pas jugé : une famille sans signal n'est pas défaillante pour cette seule raison" in text
    for word in ("échec", "défaillante.", "failing", "broken"):
        assert word not in text.split("## 3. Par stratégie")[1].split("## 4.")[0]


def test_account_value_at_each_go_and_now(model):
    """At the first GO (2026-10-11 07:31:30) the last point of Testnet's history is 2026-10-11 05:48:00, 90.601967;
    at the GO of 2026-10-13 11:22:30 it is 10:48:00, 76.09451; now, clearinghouseState says 63.93552."""
    gos = model["gos"]
    assert [g["commit"] for g in gos] == ["40a98082", "737fb4ba", None]
    assert gos[-1]["in_force"] and gos[0]["modules"] == 3
    assert gos[0]["value"] == (1791697680063, D("90.601967"))
    assert gos[1]["value"] == (1791888480048, D("76.09451"))
    assert model["now"] == {"value": D("63.93552"), "positions": 0, "open_orders": 0}


def test_timeline_holds_gos_breaker_and_exits(model):
    texts = [x[2] for x in model["timeline"]]
    assert any(t.startswith("armé : Vincent 2026-10-11: STOP on S1 and S2") for t in texts)
    assert any("GO Vincent sur `737fb4ba`" in t for t in texts)
    assert any(t == "#76 PYTH fermé : cross margin" for t in texts)
    #: the breaker armed on 2026-10-08 belongs to the earlier campaign
    assert not any("RSI" in t for t in texts)
    assert [x[0] for x in model["timeline"]] == sorted(x[0] for x in model["timeline"])


def test_the_draft_says_it_is_a_draft_and_what_remains(model):
    text = cr.render(model, draft=True)
    assert text.startswith("# Bilan de campagne Testnet — `strategies-testnet-2026-10-11`")
    assert "**BROUILLON**" in text and "## À compléter au 2026-10-18 18:00:00 UTC" in text
    final = cr.render(model, draft=False)
    assert "BROUILLON" not in final and "À compléter" not in final


def test_an_earlier_campaign_s_trade_is_named_never_counted(snap, model):
    """The dashboard's Performance page counts every trade of the account (9 on 2026-10-15, −35.67 $): the review
    counts this campaign's only, and names the filled ones before its first GO. AAVE #3 (2026-10-04) filled."""
    assert model["earlier"] == []                      # the fixture keeps AAVE #3's send, not its fill
    with (snap / "momentum-breakout" / "testnet" / "trades.jsonl").open("a") as f:
        f.write(json.dumps({"event": "entry", "intention_id": "paper-momentum-breakout-swing-3-20261004T0400Z",
                            "avg": "181.57", "filled": "0.5", "fill_ms": 1791093878468,
                            "at_ms": 1791093880574}) + "\n")
    m = cr.collect(snap, CAMPAIGN)
    assert m["earlier"] == [3] and [t["number"] for t in m["trades"]] == [76, 59]
    assert "**Hors de ce bilan** : 1 trade(s) rempli(s)" in cr.render(m, draft=True)


def test_the_regeneration_keeps_the_account_history_durably(model):
    text = cr.render(model, draft=True)
    assert "KEEP=~/.cache/openinterests/campaign-review" in text and "/private/tmp" not in text


def test_render_is_pure_and_deterministic(model, monkeypatch):
    import urllib.request

    def no_network(*a, **k):
        raise AssertionError("the review reads the network")
    monkeypatch.setattr(urllib.request, "urlopen", no_network)
    a = cr.render(cr.collect(SNAP, CAMPAIGN), draft=True)
    b = cr.render(cr.collect(SNAP, CAMPAIGN), draft=True)
    assert a == b


def test_fetch_reads_public_info_only(tmp_path):
    asked = []

    def post(body):
        asked.append(body["type"])
        return {"userFills": [], "userFunding": [], "clearinghouseState": {"marginSummary": {"accountValue": "1"}},
                "frontendOpenOrders": [], "portfolio": []}[body["type"]]
    cr.fetch(tmp_path, "0xabc", now_ms=1792065816000, post=post)
    assert set(asked) == {"userFills", "userFunding", "clearinghouseState", "frontendOpenOrders", "portfolio"}
    assert json.loads((tmp_path / "testnet-public" / "read.json").read_text()) == {
        "read_at_ms": 1792065816000, "account": "0xabc"}
    assert (tmp_path / "testnet-public" / "portfolio-20261015T120336Z.json").exists()


def test_no_key_beside_the_review(tmp_path):
    assert cr.main(["render", "--snapshot", str(SNAP), "--campaign", CAMPAIGN], environ={"HL_AGENT_KEY": "x"}) == 2


def test_the_review_is_outside_the_gos_fingerprint():
    """The review must never close the running campaign: no file of it is in the GO's digest."""
    from openinterests.research.momentum_breakout import campaign
    names = set(campaign.modules_digest())
    assert not any("campaign_review" in n for n in names)


def test_a_read_after_the_campaign_counts_nothing_past_its_end(snap):
    """The final review is read after the end (2026-10-19 09:14 for an end at 2026-10-18 18:00): a pass and a
    proposal after the end belong to no campaign — never counted in it. The account is still the one read."""
    end = 1792346400000                                      # 2026-10-18 18:00:00 UTC, the GOs' not_after
    read = json.loads((snap / "testnet-public" / "read.json").read_text())
    (snap / "testnet-public" / "read.json").write_text(json.dumps(dict(read, read_at_ms=end + 15 * 3_600_000)))
    before = {(s["id"], s["version"]): s for s in cr.collect(snap, CAMPAIGN)["strategies"]}
    mb = ("momentum-breakout-swing", 6)
    line = {"close": "2026-10-18T20:00:00.000Z", "close_ms": end + 2 * 3_600_000, "issued": 0, "status": "done",
            "not_issued": {}, "strategies": [{"id": mb[0], "version": mb[1], "sha256": "x"}]}
    with (snap / "momentum-breakout" / "recommendations" / "closes.jsonl").open("a") as f:
        f.write(json.dumps(line) + "\n")
    with (snap / "approval" / "intentions.jsonl").open("a") as f:
        f.write(json.dumps({"event": "proposée", "intention_id": "paper-rec-999-20261018T2005Z",
                            "not_before": "2026-10-18T20:05:00Z", "not_after": "2026-10-18T23:59:00Z",
                            "strategy": {"id": mb[0], "version": mb[1]}}) + "\n")
    m = cr.collect(snap, CAMPAIGN)
    after = {(s["id"], s["version"]): s for s in m["strategies"]}
    assert after[mb]["passes"] == before[mb]["passes"]
    assert after[mb]["proposed"] == before[mb]["proposed"]
    assert m["as_of_ms"] == end + 15 * 3_600_000


def test_each_go_period_says_its_proposals_and_its_orders(model):
    """The review tells each code period apart (PILOTAGE, 2026-10-18: three periods that day): from a GO to the
    next, the proposals sent to Telegram and the orders sent. INJ #59 left at 2026-10-13 12:17:53, after the GO of
    12:15:33 (in force), none between the GO of 11:22:30 on 737fb4ba and it; PYTH #76 at 2026-10-12 20:20:22, under
    the first GO. Every proposal and order falls in exactly one period."""
    gos = model["gos"]
    assert [g["orders"] for g in gos] == [[76], [], [59]]
    assert sorted(n for g in gos for n in g["orders"]) == sorted(t["number"] for t in model["trades"])
    assert sum(g["proposed"] for g in gos) == sum(s["proposed"] for s in model["strategies"])
    text = cr.render(model, draft=False)
    assert "| GO | Commit | Valeur USDC | Point lu | Propositions | Ordres |" in text
