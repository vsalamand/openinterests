"""`deploy/mainnet-swap.sh`, the agent's swap of Mainnet's served release under a GO in force (Vincent, 2026-11-29:
« Oui » to « le champ commit du GO suit-il la version prouvée que j'installe ? »), run on a fake machine: systemctl,
curl, chown, install, flock and sleep stubbed, `deploy/mainnet-env.sh` faked by what its `replace` may end with.

What it must hold (relecteur-adverse, 2026-11-28 and 2026-11-29): nothing done unless the GO holds now for the release
served; the GO's `commit` field alone rewritten; a GO Vincent removes or changes during the swap never restored; trading
left closed whenever Mainnet may not be served; each permanent unit checked on its own; exit 0 only when the replace and
the check both succeeded."""
import datetime as dt
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SWAP = ROOT / "deploy" / "mainnet-swap.sh"
OLD, NEW = "a" * 40, "b" * 40
UNITS = ("openinterests-mainnet-approval.service", "openinterests-mainnet-strategy-editor.service",
         "openinterests-mainnet-dashboard.service", "openinterests-mainnet-signer.service")

#: THE UNITS' START LIMITS AS DEPLOYED (deploy/openinterests-*.service: StartLimitIntervalSec=600): the approval
#: service's burst is 3, the others' 5. systemd counts every start, a manual one or a restart included, and refuses
#: the one past the burst (`start-limit-hit`, the unit then failed); `reset-failed` sets the count back to zero
#: (https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html#StartLimitIntervalSec=interval)
PERMANENT = UNITS[:3]

STUBS = {
    # each call logged; a unit named in $FAKE/inactive or $FAKE/limited is not active — and, as systemd's own,
    # `is-active a b c` exits 0 when AT LEAST ONE of them is active (man systemctl, is-active); every start and restart
    # counted per unit in $FAKE/starts.<unit>, refused past its burst (no interval: the swaps of a test run in seconds)
    "systemctl": 'echo "$*" >> "$FAKE/systemctl.log"\n'
                 'if [ "$1" = start ] && [ -e "$FAKE/signer-fails" ]; then exit 1; fi\n'
                 'if [ "$1" = reset-failed ]; then shift; for u in "$@"; do rm -f "$FAKE/starts.$u"; done; exit 0; fi\n'
                 'if [ "$1" = start ] || [ "$1" = restart ]; then shift; rc=0\n'
                 '  for u in "$@"; do n=$(( $(cat "$FAKE/starts.$u" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$FAKE/starts.$u"\n'
                 '    burst=5; [ "$u" = openinterests-mainnet-approval.service ] && burst=3\n'
                 '    if [ "$n" -gt "$burst" ]; then echo "$u" >> "$FAKE/limited"; rc=1\n'
                 '    else grep -vx -- "$u" "$FAKE/limited" > "$FAKE/limited.next" 2>/dev/null; mv -f "$FAKE/limited.next" "$FAKE/limited"; fi\n'
                 '  done; exit "$rc"; fi\n'
                 'if [ "$1" = is-active ]; then shift; [ "$1" = --quiet ] && shift\n'
                 '  for u in "$@"; do grep -qx -- "$u" "$FAKE/inactive" "$FAKE/limited" 2>/dev/null || exit 0; done; exit 3; fi\n'
                 'exit 0',
    "curl": "exit 0", "chown": "exit 0", "sleep": "exit 0",
    "install": 'args=(); while [ $# -gt 0 ]; do case "$1" in -o|-g|-m) shift 2;; *) args+=("$1"); shift;; esac; done\n'
               'cp "${args[0]}" "${args[1]}"',
}

