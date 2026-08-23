"""The health check's own contract — it is the OPS line of the dashboard.

`deploy/health_check.py` asserts the system's state; this asserts the one
thing the SCRIPT owes its reader, which no other test could see: the line
the dashboard prints must be actionable.
"""
from __future__ import annotations

import importlib.util
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "health_check", REPO / "deploy" / "health_check.py")
hc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hc)


def test_a_real_traceback_is_caught_by_its_own_exact_shape():
    """La forme exacte trouvée dans cron.log le 2026-08-17 :
    `gate_failures.py` levait `ValueError` sur chaque ligne depuis le
    14/08, avalée par `|| true`, invisible trois jours faute de revue
    hebdo. Ce test rejoue le log VERBATIM, pas un fac-similé."""
    log = (
        '--- gate KPI 06:34Z ---\n'
        'Traceback (most recent call last):\n'
        '  File "/home/deploy/openinterests/analysis/gate_failures.py",'
        ' line 166, in <module>\n'
        '    raise SystemExit(main())\n'
        '                     ^^^^^^\n'
        '  File "/home/deploy/openinterests/analysis/gate_failures.py",'
        ' line 67, in from_metrics\n'
        '    if int(r.get("ts") or 0) < since_ts:\n'
        '       ^^^^^^^^^^^^^^^^^^^^^\n'
        "ValueError: invalid literal for int() with base 10:"
        " '2026-07-23T09:35Z'\n"
        'hlflow aggregate: 0 bucket(s)\n')
    tbs = hc.unread_tracebacks(log)
    assert len(tbs) == 1
    assert tbs[0].startswith("ValueError: invalid literal")


def test_two_tracebacks_in_the_window_are_both_counted():
    log = ("Traceback (most recent call last):\n"
           "  File \"x.py\", line 1, in <module>\n"
           "    raise ValueError\n"
           "ValueError\n"
           "some ordinary log line\n"
           "Traceback (most recent call last):\n"
           "  File \"y.py\", line 2, in <module>\n"
           "    raise KeyError('x')\n"
           "KeyError: 'x'\n")
    assert len(hc.unread_tracebacks(log)) == 2


def test_a_clean_log_has_no_tracebacks():
    log = "--- stage 1 harvest 06:20Z ---\nharvested 4 idea(s)\n"
    assert hc.unread_tracebacks(log) == []


def test_indented_file_and_caret_lines_never_match_as_the_exception():
    """Une ligne `File "...", line N` ou un caret `^^^` sont indentés —
    seule la ligne finale en colonne 0 doit être extraite, jamais une
    ligne intermédiaire de la trace."""
    log = ('Traceback (most recent call last):\n'
           '  File "a.py", line 1, in <module>\n'
           '    x = 1 / 0\n'
           '        ^^^^^\n'
           'ZeroDivisionError: division by zero\n')
    tbs = hc.unread_tracebacks(log)
    assert tbs == ["ZeroDivisionError: division by zero"]


def test_since_last_run_anchors_on_the_last_boundary_line():
    """Les trois seules lignes que cron.log porte sous cette forme
    (`run-daily.sh`, `run-intraday.sh`, `run-eventcheck.sh`, une par
    tir) — le repère, pas un compte d'octets."""
    log = ("stale content before any run\n"
           "=== 2026-08-16T09:49Z run ===\n"
           "old stuff\n"
           "=== 2026-08-17T06:30Z run ===\n"
           "fresh stuff\n")
    assert hc._since_last_run(log) == "=== 2026-08-17T06:30Z run ===\nfresh stuff\n"


def test_since_last_run_recognises_every_boundary_shape():
    for header in ("=== 2026-08-18T06:30Z run ===",
                  "=== 2026-08-18T13:00Z intraday run ===",
                  "=== 2026-08-18T01:47Z event check ==="):
        log = f"old\n{header}\nnew\n"
        assert hc._since_last_run(log) == f"{header}\nnew\n"


def test_since_last_run_returns_everything_when_no_boundary_exists():
    log = "no run header anywhere in this text\n"
    assert hc._since_last_run(log) == log


def test_a_traceback_from_a_past_run_is_not_reported_after_a_clean_one():
    """FOUND 2026-08-18: the exact regression. gate_failures.py's fix
    landed 2026-08-17 and was confirmed live on the VPS the next day —
    but cron.log is never rotated, so the byte-bounded tail still held
    the OLD traceback, and `unread_tracebacks` kept failing on a defect
    that was already fixed, three runs later. Bounding on the last run
    boundary is what makes the check judge the CURRENT run."""
    log = (
        '=== 2026-08-17T06:30Z run ===\n'
        '--- gate KPI 06:34Z ---\n'
        'Traceback (most recent call last):\n'
        '  File "analysis/gate_failures.py", line 67, in from_metrics\n'
        '    if int(r.get("ts") or 0) < since_ts:\n'
        "ValueError: invalid literal for int() with base 10:"
        " '2026-07-23T09:35Z'\n"
        '=== 2026-08-18T06:30Z run ===\n'
        '--- gate KPI 06:38Z ---\n'
        'no failures\n')
    assert hc.unread_tracebacks(log) != []          # the old defect is real
    assert hc.unread_tracebacks(hc._since_last_run(log)) == []


