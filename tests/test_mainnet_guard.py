"""The Mainnet guard asks Vincent only for his gestures, and once per ratified PR and head (adversarial review of
f9cc9a19; Vincent, 2026-11-29: « je ne veux plus avoir à valider des commandes bash à tout bout de champs »)."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import mainnet_guard  # noqa: E402

MAIN_SHA, BRANCH_SHA = "1184537c" + "0" * 32, "deadbeef" + "0" * 32
KIT = "ssh -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config mnew"


def _reason(command, installed=True, confirmed=None, tmp=None):
    return mainnet_guard.reason(command, on_main=lambda sha: sha.startswith("1184537c"), installed=lambda: installed,
                                confirmed=confirmed or (tmp / "none.json" if tmp else Path("/nonexistent/x.json")))


#: COMMANDS OF THE WEEK THAT ASKED A CLICK AND ARE DECIDED GESTURES — read in the transcripts of 2026-11-28 and 29
PASS = [
    f"{KIT} 'readlink -f /srv/openinterests-mainnet/current'",
    f"{KIT} 'systemctl cat \"openinterests-mainnet-markets-facts.service\" | grep -E Exec'",
    f"{KIT} 'cd /etc/openinterests-mainnet && python3 -c \"import json;a=json.load(open(\\\"go.20261128.json\\\"));print(a[\\\"commit\\\"])\"'",
    f"{KIT} 'grep -c \"z-index:38\" /srv/openinterests-mainnet/current/src/oi.css'",
    "cat ~/.cache/openinterests/mainnet-gestes/acces/ssh_config | grep -v -i identityfile",
    "ssh vps-mainnet 'cd /root/openinterests && python3 scripts/machine/incidents.py check'",
    f"{KIT} 'nohup bash /srv/openinterests-mainnet/current/deploy/mainnet-swap.sh {MAIN_SHA} > /tmp/swap.log 2>&1 &'",
    f"scp -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config proof.json mnew:/etc/openinterests-mainnet/proofs/{MAIN_SHA}.json",
    "ssh root@64.31.63.249 'rm -rf /tmp/x'",                          # Testnet: not this guard's
    "/Users/vsalamand/Claude/openinterests/scripts/merge_when_green.sh 1553",
]

#: VINCENT'S GESTURES, EACH STILL ASKING
ASK = {
    f"{KIT} 'rm /etc/openinterests-mainnet/trading.env'": "trading switch",
    f"{KIT} 'touch /etc/openinterests-mainnet/trading.env'": "trading switch",
    f"{KIT} 'python3 -c \"import json;json.dump(g, open(\\\"/etc/openinterests-mainnet/go.json\\\",\\\"w\\\"))\"'": "GO",
    f"{KIT} 'cp go.new.json /etc/openinterests-mainnet/go.json'": "GO",
    f"{KIT} 'cat /etc/openinterests-mainnet/approval.env'": "secret",
    f"{KIT} 'systemctl show openinterests-mainnet-web -p Environment'": "secret",
    f"{KIT} 'grep -r OI_AGENT_KEY /etc/openinterests-mainnet/'": "secret",
    f"{KIT} 'rm -rf /var/lib/openinterests-mainnet/journal'": "deleting",
    "ssh vps-mainnet 'systemctl stop openinterests-mainnet-trader'": "stopping",
    "rm -rf ~/.cache/openinterests/mainnet-gestes": "deleting",
    "tar czf /tmp/kit.tgz ~/.cache/openinterests/mainnet-gestes": "access kit",
    "cat ~/.cache/openinterests/mainnet-gestes/acces/id_ed25519_mnew": "access kit",
    f"{KIT} 'bash /srv/openinterests-mainnet/current/deploy/mainnet-swap.sh {BRANCH_SHA}'": "not a commit of origin/main",
    f"scp -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config p.json mnew:/etc/openinterests-mainnet/proofs/{BRANCH_SHA}.json": "not a commit",
}


@pytest.mark.parametrize("command", PASS)
def test_a_decided_gesture_passes_to_auto_mode(command):
    assert _reason(command) is None


@pytest.mark.parametrize("command,what", sorted(ASK.items()))
def test_vincent_s_gesture_asks(command, what):
    said = _reason(command)
    assert said and what in said, said


def test_without_this_project_s_auto_mode_rules_a_mainnet_read_asks():
    """Finding 2: the ask rules leave at merge; until main's rules are installed, the classifier would judge alone."""
    assert "auto mode rules" in _reason(f"{KIT} 'readlink -f /srv/openinterests-mainnet/current'", installed=False)


def test_a_ratified_merge_asks_once_per_pr_and_head_then_never_on_its_retries(tmp_path):
    """Finding 3: the click shows the PR and the head Vincent's words cover; a retry of the same call asks nothing; a
    new head or another PR asks again."""
    confirmed = tmp_path / "confirmed.json"
    call = ('/Users/vsalamand/Claude/openinterests/scripts/merge_when_green.sh 1568 --ratified "« Ok pour R8 »" '
            '--ratified-head 829d9595aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa')
    assert "1568 at head 829d9595" in _reason(call, confirmed=confirmed)
    mainnet_guard.post(io.StringIO(json.dumps({"tool_input": {"command": call}})), confirmed)
    assert _reason(call, confirmed=confirmed) is None
    assert _reason(call.replace("829d9595", "11112222"), confirmed=confirmed)
    assert _reason(call.replace("1568", "1570"), confirmed=confirmed)


def test_the_hook_answers_ask_in_claude_code_s_format(monkeypatch, capsys):
    monkeypatch.setattr(mainnet_guard, "_rules_installed", lambda: True)
    ev = {"tool_name": "Bash", "tool_input": {"command": "ssh vps-mainnet 'systemctl stop x'"}}
    assert mainnet_guard.pre(io.StringIO(json.dumps(ev))) == 0
    out = json.loads(capsys.readouterr().out)["hookSpecificOutput"]
    assert out["hookEventName"] == "PreToolUse" and out["permissionDecision"] == "ask"


def test_a_broken_event_never_blocks(capsys):
    assert mainnet_guard.pre(io.StringIO("not json")) == 0
    assert capsys.readouterr().out == ""


def test_the_hooks_are_registered():
    hooks = json.loads((ROOT / ".claude" / "settings.json").read_text())["hooks"]
    pre = [h["command"] for m in hooks["PreToolUse"] if m["matcher"] == "Bash" for h in m["hooks"]]
    post = [h["command"] for m in hooks["PostToolUse"] if m["matcher"] == "Bash" for h in m["hooks"]]
    assert any("mainnet_guard.py\" pre" in c for c in pre) and any("mainnet_guard.py\" post" in c for c in post)
