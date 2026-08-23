"""LE KPI QUALITÉ DU GATE — ses propres garde-fous.

Vincent, 2026-08-14 : « Il faut comprendre surtout pourquoi il y a des
erreurs et les corriger. C'est un kpi de qualité. »

Un KPI qui se trompe est pire qu'aucun KPI : il oriente le travail. Le
comptage manuel du jour a déjà contredit le panel (« 17 briefs bloqués »
contre 11 réels sur 90 publiés), donc l'instrument doit être juste sur
les cas qui l'ont piégé — le préfixe `- ` du lint, une panne d'API qui
n'est PAS un rejet du gate, et une ligne d'avant l'instrumentation qui
ne doit pas compter comme un rejet sans cause.
"""
import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

_s = importlib.util.spec_from_file_location(
    "gate_failures", REPO / "analysis" / "gate_failures.py")
gf = importlib.util.module_from_spec(_s)
_s.loader.exec_module(gf)

from openinterests.validate import gate_failure_class  # noqa: E402


def test_the_lint_prefix_does_not_hide_the_family():
    """`brief_lint` préfixe ses violations d'un `- ` quand le copywriter
    les collecte. Une classification ancrée sur le crochet en tête aurait
    rangé SIX rejets sur onze — la cause dominante — dans « other »."""
    assert gate_failure_class(["- [lexicon] acronym «CPI» not in docs"]) == "lexicon"
    assert gate_failure_class(["[provenance] display «x»"]) == "provenance"
    assert gate_failure_class(["[state-diff] «+1.2%» not found"]) == "state-diff"


def test_an_unknown_family_is_named_not_raised():
    """Un KPI qui plante sur une famille de contrôle nouvelle emporterait
    le produit avec lui. Une ligne non classée est un moindre mal."""
    assert gate_failure_class(["[famille-inedite] x"]) == "other"
    assert gate_failure_class([]) == "unknown"
    assert gate_failure_class(None) == "unknown"


def test_an_api_outage_is_not_a_gate_rejection():
    """`aborted` marque une panne de génération : compter ça comme un
    rejet du gate ferait chercher un défaut de qualité là où il y a une
    panne réseau."""
    rows = [{"ts": 10, "passed": False, "aborted": "generation-api:Timeout",
             "cost_usd": 0.0},
            {"ts": 11, "passed": False, "gate_class": "integrity",
             "cost_usd": 0.85},
            {"ts": 12, "passed": True, "cost_usd": 0.44}]
    out = gf.from_metrics(rows)
    assert len(out["fails"]) == 1
    assert out["passes"] == 1
    assert out["classes"]["integrity"] == 1
    assert out["cost"] == 0.85


def test_a_row_from_before_the_instrumentation_is_not_counted():
    """Une ligne `passed: false` sans cause ne prouve pas un rejet du
    gate — elle prouve qu'on ne sait pas. La compter gonflerait le taux
    avec des rejets dont on ne peut rien dire."""
    rows = [{"ts": 10, "passed": False, "cost_usd": 0.9}]     # avant le 14/08
    assert gf.from_metrics(rows)["fails"] == []


def test_the_kpi_reads_the_ts_format_production_actually_writes():
    """TROUVÉ LE 2026-08-17 : `metrics.jsonl` porte TOUJOURS un `ts` ISO
    (`daily_brief.py` n'écrit jamais d'entier), donc `int(r.get("ts")
    or 0)` levait `ValueError` sur CHAQUE ligne réelle — ce KPI n'avait
    tourné avec succès aucune fois en production depuis sa création,
    avalé en silence par le `|| true` du runner. Les autres tests de ce
    fichier utilisent un `ts` entier synthétique et n'auraient donc
    JAMAIS attrapé ce défaut — celui-ci rejoue la forme réelle, minute
    ET seconde-précision, les deux vues en production."""
    rows = [{"ts": "2026-08-10T13:56Z", "passed": False,
             "gate_class": "integrity", "cost_usd": 0.85},
            {"ts": "2026-08-10T14:21:00Z", "passed": True}]
    out = gf.from_metrics(rows)
    assert len(out["fails"]) == 1 and out["passes"] == 1
    assert out["classes"]["integrity"] == 1


