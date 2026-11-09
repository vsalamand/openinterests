"""RENDRE EXACTEMENT UNE FICHE SCELLÉE — ce que le texte dit, et ce qu'il tait.

`MACHINE-V2.md` §2quinquies.8 points 3 et 4 ; brief
`docs/history/tranches/2026-09-16-rendre-une-fiche-scellee.md`.

Aucune doublure, aucun réseau, aucune horloge : le rendu est une fonction,
et ces scènes ne lui donnent que des valeurs. Envoi, clavier et réponse aux
clics appartiennent aux deux livraisons suivantes et ne sont pas ici.
"""
from __future__ import annotations

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import intention as I
from openinterests.research.machine.l4 import rendering as REND

NB, NA = "2026-09-16T08:12:00Z", "2026-09-16T08:22:00Z"
COMPTE = "0x" + "c2" * 20
CLOID = "0x" + "a8" * 16

#: Les mots qui feraient croire qu'un ordre a bougé. Aucun n'a de source
#: durable aujourd'hui : le cycle de vie de l'ordre n'est pas livré.
MOTS_D_ENVOI = ("sent", "accepted", "filled", "executed", "placed",
                "submitted", "order is live")


def _sceller(ligne: dict) -> dict:
    """La même ligne, son empreinte refaite sur les seuls champs de la fiche.

    Sans ce rescellement, une scène qui change une valeur serait refusée
    pour empreinte non recalculable — avant d'atteindre la garantie visée.
    """
    ligne = dict(ligne)
    ligne["hash"] = I.canonical_hash({c: v for c, v in ligne.items()
                                      if c in I.FIELDS})
    return ligne


def _proposee(**change) -> dict:
    """Une ligne `proposée` complète, telle que le registre la porte."""
    brute = {
        "account": COMPTE, "cloid": CLOID, "coin": "BTC",
        "exposure_after": "estimation : 48.24 USDC",
        "expected_return": "NON DÉFINI",
        "fees": "2 × taker 0,045 % au barème du 2026-08-31",
        "funded_capital": 50.0,
        "funding": "taux lu 0,0012 %/h, daté 2026-09-16T07:00:00Z",
        "hash": "", "intention_id": "canary-testnet-2026-09-16-01-1",
        "limit_px": 60300.5, "network": "testnet",
        "not_after": NA, "not_before": NB, "notional_estimate": 48.24,
        "objective": "AUCUN OBJECTIF FIXE", "order_type": "limit_ioc",
        "quantity": 0.0008, "reason": "étape du plan : ouverture du canary",
        "risk_to_stop": "0.20 USDC — au déclenchement, fill non garanti",
        "side": "buy",
        "stop_rule": "2 % du prix exécuté, dimensionné sur la position relue",
        "unbounded_residual": "LONG à L = 1 : borné par le notionnel",
    }
    ligne = {**I.sealed(brute), "event": "proposée",
             "strategy_id": "driver-ema-v1", "nonce": "n-0001",
             "seq": 0, "prev_sha256": "genesis", "sha": "5c0b71d4ae22f9"}
    ligne.update(change)
    return _sceller(ligne) if change else ligne


# ============================================================================
# CE QUE L'APPROBATEUR VOIT EN PREMIER
# ============================================================================

def test_the_network_and_the_full_address_come_first_then_the_expiry():
    """Les deux faits dont la POSITION est garantie.

    Un approbateur qui lit le reste avant de savoir sur quel réseau et sur
    quel compte il engage quelque chose lit déjà trop tard.
    """
    lignes = REND.texte_initial(_proposee()).splitlines()
    assert lignes[0] == f"testnet {COMPTE}"
    assert lignes[1] == f"expires {NA}"


def test_the_address_and_the_hashes_are_never_truncated():
    """Une adresse abrégée ressemble à l'adresse : elle ne l'est pas."""
    proposee = _proposee()
    texte = REND.texte_initial(proposee)
    for entier in (COMPTE, CLOID, proposee["hash"]):
        assert entier in texte
        assert "…" not in texte and "..." not in texte


