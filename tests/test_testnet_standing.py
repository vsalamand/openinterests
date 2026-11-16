"""TESTNET, THE PRODUCT'S PERMANENT TEST ENVIRONMENT (Vincent, 2026-11-02).

Qualification campaigns are abandoned: on Testnet, a standing authorization names the network, the account and
itself — no window, no campaign, no digest frozen by a GO to re-pin at every change. What stays: the operator's
disarming (now naming the authorization), the withdrawal gate, the confirmations, the Profile's risk, the positions'
protections — and the code's traceability: the trader journals the commit and the digest it runs, refuses a checkout
whose tracked files differ from its commit, and opens nothing once its code changed under it until it is restarted.
Mainnet keeps its GO: a standing authorization never opens it.
"""
from __future__ import annotations

import json

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.momentum_breakout import campaign, network
from openinterests.research.momentum_breakout import telegram as tg
from tests.momentum_testnet_double import ACCOUNT
from tests.test_momentum_testnet_trader import TN, _unblock
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

NAME = "testnet-standing-2026-11-02"
CLEAN = {"commit": "a" * 40, "why": ""}


def _standing(tn, **over):
    go = {"authorization": NAME, "network": network.TESTNET, "account": ACCOUNT}
    go.update(over)
    tn.p["go"].write_text(json.dumps(go))


def _scene(tmp_path, monkeypatch, code=CLEAN, disarm=NAME):
    monkeypatch.setattr(campaign, "code_identity", lambda repo=None: dict(code))
    tn = TN(tmp_path, go=False)
    _standing(tn)
    if disarm:
        _unblock()(journal_path=tn.p["journal"], candidate=tg.STRATEGY_ID, run=disarm,
                   why="Vincent 2026-11-02: Testnet is the permanent test environment")
    tn.restart()
    return tn


def test_a_standing_authorization_needs_no_window_and_no_digest(tmp_path):
    p = tmp_path / "go.json"
    p.write_text(json.dumps({"authorization": NAME, "network": "testnet", "account": ACCOUNT}))
    #: years later, after any change of code: still read
    go = campaign.read_go(p, account=ACCOUNT, now_s=4_000_000_000, digest={"other": "code"})
    assert campaign.authority(go) == NAME


@pytest.mark.parametrize("over, why", [
    ({"account": "0x" + "1" * 40}, "another account"),
    ({"authorization": " "}, "names no authorization"),
    ({"network": "mainnet"}, "Testnet only"),
    ({"not_after": "2030-01-01T00:00:00Z"}, "a field too many"),
])
def test_a_standing_authorization_is_closed_and_bound(tmp_path, over, why):
    p = tmp_path / "go.json"
    p.write_text(json.dumps(dict({"authorization": NAME, "network": "testnet", "account": ACCOUNT}, **over)))
    with pytest.raises(ExecutionRefusal, match=why):
        campaign.read_go(p, account=ACCOUNT, now_s=0)


def test_mainnet_never_opens_on_a_standing_authorization(tmp_path, monkeypatch):
    monkeypatch.setenv(network.ENV, network.MAINNET)
    p = tmp_path / "go.json"
    p.write_text(json.dumps({"authorization": NAME, "network": "mainnet", "account": ACCOUNT}))
    with pytest.raises(ExecutionRefusal, match="Testnet only"):
        campaign.read_go(p, account=ACCOUNT, now_s=0)


def test_the_trader_opens_and_journals_the_code_it_runs(tmp_path, monkeypatch, sdk_types):
    tn = _scene(tmp_path, monkeypatch)
    assert tn.trader.opened, tn.trader.why_closed
    lines = tn.trader._lines()
    running = [l for l in lines if l["event"] == "code_running"]
    assert running[-1]["commit"] == CLEAN["commit"]
    assert running[-1]["modules_sha256"] == campaign.fingerprint(campaign.modules_digest())
    assert [l for l in lines if l["event"] == "campaign_open"][-1]["campaign"] == NAME


def test_a_disarming_must_name_the_standing_authorization(tmp_path, monkeypatch, sdk_types):
    tn = _scene(tmp_path, monkeypatch, disarm="qualification-testnet-2026-10-30")
    assert not tn.trader.opened
    assert "never recycled" in tn.trader.why_closed


