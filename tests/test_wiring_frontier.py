"""LA FRONTIÈRE SIGNÉE DU CÂBLAGE — déterministe, sans le SDK.

Ces tests tiennent la propriété SANS la bibliothèque épinglée : ils sont
portés par la campagne de mutations, qui tourne délibérément dans un arbre
où le SDK n'est pas installé. Leur jumeau `test_wiring_sdk_contract.py`
tient la MÊME propriété sur l'objet RÉEL, et c'est lui qui rend celle-ci
honnête — une doublure ne prouve jamais la forme de ce qu'elle double.

L'import du `Cloid` est TARDIF dans la production : ces tests posent donc
un module `hyperliquid.utils.types` de test dans `sys.modules`, ce qui est
le seam de cet import et rien d'autre. Le `Cloid` qu'ils y mettent a la
sévérité du vrai : il refuse ce qui n'est pas 16 octets hexadécimaux.
"""
from __future__ import annotations

import ast
import sys
import types
from pathlib import Path

import pytest

from openinterests.research.machine.hl_transport import (
    HyperliquidTransport)
from openinterests.research.machine.wiring import (
    _CloidSigner, _SignedTransport)
from tests.exchange_double import SdkShapedSigner

CLOID = "0xa8108366abfe8754513380d8517d0a1f"
COIN = "ETH"


class _Cloid:
    """La sévérité du `Cloid` du SDK, et sa seule surface utile."""

    def __init__(self, brut):
        if not isinstance(brut, str) or not brut.startswith("0x") \
                or len(brut[2:]) != 32:
            raise TypeError("cloid is not a 16-byte hex string")
        self._brut = brut

    @staticmethod
    def from_str(brut):
        return _Cloid(brut)

    def to_raw(self):
        return self._brut


@pytest.fixture
def sdk_types(monkeypatch):
    """Le seam de l'import tardif — jamais une dépendance installée."""
    racine = types.ModuleType("hyperliquid")
    utils = types.ModuleType("hyperliquid.utils")
    table = types.ModuleType("hyperliquid.utils.types")
    table.Cloid = _Cloid
    utils.types = table
    racine.utils = utils
    monkeypatch.setitem(sys.modules, "hyperliquid", racine)
    monkeypatch.setitem(sys.modules, "hyperliquid.utils", utils)
    monkeypatch.setitem(sys.modules, "hyperliquid.utils.types", table)
    return table


@pytest.fixture
def frontiere(sdk_types):
    signataire = SdkShapedSigner()
    return _CloidSigner(signataire), signataire


# ============================================================================
# LES TROIS CONVERSIONS
# ============================================================================

def test_a_limit_order_reaches_the_sdk_with_a_cloid_object(frontiere):
    """LE DÉFAUT QUI A COÛTÉ LA CAMPAGNE `testnet-2026-09-11-02`.

    Le domaine parle en chaîne hexadécimale ; le SDK exige un `Cloid` et
    appelle `.to_raw()` pendant la sérialisation. Sans la conversion, ce
    test tombe sur l'`AttributeError` exacte qui a bloqué le premier
    scénario.
    """
    enveloppe, signataire = frontiere
    enveloppe.order(COIN, True, 0.0079, 1270.8, {"limit": {"tif": "Alo"}},
                    reduce_only=False, cloid=CLOID)
    assert signataire.wire[-1]["c"] == CLOID
    assert signataire.wire[-1]["type"] == {"limit": {"tif": "Alo"}}


def test_a_stop_order_reaches_the_sdk_with_a_cloid_object(frontiere):
    """Le chemin `trigger`/`sl` du transport gelé passe par le MÊME verbe,
    donc par la même conversion. Une conversion qui ne couvrirait que
    l'ordre limite laisserait le stop tomber en `UNKNOWN`."""
    enveloppe, signataire = frontiere
    declencheur = {"trigger": {"triggerPx": 2600.0, "isMarket": True,
                               "tpsl": "sl"}}
    enveloppe.order(COIN, False, 0.0079, 2600.0, declencheur,
                    reduce_only=True, cloid=CLOID)
    assert signataire.wire[-1]["c"] == CLOID
    assert signataire.wire[-1]["type"] == declencheur
    assert signataire.wire[-1]["r"] is True


