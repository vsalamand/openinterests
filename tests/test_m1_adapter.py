"""LE DRIVER S2 DE M1 — ce qu'il refuse, et la parité qui l'autorise.

Track A du mandat d'exécution 2026-09-02 : ré-instancier la Stratégie
Positionnement sous Machine V2 selon §5bis, ce qui impose un crash-test S2
sur les fenêtres brûlées par l'exploration LEGACY, et rien d'autre.

DEUX FAMILLES DE TESTS, ET ELLES NE SE REMPLACENT PAS
-----------------------------------------------------
1. **Les refus** — rapides, sans données. Chacun ferme un chemin par
   lequel le crash-test lirait autre chose que ce qu'il déclare : une
   fenêtre hors de l'exploration legacy, le forward scellé du legacy,
   Holdout-2, un paramètre déclaré non perturbable, une arme inconnue, un
   placebo qui ne perturbe rien.

2. **La parité** — lente (~35 s), sur l'archive réelle. Elle est la
   LICENCE du module : le candidat est importé (invariant 2, une seule
   implémentation), mais les deux TÉMOINS n'ont jamais existé en code —
   seuls leurs résultats ont survécu. Un témoin reconstruit depuis sa
   description en prose et jamais vérifié est un témoin sur lequel K-S2b
   trancherait sans que personne sache ce qu'il mesure.

Ce que la parité prouve exactement, et pas plus : que la ré-expression
mesure la même chose que l'exploration gelée. Elle ne dit RIEN sur la
qualité du candidat — l'exploration a été ajustée sur ces fenêtres, et
§S2.1 est explicite : survivre n'y prouve rien, mourir informe.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.exp1 import m1candidate as M1C     # noqa: E402
from openinterests.research.machine import m1_adapter as A     # noqa: E402
from openinterests.research.machine import stress              # noqa: E402


def _v(**kw):
    kw.setdefault("name", "t")
    return stress.Variant(**kw)


# --------------------------------------------------- l'allowlist de fenêtre

def test_the_default_window_is_the_legacy_exploration_window():
    """§5bis.7 : « le crash-test S2 ne lit que les fenêtres brûlées par
    l'exploration legacy »."""
    assert A.WINDOW == (1730160000, 1780272000)
    assert A.M1Measure()._window(_v()) == A.WINDOW


def test_the_legacy_sealed_forward_is_REFUSED():
    """LE REFUS CENTRAL DE §5bis.7 : la fenêtre [T0 legacy, T0 nouveau) est
    déclarée INTERDITE au candidat migré — c'est le forward scellé du
    legacy, et y lire un outcome serait un regard volé.

    Testé sur une fenêtre POSTÉRIEURE à Holdout-2, sinon le garde
    Holdout-2 répond le premier : les deux scellés se recouvrent
    aujourd'hui (Holdout-2 finit APRÈS le T0 du legacy), et une fenêtre
    qui déborde sur le forward legacy traverse presque toujours Holdout-2
    d'abord. Deux gardes plutôt qu'un, exprès."""
    with pytest.raises(A.AdapterRefusal, match="regard volé"):
        A.M1Measure()._window(
            _v(window=(A.HOLDOUT2[1], A.HOLDOUT2[1] + A.DAY)))


def test_a_window_that_crosses_holdout2_hits_the_holdout_guard_first():
    """L'ordre des gardes est un fait, pas un hasard : le plus grave
    répond le premier. Toute fenêtre débordant du forward legacy traverse
    Holdout-2, et c'est le scellé machine-wide qu'on doit lire dans le
    message."""
    with pytest.raises(A.AdapterRefusal, match="HOLDOUT-2"):
        A.M1Measure()._window(_v(window=(A.WINDOW[0], A.T0_LEGACY + 1)))


def test_holdout2_is_refused_by_name_even_though_it_is_unreachable():
    """Holdout-2 commence exactement où la fenêtre d'exploration finit :
    l'allowlist l'exclut déjà. Le refus nommé reste — un garde
    inatteignable aujourd'hui est celui qui tient encore après le prochain
    changement de bornes."""
    with pytest.raises(A.AdapterRefusal, match="HOLDOUT-2"):
        A.M1Measure()._window(_v(window=(A.HOLDOUT2[0], A.HOLDOUT2[1])))


def test_a_window_outside_the_exploration_is_refused():
    with pytest.raises(A.AdapterRefusal, match="exploration legacy"):
        A.M1Measure()._window(_v(window=(A.WINDOW[0] - 10 * A.DAY,
                                         A.WINDOW[1])))


