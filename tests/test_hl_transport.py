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
    eth = pytest.importorskip("eth_account",
                              reason="eth-account n'est installé que là où "
                                     "la porte pré-live tourne")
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
    """Contrôle 7. L'horloge ne part que si les six autres sont verts :
    la faire partir quand même reviendrait à compter sept jours de quelque
    chose qu'on n'a pas vérifié."""
    monkeypatch.setenv("OI_EXECUTOR_DIR", str(tmp_path))
    for mod in list(sys.modules):
        if mod == "prelive_gate":
            del sys.modules[mod]
    import prelive_gate as PG
    checks = [PG._ok("faux", False)]
    all_ok = all(c["passed"] for c in checks)
    seven = PG._ok("7. départ des 7 jours de testnet", all_ok,
                   testnet_start_ts=None if not all_ok else 1)
    assert seven["passed"] is False and seven["testnet_start_ts"] is None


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
