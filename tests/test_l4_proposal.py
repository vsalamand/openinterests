"""PROPOSER ET IDENTIFIER UNE INTENTION — `MACHINE-V2.md` §2quinquies.4.

Brief : `docs/history/tranches/2026-09-15-proposer-une-intention.md`.

Aucun contact Telegram : l'identifiant de message est une valeur de DOUBLURE,
déclarée comme telle. Le vrai sera fourni par le récepteur.
"""
from __future__ import annotations

import itertools

import pytest

from openinterests.research.machine.execution import (ExecutionRefusal,
                                                       client_id)
from openinterests.research.machine.l4 import consumable as C
from openinterests.research.machine.l4 import consumption as CS
from openinterests.research.machine.l4 import proposal as PR
from openinterests.research.machine.l4 import registry as R
from tests.l4_verrou import construction_bornee
from tests.test_l4_consumable import (QUAND, _chemins, _decider,
                                      _ecrire_intentions, _fiche)

STRATEGIE = "strategie-doublure"

#: UN IDENTIFIANT DE MESSAGE DE DOUBLURE — jamais un vrai identifiant
#: Telegram. Il prouve seulement que la proposition sait l'enregistrer.
MESSAGE_DOUBLURE = 101


def _cloid(coin="BTC", frontiere=1, strategie=STRATEGIE) -> str:
    return client_id(strategie, coin, frontiere, "open")


def _fiche_de(ident, *, coin="BTC", frontiere=1, strategie=STRATEGIE,
              **change) -> dict:
    return _fiche(ident, coin=coin, cloid=_cloid(coin, frontiere, strategie),
                  **change)


#: UNE SEULE SUITE DE NONCES POUR TOUT LE MODULE : chaque proposant en
#: tire un distinct. Une suite par proposant rendrait le même nonce à deux
#: propositions d'une même scène — et le garde du proposant, à raison, les
#: refuserait.
_NONCES = itertools.count(1)


def _suite_de_nonces():
    return lambda: f"nonce-doublure-{next(_NONCES)}"


def _proposant(tmp_path, strategie=STRATEGIE, nonces=None) -> PR.Proposer:
    return PR.Proposer(_chemins(tmp_path)[0], strategy_id=strategie,
                       nonces=nonces or _suite_de_nonces())


def _proposer(tmp_path, ident, *, frontiere=1, coin="BTC",
              strategie=STRATEGIE, message_id=None, nonces=None) -> dict:
    proposant = _proposant(tmp_path, strategie, nonces)
    try:
        return proposant.propose(
            _fiche_de(ident, coin=coin, frontiere=frontiere,
                      strategie=strategie),
            boundary=frontiere, message_id=message_id)
    finally:
        proposant.close()


def _evenements(tmp_path) -> list:
    return [(l["event"], l.get("intention_id"))
            for l in R.read(_chemins(tmp_path)[0])["lines"]]


def _octets(tmp_path) -> bytes:
    chemin = _chemins(tmp_path)[0]
    return chemin.read_bytes() if chemin.exists() else b""


def _juger(tmp_path, ident) -> dict:
    ci, cd = _chemins(tmp_path)
    return C.juger(R.read(ci), R.read(cd), ident, QUAND)


def _ligne_proposee(ident, *, coin="BTC", frontiere=1, **meta) -> dict:
    return {"event": "proposée", **_fiche_de(ident, coin=coin,
                                             frontiere=frontiere),
            "strategy_id": STRATEGIE, "nonce": f"n-{ident}", **meta}


# ============================================================================
# LE CONTRÔLE — une proposition identifiée reste consommable
# ============================================================================

def test_a_sealed_fiche_is_proposed_with_its_identity_and_stays_consumable(
        tmp_path):
    """SANS CE TEST, un proposant qui refuserait tout passerait les autres
    scènes — et une métadonnée que `juger` ne saurait pas retirer rendrait
    toute proposition inconsommable."""
    ligne = _proposer(tmp_path, "canary-1", message_id=MESSAGE_DOUBLURE)
    assert ligne["event"] == "proposée"
    assert ligne["strategy_id"] == STRATEGIE
    assert ligne["nonce"].startswith("nonce-doublure-")
    assert ligne["message_id"] == MESSAGE_DOUBLURE
    assert ligne["cloid"] == _cloid()
    _decider(_chemins(tmp_path)[1], "canary-1")
    verdict = _juger(tmp_path, "canary-1")
    assert verdict["consommable"], verdict["raison"]


