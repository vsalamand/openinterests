"""COMPARER DEUX CAMPAGNES — et nommer chaque différence.

Brief `docs/history/tranches/2026-09-14-artefacts-fiables-comparaison.md`.

Aucun double de suite : les scènes se jouent sur des rapports ÉCRITS À LA
MAIN. C'est plus strict qu'une campagne — on y pose exactement la
différence qu'on veut voir nommée, et rien d'autre ne peut la produire.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import compare_campagnes as C                                # noqa: E402
import mutate_execution as M                                 # noqa: E402


def _resultat(**change) -> dict:
    base = {"property": "L4", "file": "l4/decision.py",
            "mutation": "un champ obligatoire cesse de l'être",
            "detected": True, "tests_that_fell": ["tests/t.py::x"],
            "result": "1 failed, 909 passed in 11.57s", "secondes": 11.6}
    return {**base, **change}


def _rapport(resultats=None, **change) -> dict:
    base = {"generated": "2026-09-14T00:00:00Z",
            "clean_run": "910 passed, 20 deselected in 11.82s",
            "mode": "séquentiel", "echantillon": None,
            "environnement": {"python": "3.12.14", "pytest": "9.1.1"},
            "mutations": 1, "survivors": 0, "secondes": 11.6,
            "results": resultats if resultats is not None else [_resultat()]}
    return {**base, **change}


def _ecrire(chemin: Path, rapport: dict) -> Path:
    chemin.write_text(json.dumps(rapport, ensure_ascii=False), encoding="utf-8")
    return chemin


# ============================================================================
# LA NORMALISATION — ELLE VIT DANS LE HARNAIS, ELLE EST IMPORTÉE ICI
# ============================================================================

def test_the_normalisation_is_the_one_the_harness_uses():
    """UNE SEULE DÉFINITION. L'écrire une seconde fois ici prouverait la
    normalisation de ce test, pas celle du harnais qui produit les
    rapports."""
    assert C.normaliser is M.normaliser


def test_normalising_removes_every_varying_field():
    """MESURÉ LE 2026-09-14 : trois suites rigoureusement identiques
    rendent `…in 16.84s`, `…in 16.84s`, `…in 16.78s`. Sans ce retrait, deux
    campagnes qui ont mesuré la même chose divergent."""
    normalise = M.normaliser(_rapport())
    assert "generated" not in normalise
    assert "secondes" not in normalise
    assert "secondes" not in normalise["results"][0]
    assert normalise["results"][0]["result"] == "1 failed, 909 passed"
    assert normalise["clean_run"] == "910 passed, 20 deselected"


def test_normalising_keeps_every_deciding_field():
    """… ET RIEN DE PLUS. Une normalisation trop large effacerait la
    différence qu'on cherche."""
    normalise = M.normaliser(_rapport())
    garde = normalise["results"][0]
    for champ in ("property", "file", "mutation", "detected",
                  "tests_that_fell"):
        assert champ in garde, champ
    for champ in ("mutations", "survivors", "mode", "echantillon",
                  "environnement", "clean_run"):
        assert champ in normalise, champ


def test_normalising_a_report_without_results_refuses():
    assert pytest.raises(ValueError, M.normaliser, {"mutations": 3})
    assert pytest.raises(ValueError, M.normaliser, "pas un rapport")


# ============================================================================
# DEUX CAMPAGNES IDENTIQUES
# ============================================================================

def test_two_identical_campaigns_compare_equal():
    """LE CONTRÔLE. Sans lui, un comparateur qui trouverait TOUJOURS une
    différence passerait toutes les scènes suivantes."""
    assert C.differences(M.normaliser(_rapport()),
                         M.normaliser(_rapport())) == []


def test_only_the_durations_differ_and_they_are_ignored():
    """Le cas réel : mêmes mesures, durées différentes."""
    a = _rapport(secondes=11.6)
    b = _rapport([_resultat(secondes=16.78,
                            result="1 failed, 909 passed in 16.78s")],
                 secondes=16.8, generated="2026-09-14T09:00:00Z")
    assert C.differences(M.normaliser(a), M.normaliser(b)) == []


# ============================================================================
# CHAQUE CLASSE DE DIFFÉRENCE EST NOMMÉE
# ============================================================================

@pytest.mark.parametrize("candidat,attendu", [
    (_rapport([_resultat(detected=False)], survivors=1), "détection"),
    (_rapport([_resultat(tests_that_fell=["tests/t.py::autre"])]),
     "tests tombés"),
    (_rapport(mutations=2), "compte `mutations`"),
    (_rapport(clean_run="908 passed, 20 deselected in 11.8s"), "socle"),
    (_rapport([_resultat(mutation="une AUTRE mutation")]), "ordre/contenu"),
], ids=["detection", "tests-tombes", "compte", "socle", "catalogue"])
def test_every_class_of_difference_is_named(candidat, attendu):
    """NOMMÉE, pas comptée. « Il y a une différence » fait chercher ;
    « détection : (L4, l4/decision.py, …) » fait corriger."""
    ecarts = C.differences(M.normaliser(_rapport()), M.normaliser(candidat))
    assert ecarts, "aucune différence trouvée alors qu'il y en a une"
    assert any(attendu in e for e in ecarts), (attendu, ecarts)


