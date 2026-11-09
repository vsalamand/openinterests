"""LE CONTRAT DE FORME DU SDK, SUR L'OBJET RÉEL — hors réseau.

Une doublure ne prouve JAMAIS la forme de ce qu'elle double. C'est une
doublure permissive qui a masqué les deux défauts payés le 2026-09-11 :
une chaîne acceptée en `cloid`, et un `reduce_only` accepté sur
`market_open`. Ces tests construisent donc le VRAI
`hyperliquid.exchange.Exchange` avec une clé JETABLE et traversent la
sérialisation réelle — celle où `Cloid.to_raw()` s'exécute — jusqu'à une
frontière réseau neutralisée.

LEURS IMPORTS SONT OBLIGATOIRES, ET ILS VIVENT DANS LES TESTS. Un
`importorskip` les rendrait facultatifs là où la dépendance manque, et le
job resterait vert : exactement la forme de test vacant qui a laissé passer
l'incident. Une dépendance absente doit les faire ÉCHOUER.

Au niveau du MODULE, en revanche, ils casseraient la COLLECTE de la suite
normale, qui s'exécute sans le SDK pour qu'`identity_check` y rende
`LOCAL_IDENTITY_NOT_RUN` — le marqueur désélectionne les tests, il
n'empêche pas pytest d'importer le fichier. Les mettre dans la fixture et
dans les deux tests qui nomment une classe les garde obligatoires SANS
rendre la suite normale incollectable.

RIEN NE PART. `meta` et `spot_meta` sont fournis — ce qui supprime les
lectures que `Info` ferait à la construction —, `post` et `info.all_mids`
sont remplacés par des capteurs. Aucune clé réelle, aucun compte, aucun
octet vers Hyperliquid.
"""
from __future__ import annotations

import pytest

from openinterests.research.machine.wiring import _CloidSigner

pytestmark = pytest.mark.sdk_contract

CLOID = "0xa8108366abfe8754513380d8517d0a1f"
COIN = "ETH"
CLE_JETABLE = "0x" + "11" * 32
COMPTE = "0x" + "c2" * 20
MID = "2541.6"

META = {"universe": [{"name": COIN, "szDecimals": 4}]}
SPOT_META = {"tokens": [{"index": 0, "name": "USDC", "szDecimals": 8}],
             "universe": [{"index": 0, "name": "USDC", "tokens": [0, 0]}]}


class _Interdit(AssertionError):
    """Un appel que la traduction ne doit jamais faire."""


@pytest.fixture
def reel():
    """Le vrai `Exchange`, sa sérialisation, et aucune sortie réseau."""
    from eth_account import Account
    from hyperliquid.exchange import Exchange

    exchange = Exchange(Account.from_key(CLE_JETABLE),
                        "https://api.hyperliquid-testnet.xyz",
                        meta=META, spot_meta=SPOT_META,
                        account_address=COMPTE)
    envoye = []

    def capture(_chemin, payload=None):
        envoye.append(payload)
        return {"status": "ok"}

    def interdit(*_a, **_k):
        raise _Interdit("la traduction a relu le compte ou délégué le sens")

    exchange.post = capture
    exchange.info.all_mids = lambda *_a, **_k: {COIN: MID}
    exchange.info.user_state = interdit
    exchange.market_close = interdit
    return _CloidSigner(exchange), envoye, exchange


def _ordre(envoye):
    """L'ordre du dernier message signé, tel qu'il partirait."""
    return envoye[-1]["action"]["orders"][0]


# ============================================================================
# LES TROIS CONVERSIONS, SUR L'OBJET RÉEL
# ============================================================================

def test_a_real_limit_order_carries_the_original_cloid_string(reel):
    """LE DÉFAUT EXACT DE LA CAMPAGNE `testnet-2026-09-11-02`.

    Sans la conversion : `'str' object has no attribute 'to_raw'`, avant
    signature et avant envoi. Avec elle, le message porte la chaîne
    INITIALE après le round-trip `Cloid`.
    """
    frontiere, envoye, _ = reel
    frontiere.order(COIN, True, 0.0079, 1270.8, {"limit": {"tif": "Alo"}},
                    reduce_only=False, cloid=CLOID)
    assert _ordre(envoye)["c"] == CLOID
    assert _ordre(envoye)["t"] == {"limit": {"tif": "Alo"}}
    assert _ordre(envoye)["r"] is False