def test_a_cancel_reaches_the_sdk_with_a_cloid_object(frontiere):
    """`cancel_by_cloid` type son paramètre `Cloid` sans défaut : une
    chaîne y meurt comme ailleurs, et la campagne l'a montré deux fois — à
    l'envoi, puis à l'annulation de prudence."""
    enveloppe, signataire = frontiere
    enveloppe.cancel_by_cloid(COIN, CLOID)
    assert signataire.wire[-1] == {"verb": "cancel", "coin": COIN,
                                   "c": CLOID}


# ============================================================================
# LE VERBE QUE LE SDK N'A PAS
# ============================================================================

def test_a_market_open_that_opens_never_carries_reduce_only(frontiere):
    """`Exchange.market_open` N'A PAS de `reduce_only` : le lui transmettre
    lève `TypeError`, avant signature et avant envoi. Le message attendu
    est un `Ioc` ouvrant, `r=false`, cloid exact."""
    enveloppe, signataire = frontiere
    enveloppe.market_open(COIN, True, 0.0079, None, 0.01, cloid=CLOID,
                          reduce_only=False)
    envoye = signataire.wire[-1]
    assert envoye["type"] == {"limit": {"tif": "Ioc"}}
    assert envoye["r"] is False
    assert envoye["c"] == CLOID
    assert envoye["buys"] is True


def test_a_market_open_that_flattens_keeps_side_size_and_reduce_only(
        frontiere):
    """LA MISE À PLAT — le chemin le plus critique du dépôt.

    Ce qui part est le message que `market_open` aurait produit — même
    coin, même sens, même quantité, même `Ioc` — plus le `reduce_only=True`
    que le transport gelé exige déjà. Le sens et la quantité viennent du
    NOYAU : les recalculer les déplacerait.

    Tombe si `r=true` est perdu (une fermeture partirait comme une
    ouverture et doublerait l'exposition), si le sens est inversé, si la
    quantité change, ou si le cloid est perdu.
    """
    enveloppe, signataire = frontiere
    enveloppe.market_open(COIN, False, 0.0079, None, 0.01, cloid=CLOID,
                          reduce_only=True)
    envoye = signataire.wire[-1]
    assert envoye["r"] is True
    assert envoye["buys"] is False
    assert envoye["sz"] == 0.0079
    assert envoye["coin"] == COIN
    assert envoye["type"] == {"limit": {"tif": "Ioc"}}
    assert envoye["c"] == CLOID


def test_flattening_never_reads_the_position_nor_delegates_the_side(
        frontiere):
    """`market_close` RELIT la position et choisit lui-même le sens : ce
    serait une seconde lecture, et l'autorité du sens quitterait le noyau.
    La doublure fait de ces deux appels des pièges."""
    enveloppe, _signataire = frontiere
    enveloppe.market_open(COIN, False, 0.0079, None, 0.01, cloid=CLOID,
                          reduce_only=True)
    # aucun AssertionError n'a été levé : ni `market_close`, ni `user_state`


def test_an_explicit_price_is_respected_by_the_translation(frontiere):
    """Un `px` fourni n'est pas un `px` deviné : le calcul du SDK part de
    lui, jamais du milieu de marché."""
    enveloppe, signataire = frontiere
    enveloppe.market_open(COIN, False, 0.0079, 2000.0, 0.01, cloid=CLOID,
                          reduce_only=True)
    assert signataire.wire[-1]["px"] == pytest.approx(1980.0)


