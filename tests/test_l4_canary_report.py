"""JUGER UN RUN DU CANARY — `docs/history/tranches/2026-09-17-juger-un-run-du-canary.md`."""
from __future__ import annotations

import json

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import canary_report as CR

TOUS = [c for c in CR.CRITERES if c != "C13"]
SANS_EXEC = ["C1", "C2", "C3", "C9", "C11", "C12", "C14"]
OPTIONNELS = ("C4", "C5", "C6", "C7", "C8", "C10")


def _etablis(criteres, **change):
    faits = {c: CR.constat(CR.ETABLI, f"preuve {c}") for c in criteres}
    faits.update(change)
    return faits


def _non_exerce(c):
    return CR.constat(CR.NON_ETABLI, f"{c} non exercé", exerce=False)


def _sans_execution(**change):
    faits = _etablis(SANS_EXEC, **{c: _non_exerce(c) for c in OPTIONNELS})
    faits.update(change)
    return faits


# --- le verdict, par priorité

def test_an_executed_run_with_every_criterion_established_passes():
    jugement = CR.juger(_etablis(TOUS), execution=True)
    assert jugement["verdict"] == CR.PASS and jugement["constats"] == []
    assert jugement["criteres"]["C13"]["classe"] == CR.ETABLI
    assert all(k["requis"] for k in jugement["criteres"].values())
    assert jugement["criteres"]["C1"]["niveau"] == "T puis M"


def test_a_run_without_execution_and_its_requirements_is_not_opened():
    jugement = CR.juger(_sans_execution(), execution=False)
    assert jugement["verdict"] == CR.NON_OUVERT
    assert {c["critere"] for c in jugement["constats"]} == {
        "C4", "C5", "C6", "C7", "C8", "C10"}
    assert not jugement["criteres"]["C6"]["requis"]
    assert jugement["criteres"]["C9"]["requis"]


def test_an_exercised_optional_criterion_becomes_required():
    """Sans exécution, C4 exercé mais non établi disqualifie (N7)."""
    faits = _sans_execution(C4=CR.constat(CR.NON_ETABLI, "sans preuve"))
    jugement = CR.juger(faits, execution=False)
    assert jugement["verdict"] == CR.NON_TERMINE
    assert jugement["criteres"]["C4"]["requis"]
    assert not jugement["criteres"]["C5"]["requis"]


@pytest.mark.parametrize("critere", ["C4", "C5", "C10"])
def test_each_optional_criterion_is_required_once_exercised(critere):
    faits = _sans_execution(**{critere: CR.constat(CR.NON_ETABLI, "x")})
    assert CR.juger(faits, execution=False)["verdict"] == CR.NON_TERMINE


def test_an_absent_optional_fact_counts_as_exercised_and_missing():
    """Le runner DIT « non exercé » ; un silence ne l'est pas."""
    faits = _sans_execution()
    del faits["C5"]
    jugement = CR.juger(faits, execution=False)
    assert jugement["verdict"] == CR.NON_TERMINE
    assert jugement["criteres"]["C5"]["requis"]


def test_an_unknown_wins_over_a_contradiction():
    faits = _etablis(TOUS, C5=CR.constat(CR.INCONNU, "unknownOid"),
                     C12=CR.constat(CR.CONTREDIT, "ordre hors plan"))
    jugement = CR.juger(faits, execution=True)
    assert jugement["verdict"] == CR.NON_TERMINE
    assert jugement["criteres"]["C13"]["classe"] == CR.INCONNU
    assert {c["critere"] for c in jugement["constats"]} == {"C5", "C12",
                                                           "C13"}


def test_a_contradiction_fails_even_without_execution():
    faits = _etablis(SANS_EXEC, C12=CR.constat(CR.CONTREDIT, "hors plan"))
    assert CR.juger(faits, execution=False)["verdict"] == CR.FAIL


def test_a_contradiction_on_an_optional_criterion_still_fails():
    faits = _etablis(SANS_EXEC, C6=CR.constat(CR.CONTREDIT, "stop rejeté"))
    assert CR.juger(faits, execution=False)["verdict"] == CR.FAIL


def test_a_missing_required_proof_is_not_finished_never_a_failure():
    faits = _etablis([c for c in TOUS if c != "C10"])
    jugement = CR.juger(faits, execution=True)
    assert jugement["verdict"] == CR.NON_TERMINE
    assert jugement["constats"] == [{
        "critere": "C10", "classe": CR.NON_ETABLI,
        "preuve": "aucun constat produit", "exerce": True,
        "libelle": CR.CRITERES["C10"][0], "niveau": "M", "requis": True}]