def test_a_subperiod_INSIDE_the_exploration_is_allowed():
    """Les sous-périodes diagnostiques sont des sous-intervalles, jamais
    une extension."""
    mid = A.WINDOW[0] + (A.WINDOW[1] - A.WINDOW[0]) // 2
    assert A.M1Measure()._window(_v(window=(A.WINDOW[0], mid))) == (
        A.WINDOW[0], mid)


def test_a_malformed_window_is_refused():
    for bad in ((1, 2, 3), (5, 5), ("a", "b"), (A.WINDOW[1], A.WINDOW[0])):
        with pytest.raises(A.AdapterRefusal):
            A.M1Measure()._window(_v(window=bad))


# ------------------------------------------------ les paramètres perturbables

def test_the_two_non_perturbable_thresholds_are_refused_BY_NAME():
    """Elles sont déclarées au T0, avec leur raison — structurelle, et
    vérifiable sans voir un seul résultat. Les refuser ici empêche de les
    atteindre en contournant `FROZEN_PARAMS`."""
    for key in A.NON_PERTURBABLE:
        with pytest.raises(A.AdapterRefusal, match="NON PERTURBABLE"):
            with A._overridden({key: 1.0}):
                pass


def test_an_unknown_parameter_RAISES_instead_of_being_ignored():
    """Une perturbation qui ne s'applique pas n'est jamais ignorée en
    silence : K-S2e rapporterait un plateau qu'il n'a jamais mesuré."""
    with pytest.raises(A.AdapterRefusal, match="inconnu"):
        with A._overridden({"HOLD_BARZ": 3}):
            pass


def test_the_frozen_constants_are_restored_even_when_the_body_raises():
    """Les constantes gelées sont les VRAIES : les muter et ne pas les
    rendre laisserait le shadow et tout regard futur lire un candidat
    différent sous le même nom (invariant 2)."""
    before = M1C.HOLD_BARS
    with pytest.raises(RuntimeError):
        with A._overridden({"HOLD_BARS": 3}):
            assert M1C.HOLD_BARS == 3
            raise RuntimeError("boom")
    assert M1C.HOLD_BARS == before


def test_every_perturbable_threshold_has_a_non_empty_neighbourhood():
    """K-S2e refuse un voisinage vide plutôt que de rapporter « pas
    fragile » sans avoir mesuré. Vérifié AVANT le gel : découvrir au run
    qu'un seuil ne se perturbe pas obligerait à toucher aux seuils après
    avoir vu des résultats."""
    for key, value in A.FROZEN_PARAMS.items():
        grid = stress.neighborhood(value, 0.20, 4)
        assert grid, f"{key} : voisinage vide"


def test_the_excluded_thresholds_are_exactly_those_that_cannot_be_measured():
    """Les deux exclusions ne sont pas un choix de confort : l'une
    s'effondre sur sa valeur gelée, l'autre rend la règle indéfinie. Si
    l'une devenait mesurable, l'exclusion deviendrait une faveur."""
    assert set(A.NON_PERTURBABLE) == {"A_FUND_MAX", "B_FUND_PCTILE"}
    # A_FUND_MAX = 0 : le voisinage multiplicatif s'effondre.
    assert stress.neighborhood(M1C.A_FUND_MAX, 0.20, 4) == []
    # B_FUND_PCTILE : +20 % sort de [0, 1], donc du domaine de la règle.
    assert max(stress.neighborhood(M1C.B_FUND_PCTILE, 0.20, 4)) > 1.0


def test_B_OI_FRAC_stays_perturbable_even_though_its_upside_is_dead():
    """+20 % de 0,999 vaut 1,1988 : l'OI ne peut pas dépasser 120 % de son
    propre maximum. Ce point est une VRAIE mesure — un seuil sans plateau
    vers le haut — et il reste dans la grille : l'exclure parce qu'on
    l'attend mort serait régler la batterie pour y survivre (§6.3)."""
    assert "B_OI_FRAC" in A.FROZEN_PARAMS
    assert max(stress.neighborhood(M1C.B_OI_FRAC, 0.20, 4)) > 1.0


# --------------------------------------------------------------- les armes

def test_an_unknown_arm_raises():
    with pytest.raises(A.AdapterRefusal, match="arme inconnue"):
        A.M1Measure()._arm("wishful", A.WINDOW, 25, set(), 18, _v())