def test_the_message_id_is_recorded_only_when_given(tmp_path):
    ligne = _proposer(tmp_path, "canary-1")
    assert "message_id" not in ligne


def test_a_real_extra_key_is_still_refused_by_the_judgement(tmp_path):
    """Retirer les métadonnées NOMMÉMENT, et rien d'autre : un vrai champ de
    trop reste visible pour la liste blanche."""
    ci, cd = _chemins(tmp_path)
    _ecrire_intentions(ci, _ligne_proposee("canary-1", intrus=1))
    _decider(cd, "canary-1")
    verdict = _juger(tmp_path, "canary-1")
    assert not verdict["consommable"]
    assert "hors liste" in verdict["raison"]


# ============================================================================
# CHAQUE REFUS PRÉCÈDE TOUTE ÉCRITURE
# ============================================================================

def _non_conforme():
    return dict(_fiche_de("canary-2", frontiere=2), intrus=1), 2


def _non_scellee():
    return dict(_fiche_de("canary-2", frontiere=2), limit_px="altéré"), 2


def _cloid_non_derive():
    return _fiche_de("canary-2", frontiere=3), 2


REFUS_DE_PROPOSITION = (
    ("non-conforme", _non_conforme, {}, "fiche non conforme"),
    ("non-scellee", _non_scellee, {}, "hash ne se recalcule pas"),
    ("cloid-non-derive", _cloid_non_derive, {}, "non dérivé par client_id"),
    ("message-id-nul", lambda: (_fiche_de("canary-2", frontiere=2), 2),
     {"message_id": 0}, "message_id"),
    ("message-id-negatif", lambda: (_fiche_de("canary-2", frontiere=2), 2),
     {"message_id": -5}, "message_id"),
    ("message-id-booleen", lambda: (_fiche_de("canary-2", frontiere=2), 2),
     {"message_id": True}, "message_id"),
    ("message-id-texte", lambda: (_fiche_de("canary-2", frontiere=2), 2),
     {"message_id": "101"}, "message_id"),
)


@pytest.mark.parametrize("fabrique,appel,motif",
                         [(f, a, m) for _i, f, a, m in REFUS_DE_PROPOSITION],
                         ids=[i for i, _f, _a, _m in REFUS_DE_PROPOSITION])
def test_each_identity_refusal_writes_nothing(tmp_path, fabrique, appel,
                                              motif):
    _proposer(tmp_path, "canary-1")
    avant = _octets(tmp_path)
    fiche, frontiere = fabrique()
    proposant = _proposant(tmp_path)
    try:
        with pytest.raises(ExecutionRefusal, match=motif):
            proposant.propose(fiche, boundary=frontiere, **appel)
        assert proposant.broken is None
    finally:
        proposant.close()
    assert _octets(tmp_path) == avant


@pytest.mark.parametrize("frontiere", ["1", True, 1.0, None])
def test_a_boundary_that_is_not_an_integer_is_refused(tmp_path, frontiere):
    """`client_id` écrit la frontière dans le texte haché : `"1"` et `1`
    donneraient le même `cloid`, et l'appel non entier passerait pour
    dérivé. La frontière est donc refusée AVANT la dérivation."""
    proposant = _proposant(tmp_path)
    try:
        with pytest.raises(ExecutionRefusal, match="frontière"):
            proposant.propose(_fiche_de("canary-1"), boundary=frontiere)
    finally:
        proposant.close()
    assert _octets(tmp_path) == b""


def test_an_unreadable_register_is_refused_without_breaking(tmp_path):
    _proposer(tmp_path, "canary-1")
    chemin = _chemins(tmp_path)[0]
    chemin.write_bytes(chemin.read_bytes() + b'{"fin": "tronqu')
    avant = _octets(tmp_path)
    proposant = _proposant(tmp_path)
    try:
        with pytest.raises(ExecutionRefusal, match="registre des intentions"):
            proposant.propose(_fiche_de("canary-2", frontiere=2), boundary=2)
        assert proposant.broken is None
    finally:
        proposant.close()
    assert _octets(tmp_path) == avant


