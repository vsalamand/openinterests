"""CONSOMMER UN ACCORD UNE SEULE FOIS — rattaché au journal d'exécution.

Brief `docs/history/tranches/2026-09-15-l4c2-consommer-une-fois.md`.

Les registres sont écrits par les vrais écrivains, le journal L1 par le
vrai `Journal`, et les consommateurs concurrents sont de vrais processus :
un double de verrou prouverait notre idée du verrou, pas le verrou.
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from openinterests.research.machine import execution
from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import consumable as CO
from openinterests.research.machine.l4 import consumption as CS
from openinterests.research.machine.l4 import recording as REC
from openinterests.research.machine.l4 import registry as R
from tests.test_l4_consumable import ID, QUAND, _decider, _fiche, _proposer
from tests.l4_verrou import (FIN_DE_COURSE, attendre_borne,
                             attendre_tous_bornes, construction_bornee)

SECOND = Path(__file__).resolve().parent / "l4_second_consumer.py"
COIN, CLOID = "BTC", "0x" + "c" * 32


def _chemins(tmp_path):
    racine = tmp_path / "registres"
    return (racine / "intentions.jsonl", racine / "decisions.jsonl",
            racine / "execution.jsonl")


def _journal_l1(chemin, *lignes) -> None:
    """Le journal L1 écrit par le VRAI `Journal`. Une ligne `unblock` par
    défaut : un journal vide n'est pas un journal absent."""
    journal = execution.Journal(chemin)
    for ligne in (lignes or ({"event": "unblock"},)):
        journal.append(ligne)


def _accord(tmp_path, *, l1=None) -> None:
    ci, cd, cj = _chemins(tmp_path)
    _proposer(ci, _fiche(coin=COIN, cloid=CLOID))
    _decider(cd)
    if l1 is not False:
        _journal_l1(cj, *(l1 or ()))


def _consommateur(tmp_path) -> CS.Consumer:
    ci, cd, cj = _chemins(tmp_path)
    return CS.Consumer(ci, decisions_path=cd, journal_path=cj,
                       now=lambda: QUAND)


def _consommees(chemin) -> list:
    return [l for l in R.read(chemin)["lines"] if l.get("event") == "consommée"]


# ============================================================================
# LE CONTRÔLE, ET CE QUE PORTE LA LIGNE
# ============================================================================

def test_a_consumable_agreement_is_consumed_once(tmp_path):
    """SANS CE TEST, un consommateur qui refuserait tout passerait toutes
    les autres scènes."""
    _accord(tmp_path)
    consommateur = _consommateur(tmp_path)
    try:
        ligne = consommateur.consume(ID)
        assert ligne["event"] == "consommée"
        assert len(_consommees(consommateur.path)) == 1
        assert consommateur.broken is None
    finally:
        consommateur.close()


def test_the_consumed_line_binds_the_fiche_the_decision_and_the_publication(
        tmp_path):
    _accord(tmp_path)
    ci, cd, _ = _chemins(tmp_path)
    decisions = R.read(cd)["lines"]
    decision = next(l for l in decisions if l["event"] == "approuvée")
    publication = next(l for l in decisions if l["event"] == "publiée")
    consommateur = _consommateur(tmp_path)
    try:
        ligne = consommateur.consume(ID)
    finally:
        consommateur.close()
    fiche = _fiche(coin=COIN, cloid=CLOID)
    assert ligne["hash"] == fiche["hash"] and ligne["cloid"] == CLOID
    assert ligne["nonce"] == decision["nonce"]
    assert ligne["decision_sha256"] == decision["sha"]
    assert ligne["publication_sha256"] == publication["sha"]


# ============================================================================
# RATTACHÉE AU JOURNAL D'EXÉCUTION
# ============================================================================

def test_the_consumption_carries_the_execution_journal_anchor(tmp_path):
    """Nombre de lignes et empreinte du préfixe À CET INSTANT
    (§2quinquies.4)."""
    _accord(tmp_path, l1=({"event": "unblock"}, {"event": "block"},
                          {"event": "unblock"}))
    _, _, cj = _chemins(tmp_path)
    brut = cj.read_bytes()
    consommateur = _consommateur(tmp_path)
    try:
        ancrage = consommateur.consume(ID)["ancrage_l1"]
    finally:
        consommateur.close()
    assert ancrage == {"lignes": 3,
                       "empreinte": hashlib.sha256(brut).hexdigest()}