def test_a_placebo_variant_without_the_placebo_arm_is_refused():
    """La rotation ne s'applique qu'à l'arme placebo : l'arme candidate
    d'une variante placebo reste non perturbée, c'est ce que K-S2c
    compare. Demander placebo=True sans l'arme ne perturberait rien, et
    rendre la baseline sous ce nom ressemblerait à un placebo mesuré."""
    with pytest.raises(A.AdapterRefusal, match="perturberait rien"):
        A.M1Measure()(_v(placebo=True, arms=(stress.CANDIDATE,)))


def test_the_placebo_arm_without_the_placebo_flag_is_refused():
    """Le refus symétrique, sans lequel l'arme placebo rendrait le
    candidat non perturbé sous le nom du placebo."""
    with pytest.raises(A.AdapterRefusal, match="placebo"):
        A.M1Measure()._arm(stress.PLACEBO, A.WINDOW, 25, set(), 18, _v())


def test_a_cross_venue_request_is_refused_rather_than_silently_ignored():
    """L'exploration M1 est Binance seule pour l'OI et les klines, HL pour
    le funding : aucun transfert n'est mesurable. Une option qui ne fait
    rien est un mensonge d'API."""
    with pytest.raises(A.AdapterRefusal, match="inter-venue"):
        A.M1Measure()(_v(venue="binance"))


# --------------------------------------------------------------- le placebo

def test_the_placebo_rotates_ONLY_the_mechanism_features():
    """§S2.6 : « features du MÉCANISME permutées/décalées ». Le mécanisme
    de M1 est la pression de positionnement — OI et funding. Le prix est
    le substrat sur lequel le déclencheur est dessiné : le tourner aussi
    testerait un autre candidat."""
    rows = [{"t": i, "o": i, "h": i, "l": i, "c": i, "oi": i * 10,
             "fund": i * 0.001} for i in range(400)]
    rot = A._rotate(rows, ("oi", "fund"))
    assert [r["t"] for r in rot] == [r["t"] for r in rows]
    assert [r["c"] for r in rot] == [r["c"] for r in rows]
    assert rot[200]["oi"] == rows[20]["oi"]
    assert rot[200]["fund"] == rows[20]["fund"]


def test_the_placebo_rotation_is_CIRCULAR_and_loses_no_bar():
    """Circulaire, pas décalée : un simple lag jette la tête de la série et
    la raccourcit, ce qui change la population en plus de l'alignement.
    Limite déclarée, inhérente : les 180 premières barres du placebo
    portent de l'information de la fin de fenêtre. Le placebo n'est jamais
    une arme de promotion — il n'a qu'à être dominé."""
    rows = [{"t": i, "oi": i} for i in range(400)]
    rot = A._rotate(rows, ("oi",))
    assert len(rot) == len(rows)
    assert sorted(r["oi"] for r in rot) == sorted(r["oi"] for r in rows)
    assert rot[0]["oi"] == rows[(0 - A.PLACEBO_ROTATION_BARS) % 400]["oi"]


# ---------------------------------------------------------------- le jumeau

def test_the_twin_reads_no_mechanism_feature_at_all():
    """« même déclencheur SANS features OI/funding » : si le jumeau lisait
    encore l'OI, il ne serait plus le témoin qui isole l'apport du
    mécanisme, et K-S2b comparerait le candidat à une version de
    lui-même."""
    bars = [{"t": i, "o": 100.0, "h": 100.0, "l": 100.0, "c": 100.0}
            for i in range(60)]
    bars[-1]["c"] = 80.0                       # -20 % sous le max 42 barres
    assert A.twin_signal(bars, len(bars) - 1) == 1   # aucun 'oi'/'fund' lu


def test_the_twin_fires_short_on_a_price_rally_alone():
    bars = [{"t": i, "o": 100.0, "h": 100.0, "l": 100.0, "c": 100.0}
            for i in range(60)]
    bars[-1]["c"] = 130.0
    assert A.twin_signal(bars, len(bars) - 1) == -1


def test_the_twin_evaluates_A_before_B_like_the_frozen_book():
    """Le livre gelé évalue la branche A avant la B ; le jumeau doit avoir
    le même ordre, sinon il n'est pas le jumeau de ce livre-là."""
    bars = [{"t": i, "o": 100.0, "h": 200.0, "l": 50.0, "c": 100.0}
            for i in range(60)]
    # Simultanément -50 % sous le max ET +100 % au-dessus du min.
    assert A.twin_signal(bars, len(bars) - 1) == 1


# ------------------------------------------------------ la déclaration de gel

def test_the_placebo_is_declared_and_non_empty():
    """§S2.6 K-S2c : le placebo est DÉFINI AU GEL. Le choisir une fois les
    chiffres du candidat connus est la route d'overfit que S2 existe pour
    fermer, et `run_battery` refuse un placebo vide."""
    assert A.PLACEBO_SPEC and "CIRCULAIREMENT" in A.PLACEBO_SPEC


