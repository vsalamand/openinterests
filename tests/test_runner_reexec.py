"""A runner must execute the code it just pulled.

`git reset --hard` REPLACES the running script; bash keeps reading the old
inode, so before 2026-08-07 every change to a runner took effect one run
late — that is how the check-in panel, merged at 09:24, was missing from the
09:35 run's product list. The re-exec closes it; this test proves the
mechanism and that each runner still carries it in the right order.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUNNERS = ("deploy/run-daily.sh", "deploy/run-eventcheck.sh",
           "deploy/run-intraday.sh")


def test_a_script_replaced_under_the_running_shell_runs_the_new_code(tmp_path):
    old = tmp_path / "runner.sh"
    new = tmp_path / "new.sh"
    new.write_text(
        '#!/usr/bin/env bash\nset -uo pipefail\n'
        'if [ -z "${OI_RUNNER_REEXEC:-}" ]; then\n'
        '  cp "%s" "$0"\n'
        '  export OI_RUNNER_REEXEC=1\n'
        '  exec bash "$0" "$@"\n'
        'fi\n'
        'echo NEW\n' % new, encoding="utf-8")
    old.write_text(
        '#!/usr/bin/env bash\nset -uo pipefail\n'
        'if [ -z "${OI_RUNNER_REEXEC:-}" ]; then\n'
        '  cp "%s" "$0"\n'          # stands in for `git reset --hard`
        '  export OI_RUNNER_REEXEC=1\n'
        '  exec bash "$0" "$@"\n'
        'fi\n'
        'echo OLD\n' % new, encoding="utf-8")
    out = subprocess.run(["bash", str(old)], capture_output=True, text=True)
    assert out.stdout.strip() == "NEW", out


def test_every_runner_pulls_then_re_execs_before_doing_any_work():
    for sh in RUNNERS:
        text = (REPO / sh).read_text(encoding="utf-8")
        pull = text.index("git reset --hard")
        rex = text.index('exec bash "$0"')
        run = text.index("daily_brief.py" if "eventcheck" not in sh
                         else "event_check.py")
        assert pull < rex < run, sh
        # the guard must be able to end the recursion
        assert text.count("OI_RUNNER_REEXEC=1") == 1, sh


def test_the_lock_is_never_dropped_across_the_re_exec():
    """fd 9 survives exec, so the lock is held continuously — but only if the
    flock is NOT re-taken by the second shell (a second open of the same
    file is a distinct lock and would fail, killing the run).

    La prise est une ATTENTE BORNÉE depuis le 2026-08-16 : run-scan.sh
    (*/5) tient les verrous des runners pendant ses secondes de
    démarrage, et un `-n` à :30 pile a perdu la course et sauté le run
    du jour entier. L'invariant de CE test est inchangé — une seule
    prise, avant le re-exec, jamais reprise après."""
    for sh in RUNNERS:
        text = (REPO / sh).read_text(encoding="utf-8")
        assert text.count("flock -w 300 9") == 1, sh
        assert "flock -n 9" not in text, sh
        assert text.index("flock -w 300 9") < text.index('exec bash "$0"'), sh


def test_a_bounded_wait_actually_waits_out_a_short_holder(tmp_path):
    """Preuve d'EFFET, pas d'invocation (finding [Q1] du gate) : deux
    processus réels se disputent un verrou. Le premier le tient une
    seconde ; le second, en attente bornée, doit attendre PUIS réussir —
    là où un `-n` meurt immédiatement. C'est le mécanisme exact sur
    lequel les runners s'appuient depuis le correctif du 2026-08-16,
    prouvé sur cette plateforme avec des durées de test."""
    import subprocess
    import time
    lock = tmp_path / "race.lock"
    holder = subprocess.Popen(
        ["flock", str(lock), "-c", "sleep 1"])
    time.sleep(0.2)                      # le temps que le holder prenne
    try:
        # -n perd la course : c'est le comportement qui a sauté le run
        # du 16 août.
        rc_n = subprocess.run(
            ["flock", "-n", str(lock), "-c", "true"]).returncode
        assert rc_n != 0
        # L'attente bornée survit au détenteur court.
        t0 = time.monotonic()
        rc_w = subprocess.run(
            ["flock", "-w", "10", str(lock), "-c", "true"]).returncode
        assert rc_w == 0
        assert time.monotonic() - t0 < 10   # a attendu, pas expiré
    finally:
        holder.wait()


def test_a_waited_lock_leaves_its_duration_in_the_skip_journal(tmp_path):
    """Preuve d'EFFET pour la ligne `*-lock: waited Ns` (finding
    [Q1/Q5] du gate sur le correctif du 2026-08-21) : le bloc de verrou
    RÉEL de chaque runner — extrait du fichier, jamais recopié, seul le
    chemin du verrou est substitué — est exécuté contre un détenteur
    réel qui tient le verrou ~4 s. L'attente dépasse le seuil de 2 s et
    la durée doit se retrouver dans data/daily_skips.log : c'est la
    seule mesure qui recalibrera un jour le budget de 300 s, et une
    ligne jamais exercée est une mesure qui n'existe pas."""
    import subprocess
    import time
    for name, tag in (("run-daily.sh", "daily-lock"),
                      ("run-eventcheck.sh", "eventcheck-lock"),
                      ("run-intraday.sh", "intraday-lock")):
        sh = (REPO / "deploy" / name).read_text(encoding="utf-8")
        block = "exec 9>" + sh.split("exec 9>", 1)[1].split("DATA_KEEP=", 1)[0]
        workdir = tmp_path / name
        workdir.mkdir()
        lock = workdir / "the.lock"
        # Le vrai chemin /tmp/oi-*.lock est substitué : même logique,
        # verrou isolé du poste de test.
        block = block.replace("/tmp/oi-daily.lock", str(lock))
        block = block.replace("/tmp/oi-intraday.lock", str(lock))
        holder = subprocess.Popen(["flock", str(lock), "-c", "sleep 4"])
        time.sleep(0.3)
        try:
            rc = subprocess.run(["bash", "-c", block], cwd=workdir,
                                capture_output=True, text=True,
                                timeout=30).returncode
            assert rc == 0, f"{name}: le bloc de verrou a rendu {rc}"
        finally:
            holder.wait()
        journal = (workdir / "data" / "daily_skips.log").read_text(
            encoding="utf-8")
        line = next(ln for ln in journal.splitlines() if tag in ln)
        waited = int(line.split("waited ", 1)[1].rstrip("s"))
        assert waited >= 2, f"{name}: durée journalisée invraisemblable"
