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


#: Un commit explicite : ces tests portent sur le plan et le rapport, pas
#: sur la lecture de git. Le runner, lui, REFUSE d'en inventer un — c'est
#: `test_a_report_without_a_real_commit_refuses_rather_than_inventing_one`
#: qui le tient.
COMMIT = "0" * 39 + "1"


def _probe(**kw):
    kw.setdefault("candidate", CAND)
    kw.setdefault("network", "testnet")
    kw.setdefault("account", ACCOUNT)
    kw.setdefault("commit", COMMIT)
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
# La publication — cinq champs, et aucune preuve fabriquée
# ============================================================================

def _evidence(probe):
    """Un jeu de preuves COMPLET et cohérent, une par scénario.

    Chacune porte ce que §2ter.5 exige d'elle — pas un « accepté » générique.
    Les tests qui suivent dégradent UN champ à la fois : c'est la seule
    manière de montrer que le validateur regarde vraiment ce champ-là.
    """
    cloid = {step["scenario"]: step["cloid"] for step in probe.plan()}
    oid = {name: 7000 + i for i, name in enumerate(CLASS_C)}
    return {
        "C1a": {"cloid": cloid["C1a"], "ack_oid": oid["C1a"],
                "status_oid": oid["C1a"], "status": "filled"},
        "C1b": {"cloid": cloid["C1b"], "ack_oid": oid["C1b"],
                "status_oid": oid["C1b"], "status": "canceled", "fills": []},
        "C1c": {"cloid": cloid["C1c"], "ack_oid": oid["C1c"],
                "status_oid": oid["C1c"], "status": "canceled",
                "filled_qty": 1.0, "total_qty": 3.0},
        "C1d": {"cloid": cloid["C1d"], "ack": "lost",
                "status_oid": oid["C1d"], "status": "filled", "attempts": 3},
        "C2": {"oids": [oid["C1a"], oid["C1c"]],
               "user_fills": [{"oid": oid["C1a"], "qty": 2.0},
                              {"oid": oid["C1c"], "qty": 1.0}],
               "user_fills_by_time": [{"oid": oid["C1a"], "qty": 2.0},
                                      {"oid": oid["C1c"], "qty": 1.0}],
               "partial": True, "total": True, "reduce_only": True},
        "C3": {"ack_at": 1000.0, "first_seen_at": 1002.5, "latency_s": 2.5},
        "C4a": {"cloid": cloid["C4a"], "ack_oid": oid["C4a"],
                "status_oid": oid["C4a"], "cancel": "success",
                "status": "canceled", "fills": []},
        "C4b": {"cloid": cloid["C4b"], "status_oid": oid["C4b"],
                "cancel_error": "Order was never placed, already canceled, "
                                "or filled.",
                "status": "filled",
                "fills": [{"oid": oid["C4b"], "qty": 1.0}]},
        "C4c": {"cloid": cloid["C4c"], "concurrent": True,
                "status": "filled", "fills": [], "position": 0.0,
                "concluded_before": False, "residual_unknown": []},
        "flat": {"lost_ack": {"block": True, "terminal_oids": [oid["flat"]],
                              "position": 0.0, "open_orders": []},
                 "restart": {"block": True, "terminal_oids": [oid["flat"]],
                             "position": 0.0, "open_orders": []}},
    }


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


def test_one_generic_answer_repeated_never_makes_a_campaign():
    """LE FAUX ORACLE QUE LA REVUE A TROUVÉ, et qu'un test consacrait.

    La même valeur « acceptée » servie aux dix scénarios ne prouve ni les
    fills de C2, ni la latence de C3, ni les annulations de C4, ni les deux
    sous-cas de la mise à plat. Chaque scénario a son schéma, et une preuve
    qui n'est pas la sienne n'en est pas une.
    """
    generic = {"outcome": "accepted", "oid": 1}
    report = _probe().report(measures={s: dict(generic) for s in CLASS_C})
    assert {s["status"] for s in report["scenarios"]} == {R.NOT_MEASURED}
    assert report["complete"] is False
    assert report["passed"] is False


def test_a_full_and_coherent_set_of_evidence_makes_a_campaign():
    """… et à l'inverse, un jeu complet et cohérent passe. Sans ce test, le
    validateur pourrait tout refuser et paraître correct."""
    probe = _probe()
    report = probe.report(measures=_evidence(probe))
    assert {s["status"] for s in report["scenarios"]} == {R.PASSED}
    assert report["complete"] is True and report["passed"] is True