def test_the_candidate_declaration_carries_both_witnesses():
    c = A.candidate_for("M1-C1-V2", "0" * 16)
    assert c.witnesses == (stress.TWIN, stress.T_BH)
    assert c.frozen_params == A.FROZEN_PARAMS
    assert c.cross_venues == ()


def test_the_bundle_hash_is_supplied_not_invented():
    """Le hash du bundle appartient au GEL, pas à ce module : un module qui
    inventerait le sien laisserait la batterie tourner contre un candidat
    que personne n'a gelé (§1.1)."""
    import inspect
    assert list(inspect.signature(A.candidate_for).parameters) == [
        "name", "sha_bundle"]


# ----------------------------------------------------- la parité (lente)

#: L'ARCHIVE D'EXPLORATION N'EST PAS DANS LE DÉPÔT (`data/binance/`,
#: 140 Mo, gitignorée). Les deux tests ci-dessous ne peuvent donc tourner
#: que là où elle existe — la machine du chercheur, le VPS.
#:
#: Ils échouaient en intégration continue, et pas franchement : l'archive
#: absente rendait ZÉRO trade, et la parité comparait du vide à des
#: nombres publiés. Un contrôle qui produit « faux » là où il ne peut rien
#: mesurer est pire qu'un contrôle absent — il apprend à ignorer sa propre
#: couleur.
#:
#: D'où le saut EXPLICITE, avec sa raison. Et d'où, surtout,
#: `tests/test_data_quality_fixtures.py` : des fixtures synthétiques qui
#: prouvent les mêmes règles de qualité de donnée SANS archive, donc
#: partout et tout le temps. C'est là que vit la garantie portable ; ici
#: vit la parité contre le run historique, là où le run historique est
#: lisible.
_ARCHIVE = (Path(__file__).resolve().parents[1] / "data" / "binance")
_NO_ARCHIVE = not (_ARCHIVE / "klines_1h").exists()
_WHY = ("archive d'exploration absente (`data/binance/`, hors dépôt) — la "
        "parité contre le run historique ne peut se mesurer que là où ce "
        "run est rejouable ; les règles de qualité de donnée sont prouvées "
        "sans archive dans tests/test_data_quality_fixtures.py")


@pytest.fixture(scope="module")
def parity_run():
    """UNE SEULE mesure de parite pour les deux tests lents.

    Chacun rappelait `verify_parity()`, soit deux passages complets du
    moteur sur l'archive reelle (~35 s chacun) pour la meme mesure. La
    suite vivait deja a sept secondes de son plafond CI : payer deux fois
    la meme chose etait la difference entre un plafond franchi et pas.
    """
    if _NO_ARCHIVE:
        pytest.skip(_WHY)
    m = A.M1Measure()
    return m, A.verify_parity(m)


@pytest.mark.slow
def test_the_reexpression_reproduces_the_frozen_exploration_numbers(
        parity_run):
    """LA LICENCE DU MODULE. Le candidat est importé (invariant 2), mais
    les deux témoins n'ont jamais existé en code — seuls leurs résultats
    ont survécu, dans la prereg `experiment-3-candidate-M1C1` :
    Calmar_robuste 0,831 / −0,023 / −0,008.

    Un écart ARRÊTE le run. Il ne se rattrape pas en essayant des lectures
    jusqu'à ce que le chiffre tombe : ce serait ajuster le témoin à la
    réponse qu'il est censé fournir indépendamment.
    """
    _m, rep = parity_run
    assert rep["parity_ok"], rep["arms"]
    # 394 entrées : le même nombre que le run gelé (`BRIQUES.md`, parité
    # vérifiée). Une confirmation indépendante du Calmar.
    assert rep["arms"][stress.CANDIDATE]["n_trades"] == 394


@pytest.mark.slow
def test_the_resolvers_never_index_past_the_burnt_windows(parity_run):
    """La preuve d'accès est le TIMESTAMP RÉELLEMENT INDEXÉ, jamais la
    fenêtre demandée : une preuve dérivée de la déclaration qu'elle
    prétend prouver n'est pas une preuve."""
    m, _rep = parity_run
    b = m.verify_bounds()
    assert b["stayed_inside_burnt_windows"] is True
    assert b["access_max_ts"] < A.WINDOW[1]
    assert b["access_max_ts"] < A.HOLDOUT2[0]
    assert b["access_max_ts"] < A.T0_LEGACY
