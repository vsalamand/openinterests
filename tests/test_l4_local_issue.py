"""CONSTATER L'ISSUE LOCALE D'UNE INTENTION CONSOMMÉE — prouvée, ou indéterminée.

`MACHINE-V2.md` §2quinquies.4 et §2quinquies.5.4. Brief :
`docs/history/tranches/2026-09-15-issue-locale.md`.

Journaux d'exécution écrits par le VRAI `Journal` ; les pannes de lecture sont
de vrais fichiers absents, tronqués ou illisibles.
"""
from __future__ import annotations

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import lifecycle as LC
from openinterests.research.machine.l4 import local_issue as LI
from tests.test_l4_consumable import _chemins, _ecrire_intentions
from tests.test_l4_restart_expiry import (CLOID, ID, _consommee,
                                          _ecrire_journal, _en_vol, _fin,
                                          _journal, _octets, _proposee)


def _constater(tmp_path, ident=ID, raison="fenêtre close") -> dict:
    ecrivain = LI.IssueWriter(_chemins(tmp_path)[0],
                              journal_path=_journal(tmp_path))
    try:
        return ecrivain.constater_non_envoi(ident, raison)
    finally:
        ecrivain.close()


def _target(cloid) -> dict:
    return {"event": "target", "cloid": cloid, "coin": "BTC", "side": 1,
            "qty": 1.0, "boundary": 1, "intent": "open", "reduce_only": False}


# ============================================================================
# LE CONTRÔLE — un non-envoi prouvé par ses quatre conditions
# ============================================================================

def test_a_consumed_intention_is_proven_not_sent_when_all_four_hold(tmp_path):
    """SANS CE TEST, un écrivain qui rendrait toujours `indéterminée` passerait
    les autres scènes. Le journal a été prolongé de lignes étrangères : il
    prolonge l'ancrage, et aucun `target` ne porte le `cloid`."""
    _en_vol(tmp_path, {"event": "unblock"}, _target("0xautre"))
    ligne = _constater(tmp_path)
    assert (ligne["nature"], ligne["issue"]) == ("locale", "non_envoyée")
    assert ligne["raison"] == "fenêtre close"
    assert ligne["conditions"] == dict.fromkeys(LC.CONDITIONS, True)
    assert "condition" not in ligne
    assert (_fin(tmp_path)["fin"], _fin(tmp_path)["raison"]) == (
        LC.TERMINEE, "issue")


def _journal_absent(tmp_path):
    _journal(tmp_path).unlink()


def _ligne_illisible(tmp_path):
    chemin = _journal(tmp_path)
    chemin.write_bytes(chemin.read_bytes() + b'{"event": "tar\n')


def _fin_tronquee_complete(tmp_path):
    chemin = _journal(tmp_path)
    chemin.write_bytes(chemin.read_bytes() + b'{"event": "unblock", "t": 1}')


def _ancrage_non_prolonge(tmp_path):
    _journal(tmp_path).write_bytes(b'{"event": "block", "t": 1}\n')


def _target_du_cloid(tmp_path):
    _ecrire_journal(tmp_path, _target(CLOID))


CONDITIONS_FAUTIVES = (
    ("journal-absent", _journal_absent, "journal_lisible"),
    ("ligne-illisible", _ligne_illisible, "journal_lisible"),
    ("fin-tronquee", _fin_tronquee_complete, "aucune_fin_tronquee"),
    ("ancrage-non-prolonge", _ancrage_non_prolonge, "ancrage_prolonge"),
    ("target-du-cloid", _target_du_cloid, "aucun_target_du_cloid"),
)


@pytest.mark.parametrize("altere,condition",
                         [(a, c) for _i, a, c in CONDITIONS_FAUTIVES],
                         ids=[i for i, _a, _c in CONDITIONS_FAUTIVES])
def test_each_failing_condition_makes_the_issue_undetermined(tmp_path, altere,
                                                             condition):
    """Une condition qui ne tient pas n'est PAS un refus : l'issue est écrite
    `indéterminée`, la condition fautive nommée, les suivantes non établies.
    Et le journal d'exécution n'est jamais réparé."""
    _en_vol(tmp_path)
    altere(tmp_path)
    chemin = _journal(tmp_path)
    journal_avant = chemin.read_bytes() if chemin.exists() else None
    ligne = _constater(tmp_path)
    assert (ligne["nature"], ligne["issue"]) == ("locale", "indéterminée")
    assert ligne["condition"] == condition
    rang = LC.CONDITIONS.index(condition)
    attendu = {c: (True if i < rang else False if i == rang else None)
               for i, c in enumerate(LC.CONDITIONS)}
    assert ligne["conditions"] == attendu
    assert (chemin.read_bytes() if chemin.exists() else None) == journal_avant
    assert _fin(tmp_path)["fin"] == LC.TERMINEE


