"""EXPIRER UNE INTENTION DONT LA FENÊTRE EST CLOSE — et la fin d'une intention.

`MACHINE-V2.md` §2quinquies.4, table des fins locales. Brief :
`docs/history/tranches/2026-09-15-expirer-une-intention.md`.
"""
from __future__ import annotations

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import consumable as C
from openinterests.research.machine.l4 import expiry as EX
from openinterests.research.machine.l4 import lifecycle as LC
from openinterests.research.machine.l4 import registry as R
from tests.test_l4_consumable import (NA, QUAND, _chemins, _decider,
                                      _ecrire_intentions, _fiche)
from tests.test_l4_proposal import _evenements, _proposer

ID = "canary-1"
FIN = "2026-09-15T12:10:00Z"
AVANT, APRES = "2026-09-15T12:05:00Z", "2026-09-15T12:10:01Z"
APRES_NA = "2026-09-16T00:00:00Z"


def _proposee(ident=ID, **change) -> dict:
    return {"event": "proposée", **_fiche(ident, not_after=FIN, **change),
            "strategy_id": "strategie-doublure", "nonce": f"n-{ident}"}


def _registre(tmp_path, *lignes) -> None:
    _ecrire_intentions(_chemins(tmp_path)[0], *lignes)


def _octets(tmp_path) -> bytes:
    chemin = _chemins(tmp_path)[0]
    return chemin.read_bytes() if chemin.exists() else b""


def _fin(tmp_path, ident=ID) -> dict:
    return LC.fin_locale(R.read(_chemins(tmp_path)[0]), ident)


def _expirer(tmp_path, ident=ID, maintenant=APRES) -> dict:
    ecrivain = EX.Expirer(_chemins(tmp_path)[0])
    try:
        return ecrivain.expire_fenetre(ident, maintenant)
    finally:
        ecrivain.close()


def _expiree(ident=ID, constatee_a=APRES, not_after=FIN) -> dict:
    return {"event": "expirée", "intention_id": ident, "raison": "fenêtre",
            "constatee_a": constatee_a, "not_after": not_after}


# ============================================================================
# LE CONTRÔLE — une intention vivante hors fenêtre expire, et la ligne redérive
# ============================================================================

def test_a_living_intention_past_its_window_is_found_expired(tmp_path):
    """SANS CE TEST, un écrivain qui refuserait tout passerait les autres
    scènes."""
    _registre(tmp_path, _proposee())
    assert _fin(tmp_path)["fin"] == LC.VIVANTE
    ligne = _expirer(tmp_path)
    assert (ligne["event"], ligne["raison"]) == ("expirée", "fenêtre")
    assert (ligne["constatee_a"], ligne["not_after"]) == (APRES, FIN)
    assert _fin(tmp_path) == {"fin": LC.TERMINEE, "raison": "expirée",
                              "proposition": R.read(_chemins(tmp_path)[0])[
                                  "lines"][0]}
    ci, cd = _chemins(tmp_path)
    _decider(cd, ID, not_after=FIN)
    verdict = C.juger(R.read(ci), R.read(cd), ID, AVANT)
    assert not verdict["consommable"]
    assert "expirée" in verdict["raison"]


def test_an_approved_but_unconsumed_intention_expires_too(tmp_path):
    _registre(tmp_path, _proposee())
    _decider(_chemins(tmp_path)[1], ID, not_after=FIN)
    assert _expirer(tmp_path)["event"] == "expirée"


@pytest.mark.parametrize("maintenant", [FIN, AVANT, None, 12],
                         ids=["borne-incluse", "avant", "absent",
                              "incomparable"])
def test_nothing_expires_inside_its_window(tmp_path, maintenant):
    """Les deux bornes sont incluses (`decision.dans_la_fenetre`) : à
    `not_after` même, la fenêtre est encore ouverte. Un instant qu'on ne sait
    pas comparer ne ferme rien."""
    _registre(tmp_path, _proposee())
    avant = _octets(tmp_path)
    with pytest.raises(ExecutionRefusal, match="dans sa fenêtre"):
        _expirer(tmp_path, maintenant=maintenant)
    assert _octets(tmp_path) == avant


NON_VIVANTES = (
    ("en-vol", lambda: [_proposee(), {"event": "consommée",
                                      "intention_id": ID}], LC.EN_VOL),
    ("avec-issue", lambda: [_proposee(),
                            {"event": "consommée", "intention_id": ID},
                            {"event": "issue", "intention_id": ID}],
     LC.TERMINEE),
    ("invalidee", lambda: [_proposee(), {"event": "invalidée",
                                         "intention_id": ID}], LC.TERMINEE),
    ("deja-expiree", lambda: [_proposee(), _expiree()], LC.TERMINEE),
    ("inconnue", lambda: [_proposee("canary-autre")], LC.INCONNUE),
)