def _skips_log(tmp_path, lines):
    (tmp_path / "data").mkdir(exist_ok=True)
    (tmp_path / "data" / "daily_skips.log").write_text(
        "\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return tmp_path


def test_no_skip_file_is_the_clean_state(tmp_path):
    ok, why = hc.daily_skips(1000, repo=tmp_path)
    assert ok and "no daily skip" in why
    ok, why = hc.intraday_skips(1000, repo=tmp_path)
    assert ok and "no intraday skip" in why


def test_one_daily_skip_is_legitimate(tmp_path):
    """« Un saut est légitime ; deux de suite sont une panne »."""
    now = int(datetime(2026, 8, 18, 12, tzinfo=timezone.utc).timestamp())
    _skips_log(tmp_path, [
        "2026-08-17T06:30:01Z daily-skip: another run holds "
        "/tmp/oi-daily.lock"])
    ok, why = hc.daily_skips(now, repo=tmp_path)
    assert ok and "1 daily skip" in why


def test_a_daily_skip_and_an_unrelated_intraday_skip_are_not_pooled(
        tmp_path):
    """FOUND 2026-08-18: run-daily.sh/run-eventcheck.sh (one lock,
    /tmp/oi-daily.lock) and run-intraday.sh (a SEPARATE lock,
    /tmp/oi-intraday.lock) both journal to data/daily_skips.log. One
    isolated skip on each lock — both individually legitimate — used to
    sum to "2 in 3 days" and accuse /tmp/oi-daily.lock of being stuck
    when it never had a second skip at all."""
    now = int(datetime(2026, 8, 18, 12, tzinfo=timezone.utc).timestamp())
    _skips_log(tmp_path, [
        "2026-08-16T06:30:01Z daily-skip: another run holds "
        "/tmp/oi-daily.lock",
        "2026-08-17T13:02:01Z intraday-skip: another run holds "
        "the lock"])
    ok, why = hc.daily_skips(now, repo=tmp_path)
    assert ok, why
    assert "1 daily skip" in why
    ok, why = hc.intraday_skips(now, repo=tmp_path)
    assert ok, why
    assert "1 intraday skip" in why


def test_two_real_daily_lock_skips_in_3_days_is_a_fault(tmp_path):
    now = int(datetime(2026, 8, 18, 12, tzinfo=timezone.utc).timestamp())
    _skips_log(tmp_path, [
        "2026-08-16T06:30:01Z daily-skip: another run holds "
        "/tmp/oi-daily.lock",
        "2026-08-17T06:30:01Z eventcheck-skip: another run holds "
        "the lock"])
    ok, why = hc.daily_skips(now, repo=tmp_path)
    assert not ok
    assert "oi-daily.lock is stuck" in why


def test_two_real_intraday_lock_skips_in_3_days_is_a_fault(tmp_path):
    now = int(datetime(2026, 8, 18, 12, tzinfo=timezone.utc).timestamp())
    _skips_log(tmp_path, [
        "2026-08-16T13:00:01Z intraday-skip: another run holds "
        "the lock",
        "2026-08-17T13:00:01Z intraday-skip: another run holds "
        "the lock"])
    ok, why = hc.intraday_skips(now, repo=tmp_path)
    assert not ok
    assert "oi-intraday.lock is stuck" in why


def test_the_ops_line_names_what_is_wrong():
    """"0 failure(s), 1 warning(s)" told the reader something was wrong
    without saying what — on the one surface whose job is to make the
    system's state actionable (panel round 14, two voices)."""
    line = hc.summary([], ["full brief today -> shadow journal activity today"])
    assert "1 warning(s)" in line
    assert "shadow journal activity" in line
    both = hc.summary(["crontab: intraday weekday entry installed"], ["x"])
    assert "FAIL: crontab" in both and "WARN: x" in both


def test_a_green_run_stays_one_short_line():
    """The runner takes the LAST line of this output as the OPS line, and
    the dashboard prints it verbatim: a multi-line summary would ship half
    a sentence."""
    line = hc.summary([], [])
    assert line == "health: 0 failure(s), 0 warning(s)"
    assert "\n" not in hc.summary(["a", "b"], ["c", "d"])


def test_last_run_day_reads_the_date_of_the_most_recent_boundary():
    log = ("=== 2026-08-22T06:33Z run ===\ndes choses\n"
           "=== 2026-08-23T01:57Z event check ===\nautre chose\n"
           "=== 2026-08-23T06:33Z run ===\nle run du jour\n")
    assert hc.last_run_day(log) == "2026-08-23"


def test_last_run_day_is_none_when_the_window_holds_no_boundary():
    """Cas distinct de « pas encore tourné » : on ne SAIT pas. L'appelant
    doit le dire au lieu de rendre vert."""
    assert hc.last_run_day("scan 08:20 {}\nhlpos {}\n") is None


def test_the_morning_run_is_seen_even_when_the_log_grew_past_20k(tmp_path):
    """LA MESURE RÉELLE DU 2026-08-23, rejouée. Ce matin-là l'en-tête du
    run de 06:33 était à 41 163 caractères de la fin de cron.log — le
    scan */5 empile ~20 000 caractères par heure — donc la fenêtre de
    20 000 caractères que `ran_today` lisait le ratait de plus du
    double. Résultat : « no run logged today yet » et TOUS les contrôles
    d'effet du jour sautés en silence, chaque matin, depuis que le scan
    a grossi (SOL/HYPE/ZEC/RWA, 2026-08-12/13).

    Le produit, lui, allait bien : market_history portait ses deux
    lignes du jour. C'est l'instrument qui était aveugle — vert par
    absence, dans le contrôle bâti pour fermer cette classe."""
    noise = "scan 08:20 {\"archived\": 2, \"cards\": 0}\nhlpos {\"written\": 6}\n"
    log = ("=== 2026-08-23T06:33Z run ===\nla sortie du run\n"
           + noise * 1200)                      # ~50 000 caracteres apres
    assert len(log) > 41_163, "le test doit dépasser la distance mesurée"
    # l'ancien contrôle (motif dans les 20 000 derniers caractères) rate
    assert f"=== 2026-08-23" not in log[-20_000:]
    # le nouveau, borné au dernier repère RÉEL, voit le run du jour
    assert hc.last_run_day(log) == "2026-08-23"


def test_a_lock_wait_line_is_never_counted_as_a_skip(tmp_path):
    """TROUVÉ 2026-08-23, défaut auto-infligé. Depuis le 2026-08-21 les
    trois runners écrivent leur DURÉE D'ATTENTE (`*-lock: waited Ns`)
    dans `data/daily_skips.log` — un run qui a attendu puis RÉUSSI,
    l'inverse exact d'un saut. `daily_skips` filtrait par un prédicat
    NÉGATIF (« tout sauf intraday-skip ») : ces lignes passaient, et
    deux runs contendus-mais-réussis en trois jours auraient rendu FAIL
    « /tmp/oi-daily.lock est coincé, le produit ne livre pas » sur des
    runs qui ont livré. Le correctif du 08-21 rend justement l'attente
    normale : la fausse alarme était programmée."""
    now = int(datetime(2026, 8, 23, 12, tzinfo=timezone.utc).timestamp())
    _skips_log(tmp_path, [
        "2026-08-22T06:33:04Z daily-lock: waited 3s",
        "2026-08-22T13:03:02Z intraday-lock: waited 2s",
        "2026-08-23T00:12:05Z eventcheck-lock: waited 7s"])
    ok, why = hc.daily_skips(now, repo=tmp_path)
    assert ok, why
    assert "0 daily skip" in why
    ok, why = hc.intraday_skips(now, repo=tmp_path)
    assert ok, why
    assert "0 intraday skip" in why


def test_a_real_skip_survives_a_flood_of_wait_lines(tmp_path):
    """Le filtre passe AVANT la fenêtre des vingt dernières lignes.
    Sinon les lignes d'attente — bien plus fréquentes que les sauts —
    chassent le vrai saut hors de la fenêtre et le compteur rend vert.
    Exactement la leçon déjà payée le 2026-08-16 sur `lab_cards[-10:]`
    du smoke, où le trafic swing chassait les cartes du labo."""
    now = int(datetime(2026, 8, 23, 12, tzinfo=timezone.utc).timestamp())
    lines = ["2026-08-21T06:33:01Z daily-skip: another run holds "
             "/tmp/oi-daily.lock",
             "2026-08-21T13:03:01Z eventcheck-skip: another run holds "
             "the lock"]
    lines += [f"2026-08-22T06:33:{s:02d}Z daily-lock: waited 3s"
              for s in range(40)]
    _skips_log(tmp_path, lines)
    ok, why = hc.daily_skips(now, repo=tmp_path)
    assert not ok, why
    assert "oi-daily.lock is stuck" in why