def test_an_empty_strategy_is_refused_before_taking_the_lock(tmp_path):
    chemin = _chemins(tmp_path)[0]
    with pytest.raises(ExecutionRefusal, match="strategy_id vide"):
        PR.Proposer(chemin, strategy_id="")
    ecrivain = R.Writer(chemin)          # le verrou n'a pas été pris
    ecrivain.close()


# ============================================================================
# UNE IDENTITÉ NE SERT QU'UNE FOIS
# ============================================================================

def test_an_intention_id_is_never_reused(tmp_path):
    _proposer(tmp_path, "canary-1")
    avant = _octets(tmp_path)
    with pytest.raises(ExecutionRefusal, match="déjà utilisé"):
        _proposer(tmp_path, "canary-1", frontiere=1)
    assert _octets(tmp_path) == avant


def test_a_cloid_is_never_proposed_twice(tmp_path):
    _proposer(tmp_path, "canary-1", frontiere=1)
    avant = _octets(tmp_path)
    with pytest.raises(ExecutionRefusal, match="déjà proposé"):
        _proposer(tmp_path, "canary-2", frontiere=1)
    assert _octets(tmp_path) == avant


def test_a_nonce_is_never_reused(tmp_path):
    constant = lambda: "nonce-doublure-fixe"            # noqa: E731
    _proposer(tmp_path, "canary-1", nonces=constant)
    avant = _octets(tmp_path)
    with pytest.raises(ExecutionRefusal, match="nonce"):
        _proposer(tmp_path, "canary-2", frontiere=2, nonces=constant)
    assert _octets(tmp_path) == avant


# ============================================================================
# UNE SEULE INTENTION VIVANTE PAR (strategy_id, coin)
# ============================================================================

def test_the_living_intention_is_invalidated_before_the_new_one(tmp_path):
    _proposer(tmp_path, "canary-1", frontiere=1)
    _proposer(tmp_path, "canary-2", frontiere=2)
    assert _evenements(tmp_path) == [("proposée", "canary-1"),
                                     ("invalidée", "canary-1"),
                                     ("proposée", "canary-2")]
    invalidee = R.read(_chemins(tmp_path)[0])["lines"][1]
    assert invalidee["remplacee_par"] == "canary-2"
    assert invalidee["raison"] == "nouvelle proposition"


def test_an_approved_but_unconsumed_intention_is_invalidated_too(tmp_path):
    _proposer(tmp_path, "canary-1", frontiere=1)
    _decider(_chemins(tmp_path)[1], "canary-1")
    assert _juger(tmp_path, "canary-1")["consommable"]
    _proposer(tmp_path, "canary-2", frontiere=2)
    verdict = _juger(tmp_path, "canary-1")
    assert not verdict["consommable"]
    assert "invalidée" in verdict["raison"]


def test_an_intention_in_flight_is_never_replaced(tmp_path):
    """Critère d'acceptation du lot (§2quater.6) : « aucune proposition
    n'efface une intention `consommée` sans `issue` »."""
    ci, _cd = _chemins(tmp_path)
    _proposer(tmp_path, "canary-1", frontiere=1)
    _ecrire_intentions(ci, {"event": "consommée", "intention_id": "canary-1"})
    avant = _octets(tmp_path)
    with pytest.raises(ExecutionRefusal, match="en vol"):
        _proposer(tmp_path, "canary-2", frontiere=2)
    assert _octets(tmp_path) == avant


@pytest.mark.parametrize("fins", [("consommée", "issue"), ("expirée",),
                                  ("invalidée",)],
                         ids=["consommee-avec-issue", "expiree", "invalidee"])
def test_a_terminal_intention_is_not_invalidated(tmp_path, fins):
    ci, _cd = _chemins(tmp_path)
    _proposer(tmp_path, "canary-1", frontiere=1)
    #: Une `expirée` porte sa raison et sa preuve (`lifecycle.fin_locale`) :
    #: sans elles, la fin serait incohérente, pas terminale.
    preuve = {"expirée": {"raison": "restart", "block": {"ligne": 1, "t": 1}}}
    _ecrire_intentions(ci, *({"event": f, "intention_id": "canary-1",
                              **preuve.get(f, {})} for f in fins))
    _proposer(tmp_path, "canary-2", frontiere=2)
    assert _evenements(tmp_path)[-1] == ("proposée", "canary-2")
    assert _evenements(tmp_path).count(("invalidée", "canary-1")) == (
        1 if "invalidée" in fins else 0)


