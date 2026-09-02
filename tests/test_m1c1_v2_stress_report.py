"""LE RAPPORT DE CRASH-TEST S2 — ce qu'il prouve, et ce qu'il ne prouve pas.

§S2.5 : le rapport hashé « rejoint le dossier du candidat — il fait partie
de ce que le micro-live devra ne pas contredire ». Il doit donc rester
lisible, intègre, et ATTACHÉ au candidat exact qui a été stressé.

LA CHOSE LA PLUS IMPORTANTE QUE CES TESTS ÉPINGLENT
---------------------------------------------------
Ce n'est pas que le verdict soit PASS. C'est que **PASS ne puisse jamais
être lu comme une preuve**. §S2.1 : sur fenêtres brûlées, un stress « peut
tuer, ne peut jamais confirmer » — le candidat a été ajusté dessus, donc
survivre ne prouve rien et mourir informe. §6.4 nomme précisément le
risque : « survivre à S2 sera lu comme une demi-preuve ».

Le rapport porte donc sa propre clause de lecture, et un test le vérifie.
Un rapport qui perdrait cette phrase deviendrait, six mois plus tard, un
argument dans un dossier de scale.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from openinterests.research.machine import m1_adapter as A      # noqa: E402
from openinterests.research.machine import registry as R        # noqa: E402
from openinterests.research.machine import stress               # noqa: E402

REPORT = REPO / "docs" / "programs" / "M1" / "M1-C1-V2-STRESS-REPORT.json"
BUNDLE = REPO / "docs" / "programs" / "M1" / "M1-C1-V2-BUNDLE.json"


@pytest.fixture(scope="module")
def report():
    if not REPORT.exists():
        pytest.skip("le crash-test n'a pas encore tourné")
    return json.loads(REPORT.read_text(encoding="utf-8"))


# ------------------------------------------------------------- l'intégrité

def test_the_report_hashes_to_its_own_content(report):
    """§S2.9. Un rapport dont le hash ne couvre pas ce qu'il contient est
    un fichier, pas une preuve."""
    body = {k: v for k, v in report.items() if k != "sha256"}
    assert stress.report_sha256(body) == report["sha256"]


def test_the_report_names_the_exact_candidate_it_stressed(report):
    """Un rapport détaché de son bundle laisserait un micro-live « ne pas
    contredire » un stress qui portait sur autre chose."""
    bundle = json.loads(BUNDLE.read_text(encoding="utf-8"))
    assert report["sha_bundle"] == bundle["sha_bundle"]
    assert report["candidate"] == bundle["name"]


def test_the_thresholds_are_the_ones_frozen_at_T0(report):
    """§S2.6 : « seuils instanciés et hashés à T0, AVANT exécution ». La
    batterie refuse un hash qui ne correspond pas ; ce test garde la
    correspondance visible dans le dossier."""
    bundle = json.loads(BUNDLE.read_text(encoding="utf-8"))
    assert report["thresholds_sha"] == bundle["gates"]["S2"]["thresholds_sha"]
    assert report["thresholds"] == bundle["gates"]["S2"]["thresholds"]


# --------------------------------------------- PASS n'est jamais une preuve

def test_the_report_carries_its_own_reading_clause(report):
    """§S2.1 et §6.4. Sans cette phrase DANS le rapport, « le candidat a
    survécu au stress » deviendra une demi-preuve dans un dossier futur —
    et le lecteur sera moi."""
    reading = report["reading"]
    assert "ABSENCE OF OBJECTION" in reading
    assert "never evidence for the candidate" in reading
    assert "Only post-T0 data promotes" in reading


def test_the_verdict_reads_the_kills_and_NOTHING_else(report):
    """Les diagnostics rapportent sans tuer (§S2.6, dernier point). Un
    diagnostic catastrophique ne peut pas retourner le verdict, et un
    diagnostic flatteur ne peut pas l'améliorer."""
    assert report["verdict"] == ("KILL" if report["kills"] else "PASS")
    assert set(report["checks"]) == set(stress.KILLS)


def test_the_five_kills_all_ran(report):
    """Un check absent n'est pas un check passé. La batterie refuse déjà
    de rapporter un contrôle vide ; ce test le garde vrai au niveau du
    dossier."""
    for kid in stress.KILLS:
        assert kid in report["checks"]
        assert "triggered" in report["checks"][kid]


# ------------------------------------------------ la preuve d'accès §5bis.7