def test_an_armed_breaker_still_closes_testnet(tmp_path, monkeypatch, sdk_types):
    tn = _scene(tmp_path, monkeypatch, disarm=None)
    assert not tn.trader.opened
    assert "circuit breaker is armed" in tn.trader.why_closed


def test_code_that_differs_from_its_commit_opens_nothing(tmp_path, monkeypatch, sdk_types):
    tn = _scene(tmp_path, monkeypatch, code={"commit": "a" * 40, "why": "tracked files differ from the running commit"})
    assert not tn.trader.opened
    assert "differ from the running commit" in tn.trader.why_closed


def test_an_unread_commit_is_never_a_clean_checkout(tmp_path, monkeypatch, sdk_types):
    tn = _scene(tmp_path, monkeypatch, code={"commit": None, "why": "the running commit could not be read"})
    assert not tn.trader.opened


def test_code_changed_under_the_running_trader_opens_nothing_until_restarted(tmp_path, monkeypatch, sdk_types):
    tn = _scene(tmp_path, monkeypatch)
    assert tn.trader._campaign_still_open()
    real = campaign.modules_digest()
    monkeypatch.setattr(campaign, "modules_digest", lambda: dict(real, **{"changed.py": "0" * 64}))
    assert not tn.trader._campaign_still_open()
    assert "restart" in tn.trader.why_closed
    tn.restart()
    assert tn.trader.opened
    assert tn.trader._lines()[-1]["event"] == "campaign_open"


def _a_listed_module_moved_away(monkeypatch):
    monkeypatch.setattr(campaign, "ORDER_PATH", (*campaign.ORDER_PATH, "research/moved_away.py"))
    monkeypatch.setattr(campaign, "_CLOSURES", {})


def test_a_listed_order_module_absent_at_start_opens_nothing(tmp_path, monkeypatch, sdk_types):
    """Beta Mainnet mandate §10.3 step 1: the trader starts, the fingerprint refuses — no crash, nothing opens."""
    tn = _scene(tmp_path, monkeypatch)
    _a_listed_module_moved_away(monkeypatch)
    tn.restart()
    assert not tn.trader.opened
    assert "research/moved_away.py" in tn.trader.why_closed


def test_a_listed_order_module_gone_under_the_running_trader_closes_it(tmp_path, monkeypatch, sdk_types):
    tn = _scene(tmp_path, monkeypatch)
    assert tn.trader._campaign_still_open()
    _a_listed_module_moved_away(monkeypatch)
    assert not tn.trader._campaign_still_open()
    assert "research/moved_away.py" in tn.trader.why_closed


def test_a_withdrawal_the_key_could_make_still_closes_testnet(tmp_path, monkeypatch, sdk_types):
    from tests.test_momentum_testnet_trader import Gate
    monkeypatch.setattr(campaign, "code_identity", lambda repo=None: dict(CLEAN))
    tn = TN(tmp_path, go=False, gate=Gate(outcome="accepted"))
    _standing(tn)
    _unblock()(journal_path=tn.p["journal"], candidate=tg.STRATEGY_ID, run=NAME, why="test")
    tn.restart()
    assert not tn.trader.opened


def test_the_code_identity_reads_this_checkout():
    ident = campaign.code_identity()
    assert ident["commit"] is None or len(ident["commit"]) == 40


def test_a_tracked_file_changed_after_its_commit_is_named(tmp_path):
    import subprocess

    def git(*a):
        subprocess.run(["git", "-C", str(tmp_path), *a], check=True, capture_output=True)
    git("init", "-q")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "m.py").write_text("x = 1\n")
    git("add", ".")
    git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "c")
    clean = campaign.code_identity(tmp_path)
    assert clean["why"] == "" and len(clean["commit"]) == 40
    (tmp_path / "src" / "m.py").write_text("x = 2\n")
    assert "src/m.py" in campaign.code_identity(tmp_path)["why"]
    assert campaign.code_identity(tmp_path / "nowhere")["commit"] is None
