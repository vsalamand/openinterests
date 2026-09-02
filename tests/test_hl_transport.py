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

import inspect
import json
import re
import subprocess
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

def test_the_executor_journal_lives_OUTSIDE_the_git_tree(monkeypatch,
                                                         tmp_path):
    """Le VPS fait `git reset --hard` à chaque exécution. Un journal dans
    l'arbre disparaîtrait au déploiement suivant — c'est-à-dire exactement
    quand on aurait besoin de savoir ce qui était ouvert."""
    monkeypatch.setenv("OI_EXECUTOR_DIR", str(tmp_path / "durable"))
    for mod in list(sys.modules):
        if mod == "prelive_gate":
            del sys.modules[mod]
    import prelive_gate as PG
    assert not str(PG.JOURNAL.resolve()).startswith(str(REPO.resolve()))
    r = PG.check_4_durable_journal()
    assert r["passed"] and r["inside_git_tree"] is False


def test_a_journal_inside_the_repo_FAILS_check_four(monkeypatch):
    monkeypatch.setenv("OI_EXECUTOR_DIR", str(REPO / "data"))
    for mod in list(sys.modules):
        if mod == "prelive_gate":
            del sys.modules[mod]
    import prelive_gate as PG
    r = PG.check_4_durable_journal()
    assert r["passed"] is False and r["inside_git_tree"] is True


# --------------------------------------------------- la porte elle-même

def test_the_gate_refuses_to_start_the_clock_if_any_check_failed(tmp_path,
                                                                monkeypatch):
    """Contrôle 7, par la VRAIE orchestration.

    La version précédente recalculait `all_ok` elle-même à partir d'une
    liste fabriquée sur place, puis le passait à `_ok` : aucune fonction
    d'agrégation réelle n'était appelée, donc un oubli dans la logique —
    par exemple ne plus regarder l'un des six contrôles — serait resté
    vert. Constat du gate QA, 2026-09-02."""
    monkeypatch.setenv("OI_EXECUTOR_DIR", str(tmp_path))
    for mod in list(sys.modules):
        if mod == "prelive_gate":
            del sys.modules[mod]
    import prelive_gate as PG
    six = [PG._ok(f"{i}. contrôle", True) for i in range(1, 7)]
    out = PG.decide(six, 1000, "abc123")
    assert out[-1]["passed"] is True
    assert out[-1]["testnet_start_ts"] == 1000
    assert out[-1]["commit"] == "abc123"
    # Un SEUL échec, n'importe lequel, et l'horloge ne part pas.
    for k in range(6):
        broken = [PG._ok(f"{i}. contrôle", i != k + 1) for i in range(1, 7)]
        seven = PG.decide(broken, 1000, "abc123")[-1]
        assert seven["passed"] is False
        assert seven["testnet_start_ts"] is None


def test_a_transport_refusal_still_writes_a_report_for_THIS_run(tmp_path,
                                                                monkeypatch):
    """Sans ça, l'étape « rapatrier le rapport » (`if: always()`) publiait
    le fichier du run PRÉCÉDENT — potentiellement `all_passed: true` —
    comme s'il décrivait le run en cours. Un lecteur qui se fie au rapport
    plutôt qu'au statut CI verrait une porte franchie qui ne l'a jamais
    été. Constat du gate QA."""
    import json
    monkeypatch.setenv("OI_EXECUTOR_DIR", str(tmp_path))
    for mod in list(sys.modules):
        if mod == "prelive_gate":
            del sys.modules[mod]
    import prelive_gate as PG
    report = tmp_path / "PRELIVE-GATE.json"
    report.write_text(json.dumps({"all_passed": True}), encoding="utf-8")
    monkeypatch.setattr(PG, "REPORT", report)
    PG._write_report([PG._ok("0. montage du transport", False,
                             error="pas de clé")], 1000, "")
    now = json.loads(report.read_text(encoding="utf-8"))
    assert now["all_passed"] is False
    assert now["checks"][0]["check"].startswith("0.")