@pytest.mark.parametrize("lignes,fin", [(l, f) for _i, l, f in NON_VIVANTES],
                         ids=[i for i, _l, _f in NON_VIVANTES])
def test_only_a_living_intention_expires(tmp_path, lignes, fin):
    _registre(tmp_path, *lignes())
    assert _fin(tmp_path)["fin"] == fin
    avant = _octets(tmp_path)
    with pytest.raises(ExecutionRefusal, match="seule une intention vivante"):
        _expirer(tmp_path)
    assert _octets(tmp_path) == avant


# ============================================================================
# LA FIN D'UNE INTENTION — chaque incohérence est nommée
# ============================================================================

INCOHERENCES = (
    ("proposee-deux-fois", lambda: [_proposee(), _proposee()],
     "écrite deux fois"),
    ("fin-sur-une-consommee",
     lambda: [_proposee(), {"event": "consommée", "intention_id": ID},
              _expiree()], "posée sur une consommée"),
    ("issue-sans-consommation",
     lambda: [_proposee(), {"event": "issue", "intention_id": ID}],
     "issue sans consommation"),
    ("expiree-et-invalidee",
     lambda: [_proposee(), _expiree(),
              {"event": "invalidée", "intention_id": ID}],
     "expirée et invalidée"),
    ("expiration-constatee-dans-la-fenetre",
     lambda: [_proposee(), _expiree(constatee_a=FIN)], "non dérivable"),
    ("expiration-sur-un-autre-not-after",
     lambda: [_proposee(), _expiree(not_after=APRES_NA)], "non dérivable"),
    ("expiration-sans-instant",
     lambda: [_proposee(), _expiree(constatee_a=None)], "non dérivable"),
)


@pytest.mark.parametrize("lignes,raison", [(l, r) for _i, l, r in INCOHERENCES],
                         ids=[i for i, _l, _r in INCOHERENCES])
def test_each_incoherence_is_named_and_nothing_expires(tmp_path, lignes,
                                                        raison):
    _registre(tmp_path, *lignes())
    fin = _fin(tmp_path)
    assert fin["fin"] == LC.INCOHERENTE
    assert raison in fin["raison"]
    avant = _octets(tmp_path)
    with pytest.raises(ExecutionRefusal):
        _expirer(tmp_path)
    assert _octets(tmp_path) == avant


def test_an_unreadable_register_has_no_end_and_nothing_expires(tmp_path):
    _registre(tmp_path, _proposee())
    chemin = _chemins(tmp_path)[0]
    chemin.write_bytes(chemin.read_bytes() + b'{"fin": "tronqu')
    assert _fin(tmp_path)["fin"] == LC.ILLISIBLE
    avant = _octets(tmp_path)
    with pytest.raises(ExecutionRefusal):
        _expirer(tmp_path)
    assert _octets(tmp_path) == avant


def test_a_living_intention_carries_its_proposal(tmp_path):
    _registre(tmp_path, _proposee())
    fin = _fin(tmp_path)
    assert (fin["fin"], fin["raison"]) == (LC.VIVANTE, "")
    assert fin["proposition"]["intention_id"] == ID


# ============================================================================
# PANNE D'ÉCRITURE, ET LA MÊME DÉRIVATION POUR LA PROPOSITION
# ============================================================================

def test_a_failed_expiry_write_breaks_the_writer(tmp_path):
    _registre(tmp_path, _proposee())
    ecrivain = EX.Expirer(_chemins(tmp_path)[0])

    def leve(_corps):
        raise OSError("panne déclarée de la doublure")

    ecrivain._writer.append = leve
    try:
        with pytest.raises(OSError, match="doublure"):
            ecrivain.expire_fenetre(ID, APRES)
        assert ecrivain.broken is not None
        with pytest.raises(ExecutionRefusal, match="brisé"):
            ecrivain.expire_fenetre(ID, APRES)
    finally:
        ecrivain._writer.close()
    assert _fin(tmp_path)["fin"] == LC.VIVANTE


def test_an_expired_intention_is_not_invalidated_by_a_new_proposal(tmp_path):
    """La proposition lit la MÊME fin : une intention expirée est terminale,
    rien ne l'invalide."""
    _proposer(tmp_path, "canary-1", frontiere=1)
    _expirer(tmp_path, "canary-1", maintenant=APRES_NA)
    _proposer(tmp_path, "canary-2", frontiere=2)
    assert ("invalidée", "canary-1") not in _evenements(tmp_path)
    assert _fin(tmp_path, "canary-2")["fin"] == LC.VIVANTE
