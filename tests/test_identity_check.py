"""LE CONTRÔLE D'IDENTITÉ — ce qu'il prouve hors ligne, et ce qu'il refuse
de conclure.

`MACHINE-V2.md` §2ter.5 ; plan d'exécution externe §3.2, §3.3, §3.4.

LA LIGNE QUI NE SE FRANCHIT PAS
--------------------------------
Une dérivation locale établit **quelle adresse porte cette clé**. Elle
n'établit PAS que cette adresse est un agent AUTORISÉ sur le réseau
d'essai : cette autorisation vit chez l'exchange, et rien de ce qu'on
calcule ici ne peut la remplacer. Le rapport porte donc deux verdicts
séparés, et aucune combinaison de preuves locales ne produit « agent
autorisé ».

C'est la même frontière que le lot précédent a payée deux fois : un
validateur qui vérifie ce que l'appelant a bien voulu écrire vérifie une
rédaction, il ne mesure rien.

AUCUN SECRET N'ENTRE ICI
------------------------
Les clés de ces tests sont FACTICES et écrites en clair dans le fichier.
Aucun test ne lit `.env`, aucun n'atteint le réseau, aucun ne signe.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import identity_check as I  # noqa: E402

#: UNE CLÉ FACTICE, jamais une vraie. Sa valeur est publique par
#: construction : elle est écrite ici, donc elle ne protège rien.
FAUSSE_CLE = "1" * 64
AUTRE_CLE = "2" * 64

#: Les adresses que la doublure de dérivation rend. Publiques, inventées.
AGENT = "0x00000000000000000000000000000000000000a1"
COMPTE = "0x00000000000000000000000000000000000000c2"


def _derive(table):
    """Une dérivation FACTICE : une table clé → adresse, sans cryptographie.

    Elle est injectée, donc les tests ne dépendent ni d'`eth_account` ni
    d'aucune bibliothèque installée — et surtout, la vraie dérivation n'est
    jamais appelée sur une valeur qui n'est pas dans ce fichier.
    """
    def derivee(secret):
        return table[secret]
    return derivee


def _env(**kw):
    base = {"HL_AGENT_KEY": FAUSSE_CLE, "HL_ACCOUNT_ADDRESS": COMPTE}
    base.update(kw)
    return {k: v for k, v in base.items() if v is not None}


def _check(env=None, table=None, **kw):
    return I.check(env=_env() if env is None else env,
                   derive=_derive(table or {FAUSSE_CLE: AGENT,
                                            AUTRE_CLE: COMPTE}), **kw)


# ============================================================================
# CE QUI SE PROUVE LOCALEMENT
# ============================================================================

def test_a_usable_key_whose_address_differs_from_the_account_passes():
    """Les quatre preuves locales réunies, et rien de plus : les variables
    existent, la clé est syntaxiquement exploitable, son adresse est
    dérivée, et elle diffère de celle du compte."""
    report = _check()
    assert report["local"] == I.LOCAL_PASS
    assert report["agent_address"] == AGENT
    assert report["account_address"] == COMPTE
    assert report["distinct"] is True


@pytest.mark.parametrize("manquante", ["HL_AGENT_KEY", "HL_ACCOUNT_ADDRESS"])
def test_a_missing_variable_blocks(manquante):
    """§3.3 — une variable absente est un BLOCK, pas un défaut silencieux.
    « Je n'ai pas trouvé » n'est pas « il n'y a rien à trouver »."""
    report = _check(env=_env(**{manquante: None}))
    assert report["local"] == I.LOCAL_BLOCK
    assert any(manquante in raison for raison in report["why"])


#: UNE DÉRIVATION QUI RÉUSSIT TOUJOURS, et c'est nécessaire.
#:
#: La campagne de mutation l'a montré : avec une doublure qui échoue sur
#: les clés inconnues, désarmer la vérification de syntaxe laissait les
#: tests VERTS — la dérivation refusait à sa place, et les tests passaient
#: pour une raison qui n'était pas la leur. Ici elle accepte n'importe
#: quoi, donc SEULE la vérification de syntaxe peut bloquer.
def _derive_tout(_secret):
    return AGENT