def test_check_four_WRITES_and_READS_rather_than_asking_permission(
        tmp_path, monkeypatch):
    """Une permission n'est pas une écriture. `os.access` laissait passer
    un montage qui répond « inscriptible » sans rien persister — quota,
    montage réseau, système en lecture-écriture apparente. C'est le défaut
    « invocation sans effet » que cette porte prétend exclure."""
    monkeypatch.setenv("OI_EXECUTOR_DIR", str(tmp_path / "durable"))
    for mod in list(sys.modules):
        if mod == "prelive_gate":
            del sys.modules[mod]
    import prelive_gate as PG
    r = PG.check_4_durable_journal()
    assert r["passed"] and r["write_read_verified"] is True
    # Et aucun marqueur ne reste derrière.
    assert not list((tmp_path / "durable").glob(".prelive-probe-*"))


def test_an_unrunnable_check_counts_as_FAILED_never_as_skipped(tmp_path,
                                                               monkeypatch):
    """Une porte qui laisse passer ce qu'elle n'a pas pu juger n'est pas
    une porte."""
    monkeypatch.setenv("OI_EXECUTOR_DIR", "/proc/impossible/durable")
    for mod in list(sys.modules):
        if mod == "prelive_gate":
            del sys.modules[mod]
    import prelive_gate as PG
    r = PG.check_4_durable_journal()
    assert r["passed"] is False


# ========== constats du gate QA (2026-09-02) — le statut niché ==========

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


def test_F4_prelive_gate_across_every_surface(tmp_path, monkeypatch):
    """F4 — SES QUATRE SURFACES.

    F4.1 `check_5` échoue à vide · F4.2 `check_6` mesure le delta et finit
    à plat · F4.3 `check_3` classe les exceptions · F4.4 le rapport est
    invalidé avant tout.
    """
    monkeypatch.setenv("OI_EXECUTOR_DIR", str(tmp_path / "d"))
    for m in list(sys.modules):
        if m == "prelive_gate":
            del sys.modules[m]
    import prelive_gate as PG

    # F4.1 : journal vide -> aucun coin bloqué -> la propriété n'a pas pu
    # être prouvée -> ÉCHEC, pas succès.
    r5 = PG.check_5_restart(_FlatExchange())
    assert r5["passed"] is False and "ne peut pas être prouvée" in r5["why"]

    # F4.3 : une erreur d'APPEL n'est pas un refus de l'exchange.
    tx = HL.HyperliquidTransport("testnet", account_address="0xabc")
    tx._exchange = _BrokenSDK()
    with pytest.raises(HL.TransportRefusal, match="INVALIDE"):
        tx.withdrawal_is_refused()
    # …mais une panne réseau, elle, EST un refus recevable.
    tx._exchange = _NetworkDownSDK()
    assert tx.withdrawal_is_refused()["withdrawal_refused"] is True

    # Le contrat openOrders/cloid n'est pas prouvé : la porte le dit.
    r8 = PG.check_8_cloid_contract()
    assert r8["passed"] is False and "fixture testnet absente" in r8["why"]


class _FlatExchange(HL.HyperliquidTransport):
    def __init__(self):
        self.network, self.base, self.account_address = "testnet", "", "0x"
        self._exchange = None

    def open_orders(self):
        return []

    def positions(self):
        return []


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

def _gate():
    """La porte, rechargée : les tests la reconfigurent par module."""
    sys.modules.pop("prelive_gate", None)
    import prelive_gate as PG
    return PG