def test_the_requested_size_is_never_shown_as_an_estimate():
    """La quantité demandée est exacte ; notionnel, risque et frais sont
    des estimations, et le message le dit."""
    texte = REND.texte_initial(_proposee())
    assert "requested size   0.0008  (exact, not an estimate)" in texte
    assert "ESTIMATES (not exact)" in texte
    #: L'exactitude ne se déduit pas d'une colonne muette : la quantité et
    #: les estimations ne vivent pas dans le même bloc.
    assert texte.index("requested size") < texte.index("ESTIMATES (not exact)")


def test_only_the_closed_whitelist_and_the_strategy_are_shown():
    """Aucun champ inventé, et aucun ajout du registre sauf la stratégie."""
    texte = REND.texte_initial(_proposee(coin="BTC"))
    assert "driver-ema-v1" in texte
    for interdit in ("n-0001", "genesis", "5c0b71d4ae22f9", "proposée"):
        assert interdit not in texte


def test_the_provided_instant_is_shown_and_no_clock_is_read():
    """Le décompte dérive de l'instant FOURNI, jamais d'une horloge lue."""
    texte = REND.texte_initial(_proposee(), maintenant="2026-09-16T08:15:00Z")
    assert "now     2026-09-16T08:15:00Z" in texte
    assert "now     " not in REND.texte_initial(_proposee())


# ============================================================================
# EXACTEMENT, OU PAS DU TOUT
# ============================================================================

@pytest.mark.parametrize("valeur,attendu", [
    (0.0000001, "0.0000001"),
    (1e21, "1000000000000000000000"),
])
def test_numbers_are_written_in_full_never_in_scientific_notation(valeur,
                                                                  attendu):
    """Une notation scientifique change ce qu'un humain croit approuver."""
    texte = REND.texte_initial(_proposee(quantity=valeur))
    assert f"requested size   {attendu}" in texte
    assert "e-" not in texte and "e+" not in texte


@pytest.mark.parametrize("valeur", [float("inf"), float("-inf"),
                                    float("nan")])
def test_a_non_finite_value_refuses_the_render(valeur):
    with pytest.raises(ExecutionRefusal, match="n'est pas fini"):
        REND.texte_initial(_proposee(quantity=valeur))


@pytest.mark.parametrize("valeur", [True, ["0.0008"], {"size": 1}])
def test_a_value_that_is_not_a_bare_scalar_refuses_the_render(valeur):
    """Un booléen rendrait `1` ou `true` — un vocabulaire que la fiche ne
    porte pas, et que personne n'a approuvé."""
    with pytest.raises(ExecutionRefusal, match="valeur affichable"):
        REND.texte_initial(_proposee(quantity=valeur))


@pytest.mark.parametrize("valeur", [
    "2026-09-16 08:22:00", "2026-09-16T08:22:00+02:00", "2026-9-16T8:22:00Z",
    "2026-09-16T08:22:00", "bientôt", 1789200000,
])
def test_an_expiry_that_is_not_a_utc_instant_refuses_the_render(valeur):
    """Un consentement sans échéance vérifiable n'en est pas un."""
    with pytest.raises(ExecutionRefusal, match="instant UTC"):
        REND.texte_initial(_proposee(not_after=valeur))


def test_a_provided_instant_that_is_not_utc_refuses_the_render():
    with pytest.raises(ExecutionRefusal, match="instant UTC"):
        REND.texte_initial(_proposee(), maintenant="16/09/2026 08:15")


# ============================================================================
# CE QUI REFUSE — aucune valeur de secours
# ============================================================================

@pytest.mark.parametrize("champ", I.FIELDS)
def test_a_required_field_missing_refuses_the_render(champ):
    """Chacun des champs de la liste close, sans exception."""
    proposee = dict(_proposee())
    proposee[champ] = None
    with pytest.raises(ExecutionRefusal, match="proposition sans"):
        REND.texte_initial(proposee)


@pytest.mark.parametrize("champ", I.FIELDS)
def test_an_empty_required_field_refuses_the_render(champ):
    """Une clé présente et VIDE n'est pas une donnée : c'est une absence
    qui a l'air d'une valeur."""
    proposee = dict(_proposee())
    proposee[champ] = ""
    with pytest.raises(ExecutionRefusal, match="proposition sans"):
        REND.texte_initial(proposee)


