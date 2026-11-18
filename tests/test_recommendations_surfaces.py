"""LOT 3 OF THE ACTIVATION MANDATE: the recommendations on the Screener — a row by market,
the strategy's name, its page — and in Telegram — one card each, sent once, with no button
(a message is not an order, proof 7); the risk on the reference amount a dated estimate."""
from __future__ import annotations

import json

import pytest

from openinterests.research import recommendations as recs
from openinterests.research.momentum_breakout import ui

NOW = 1791_500_000_000


def rec(coin="AVAX", side="long", valid=NOW + 3_600_000, **over):
    r = {"schema": "strategy-recommendation/1", "id": f"fade--{coin}-1791496800000", "issued_at": "2026-10-09T12:00:30.000Z",
         "close": "2026-10-09T12:00:00.000Z", "strategy": {"id": "fade", "name": "Divergence fade", "version": 1,
                                                          "sha256": "3f2a9c41aa" + "0" * 54},
         "network": "mainnet", "instrument": coin, "direction": side,
         "entry": {"reference_price": "11.18", "worst_entry": "11.295", "how": "the close of the signal candle"},
         "stop": "10.933", "target": {"price": "12.019", "kind": "2 R"}, "valid_until": "2026-10-10T12:00:00.000Z",
         "valid_until_ms": valid, "risk": {"base": "reference", "base_amount": "500", "base_set_at": "2026-10-02T10:00:00.000Z",
                                          "estimate": True, "per_plan": "0.01", "size": "13.81", "loss": "5.00"},
         "beyond_limits": [], "verdicts": [], "status": "open", "events": []}
    r.update(over)
    return r


def write(root, *rs):
    d = root / recs.DIR
    d.mkdir(parents=True, exist_ok=True)
    for r in rs:
        (d / f"{r['id']}.json").write_text(json.dumps(r))


