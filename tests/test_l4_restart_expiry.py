"""EXPIRER UNE INTENTION AU REDÉMARRAGE — en référence à la reprise du journal.

`MACHINE-V2.md` §2quinquies.4, table des fins locales. Brief :
`docs/history/tranches/2026-09-15-expirer-au-redemarrage.md`.

Journaux d'exécution écrits par le VRAI `Journal` ; aucune doublure de
fichier : les pannes de lecture sont de vrais fichiers absents ou illisibles.
"""
from __future__ import annotations

import hashlib

import pytest

from openinterests.research.machine import execution
from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import expiry as EX
from openinterests.research.machine.l4 import lifecycle as LC
from openinterests.research.machine.l4 import registry as R
from tests.test_l4_consumable import _chemins, _ecrire_intentions, _fiche

ID, CLOID = "canary-1", "0x" + "d" * 32
REPRISE = {"event": "block", "why": "reprise après arrêt",
           "candidate": "doublure"}


def _journal(tmp_path):
    return tmp_path / "registres" / "execution.jsonl"


def _ecrire_journal(tmp_path, *lignes) -> None:
    journal = execution.Journal(_journal(tmp_path))
    for ligne in lignes:
        journal.append(ligne)


def _ancrage(tmp_path) -> dict:
    brut = _journal(tmp_path).read_bytes()
    return {"lignes": brut.count(b"\n"),
            "empreinte": hashlib.sha256(brut).hexdigest()}


def _proposee(ident=ID, **change) -> dict:
    return {"event": "proposée", **_fiche(ident, cloid=CLOID, **change),
            "strategy_id": "strategie-doublure", "nonce": f"n-{ident}"}


def _consommee(ancrage, ident=ID) -> dict:
    return {"event": "consommée", "intention_id": ident, "cloid": CLOID,
            "ancrage_l1": ancrage}


def _octets(tmp_path) -> bytes:
    chemin = _chemins(tmp_path)[0]
    return chemin.read_bytes() if chemin.exists() else b""


def _fin(tmp_path, ident=ID) -> dict:
    return LC.fin_locale(R.read(_chemins(tmp_path)[0]), ident)


def _en_vol(tmp_path, *apres) -> None:
    """Une intention consommée sur un journal d'exécution ancré, puis les
    lignes `apres` ajoutées au journal."""
    _ecrire_journal(tmp_path, {"event": "unblock"})
    _ecrire_intentions(_chemins(tmp_path)[0], _proposee(),
                       _consommee(_ancrage(tmp_path)))
    if apres:
        _ecrire_journal(tmp_path, *apres)


def _expire_restart(tmp_path, ident=ID, journal=True) -> dict:
    ecrivain = EX.Expirer(_chemins(tmp_path)[0],
                          journal_path=_journal(tmp_path) if journal else None)
    try:
        return ecrivain.expire_restart(ident)
    finally:
        ecrivain.close()


# ============================================================================
# L'EXPIRATION AU REDÉMARRAGE
# ============================================================================

def test_a_living_intention_expires_at_restart_referencing_the_resumption(
        tmp_path):
    """SANS CE TEST, un écrivain qui refuserait tout passerait les autres
    scènes. La fenêtre est encore ouverte : la reprise expire quand même."""
    _ecrire_journal(tmp_path, {"event": "unblock"}, REPRISE)
    _ecrire_intentions(_chemins(tmp_path)[0], _proposee())
    ligne = _expire_restart(tmp_path)
    assert (ligne["event"], ligne["raison"]) == ("expirée", "restart")
    assert ligne["block"]["ligne"] == 2
    assert isinstance(ligne["block"]["t"], int)
    assert (_fin(tmp_path)["fin"], _fin(tmp_path)["raison"]) == (
        LC.TERMINEE, "expirée")


