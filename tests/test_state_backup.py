"""THE PRODUCTION STATE IS COPIED OFF THE VPS EVERY DAY, AND COMES BACK IDENTICAL (Vincent, 2026-10-15).

What cannot be rebuilt lives under /var/lib/openinterests only: the strategies and their activations, the
recommendations, the plans and their follow, the Testnet GO files and trades, the approval registries, the
captured asset contexts, the spot trades store. Before: no copy anywhere — a lost disk lost the campaign's
record. Now the existing GitHub backup workflow pulls a daily archive over SSH, restores it before keeping
it, and keeps it a bounded number of days; secrets and re-fetchable caches stay out; the restore rebuilds the
same tree, byte for byte, or refuses."""
from __future__ import annotations

import gzip
import hashlib
import importlib.util
import io
import json
import shutil
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

ACCT = "momentum-breakout/testnet/accounts/0x" + "c3" * 20
#: the production tree, in miniature: (path, kept?)
TREE = {
    "momentum-breakout/strategies/activations.jsonl": True,
    "momentum-breakout/strategies/ttttt/v4.json": True,
    "momentum-breakout/recommendations/ttttt--INJ.json": True,
    "momentum-breakout/plans/76.json": True,
    "momentum-breakout/follow/76.jsonl": True,
    "momentum-breakout/testnet/go.json": True,
    "momentum-breakout/testnet/trades.jsonl": True,
    "momentum-breakout/capital.json": True,
    "momentum-breakout/notify-state.json": True,
    "momentum-breakout/asset-ctx-2026-10-15.jsonl.gz": True,
    "momentum-breakout/scans/2026-10-15-us.json": True,
    "approval/decisions.jsonl": True,
    "approval/intentions.jsonl": True,
    "agents/d1/draft.json": True,
    "paper/paper.jsonl": True,
    "spot/coinbase/trades/SOL-USD.cursor.json": True,
    "spot/coinbase/1h/SOL-USD.jsonl": True,
    # secrets: never copied, wherever they sit
    "approval/web-sessions.json": False,
    "momentum-breakout/account-sessions.json": False,
    "agents/.admin-form-token": False,
    "momentum-breakout/testnet/testnet.env": False,
    "momentum-breakout/testnet/agent.key": False,
    "spot/client.pem": False,
    "paper/api-secret.json": False,
    # re-fetchable caches and rendered output: rebuilt by the code that wrote them
    "momentum-breakout/candles-4h/BTC.json": False,
    "momentum-breakout/charts/76.png": False,
    "momentum-breakout/context/daily-2026-10-15.json": False,
    "momentum-breakout/reads/priority.json": False,
    "momentum-breakout/web-funding-rates.json": False,
    # an account's own files, under its address (plan A2, lot L2): its settings kept, its caches not
    f"{ACCT}/profile.json": True,
    f"{ACCT}/strategies/following.json": True,
    f"{ACCT}/recommendations/manual/manual-BTC-1.json": True,
    f"{ACCT}/recommendations/manual/drafts/BTC.json": True,
    f"{ACCT}/recommendations/ttttt--INJ.events.jsonl": True,
    f"{ACCT}/web-portfolio.json": True,
    f"{ACCT}/web-fills.json": False,
    f"{ACCT}/web-funding.json": False,
    f"{ACCT}/profile-account.json": False,
    "momentum-breakout/positioning.json": False,
    "paper/site/index.html": False,
    "alerts/openinterests-paper.service.said": False,
    "momentum-breakout/plans/77.json.tmp": False,
    # the OI levels' store on the Annex (study 102-oi-levels): every followed address, never off the machine — its
    # private state, its taken seed, its public aggregates and the stream's hours, all rebuilt by the collector
    "positions/state.json.gz": False,
    "positions/seed.json.taken": False,
    "positions/public/oi-levels/BTC.json": False,
    "positions/markets-ws/hl-flow-2026-12-21.json": False,
}