HORS_VOL = (
    ("vivante", lambda: [_proposee()], LC.VIVANTE),
    ("deja-constatee",
     lambda: [_proposee(), _consommee({"lignes": 0, "empreinte": "x"}),
              {"event": "issue", "intention_id": ID}], LC.TERMINEE),
    ("inconnue", lambda: [_proposee("canary-autre")], LC.INCONNUE),
)


@pytest.mark.parametrize("lignes,fin", [(l, f) for _i, l, f in HORS_VOL],
                         ids=[i for i, _l, _f in HORS_VOL])
def test_only_an_intention_in_flight_receives_a_local_issue(tmp_path, lignes,
                                                            fin):
    _ecrire_journal(tmp_path, {"event": "unblock"})
    _ecrire_intentions(_chemins(tmp_path)[0], *lignes())
    assert _fin(tmp_path)["fin"] == fin
    avant = _octets(tmp_path)
    with pytest.raises(ExecutionRefusal, match="consommée sans issue"):
        _constater(tmp_path)
    assert _octets(tmp_path) == avant


def test_an_unmotivated_non_sending_is_refused(tmp_path):
    _en_vol(tmp_path)
    avant = _octets(tmp_path)
    with pytest.raises(ExecutionRefusal, match="raison vide"):
        _constater(tmp_path, raison="")
    assert _octets(tmp_path) == avant


# ============================================================================
# LA DÉRIVATION REFUSE UNE ISSUE LOCALE QUE SES CONDITIONS NE PROUVENT PAS
# ============================================================================

def _issue_locale(**change) -> dict:
    ligne = {"event": "issue", "intention_id": ID, "nature": "locale",
             "issue": "non_envoyée", "raison": "fenêtre close",
             "conditions": dict.fromkeys(LC.CONDITIONS, True)}
    ligne.update(change)
    return ligne


NON_DERIVABLES = (
    ("non-envoyee-avec-une-condition-fausse",
     _issue_locale(conditions={**dict.fromkeys(LC.CONDITIONS, True),
                               "ancrage_prolonge": False})),
    ("indeterminee-sans-condition", _issue_locale(issue="indéterminée")),
    ("indeterminee-sur-une-condition-tenue",
     _issue_locale(issue="indéterminée", condition="journal_lisible")),
    ("conditions-incompletes",
     _issue_locale(conditions={"journal_lisible": True})),
    ("issue-inconnue", _issue_locale(issue="peut-être")),
)


@pytest.mark.parametrize("issue", [i for _n, i in NON_DERIVABLES],
                         ids=[n for n, _i in NON_DERIVABLES])
def test_a_local_issue_its_conditions_do_not_prove_is_incoherent(tmp_path,
                                                                 issue):
    _ecrire_intentions(_chemins(tmp_path)[0], _proposee(), _consommee({}),
                       issue)
    fin = _fin(tmp_path)
    assert fin["fin"] == LC.INCOHERENTE
    assert "issue locale non dérivable" in fin["raison"]


def test_an_exchange_issue_is_not_judged_here(tmp_path):
    """L'issue d'exchange recopie L1 et relève du câblage : la dérivation ne
    la juge pas, elle rend l'intention terminée."""
    _ecrire_intentions(_chemins(tmp_path)[0], _proposee(), _consommee({}),
                       {"event": "issue", "intention_id": ID,
                        "nature": "exchange", "issue": "ack"})
    assert _fin(tmp_path)["fin"] == LC.TERMINEE


def test_a_failed_issue_write_breaks_the_writer(tmp_path):
    _en_vol(tmp_path)
    ecrivain = LI.IssueWriter(_chemins(tmp_path)[0],
                              journal_path=_journal(tmp_path))
    avant = _octets(tmp_path)

    def leve(_corps):
        raise OSError("panne déclarée de la doublure")

    ecrivain._writer.append = leve
    try:
        with pytest.raises(OSError, match="doublure"):
            ecrivain.constater_non_envoi(ID, "fenêtre close")
        assert ecrivain.broken is not None
        with pytest.raises(ExecutionRefusal, match="brisé"):
            ecrivain.constater_non_envoi(ID, "fenêtre close")
    finally:
        ecrivain._writer.close()
    assert _octets(tmp_path) == avant