def test_a_non_exercised_criterion_disqualifies_an_executed_run():
    faits = _etablis(TOUS, C6=_non_exerce("C6"))
    assert CR.juger(faits, execution=True)["verdict"] == CR.NON_TERMINE


@pytest.mark.parametrize("faits,execution,motif", [
    ({"C13": CR.constat(CR.ETABLI, "x")}, True, "seul le juge"),
    ({"C15": CR.constat(CR.ETABLI, "x")}, True, "hors de C1"),
    ({"C1": {"classe": CR.ETABLI, "preuve": "x"}}, True, "mal formé"),
    ({"C1": "établi"}, True, "mal formé"),
    ({"C1": {"classe": "vert", "preuve": "x", "exerce": True}}, True,
     "classe"),
    ({}, "oui", "vrai ou faux"),
    ({}, None, "vrai ou faux"),
    ({}, 1, "vrai ou faux"),
    ({}, 0, "vrai ou faux"),
])
def test_a_malformed_judgment_is_refused(faits, execution, motif):
    with pytest.raises(ExecutionRefusal, match=motif):
        CR.juger(faits, execution=execution)


@pytest.mark.parametrize("classe,preuve,exerce", [
    ("vert", "x", True), (CR.ETABLI, "", True), (CR.ETABLI, None, True),
    (CR.ETABLI, "x", False), (CR.CONTREDIT, "x", False),
    (CR.NON_ETABLI, "x", None), (CR.NON_ETABLI, "x", 0),
])
def test_a_malformed_fact_is_refused(classe, preuve, exerce):
    with pytest.raises(ExecutionRefusal):
        CR.constat(classe, preuve, exerce=exerce)


# --- aucune exécution ne se prouve par vacuité

PLATES = [{"exploitable": True, "position": 0, "fills_oid_inconnu": 0}] * 2


@pytest.mark.parametrize("issues", [
    [],
    [{"issue": "non_envoyée", "oid": None, "fills": None}],
    [{"issue": "closed rejected", "oid": None, "fills": None}],
    [{"issue": "ack", "oid": 7, "fills": 0},
     {"issue": "non_envoyée", "oid": None, "fills": None}],
])
def test_no_execution_is_proven_only_by_the_three_endings(issues):
    assert CR.execution_etablie(issues, PLATES) is False


def test_a_reconciled_fill_is_an_execution():
    issues = [{"issue": "ack", "oid": 7, "fills": 0.0001}]
    assert CR.execution_etablie(issues, [{}]) is True


@pytest.mark.parametrize("issue", [
    {"issue": "undetermined", "oid": None, "fills": None},
    {"issue": "indéterminée", "oid": None, "fills": None},
    {"issue": "closed rejected", "oid": 7, "fills": None},
    {"issue": "non_envoyée", "oid": 7, "fills": None},
    {"issue": "ack", "oid": 7, "fills": None},
    {"issue": "ack", "oid": None, "fills": 0},
    {"issue": "ack", "oid": True, "fills": 0},
    {"issue": "ack", "oid": "7", "fills": 0},
    {"issue": "ack", "oid": 7, "fills": False},
    {"issue": "ack", "oid": 7, "fills": "0"},
    {"issue": "ack", "oid": 7, "fills": -1},
])
def test_an_unproven_ending_is_unknown(issue):
    assert CR.execution_etablie([issue], PLATES) is None


@pytest.mark.parametrize("lectures", [
    PLATES[:1],
    PLATES * 3,
    [PLATES[0], {**PLATES[0], "exploitable": None}],
    [PLATES[0], {**PLATES[0], "position": 0.0001}],
    [PLATES[0], {**PLATES[0], "fills_oid_inconnu": 1}],
    [PLATES[0], {"exploitable": True, "position": 0}],
])
def test_final_readings_that_do_not_prove_flat_are_unknown(lectures):
    issues = [{"issue": "non_envoyée", "oid": None, "fills": None}]
    assert CR.execution_etablie(issues, lectures) is None


# --- le rapport

INTENTIONS = {"proposees": 1, "decidees": 1, "consommees": 1,
              "non_envoyees_prouvees": 0, "rejetees": 0}