def script():
    spec = importlib.util.spec_from_file_location("state_backup", ROOT / "scripts" / "machine" / "state_backup.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_tree(root: Path) -> None:
    for i, rel in enumerate(sorted(TREE)):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        data = gzip.compress(b'{"n": %d}\n' % i) if rel.endswith(".gz") else (f'{{"path": "{rel}", "n": {i}}}\n' * (i + 1)).encode()
        p.write_bytes(data)


def snapshot(root: Path) -> dict:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def kept(root: Path) -> dict:
    return {k: v for k, v in snapshot(root).items() if TREE[k]}


def test_backup_wipe_restore_gives_the_identical_tree_without_secrets_or_caches(tmp_path):
    m, state = script(), tmp_path / "openinterests"
    make_tree(state)
    before = kept(state)
    archive = tmp_path / "out" / "state.tar.gz"
    m.build_archive(state, archive, now_s=1_791_900_000)
    with tarfile.open(archive) as t:
        names = {n for n in t.getnames() if n.startswith("state/")}
    assert names == {f"state/{k}" for k in before}, "the archive holds exactly the kept files"
    shutil.rmtree(state)
    assert not state.exists()
    m.restore_archive(archive, state)
    assert snapshot(state) == before


def test_the_manifest_names_every_file_and_its_digest(tmp_path):
    m, state = script(), tmp_path / "s"
    make_tree(state)
    archive = tmp_path / "a.tar.gz"
    m.build_archive(state, archive, now_s=1_791_900_000)
    with tarfile.open(archive) as t:
        manifest = json.loads(t.extractfile("MANIFEST.json").read())
    assert manifest["schema"] == "state-backup/1"
    assert manifest["files"] == kept(state)
    assert manifest["created"] == "2026-10-13T14:00:00Z"


def test_a_restore_never_writes_over_an_existing_tree(tmp_path):
    m, state = script(), tmp_path / "s"
    make_tree(state)
    archive = tmp_path / "a.tar.gz"
    m.build_archive(state, archive, now_s=1_791_900_000)
    with pytest.raises(m.BackupRefusal, match="not empty"):
        m.restore_archive(archive, state)


def _rewrite(archive: Path, out: Path, change) -> None:
    with tarfile.open(archive) as src, tarfile.open(out, "w:gz") as dst:
        for member in src.getmembers():
            data = src.extractfile(member).read() if member.isfile() else None
            member, data = change(member, data)
            dst.addfile(member, io.BytesIO(data) if data is not None else None)


def test_a_damaged_archive_restores_nothing(tmp_path):
    m, state = script(), tmp_path / "s"
    make_tree(state)
    archive, bad = tmp_path / "a.tar.gz", tmp_path / "bad.tar.gz"
    m.build_archive(state, archive, now_s=1_791_900_000)

    def flip(member, data):
        if member.name == "state/approval/decisions.jsonl":
            data = b"X" + data[1:]
        return member, data
    _rewrite(archive, bad, flip)
    target = tmp_path / "restored"
    with pytest.raises(m.BackupRefusal, match="digest"):
        m.restore_archive(bad, target)
    assert not target.exists() and not list(tmp_path.glob("restored*"))


def test_a_member_outside_the_state_is_refused(tmp_path):
    m, state = script(), tmp_path / "s"
    make_tree(state)
    archive, bad = tmp_path / "a.tar.gz", tmp_path / "bad.tar.gz"
    m.build_archive(state, archive, now_s=1_791_900_000)

    def escape(member, data):
        if member.name == "state/approval/decisions.jsonl":
            member.name = "state/../../etc/cron.d/x"
        return member, data
    _rewrite(archive, bad, escape)
    with pytest.raises(m.BackupRefusal):
        m.restore_archive(bad, tmp_path / "restored")
    assert not (tmp_path / "etc").exists()


# -- off the VPS: the existing GitHub workflow pulls the archive over SSH, restores it, keeps it N days ----

def test_the_archive_written_on_stdout_restores_identical(tmp_path):
    """The workflow runs `archive --out -` over SSH and writes what comes out to a file: that stream restores
    the same tree, byte for byte."""
    m, state = script(), tmp_path / "openinterests"
    make_tree(state)
    before = kept(state)
    sink = io.BytesIO()
    assert m.main(["archive", "--out", "-", "--root", str(state)], stdout=sink, clock=lambda: 1_791_900_000) == 0
    (tmp_path / "state.tar.gz").write_bytes(sink.getvalue())
    shutil.rmtree(state)
    assert m.main(["restore", "--archive", str(tmp_path / "state.tar.gz"), "--into", str(state)]) == 0
    assert snapshot(state) == before


def test_the_script_read_on_standard_input_archives_without_the_repository(tmp_path):
    """As the workflow runs it on the VPS: `python3 - archive --out -` with the script on its input, from a
    directory holding no repository, no PYTHONPATH — the standard library alone."""
    import os
    import subprocess
    import sys
    m, state = script(), tmp_path / "openinterests"
    make_tree(state)
    before = kept(state)
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
    with open(ROOT / "scripts" / "machine" / "state_backup.py", "rb") as source:
        out = subprocess.run([sys.executable, "-I", "-", "archive", "--out", "-", "--root", str(state)],
                             stdin=source, capture_output=True, cwd=tmp_path, env=env, check=True)
    (tmp_path / "state.tar.gz").write_bytes(out.stdout)
    shutil.rmtree(state)
    assert m.main(["restore", "--archive", str(tmp_path / "state.tar.gz"), "--into", str(state)]) == 0
    assert snapshot(state) == before


def test_an_archive_that_is_not_one_is_refused(tmp_path):
    m = script()
    (tmp_path / "state.tar.gz").write_bytes(b"")
    assert m.main(["restore", "--archive", str(tmp_path / "state.tar.gz"), "--into", str(tmp_path / "x")]) == 2
    assert m.main(["archive"]) == 2


WORKFLOW = ROOT / ".github" / "workflows" / "backup.yml"


def test_the_existing_workflow_copies_daily_verifies_the_restore_and_keeps_a_bounded_number_of_days():
    import yaml
    flow = yaml.safe_load(WORKFLOW.read_text())
    on = flow.get("on", flow.get(True))
    assert on["schedule"] == [{"cron": "17 3 * * *"}] and "workflow_dispatch" in on
    steps = flow["jobs"]["backup"]["steps"]
    runs = [s.get("run", "") for s in steps]
    pull = next(r for r in runs if "ssh " in r)
    #: the script travels with the run, read by the VPS's python3 on its input: never the VPS's code version
    assert "'nice -n 19 ionice -c3 python3 - archive --out -'" in pull
    assert "< scripts/machine/state_backup.py >" in pull and "openinterests/scripts" not in pull
    assert "test -s " in pull
    #: the restore is played on the runner BEFORE the archive is kept
    restore = next(i for i, r in enumerate(runs) if 'state_backup.py restore --archive "$ARCHIVE"' in r)
    keep = next(i for i, r in enumerate(runs) if "gh release upload" in r)
    assert restore < keep
    #: a bounded number of days: the oldest beyond KEEP_DAYS are deleted
    assert 1 <= int(flow["env"]["KEEP_DAYS"]) <= 30 and "gh release delete-asset" in runs[keep]
    #: no history that grows for ever: nothing pushed, no branch written
    text = WORKFLOW.read_text()
    assert "git push" not in text and "git commit" not in text and flow["permissions"] == {"contents": "write"}
    #: the secrets it uses are the SSH access it already had, and the signal's address outside Actions (CADRAGE-r3 §2.3:
    #: read by the `report` job only, never by a job holding a key), nothing else
    import re
    assert set(re.findall(r"secrets\.(\w+)", text)) == {"VPS_SSH_KEY", "VPS_USER", "VPS_HOST",
                                                        "MAINNET_BACKUP_SSH_KEY", "MAINNET_HOST", "OI_BACKUP_PING_URL"}
    assert "OI_BACKUP_PING_URL" not in str(flow["jobs"]["backup"]) and "SSH" not in str(flow["jobs"]["report"])


def test_each_machine_has_its_own_archive_mainnet_s_from_its_own_root():
    """STABILISATION (2026-11-26): Mainnet alone on its machine since 2026-11-25, its state under
    /var/lib/openinterests-mainnet had no copy — each machine its own archive, its own release, its own root."""
    import yaml
    job = yaml.safe_load(WORKFLOW.read_text())["jobs"]["backup"]
    assert job["strategy"]["matrix"]["machine"] == ["testnet", "mainnet"] and job["strategy"]["fail-fast"] is False
    env = job["env"]
    assert "'mainnet' && 'state-backup-mainnet' || 'state-backup'" in env["RELEASE"]
    assert "'mainnet' && '/var/lib/openinterests-mainnet' || '/var/lib/openinterests'" in env["ROOT_DIR"]
    step = next(s for s in job["steps"] if "SSH=(" in s.get("run", ""))
    pull = step["run"]
    #: EACH MACHINE ITS OWN KEY, NO EXPRESSION CHOOSING (Vincent on a089ff8b: `a && b || c` fell back to the old VPS's)
    assert step["env"] == {"MAINNET_KEY": "${{ secrets.MAINNET_BACKUP_SSH_KEY }}",
                           "MAINNET_HOST": "${{ secrets.MAINNET_HOST }}", "VPS_KEY": "${{ secrets.VPS_SSH_KEY }}"}
    import re as _re
    assert not _re.search(r"secrets\.\w*KEY", pull)                       # no key written into the script's text
    assert "secrets." not in pull.split("printf", 1)[1].split("\n", 1)[0]          # never written into the script
    #: MAINNET SENDS NO CODE, READS AS THE APP'S USER, LEAVES SEALED (security reviews, 2026-11-26): its key's forced
    #: command runs the installed release's script as `oi-mainnet` — `python3 -` would run whatever the run sends, and
    #: root reading a tree the app writes would follow a planted link to a secret
    mainnet = pull.split("the forced command answers", 1)[1].split("\nelse\n", 1)[0]
    assert '"root@$MAINNET_HOST" sealed < /dev/null' in mainnet and "python3" not in mainnet
    #: THE MACHINE PINNED (Codex review of 551e3e12): never `accept-new` for Mainnet — an impostor is refused
    assert "StrictHostKeyChecking=yes" in mainnet and "accept-new" not in mainnet
    assert "openinterests-mainnet ssh-ed25519 AAAA" in mainnet and "HostKeyAlias=openinterests-mainnet" in mainnet
    assert "gpg --batch --list-only --list-packets" in mainnet
    text = WORKFLOW.read_text()
    assert ('restrict,command="setpriv --reuid=oi-mainnet --regid=oi-mainnet --clear-groups nice -n 19 ionice -c3 '
            '/usr/bin/python3 /srv/openinterests-mainnet/current/scripts/machine/state_backup.py sealed --root '
            '/var/lib/openinterests-mainnet --recipient /etc/openinterests-mainnet/backup-recipient.asc"') in text
    restore = next(s for s in job["steps"] if "state_backup.py restore" in s.get("run", ""))
    assert restore["if"] == "matrix.machine != 'mainnet'"


class _Gpg:
    """gpg as the machine runs it: the archive it is given, sealed (here: marked) on its output."""
    def __init__(self, code=0):
        self.code, self.calls = code, []

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        import types
        data = b"SEALED:" + Path(cmd[-1]).read_bytes() if self.code == 0 else b""
        return types.SimpleNamespace(returncode=self.code, stdout=data, stderr=b"")


def _state(tmp_path):
    root = tmp_path / "openinterests-mainnet"
    (root / "momentum-breakout").mkdir(parents=True)
    (root / "momentum-breakout" / "journal-nets.json").write_text("{}")
    key = tmp_path / "recipient.asc"
    key.write_text("-----BEGIN PGP PUBLIC KEY BLOCK-----\n")
    return root, key


def test_mainnet_s_archive_leaves_only_sealed_to_vincent_s_key_after_a_restore(tmp_path):
    """The beta's users' state never leaves in clear: built, RESTORED on the machine (every digest), then sealed with
    gpg to the recipient's public key; what goes out is gpg's output only."""
    m = script()
    root, key = _state(tmp_path)
    gpg, out = _Gpg(), io.BytesIO()
    manifest = m.seal(root, key, out, now_s=1_800_000_000, run=gpg)
    assert manifest["files"] and out.getvalue().startswith(b"SEALED:")
    cmd = gpg.calls[0]
    assert cmd[0] == "gpg" and cmd[cmd.index("--recipient-file") + 1] == str(key) and "--encrypt" in cmd


@pytest.mark.parametrize("why", ["absent", "empty", "gpg fails"])
def test_without_its_recipient_or_its_seal_nothing_leaves(tmp_path, why):
    m = script()
    root, key = _state(tmp_path)
    if why == "absent":
        key.unlink()
    if why == "empty":
        key.write_text("")
    out = io.BytesIO()
    with pytest.raises(m.BackupRefusal):
        m.seal(root, key, out, now_s=1_800_000_000, run=_Gpg(code=0 if why != "gpg fails" else 2))
    assert out.getvalue() == b""


def test_a_damaged_archive_is_never_sealed(tmp_path, monkeypatch):
    """The restore runs before the seal: an archive it cannot restore never reaches gpg."""
    m = script()
    root, key = _state(tmp_path)
    monkeypatch.setattr(m, "restore_archive", lambda *a, **k: (_ for _ in ()).throw(m.BackupRefusal("damaged")))
    gpg = _Gpg()
    with pytest.raises(m.BackupRefusal):
        m.seal(root, key, io.BytesIO(), now_s=1_800_000_000, run=gpg)
    assert gpg.calls == []


def test_an_archive_from_another_root_holds_that_root_s_files(tmp_path):
    """`--root` reads Mainnet's state folder, never Testnet's default."""
    m = script()
    root = tmp_path / "openinterests-mainnet"
    (root / "momentum-breakout").mkdir(parents=True)
    (root / "momentum-breakout" / "journal-nets.json").write_text("{}")
    (root / "momentum-breakout" / "account-sessions.json").write_text("{}")
    out = tmp_path / "a.tar.gz"
    assert m.main(["archive", "--out", str(out), "--root", str(root)]) == 0
    assert m.main(["restore", "--archive", str(out), "--into", str(tmp_path / "back")]) == 0
    got = sorted(str(p.relative_to(tmp_path / "back")) for p in (tmp_path / "back").rglob("*") if p.is_file())
    assert got == ["momentum-breakout/journal-nets.json"]


def test_the_retention_deletes_the_oldest_beyond_the_days_kept():
    """The very pipeline of the workflow, played on 20 days of archives and a stranger file."""
    import re
    import subprocess
    run = next(s["run"] for s in __import__("yaml").safe_load(WORKFLOW.read_text())["jobs"]["backup"]["steps"]
               if "gh release delete-asset" in s.get("run", ""))
    pipe = re.search(r"\| (grep -E .*?tail -n \+\$\(\(KEEP_DAYS \+ 1\)\))", run, re.S).group(1)
    names = [f"state-2026-10-{d:02d}.tar.gz" for d in range(1, 21)] + ["notes.txt"]
    out = subprocess.run(["bash", "-c", f"printf '%s\\n' \"$@\" | {pipe}", "_", *names], capture_output=True,
                         text=True, env={"KEEP_DAYS": "14", "PATH": "/usr/bin:/bin"}, check=True).stdout.split()
    assert out == [f"state-2026-10-{d:02d}.tar.gz" for d in (6, 5, 4, 3, 2, 1)]


def test_a_real_sealed_archive_passes_the_runner_s_check_without_any_private_key(tmp_path):
    """Codex review of 76ad309b: without `--list-only`, gpg on the runner tries to decrypt and fails — no Mainnet backup
    would ever be kept. Real gpg: a key made here, the archive sealed by `seal`, then the workflow's own check run in an
    empty keyring. Skipped where gpg is absent (this Mac); the CI runner has it."""
    import re
    import subprocess
    gpg = shutil.which("gpg")
    if gpg is None:
        pytest.skip("gpg absent here; the CI runner runs it")
    home = tmp_path / "vincent"
    home.mkdir(mode=0o700)
    subprocess.run([gpg, "--batch", "--homedir", str(home), "--passphrase", "", "--quick-gen-key",
                    "backup-test@example.invalid", "default", "default", "never"], check=True, capture_output=True)
    m = script()
    root, _ = _state(tmp_path)                          # its placeholder key is not this one: written apart, after
    pub = tmp_path / "vincent-public.asc"
    pub.write_bytes(subprocess.run([gpg, "--batch", "--homedir", str(home), "--armor", "--export"], check=True,
                                   capture_output=True).stdout)
    sealed = tmp_path / "state-2026-11-26.tar.gz.gpg"
    with open(sealed, "wb") as out:
        m.seal(root, pub, out, now_s=1_800_000_000)
    pull = next(s["run"] for s in __import__("yaml").safe_load(WORKFLOW.read_text())["jobs"]["backup"]["steps"]
                if "SSH=(" in s.get("run", ""))
    check = re.search(r"\n\s*(gpg --batch --list-only.*?)\n\s*else", pull, re.S).group(1)
    empty = tmp_path / "runner"
    empty.mkdir(mode=0o700)
    got = subprocess.run(["bash", "-euo", "pipefail", "-c", check], cwd=tmp_path, capture_output=True, text=True,
                         env={"OUT": sealed.name, "GNUPGHOME": str(empty), "PATH": "/usr/bin:/bin:/usr/local/bin"})
    assert got.returncode == 0, got.stdout + got.stderr
    plain = tmp_path / "state-plain.tar.gz"
    plain.write_bytes(b"not sealed")
    bad = subprocess.run(["bash", "-euo", "pipefail", "-c", check], cwd=tmp_path, capture_output=True, text=True,
                         env={"OUT": plain.name, "GNUPGHOME": str(empty), "PATH": "/usr/bin:/bin:/usr/local/bin"})
    assert bad.returncode != 0


def _play_pull(tmp_path, machine, *, given):
    """The pull step itself, as GitHub runs it: its `env:` block evaluated from the SECRETS GIVEN (an absent secret is
    the empty string, as GitHub gives it), its `${{ }}` replaced, and `ssh` a recorder that keeps the key file it was
    handed and answers nothing."""
    import re
    import subprocess
    import yaml
    job = yaml.safe_load(WORKFLOW.read_text())["jobs"]["backup"]
    step = next(s for s in job["steps"] if "SSH=(" in s.get("run", ""))
    bin_ = tmp_path / "bin"
    bin_.mkdir(exist_ok=True)
    (bin_ / "ssh").write_text("#!/bin/bash\nwhile [ $# -gt 0 ]; do [ \"$1\" = -i ] && cat \"$2\" >> "
                              f"{tmp_path}/ssh-key-used; shift; done\necho called >> {tmp_path}/ssh-called\nexit 255\n")
    (bin_ / "ssh").chmod(0o755)
    env = {"PATH": f"{bin_}:/usr/bin:/bin", "RUNNER_TEMP": str(tmp_path), "GITHUB_ENV": str(tmp_path / "env"),
           "HOME": str(tmp_path)}
    for name, expr in step["env"].items():
        secret = re.fullmatch(r"\$\{\{\s*secrets\.(\w+)\s*\}\}", expr)
        assert secret, f"{name}: a plain secret only, never an expression choosing between them ({expr})"
        env[name] = given.get(secret.group(1), "")
    script = re.sub(r"\$\{\{\s*matrix\.machine\s*\}\}", machine, step["run"])
    script = re.sub(r"\$\{\{[^}]*\}\}", "", script)
    (tmp_path / "scripts" / "machine").mkdir(parents=True, exist_ok=True)
    (tmp_path / "scripts" / "machine" / "state_backup.py").write_text("")
    return subprocess.run(["bash", "-c", script], cwd=tmp_path, env=env, capture_output=True, text=True)


OLD_VPS_KEY = "-----BEGIN OPENSSH PRIVATE KEY----- old-vps"
MAINNET_KEY = "-----BEGIN OPENSSH PRIVATE KEY----- mainnet-dedicated"


@pytest.mark.parametrize("given", [
    {"VPS_SSH_KEY": OLD_VPS_KEY, "VPS_HOST": "198.51.100.1", "VPS_USER": "root", "MAINNET_HOST": "203.0.113.7"},
    {"VPS_SSH_KEY": OLD_VPS_KEY, "MAINNET_BACKUP_SSH_KEY": MAINNET_KEY},
    {"VPS_SSH_KEY": OLD_VPS_KEY},
])
def test_mainnet_without_its_own_key_or_host_stops_before_ssh_even_with_the_old_vps_key_there(tmp_path, given):
    """Vincent on a089ff8b: the Mainnet job uses only its dedicated key — its key (or its host) absent, it stops before
    ssh is ever run, EVEN WITH THE OLD VPS'S KEY AVAILABLE, and says why."""
    got = _play_pull(tmp_path, "mainnet", given=given)
    assert got.returncode != 0 and "no connection attempted" in got.stdout
    assert not (tmp_path / "ssh-called").exists()


def test_with_its_key_and_host_the_mainnet_job_connects_with_its_dedicated_key_only(tmp_path):
    """The counter-case: both present, the job reaches ssh with Mainnet's dedicated key — never the old VPS's."""
    got = _play_pull(tmp_path, "mainnet", given={"VPS_SSH_KEY": OLD_VPS_KEY, "MAINNET_BACKUP_SSH_KEY": MAINNET_KEY,
                                                  "MAINNET_HOST": "203.0.113.7"})
    assert got.returncode != 0 and (tmp_path / "ssh-called").exists()
    used = (tmp_path / "ssh-key-used").read_text()
    assert "mainnet-dedicated" in used and "old-vps" not in used


def test_testnet_still_pulls_with_the_old_vps_key(tmp_path):
    _play_pull(tmp_path, "testnet", given={"VPS_SSH_KEY": OLD_VPS_KEY, "VPS_HOST": "198.51.100.1", "VPS_USER": "root"})
    assert (tmp_path / "ssh-called").exists() and "old-vps" in (tmp_path / "ssh-key-used").read_text()
