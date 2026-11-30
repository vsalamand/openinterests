"""On Mainnet, a closed list of reads and the installation of a commit of main pass without a click; everything else asks
Vincent; a ratified merge asks once per PR and head (Vincent, 2026-11-29: « je ne veux plus avoir à valider des
commandes bash à tout bout de champs »; adversarial review of f9cc9a19 and its second pass on 795f4a78)."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import mainnet_guard  # noqa: E402

MAIN_SHA, BRANCH_SHA = "1184537c" + "a" * 32, "deadbeef" + "a" * 32
HEAD = "829d9595" + "b" * 32
KIT = "ssh -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config mnew"
SWAP = "systemd-run --unit=oi-swap-20261129 --property=StandardOutput=file:/root/oi-swap-20261129.log"


@pytest.fixture(autouse=True)
def _main(monkeypatch):
    monkeypatch.setattr(mainnet_guard, "on_main", lambda sha: sha.startswith("1184537c"))


def _reason(command, installed=True, confirmed=Path("/nonexistent/confirmed.json")):
    return mainnet_guard.reason(command, installed=lambda: installed, confirmed=confirmed)


#: COMMANDS OF THE WEEK THAT ASKED A CLICK AND ARE DECIDED GESTURES — read in the transcripts of 2026-11-28 and 29
PASS = [
    f"{KIT} 'readlink -f /srv/openinterests-mainnet/current'",
    f"{KIT} 'systemctl cat \"openinterests-mainnet-markets-facts.service\" 2>/dev/null | grep -E \"Exec\"'",
    f"{KIT} 'grep -c \"z-index:38;background:var(--oi-bg)\" /srv/openinterests-mainnet/current/src/oi.css'",
    f"{KIT} 'find /var/lib/openinterests-mainnet /srv/openinterests-mainnet/current -name oi.css'",
    f"{KIT} 'ls -d /root/openinterests /var/lib/openinterests-mainnet/momentum-breakout && git -C /root/openinterests log --oneline -1'",
    f"{KIT} 'journalctl -u openinterests-mainnet-web --since -1h | tail -20' > /private/tmp/s/web.log 2>&1",
    f"{KIT} 'systemctl is-active openinterests-mainnet-web; systemctl show openinterests-mainnet-web -p ActiveEnterTimestamp'",
    "cat ~/.cache/openinterests/mainnet-gestes/acces/ssh_config | grep -v -i identityfile",
    "ssh vps-mainnet 'cd /root/openinterests && PYTHONPATH=src python3 scripts/machine/incidents.py check'",
    f"{KIT} '{SWAP} bash /root/openinterests/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'nohup bash /root/openinterests/deploy/mainnet-swap.sh {MAIN_SHA} > /tmp/swap.log 2>&1 &'",
    f"{KIT} \"bash /root/openinterests/deploy/mainnet-env.sh replace '{MAIN_SHA}'\"",
    f"scp -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config /tmp/p.json mnew:/etc/openinterests-mainnet/proofs/{MAIN_SHA}.json",
    "scp vps-mainnet:/root/oi-swap-20261129.log /private/tmp/s/",
    "ssh root@64.31.63.249 'rm -rf /tmp/x'",                              # Testnet: not this guard's
    "/Users/vsalamand/Claude/openinterests/scripts/merge_when_green.sh 1553",
    "git status --short",
    "timeout 20 ssh vps-mainnet 'uptime'",
    'git commit -qm "The swap on vps-mainnet reads its proof"',
    "ssh vps-mainnet 'curl -fsS http://localhost:8787/health'",
    "ssh vps-mainnet 'date -u +%FT%T; sort -nr /srv/x | uniq -c'",
    f"{KIT} 'bash /root/openinterests/deploy/mainnet-env.sh check'",
    # the clone moves to a commit of main, the installation's own steps (deployer-mainnet, step 3)
    "scp -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config /tmp/s/mainnet-1184537c.bundle mnew:/root/",
    f"{KIT} 'git bundle verify -q /root/mainnet-1184537c.bundle && git -C /root/openinterests fetch -q "
    f"/root/mainnet-1184537c.bundle refs/deploy/mainnet:refs/deploy/mainnet && git -C /root/openinterests merge -q --ff-only {MAIN_SHA}'",
]

#: VINCENT'S GESTURES AND WHAT CANNOT BE READ — each asks; the second pass's counter-examples among them
ASK = [
    f"{KIT} 'rm /etc/openinterests-mainnet/trading.env'",
    f"{KIT} 'touch /etc/openinterests-mainnet/trading.env'",
    f"{KIT} 'cat > /etc/openinterests-mainnet/go.json' < go.json",
    "scp go.json vps-mainnet:/etc/openinterests-mainnet/go.json",
    "rsync -a go.json vps-mainnet:/etc/openinterests-mainnet/go.json",
    f"{KIT} 'install -m 0644 /etc/openinterests-mainnet/go.20261128.json /etc/openinterests-mainnet/go.json'",
    f"{KIT} 'cd /etc/openinterests-mainnet && python3 -c \"import json;print(json.load(open(\\\"go.json\\\")))\"'",
    "ssh vps-mainnet 'grep -r OI_ /etc/openinterests-mainnet/'",
    "ssh vps-mainnet 'cat /etc/openinterests-mainnet/*'",
    "ssh vps-mainnet 'systemctl show openinterests-mainnet-approval'",
    "ssh vps-mainnet 'systemctl show openinterests-mainnet-web -p Environment'",
    "ssh vps-mainnet env",
    "ssh vps-mainnet 'ps eww 1234'",
    "ssh vps-mainnet 'cat /proc/1234/environ'",
    "ssh vps-mainnet \"sqlite3 /var/lib/openinterests-mainnet/x.db 'DELETE FROM trades'\"",
    "ssh vps-mainnet ': > /var/lib/openinterests-mainnet/journal.jsonl'",
    "ssh vps-mainnet 'mv /var/lib/openinterests-mainnet/x /tmp/'",
    "ssh vps-mainnet 'git -C /root/openinterests reset --hard'",
    "ssh vps-mainnet 'journalctl --vacuum-time=1d'",
    "ssh vps-mainnet 'bash -s' < /tmp/fix.sh",
    f"{KIT} 'rm -rf /var/lib/openinterests-mainnet/journal'",
    "ssh vps-mainnet 'systemctl stop openinterests-mainnet-trader'",
    "ssh vps-mainnet 'find /var/lib/openinterests-mainnet -name \"*.tmp\" -delete'",
    "ssh vps-mainnet 'sed -i s/a/b/ /srv/openinterests-mainnet/current/x'",
    "ssh vps-mainnet",
    "rm -rf ~/.cache/openinterests/mainnet-gestes",
    "tar czf /tmp/kit.tgz ~/.cache/openinterests/mainnet-gestes",
    "cat ~/.cache/openinterests/mainnet-gestes/acces/id_ed25519_mnew",
    f"{KIT} 'bash /root/openinterests/deploy/mainnet-swap.sh {BRANCH_SHA}'",
    f"{KIT} \"bash deploy/mainnet-swap.sh $SHA\"",
    f"{KIT} 'bash deploy/mainnet-swap.sh'",
    f"scp -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config p.json mnew:/etc/openinterests-mainnet/proofs/{BRANCH_SHA}.json",
    "scp /tmp/x/proof.json vps-mainnet:/etc/openinterests-mainnet/proofs/",
    "ssh vps-mainnet \"cat $(ls /etc/openinterests-mainnet/*.env)\"",
    "ssh vps-mainnet 'python3 - <<EOF\nprint(1)\nEOF'",
    # the security review of 296da6e8
    "ssh vps-mainnet 'cat /etc/openinterests-*/approval.env'",
    "ssh vps-mainnet 'cat /e*/openinterests-mainnet/go.json'",
    "ssh vps-mainnet 'ls $HOME/../etc'",
    "bash -c \"ssh vps-mainnet 'rm -rf /var/lib/openinterests-mainnet/x'\"",
    "eval \"ssh vps-mainnet uptime\"",
    "timeout 30 ssh vps-mainnet 'systemctl stop openinterests-mainnet-trader'",
    "ssh vps-mainnet 'cat /srv/x > /tmp/../var/lib/openinterests-mainnet/x'",
    "ssh vps-mainnet 'diff <(cat /srv/a) /srv/b'",
    "ssh vps-mainnet 'git -c core.pager=sh log'",
    "ssh vps-mainnet 'git branch -D main'",
    "ssh vps-mainnet 'sed -n 1p /srv/x'",
    "ssh vps-mainnet 'awk \"{print}\" /srv/x'",
    "ssh vps-mainnet 'sort -o /srv/x /srv/x'",
    "ssh vps-mainnet 'find /srv -fprint /srv/out'",
    "ssh vps-mainnet 'curl -K /root/c http://localhost'",
    f"ssh vps-mainnet 'bash -c \"deploy/mainnet-swap.sh {MAIN_SHA}\"'",
    f"ssh vps-mainnet 'cp /tmp/evil /srv/openinterests-mainnet/current/deploy/mainnet-swap.sh'",
    "ssh vps-mainnet 'grep -r OI_ /'",
    "scp -r vps-mainnet:/ /tmp/x",
    # Vincent's objection of 2026-11-29: the swap that runs is the clone's, never a copy uploaded or written
    f"{KIT} '{SWAP} bash /root/mainnet-swap.sh {MAIN_SHA}'",             # the form of 2026-11-28
    f"{KIT} 'bash /tmp/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'bash /srv/openinterests-mainnet/current/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'bash deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'OI_SWAP_CLONE=/tmp/x bash /root/openinterests/deploy/mainnet-swap.sh {MAIN_SHA}'",
    "scp -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config /tmp/s/mainnet-swap.sh mnew:/root/",
    "scp -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config /tmp/s/x.bundle /tmp/s/mainnet-swap.sh mnew:/root/",
    f"{KIT} 'git -C /root/openinterests merge --ff-only {BRANCH_SHA}'",
    f"{KIT} 'git -C /root/openinterests checkout {MAIN_SHA}'",
    f"{KIT} 'git -C /root/openinterests fetch -q https://example.org/x.git'",
    f"{KIT} 'git -C /tmp/x merge --ff-only {MAIN_SHA}'",
    f"{KIT} 'echo x > /tmp/deploy/mainnet-swap.sh; bash /tmp/deploy/mainnet-swap.sh {MAIN_SHA}'",
    # the security review of 4e60f0fe
    f"{KIT} 'git -C /root/openinterests fetch /root/x.bundle --upload-pack=touch'",
    f"{KIT} 'git -C /root/openinterests fetch /root/x.bundle --upload-pack touch'",
    f"{KIT} 'git -C /root/openinterests fetch /root/x.bundle'",
    "scp -S ./evil.bundle /tmp/s/x.bundle mnew:/root/",
    "scp -o ProxyCommand=touch /tmp/s/x.bundle mnew:/root/",
    "scp -F /tmp/other_config /tmp/s/x.bundle mnew:/root/",
    "scp -F /tmp/x/mainnet-gestes/acces/ssh_config /tmp/s/x.bundle mnew:/root/",
    # the security review of 877b48d9: a leading assignment, then a wrapper with a forbidden option
    f"{KIT} 'PYTHONPATH=src systemd-run --setenv=OI_SWAP_CLONE=/tmp/x bash /root/openinterests/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'TZ=UTC sudo -E bash /root/openinterests/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'nice -n 5 env OI_SWAP_CLONE=/tmp/x bash /root/openinterests/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'runuser -u root -w OI_SWAP_CLONE -- bash /root/openinterests/deploy/mainnet-swap.sh {MAIN_SHA}'",
    # the security review of 45dc0ea6
    f"{KIT} 'systemd-run --setenv=OI_SWAP_CLONE=/tmp/x bash /root/openinterests/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'systemd-run -E OI_SWAP_CLONE=/tmp/x bash /root/openinterests/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'systemd-run --working-directory=/tmp bash /root/openinterests/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'systemd-run --property=Environment=OI_SWAP_CLONE=/tmp/x bash /root/openinterests/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'sudo -E bash /root/openinterests/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'bash /root/openinterests/deploy/mainnet-swap.sh 1184537c'",
    f"{KIT} 'git -C /root/openinterests merge --ff-only 1184537c'",
    f"{KIT} 'git -C /root/openinterests fetch /root/x.bundle refs/x:refs/heads/main'",
    f"{KIT} 'git -C /root/openinterests fetch /root/x.bundle refs/x:refs/deploy/1184537c'",
    # Vincent's objection of 2026-11-29: only check and replace of the installer pass
    f"{KIT} 'bash /root/openinterests/deploy/mainnet-env.sh prepare {MAIN_SHA}'",
    f"{KIT} 'bash /root/openinterests/deploy/mainnet-env.sh apply {MAIN_SHA}'",
    f"{KIT} 'bash /root/openinterests/deploy/mainnet-env.sh landing {MAIN_SHA}'",
    f"{KIT} 'bash /root/openinterests/deploy/mainnet-env.sh rollback'",
    f"{KIT} 'bash /root/openinterests/deploy/mainnet-env.sh keys'",
    f"{KIT} 'bash /root/openinterests/deploy/mainnet-env.sh {MAIN_SHA}'",
    # the security review of 09196448
    "ssh vps-mainnet 'LD_PRELOAD=/tmp/x.so cat /srv/a'",
    "ssh vps-mainnet 'env BASH_ENV=/tmp/x cat /srv/a'",
    "ssh vps-mainnet 'sort --compress-program=sh /srv/a'",
    "ssh vps-mainnet 'sort -T /srv /srv/a'",
    "ssh vps-mainnet 'uniq /srv/a /srv/b'",
    "ssh vps-mainnet 'date -s 2020-01-01'",
    "ssh vps-mainnet 'hostname evil'",
    "ssh vps-mainnet 'ss -K dst 1.2.3.4'",
    "ssh vps-mainnet 'curl -s file:///etc/shadow'",
    "ssh vps-mainnet 'curl -s -w @/etc/x http://localhost:8080/health'",
    "ssh vps-mainnet 'cat --x=$(id) /srv/a'",
    "python3 -c 'import os; os.system(\"vps-mainnet\")'",
    "git push vps-mainnet main",
]


@pytest.mark.parametrize("command", PASS)
def test_a_decided_gesture_passes_to_auto_mode(command):
    assert _reason(command) is None


@pytest.mark.parametrize("command", ASK)
def test_vincent_s_gesture_or_an_unreadable_command_asks(command):
    assert _reason(command), command


def test_replace_reads_its_proof_before_it_builds_anything():
    """Vincent's objection of 2026-11-29: the only installer verb that passes without a click must read the proof before
    the candidate's code runs (build_release: pip, its units.py)."""
    text = (ROOT / "deploy" / "mainnet-env.sh").read_text(encoding="utf-8")
    block = text.split("\n  replace)\n", 1)[1].split("\n    ;;\n", 1)[0]
    assert block.index('proof_holds "$NEW"') < block.index("build_release")
    prepare = text.split("\n  prepare)\n", 1)[1].split("\n    ;;\n", 1)[0]
    assert prepare.index("build_release") < prepare.index("preconditions")   # why `prepare` asks