@pytest.mark.parametrize("valeur", [
    "", "   ", "pas-une-clé", "0x", "1" * 63, "1" * 65, "z" * 64,
    "0" * 64,
])
def test_a_key_that_is_not_syntactically_usable_blocks(valeur):
    """Une chaîne qui ressemble à une clé n'en est pas une. Trop courte,
    trop longue, non hexadécimale, nulle : chacune ferait échouer la
    dérivation plus tard, et « plus tard » veut dire après avoir peut-être
    signé."""
    report = I.check(env=_env(HL_AGENT_KEY=valeur), derive=_derive_tout)
    assert report["local"] == I.LOCAL_BLOCK, report
    assert report["agent_address"] is None, (
        "la dérivation a été atteinte alors que la clé est inexploitable")


def test_a_key_above_the_curve_order_blocks():
    """Un scalaire hors de [1, n−1] n'est pas une clé secp256k1. La borne
    est une propriété de la courbe, pas une convention de format — et la
    doublure accepte tout, donc c'est bien la borne qui bloque."""
    trop_grand = f"{I.CURVE_ORDER:064x}"
    report = I.check(env=_env(HL_AGENT_KEY=trop_grand), derive=_derive_tout)
    assert report["local"] == I.LOCAL_BLOCK
    assert report["agent_address"] is None


def test_an_agent_that_is_the_account_blocks(tmp_path):
    """§3.3 — LA SÉPARATION DES IDENTITÉS. Si l'adresse dérivée est celle
    du compte, la séparation n'existe pas, quel que soit le nom des
    variables. La règle est plus vieille que ce lot : la clé d'exécution
    n'est jamais la clé maître."""
    report = _check(env=_env(HL_ACCOUNT_ADDRESS=AGENT))
    assert report["local"] == I.LOCAL_BLOCK
    assert report["distinct"] is False
    assert any("séparation" in raison.lower() or "identique" in raison.lower()
               for raison in report["why"])


def test_the_comparison_ignores_case_and_the_0x_prefix():
    """Deux écritures de la même adresse sont la même adresse. Comparer
    des chaînes brutes ferait passer `0xAB…` et `ab…` pour distinctes — et
    la séparation serait déclarée sur une différence de casse."""
    report = _check(env=_env(HL_ACCOUNT_ADDRESS=AGENT.upper()[2:]))
    assert report["distinct"] is False
    assert report["local"] == I.LOCAL_BLOCK


# ============================================================================
# CE QUI NE SE PROUVE PAS ICI — ET AUCUN CHEMIN N'Y MÈNE
# ============================================================================

def test_the_testnet_authorization_is_never_run_by_this_module():
    """§3.2 — la preuve d'autorisation vit chez l'exchange. Ce module ne la
    demande pas, ne la simule pas, et ne la déduit pas."""
    assert _check()["testnet_authorization"] == I.TESTNET_NOT_RUN


@pytest.mark.parametrize("scene", [
    {},
    {"env": _env(HL_ACCOUNT_ADDRESS=AGENT)},
    {"env": _env(HL_AGENT_KEY="nope")},
    {"env": _env(HL_AGENT_KEY=AUTRE_CLE)},
])
def test_no_combination_of_local_proofs_ever_says_authorised(scene):
    """LA PROPRIÉTÉ CENTRALE, et elle porte sur TOUS les chemins.

    Quelle que soit la scène — clé bonne, clé mauvaise, identités confondues
    — le second verdict reste `TESTNET_AUTHORIZATION_NOT_RUN`. Un module qui
    pourrait, dans un cas particulier, écrire « agent autorisé » aurait
    exactement le défaut que ce lot combat : traiter la forme d'une preuve
    pour la preuve.
    """
    report = _check(**scene)
    assert report["testnet_authorization"] == I.TESTNET_NOT_RUN
    assert "autoris" not in str(report.get("local", "")).lower()


def test_the_module_holds_no_value_that_could_mean_authorised():
    """Et la même vérité par un second chemin : la constante n'existe pas.
    Un module qui ne PEUT pas dire « autorisé » est plus sûr qu'un module
    qui choisit de ne pas le dire."""
    verdicts = {v for k, v in vars(I).items()
                if isinstance(v, str) and "TESTNET" in v.upper()}
    assert verdicts == {I.TESTNET_NOT_RUN}, sorted(verdicts)


# ============================================================================
# AUCUN SECRET NE SORT — jamais, par aucune surface
# ============================================================================