def test_F7_deployment_observables_across_every_surface(tmp_path,
                                                        monkeypatch):
    """F7 ne se prouve pas par relecture de diff : « la porte ne déplace
    pas la tête de l'arbre des crons » est une propriété D'EXÉCUTION. Le
    contrôle 9 la rend observable — et échoue tant qu'elle ne l'est pas.

    Surfaces : F7.1 arbre propre · tête des crons avant/après ·
    F7.2 SDK réellement chargé face à l'épingle.
    """
    G = _gate()
    cron = tmp_path / "openinterests"
    subprocess.run(["git", "init", "-q", str(cron)], check=True)
    (cron / "f").write_text("x")
    subprocess.run(["git", "-C", str(cron), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(cron), "-c", "user.email=t@t",
                    "-c", "user.name=t", "commit", "-qm", "un"], check=True)
    monkeypatch.setattr(G, "CRON_TREE", cron)
    head = G.tree_head(cron)
    assert re.fullmatch(r"[0-9a-f]{40}", head)

    # a) nominal : arbre distinct, tête immobile, SDK à l'épingle
    monkeypatch.setattr(G, "loaded_sdk", lambda: {"version": "9.9.9",
                                                  "path": "/x/hyperliquid"})
    monkeypatch.setattr(G, "pinned_sdk", lambda: "9.9.9")
    c = G.check_9_deployment(head)
    assert c["passed"]
    assert c["cron_head_before"] == c["cron_head_after"] == head
    assert c["gate_tree"] != c["cron_tree"]
    assert c["sdk_version"] == "9.9.9"

    # b) la tête des crons a BOUGÉ pendant la porte
    (cron / "f").write_text("y")
    subprocess.run(["git", "-C", str(cron), "-c", "user.email=t@t",
                    "-c", "user.name=t", "commit", "-qam", "deux"],
                   check=True)
    moved = G.check_9_deployment(head)
    assert moved["passed"] is False and "BOUGÉ" in moved["why"]
    assert moved["cron_head_after"] != head

    # c) tête ILLISIBLE : jamais « immobile » par défaut
    blind = G.check_9_deployment("ILLISIBLE: pas un dépôt")
    assert blind["passed"] is False and "illisible" in blind["why"]
    assert blind["cron_head_unmoved"] is False

    # d) le SDK chargé n'est pas l'épingle : ce qui signe n'est pas ce
    #    qui est déclaré
    monkeypatch.setattr(G, "loaded_sdk", lambda: {"version": "0.1.0",
                                                  "path": "/x"})
    bad = G.check_9_deployment(G.tree_head(cron))
    assert bad["passed"] is False and "épingle" in bad["why"]

    # e) SDK absent
    monkeypatch.setattr(G, "loaded_sdk",
                        lambda: {"version": None, "path": None,
                                 "error": "ModuleNotFoundError"})
    assert G.check_9_deployment(G.tree_head(cron))["passed"] is False

    # f) la porte tourne DANS l'arbre des crons — le défaut F7.1 lui-même
    monkeypatch.setattr(G, "loaded_sdk", lambda: {"version": "9.9.9",
                                                  "path": "/x"})
    monkeypatch.setattr(G, "REPO", cron)
    same = G.check_9_deployment(G.tree_head(cron))
    assert same["passed"] is False and "arbre des crons" in same["why"]


def test_F7_the_pinned_sdk_is_read_from_the_deployment_requirements():
    """L'épingle lue est celle que le VPS installe, pas une constante."""
    G = _gate()
    assert G.pinned_sdk() == "0.19.0"
    assert "hyperliquid-python-sdk==0.19.0" in (
        G.REQUIREMENTS.read_text(encoding="utf-8"))


def test_F7_an_unreadable_tree_says_so_instead_of_returning_empty(tmp_path):
    G = _gate()
    assert G.tree_head(tmp_path / "nulle-part").startswith("ILLISIBLE")


def test_F4_a_missing_cloid_fixture_no_longer_blames_durable_storage():
    """Un échec doit nommer SA cause. Le garde de 5/6 lisait `checks[-1]`,
    devenu le contrôle 8 : une fixture manquante faisait sauter 5 et 6 en
    invoquant un « stockage durable indisponible » sans rapport, ce qui
    envoie chercher la panne au mauvais endroit."""
    G = _gate()
    src = inspect.getsource(G.main)
    assert 'if durable["passed"]:' in src
    assert 'if checks[-1]["passed"]:' not in src
