"""The health check's own contract — it is the OPS line of the dashboard.

`deploy/health_check.py` asserts the system's state; this asserts the one
thing the SCRIPT owes its reader, which no other test could see: the line
the dashboard prints must be actionable.
"""
from __future__ import annotations

import importlib.util
import json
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


def test_the_scan_freshness_check_is_gated_on_the_scan_s_own_window():
    """TROUVÉ 2026-08-23 (un dimanche, sur le vrai health_check du VPS).
    `intraday_scan.in_window` exige un JOUR DE SEMAINE, donc samedi et
    dimanche aucune bougie n'est écrite — par conception. Le contrôle de
    fraîcheur avertissait quand même, tous les week-ends depuis sa
    création. Une alerte qui se déclenche deux jours sur sept sans rien
    signaler est une alerte que personne ne lit, et c'est comme ça que la
    vraie passe inaperçue.

    Et la fenêtre est IMPORTÉE de la production, jamais recopiée : un
    calendrier réécrit dans l'instrument diverge du calendrier réel à la
    première évolution (défaut de surface jumelle)."""
    import sys
    sys.path.insert(0, str(REPO / "src"))
    sys.path.insert(0, str(REPO / "scripts"))
    from intraday_scan import in_window
    # MISE À JOUR DU MÊME JOUR : la strate week-end (intraday-2.8-weekend)
    # a ouvert les mêmes plages horaires 7 jours sur 7 — le dimanche midi
    # est maintenant DANS la fenêtre, et la fraîcheur s'y juge aussi.
    # L'important épinglé ici ne change pas : le contrôle importe la
    # fenêtre de production au lieu de la réécrire, donc il a suivi ce
    # changement de règle TOUT SEUL — c'est exactement pourquoi la
    # réécrire ici serait le défaut de surface jumelle.
    sunday = int(datetime(2026, 8, 23, 12, tzinfo=timezone.utc).timestamp())
    assert in_window(sunday)
    late = int(datetime(2026, 8, 23, 22, tzinfo=timezone.utc).timestamp())
    assert not in_window(late)          # hors plage horaire, tout jour
    monday = int(datetime(2026, 8, 24, 12, tzinfo=timezone.utc).timestamp())
    assert in_window(monday)
    # et le code du contrôle importe bien cette fonction-là
    src = (REPO / "deploy" / "health_check.py").read_text(encoding="utf-8")
    assert "from intraday_scan import in_window" in src


def test_the_scan_skip_count_is_published_and_never_a_bar(tmp_path):
    """La ligne journalisée par `run-scan.sh` depuis le 2026-08-23 a un
    LECTEUR. Une trace que rien ne relit est le défaut d'un cran
    au-dessus — c'est exactement ce qui a laissé `gate_failures.py`
    cassé trois jours. Et c'est une divulgation : aucune barre n'est
    posée ici, toute barre qui refuse quelque chose est l'arbitrage de
    Vincent."""
    now = int(datetime(2026, 8, 23, 12, tzinfo=timezone.utc).timestamp())
    _skips_log(tmp_path, [
        f"2026-08-22T13:{m:02d}:01Z scan-skip: a daily run holds "
        "/tmp/oi-daily.lock" for m in range(30)])
    ok, why = hc.scan_skips(now, repo=tmp_path)
    assert ok, "un compte de sauts de scan ne fait jamais échouer"
    assert "scan pass(es) skipped on a lock in 3 days" in why
    assert "no bar set" in why
    ok, why = hc.scan_skips(now, repo=tmp_path / "vide")
    assert ok and "no scan skip recorded" in why


def test_the_smart_money_watchlist_absence_is_stated_not_skipped():
    """TROUVÉ 2026-08-23. Sans `data/hl_watchlist.json`, trois choses se
    taisaient ensemble : l'archiveur rendait 0 sans rien dire, le
    contrôle de heartbeat sautait entièrement, et l'axe smart-money —
    24/7, capture-or-lose, irrécupérable a posteriori — mourait sans une
    ligne nulle part. Le fichier a été écrit UNE fois à la main le
    11/08 ; ni git ni DATA_KEEP ne le régénèrent. Un contrôle qui
    s'efface avec son entrée est vert par absence, la classe même que ce
    script existe pour fermer."""
    src = (REPO / "deploy" / "health_check.py").read_text(encoding="utf-8")
    head, _, tail = src.partition('wl = REPO / "data" / "hl_watchlist.json"')
    # la présence du watchlist est AFFIRMÉE avant tout `if wl.exists()`
    assert tail.index("smart-money watchlist present") < tail.index(
        "if wl.exists():"), "l'absence doit se dire avant de sauter"


