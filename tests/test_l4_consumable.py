"""JUGER UN ACCORD CONSOMMABLE.

Brief `docs/history/tranches/2026-09-15-l4c1-accord-consommable.md`.

AUCUN DOUBLE. Les registres sont écrits par les vrais écrivains —
`registry.Writer` pour les intentions, `Publisher` pour les décisions — et
relus par `registry.read`. Le jugement ne voit que ce que la production
écrira.
"""
from __future__ import annotations

import pytest

from openinterests.research.machine import execution
from openinterests.research.machine.l4 import consumable as C
from openinterests.research.machine.l4 import decision as D
from openinterests.research.machine.l4 import intention as I
from openinterests.research.machine.l4 import publication as P
from openinterests.research.machine.l4 import registry as R

QUAND = "2026-09-15T12:00:00Z"
NB, NA = "2026-09-15T00:00:00Z", "2026-09-15T23:59:59Z"
ID = "canary-1"


def _fiche(intention_id=ID, **change) -> dict:
    """Une fiche SCELLÉE, neuve à chaque appel. Les valeurs sont
    arbitraires : la liste blanche porte sur les CLÉS."""
    brute = {champ: "x" for champ in I.FIELDS}
    brute.update(intention_id=intention_id, not_before=NB, not_after=NA,
                 hash="")
    brute.update(change)
    return I.sealed(brute)


def _chemins(tmp_path):
    racine = tmp_path / "registres"
    return racine / "intentions.jsonl", racine / "decisions.jsonl"


def _ecrire_intentions(chemin, *lignes) -> None:
    ecrivain = R.Writer(chemin)
    try:
        for ligne in lignes:
            ecrivain.append(ligne)
    finally:
        ecrivain.close()


def _proposer(chemin, *fiches) -> None:
    _ecrire_intentions(chemin, *({"event": "proposée", **f} for f in fiches))


def _decider(chemin, intention_id=ID, *, event="approuvée", nonce="n-1",
             not_before=NB, not_after=NA, publier=True) -> dict:
    publieur = P.Publisher(chemin, now=lambda: QUAND)
    try:
        ligne = publieur.decide({"event": event, "intention_id": intention_id,
                                 "nonce": nonce, "not_before": not_before,
                                 "not_after": not_after})
        if publier:
            publieur.publish({"intention_id": intention_id,
                              "sha": ligne["sha"]})
        return ligne
    finally:
        publieur.close()


def _juger(tmp_path, intention_id=ID, maintenant=QUAND) -> dict:
    ci, cd = _chemins(tmp_path)
    return C.juger(R.read(ci), R.read(cd), intention_id, maintenant)


def _accord(tmp_path) -> None:
    ci, cd = _chemins(tmp_path)
    _proposer(ci, _fiche())
    _decider(cd)


# ============================================================================
# LE CONTRÔLE
# ============================================================================

def test_a_conforming_agreement_is_consumable(tmp_path):
    """SANS CE TEST, un juge qui refuserait tout passerait toutes les autres
    scènes."""
    _accord(tmp_path)
    verdict = _juger(tmp_path)
    assert verdict["consommable"] is True, verdict["raison"]
    assert verdict["raison"] == ""
    assert verdict["proposition"]["hash"] == _fiche()["hash"]
    assert verdict["decision"]["event"] == "approuvée"
    assert verdict["publication"]["decision_sha256"] \
        == verdict["decision"]["sha"]


# ============================================================================
# 1 · LES REGISTRES
# ============================================================================

def test_a_registry_that_is_not_intact_is_refused(tmp_path):
    """ABSENT, TRONQUÉ : chacun rend « aucun ordre » (§2quinquies.1.3)."""
    ci, cd = _chemins(tmp_path)
    _decider(cd)
    absent = _juger(tmp_path)
    assert absent["consommable"] is False
    assert "registre des intentions absent" in absent["raison"]

    _proposer(ci, _fiche())
    with cd.open("a", encoding="utf-8") as flux:
        flux.write('{"event": "appr')
    tronque = _juger(tmp_path)
    assert tronque["consommable"] is False
    assert "registre des décisions indéterminé" in tronque["raison"]


# ============================================================================
# 2 · LA PROPOSITION
# ============================================================================