COUTS = {"capital_depose": 25, "frais": 0.0095, "funding": None,
         "pnl_net": -0.02, "perte_max": 0.03, "duree_exposition_s": 64,
         "couts_transfert": None}


def _rapport(**change):
    valeurs = dict(run="r1", network="testnet", plan_sha256="a" * 64,
                   journal_sha256="b" * 64,
                   jugement=CR.juger(_etablis(TOUS), execution=True),
                   intentions=dict(INTENTIONS),
                   premier_fill="2026-09-17T10:05:00Z",
                   metrique_7=dict(COUTS))
    valeurs.update(change)
    return CR.rapport(**valeurs)


def test_the_report_carries_everything_and_its_hash(tmp_path):
    document = _rapport()
    assert document["verdict"] == CR.PASS and document["exploratory"] is True
    assert document["metrique_6"] == {"premier_fill": "2026-09-17T10:05:00Z",
                                      "reseau": "testnet"}
    assert document["metrique_7"]["funding"] is None
    assert len(document["criteres"]) == 14
    chemin = tmp_path / "CANARY-REPORT.json"
    assert CR.publier(chemin, document) == document["sha256"]
    relu = json.loads(chemin.read_text(encoding="utf-8"))
    assert relu == document
    corps = {k: v for k, v in relu.items() if k != "sha256"}
    assert CR.empreinte(corps) == relu["sha256"]


def test_a_tampered_report_is_not_published(tmp_path):
    document = {**_rapport(), "verdict": CR.FAIL}
    with pytest.raises(ExecutionRefusal, match="altéré"):
        CR.publier(tmp_path / "r.json", document)
    assert not (tmp_path / "r.json").exists()


@pytest.mark.parametrize("change,motif", [
    ({"premier_fill": None}, "se contredisent"),
    ({"intentions": {**INTENTIONS, "rejetees": -1}}, "entier positif"),
    ({"intentions": {**INTENTIONS, "rejetees": True}}, "entier positif"),
    ({"intentions": {**INTENTIONS, "rejetees": 1.0}}, "entier positif"),
    ({"intentions": {"proposees": 1}}, "champs"),
    ({"metrique_7": {**COUTS, "frais": "0.01"}}, "null si non constaté"),
    ({"metrique_7": {**COUTS, "frais": False}}, "null si non constaté"),
    ({"metrique_7": {**COUTS, "autre": 1}}, "champs"),
    ({"metrique_7": None}, "champs"),
])
def test_a_malformed_report_is_refused(change, motif):
    with pytest.raises(ExecutionRefusal, match=motif):
        _rapport(**change)


def test_a_report_without_execution_has_no_first_fill():
    jugement = CR.juger(_sans_execution(), execution=False)
    document = _rapport(jugement=jugement, premier_fill=None)
    assert document["verdict"] == CR.NON_OUVERT
    assert document["metrique_6"]["premier_fill"] is None
    with pytest.raises(ExecutionRefusal, match="se contredisent"):
        _rapport(jugement=jugement)


# --- la famille « un booléen n'est pas un zéro »

@pytest.mark.parametrize("valeur,attendu", [
    (0, True), (0.0, True), (-0.0, True), (False, False), (None, False),
    ("0", False), (0.001, False), (True, False), (float("nan"), False),
])
def test_only_a_numeric_zero_is_a_zero(valeur, attendu):
    assert CR.zero_reel(valeur) is attendu


@pytest.mark.parametrize("champ", ["position", "fills_oid_inconnu"])
@pytest.mark.parametrize("valeur,attendu", [
    (0, False), (0.0, False), (False, None), ("0", None), (None, None)])
def test_a_final_reading_counts_only_numeric_zeros(champ, valeur, attendu):
    issues = [{"issue": "non_envoyée", "oid": None, "fills": None}]
    for rang in (0, 1):
        lectures = [dict(PLATES[0]), dict(PLATES[1])]
        lectures[rang][champ] = valeur
        assert CR.execution_etablie(issues, lectures) is attendu


@pytest.mark.parametrize("valeur,attendu", [
    (0, False), (0.0, False), (False, None), ("0", None), (-1, None)])
def test_a_reconciled_fill_counts_only_numeric_zeros(valeur, attendu):
    issues = [{"issue": "ack", "oid": 7, "fills": valeur}]
    assert CR.execution_etablie(issues, PLATES) is attendu