#: `inspect` (dossier 79, lot 2 B): the installer's read for a diagnosis passes as `check` does — this exact gesture
INSPECT = "bash /root/openinterests/deploy/mainnet-env.sh inspect"


def test_the_installer_s_inspect_passes_without_a_click_as_check_does():
    assert _reason(f'{KIT} "{INSPECT}"') is None
    assert _reason(f"{KIT} '{INSPECT}'") is None


@pytest.mark.parametrize("remote", [
    "bash /root/openinterests/deploy/mainnet-env.sh inspector",                        # another verb, unknown
    "bash /root/openinterests/deploy/mainnet-env.sh status",
    "bash /root/openinterests/deploy/mainnet-env.sh",
    f"{INSPECT} {MAIN_SHA}",                                                            # an argument after it
    f"{INSPECT} --all",
    f"{INSPECT} check",
    f"{INSPECT} > /root/inspect.txt",                                                   # a redirection that writes
    f"{INSPECT} > /srv/openinterests-mainnet/current/x",
    f"{INSPECT} 2> /var/lib/openinterests-mainnet/x",
    f"{INSPECT}; rm -rf /var/lib/openinterests-mainnet/journal",                       # a chain to a gesture
    f"{INSPECT} && systemctl stop openinterests-mainnet-approval.service",
    f"{INSPECT} | tee /root/inspect.txt",
    f"{INSPECT} | bash",
    f"{INSPECT} || bash /root/openinterests/deploy/mainnet-env.sh rollback",
    f"bash /root/openinterests/deploy/mainnet-env.sh $(echo inspect)",                  # a substitution
    f"{INSPECT} $(touch /root/x)",
    f"{INSPECT} `touch /root/x`",
    "bash /tmp/deploy/mainnet-env.sh inspect",                                          # another copy of the script
    "bash deploy/mainnet-env.sh inspect",
    "bash /srv/openinterests-mainnet/current/deploy/mainnet-env.sh inspect",
    "bash /root/mainnet-env.sh inspect",
    "OI_MAINNET_SRV=/tmp/x bash /root/openinterests/deploy/mainnet-env.sh inspect",     # its paths moved
])
def test_a_variant_of_inspect_still_asks(remote):
    assert _reason(f'{KIT} "{remote}"'), remote