#: THE FAKE `deploy/mainnet-env.sh`: `replace` ends as $FAKE/replace says, and logs whether trading was closed then
FAKE_ENV = r'''set -u
case "$1" in
  check) exit 0 ;;
  build) echo "env build $2" >> "$FAKE/systemctl.log"
         [ -e "$FAKE/build-fails" ] && exit 1; exit 0 ;;
  rolled-back) echo "env rolled-back $2" >> "$FAKE/systemctl.log"
               [ -e "$FAKE/mark-fails" ] && exit 1; exit 0 ;;
  site) echo "env site $2" >> "$FAKE/systemctl.log"          # in the order of the systemctl calls: put, Caddy reloaded
        if grep -qx -- "$2" "$FAKE/site-refused" 2>/dev/null; then echo "mainnet: REFUSED — the site of $2" >&2; exit 1; fi
        exit 0 ;;
  replace)
    [ -e "$METC/trading.env" ] && echo open >> "$FAKE/replace.log" || echo closed >> "$FAKE/replace.log"
    how=$(cat "$FAKE/replace")
    case "$how" in
      # the switch stops the three permanent services and starts them on the new release (`enable --now`): one start
      # each, counted against their start limit as on the machine
      ok) systemctl start openinterests-mainnet-approval.service openinterests-mainnet-strategy-editor.service \
            openinterests-mainnet-dashboard.service || exit 3
          ln -sfn "$SRV/releases/$2" "$SRV/current"; exit 0 ;;
      refused) exit 1 ;;
      gone) rm -f "$SRV/current"; exit 3 ;;
      killed) exit 143 ;;
      vincent-removes-the-go) rm -f "$METC/go.json"; ln -sfn "$SRV/releases/$2" "$SRV/current"; exit 0 ;;
      vincent-narrows-the-go) python3 -c "import json,sys; p=sys.argv[1]; d=json.load(open(p)); d['not_after']='2026-12-01T00:00:00Z'; open(p,'w').write(json.dumps(d))" "$METC/go.json"
                              ln -sfn "$SRV/releases/$2" "$SRV/current"; exit 0 ;;
      signer-fails) touch "$FAKE/signer-fails"; ln -sfn "$SRV/releases/$2" "$SRV/current"; exit 0 ;;
      new-release-breaks-a-unit) echo openinterests-mainnet-approval.service > "$FAKE/inactive"; ln -sfn "$SRV/releases/$2" "$SRV/current"; exit 0 ;;
    esac ;;
esac
exit 9
'''


def _go(commit=OLD, **more):
    now = dt.datetime.now(dt.timezone.utc)
    d = {"scope": "opening", "network": "mainnet", "commit": commit, "origin": "https://app.openinterests.trade",
         "not_before": (now - dt.timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "not_after": (now + dt.timedelta(days=300)).strftime("%Y-%m-%dT%H:%M:%SZ")}
    d.update(more)
    return d


@pytest.fixture
def box(tmp_path):
    fake, etc, srv, clone, bin_ = (tmp_path / n for n in ("fake", "etc", "srv", "clone", "bin"))
    for d in (fake, etc, srv / "releases" / OLD, srv / "releases" / NEW, clone / "deploy", bin_):
        d.mkdir(parents=True)
    for name, body in STUBS.items():
        (bin_ / name).write_text("#!/usr/bin/env bash\n" + body + "\n")
        (bin_ / name).chmod(0o755)
    if not shutil.which("flock"):                       # this Mac has none; the machines and CI have util-linux's
        (bin_ / "flock").write_text("#!/usr/bin/env bash\nexit 0\n")
        (bin_ / "flock").chmod(0o755)
    (clone / "deploy" / "mainnet-env.sh").write_text(FAKE_ENV)
    (srv / "current").symlink_to(srv / "releases" / OLD)
    (etc / "go.json").write_text(json.dumps(_go()))
    (etc / "trading.env").write_text("OI_TRADING=mainnet\n")
    env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}", FAKE=str(fake), METC=str(etc), SRV=str(srv),
               OI_SWAP_ETC=str(etc), OI_SWAP_SRV=str(srv), OI_SWAP_CLONE=str(clone),
               OI_SWAP_LOCK=str(tmp_path / "swap.lock"), OI_SWAP_ME="http://127.0.0.1:1/")

    class Box:
        pass
    b = Box()
    b.fake, b.etc, b.srv, b.env, b.tmp = fake, etc, srv, env, tmp_path

    def run(how="ok", sha=NEW, *more):
        (fake / "replace").write_text(how)
        return subprocess.run(["bash", str(SWAP), sha, *more], env=env, capture_output=True, text=True, timeout=60)
    b.run = run
    b.go = lambda: json.loads((etc / "go.json").read_text())
    b.served = lambda: os.path.basename(os.readlink(srv / "current"))
    b.stopped = lambda: "stop openinterests-mainnet-signer.service" in _read(fake / "systemctl.log")
    return b