def test_without_a_price_the_translation_uses_the_sdk_slippage_rule(
        frontiere):
    """Sans `px`, le prix agressif vient du CALCUL DU SDK — appelé, jamais
    recopié. Deux formules du même prix divergeraient le jour où l'une
    change."""
    enveloppe, signataire = frontiere
    enveloppe.market_open(COIN, True, 0.0079, None, 0.01, cloid=CLOID,
                          reduce_only=True)
    attendu = signataire._slippage_price(COIN, True, 0.01, None)
    assert signataire.wire[-1]["px"] == pytest.approx(attendu)


def test_the_default_slippage_is_the_one_the_sdk_declares(frontiere):
    """Le glissement par défaut est LU SUR LE SIGNATAIRE. Un nombre recopié
    dans le câblage divergerait le jour où le SDK change le sien."""
    enveloppe, signataire = frontiere
    enveloppe.market_open(COIN, True, 0.0079, None, None, cloid=CLOID,
                          reduce_only=True)
    attendu = signataire._slippage_price(
        COIN, True, SdkShapedSigner.DEFAULT_SLIPPAGE, None)
    assert signataire.wire[-1]["px"] == pytest.approx(attendu)


# ============================================================================
# CE QUI N'EST PAS CONVERTI
# ============================================================================

def test_a_withdrawal_is_delegated_without_any_transformation(frontiere):
    """Un retrait ne porte aucun `cloid`. L'enveloppe ne s'y interpose
    pas : le montant et la destination arrivent tels quels."""
    enveloppe, signataire = frontiere
    enveloppe.withdraw_from_bridge(2.0, "0x" + "c2" * 20)
    assert signataire.wire[-1] == {"verb": "withdraw", "amount": 2.0,
                                   "destination": "0x" + "c2" * 20}


def test_everything_else_is_the_object_itself(frontiere):
    """`wallet`, `account_address` et tout attribut non concerné sont
    délégués. L'enveloppe n'est pas une façade : c'est une conversion."""
    enveloppe, signataire = frontiere
    signataire.wallet = object()
    signataire.account_address = "0x" + "c2" * 20
    assert enveloppe.wallet is signataire.wallet
    assert enveloppe.account_address == signataire.account_address
    assert enveloppe.DEFAULT_SLIPPAGE == SdkShapedSigner.DEFAULT_SLIPPAGE


# ============================================================================
# LA TOPOLOGIE — un seul constructeur du transport gelé
# ============================================================================

_PRODUCTION = ("src", "scripts", "analysis", "deploy")
_FRONTIERE = Path("src/openinterests/research/machine/wiring.py")


def _repo() -> Path:
    return Path(__file__).resolve().parents[1]


def _references(fichier: Path) -> list:
    """Les lignes où le NOM `HyperliquidTransport` entre dans ce fichier —
    importé ou appelé —, par l'AST.

    Une recherche textuelle compterait la docstring et le commentaire :
    elle dirait « trois consommateurs » là où il n'y en a aucun, et on
    cesserait de la croire. Les AUTRES noms de `hl_transport` — `ORDER`,
    `read_order_answer`, `_redact` — ne sont pas concernés : ce sont des
    lecteurs gelés, pas le transport.
    """
    arbre = ast.parse(fichier.read_text(encoding="utf-8"))
    lignes = []
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.ImportFrom):
            if any(a.name == "HyperliquidTransport" for a in noeud.names):
                lignes.append(noeud.lineno)
        elif isinstance(noeud, ast.Call):
            appele = noeud.func
            nom = (appele.id if isinstance(appele, ast.Name)
                   else appele.attr if isinstance(appele, ast.Attribute)
                   else None)
            if nom == "HyperliquidTransport":
                lignes.append(noeud.lineno)
    return sorted(lignes)


