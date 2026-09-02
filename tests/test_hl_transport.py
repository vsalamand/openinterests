"""LE TRANSPORT HYPERLIQUID — le réseau, et le secret qui ne sort pas.

Aucun de ces tests ne touche le réseau ni n'a besoin d'une vraie clé. Ce
qu'ils gardent est plus important que la connectivité :

  1. le réseau se DÉCLARE — aucun défaut, et le mainnet exige un
     consentement explicite en plus ;
  2. la clé de l'agent n'apparaît nulle part : ni dans une exception, ni
     dans une représentation, ni dans un attribut, ni dans un rapport ;
  3. le journal d'exécution vit hors de l'arbre que le VPS remet à zéro.

La clé existe déjà (secret `HL_AGENT_KEY`) : rien dans ce dépôt n'en crée,
n'en remplace ni n'en exporte une.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))

from openinterests.research.machine import hl_transport as HL   # noqa: E402

#: Une chaîne qui RESSEMBLE à une clé et n'en est pas une. Elle ne sert
#: qu'à vérifier qu'elle ne ressort nulle part.
FAKE = "0x" + "ab" * 32


# ------------------------------------------------------------- le réseau
def test_the_network_has_NO_default():
    """Un défaut serait la valeur utilisée le jour où quelqu'un oublie de
    la passer. Si ce défaut est le testnet, on croit tester en production ;
    si c'est le mainnet, on envoie de l'argent réel en croyant tester. Les
    deux sont graves, la seconde est irréversible."""
    import inspect
    p = inspect.signature(HL.HyperliquidTransport.__init__).parameters
    assert p["network"].default is inspect.Parameter.empty


def test_an_unknown_network_is_refused():
    with pytest.raises(HL.TransportRefusal, match="ne se devine pas"):
        HL.HyperliquidTransport("prod")


def test_testnet_points_at_the_testnet_endpoint():
    tx = HL.HyperliquidTransport("testnet")
    assert tx.base == "https://api.hyperliquid-testnet.xyz"
    assert "testnet" in tx.base


def test_mainnet_requires_an_explicit_opt_in():
    """Un booléen n'empêche pas une bêtise volontaire ; il empêche
    l'involontaire, qui est celle qui arrive."""
    with pytest.raises(HL.TransportRefusal, match="i_know_this_is_real"):
        HL.HyperliquidTransport("mainnet")
    tx = HL.HyperliquidTransport("mainnet", i_know_this_is_real=True)
    assert tx.base == "https://api.hyperliquid.xyz"


# ------------------------------------------------------------ le secret

def test_no_key_means_a_refusal_that_does_not_contain_a_key(monkeypatch):
    monkeypatch.delenv(HL.KEY_ENV, raising=False)
    tx = HL.HyperliquidTransport("testnet", account_address="0x1")
    with pytest.raises(HL.TransportRefusal) as e:
        tx.agent_address()
    assert "absent" in str(e.value)
    assert "aucune clé n'est créée" in str(e.value).lower() \
        or "existe déjà" in str(e.value)


def test_the_key_never_appears_in_the_object(monkeypatch):
    """Ni attribut, ni représentation. Un objet qui porte le secret finit
    par l'imprimer — dans une trace, un debug, un rapport."""
    monkeypatch.setenv(HL.KEY_ENV, FAKE)
    tx = HL.HyperliquidTransport("testnet", account_address="0xabc")
    assert FAKE not in repr(tx)
    assert FAKE not in json.dumps(
        {k: str(v) for k, v in vars(tx).items()})


def test_a_leaked_key_is_redacted_from_anything_that_goes_out(monkeypatch):
    """Le filet de sécurité, pour ce qu'on ne contrôle pas : la trace
    d'exception d'une bibliothèque tierce. On ne compte pas dessus — on
    compte sur le fait de ne jamais mettre la clé dans un message — mais
    un filet qui ne sert jamais ne coûte rien."""
    monkeypatch.setenv(HL.KEY_ENV, FAKE)
    assert FAKE not in HL._redact(f"erreur avec {FAKE} dedans")
    assert "[CLÉ MASQUÉE]" in HL._redact(f"erreur avec {FAKE} dedans")


