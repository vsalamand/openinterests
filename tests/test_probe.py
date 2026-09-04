"""LE RUNNER DE SONDE DE CLASSE C — ce qu'il planifie, ce qu'il publie.

`MACHINE-V2.md` §2ter.5 (classe C) et §2quater.6 point 4, lot **L3**.

CE QUE CE FICHIER PROUVE, ET CE QU'IL NE PEUT PAS PROUVER
----------------------------------------------------------
Il prouve la SÉQUENCE, les IDENTITÉS, la PUBLICATION et le refus de
conclure. Il ne prouve aucune mesure : les faits de classe C sont, par
définition, ceux que la documentation n'établit pas et dont l'exécuteur
dépend. Seul l'exchange peut y répondre, et c'est une exécution externe
soumise séparément.

D'où la propriété centrale de ce fichier : **hors ligne, aucun scénario ne
vaut « pass »**. Un runner qui rendrait un résultat sans réponse d'exchange
fabriquerait la preuve qu'il est censé aller chercher.

ET LES TROIS EMPREINTES GELÉES
-------------------------------
La colonne des garanties de L3 dit « L1 + L2 inchangés (bytes) ». Ce
fichier le contrôle octet pour octet, à chaque exécution de la suite.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import probe as R              # noqa: E402

CAND = "M1-C1-V2"
ACCOUNT = "0x00000000000000000000000000000000000000ff"

#: Les scénarios de classe C, recopiés de §2ter.5, plus la sonde de mise à
#: plat de §2quater.2.3 *(b)*. La table est ici pour être comparée à celle
#: du code : deux copies qui divergent se voient.
CLASS_C = ("C1a", "C1b", "C1c", "C1d", "C2", "C3",
           "C4a", "C4b", "C4c", "flat")

#: Les trois fichiers que L3 ne doit pas toucher d'un octet, et leurs
#: empreintes au merge de L2 (`1cd4c7e`). Les changer est une décision, pas
#: un effet de bord — ce test la rend impossible à prendre sans le vouloir.
FROZEN = {
    "execution.py":
        "15d8cd8c6d6698f8a363e7f6389928faf60740f57627822b0abdb3a09cdb5cd2",
    "hl_transport.py":
        "4b947ed173d6ba32e8b3c07e3d2baa479dde8be8f7ad23f5574431f5024d1b6e",
    "safety.py":
        "5cc5268f011aee59a00c3c3ca056984440d7ff8da3244d757d9e5ff0a4d60b73",
}


def _probe(**kw):
    kw.setdefault("candidate", CAND)
    kw.setdefault("network", "testnet")
    kw.setdefault("account", ACCOUNT)
    return R.Probe(**kw)


# ============================================================================
# La séquence — celle de la spec, et rien d'autre
# ============================================================================

def test_the_plan_covers_every_class_c_scenario_and_nothing_else():
    """§2quater.6 point 4 — « AUCUNE SONDE HORS CLASSE C ». Un scénario de
    plus serait une sonde que personne n'a autorisée ; un scénario de moins
    serait une propriété dont l'exécuteur dépend et qu'on n'aura pas
    mesurée."""
    assert tuple(step["scenario"] for step in _probe().plan()) == CLASS_C


def test_the_order_of_the_scenarios_is_the_one_the_readings_require():
    """C2 se lit sur les ordres de C1, et C4 exige un accusé perdu comme
    C1d. L'ordre n'est pas cosmétique : il est ce qui rend les mesures
    lisibles les unes par les autres."""
    order = [step["scenario"] for step in _probe().plan()]
    assert order.index("C1a") < order.index("C2")
    assert order.index("C1c") < order.index("C2")
    assert order.index("C1d") < order.index("C4a")
    assert order.index("C4c") < order.index("flat")


def test_every_scenario_is_a_distinct_order_with_its_own_identity():
    """§2ter.5 — « Chaque scénario est un ORDRE DISTINCT, avec son propre
    `cloid` ». Deux scénarios sous une même identité seraient
    indiscernables dans les mesures, et le noyau refuserait le second
    envoi (P8)."""
    cloids = [step["cloid"] for step in _probe().plan()]
    assert len(set(cloids)) == len(cloids)
    assert all(isinstance(c, str) and c.startswith("0x") for c in cloids)


def test_the_plan_is_deterministic():
    """Un plan tiré au sort ne se rejoue pas, et une mesure qu'on ne peut
    pas rejouer ne vaut que pour l'exécution qui l'a produite."""
    assert _probe().plan() == _probe().plan()


def test_two_networks_never_share_an_identity():
    """Une mesure de testnet et une mesure de mainnet qui partageraient un
    `cloid` seraient impossibles à distinguer dans le registre."""
    testnet = {s["cloid"] for s in _probe(network="testnet").plan()}
    mainnet = {s["cloid"] for s in _probe(network="mainnet").plan()}
    assert testnet.isdisjoint(mainnet)


# ============================================================================
# La publication — cinq champs, et aucun résultat fabriqué
# ============================================================================

def test_the_report_publishes_the_five_required_fields():
    """§2ter.5 — « mesure publiée obligatoire : commit, run, réseau, compte
    public, date ». Une mesure sans ces cinq champs ne se revérifie pas."""
    report = _probe().report()
    for field in ("commit", "run", "network", "account", "date"):
        assert report[field], field
    assert report["network"] == "testnet"
    assert report["account"] == ACCOUNT


def test_offline_no_scenario_claims_a_result():
    """LA PROPRIÉTÉ CENTRALE. Hors ligne, l'exchange n'a rien dit : chaque
    scénario vaut « non mesuré ». Un runner qui rendrait « pass » sans
    réponse fabriquerait la preuve qu'il est censé aller chercher."""
    report = _probe().report()
    assert {s["status"] for s in report["scenarios"]} == {R.NOT_MEASURED}
    assert report["complete"] is False
    assert report["passed"] is False