def test_only_the_wiring_reaches_the_frozen_transport():
    """LA FAÇON DONT CE DÉFAUT EST NÉ, FERMÉE.

    Le transport gelé appelle le SDK avec une chaîne en `cloid` et un
    `reduce_only` que `market_open` n'accepte pas. Utilisé DIRECTEMENT, il
    reste incompatible — c'est la dette nommée au brief. Il est hors du
    chemin du produit parce que TOUT passe par la frontière du câblage, et
    ce contrôle est ce qui le tient.

    Tombe si un consommateur de production nouveau atteint le transport
    lui-même : il court-circuiterait la conversion sans que rien ne le
    dise, exactement comme la campagne l'a découvert sur l'exchange.
    """
    racine = _repo()
    coupables = {}
    for dossier in _PRODUCTION:
        base = racine / dossier
        if not base.is_dir():
            continue
        for fichier in sorted(base.rglob("*.py")):
            relatif = fichier.relative_to(racine)
            if relatif == _FRONTIERE or "egg-info" in str(relatif):
                continue
            lignes = _references(fichier)
            if lignes:
                coupables[str(relatif)] = lignes
    assert coupables == {}, (
        f"ces fichiers atteignent le transport gelé hors de la "
        f"frontière : {coupables}")


def test_the_frontier_itself_does_reach_it():
    """Le contrôle ci-dessus ne vaut que si la frontière, elle, l'atteint.
    Un contrôle qui passerait parce que PERSONNE ne l'atteint ne prouverait
    rien — c'est la forme vacante que ce dépôt paie en boucle."""
    assert _references(_repo() / _FRONTIERE), (
        "la frontière n'importe plus le transport gelé : le contrôle de "
        "topologie ne mesure plus rien")
    source = (_repo() / _FRONTIERE).read_text(encoding="utf-8")
    assert "class _SignedTransport(HyperliquidTransport)" in source
    assert "_SignedTransport(" in source


# ============================================================================
# L'INSTALLATION DE L'ENVELOPPE — sans clé, sans SDK, sans réseau
# ============================================================================

def _transport(monkeypatch, brut, http=None):
    """Un `_SignedTransport` dont la méthode GELÉE est remplacée.

    On ne remplace pas la surcharge — c'est elle qu'on mesure —, mais le
    `_signing()` du parent : lui seul lit la clé, importe le SDK et parle
    au réseau. Le mesurer ici demanderait les trois.
    """
    appels = []

    def fige(self):
        appels.append(1)
        return self._signer if self._signer is not None else brut

    monkeypatch.setattr(HyperliquidTransport, "_signing", fige)
    transport = _SignedTransport("testnet", account_address="0x" + "c2" * 20,
                                 http=http)
    return transport, appels


def test_the_production_path_always_crosses_the_adapter(monkeypatch):
    """AUCUN SIGNATAIRE INJECTÉ, DONC L'ENVELOPPE — obligatoirement.

    C'est le chemin que la campagne emprunte. Tombe si la spécialisation
    disparaît : le signataire brut repartirait avec des chaînes en `cloid`,
    et l'`AttributeError` du 2026-09-11 reviendrait.
    """
    brut = SdkShapedSigner()
    transport, _appels = _transport(monkeypatch, brut)
    enveloppe = transport._signing()
    assert isinstance(enveloppe, _CloidSigner)
    assert enveloppe._signataire is brut


def test_the_adapter_is_installed_once_and_never_depends_on_call_order(
        monkeypatch):
    """IDEMPOTENT PAR LE CACHE DU TRANSPORT.

    Deux appels rendent le MÊME objet, et la méthode gelée n'a construit
    qu'une fois. Aucun appelant n'a à remplacer quoi que ce soit, et aucun
    appel préalable n'est requis : tombe si l'enveloppe se réinstalle, ce
    qui referait deux signataires pour une tentative.
    """
    transport, appels = _transport(monkeypatch, SdkShapedSigner())
    premier = transport._signing()
    second = transport._signing()
    assert premier is second
    assert len(appels) == 2          # la surcharge délègue toujours
    assert transport._signer is premier