def test_a_recommendation_has_the_frozen_trade_page_like_a_momentum_plan(tmp_path):
    """Vincent, 2026-10-11: no page of its own — Momentum's trade path, common to every strategy: the same trade
    page (chart, trade block, Approve then Confirm, Testnet), at its trade's address; no `rec-` page any more. No
    Markets row: Markets lists markets, not plans (manual trade process mandate, revision 6, A4)."""
    from openinterests.research import recommendations_telegram as rt
    from openinterests.research.machine.l4.proposal import Proposer
    from openinterests.research.momentum_breakout import market, pages as mpages
    avax = rec(valid=NOW + 3_600_000)
    write(tmp_path, avax, rec("DOGE", valid=NOW - 1), {**avax, "id": "fade--AVAX-2"})
    approval = tmp_path / "approval"
    approval.mkdir()
    w = Proposer(approval / "intentions.jsonl", strategy_id="rec:fade")
    w.propose(rt.proposal(avax, 7, NOW // 1000, off="Testnet orders are not authorized"), boundary=7)
    w.close()
    fs = mpages.rec_fiches(tmp_path, approval, NOW)
    #: one plan per (strategy, market): the proposed one; the expired one and the one never proposed gone
    assert [(f["instrument"], f["plan_id"], f["approval"]["number"]) for f in fs] == [("AVAX", avax["id"], 7)]
    files = ui.pages(fs, capture=None, now_ms=NOW)
    home = files["markets/index.html"]
    assert 'data-kind="plan"' not in home and "Divergence fade" not in home
    assert not [k for k in files if k.startswith("rec-")]
    page = market.pages(fs, root=None, capture=None, marks={"AVAX": "11.2"}, scan=None, now_ms=NOW)[
        ui.file_of(ui.trade_href("AVAX", 7))]
    for want in ('id="oidecide" data-plan="fade--AVAX-1791496800000"', "Testnet"):
        assert want in page, want
    assert ">Mainnet<" not in page


def test_the_script_refuses_without_its_settings_or_next_to_a_key_and_runs_with_them(tmp_path, capsys):
    """Timeframe mandate §5, lot 6: this script is THE notifier now (Momentum's retired) — it no longer does nothing.
    Refused (2) without any one of its four settings or next to anything that names a key; with them, a run (0):
    the recommendation's list is held for its card's picture, and the run says what it did."""
    import importlib.util
    from pathlib import Path
    from tests.l4_telegram_double import TelegramDouble
    spec = importlib.util.spec_from_file_location("rns", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "recommendations_notify.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    (tmp_path / "approval").mkdir()
    write(tmp_path, rec())
    #: production's notifier names the operator's account (none configured: nothing notified, tests/test_fresh_environment.py)
    from tests.conftest import SCENE_ACCOUNT
    (tmp_path / "operator.json").write_text(json.dumps({"address": SCENE_ACCOUNT}))
    environ = {"OI_MOMENTUM_DIR": str(tmp_path), "OI_APPROVAL_DIR": str(tmp_path / "approval"),
               "OI_TG_TOKEN_AGENT": "t", "OI_TG_CHAT_AGENT": "7"}
    double = TelegramDouble(jeton="t", chat=7)

    class NoRun:
        """The cards' pictures unit, never going: the list waits for its picture."""
        def active(self):
            return False

        def start(self):
            return None
    for name in environ:
        assert m.main({k: v for k, v in environ.items() if k != name}, transport=double,
                      clock=lambda: NOW / 1000, pictures=NoRun()) == 2, name
    assert m.main({**environ, "HL_AGENT_KEY": "x"}, transport=double, clock=lambda: NOW / 1000,
                  pictures=NoRun()) == 2
    assert m.main({**environ, "OI_TG_CHAT_AGENT": "not-a-chat"}, transport=double, clock=lambda: NOW / 1000,
                  pictures=NoRun()) == 2
    assert not double.envoyes and "refused: " in capsys.readouterr().err
    assert m.main(environ, transport=double, clock=lambda: NOW / 1000, pictures=NoRun()) == 0
    said = capsys.readouterr().out
    assert said.startswith("recommendations: ") and "no operator" not in said, said
    assert not double.envoyes                                  # held: no picture yet, no run of the pictures


def test_a_trade_running_keeps_its_page_after_the_recommendation_s_validity():
    """2026-10-12, WLD #56 (Ttttt): filled, its validity passed, its position's page led to the market. A filled
    recommendation's fiche stays active until its exit; the circuit's view is unchanged."""
    from openinterests.research import recommendations as recs
    from openinterests.research.momentum_breakout import ui
    r = rec(valid=1)
    fill = [{"kind": "filled", "at_ms": 2, "entry_price": "1", "size": "3", "intention_id": "paper-rec-56-x"}]
    f = recs.as_fiche(r, events=fill, attempt="paper-rec-56-x", number=56, now_ms=10)
    assert ui.is_open(f)
    assert recs.as_plan(r, 10, fill)["status"] == "closed"
    gone = recs.as_fiche(r, events=fill + [{"kind": "exit", "at_ms": 3}], attempt="paper-rec-56-x", number=56, now_ms=10)
    assert not ui.is_open(gone)


def _proposed(approval, *pairs):
    from openinterests.research.machine.l4 import registry
    approval.mkdir(parents=True, exist_ok=True)
    w = registry.Writer(approval / "intentions.jsonl")
    for n, rid, coin, sid in pairs:
        w.append({"event": "proposée", "strategy_id": sid, "coin": coin,
                  "intention_id": f"paper-{'rec' if sid.startswith('rec:') else 'momentum-breakout-swing'}-{n}-20261010T1605Z",
                  "objective": (f"recommendation {rid} · page http://dash/rec-{rid}.html" if sid.startswith("rec:")
                                else f"x · plan {rid}")})
    w.close()


def test_every_recommendation_once_proposed_keeps_its_page_and_its_former_link(tmp_path):
    """Vincent, 2026-10-12: the cards' « Recommendation › » links (`rec-<id>.html`) answered 404. Each leads to
    its trade's page; an expired one not taken is « Not taken · expired » with no decision; a number Momentum's
    cards also used (before one number source) gets its market beside it."""
    from openinterests.research.momentum_breakout import pages as mp
    root, approval = tmp_path / "m", tmp_path / "a"
    old, eth = rec("CRV", valid=NOW - 1000), rec("ETH", valid=NOW - 1000)
    oil = rec("xyz:BRENTOIL", valid=NOW - 1000)
    write(root, old, eth, oil)
    _proposed(approval, (37, old["id"], "CRV", "rec:fade"), (35, eth["id"], "ETH", "rec:fade"),
              (35, "mbs-BRENTOIL-x", "xyz:BRENTOIL", "paper:momentum-breakout-swing"),
              (44, oil["id"], "xyz:BRENTOIL", "rec:fade"))
    ended = mp.rec_ended(root, approval, NOW, set())
    assert {f["approval"]["number"] for f in ended} == {37, 35, 44}
    taken = set(mp.card_numbers(approval))
    links = mp.rec_addresses([], ended, approval, taken)
    assert 'url=/trade/37"' in links[f"rec-{old['id']}.html"]
    assert 'url=/trade/35-eth"' in links[f"rec-{eth['id']}.html"]
    #: the name the cards carry: « : » became « - » (rec-fade--xyz-BRENTOIL-….html)
    assert 'url=/trade/44"' in links["rec-fade--xyz-BRENTOIL-1791496800000.html"]
    from openinterests.research.momentum_breakout import trades
    page = trades.pages([f for f in ended if f["approval"]["number"] == 37], root=None, capture=None, marks={},
                        account=None, address=None)["trade/37/index.html"]
    assert "Not taken · expired" in page and "data-plan=" not in page and ">Approve" not in page
