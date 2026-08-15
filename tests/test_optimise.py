"""ÉTAPE 7 — la boucle qui referme le cycle.

Ce qui est asséré ici est ce que le module REFUSE de faire. Un
optimiseur qui trouve toujours quelque chose à changer est un
générateur de dérive, une semaine à la fois — donc le cas par défaut,
et le plus important, est « aucune proposition ».
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "analysis"))

_s = importlib.util.spec_from_file_location(
    "optimise", REPO / "analysis" / "optimise.py")
opt = importlib.util.module_from_spec(_s)
_s.loader.exec_module(opt)
import r_attribution as ra  # noqa: E402


def _cohort(links, levels):
    return {"links": links, "levels": levels}


def _n(n):
    return {"n": n, "mean": 0.0}


def test_nothing_readable_means_no_proposal():
    """LE CAS PAR DÉFAUT, et il doit rester le plus fréquent. Sous le
    plancher d'échantillon, la décomposition rend des chiffres et pas
    des lectures ; proposer ici serait un réglage."""
    result = {"cohorts": {"intraday-2.8": _cohort(
        {"détection": 0.9, "sélection": -0.4},
        {"null": _n(3), "raw": _n(4), "selected": _n(2)})}}
    out = opt.propose(result, "", "2026-08-15")
    assert out["proposal"] is None
    assert "aucun terme lisible" in out["why"]


def test_a_big_but_thin_term_is_not_picked_over_a_readable_one():
    """LISIBLE est la condition, pas GRAND. Retenir le terme le plus
    gros parce qu'il est gros, alors qu'il est sous le plancher, c'est
    choisir le bruit le plus flatteur — du data-mining hebdomadaire."""
    result = {"cohorts": {"c": _cohort(
        {"détection": 0.15, "sélection": 5.0},
        # sélection est ÉNORME mais n'a que 2 résolutions d'un côté
        {"null": _n(20), "raw": _n(20), "selected": _n(2)})}}
    out = opt.propose(result, "", "2026-08-15")
    assert out["term"] == "détection", out
    assert abs(out["value"] - 0.15) < 1e-9


def test_a_second_bump_in_the_same_week_is_refused():
    """Deux bumps la même semaine rendent l'attribution impossible : le
    R de la semaine suivante ne se rattache plus à l'un ni à l'autre.
    Ce n'est pas de la prudence, c'est la condition pour que le
    compteur signifie quelque chose."""
    result = {"cohorts": {"c": _cohort(
        {"détection": 0.9},
        {"null": _n(20), "raw": _n(20)})}}
    changelog = "- 2026-08-13 — intraday-2.8 : trois familles\n"
    out = opt.propose(result, changelog, "2026-08-15")
    assert out["proposal"] is None
    assert out["blocked_by"] == [("2026-08-13", "intraday-2.8 : trois familles")]
    assert "attribution impossible" in out["why"]


def test_a_bump_outside_the_window_does_not_block():
    result = {"cohorts": {"c": _cohort(
        {"détection": 0.9}, {"null": _n(20), "raw": _n(20)})}}
    changelog = "- 2026-08-01 — intraday-2.5 : ancien\n"
    out = opt.propose(result, changelog, "2026-08-15")
    assert out["proposal"] is not None and out["blocked_by"] == []


def test_the_report_never_names_a_threshold_level():
    """Tout réglage qui refuse quelque chose est l'arbitrage de Vincent
    (clause du 2026-08-12). Le module nomme le TERME et le LEVIER ; le
    chiffre se tranche ailleurs."""
    result = {"cohorts": {"c": _cohort(
        {"sélection": -0.5},
        {"raw": _n(20), "selected": _n(20), "null": _n(20)})}}
    text = opt.render(opt.propose(result, "", "2026-08-15"), "2026-08-15")
    assert "arbitrage de Vincent" in text
    assert "choisir un niveau" in text
    # aucune valeur de seuil proposée dans la prose
    assert "SELECT_MIN" not in text


def test_an_empty_week_says_it_is_normal_not_broken():
    """Un module qui rend « rien » sans dire pourquoi se lit comme une
    panne, et ce projet a déjà payé cette confusion deux jours."""
    text = opt.render(opt.propose({"cohorts": {}}, "", "2026-08-15"),
                      "2026-08-15")
    assert "Aucune proposition" in text
    assert "cas NORMAL" in text


def test_the_floor_is_the_chain_s_own():
    """Pas un second plancher écrit ici : celui de la chaîne, importé.
    Deux planchers divergeraient au premier changement."""
    import inspect
    src = inspect.getsource(opt.dominant_term)
    assert "ra.LINK_MIN_N" in src
    assert opt.WINDOW_DAYS == 7