def test_the_x_setups_flow_warns_after_two_quiet_days(tmp_path):
    """Siège CTO (round daily-x-setups-v1) : « un jour à zéro setup
    est-il un marché calme ou une panne Grok ? » Deux jours pleins de
    silence sur un flux à deux tirs/jour se signalent — en WARN, jamais
    en échec (le rendement de Grok est variable par nature) — et la
    jeunesse du bras ne compte pas comme silence."""
    young = int(datetime(2026, 8, 24, 12, tzinfo=timezone.utc).timestamp())
    ok, why = hc.x_setups_quiet(young, repo=tmp_path)
    assert ok and "too young" in why
    later = int(datetime(2026, 8, 28, 12, tzinfo=timezone.utc).timestamp())
    # LE PIRE CAS D'ABORD ([Q2] du gate) : le journal qui n'existe PAS
    # après l'armement — « jamais tourné » ne doit pas se lire comme
    # « rien à dire ».
    ok, why = hc.x_setups_quiet(later, repo=tmp_path)
    assert not ok and "absent" in why
    (tmp_path / "data").mkdir(exist_ok=True)
    j = tmp_path / "data" / "filtered_cards.jsonl"
    j.write_text("", encoding="utf-8")
    ok, why = hc.x_setups_quiet(later, repo=tmp_path)
    assert not ok and "no x-setups card captured in 2 days" in why
    j.write_text('{"event": "emitted", "ts": "2026-08-28T06:33:00Z", '
                 '"card_id": "xs-abc", "card": {}}\n', encoding="utf-8")
    ok, why = hc.x_setups_quiet(later, repo=tmp_path)
    assert ok and "within the last 2 days" in why


def test_shadow_m1c1_is_the_sole_evidence_stream_and_now_watched(tmp_path):
    """Constat de l'audit hebdo du 2026-09-06 : docs/PILOTAGE.md dit que
    data/shadow_m1c1.jsonl est « l'unique génération de preuve admissible
    restante » pour tout le programme de recherche vivant — et rien ne le
    surveillait. Un arrêt silencieux du collecteur (cron tombé, exception
    non gérée) resterait invisible jusqu'au premier regard, des mois plus
    tard. Le pire cas d'abord : le journal absent après T_shadow n'est pas
    « rien à dire »."""
    now = int(datetime(2026, 9, 6, 18, tzinfo=timezone.utc).timestamp())
    ok, why = hc.shadow_m1c1_alive(now, repo=tmp_path)
    assert not ok and "absent" in why
    (tmp_path / "data").mkdir(exist_ok=True)
    j = tmp_path / "data" / "shadow_m1c1.jsonl"
    # Journalisé, mais jamais activé (pas de t_shadow) : toujours un échec,
    # pas un « pas encore l'heure » silencieux.
    j.write_text('{"event": "fetch_error", "coin": "BTC", "t": 1, "err": "x"}\n',
                 encoding="utf-8")
    ok, why = hc.shadow_m1c1_alive(now, repo=tmp_path)
    assert not ok and "t_shadow" in why
    t_shadow_ts = int(datetime(2026, 9, 1, 6, 56, tzinfo=timezone.utc)
                      .timestamp())
    stale_ts = int(datetime(2026, 9, 6, 4, tzinfo=timezone.utc).timestamp())
    j.write_text(
        json.dumps({"event": "t_shadow", "t": t_shadow_ts}) + "\n"
        + json.dumps({"event": "cycle", "t": stale_ts, "boundary": stale_ts,
                      "universe": [], "signals": 0}) + "\n",
        encoding="utf-8")
    ok, why = hc.shadow_m1c1_alive(now, repo=tmp_path)
    assert not ok and "may have stalled" in why
    fresh_ts = now - 3600
    j.write_text(
        json.dumps({"event": "t_shadow", "t": t_shadow_ts}) + "\n"
        + json.dumps({"event": "cycle", "t": fresh_ts, "boundary": fresh_ts,
                      "universe": ["BTC"], "signals": 0}) + "\n",
        encoding="utf-8")
    ok, why = hc.shadow_m1c1_alive(now, repo=tmp_path)
    assert ok and "1h ago" in why