def _read(p):
    return p.read_text() if p.exists() else ""


def test_the_script_parses():
    assert subprocess.run(["bash", "-n", str(SWAP)]).returncode == 0


def test_a_proven_commit_is_served_and_trading_reopened_with_the_go_s_commit_alone_changed(box):
    before = box.go()
    got = box.run("ok")
    assert got.returncode == 0, got.stdout + got.stderr
    assert "DONE" in got.stdout and box.served() == NEW
    assert _read(box.fake / "replace.log").split() == ["closed"]          # the replace ran with trading closed
    after = box.go()
    assert after["commit"] == NEW and {k: v for k, v in after.items() if k != "commit"} == \
        {k: v for k, v in before.items() if k != "commit"}
    assert (box.etc / "trading.env").read_text() == "OI_TRADING=mainnet\n"


@pytest.mark.parametrize("why, go", [
    ("the GO names another commit", _go(commit="c" * 40)),
    ("the GO's window has ended", _go(not_after="2026-01-01T00:00:00Z")),
    ("the GO's window has not begun", _go(not_before="2099-01-01T00:00:00Z")),
    ("the GO has no origin", {k: v for k, v in _go().items() if k != "origin"}),
    ("the GO has no scope", {k: v for k, v in _go().items() if k != "scope"}),
    ("the GO is for another network", _go(network="testnet")),
])
def test_nothing_is_done_unless_the_go_holds_now_for_the_release_served(box, why, go):
    (box.etc / "go.json").write_text(json.dumps(go))
    got = box.run("ok")
    assert got.returncode == 1 and "nothing done" in got.stdout, why
    assert box.go() == go and (box.etc / "trading.env").exists() and not box.stopped() and box.served() == OLD


def test_nothing_is_done_without_the_switch(box):
    (box.etc / "trading.env").unlink()
    got = box.run("ok")
    assert got.returncode == 1 and not box.stopped() and not (box.etc / "trading.env").exists()


def test_the_release_already_served_is_refused_before_anything_is_done(box):
    got = box.run("ok", sha=OLD)
    assert got.returncode == 1 and "already served" in got.stdout and not box.stopped()


def test_anything_but_a_full_sha_is_refused(box):
    got = box.run("ok", sha="bbbbbbbb")
    assert got.returncode == 1 and not box.stopped()


@pytest.mark.parametrize("how", ["gone", "killed"])
def test_trading_stays_closed_when_the_replace_may_have_left_mainnet_unserved(box, how):
    got = box.run(how)
    assert got.returncode == 3, got.stdout
    assert not (box.etc / "trading.env").exists() and box.go()["commit"] == OLD


def test_a_go_vincent_removes_during_the_swap_is_never_restored(box):
    got = box.run("vincent-removes-the-go")
    assert got.returncode == 3 and "Vincent's gesture" in got.stdout
    assert not (box.etc / "go.json").exists() and not (box.etc / "trading.env").exists()


def test_a_go_vincent_narrows_during_the_swap_is_kept_as_he_wrote_it(box):
    got = box.run("vincent-narrows-the-go")
    assert got.returncode == 3
    assert box.go()["not_after"] == "2026-12-01T00:00:00Z" and box.go()["commit"] == OLD
    assert not (box.etc / "trading.env").exists()