def test_a_real_stop_order_carries_the_original_cloid_string(reel):
    """Le chemin `trigger`/`sl` du transport gelé, sérialisé pour de vrai :
    le SDK réécrit le prix de déclenchement en chaîne, et le `cloid`
    traverse intact."""
    frontiere, envoye, _ = reel
    frontiere.order(COIN, False, 0.0079, 2600.0,
                    {"trigger": {"triggerPx": 2600.0, "isMarket": True,
                                 "tpsl": "sl"}},
                    reduce_only=True, cloid=CLOID)
    assert _ordre(envoye)["c"] == CLOID
    assert _ordre(envoye)["t"]["trigger"]["tpsl"] == "sl"
    assert _ordre(envoye)["r"] is True


def test_a_real_cancel_carries_the_original_cloid_string(reel):
    """`cancel_by_cloid` sérialise `cloid.to_raw()` dans l'action
    `cancelByCloid`. La campagne y est morte une seconde fois, sur
    l'annulation de prudence."""
    frontiere, envoye, _ = reel
    frontiere.cancel_by_cloid(COIN, CLOID)
    action = envoye[-1]["action"]
    assert action["type"] == "cancelByCloid"
    assert action["cancels"][0]["cloid"] == CLOID


# ============================================================================
# LE VERBE QUE LE SDK N'A PAS
# ============================================================================

def test_a_real_market_open_that_opens_is_an_ioc_without_reduce_only(reel):
    """`Exchange.market_open` n'accepte AUCUN `reduce_only` : le lui
    transmettre lève `TypeError`. Une ouverture part donc par le verbe du
    SDK, et le message est l'`Ioc` qu'il produit."""
    frontiere, envoye, _ = reel
    frontiere.market_open(COIN, True, 0.0079, None, 0.01, cloid=CLOID,
                          reduce_only=False)
    assert _ordre(envoye)["t"] == {"limit": {"tif": "Ioc"}}
    assert _ordre(envoye)["r"] is False
    assert _ordre(envoye)["b"] is True
    assert _ordre(envoye)["c"] == CLOID


def test_a_real_market_open_that_flattens_keeps_side_size_and_reduce_only(
        reel):
    """LA MISE À PLAT, SÉRIALISÉE POUR DE VRAI.

    Le message est celui que `market_open` aurait produit — même coin, même
    sens, même quantité, même `Ioc` — plus le `reduce_only=True` que le
    transport gelé exige déjà, et que le SDK ne sait porter que par
    `order`.

    Tombe si `r=true` disparaît : une fermeture partirait comme une
    ouverture en sens inverse et DOUBLERAIT l'exposition au lieu de la
    solder.
    """
    frontiere, envoye, _ = reel
    frontiere.market_open(COIN, False, 0.0079, None, 0.01, cloid=CLOID,
                          reduce_only=True)
    ordre = _ordre(envoye)
    assert ordre["r"] is True
    assert ordre["b"] is False
    assert ordre["s"] == "0.0079"
    assert ordre["t"] == {"limit": {"tif": "Ioc"}}
    assert ordre["c"] == CLOID


def test_the_real_translation_never_reads_the_account_nor_market_closes(reel):
    """`market_close` relit la position et choisit lui-même le sens : une
    seconde lecture, et l'autorité du sens quitte le noyau. Les deux appels
    sont des pièges qui lèvent."""
    frontiere, _envoye, _ = reel
    frontiere.market_open(COIN, False, 0.0079, None, 0.01, cloid=CLOID,
                          reduce_only=True)
    # aucun `_Interdit` n'a été levé


def test_a_real_explicit_price_is_respected(reel):
    """Un `px` fourni gouverne le prix agressif : le milieu de marché n'est
    pas relu."""
    frontiere, envoye, _ = reel
    frontiere.market_open(COIN, False, 0.0079, 2000.0, 0.01, cloid=CLOID,
                          reduce_only=True)
    assert float(_ordre(envoye)["p"]) == pytest.approx(1980.0)


def test_without_a_price_the_real_sdk_slippage_rule_is_used(reel):
    """Sans `px`, le prix vient du calcul du SDK — APPELÉ, jamais recopié.
    Le test compare au résultat de ce même calcul : une formule réécrite
    dans le câblage divergerait le jour où le SDK change la sienne."""
    frontiere, envoye, exchange = reel
    frontiere.market_open(COIN, True, 0.0079, None, 0.01, cloid=CLOID,
                          reduce_only=True)
    attendu = exchange._slippage_price(COIN, True, 0.01, None)
    assert float(_ordre(envoye)["p"]) == pytest.approx(attendu)