@pytest.mark.parametrize("scenario,field", [
    ("C1a", "status_oid"), ("C1a", "status"),
    ("C1b", "fills"), ("C1b", "status"),
    ("C1c", "filled_qty"), ("C1c", "status"),
    ("C1d", "ack"), ("C1d", "status_oid"), ("C1d", "attempts"),
    ("C2", "user_fills"), ("C2", "user_fills_by_time"), ("C2", "oids"),
    ("C2", "partial"), ("C2", "total"), ("C2", "reduce_only"),
    ("C3", "ack_at"), ("C3", "first_seen_at"), ("C3", "latency_s"),
    ("C4a", "cancel"), ("C4a", "fills"), ("C4a", "status_oid"),
    ("C4a", "ack_oid"),
    ("C4b", "cancel_error"), ("C4b", "fills"), ("C4b", "status"),
    ("C4c", "concurrent"), ("C4c", "residual_unknown"),
    ("C4c", "concluded_before"),
    ("flat", "lost_ack"), ("flat", "restart"),
])
def test_a_missing_field_leaves_its_scenario_unmeasured(scenario, field):
    """UN CHAMP À LA FOIS. Un validateur qui ne regarde pas un champ le
    laisse passer, et personne ne le sait — sauf en le retirant."""
    probe = _probe()
    evidence = _evidence(probe)
    evidence[scenario].pop(field)
    report = probe.report(measures=evidence)
    got = next(s for s in report["scenarios"] if s["scenario"] == scenario)
    assert got["status"] == R.NOT_MEASURED, (scenario, field)
    assert report["passed"] is False


def test_c2_must_reference_the_identities_of_c1a_and_c1c():
    """§2ter.5 — « pour C1a et C1c, chaque fill porte l'`oid` RETROUVÉ ».
    Des fills sous d'autres identités ne mesurent pas ce lien."""
    probe = _probe()
    evidence = _evidence(probe)
    evidence["C2"]["oids"] = [999_001, 999_002]
    report = probe.report(measures=evidence)
    got = next(s for s in report["scenarios"] if s["scenario"] == "C2")
    assert got["status"] == R.NOT_MEASURED


def test_c3_is_a_latency_not_an_identity():
    """§2ter.5 — C3 est un DÉLAI MESURÉ. Un `oid` ne mesure aucune
    latence, et c'est la latence qui décide de l'opérabilité du chemin
    « accusé perdu »."""
    probe = _probe()
    evidence = _evidence(probe)
    evidence["C3"] = {"outcome": "accepted", "oid": 7004}
    report = probe.report(measures=evidence)
    got = next(s for s in report["scenarios"] if s["scenario"] == "C3")
    assert got["status"] == R.NOT_MEASURED


def test_c3_refuses_a_latency_that_contradicts_its_own_timestamps():
    """Une latence qui ne découle pas de ses propres horodatages n'est pas
    une mesure, c'est un nombre."""
    probe = _probe()
    evidence = _evidence(probe)
    evidence["C3"]["latency_s"] = 99.0
    report = probe.report(measures=evidence)
    got = next(s for s in report["scenarios"] if s["scenario"] == "C3")
    assert got["status"] == R.NOT_MEASURED


def test_the_flat_probe_needs_both_of_its_two_cases():
    """§2quater.2.3 *(b)* — accusé perdu provoqué **et** redémarrage avec
    position ouverte. Un seul des deux ne mesure pas l'autre."""
    for missing in ("lost_ack", "restart"):
        probe = _probe()
        evidence = _evidence(probe)
        evidence["flat"].pop(missing)
        report = probe.report(measures=evidence)
        got = next(s for s in report["scenarios"] if s["scenario"] == "flat")
        assert got["status"] == R.NOT_MEASURED, missing


@pytest.mark.parametrize("field,bad", [("block", False), ("position", 1.5),
                                       ("open_orders", [{"oid": 1}]),
                                       ("terminal_oids", [])])
def test_the_flat_probe_refuses_a_case_that_did_not_end_flat(field, bad):
    """Chaque sous-cas exige le blocage, des `oid` terminaux, une position
    nulle et aucun ordre ouvert. Il en manque un, il n'a pas fini plat."""
    probe = _probe()
    evidence = _evidence(probe)
    evidence["flat"]["restart"][field] = bad
    report = probe.report(measures=evidence)
    got = next(s for s in report["scenarios"] if s["scenario"] == "flat")
    assert got["status"] == R.NOT_MEASURED, field