def test_a_proposal_without_a_strategy_refuses_the_render():
    with pytest.raises(ExecutionRefusal, match="sans strategy_id"):
        REND.texte_initial(_proposee(strategy_id=""))


def test_a_hash_that_does_not_recompute_refuses_the_render():
    proposee = dict(_proposee())
    proposee["quantity"] = 9.9999          # la fiche a changé après scellage
    with pytest.raises(ExecutionRefusal, match="ne se recalcule pas"):
        REND.texte_initial(proposee)


@pytest.mark.parametrize("proposee", [None, "proposée", 42, ["proposée"]])
def test_a_proposal_that_is_not_a_record_refuses_the_render(proposee):
    with pytest.raises(ExecutionRefusal, match="illisible"):
        REND.texte_initial(proposee)


# ============================================================================
# LE SECOND ÉCRAN VÉRIFIE AUTANT QUE LE PREMIER
# ============================================================================

def test_the_confirmation_says_nothing_has_been_decided():
    """Après le premier appui, aucune décision n'existe."""
    texte = REND.texte_confirmation(_proposee())
    assert "NOTHING HAS BEEN DECIDED YET." in texte
    assert "decided nothing and wrote nothing" in texte


def test_the_confirmation_keeps_the_network_and_the_expiry_first():
    lignes = REND.texte_confirmation(_proposee()).splitlines()
    assert lignes[0] == f"testnet {COMPTE}"
    assert lignes[1] == f"expires {NA}"


@pytest.mark.parametrize("champ", I.FIELDS)
def test_the_confirmation_refuses_what_the_first_screen_refuses(champ):
    """Le second écran porte le geste qui décide : il ne peut pas vérifier
    moins que le premier."""
    proposee = dict(_proposee())
    proposee[champ] = None
    with pytest.raises(ExecutionRefusal, match="proposition sans"):
        REND.texte_confirmation(proposee)


def test_the_confirmation_refuses_a_fiche_whose_hash_changed():
    proposee = dict(_proposee())
    proposee["quantity"] = 9.9999
    with pytest.raises(ExecutionRefusal, match="ne se recalcule pas"):
        REND.texte_confirmation(proposee)


def test_the_confirmation_is_a_function_of_the_durable_proposal_alone():
    """Deux appels, le même texte au caractère près : pas d'état, pas de
    mémoire de processus, rien qui dépende de l'ordre des appels."""
    proposee = _proposee()
    assert REND.texte_confirmation(proposee) == REND.texte_confirmation(
        _proposee())


# ============================================================================
# L'ÉTAT PUBLIÉ, ET RIEN DE PLUS
# ============================================================================

def _decision(event="approuvée") -> dict:
    return {"event": event, "intention_id": "canary-testnet-2026-09-16-01-1",
            "nonce": "n-0001", "sha": "a24ef0" * 10}


PUBLIEE = {"event": "publiée", "intention_id": "canary-testnet-2026-09-16-01-1",
           "decision_sha256": "a24ef0" * 10}


def test_a_published_decision_is_shown_without_suggesting_an_order_moved():
    texte = REND.texte_etat(_decision(), PUBLIEE)
    assert texte.startswith("APPROVED — DECISION PUBLISHED")
    for mot in MOTS_D_ENVOI:
        assert mot not in texte.lower()


def test_a_decision_without_a_publication_asserts_nothing():
    """Une décision lisible n'est pas une décision durable."""
    assert "DECISION NOT ESTABLISHED AS DURABLE" in REND.texte_etat(
        _decision("refusée"), None)


def test_a_line_that_is_not_a_decision_is_not_rendered():
    with pytest.raises(ExecutionRefusal, match="pas une décision"):
        REND.texte_etat({"event": "proposée"}, None)


@pytest.mark.parametrize("fausse", [{"event": "approuvée"}, {"event": ""},
                                    "publiée", 1])