def test_an_injected_signer_is_never_wrapped(monkeypatch):
    """LES TESTS SANS SDK NE DOIVENT PAS LE FAIRE CHARGER.

    Un signataire injecté est rendu tel quel : l'envelopper importerait le
    `Cloid` au premier appel converti, dans un arbre qui n'a pas la
    bibliothèque. Tombe si l'enveloppe devient inconditionnelle.
    """
    double = SdkShapedSigner()
    appels = []

    def fige(self):
        appels.append(1)
        return self._signer

    monkeypatch.setattr(HyperliquidTransport, "_signing", fige)
    transport = _SignedTransport("testnet", account_address="0x" + "c2" * 20,
                                 signer=double)
    assert transport._signing() is double
    assert not isinstance(transport._signing(), _CloidSigner)


# ============================================================================
# LA VOIE PUBLIQUE N'EST PAS CONCERNÉE
# ============================================================================

def test_order_status_still_receives_the_raw_hex_string(monkeypatch):
    """`orderStatus` PART PAR `_info`, jamais par le signataire.

    L'identité du domaine est la chaîne hexadécimale : le transcript, le
    plan et l'endpoint public la partagent. Un `Cloid` qui déborderait
    jusque-là ferait un corps de requête que l'API ne sait pas lire.
    """
    corps = []

    def http(body):
        corps.append(body)
        return {"status": "unknownOid"}

    transport, _appels = _transport(monkeypatch, SdkShapedSigner(), http=http)
    transport._signing()                      # l'enveloppe EST installée
    transport.order_status(CLOID)
    assert corps[-1]["type"] == "orderStatus"
    assert corps[-1]["oid"] == CLOID
    assert isinstance(corps[-1]["oid"], str)


# ============================================================================
# LE FICHIER JUMEAU NE CASSE PAS LA COLLECTE DE LA SUITE NORMALE
# ============================================================================

_CONTRAT = Path("tests/test_wiring_sdk_contract.py")
_TARDIFS = ("hyperliquid", "eth_account")


def test_the_sdk_contract_file_imports_the_sdk_inside_its_tests_only():
    """LE MARQUEUR DÉSÉLECTIONNE, IL N'EMPÊCHE PAS D'IMPORTER.

    La suite normale tourne SANS le SDK — `identity_check` doit y rendre
    `LOCAL_IDENTITY_NOT_RUN`. Un `from hyperliquid… import …` au niveau du
    MODULE y casse la COLLECTE de l'arbre entier, et plus rien ne tourne :
    c'est la même mécanique que le run 34602084278, vue de l'autre côté.

    La sortie n'est PAS `importorskip`, qui rendrait ces tests facultatifs
    là où la dépendance manque — la forme vacante qui a laissé passer
    l'incident. C'est l'import DANS le test : obligatoire à l'exécution,
    invisible à la collecte.
    """
    source = (_repo() / _CONTRAT).read_text(encoding="utf-8")
    arbre = ast.parse(source)
    fautifs = []
    for noeud in arbre.body:                      # le niveau module, lui seul
        if isinstance(noeud, ast.Import):
            noms = [a.name for a in noeud.names]
        elif isinstance(noeud, ast.ImportFrom):
            noms = [noeud.module or ""]
        else:
            continue
        if any(n.split(".")[0] in _TARDIFS for n in noms):
            fautifs.append((noeud.lineno, noms))
    assert fautifs == [], (
        f"ces imports du SDK sont au niveau module et casseraient la "
        f"collecte de la suite normale : {fautifs}")
    appels = [n for n in ast.walk(arbre)
              if isinstance(n, ast.Call)
              and isinstance(n.func, ast.Attribute)
              and n.func.attr == "importorskip"]
    assert appels == [], (
        "un `importorskip` rendrait le contrat de forme facultatif ; le "
        "mot peut s'écrire en prose, pas s'appeler")


def test_the_sdk_contract_file_really_does_import_the_sdk():
    """Le contrôle ci-dessus ne vaut que si le fichier importe VRAIMENT le
    SDK quelque part. Un fichier qui ne l'importerait plus passerait, et ne
    prouverait plus rien de l'objet réel."""
    source = (_repo() / _CONTRAT).read_text(encoding="utf-8")
    assert "from hyperliquid.exchange import Exchange" in source
    assert "from eth_account import Account" in source
