"""THE CIRCUIT'S NETWORK, CHOSEN ONCE (Mainnet readiness plan, M1; ratified by Vincent 2026-10-19).

One deployment runs one network, `OI_NETWORK`, without a default. The GO must name it; Mainnet's transport carries the
consent; each network keeps its own files; a position is managed on its own network, and the trader does not start
on one while the other holds an open trade. AN ADMITTED POSITION IS STILL MANAGED when its GO ends or changes: its
stop moves, it closes — only a new entry is refused. Nothing here reaches a network.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import rendering
from openinterests.research.momentum_breakout import campaign, network
from openinterests.research.momentum_breakout import testnet as tn_mod
from openinterests.research.momentum_breakout import trader as T
from tests.test_momentum_close_position import ask_close, closes, until_closed
from tests.test_momentum_testnet_trader import (ACCOUNT, Book, _CloidSigner, opened, utc)
from tests.test_swing_move_stop import ask, stops
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

ROOT = Path(__file__).resolve().parents[1]


def _script():
    spec = importlib.util.spec_from_file_location("momentum_trader", ROOT / "scripts" / "machine" / "momentum_trader.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _env(tmp_path, net):
    return {"OI_MOMENTUM_DIR": str(tmp_path / "m"), "OI_APPROVAL_DIR": str(tmp_path / "a"),
            "OI_TG_TOKEN_AGENT": "t", "OI_TG_CHAT_AGENT": "1", "HL_ACCOUNT_ADDRESS": ACCOUNT,
            **({"OI_NETWORK": net} if net is not None else {})}


@pytest.mark.parametrize("value", [None, "", "Testnet", "paper", "main"])
def test_an_unset_or_unknown_network_is_refused_never_testnet_by_default(value, tmp_path, monkeypatch):
    env = {} if value is None else {"OI_NETWORK": value}
    with pytest.raises(network.NetworkUnset):
        network.current(env)
    monkeypatch.delenv("OI_NETWORK")
    assert _script().main(_env(tmp_path, value)) == 2


@pytest.mark.parametrize("net", ["testnet", "mainnet"])
def test_the_process_builds_on_its_unit_s_network_and_mainnet_carries_the_consent(net, tmp_path, monkeypatch, sdk_types):
    monkeypatch.setenv("OI_NETWORK", net)
    book = Book()
    trader = _script().build(_env(tmp_path, net), telegram=object(), signer=_CloidSigner(book.signer), http=book.http)
    try:
        assert trader.tx.network == net and trader.account == ACCOUNT
        assert trader.p["dir"] == tmp_path / "m" / net
    finally:
        trader.close()


def _other_log(root, *lines):
    other = root / "mainnet"
    other.mkdir(parents=True, exist_ok=True)
    (other / T.TRADES).write_text("\n".join(json.dumps(l) for l in lines))
    return other / T.TRADES


def test_a_trade_open_on_the_other_network_opens_no_new_entry_here(tmp_path, sdk_types):
    """The trade on the other network names itself; this network's campaign stays closed — no new entry."""
    _other_log(tmp_path / "m" / "sc", {"event": "entry", "intention_id": "paper-rec-7-x"},
               {"event": "entry", "intention_id": "paper-rec-8-x"}, {"event": "closed", "intention_id": "paper-rec-8-x"})
    assert T.open_elsewhere(tmp_path / "m" / "sc", "testnet") == ["paper-rec-7-x"]
    assert T.open_elsewhere(tmp_path / "none", "testnet") == []                 # no log: no trade


@pytest.mark.parametrize("unreadable", ["a directory", "not json"])
def test_an_unreadable_log_on_the_other_network_is_unknown_never_flat(unreadable, tmp_path):
    """Independent review, 2026-10-19: a log that exists and does not read is UNKNOWN — never « no trade open »."""
    path = tmp_path / "mainnet" / T.TRADES
    path.parent.mkdir(parents=True)
    if unreadable == "a directory":
        path.mkdir()                                     # an OSError on read, as a permission refused would be
    else:
        path.write_text("{not json")
    with pytest.raises(T.ElsewhereUnread, match="whether a trade is open there is unknown"):
        T.open_elsewhere(tmp_path, "testnet")