@pytest.mark.parametrize("answer", [None, {}, {"outcome": "unknown"},
                                    {"outcome": "rejected"}, "ok", []])
def test_a_scenario_without_a_usable_answer_is_never_a_pass(answer):
    """Une réponse qu'on ne sait pas lire ne mesure rien. La ranger dans
    « pass » serait un vert par absence, sur la sonde même qui existe
    parce qu'on ne sait pas."""
    report = _probe().report(measures={"C1a": answer})
    got = next(s for s in report["scenarios"] if s["scenario"] == "C1a")
    assert got["status"] != R.PASSED, answer
    assert report["passed"] is False, answer


def test_a_measure_is_carried_through_with_the_evidence_it_came_with():
    """Une mesure retenue porte ce que l'exchange a dit. Un « pass » sans
    la réponse qui le fonde n'est pas revérifiable."""
    measure = {"outcome": "accepted", "oid": 4242, "status": "filled"}
    report = _probe().report(measures={"C1a": measure})
    got = next(s for s in report["scenarios"] if s["scenario"] == "C1a")
    assert got["status"] == R.PASSED
    assert got["evidence"] == measure
    assert report["complete"] is False, (
        "un seul scénario mesuré ne fait pas une campagne complète")


def test_a_report_is_complete_only_when_every_scenario_is_measured():
    """La porte pré-live exige les mesures de classe C **publiées**. Une
    campagne partielle n'ouvre rien."""
    measure = {"outcome": "accepted", "oid": 1, "status": "filled"}
    report = _probe().report(measures={s: dict(measure) for s in CLASS_C})
    assert report["complete"] is True
    assert report["passed"] is True


def test_a_measure_for_a_scenario_the_spec_does_not_know_is_refused():
    """« Aucune sonde hors classe C. » Un résultat rangé sous un nom qui
    n'est pas dans la table est une sonde que personne n'a autorisée."""
    with pytest.raises(ValueError):
        _probe().report(measures={"C9z": {"outcome": "accepted"}})


def test_the_probe_reaches_no_exchange_while_planning_or_reporting():
    """Le runner ne parle à personne hors ligne. C'est ce qui permet de le
    prouver sans clé, sans réseau et sans argent."""
    probe = _probe()
    probe.plan()
    probe.report()
    assert not hasattr(probe, "transport"), (
        "le runner porte un transport : il pourrait appeler l'exchange")


# ============================================================================
# Les trois empreintes gelées de L1 et L2
# ============================================================================

@pytest.mark.parametrize("name", sorted(FROZEN))
def test_the_frozen_core_of_l1_and_l2_is_untouched_byte_for_byte(name):
    """« L1 + L2 inchangés (bytes) » (§2quater.6, ligne L3).

    L3 se pose AU-DESSUS du noyau prouvé : il n'en modifie rien. Le
    contrôle est une empreinte, pas une intention — une modification
    involontaire d'un de ces trois fichiers fait tomber la suite avant
    d'atteindre la revue.
    """
    path = (Path(__file__).resolve().parents[1]
            / "src/openinterests/research/machine" / name)
    got = hashlib.sha256(path.read_bytes()).hexdigest()
    assert got == FROZEN[name], (
        f"{name} a changé sous L3 ({got} != {FROZEN[name]}) — L1 et L2 sont "
        "gelés octet pour octet ; si le changement est voulu, c'est une "
        "décision à porter, pas un effet de bord")