def test_the_run_never_indexed_past_the_burnt_exploration_window(report):
    """§5bis.7. La preuve est le TIMESTAMP RÉELLEMENT INDEXÉ, jamais la
    fenêtre demandée — une preuve dérivée de la déclaration qu'elle
    prétend prouver n'est pas une preuve. C'est le défaut exact que le
    diagnostic E2 avait publié (`holdout2_never_touched` prouvé sur les
    seuls points d'entrée et de sortie)."""
    proof = report["access_proof"]
    assert proof["stayed_inside_burnt_windows"] is True
    assert proof["access_max_ts"] < A.WINDOW[1]
    assert proof["access_max_ts"] < A.HOLDOUT2[0]
    assert proof["access_max_ts"] < A.T0_LEGACY
    assert proof["windows_requested"], "aucune fenêtre enregistrée"
    for w in proof["windows_requested"]:
        assert A.WINDOW[0] <= w[0] and w[1] <= A.WINDOW[1]


def test_the_witnesses_earned_the_right_to_be_witnesses(report):
    """La parité est dans le rapport, pas seulement dans un log : K-S2b
    est tranché sur ces deux témoins, et le dossier doit porter la raison
    pour laquelle on a le droit de s'en servir."""
    assert report["parity"]["parity_ok"] is True
    for arm, row in report["parity"]["arms"].items():
        assert row["ok"], arm


def test_the_filiation_travels_with_the_report(report):
    """Un rapport de stress §5bis sans sa filiation serait un rapport dont
    personne ne pourrait dire de quel candidat legacy il hérite."""
    df = report["migration"]["derived_from"]
    assert R.filiation_problems({"candidate": "M1-C1-V2",
                                 "derived_from": df}) == []


# ------------------------------------------- les fragilités PUBLIÉES

def test_the_non_killing_diagnostics_are_published_not_hidden(report):
    """§S2.6 : sous-périodes, sensibilité top-N, choc de funding
    « rapportent sans tuer : fragilités publiées ». Les taire rendrait le
    PASS plus propre qu'il n'est."""
    d = report["diagnostics"]
    assert set(d["subperiods"]) == {"M1-H1st", "M1-H2nd"}
    assert set(d["top_n_sensitivity"]) == {"15", "25", "40"}
    assert set(d["funding_shock"]) == {"0.5", "2.0"}
    assert "not applicable" in d["cross_venue_transfer"]


def test_the_subperiod_note_declares_its_own_low_power(report):
    """Une table de sous-périodes sans cette étiquette se lit comme une
    preuve de robustesse — y compris par celui qui l'a écrite."""
    assert "low power BY CONSTRUCTION" in report["diagnostics"]["_note"]
    assert "prove nothing either way" in report["diagnostics"]["_note"]


def test_the_registry_records_the_verdict_either_way():
    """Un run dont le mauvais résultat pourrait ne pas être écrit n'est
    pas un gate. La ligne existe, elle porte le stage atteint, et son
    `note` répète que PASS n'est pas une preuve."""
    entries = R.load()
    lines = [e for e in entries if e.get("candidate") == "M1-C1-V2"]
    assert lines, "le candidat migré n'est pas au registre"
    # La ligne du crash-test lui-même : elle porte le verdict ET la clause
    # de lecture, quel que soit ce qui s'est écrit après.
    readout = next(e for e in lines if "jamais une preuve" in
                   str(e.get("note", "")))
    assert readout["status"] in ("STRESSED", "KILLED")
    assert R.validate_entries(entries) == []


def test_the_stress_PASS_is_now_marked_INVALID_by_a_later_line():
    """Le rapport a été invalidé le 2026-09-02 : un funding absent était
    converti en zéro sur 18,1 % des barres évaluées, et la branche A des
    règles gelées se déclenche sur `funding <= 0`.

    Le blocage est une LIGNE DE PLUS, jamais une réécriture : le registre
    est append-only, et ce qu'on croyait le jour du PASS reste lisible à
    côté de ce qui l'a annulé. Un registre qui effacerait le PASS ne
    prouverait plus qu'on a cru l'avoir."""
    lines = [e for e in R.load() if e.get("candidate") == "M1-C1-V2"]
    block = [e for e in lines if e.get("event") == "block"]
    assert block, "l'invalidation du crash-test n'est pas au registre"
    last = block[-1]
    assert "INVALIDE" in last["next_gate"]
    # Invalide n'est pas KILL : un crash-test invalide n'a rien tranché.
    assert last["status"] == "STRESSED"
    assert "n'a rien" in last["next_gate"] or "pas un KILL" in \
        last["next_gate"]
    assert last["owner_action"].startswith("vincent:")