def test_a_later_journal_prolongs_the_anchor(tmp_path):
    """CE QUI SERVIRA À ÉTABLIR UN NON-ENVOI (§2quinquies.5.4) : le journal
    qui a continué porte encore, sur le même nombre de lignes, la même
    empreinte de préfixe."""
    _accord(tmp_path)
    _, _, cj = _chemins(tmp_path)
    consommateur = _consommateur(tmp_path)
    try:
        ancrage = consommateur.consume(ID)["ancrage_l1"]
    finally:
        consommateur.close()
    execution.Journal(cj).append({"event": "block"})
    prolonge = cj.read_bytes()
    prefixe = b"".join(prolonge.splitlines(keepends=True)[:ancrage["lignes"]])
    assert hashlib.sha256(prefixe).hexdigest() == ancrage["empreinte"]


@pytest.mark.parametrize("etat,attendu", [
    ("absent", "absent"),
    ("tronque", "fin tronquée"),
    ("illisible", "illisible"),
], ids=["absent", "fin-tronquee", "illisible"])
def test_an_execution_journal_that_cannot_be_read_is_not_anchored(
        tmp_path, etat, attendu):
    """ON NE RATTACHE PAS UN ACCORD À UN ÉTAT QU'ON NE SAIT PAS LIRE — et
    le journal n'est pas réparé pour autant."""
    _accord(tmp_path, l1=False)
    _, _, cj = _chemins(tmp_path)
    if etat != "absent":
        _journal_l1(cj)
        with cj.open("a", encoding="utf-8") as flux:
            flux.write('{"event": "tar' if etat == "tronque" else "pas du json\n")
    avant = cj.read_bytes() if cj.exists() else None
    consommateur = _consommateur(tmp_path)
    try:
        with pytest.raises(ExecutionRefusal, match=attendu):
            consommateur.consume(ID)
        assert _consommees(consommateur.path) == []
    finally:
        consommateur.close()
    assert (cj.read_bytes() if cj.exists() else None) == avant


def test_a_target_already_carrying_the_cloid_is_an_incident(tmp_path):
    _accord(tmp_path, l1=({"event": "unblock"},
                          {"event": "target", "cloid": CLOID, "coin": COIN,
                           "side": 1, "qty": 1.0, "boundary": 1,
                           "intent": "open", "reduce_only": False},
                          {"event": "closed", "cloid": CLOID,
                           "reason": "rejected"}))
    consommateur = _consommateur(tmp_path)
    try:
        with pytest.raises(ExecutionRefusal, match="porte déjà le cloid"):
            consommateur.consume(ID)
        assert _consommees(consommateur.path) == []
    finally:
        consommateur.close()


def _ordre(cloid, *, fill=False, clos=False) -> tuple:
    lignes = [{"event": "target", "cloid": cloid, "coin": COIN, "side": 1,
               "qty": 1.0, "boundary": 1, "intent": "open",
               "reduce_only": False}]
    if fill:
        lignes += [{"event": "ack", "cloid": cloid, "coin": COIN, "oid": 7},
                   {"event": "fill", "cloid": cloid, "coin": COIN, "qty": 1.0}]
    if clos:
        lignes.append({"event": "closed", "cloid": cloid, "reason": "filled"})
    return tuple(lignes)


@pytest.mark.parametrize("l1,attendu", [
    (({"event": "unblock"}, *_ordre("0xautre", fill=True, clos=True)),
     "position non nulle"),
    (({"event": "unblock"}, *_ordre("0xautre")), "ordre non clos"),
    (({"event": "unblock"}, {"event": "undetermined", "coin": COIN}),
     "indéterminée"),
], ids=["position", "ordre-ouvert", "indetermine"])
def test_the_coin_must_be_flat_and_quiet(tmp_path, l1, attendu):
    """Position nulle, aucun ordre non clos sur le coin (§2quinquies.4), et
    aucune consommation ne résout un inconnu (§2quinquies.1.5)."""
    _accord(tmp_path, l1=l1)
    consommateur = _consommateur(tmp_path)
    try:
        with pytest.raises(ExecutionRefusal, match=attendu):
            consommateur.consume(ID)
        assert _consommees(consommateur.path) == []
    finally:
        consommateur.close()


def test_another_coin_does_not_block_the_consumption(tmp_path):
    """LE CONTRE-TEST : les conditions portent sur le coin de la fiche, pas
    sur tout le compte."""
    autre = [dict(l, coin="ETH") for l in _ordre("0xeth", fill=True)]
    _accord(tmp_path, l1=({"event": "unblock"}, *autre))
    consommateur = _consommateur(tmp_path)
    try:
        assert consommateur.consume(ID)["event"] == "consommée"
    finally:
        consommateur.close()


# ============================================================================
# UNE SEULE FOIS
# ============================================================================