def test_all_the_differences_are_reported_not_just_the_first():
    """Corriger une différence ne doit pas obliger à relancer pour
    découvrir la suivante — la même règle que `manquants()`."""
    candidat = _rapport([_resultat(detected=False,
                                   tests_that_fell=[])], mutations=9)
    ecarts = C.differences(M.normaliser(_rapport()), M.normaliser(candidat))
    assert len(ecarts) >= 3, ecarts


def test_the_catalogue_order_is_compared_before_anything_else():
    """Deux campagnes qui ne mesurent pas les mêmes mutations dans le même
    ordre ne sont pas comparables ligne à ligne : tout ce qui suivrait
    serait du bruit produit par le décalage."""
    un = _resultat(mutation="premiere")
    deux = _resultat(mutation="seconde")
    ecarts = C.differences(M.normaliser(_rapport([un, deux], mutations=2)),
                           M.normaliser(_rapport([deux, un], mutations=2)))
    assert any("ordre du catalogue" in e for e in ecarts), ecarts


# ============================================================================
# CE QU'ON NE SAIT PAS LIRE N'EST PAS UNE ÉGALITÉ
# ============================================================================

@pytest.mark.parametrize("contenu", ["", "{", "[]", '{"mutations": 3}'],
                         ids=["vide", "tronque", "liste", "sans-results"])
def test_an_unreadable_report_refuses_to_conclude(tmp_path, contenu):
    """SORTIE 2, JAMAIS 0. « Je n'ai pas pu lire » n'est pas « il n'y a pas
    de différence » — c'est la même règle que le verdict illisible du
    harnais, qui refuse de conclure au lieu de déclarer « survécue »."""
    chemin = tmp_path / "casse.json"
    chemin.write_text(contenu, encoding="utf-8")
    with pytest.raises(SystemExit) as sortie:
        C._lire(chemin)
    assert "ILLISIBLE" in str(sortie.value)


def test_a_missing_report_refuses_to_conclude(tmp_path):
    with pytest.raises(SystemExit, match="ILLISIBLE"):
        C._lire(tmp_path / "jamais-ecrit.json")


# ============================================================================
# L'ENVIRONNEMENT — SIGNALÉ, JAMAIS CONCLU
# ============================================================================

def test_a_report_without_environment_is_said_not_completed():
    """LA RÉFÉRENCE HISTORIQUE EST DANS CE CAS. On ne lui invente pas une
    provenance : on dit que la continuité ne peut pas être établie sur cet
    axe, et on laisse la conclusion à qui lit."""
    sans = _rapport()
    del sans["environnement"]
    dit = C.ecarts_d_environnement(M.normaliser(_rapport()),
                                   M.normaliser(sans))
    assert len(dit) == 1
    assert "NON ENREGISTRÉ" in dit[0] and "candidat" in dit[0]


def test_environment_differences_are_named_field_by_field():
    autre = _rapport(environnement={"python": "3.11.9", "pytest": "9.1.1"})
    dit = C.ecarts_d_environnement(M.normaliser(_rapport()),
                                   M.normaliser(autre))
    assert len(dit) == 1 and "python" in dit[0]


def test_an_environment_difference_is_not_a_campaign_difference():
    """Signalé À PART : des comptes identiques peuvent venir
    d'environnements différents, et l'inverse est vrai aussi. Mélanger les
    deux ferait conclure là où il faut lire."""
    autre = _rapport(environnement={"python": "3.11.9", "pytest": "9.1.1"})
    assert C.differences(M.normaliser(_rapport()),
                         M.normaliser(autre)) == []
    assert C.ecarts_d_environnement(M.normaliser(_rapport()),
                                    M.normaliser(autre)) != []


# ============================================================================
# LES TROIS SORTIES
# ============================================================================

@pytest.mark.parametrize("candidat,code", [
    (_rapport(), 0),
    (_rapport([_resultat(detected=False)], survivors=1), 1),
], ids=["identiques", "differentes"])
def test_the_exit_code_says_which_of_the_three(tmp_path, monkeypatch,
                                               candidat, code):
    a = _ecrire(tmp_path / "a.json", _rapport())
    b = _ecrire(tmp_path / "b.json", candidat)
    monkeypatch.setattr(sys, "argv", ["compare", str(a), str(b)])
    assert C.main() == code