def test_a_replace_refused_reopens_on_the_release_still_served_and_says_so(box):
    got = box.run("refused")
    assert got.returncode == 5 and box.served() == OLD and box.go()["commit"] == OLD
    assert (box.etc / "trading.env").exists()


def test_one_unit_down_after_the_replace_keeps_trading_closed(box):
    """Each unit is checked on its own: `systemctl is-active a b c` would succeed with one of them active."""
    got = box.run("new-release-breaks-a-unit")
    assert got.returncode == 3 and not (box.etc / "trading.env").exists()


@pytest.mark.skipif(not shutil.which("flock"), reason="flock(1) is util-linux's: the machines and CI have it")
def test_a_second_swap_while_one_runs_does_nothing(box):
    holder = subprocess.Popen(["flock", str(box.tmp / "swap.lock"), "sleep", "30"])
    try:
        import time
        time.sleep(0.5)
        got = box.run("ok")
        assert got.returncode == 1 and "another swap" in got.stdout and not box.stopped()
    finally:
        holder.kill()


def test_a_reopen_that_fails_once_the_switch_is_back_closes_trading_again(box):
    """Third review pass: the signer not starting after the switch is put back must not leave trading half open."""
    got = box.run("signer-fails")
    assert got.returncode == 4 and "closed again" in got.stdout
    assert not (box.etc / "trading.env").exists()


# -- dossier 80, §11: the site of the new release — its proxy holds a request through a restart — put and Caddy reloaded
# before the first restart; refused, nothing is done; a replace refused, the site of the release still served put back ----

def _order(box):
    return _read(box.fake / "systemctl.log").splitlines()


def test_the_site_of_the_new_release_is_put_and_caddy_reloaded_before_anything_restarts(box):
    """Vincent's objection on 4d093096: the served release's site has no `lb_try_duration`; the swap restarted the three
    services at « close trading » under that file, a wave of 502. `mainnet-env.sh site NEW` first, trading still open."""
    got = box.run("ok")
    assert got.returncode == 0, got.stdout + got.stderr
    calls = _order(box)
    site = calls.index(f"env site {NEW}")
    changes = [i for i, c in enumerate(calls) if c.split()[0] in ("stop", "restart", "start")]
    assert changes and site < min(changes), calls
    assert f"env site {OLD}" not in calls


def test_a_site_refused_stops_the_swap_with_nothing_done(box):
    (box.fake / "site-refused").write_text(NEW + "\n")
    before = box.go()
    got = box.run("ok")
    assert got.returncode == 1 and "STOP" in got.stdout and "nothing done" in got.stdout, got.stdout + got.stderr
    assert (box.etc / "trading.env").read_text() == "OI_TRADING=mainnet\n" and box.go() == before
    assert not [c for c in _order(box) if c.split()[0] in ("stop", "restart", "start")], _order(box)
    assert not (box.fake / "replace.log").exists() and box.served() == OLD


def test_a_replace_refused_puts_the_site_of_the_release_still_served_back_before_reopening(box):
    got = box.run("refused")
    assert got.returncode == 5 and box.served() == OLD and (box.etc / "trading.env").exists(), got.stdout + got.stderr
    calls = _order(box)
    back = calls.index(f"env site {OLD}")
    assert calls.index(f"env site {NEW}") < back
    reopen = calls.index("start openinterests-mainnet-signer.service")
    last_restart_before_reopen = max(i for i, c in enumerate(calls) if c.startswith("restart") and i < reopen)
    assert back < last_restart_before_reopen < reopen, calls


def test_a_site_of_the_release_still_served_that_is_not_put_back_is_said_and_trading_still_reopens(box):
    (box.fake / "site-refused").write_text(OLD + "\n")
    got = box.run("refused")
    assert got.returncode == 5 and (box.etc / "trading.env").exists() and box.go()["commit"] == OLD
    assert f"the site of {OLD[:8]} was not put back" in got.stdout, got.stdout