def test_a_refused_judgement_writes_nothing(tmp_path):
    ci, cd, cj = _chemins(tmp_path)
    _proposer(ci, _fiche(coin=COIN, cloid=CLOID))
    _decider(cd, publier=False)
    _journal_l1(cj)
    avant = ci.read_bytes()
    consommateur = _consommateur(tmp_path)
    try:
        with pytest.raises(ExecutionRefusal,
                           match="aucune publication concordante"):
            consommateur.consume(ID)
    finally:
        consommateur.close()
    assert ci.read_bytes() == avant


def test_the_same_consumer_never_consumes_twice(tmp_path):
    _accord(tmp_path)
    consommateur = _consommateur(tmp_path)
    try:
        consommateur.consume(ID)
        with pytest.raises(ExecutionRefusal, match="déjà terminale"):
            consommateur.consume(ID)
        assert len(_consommees(consommateur.path)) == 1
    finally:
        consommateur.close()


def test_a_consumption_is_never_replayed_after_a_restart(tmp_path):
    """JAMAIS REJOUÉE, Y COMPRIS APRÈS UN REDÉMARRAGE (§2quinquies.1.4)."""
    _accord(tmp_path)
    premier = _consommateur(tmp_path)
    premier.consume(ID)
    premier.close()
    second = _consommateur(tmp_path)
    try:
        with pytest.raises(ExecutionRefusal, match="déjà terminale"):
            second.consume(ID)
        assert len(_consommees(second.path)) == 1
    finally:
        second.close()


def test_a_second_consumer_in_the_same_process_does_not_start(tmp_path):
    """DANS LE MÊME PROCESSUS, ET BORNÉ.

    Sous la mutation « le verrou attend son tour », cette construction
    bloquait le processus de test SANS BORNE : la suite portée dépassait
    900 s et deux campagnes se sont arrêtées indéterminées. Elle passe
    maintenant par `construction_bornee`, qui libère le premier consommateur
    pour débloquer le fil et fait échouer la scène.
    """
    _accord(tmp_path)
    premier = _consommateur(tmp_path)
    try:
        refus = construction_bornee(lambda: _consommateur(tmp_path),
                                    premier.close)
        assert isinstance(refus, ExecutionRefusal), refus
        assert "seconde instance" in str(refus)
    finally:
        premier.close()


def _lancer(tmp_path, signal=None):
    ci, cd, cj = _chemins(tmp_path)
    argv = [sys.executable, str(SECOND), str(ci), str(cd), str(cj), ID, QUAND]
    if signal is not None:
        argv.append(str(signal))
    return subprocess.Popen(argv, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)



def test_a_consumer_in_another_process_does_not_start(tmp_path):
    """LE VERROU, PROUVÉ PAR UN AUTRE PROCESSUS : tant que le premier vit,
    le second ne démarre pas, et il ne consomme rien."""
    _accord(tmp_path)
    premier = _consommateur(tmp_path)
    try:
        fin = attendre_borne(_lancer(tmp_path))
        assert fin.returncode == 3, fin.stderr
        assert _consommees(premier.path) == []
    finally:
        premier.close()


@pytest.mark.parametrize("tour", range(5))
def test_two_concurrent_consumers_consume_once(tmp_path, tour):
    """DEUX PROCESSUS, UNE SEULE CONSOMMATION.

    Les deux attendent le même signal puis démarrent ensemble. L'un
    consomme ; l'autre est refusé soit au verrou (3), soit — s'il arrive
    après que le premier l'a rendu — par la ligne `consommée` relue (5).
    Jamais deux lignes. Cinq tours, pour croiser les ordonnancements.
    """
    _accord(tmp_path)
    signal = tmp_path / "go"
    processus = [_lancer(tmp_path, signal) for _ in range(2)]
    signal.write_text("go", encoding="utf-8")
    codes = [(fin.returncode, fin.stderr.strip()[-120:])
             for fin in attendre_tous_bornes(processus, borne=FIN_DE_COURSE)]
    assert sorted(c for c, _ in codes)[0] == 0, codes
    assert sorted(c for c, _ in codes)[1] in (3, 5), codes
    ci, _, _ = _chemins(tmp_path)
    assert len(_consommees(ci)) == 1, "deux consommations pour un accord"


# ============================================================================
# LA DISCIPLINE DE RUPTURE
# ============================================================================