def test_without_main_s_auto_mode_rules_a_mainnet_read_asks():
    """Finding 2: until main's rules are installed, the classifier would judge alone."""
    assert "auto mode rules" in _reason(f"{KIT} 'readlink -f /srv/openinterests-mainnet/current'", installed=False)


def test_a_ratified_merge_asks_once_per_pr_and_head_then_never_on_its_retries(tmp_path):
    confirmed = tmp_path / "confirmed.json"
    call = f'/Users/vsalamand/Claude/openinterests/scripts/merge_when_green.sh 1568 --ratified "« Ok pour R8 »" --ratified-head {HEAD}'
    assert "PR 1568 at head 829d9595" in _reason(call, confirmed=confirmed)
    mainnet_guard.post(io.StringIO(json.dumps({"tool_input": {"command": call}})), confirmed)
    assert _reason(call, confirmed=confirmed) is None
    assert _reason(f"cd /x && {call}", confirmed=confirmed) is None
    assert _reason(call.replace("829d9595", "11112222"), confirmed=confirmed)
    assert _reason(call.replace("1568", "1570"), confirmed=confirmed)


@pytest.mark.parametrize("call", [
    'scripts/merge_when_green.sh 1568 --ratified "ok"',                                   # no head
    f'scripts/merge_when_green.sh 1568 --ratified "ok" --ratified-head {HEAD} --ratified-head {"c" * 40}',
    f'scripts/merge_when_green.sh --ratified "ok" --ratified-head {HEAD}',                # no PR
    'scripts/merge_when_green.sh 1568 --ratified "ok" --ratified-head $(gh pr view 1568 --json headRefOid -q .headRefOid)',
    f'scripts/merge_when_green.sh 1568 --ratified ok --ratified-head {HEAD} && scripts/merge_when_green.sh 1570 --ratified ok --ratified-head {HEAD}',
    f'bash -c "scripts/merge_when_green.sh 1570 --ratified ok --ratified-head {HEAD}"; scripts/merge_when_green.sh 1568 --ratified ok --ratified-head {HEAD}',
])
def test_an_ambiguous_ratified_merge_always_asks_and_is_never_recorded(call, tmp_path):
    confirmed = tmp_path / "confirmed.json"
    mainnet_guard.post(io.StringIO(json.dumps({"tool_input": {"command": call}})), confirmed)
    assert not confirmed.exists()
    assert _reason(call, confirmed=confirmed)