def test_the_since_filter_still_works_on_iso_timestamps():
    old = {"ts": "2026-08-01T00:00Z", "passed": False,
           "gate_class": "integrity", "cost_usd": 1.0}
    recent = {"ts": "2026-08-16T00:00Z", "passed": False,
              "gate_class": "integrity", "cost_usd": 1.0}
    from datetime import datetime, timezone
    since_ts = int(datetime(2026, 8, 10, tzinfo=timezone.utc).timestamp())
    out = gf.from_metrics([old, recent], since_ts)
    assert len(out["fails"]) == 1
    assert out["fails"][0] is recent


def test_an_unparseable_ts_is_treated_as_epoch_zero_not_a_crash():
    rows = [{"ts": "n'importe quoi", "passed": False,
             "gate_class": "integrity", "cost_usd": 1.0}]
    out = gf.from_metrics(rows, since_ts=0)
    assert len(out["fails"]) == 1
    out2 = gf.from_metrics(rows, since_ts=1)
    assert out2["fails"] == []


def test_the_cron_log_reader_finds_cause_cost_and_denominator():
    log = (
        "=== 2026-08-13T06:30Z run ===\n"
        "BTC: sent=True judge acc=5 recipe=4 voice=4 PASS  cost=$0.4400\n"
        "BTC: GATE FAILED after retry: - [lexicon] acronym «CPI» not in docs"
        "  cost=$0.9924\n"
        "ETH: GATE FAILED after retry: [integrity] bearish trigger 1882.5 is"
        " already satisfied  cost=$0.7102\n"
        "ETH: sent=True judge acc=5 recipe=3 voice=2 FAIL  cost=$0.4808\n")
    out = gf.from_cron_log(log)
    assert len(out["fails"]) == 2
    assert out["published"] == 2                  # LE DÉNOMINATEUR
    assert out["classes"]["lexicon"] == 1 and out["classes"]["integrity"] == 1
    assert out["cost"] == 1.70


def test_the_rate_is_rendered_with_its_denominator():
    """« 11 rejets » se lit comme une catastrophe ou comme rien selon
    l'humeur. « 11 sur 90 » se lit."""
    rows = [{"ts": 1, "passed": False, "gate_class": "integrity", "cost_usd": 1.0},
            {"ts": 2, "passed": True}, {"ts": 3, "passed": True},
            {"ts": 4, "passed": True}]
    txt = gf.render(gf.from_metrics(rows), gf.from_cron_log(""), None)
    assert "1 rejets / 4 générations = 25.0%" in txt
    assert "`integrity` | 1" in txt


def test_a_window_with_no_structured_cause_says_so_out_loud():
    """Une mesure amputée qui a l'air complète est pire qu'une mesure
    absente — la même règle que pour un diff tronqué."""
    txt = gf.render(gf.from_metrics([]),
                    gf.from_cron_log("X: GATE FAILED after retry: [integrity] a"
                                     "  cost=$0.5\n"), None)
    assert "n'est pas sauvegardé" in txt and "disparaîtra" in txt


# ------------------------------ la deuxième cause : le plan qui regarde derrière

def test_the_forward_bound_is_handed_to_the_model_not_guessed():
    """DEUXIÈME CAUSE DE REJET, mesurée : deux briefs morts sur « bearish
    trigger 63800 is already satisfied », le même jour, sur BTC ET ETH.
    La borne est déterministe — l'état connaît la dernière clôture. La
    faire deviner puis la refuser après deux générations payées est le
    mauvais bout du problème."""
    from openinterests.prompt import forward_bound
    state = {"structure": {"last_4h_closes": [64200, 63900, 63458]}}
    txt = forward_bound(state, "intraday")
    assert "63458" in txt
    assert "ABOVE" in txt and "BELOW" in txt
    assert "4-hour" in txt