@pytest.mark.parametrize("other", ["open", "unreadable"])
def test_with_the_other_network_open_or_unknown_a_position_here_is_still_managed_and_closed(other, tmp_path,
                                                                                              sdk_types):
    """No new entry here, and the position admitted here keeps its stop, moves it, and closes."""
    tn = opened(tmp_path)
    tn.cycle()
    path = tn.sc.root / "mainnet" / T.TRADES
    path.parent.mkdir(parents=True, exist_ok=True)
    if other == "open":
        path.write_text(json.dumps({"event": "entry", "intention_id": "paper-rec-9-x"}))
    else:
        path.mkdir()
    tn.restart()
    assert not tn.trader.opened and ("unknown" in tn.trader.why_closed if other == "unreadable"
                                     else "still open on mainnet" in tn.trader.why_closed)
    ask(tn, "3.40")
    tn.cycle()
    assert stops(tn) == [__import__("decimal").Decimal("3.4")]
    ask_close(tn)
    tn.cycle()
    until_closed(tn)
    assert tn.held() == 0 and [l["outcome"] for l in tn.log("closed")] == ["closed by you"]


def _go(tmp_path, net):
    go = tmp_path / "go.json"
    go.write_text(json.dumps({"campaign": "c", "network": net, "account": "0xA", "modules_sha256": {"x": "y"},
                              "not_before": "2026-01-01T00:00:00Z", "not_after": "2099-01-01T00:00:00Z"}))
    return go


@pytest.mark.parametrize("unit, go, opens", [("testnet", "testnet", True), ("mainnet", "mainnet", True),
                                             ("testnet", "mainnet", False), ("mainnet", "testnet", False)])
def test_the_go_names_the_circuit_s_network_or_opens_nothing(unit, go, opens, tmp_path, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", unit)
    path = _go(tmp_path, go)
    if opens:
        assert campaign.read_go(path, account="0xA", now_s=1.8e9, digest={"x": "y"})["network"] == unit
    else:
        with pytest.raises(ExecutionRefusal, match=f"another network than the trader's \\({unit}\\)"):
            campaign.read_go(path, account="0xA", now_s=1.8e9, digest={"x": "y"})


def test_a_recommendation_is_an_order_on_mainnet_a_former_momentum_plan_never(monkeypatch):
    rec = {"network": "mainnet", "intention_id": "paper-rec-9-20261019T1200Z", "strategy_id": "paper:fade"}
    monkeypatch.setattr(rendering, "carte_recommandation", lambda p: p is rec)
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    assert rendering.est_testnet(rec)
    assert not tn_mod.is_testnet({"network": "testnet", "strategy_id": "paper:momentum-breakout-swing"})
    assert tn_mod.venue() == "Hyperliquid Mainnet"
    monkeypatch.setenv("OI_NETWORK", "testnet")
    assert not rendering.est_testnet(rec) and tn_mod.venue() == "Hyperliquid Testnet"


def test_each_network_keeps_its_own_files(tmp_path, monkeypatch):
    assert T.paths(tmp_path, "mainnet")["go"] == tmp_path / "mainnet" / T.GO
    assert T.paths(tmp_path)["journal"] == tmp_path / T.TESTNET_DIR / T.JOURNAL      # the suite's circuit
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    assert T.paths(tmp_path)["trades"] == tmp_path / "mainnet" / T.TRADES


@pytest.mark.parametrize("ended", ["window", "code"])
def test_an_admitted_position_is_still_managed_after_its_go_ended(ended, tmp_path, sdk_types):
    """Review 2026-10-19: a GO expired or modified never prevents the protection or the close of an admitted
    position — its stop is moved, it closes; only a new entry is refused."""
    tn = opened(tmp_path)
    tn.cycle()
    assert stops(tn) == [__import__("decimal").Decimal("3.18")]
    if ended == "window":
        tn.write_go(not_before=utc(tn.sc.t - 7200), not_after=utc(tn.sc.t - 60))
    else:
        tn.write_go(modules_sha256={"another": "code"})
    tn.restart()
    assert not tn.trader.opened
    ask(tn, "3.40")
    tn.cycle()
    assert stops(tn) == [__import__("decimal").Decimal("3.4")]          # protected, and moved
    ask_close(tn)
    tn.cycle()
    [sale] = closes(tn)
    until_closed(tn)
    assert tn.held() == 0 and [l["outcome"] for l in tn.log("closed")] == ["closed by you"]