def test_an_intention_never_proposed_is_refused(tmp_path):
    ci, cd = _chemins(tmp_path)
    _proposer(ci, _fiche(intention_id="canary-autre"))
    _decider(cd)
    assert "jamais proposée" in _juger(tmp_path)["raison"]


def test_an_intention_proposed_twice_is_refused(tmp_path):
    """Une proposition dupliquée ne dit pas laquelle la décision a lue."""
    ci, cd = _chemins(tmp_path)
    _proposer(ci, _fiche(), _fiche(quantity="y"))
    _decider(cd)
    assert "proposée 2 fois" in _juger(tmp_path)["raison"]


def test_a_proposal_whose_hash_does_not_recompute_is_refused(tmp_path):
    """La fiche a changé après son scellement : le registre, lui, chaîne
    très bien ce qu'on lui donne — c'est le hash qui le voit."""
    ci, cd = _chemins(tmp_path)
    alteree = {**_fiche(), "quantity": "999"}
    _proposer(ci, alteree)
    _decider(cd)
    assert "ne se recalcule pas" in _juger(tmp_path)["raison"]


def test_a_proposal_with_a_field_outside_the_whitelist_is_refused(tmp_path):
    """« Tout champ hors liste est un refus » (§2quinquies.2) — y compris
    quand il arrive par le registre."""
    ci, cd = _chemins(tmp_path)
    _proposer(ci, {**_fiche(), "perte_maximale": "1"})
    _decider(cd)
    raison = _juger(tmp_path)["raison"]
    assert "fiche non conforme" in raison and "perte_maximale" in raison


# ============================================================================
# 3 · LES FINS TERMINALES
# ============================================================================

@pytest.mark.parametrize("fin", ["consommée", "expirée", "invalidée"])
def test_every_terminal_end_is_refused(tmp_path, fin):
    """UNE CONSOMMATION PAR INTENTION, JAMAIS REJOUÉE — et une intention
    expirée ou invalidée ne se ranime pas."""
    ci, cd = _chemins(tmp_path)
    _ecrire_intentions(ci, {"event": "proposée", **_fiche()},
                       {"event": fin, "intention_id": ID})
    _decider(cd)
    raison = _juger(tmp_path)["raison"]
    assert "déjà terminale" in raison and fin in raison


#: LES FINS TERMINALES, ÉCRITES EN TOUTES LETTRES. Les dériver de
#: `C.TERMINALES` ferait disparaître un cas avec la constante mutée.
FINS_ATTENDUES = ("consommée", "expirée", "invalidée")


def test_the_terminal_ends_are_exactly_the_three():
    assert set(C.TERMINALES) == set(FINS_ATTENDUES)


# ============================================================================
# 4 · LA DÉCISION
# ============================================================================

def test_an_intention_without_a_decision_is_refused(tmp_path):
    ci, cd = _chemins(tmp_path)
    _proposer(ci, _fiche())
    _decider(cd, intention_id="canary-autre")
    assert "aucune décision" in _juger(tmp_path)["raison"]


def test_a_refused_decision_authorises_nothing(tmp_path):
    """Publiée ou non, une décision `refusée` n'autorise rien."""
    ci, cd = _chemins(tmp_path)
    _proposer(ci, _fiche())
    _decider(cd, event="refusée")
    assert "refusée" in _juger(tmp_path)["raison"]


def test_two_decisions_for_one_intention_are_refused(tmp_path):
    """Une décision est binaire (§2quinquies.1.2)."""
    ci, cd = _chemins(tmp_path)
    _proposer(ci, _fiche())
    _decider(cd, nonce="n-1")
    _decider(cd, nonce="n-2")
    assert "décisions multiples" in _juger(tmp_path)["raison"]


def test_an_incomplete_decision_is_refused(tmp_path):
    """Le contrat de `decision.py`, relu sur la ligne. `Publisher.decide`
    ne l'écrirait jamais incomplète : la ligne est posée par la voie
    normale de l'écrivain, chaînage intact, pour que ce soit le JUGEMENT
    qui la refuse — pas l'écrivain en amont."""
    ci, cd = _chemins(tmp_path)
    _proposer(ci, _fiche())
    publieur = P.Publisher(cd, now=lambda: QUAND)
    try:
        publieur._writer.append({"event": "approuvée", "intention_id": ID,
                                 "not_before": NB, "not_after": NA})
    finally:
        publieur.close()
    raison = _juger(tmp_path)["raison"]
    assert "décision incomplète" in raison and "nonce" in raison