def test_the_bound_announced_is_the_bound_that_judges():
    """SURFACE JUMELLE. Une borne annoncée au modèle qui différerait de
    celle qui le juge serait pire que pas de borne : elle apprendrait au
    modèle à viser à côté. Les deux appellent la MÊME fonction."""
    from openinterests.prompt import forward_bound
    from openinterests.validate import reference_close
    state = {"structure": {"last_4h_closes": [64200, 63458]},
             "series": {"candles_4h": []}}
    for cadence in ("intraday", "daily-pre-asia", "swing-weekly"):
        close, candle = reference_close(state, cadence)
        txt = forward_bound(state, cadence)
        if close is None:
            assert txt == "", cadence
        else:
            assert f"{close:g}" in txt and candle in txt, cadence


def test_no_close_means_no_bound_rather_than_a_wrong_one():
    """Sans clôture connue, on se tait. Annoncer une borne fabriquée
    ferait générer contre un chiffre qui n'existe pas."""
    from openinterests.prompt import forward_bound
    assert forward_bound({}, "intraday") == ""
    assert forward_bound(None, "swing") == ""


# ---------------------------------------- l'instrument est-il LU quelque part

def test_the_kpi_is_actually_wired_to_something():
    """MON PROPRE DÉFAUT, trouvé deux heures après avoir nommé la classe.
    `analysis/gate_failures.py` a été construit le 2026-08-14 et branché
    à RIEN : ni le run quotidien, ni le rapport hebdo, ni le dashboard.
    Un instrument qui mesure « la distance entre le code est juste et la
    chose déployée fait son travail », que personne n'exécute."""
    daily = (REPO / "deploy" / "run-daily.sh").read_text(encoding="utf-8")
    assert "analysis/gate_failures.py" in daily
    # et il ne doit pas pouvoir tuer le produit
    line = [ln for ln in daily.splitlines() if "gate_failures.py" in ln][0]
    tail = daily.split("gate_failures.py", 1)[1][:200]
    assert "|| true" in tail, "un KPI ne bloque pas un brief"


def test_the_weekly_report_carries_the_rate_and_the_top_cause():
    """Le rapport du vendredi est le tableau de bord système. Un taux
    sans sa cause dominante ne dit pas quoi corriger : le comptage du
    14 août a montré six rejets sur onze pour un seul acronyme.

    Les lignes portent `lint_pass` PARCE QUE LA PRODUCTION L'ÉCRIT :
    au gate `False`, après publication `True`. Les fixtures l'omettaient,
    et c'est ce qui a laissé passer la confusion du 2026-08-23 entre un
    rejet du gate et un brief publié sous la barre du juge — même classe
    que le `ts` entier de `_row_ts`, un test vert sur une forme que le
    vrai journal ne porte pas.
    """
    from openinterests.weekly_report import gate_kpi_line
    rows = [{"passed": True, "lint_pass": True, "attempts": 2},
            {"passed": False, "lint_pass": False, "attempts": 2,
             "gate_class": "lexicon", "cost_usd": 0.99},
            {"passed": False, "lint_pass": False, "attempts": 2,
             "gate_class": "lexicon", "cost_usd": 0.96},
            {"passed": False, "lint_pass": False, "attempts": 2,
             "gate_class": "integrity", "cost_usd": 0.85}]
    line = gate_kpi_line(rows)
    assert "3 rejection(s) / 4 generations (75%)" in line
    assert "2.80$ burned" in line
    assert "`lexicon` (2)" in line, "la cause dominante est nommée"


def test_the_weekly_line_does_not_count_an_api_outage_as_a_rejection():
    from openinterests.weekly_report import gate_kpi_line
    rows = [{"passed": False, "lint_pass": False, "attempts": 0,
             "aborted": "generation-api:Timeout"},
            {"passed": True, "lint_pass": True, "attempts": 2}]
    assert gate_kpi_line(rows) == "Gate: 0 rejection / 1 generations"


def test_a_quiet_week_says_so_rather_than_dividing_by_zero():
    from openinterests.weekly_report import gate_kpi_line
    assert gate_kpi_line([]) == "Gate: no generation this week"