def test_the_default_slippage_is_the_one_the_real_sdk_declares(reel):
    """Le défaut est LU SUR LE SIGNATAIRE. Un `0.05` recopié dans le
    câblage serait une seconde vérité, qui divergerait en silence."""
    from hyperliquid.exchange import Exchange

    frontiere, envoye, exchange = reel
    frontiere.market_open(COIN, True, 0.0079, None, None, cloid=CLOID,
                          reduce_only=True)
    attendu = exchange._slippage_price(
        COIN, True, Exchange.DEFAULT_SLIPPAGE, None)
    assert float(_ordre(envoye)["p"]) == pytest.approx(attendu)


# ============================================================================
# CE QUI N'EST PAS CONVERTI
# ============================================================================

def test_a_real_withdrawal_is_delegated_without_transformation(reel):
    """Un retrait ne porte aucun `cloid`, et l'enveloppe ne s'y interpose
    pas : `withdraw3`, le montant et la destination arrivent tels quels,
    signés par la voie du SDK."""
    frontiere, envoye, _ = reel
    frontiere.withdraw_from_bridge(2.0, COMPTE)
    action = envoye[-1]["action"]
    assert action["type"] == "withdraw3"
    assert action["destination"] == COMPTE
    assert action["amount"] == "2.0"


def test_a_raw_string_cloid_still_dies_on_the_real_sdk(reel):
    """LA PREUVE QUE CES TESTS MESURENT QUELQUE CHOSE.

    Sans passer par la frontière, la chaîne meurt exactement comme le
    2026-09-11. Si ce test cessait de tomber, c'est que le SDK aurait
    changé de contrat — et la conversion devrait être rediscutée, pas
    supprimée en silence.
    """
    _frontiere, _envoye, exchange = reel
    with pytest.raises(AttributeError, match="to_raw"):
        exchange.order(COIN, True, 0.0079, 1270.8, {"limit": {"tif": "Alo"}},
                       reduce_only=False, cloid=CLOID)


def test_the_cloid_class_is_the_one_the_sdk_ships(reel):
    """La conversion utilise la classe OFFICIELLE, pas une réécriture. Une
    classe maison passerait nos tests et mourrait sur l'exchange."""
    from hyperliquid.utils.types import Cloid

    frontiere, envoye, _ = reel
    frontiere.cancel_by_cloid(COIN, Cloid.from_str(CLOID))
    assert envoye[-1]["action"]["cancels"][0]["cloid"] == CLOID


# ============================================================================
# L'ORDRE APPROUVÉ — l'expiration traverse l'enveloppe, puis disparaît
# ============================================================================

#: SIGNED « NOW », A PROPOSAL WITHOUT DURATION (Builder framing 42, review of 2026-11-01): the request's expiry is the
#: short window from now, never the fiche's 2100 — `approved_order.SIGNED_REQUEST_WINDOW_MS`.
MAINTENANT, MAINTENANT_MS = "2026-11-01T12:00:00Z", 1793534400000
SANS_FIN = "2100-01-01T00:00:00Z"
ENFANT = "0x" + "b7" * 16


def _port_approuve(reel, *, groupe=False):
    """Le port de l'ordre approuvé sur le VRAI `Exchange`, enveloppé comme
    en production et injecté dans le vrai transport signé."""
    from openinterests.research.machine.l4.approved_order import (
        ApprovedOrderPort)
    from openinterests.research.machine.wiring import _SignedTransport

    frontiere, envoye, exchange = reel
    transport = _SignedTransport("testnet", account_address=COMPTE,
                                 signer=frontiere, http=None)
    fiche = {"intention_id": "canary-1", "cloid": CLOID, "coin": COIN,
             "side": "buy", "quantity": 0.0079, "limit_px": 2010.0,
             "not_after": SANS_FIN, **({"tif": "Gtc"} if groupe else {})}
    port = ApprovedOrderPort(transport, fiche, now=lambda: MAINTENANT,
                             **({"stop": 1950.0, "child_cloid": ENFANT} if groupe else {}))
    return port, envoye, exchange