def test_a_failed_consumption_write_breaks_the_consumer_and_keeps_the_lock(
        tmp_path, monkeypatch):
    """ON NE DÉDUIT RIEN DE L'EXCEPTION. Le consommateur s'arrête, l'erreur
    remonte inchangée, et il ne rend pas son verrou."""
    _accord(tmp_path)
    consommateur = _consommateur(tmp_path)
    try:
        monkeypatch.setattr(R, "write_durably",
                            lambda *a, **k: (_ for _ in ()).throw(
                                OSError("disque plein")))
        with pytest.raises(OSError, match="disque plein"):
            consommateur.consume(ID)
        monkeypatch.undo()
        assert "écriture de la consommation" in consommateur.broken
        with pytest.raises(ExecutionRefusal, match="écrivain brisé"):
            consommateur.consume(ID)
        consommateur.close()                 # … sans effet : il est brisé
        fin = attendre_borne(_lancer(tmp_path))
        assert fin.returncode == 3, fin.stderr
    finally:
        consommateur._writer.close()


# ============================================================================
# CE QUI N'EST NI RECOPIÉ NI EXPOSÉ
# ============================================================================

def test_the_break_the_judgement_and_the_l1_reads_are_shared():
    """UNE SEULE DÉFINITION DE CHAQUE. La discipline de rupture vient de
    `HaltingWriter`, le jugement de `consumable.py`, les lectures du
    journal de L1."""
    assert issubclass(CS.Consumer, REC.HaltingWriter)
    assert issubclass(REC.Recorder, REC.HaltingWriter)
    for nom in ("_refuse_si_brise", "close", "broken", "path"):
        assert nom not in CS.Consumer.__dict__, nom
    assert CS.juger is CO.juger
    assert CS.Journal is execution.Journal
    assert CS.rebuild is execution.rebuild
    assert CS.exposure is execution.exposure
    assert CS._EPS is execution._EPS


def test_the_consumer_has_no_public_direct_write_path(tmp_path):
    _accord(tmp_path)
    consommateur = _consommateur(tmp_path)
    try:
        publics = {n for n in dir(consommateur) if not n.startswith("_")}
        assert publics == {"consume", "close", "broken", "path"}
    finally:
        consommateur.close()


def test_no_clock_is_ever_read():
    """LE TEMPS EST FOURNI."""
    source = Path(CS.__file__).read_text(encoding="utf-8")
    for horloge in ("import time", "datetime", "time.time", "time.monotonic"):
        assert horloge not in source, horloge


def test_a_reconciled_round_trip_frees_the_coin_for_the_next_trade(tmp_path):
    """MOMENTUM TESTNET (Vincent, 2026-10-02) : un nouveau trade sur le
    contrat est possible une fois la sortie et les ordres CONFIRMÉS. Un
    ordre que la réconciliation a rapproché d'une issue terminale ne vit
    plus ; seul un ordre encore en vol bloque."""
    entree = [*_ordre("0xentree", fill=True),
              {"event": "reconciled", "cloid": "0xentree", "coin": COIN}]
    sortie = [{"event": "target", "cloid": "0xsortie", "coin": COIN,
               "side": -1, "qty": 1.0, "boundary": 2, "intent": "close",
               "reduce_only": True},
              {"event": "ack", "cloid": "0xsortie", "coin": COIN, "oid": 8},
              {"event": "fill", "cloid": "0xsortie", "coin": COIN,
               "qty": 1.0},
              {"event": "reconciled", "cloid": "0xsortie", "coin": COIN}]
    _accord(tmp_path, l1=({"event": "unblock"}, *entree, *sortie))
    consommateur = _consommateur(tmp_path)
    try:
        assert consommateur.consume(ID)["event"] == "consommée"
    finally:
        consommateur.close()


def test_a_live_take_profit_still_blocks_the_coin(tmp_path):
    """LE CONTRE-TEST : un ordre accusé et non rapproché vit encore."""
    entree = [*_ordre("0xentree", fill=True),
              {"event": "reconciled", "cloid": "0xentree", "coin": COIN}]
    sortie = [{"event": "target", "cloid": "0xsortie", "coin": COIN,
               "side": -1, "qty": 1.0, "boundary": 2, "intent": "close",
               "reduce_only": True},
              {"event": "ack", "cloid": "0xsortie", "coin": COIN, "oid": 8},
              {"event": "fill", "cloid": "0xsortie", "coin": COIN,
               "qty": 1.0},
              {"event": "target", "cloid": "0xtp", "coin": COIN, "side": -1,
               "qty": 1.0, "boundary": 3, "intent": "take_profit",
               "reduce_only": True, "kind": "take_profit"},
              {"event": "ack", "cloid": "0xtp", "coin": COIN, "oid": 9}]
    _accord(tmp_path, l1=({"event": "unblock"}, *entree, *sortie))
    consommateur = _consommateur(tmp_path)
    try:
        with pytest.raises(ExecutionRefusal, match="ordre non clos"):
            consommateur.consume(ID)
    finally:
        consommateur.close()
