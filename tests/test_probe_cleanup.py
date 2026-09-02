"""La sonde testnet nettoie ce qu'elle ouvre — ou le dit fort.

Mandat Vincent 2026-09-02 : « nettoie tout ordre créé avec un nombre borné
de tentatives, puis relit l'état exchange. Si un ordre ou une position
subsiste, elle échoue bruyamment [...]. Elle ne boucle jamais indéfiniment
et ne transforme jamais une erreur d'annulation en succès. »

Aucun réseau n'est touché ici : un faux transport joue les pannes.
"""
import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
_spec = importlib.util.spec_from_file_location(
    "probe_cloid_contract", REPO / "scripts" / "probe_cloid_contract.py")
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)

ROW = {"cloid": "0xabc", "coin": "BTC", "sz": 0.001}
POS = {"position": {"coin": "BTC", "szi": "0.001"}}


class FakeTx:
    """network / account_address / open_orders / positions / cancel."""

    def __init__(self, orders=None, positions=None, cancel_raises=0,
                 clears_after=None, read_raises=0):
        self.network, self.account_address = "testnet", "0xACCOUNT"
        self.orders = list(orders or [])
        self.positions_ = list(positions or [])
        self.cancel_raises = cancel_raises
        self.clears_after = clears_after
        self.read_raises = read_raises
        self.cancels = 0
        self.reads = 0

    def cancel(self, cloid):
        self.cancels += 1
        if self.cancels <= self.cancel_raises:
            raise ConnectionError("exchange injoignable")
        if self.clears_after is not None and self.cancels >= self.clears_after:
            self.orders, self.positions_ = [], []
        return {"status": "ok"}

    def open_orders(self):
        self.reads += 1
        if self.reads <= self.read_raises:
            raise ConnectionError("lecture impossible")
        return list(self.orders)

    def positions(self):
        return list(self.positions_)


def test_cleanup_concludes_only_on_a_RE_READ_of_the_exchange():
    """Une annulation acceptée n'est pas une annulation constatée."""
    tx = FakeTx(orders=[ROW], clears_after=1)
    rep = P.cleanup(tx, "0xabc", pause=lambda s: None)
    assert rep["clean"] and tx.reads >= 1


def test_cleanup_never_calls_a_cancel_error_a_success():
    """L'ordre est toujours là : la sonde ne prétend PAS avoir nettoyé."""
    tx = FakeTx(orders=[ROW], cancel_raises=99)
    rep = P.cleanup(tx, "0xabc", attempts=3, pause=lambda s: None)
    assert rep["clean"] is False
    assert len(rep["errors"]) == 3
    assert rep["left"]["orders"] == [ROW]


def test_cleanup_is_BOUNDED_and_never_loops_forever():
    tx = FakeTx(orders=[ROW])
    rep = P.cleanup(tx, "0xabc", attempts=4, pause=lambda s: None)
    assert rep["clean"] is False and tx.cancels == 4


def test_cleanup_retries_and_succeeds_within_the_bound():
    """Une panne passagère ne doit pas condamner la sonde."""
    tx = FakeTx(orders=[ROW], cancel_raises=2, clears_after=3)
    rep = P.cleanup(tx, "0xabc", attempts=5, pause=lambda s: None)
    assert rep["clean"] and rep["attempts"] == 3 and len(rep["errors"]) == 2


def test_an_UNREADABLE_exchange_is_never_reported_clean():
    """Ne pas pouvoir lire n'est pas « rien à voir ». Fail-closed."""
    tx = FakeTx(orders=[], read_raises=99)
    rep = P.cleanup(tx, "0xabc", attempts=2, pause=lambda s: None)
    assert rep["clean"] is False and rep["left"] is None


def test_a_residual_POSITION_also_fails_the_cleanup():
    """La sonde place un limite non exécutable ; s'il a tout de même été
    rempli, ce qui reste est une POSITION, pas un ordre."""
    tx = FakeTx(orders=[], positions=[POS])
    rep = P.cleanup(tx, "0xabc", attempts=2, pause=lambda s: None)
    assert rep["clean"] is False and rep["left"]["positions"] == [POS]


def test_a_zero_size_position_row_is_not_residue():
    tx = FakeTx(orders=[], positions=[{"position": {"coin": "BTC",
                                                    "szi": "0.0"}}])
    assert P.cleanup(tx, "0xabc", pause=lambda s: None)["clean"]


def test_the_failure_is_LOUD_and_carries_what_manual_cleanup_needs():
    tx = FakeTx(orders=[ROW], positions=[POS], cancel_raises=99)
    rep = P.cleanup(tx, "0xabc", attempts=2, pause=lambda s: None)
    out = []
    P.report_dirty(rep, tx, "0xabc", log=out.append)
    txt = "\n".join(out)
    assert "ÉCHEC DE NETTOYAGE" in txt
    for needed in ("testnet", "0xACCOUNT", "0xabc", "À LA MAIN",
                   "exchange injoignable"):
        assert needed in txt, needed
    assert "BTC" in txt        # l'ordre ET la position sont énumérés


def test_an_indeterminate_state_is_named_as_such_in_the_report():
    tx = FakeTx(read_raises=99)
    rep = P.cleanup(tx, "0xabc", attempts=1, pause=lambda s: None)
    out = []
    P.report_dirty(rep, tx, "0xabc", log=out.append)
    assert "INDÉTERMINÉ" in "\n".join(out)