@pytest.mark.parametrize("groupe", [False, True], ids=["ioc", "grouped"])
def test_a_real_approved_order_signs_its_expiry_then_clears_it(reel, groupe):
    """Brief `docs/history/tranches/2026-09-17-cabler-l-ordre-approuve.md`.

    L'enveloppe ne délègue que la LECTURE d'attributs : une affectation
    `expires_after = …` resterait sur elle, et le vrai `Exchange` signerait
    sans expiration. Le message réellement sérialisé porte donc
    `expiresAfter` = l'instant de signature + la fenêtre courte (jamais le
    `not_after` 2100 d'une proposition sans durée), le prix de la fiche et
    son type — `Ioc`, ou la limite `Gtc` et son stop groupés ; après
    l'appel, l'objet réel n'en porte plus, ni l'appel suivant."""
    from openinterests.research.machine.l4.approved_order import SIGNED_REQUEST_WINDOW_MS
    port, envoye, exchange = _port_approuve(reel, groupe=groupe)
    rendu = port.place({"cloid": CLOID, "coin": COIN, "side": 1,
                        "qty": 0.0079, "reduce_only": False})
    assert rendu["outcome"] == "unknown"          # `{"status": "ok"}` nu
    assert envoye[-1]["expiresAfter"] == MAINTENANT_MS + SIGNED_REQUEST_WINDOW_MS == 1793534430000
    ordre = _ordre(envoye)
    assert (ordre["p"], ordre["s"], ordre["b"], ordre["r"], ordre["c"]) == (
        "2010", "0.0079", True, False, CLOID)
    if groupe:
        assert envoye[-1]["action"]["grouping"] == "normalTpsl"
        assert ordre["t"] == {"limit": {"tif": "Gtc"}}
        enfant = envoye[-1]["action"]["orders"][1]
        assert (enfant["c"], enfant["r"], enfant["t"]["trigger"]["tpsl"]) == (ENFANT, True, "sl")
    else:
        assert ordre["t"] == {"limit": {"tif": "Ioc"}}
    assert exchange.expires_after is None
    port.cancel(CLOID, COIN)
    assert envoye[-1]["action"]["type"] == "cancelByCloid"
    assert envoye[-1]["expiresAfter"] is None


def test_a_real_exit_after_an_approved_order_carries_no_expiry(reel):
    """Le signataire est partagé : une expiration résiduelle ferait rejeter
    la mise à plat. La sortie part par le chemin gelé, sans elle."""
    port, envoye, exchange = _port_approuve(reel)
    exchange.set_expires_after(1)
    port.place({"cloid": CLOID, "coin": COIN, "side": -1, "qty": 0.0079,
                "reduce_only": True})
    assert envoye[-1]["expiresAfter"] is None
    assert _ordre(envoye)["r"] is True


# ============================================================================
# THE ISOLATED MARGIN (Vincent, 2026-10-08), ON THE REAL OBJECT
# ============================================================================

def test_a_real_isolated_leverage_setting_leaves_as_update_leverage_not_cross(reel):
    """The transport's verb, through the wrapper, on the real `Exchange`: the
    signed action is `updateLeverage`, `isCross` false, the leverage whole,
    the asset resolved by the SDK."""
    from openinterests.research.machine.hl_transport import HyperliquidTransport

    frontiere, envoye, _ = reel
    tx = HyperliquidTransport("testnet", account_address=COMPTE, signer=frontiere)
    assert tx.set_isolated_leverage(COIN, 3) == {"outcome": "accepted"}
    assert envoye[-1]["action"] == {"type": "updateLeverage", "asset": 0, "isCross": False,
                                    "leverage": 3}


def test_the_strict_double_s_update_leverage_has_the_real_sdk_signature():
    """The trader's double cannot be more permissive than the SDK."""
    import inspect

    from hyperliquid.exchange import Exchange

    from tests.momentum_testnet_double import StrictSigner

    def shape(f):
        return [(p.name, p.default) for p in inspect.signature(f).parameters.values()]
    assert shape(StrictSigner.update_leverage) == shape(Exchange.update_leverage)


def test_a_real_modify_carries_the_original_cloid_as_its_target_and_its_own(reel):
    """MODIFY BY CLOID (manual trade mandate §0decies; Testnet trial of 2026-11-08): `batchModify`, each modify naming
    the order by its cloid and keeping it — the SDK calls `.to_raw()` on both, a string would die there."""
    frontiere, envoye, _ = reel
    frontiere.bulk_modify_orders_new([{"oid": CLOID, "order": {
        "coin": COIN, "is_buy": True, "sz": 0.0079, "limit_px": 1270.8, "order_type": {"limit": {"tif": "Gtc"}},
        "reduce_only": False, "cloid": CLOID}}])
    action = envoye[-1]["action"]
    assert action["type"] == "batchModify"
    assert action["modifies"][0]["oid"] == CLOID and action["modifies"][0]["order"]["c"] == CLOID