def test_only_the_public_address_is_derived_from_the_key(monkeypatch):
    """C'est la seule information dont la vérification a besoin :
    confirmer que l'agent qui signera est celui que le compte a autorisé.
    La clé, elle, ne quitte jamais le processus."""
    # F5.3 — PLUS D'`importorskip`. Un contrôle qui se saute dans
    # l'environnement du gate n'y garde rien : `eth-account` est
    # désormais une dépendance déclarée de la suite (pyproject/CI), donc
    # ce test tourne partout où le gate juge.
    import eth_account          # noqa: F401 — dépendance déclarée
    monkeypatch.setenv(HL.KEY_ENV, FAKE)
    tx = HL.HyperliquidTransport("testnet", account_address="0xabc")
    addr = tx.agent_address()
    assert addr.startswith("0x") and len(addr) == 42
    assert addr.lower() != FAKE.lower()
    assert FAKE[2:] not in addr


def test_verifying_the_agent_without_an_account_address_is_refused(
        monkeypatch):
    """« L'agent est autorisé » ne se vérifie contre rien sans le compte
    auquel il est censé être rattaché."""
    monkeypatch.setenv(HL.KEY_ENV, FAKE)
    monkeypatch.delenv(HL.ACCOUNT_ENV, raising=False)
    tx = HL.HyperliquidTransport("testnet")
    with pytest.raises(HL.TransportRefusal, match="adresse du compte"):
        tx.authorized_agents()


# ------------------------------------------------- le journal durable

def test_a_rejected_order_hidden_under_an_ok_status_is_seen_as_REJECTED():
    """LE CONSTAT QUI TOUCHE L'ARGENT. Hyperliquid répond `status: ok` au
    niveau de la REQUÊTE même quand l'ordre a été refusé ; le refus réel
    est niché dans `response.data.statuses[i].error`. Tester le statut de
    surface faisait revenir un ordre REJETÉ comme un succès, et
    l'exécuteur le croyait soumis alors qu'il n'avait jamais existé."""
    res = {"status": "ok", "response": {"data": {"statuses": [
        {"error": "Insufficient margin to place order."}]}}}
    assert HL.hl_error(res) == "Insufficient margin to place order."


def test_a_genuinely_filled_order_reports_no_error():
    res = {"status": "ok", "response": {"data": {"statuses": [
        {"filled": {"totalSz": "1.0", "avgPx": "63000"}}]}}}
    assert HL.hl_error(res) is None


def test_a_request_level_failure_is_still_caught():
    assert HL.hl_error({"status": "err", "response": "bad nonce"}) is not None


def test_a_response_that_is_not_even_a_dict_is_an_error():
    """Fail-closed : ce qu'on ne sait pas lire n'est pas un succès."""
    assert HL.hl_error("ok") is not None
    assert HL.hl_error(None) is not None


def test_an_error_never_leaks_the_key(monkeypatch):
    monkeypatch.setenv(HL.KEY_ENV, FAKE)
    assert FAKE not in HL.hl_error({"status": "err", "why": FAKE})


class _BrokenSDK:
    def withdraw_from_bridge(self, *a, **k):
        raise TypeError("withdraw_from_bridge() got an unexpected keyword")


class _NetworkDownSDK:
    def withdraw_from_bridge(self, *a, **k):
        raise ConnectionError("connexion perdue")


def test_F2_cancel_turns_a_network_failure_into_an_indeterminate_state():
    """F2.4 — le même événement physique (appel exchange, pas de réponse)
    était traité de deux façons selon la méthode : `place` en faisait un
    état indéterminé, `cancel` laissait remonter l'exception brute du SDK."""
    tx = HL.HyperliquidTransport("testnet", account_address="0xabc")

    class _Down:
        def cancel_by_cloid(self, cid):
            raise ConnectionError("coupure")

    tx._exchange = _Down()
    with pytest.raises(HL.TransportRefusal, match="sans réponse"):
        tx.cancel("0xdead")