def test_an_evidence_borrowed_from_another_scenario_is_refused():
    """Une preuve d'un AUTRE scénario n'est pas une preuve : les identités
    sont distinctes exprès (§2ter.5)."""
    probe = _probe()
    evidence = _evidence(probe)
    evidence["C1b"] = dict(evidence["C1a"])
    report = probe.report(measures=evidence)
    got = next(s for s in report["scenarios"] if s["scenario"] == "C1b")
    assert got["status"] == R.NOT_MEASURED


def test_the_runner_imposes_the_sequence_it_publishes():
    """§2quater.6 point 4 — afficher une liste ordonnée ne suffit pas. Un
    scénario ne se mesure QUE si tous ceux dont il dépend le sont déjà :
    C2 se lit sur les ordres de C1, et une mesure de C2 sans eux ne se
    rattache à rien."""
    probe = _probe()
    evidence = _evidence(probe)
    alone = {"C2": evidence["C2"], "C3": evidence["C3"]}
    report = probe.report(measures=alone)
    assert {s["status"] for s in report["scenarios"]} == {R.NOT_MEASURED}


def test_a_measure_for_a_scenario_the_spec_does_not_know_is_refused():
    """« Aucune sonde hors classe C. » Un résultat rangé sous un nom qui
    n'est pas dans la table est une sonde que personne n'a autorisée."""
    with pytest.raises(ValueError):
        _probe().report(measures={"C9z": {"outcome": "accepted"}})


def test_c4a_compares_two_independent_facts():
    """LE RACCOURCI QUE LE GATE A TROUVÉ, et il était à moi.

    La branche C4a comparait un `oid` à LUI-MÊME, avec un défaut à `1` :
    le contrôle d'identité devenait une tautologie. Or C4a doit rapprocher
    DEUX FAITS INDÉPENDANTS — l'`oid` que l'accusé a rendu, et celui que
    `orderStatus` rend ENSUITE. C'est ce rapprochement qui établit qu'on
    parle du même ordre après un accusé perdu, et il n'a de valeur que si
    les deux existent séparément.

    Leur divergence interdit donc PASS, tout autant que leur absence.
    """
    probe = _probe()
    evidence = _evidence(probe)
    evidence["C4a"]["status_oid"] = evidence["C4a"]["ack_oid"] + 1
    report = probe.report(measures=evidence)
    got = next(s for s in report["scenarios"] if s["scenario"] == "C4a")
    assert got["status"] == R.NOT_MEASURED


@pytest.mark.parametrize("field", ["ack_oid", "status_oid"])
def test_c4a_refuses_an_identity_that_is_not_one(field):
    """… et une valeur qui n'est pas un `oid` ne rapproche rien non plus."""
    probe = _probe()
    evidence = _evidence(probe)
    evidence["C4a"][field] = "pas un oid"
    report = probe.report(measures=evidence)
    got = next(s for s in report["scenarios"] if s["scenario"] == "C4a")
    assert got["status"] == R.NOT_MEASURED, field


def test_a_report_without_a_real_commit_refuses_rather_than_inventing_one(
        tmp_path):
    """§2ter.5 — le commit est l'un des cinq champs qui rendent une mesure
    revérifiable. Hors d'un dépôt git, rendre « inconnu » en silence
    publierait une traçabilité qui ressemble à une traçabilité."""
    with pytest.raises(Exception) as caught:
        R._head(root=tmp_path)
    assert "commit" in str(caught.value).lower()


@pytest.mark.parametrize("output", ["", "   ", "pas-un-sha", "0" * 39,
                                    "0" * 41, "g" * 40])
def test_a_commit_that_is_not_a_sha_is_refused(monkeypatch, tmp_path, output):
    """Un « commit » qui n'a pas la forme d'un SHA ne rattache une mesure à
    rien. Le lire quand même publierait une traçabilité inutilisable."""
    class Done:
        returncode = 0
        stdout = output
        stderr = ""

    monkeypatch.setattr(R.subprocess, "run", lambda *a, **k: Done())
    with pytest.raises(Exception):
        R._head(root=tmp_path)


def test_the_commit_a_probe_publishes_is_the_one_it_runs_on():
    """Et le chemin nominal : dans un vrai dépôt, le commit publié est celui
    de la tête. C'est ce qui rattache une mesure à un code."""
    repo = Path(__file__).resolve().parents[1]
    if not (repo / ".git").exists():
        pytest.skip("arbre sans .git — la campagne de mutations travaille "
                    "sur une copie hors du dépôt")
    head = R._head(root=repo)
    assert len(head) == 40 and all(c in "0123456789abcdef" for c in head)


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