def test_an_undecidable_scan_window_warns_instead_of_passing_green():
    """CONSTAT [Q3] DU GATE QA, et le défaut d'origine en une phrase :
    la branche « on ne sait pas » rendait `warn=False`, donc un PASS
    indiscernable d'un vrai, pendant que son propre commentaire au
    dessus affirmait « on ne rend pas vert ».

    Un défaut logé dans l'écart entre un commentaire et le code exécuté
    ne se referme pas en corrigeant la ligne — il se referme quand la
    décision devient exerçable. D'où la fonction pure, et ce test.
    """
    # Indécidable : vrai (ne bloque pas) MAIS visible.
    ok, warn, msg = hc.scan_freshness_verdict(None, None, "2026-08-23")
    assert ok is True and warn is True and "undecidable" in msg

    # Hors fenêtre (week-end) : un vrai PASS, aucune bougie attendue.
    ok, warn, _ = hc.scan_freshness_verdict(False, None, "2026-08-23")
    assert ok is True and warn is False

    # Dans la fenêtre, sans bougie du jour : un ÉCHEC réel.
    ok, warn, _ = hc.scan_freshness_verdict(True, None, "2026-08-23")
    assert ok is False and warn is True

    # Dans la fenêtre, avec une bougie du jour : PASS.
    import datetime as _dt
    noon = _dt.datetime(2026, 8, 23, 12, tzinfo=_dt.timezone.utc).timestamp()
    ok, _, _ = hc.scan_freshness_verdict(True, noon, "2026-08-23")
    assert ok is True


def test_a_declared_candidate_never_registered_is_a_visible_gap(tmp_path):
    """L'EFFET, PAS L'INVOCATION. `run-daily.sh` appelle prereg_apply.py
    derrière `|| true` : la ligne peut échouer chaque matin sans que rien
    ne rougisse. Ce qui compte est que la coupure train/test EXISTE.

    C'est littéralement l'histoire de ce module : research/prereg.py a
    vécu du 2026-08-15 au 2026-08-23 sans un seul appel en production,
    invisible parce que rien ne vérifiait son effet.
    """
    (tmp_path / "analysis").mkdir()
    (tmp_path / "data").mkdir()
    decl = tmp_path / "analysis" / "prereg_apply.py"

    # Rien de déclaré : rien à signaler.
    decl.write_text("CANDIDATES = ()\n", encoding="utf-8")
    ok, why = hc.prereg_applied(tmp_path)
    assert ok and "aucune" in why

    # Déclarée, aucun registre : l'écart se voit.
    decl.write_text('CANDIDATES = (dict(name="cand-x"),)\n', encoding="utf-8")
    ok, why = hc.prereg_applied(tmp_path)
    assert ok is False and "AUCUN registre" in why

    # Registre présent mais sans elle : l'écart se voit toujours, et la
    # conséquence est nommée — la candidate n'est jugée sur rien.
    (tmp_path / "data" / "prereg.jsonl").write_text(
        '{"name": "autre-chose"}\n', encoding="utf-8")
    ok, why = hc.prereg_applied(tmp_path)
    assert ok is False and "cand-x" in why and "jugée sur rien" in why

    # Inscrite : vert.
    (tmp_path / "data" / "prereg.jsonl").write_text(
        '{"name": "cand-x"}\n', encoding="utf-8")
    ok, why = hc.prereg_applied(tmp_path)
    assert ok and "toutes inscrites" in why


def test_an_offline_self_hosted_runner_is_a_failure_not_a_silence(monkeypatch):
    """LE MODE DE PANNE DE L'OPTION RETENUE (round CTO 2026-08-23, GO 4/4
    « garde-fou dans le même commit que l'installation »).

    Un runner auto-hébergé hors ligne ne fait pas échouer les jobs : il
    les met en file, indéfiniment. Pas de rouge, pas d'alerte, pas de
    délai côté dépôt — le gate ne rend jamais de verdict et l'agent
    fusionne par API. « Vert par absence » d'un cran.
    """
    import subprocess as _sp
    import types as _types

    # NE JAMAIS PATCHER `hc.subprocess.run` : `hc.subprocess` EST le
    # module global, donc muter son attribut le mute pour TOUT LE MONDE
    # — y compris ce qui lance chromium dans les tests de rendu. La
    # restauration de monkeypatch le rattrape en fin de test, mais
    # l'ordre de collecte diffère entre local et CI, et une contamination
    # qui dépend de l'ordre est exactement le genre de rouge qu'on passe
    # une soirée à ne pas comprendre. On remplace la RÉFÉRENCE dans `hc`.
    def _fake(run):
        return _types.SimpleNamespace(
            run=run, SubprocessError=_sp.SubprocessError,
            CompletedProcess=_sp.CompletedProcess)

    # TANT QU'IL N'EST PAS INSTALLÉ, LE CONTRÔLE SE TAIT : une alerte
    # qui se déclenche à vide est une alerte que personne ne lit.
    monkeypatch.setattr(hc, "RUNNER_EXPECTED_SINCE", None)
    ok, why = hc.runner_service()
    assert ok and "not expected yet" in why

    monkeypatch.setattr(hc, "RUNNER_EXPECTED_SINCE", "2026-08-24")

    def _state(value):
        def _run(*a, **k):
            return _sp.CompletedProcess(a[0], 0, stdout=value + "\n", stderr="")
        return _run

    monkeypatch.setattr(hc, "subprocess", _fake(_state("active")))
    ok, why = hc.runner_service()
    assert ok and "active" in why

    # Arrêté : ÉCHEC, et le message nomme la conséquence réelle — la
    # file d'attente, pas juste « service down ».
    monkeypatch.setattr(hc, "subprocess", _fake(_state("inactive")))
    ok, why = hc.runner_service()
    assert ok is False and "QUEUEING" in why and "unjudged" in why

    # Et « je ne peux pas savoir » ne rend pas vert : c'est la classe de
    # défaut que ce fichier a déjà payée deux fois aujourd'hui.
    def _boom(*a, **k):
        raise OSError("systemctl absent")
    monkeypatch.setattr(hc, "subprocess", _fake(_boom))
    ok, why = hc.runner_service()
    assert ok is False and "undecidable" in why