def test_another_coin_is_another_key(tmp_path):
    _proposer(tmp_path, "canary-1", coin="BTC")
    _proposer(tmp_path, "canary-2", coin="ETH")
    assert ("invalidée", "canary-1") not in _evenements(tmp_path)


def test_another_strategy_is_another_key(tmp_path):
    _proposer(tmp_path, "canary-1", strategie=STRATEGIE)
    _proposer(tmp_path, "autre-1", strategie="autre-strategie-doublure")
    assert ("invalidée", "canary-1") not in _evenements(tmp_path)


INCOHERENCES = (
    ("deux-vivantes", lambda: [_ligne_proposee("canary-1", frontiere=1),
                               _ligne_proposee("canary-2", frontiere=2)],
     "intentions vivantes"),
    ("fin-posee-sur-une-consommee",
     lambda: [_ligne_proposee("canary-1"),
              {"event": "consommée", "intention_id": "canary-1"},
              {"event": "expirée", "intention_id": "canary-1"}],
     "incohérent"),
    ("proposition-sans-strategie",
     lambda: [{k: v for k, v in _ligne_proposee("canary-1").items()
               if k != "strategy_id"}],
     "sans strategy_id"),
)


@pytest.mark.parametrize("lignes,motif", [(l, m) for _i, l, m in INCOHERENCES],
                         ids=[i for i, _l, _m in INCOHERENCES])
def test_an_incoherent_key_is_refused_and_nothing_is_written(tmp_path, lignes,
                                                             motif):
    ci, _cd = _chemins(tmp_path)
    _ecrire_intentions(ci, *lignes())
    avant = _octets(tmp_path)
    with pytest.raises(ExecutionRefusal, match=motif):
        _proposer(tmp_path, "canary-9", frontiere=9)
    assert _octets(tmp_path) == avant


# ============================================================================
# LA PANNE ENTRE LES DEUX ÉCRITURES
# ============================================================================

def test_a_failure_between_invalidation_and_proposal_proposes_nothing(
        tmp_path):
    """`invalidée` écrite, `proposée` jamais : l'ancienne est terminale, la
    nouvelle n'existe pas — rien ne peut être approuvé ni consommé. Et
    l'écrivain s'arrête, en gardant son verrou."""
    _proposer(tmp_path, "canary-1", frontiere=1)
    proposant = _proposant(tmp_path)
    ecrire = proposant._writer.append
    appels = []

    def seconde_ecriture_leve(corps):
        appels.append(corps["event"])
        if len(appels) == 2:
            raise OSError("panne déclarée de la doublure")
        return ecrire(corps)

    proposant._writer.append = seconde_ecriture_leve
    try:
        with pytest.raises(OSError, match="doublure"):
            proposant.propose(_fiche_de("canary-2", frontiere=2), boundary=2)
        assert appels == ["invalidée", "proposée"]
        assert proposant.broken is not None
        with pytest.raises(ExecutionRefusal, match="brisé"):
            proposant.propose(_fiche_de("canary-3", frontiere=3), boundary=3)
    finally:
        proposant._writer.close()
    assert _evenements(tmp_path) == [("proposée", "canary-1"),
                                     ("invalidée", "canary-1")]
    # MÊME APPROUVÉE ET PUBLIÉE, une intention jamais proposée n'autorise
    # rien : la décision seule ne crée pas la proposition.
    _decider(_chemins(tmp_path)[1], "canary-2")
    assert "jamais proposée" in _juger(tmp_path, "canary-2")["raison"]


# ============================================================================
# DETTE NOMMÉE — deux écrivains d'intentions ne vivent pas ensemble
# ============================================================================

def test_a_proposer_and_a_consumer_cannot_hold_the_register_together(
        tmp_path):
    """Le verrou exclusif d'`intentions.jsonl` l'interdit. Le runner devra
    porter proposition et consommation sous un seul verrou — checkpoint : le
    câblage de l'ordre approuvé."""
    ci, cd = _chemins(tmp_path)
    proposant = _proposant(tmp_path)
    try:
        refus = construction_bornee(
            lambda: CS.Consumer(ci, decisions_path=cd,
                                journal_path=tmp_path / "journal.jsonl",
                                now=lambda: QUAND),
            proposant.close)
        assert isinstance(refus, ExecutionRefusal)
        assert "seconde instance" in str(refus)
    finally:
        proposant.close()