class _SDKSpy:
    """Faux SDK Hyperliquid qui enregistre les kwargs REÇUS.

    L'ORACLE MANQUANT, TROUVÉ PAR L'ARTEFACT DE MUTATION. Le test F2 du
    fichier voisin espionne l'interface `Exchange`, donc ce que
    l'EXÉCUTEUR passe au transport. Retirer `reduce_only` de l'appel SDK
    dans `hl_transport.place` ne le faisait pas broncher : la frontière la
    plus coûteuse — celle où l'ordre part vraiment — n'avait aucun oracle.
    """

    def __init__(self):
        self.calls = []

    def market_open(self, coin, is_buy, sz, px, slippage, **kw):
        self.calls.append({"m": "market_open", "coin": coin,
                           "is_buy": is_buy, "sz": sz, **kw})
        return {"status": "ok", "response": {"data": {"statuses": [{}]}}}

    def order(self, coin, is_buy, sz, px, kind, **kw):
        self.calls.append({"m": "order", "coin": coin, "is_buy": is_buy,
                           "sz": sz, "kind": kind, **kw})
        return {"status": "ok", "response": {"data": {"statuses": [{}]}}}


def test_F2_reduce_only_and_side_REACH_the_sdk():
    """F2.1 et F2.2 à la frontière qui compte.

    `reduce_only` n'était jamais transmis au SDK : une FERMETURE partait
    comme une ouverture en sens inverse, donc doublait l'exposition au
    lieu de la solder. Et le sens du stop était déduit d'un défaut plutôt
    que fourni par l'appelant.
    """
    tx = HL.HyperliquidTransport("testnet", account_address="0xabc")
    sdk = _SDKSpy()
    tx._exchange = sdk

    tx.place({"cloid": "0x1", "coin": "BTC", "side": 1, "sz": 2.0,
              "reduce_only": False})
    tx.place({"cloid": "0x2", "coin": "BTC", "side": -1, "sz": 2.0,
              "reduce_only": True})
    tx.place({"cloid": "0x3", "coin": "BTC", "side": -1, "sz": 2.0,
              "trigger_px": 50000.0, "kind": "stop"})

    ouverture, fermeture, stop = sdk.calls
    assert ouverture["is_buy"] is True and ouverture["reduce_only"] is False
    assert fermeture["is_buy"] is False and fermeture["reduce_only"] is True
    # Le stop d'un long VEND, et il réduit.
    assert stop["m"] == "order" and stop["is_buy"] is False
    assert stop["reduce_only"] is True
    # L'identifiant client atteint le SDK sur les trois chemins.
    assert [c["cloid"] for c in sdk.calls] == ["0x1", "0x2", "0x3"]


def test_F2_a_short_stop_reaches_the_sdk_as_a_buy():
    tx = HL.HyperliquidTransport("testnet", account_address="0xabc")
    sdk = _SDKSpy()
    tx._exchange = sdk
    tx.place({"cloid": "0x9", "coin": "BTC", "side": 1, "sz": 1.0,
              "trigger_px": 70000.0, "kind": "stop"})
    assert sdk.calls[0]["is_buy"] is True and sdk.calls[0]["reduce_only"]


# ============ F7 — LES OBSERVABLES DE DÉPLOIEMENT (mandat 2026-09-02) =====


def test_F4_3_a_BROKEN_withdrawal_call_is_not_a_refusal_by_the_exchange():
    """F4.3 — la classification des exceptions du retrait.

    Ce contrôle réussit quand l'ACTION échoue : un retrait qui passerait
    signifierait qu'une clé tournant sur un VPS peut vider le compte.
    D'où le piège : si TOUTE exception vaut « refusé », alors un bug
    d'APPEL de notre côté — mauvais mot-clé, signature changée par une
    montée de version du SDK — se lit comme une sécurité qui fonctionne.
    Le contrôle le mieux noté serait celui qui n'appelle rien.

    Ces assertions vivaient dans le test de la porte pré-live. La porte
    part dans une autre livraison ; la propriété, elle, est celle de
    `hl_transport`, et un code ne voyage pas sans la preuve qui le tient.
    """
    tx = HL.HyperliquidTransport("testnet", account_address="0xabc")
    tx._exchange = _BrokenSDK()
    with pytest.raises(HL.TransportRefusal, match="INVALIDE"):
        tx.withdrawal_is_refused()
    # …mais une panne réseau, elle, EST un refus recevable.
    tx._exchange = _NetworkDownSDK()
    assert tx.withdrawal_is_refused()["withdrawal_refused"] is True