def test_the_unit_name_is_read_from_the_installer_not_copied():
    """CONSTAT [Q6] DU GATE : le nom du service vivait en dur des deux
    côtés — le script qui CRÉE l'unité et la constante qui la VÉRIFIE.
    Renommer d'un seul côté et le garde-fou interroge un service qui
    n'existe plus, en rendant vert. Surface jumelle, dans le garde-fou."""
    name = hc.runner_unit()
    assert name == "actions.runner.openinterests.vps"
    src = (REPO / "deploy" / "setup-runner.sh").read_text(encoding="utf-8")
    assert f"UNIT=/etc/systemd/system/{name}.service" in src


def test_the_guard_and_the_switch_over_must_move_together(tmp_path, monkeypatch):
    """CONSTAT [Q5] DU GATE : livrer le garde-fou avec
    RUNNER_EXPECTED_SINCE=None le rend INERTE, actif seulement à un
    commit ultérieur « non garanti d'arriver » — mot pour mot ce que
    `prereg` a fait pendant huit jours ce mois-ci. Une promesse ne ferme
    pas cette classe ; ce contrôle si."""
    wf = tmp_path / ".github" / "workflows"
    wf.mkdir(parents=True)

    # Rien sur le runner, garde-fou non armé : cohérent.
    (wf / "qa.yml").write_text("jobs:\n  qa:\n    runs-on: ubuntu-latest\n",
                               encoding="utf-8")
    monkeypatch.setattr(hc, "RUNNER_EXPECTED_SINCE", None)
    ok, why = hc.runner_armed_coherently(tmp_path)
    assert ok and "idle" in why

    # Bascule SANS armer : un gate sans filet.
    (wf / "qa.yml").write_text(
        "jobs:\n  qa:\n    runs-on: [self-hosted, vps]\n", encoding="utf-8")
    ok, why = hc.runner_armed_coherently(tmp_path)
    assert ok is False and "guard is inert" in why and "qa.yml" in why

    # Armé ET basculé : cohérent.
    monkeypatch.setattr(hc, "RUNNER_EXPECTED_SINCE", "2026-08-24")
    ok, why = hc.runner_armed_coherently(tmp_path)
    assert ok and "guard armed" in why

    # Armé sans rien dessus : une alarme qui crie dans le vide.
    (wf / "qa.yml").write_text("jobs:\n  qa:\n    runs-on: ubuntu-latest\n",
                               encoding="utf-8")
    ok, why = hc.runner_armed_coherently(tmp_path)
    assert ok is False and "empty room" in why


def test_the_runner_install_never_runs_code_from_the_triggering_branch():
    """CONSTAT [Q4] DU GATE, et le plus grave de la soirée. Ce canal tire
    depuis n'importe quelle branche non fusionnée — convention des
    marqueurs, saine tant que le CONTENU exécuté a été relu. La première
    version checkoutait le script depuis `github.ref_name` : n'importe
    quelle branche pouvait donc exécuter un script arbitraire, avec sudo
    ET le jeton d'administration du dépôt, sur la machine de production,
    sans passer par le gate ni par main."""
    wf = (REPO / ".github" / "workflows" / "runner.yml").read_text(
        encoding="utf-8")
    install = wf[wf.index("ssh -o StrictHostKeyChecking"):]
    assert "origin/main -- deploy/setup-runner.sh" in install
    assert "github.ref_name" not in install