# ============================================================================
# 5 · LA PUBLICATION
# ============================================================================

def test_an_approval_never_published_is_refused(tmp_path):
    """Visible n'est pas durable : sans `publiée`, rien n'est établi."""
    ci, cd = _chemins(tmp_path)
    _proposer(ci, _fiche())
    _decider(cd, publier=False)
    assert "aucune publication concordante" in _juger(tmp_path)["raison"]


def test_a_publication_of_another_decision_is_refused(tmp_path):
    """Une `publiée` d'empreinte discordante n'autorise rien
    (§2quinquies.5.2). Écrite par la voie normale, chaînage intact : seule
    l'empreinte de décision diffère."""
    ci, cd = _chemins(tmp_path)
    _proposer(ci, _fiche())
    ligne = _decider(cd, publier=False)
    publieur = P.Publisher(cd, now=lambda: QUAND)
    try:
        publieur._writer.append({"event": "publiée", "intention_id": ID,
                                 "nonce": ligne["nonce"],
                                 "decision_sha256": "f" * 64})
    finally:
        publieur.close()
    assert "aucune publication concordante" in _juger(tmp_path)["raison"]


def test_a_publication_with_another_nonce_is_refused(tmp_path):
    ci, cd = _chemins(tmp_path)
    _proposer(ci, _fiche())
    ligne = _decider(cd, publier=False)
    publieur = P.Publisher(cd, now=lambda: QUAND)
    try:
        publieur._writer.append({"event": "publiée", "intention_id": ID,
                                 "nonce": "UN-AUTRE-NONCE",
                                 "decision_sha256": ligne["sha"]})
    finally:
        publieur.close()
    assert "aucune publication concordante" in _juger(tmp_path)["raison"]


# ============================================================================
# 6 · LA FENÊTRE
# ============================================================================

def test_a_decision_window_that_is_not_the_fiches_is_refused(tmp_path):
    """L'approbation lie `not_before` et `not_after` (§2quinquies.3) : une
    décision sur une autre fenêtre ne lie pas cet accord."""
    ci, cd = _chemins(tmp_path)
    _proposer(ci, _fiche())
    _decider(cd, not_after="2026-09-15T20:00:00Z")
    assert "n'est pas celle de la fiche" in _juger(tmp_path)["raison"]


@pytest.mark.parametrize("maintenant,attendu", [
    ("2026-09-14T23:59:59Z", False),
    (NB, True),
    (NA, True),
    ("2026-09-16T00:00:00Z", False),
])
def test_the_window_holds_at_both_bounds(tmp_path, maintenant, attendu):
    _accord(tmp_path)
    verdict = _juger(tmp_path, maintenant=maintenant)
    assert verdict["consommable"] is attendu, verdict["raison"]
    if not attendu:
        assert "hors de sa fenêtre" in verdict["raison"]


# ============================================================================
# CE QUE LE JUGEMENT NE FAIT PAS
# ============================================================================

def test_judging_writes_nothing(tmp_path, monkeypatch):
    """UNE FONCTION DE VALEURS. Toute écriture ou tout verrou pris pendant
    le jugement lèverait ici."""
    _accord(tmp_path)
    ci, cd = _chemins(tmp_path)
    avant = (ci.read_bytes(), cd.read_bytes())
    intentions, decisions = R.read(ci), R.read(cd)

    def _interdit(*_a, **_k):
        raise AssertionError("le jugement a tenté d'écrire")

    monkeypatch.setattr(execution, "write_durably", _interdit)
    monkeypatch.setattr(R, "write_durably", _interdit)
    monkeypatch.setattr(R, "Writer", _interdit)
    monkeypatch.setattr(R, "read", _interdit)
    assert C.juger(intentions, decisions, ID, QUAND)["consommable"] is True
    monkeypatch.undo()
    assert (ci.read_bytes(), cd.read_bytes()) == avant


def test_the_whitelist_the_hash_and_the_window_are_imported():
    """UNE SEULE DÉFINITION DE CHAQUE."""
    assert C.FIELDS is I.FIELDS
    assert C.validate is I.validate
    assert C.canonical_hash is I.canonical_hash
    assert C.DECISION is D.DECISION
    assert C.manquants is D.manquants
    assert C.dans_la_fenetre is D.dans_la_fenetre