def test_a_rollback_marks_the_machine_before_anything_is_done(box):
    """Review 1 of the lighter circuit (2026-12-15): the release undone is written on the machine first; no local record
    holds there until a full proof is green on the release served (deploy/mainnet-env.sh `local_holds`)."""
    got = box.run("ok", NEW, "--rollback")
    assert got.returncode == 0, got.stdout + got.stderr
    log = _read(box.fake / "systemctl.log").splitlines()
    #: THE RELEASE BUILT FIRST (adversarial review of #1805, C4), THEN THE MARK, BEFORE ANYTHING ELSE
    assert log[:2] == [f"env build {NEW}", f"env rolled-back {OLD}"] and box.served() == NEW
    #: THE MARK NOT WRITTEN: NOTHING DONE
    (box.srv / "current").unlink()
    (box.srv / "current").symlink_to(box.srv / "releases" / OLD)
    (box.fake / "systemctl.log").unlink()
    (box.fake / "mark-fails").touch()
    got = box.run("ok", NEW, "--rollback")
    assert got.returncode == 1 and "nothing done" in got.stdout and not box.stopped() and box.served() == OLD
    #: ANY OTHER OPTION: NOTHING DONE
    assert box.run("ok", NEW, "--force").returncode == 1


@pytest.mark.parametrize("more", [("--rollback",), ()])
def test_a_release_that_cannot_be_built_changes_nothing_trading_and_the_served_release_as_they_were(box, more):
    """Adversarial review of #1805, C4: the prune keeps three releases, so a rollback's target may be gone; it is built
    again from the clone BEFORE the mark of the rollback and before trading closes. Its build failed: nothing done —
    the mark unwritten, trading open, the red release still served — said, and `deliver.py --resume` tries again."""
    (box.fake / "build-fails").touch()
    got = box.run("ok", NEW, *more)
    assert got.returncode == 1 and f"STOP: {NEW[:8]} could not be built" in got.stdout and "nothing done" in got.stdout
    assert _read(box.fake / "systemctl.log").splitlines() == [f"env build {NEW}"]
    assert (box.etc / "trading.env").exists() and box.served() == OLD and not box.stopped()
    assert not (box.fake / "replace.log").exists()


def test_a_plain_swap_writes_no_mark(box):
    assert box.run("ok").returncode == 0 and "rolled-back" not in _read(box.fake / "systemctl.log")


# -- incident of 2026-12-17, 13:17 UTC: the ninth swap of the day, minutes after the previous one, found the approval
# service at its start limit (burst 3 in 600 s: three starts per swap, close, switch and reopen); the close's restart
# was refused, the reopen on the release served too, trading stayed closed and the site down until the window passed -----

def test_swaps_in_a_row_never_hit_the_units_start_limit(box):
    """Every start the swap makes is its own gesture: it sets each unit's start count back to zero
    (`systemctl reset-failed`) before starting it, so that deliveries minutes apart never meet the limit meant for a
    unit that crashes in a loop."""
    for n, sha in enumerate((NEW, OLD, NEW, OLD, NEW, OLD)):
        got = box.run("ok", sha)
        assert got.returncode == 0, (n, got.stdout + got.stderr)
        assert box.served() == sha and box.go()["commit"] == sha and (box.etc / "trading.env").exists()
    assert not _read(box.fake / "limited").strip()


def test_the_reopen_on_the_release_served_is_not_refused_by_the_start_limit(box):
    """The way back of 13:17: the close's restarts already counted, the reopen on the release still served starts the
    units again — a start the swap makes, never refused for the count."""
    for u in PERMANENT:
        (box.fake / f"starts.{u}").write_text("5\n")                   # at the limit before the swap begins
    got = box.run("refused")
    assert got.returncode == 5 and box.served() == OLD and (box.etc / "trading.env").exists(), got.stdout + got.stderr
    calls = _order(box)
    first_start = min(i for i, c in enumerate(calls) if c.split()[0] in ("start", "restart"))
    assert calls.index("reset-failed " + " ".join((*PERMANENT, UNITS[3]))) < first_start, calls