def test_a_publication_that_is_not_one_refuses_the_final_state(fausse):
    """L'état final ne s'affiche que sur une publication — passer la
    décision elle-même ne doit pas la faire paraître établie."""
    with pytest.raises(ExecutionRefusal, match="publication qui n'en est pas"):
        REND.texte_etat(_decision(), fausse)


def test_the_expired_state_is_a_short_english_reply():
    assert REND.EXPIREE == "Intention expired."


# ============================================================================
# LA BORNE : L'ÉTAT LE PLUS LONG, AVANT TOUT EFFET
# ============================================================================

def _de_longueur(cible: int) -> dict:
    """Une fiche dont l'état le plus long fait exactement `cible`.

    La raison de référence n'est pas VIDE : un champ vide est refusé comme
    une absence, et la mesure doit partir d'une fiche que le rendu accepte.
    """
    court = _proposee(reason="x")
    mesure = REND.borne_respectee(court)
    return _proposee(reason="x" * max(1, cible - mesure + 1))


def test_the_bounded_state_is_the_initial_screen_and_it_is_the_longest():
    """LA SCÈNE QUI MANQUAIT — et l'ancienne était verte par construction.

    Elle comparait la borne à `max(initial, confirmation)` : comme l'écran
    initial gagne toujours, les deux côtés valaient la même chose et rien
    ne pouvait tomber. Une mutation qui retirait la confirmation du calcul
    survivait donc, et la garantie annoncée n'en était pas une.

    Ce qui est vrai et vérifiable : la borne porte sur l'écran initial, et
    la confirmation — même en-tête, sous-ensemble des champs — est
    strictement plus courte. Si une livraison future allongeait la
    confirmation au-delà, cette scène tomberait, ce qui est exactement le
    moment où la borne devrait être recalculée.
    """
    proposee = _proposee()
    assert REND.borne_respectee(proposee) == len(REND.texte_initial(proposee))
    assert len(REND.texte_confirmation(proposee)) < len(
        REND.texte_initial(proposee))


def test_the_bound_is_the_one_the_sending_module_declares():
    """LA LIMITE EST LUE, JAMAIS RECOPIÉE.

    Sans cette scène, remplacer l'import par une constante locale — même
    fausse, même immense — laissait toutes les autres scènes vertes : elles
    ne rendent que des fiches courtes. Ici le texte est calibré SUR la
    valeur lue, et le refus doit la nommer.
    """
    from openinterests.notify.telegram import _MAX as LIMITE_DU_MODULE_D_ENVOI

    assert REND.LIMITE_MESSAGE == LIMITE_DU_MODULE_D_ENVOI
    assert REND.borne_respectee(
        _de_longueur(REND.LIMITE_MESSAGE)) <= REND.LIMITE_MESSAGE
    with pytest.raises(ExecutionRefusal, match=str(REND.LIMITE_MESSAGE)):
        REND.borne_respectee(_de_longueur(REND.LIMITE_MESSAGE + 1))


# ============================================================================
# CE QUE LE RENDU N'IMPORTE PAS
# ============================================================================

def test_the_renderer_imports_no_registry_writer_and_nothing_forbidden():
    """La précision « primitives durables seules » (révision R8) : le rendu
    ne peut pas écrire, parce qu'il n'a accès à aucun écrivain.

    Les modules écrivains du registre sont nommés un à un — un import
    ajouté plus tard les rendrait joignables sans qu'aucune autre scène ne
    bouge.
    """
    import subprocess
    import sys

    ecrivains = ("l4.proposal", "l4.publication", "l4.recording",
                 "l4.consumption", "l4.expiry", "l4.local_issue",
                 "l4.registry", "l4.deciding")
    autres = ("hl_transport", "wiring", "safety", "probe", "hyperliquid",
              "eth_account", "runner")
    code = ("import importlib, sys;"
            "importlib.import_module("
            "'openinterests.research.machine.l4.rendering');"
            f"interdits=[m for m in sys.modules if any(x in m for x in "
            f"{ecrivains + autres!r})];"
            "print(interdits)")
    sortie = subprocess.run([sys.executable, "-B", "-c", code],
                            capture_output=True, text=True, check=True)
    assert sortie.stdout.strip() == "[]"