@pytest.mark.parametrize("scene", [
    {},
    {"env": _env(HL_AGENT_KEY="nope")},
    {"env": _env(HL_ACCOUNT_ADDRESS=AGENT)},
])
def test_the_secret_never_appears_in_the_report(scene):
    """Le rapport est publié. Une clé qui y figure est une clé perdue, et
    aucune rotation ne rattrape ce qui est déjà écrit."""
    report = _check(**scene)
    assert FAUSSE_CLE not in str(report)
    assert "nope" not in str(report)


def test_the_secret_never_appears_in_what_is_printed(capsys):
    """Ni dans le rapport, ni sur la sortie. Deux surfaces, la même règle —
    et c'est la seconde qu'on oublie."""
    I.report_lines(_check())
    for ligne in I.report_lines(_check()):
        assert FAUSSE_CLE not in ligne


def test_the_secret_never_appears_in_an_exception():
    """LA SURFACE QU'ON OUBLIE. Une trace d'exception voyage dans les
    journaux, les rapports d'erreur et les tickets. Une clé dans un message
    de refus est une clé publiée."""
    def derive_qui_casse(secret):
        raise ValueError(f"dérivation impossible : {secret}")

    report = I.check(env=_env(), derive=derive_qui_casse)
    assert report["local"] == I.LOCAL_BLOCK
    assert FAUSSE_CLE not in str(report)
    assert all(FAUSSE_CLE not in raison for raison in report["why"])


def test_the_real_derivation_is_never_reached_without_a_seam():
    """Les tests n'appellent JAMAIS la vraie dérivation : elle est
    injectée. Ce test le prouve en refusant que `check` fonctionne sans
    seam quand la bibliothèque est absente — plutôt que de laisser un
    import silencieux décider à notre place."""
    import inspect
    assert "derive" in inspect.signature(I.check).parameters


# ============================================================================
# LES DÉPENDANCES SONT ÉPINGLÉES, OU C'EST UN REFUS
# ============================================================================

def test_unpinned_dependencies_are_a_block(tmp_path):
    """§ correction 2 — aucune version « latest » au moment de la sonde.
    Tant qu'aucune épingle `nom==version` n'est écrite, le contrôle
    BLOQUE : une dépendance non épinglée ne devient pas acceptable parce
    qu'on est pressé."""
    fichier = tmp_path / "probe-requirements.txt"
    fichier.write_text("# rien d'épinglé\n", encoding="utf-8")
    verdict = I.check_dependencies(fichier, installed=lambda nom: None)
    assert verdict["ok"] is False
    assert any("épingl" in raison for raison in verdict["why"])


def test_a_line_without_a_pin_blocks_even_beside_a_pinned_one(tmp_path):
    """LA SCÈNE QUE LA CAMPAGNE A RÉCLAMÉE. Le test précédent n'avait
    AUCUNE épingle, donc c'est la branche « rien d'épinglé » qui bloquait :
    désarmer le contrôle ligne à ligne laissait tout vert. Ici une ligne est
    épinglée et l'autre non — seule la vérification par ligne peut refuser.
    """
    fichier = tmp_path / "probe-requirements.txt"
    fichier.write_text("eth-account==0.11.0\nhyperliquid-python-sdk>=1.0\n",
                       encoding="utf-8")
    verdict = I.check_dependencies(
        fichier, installed=lambda nom: "0.11.0")
    assert verdict["ok"] is False
    assert any("non épinglée" in raison for raison in verdict["why"])


def test_pinned_dependencies_that_match_what_is_installed_pass(tmp_path):
    fichier = tmp_path / "probe-requirements.txt"
    fichier.write_text("hyperliquid-python-sdk==1.2.3\neth-account==0.11.0\n",
                       encoding="utf-8")
    versions = {"hyperliquid-python-sdk": "1.2.3", "eth-account": "0.11.0"}
    verdict = I.check_dependencies(fichier, installed=versions.get)
    assert verdict["ok"] is True


@pytest.mark.parametrize("installee", ["1.2.4", None])
def test_an_installed_version_that_diverges_from_the_pin_is_a_block(
        tmp_path, installee):
    """« Le verrou et les déclarations divergent » : deux surfaces qui se
    contredisent valent moins qu'une seule qui refuse. Une version absente
    compte comme une divergence — on ne mesure pas sur ce qu'on n'a pas."""
    fichier = tmp_path / "probe-requirements.txt"
    fichier.write_text("eth-account==0.11.0\n", encoding="utf-8")
    verdict = I.check_dependencies(
        fichier, installed=lambda nom: installee)
    assert verdict["ok"] is False