def test_the_last_resumption_is_referenced(tmp_path):
    _ecrire_journal(tmp_path, REPRISE, {"event": "unblock"}, REPRISE)
    _ecrire_intentions(_chemins(tmp_path)[0], _proposee())
    assert _expire_restart(tmp_path)["block"]["ligne"] == 3


REFUS_DE_REPRISE = (
    ("sans-chemin", None, "absent"),
    ("journal-absent", "absent", "absent"),
    ("journal-illisible", "illisible", "illisible"),
    ("aucune-reprise", "sans-reprise", "rien ne prouve le redémarrage"),
)


@pytest.mark.parametrize("etat,motif", [(e, m) for _i, e, m in REFUS_DE_REPRISE],
                         ids=[i for i, _e, _m in REFUS_DE_REPRISE])
def test_nothing_expires_at_restart_without_a_readable_resumption(
        tmp_path, etat, motif):
    _ecrire_intentions(_chemins(tmp_path)[0], _proposee())
    if etat == "illisible":
        _ecrire_journal(tmp_path, REPRISE)
        chemin = _journal(tmp_path)
        chemin.write_bytes(chemin.read_bytes() + b'{"event": "tar')
    elif etat == "sans-reprise":
        _ecrire_journal(tmp_path, {"event": "block", "why": "manuel",
                                   "candidate": "doublure"})
    avant = _octets(tmp_path)
    with pytest.raises(ExecutionRefusal, match=motif):
        _expire_restart(tmp_path, journal=etat is not None)
    assert _octets(tmp_path) == avant


def test_a_consumed_intention_never_expires_at_restart(tmp_path):
    _en_vol(tmp_path, REPRISE)
    avant = _octets(tmp_path)
    with pytest.raises(ExecutionRefusal, match="seule une intention vivante"):
        _expire_restart(tmp_path)
    assert _octets(tmp_path) == avant


NON_DERIVABLES = (
    ("reprise-sans-block",
     lambda: [_proposee(), {"event": "expirée", "intention_id": ID,
                            "raison": "restart"}],
     "sans ligne block"),
    ("reprise-block-zero",
     lambda: [_proposee(), {"event": "expirée", "intention_id": ID,
                            "raison": "restart",
                            "block": {"ligne": 0, "t": 1}}],
     "sans ligne block"),
    ("reprise-block-booleen",
     lambda: [_proposee(), {"event": "expirée", "intention_id": ID,
                            "raison": "restart",
                            "block": {"ligne": True, "t": 1}}],
     "sans ligne block"),
    ("raison-inconnue",
     lambda: [_proposee(), {"event": "expirée", "intention_id": ID,
                            "raison": "lassitude"}],
     "raison d'expiration inconnue"),
)


@pytest.mark.parametrize("lignes,raison", [(l, r) for _i, l, r in NON_DERIVABLES],
                         ids=[i for i, _l, _r in NON_DERIVABLES])
def test_a_restart_expiry_the_files_do_not_prove_is_incoherent(tmp_path,
                                                               lignes, raison):
    _ecrire_intentions(_chemins(tmp_path)[0], *lignes())
    fin = _fin(tmp_path)
    assert fin["fin"] == LC.INCOHERENTE
    assert raison in fin["raison"]


def test_a_failed_restart_expiry_write_breaks_the_writer(tmp_path):
    _ecrire_journal(tmp_path, REPRISE)
    _ecrire_intentions(_chemins(tmp_path)[0], _proposee())
    ecrivain = EX.Expirer(_chemins(tmp_path)[0],
                          journal_path=_journal(tmp_path))
    avant = _octets(tmp_path)

    def leve(_corps):
        raise OSError("panne déclarée de la doublure")

    ecrivain._writer.append = leve
    try:
        with pytest.raises(OSError, match="doublure"):
            ecrivain.expire_restart(ID)
        assert ecrivain.broken is not None
        with pytest.raises(ExecutionRefusal, match="brisé"):
            ecrivain.expire_restart(ID)
    finally:
        ecrivain._writer.close()
    assert _octets(tmp_path) == avant