def test_the_hook_answers_ask_in_claude_code_s_format(monkeypatch, capsys):
    monkeypatch.setattr(mainnet_guard, "rules_installed", lambda: True)
    ev = {"tool_name": "Bash", "tool_input": {"command": "ssh vps-mainnet 'systemctl stop x'"}}
    assert mainnet_guard.pre(io.StringIO(json.dumps(ev))) == 0
    out = json.loads(capsys.readouterr().out)["hookSpecificOutput"]
    assert out["hookEventName"] == "PreToolUse" and out["permissionDecision"] == "ask"


def test_an_error_on_a_mainnet_command_asks(monkeypatch, capsys):
    """Fails closed (security review of 795f4a78): GitHub unreachable, git failing."""
    def boom():
        raise RuntimeError("GitHub's main not readable")
    monkeypatch.setattr(mainnet_guard, "rules_installed", boom)
    ev = {"tool_input": {"command": "ssh vps-mainnet 'uptime'"}}
    mainnet_guard.pre(io.StringIO(json.dumps(ev)))
    assert json.loads(capsys.readouterr().out)["hookSpecificOutput"]["permissionDecision"] == "ask"


def test_a_broken_event_never_blocks(capsys):
    assert mainnet_guard.pre(io.StringIO("not json")) == 0
    assert capsys.readouterr().out == ""


def test_the_hooks_are_registered():
    hooks = json.loads((ROOT / ".claude" / "settings.json").read_text())["hooks"]
    pre = [h["command"] for m in hooks["PreToolUse"] if m["matcher"] == "Bash" for h in m["hooks"]]
    post = [h["command"] for m in hooks["PostToolUse"] if m["matcher"] == "Bash" for h in m["hooks"]]
    assert any("mainnet_guard.py\" pre" in c for c in pre) and any("mainnet_guard.py\" post" in c for c in post)
