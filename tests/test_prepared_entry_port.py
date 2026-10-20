"""THE PREPARED ENTRY'S PORT (Mainnet readiness plan, M3, lot P1; ratified by Vincent 2026-10-19).

A sheet sealed `order: limit · tif: Gtc` leaves as ONE grouped call (`bulk_orders`, `grouping: normalTpsl`): the
parent, a limit Gtc at the sheet's exact price and quantity, and its child, a stop-loss trigger at market for the same
size, reduce-only, under our own derived `cloid` — the stop attached to the parent, the option Vincent chose to prove
(D5), never a fallback. The parent's answer is read alone, as every order answer is; the child's status is reported
as the exchange gives it, never guessed (undocumented before the fill: the P1 measurement establishes it). The
immediate path (no prepared fields: an Ioc limit, one call) is unchanged, and the signed request's expiry is reset to
None after every call.
"""
from __future__ import annotations

import pytest

from openinterests.research.machine.execution import ExecutionRefusal, client_id
from openinterests.research.machine.l4 import approved_order as AO
from tests.l4_signer_double import StrictSigner, transport
from tests.test_l4_approved_order import (CLOID, COIN, FRONTIERE, ID, NA_MS, OUVERTURE, PRIX, QUANTITE, STRATEGIE,
                                          _accord, _fiche_ordre, _runner)
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture

pytestmark = pytest.mark.usefixtures("sdk_types")

LIMIT = {"order": "limit", "tif": "Gtc"}
STOP = 1950.0
CHILD = client_id(STRATEGIE, COIN, FRONTIERE, "attached_stop")


def both(parent=None, child=None):
    return {"status": "ok", "response": {"type": "order", "data": {"statuses": [
        parent if parent is not None else {"resting": {"oid": 11}},
        child if child is not None else "waitingForFill"]}}}


class GroupedSigner(StrictSigner):
    """The strict signer, and the grouped call the SDK pins (0.24.0: `bulk_orders(order_requests, builder,
    grouping)`): each request's `cloid` must already be the SDK's object."""

    __slots__ = ()

    def bulk_orders(self, order_requests, builder=None, grouping="na"):
        self.appels.append({"verbe": "bulk", "grouping": grouping, "expires_after": self.expires_after,
                            "requests": [{**r, "cloid": r["cloid"].to_raw()} for r in order_requests]})
        if self.leve is not None:
            raise self.leve
        return self.reponse


def _port(signer, stop=STOP, side="buy", within=None, **change):
    fiche = _fiche_ordre(side=side, **{**LIMIT, **change})
    return AO.ApprovedOrderPort(transport(signer), fiche, within, stop=stop, child_cloid=CHILD)


@pytest.mark.parametrize("side, buys, stop", [("buy", True, STOP), ("sell", False, 2070.0)])
def test_a_limit_leaves_with_its_attached_stop_in_one_grouped_call(side, buys, stop):
    signer = GroupedSigner(reponse=both())
    port = _port(signer, stop=stop, side=side)
    answer = port.place({**OUVERTURE, "side": 1 if buys else -1})
    assert answer["outcome"] == "accepted" and answer["oid"] == 11
    [call] = signer.appels
    assert call["verbe"] == "bulk" and call["grouping"] == "normalTpsl" and call["expires_after"] == NA_MS
    assert call["requests"] == [
        {"coin": COIN, "is_buy": buys, "sz": QUANTITE, "limit_px": PRIX, "order_type": {"limit": {"tif": "Gtc"}},
         "reduce_only": False, "cloid": CLOID},
        {"coin": COIN, "is_buy": not buys, "sz": QUANTITE, "limit_px": stop,
         "order_type": {"trigger": {"triggerPx": stop, "isMarket": True, "tpsl": "sl"}},
         "reduce_only": True, "cloid": CHILD}]
    assert answer["attached_stop"] == {"cloid": CHILD, "status": "waitingForFill", "refused": False}
    assert signer.expires_after is None


def test_the_immediate_path_is_one_ioc_order_and_takes_no_stop():
    signer = GroupedSigner()
    port = AO.ApprovedOrderPort(transport(signer), _fiche_ordre())
    assert port.place(dict(OUVERTURE))["outcome"] == "accepted"
    assert [(a["verbe"], a["type"]) for a in signer.appels] == [("order", {"limit": {"tif": "Ioc"}})]
    with pytest.raises(ExecutionRefusal, match="immediate"):
        AO.ApprovedOrderPort(transport(GroupedSigner()), _fiche_ordre(), stop=STOP, child_cloid=CHILD)


@pytest.mark.parametrize("stop, child, why", [
    (None, CHILD, "attached stop"),
    (STOP, None, "attached stop"),
    (PRIX, CHILD, "under the limit"),
    (2100.0, CHILD, "under the limit"),
    (float("nan"), CHILD, "unreadable"),
    (-1.0, CHILD, "unreadable"),
])
def test_a_limit_without_a_sound_attached_stop_is_refused_before_any_call(stop, child, why):
    signer = GroupedSigner()
    with pytest.raises(ExecutionRefusal, match=why):
        AO.ApprovedOrderPort(transport(signer), _fiche_ordre(**LIMIT), stop=stop, child_cloid=child)
    assert signer.appels == []


def test_a_short_limit_needs_its_stop_above():
    with pytest.raises(ExecutionRefusal, match="above the limit"):
        _port(GroupedSigner(), stop=1990.0, side="sell")


@pytest.mark.parametrize("within, ok", [
    (None, True),
    ({"qty": QUANTITE, "limit_px": PRIX}, True),
    ({"qty": QUANTITE / 2, "limit_px": PRIX}, False),
    ({"qty": QUANTITE, "limit_px": PRIX - 1}, False),
])
def test_a_limit_is_sent_at_the_confirmed_price_and_quantity_exactly(within, ok):
    signer = GroupedSigner(reponse=both())
    if ok:
        _port(signer, within=within).place(dict(OUVERTURE))
        assert signer.appels[0]["requests"][0]["limit_px"] == PRIX
    else:
        with pytest.raises(ExecutionRefusal, match="exactly"):
            _port(signer, within=within)
        assert signer.appels == []


@pytest.mark.parametrize("reponse, outcome", [
    ({"status": "ok", "response": {"type": "order", "data": {"statuses": [{"resting": {"oid": 11}}]}}}, "unknown"),
    (both(parent={"error": "Insufficient margin"}), "rejected"),
    (both(parent={"filled": {"oid": 11, "totalSz": "0.0005", "avgPx": "2009"}}), "accepted"),
    ({"status": "err"}, "unknown"),
])
def test_the_parents_answer_is_read_alone_and_one_status_short_is_unknown(reponse, outcome):
    signer = GroupedSigner(reponse=reponse)
    assert _port(signer).place(dict(OUVERTURE))["outcome"] == outcome
    assert signer.expires_after is None


def test_a_refused_child_is_reported_never_hidden():
    signer = GroupedSigner(reponse=both(child={"error": "Invalid TP/SL price"}))
    answer = _port(signer).place(dict(OUVERTURE))
    assert answer["outcome"] == "accepted"
    assert answer["attached_stop"]["refused"] is True and "Invalid TP/SL price" in answer["attached_stop"]["status"]


def test_a_failure_during_the_grouped_call_is_unknown_and_the_expiry_reset():
    signer = GroupedSigner(leve=RuntimeError("cut"))
    assert _port(signer).place(dict(OUVERTURE))["outcome"] == "unknown"
    assert signer.expires_after is None
    with pytest.raises(ExecutionRefusal, match="déjà émis"):
        _port_again = _port(GroupedSigner())
        _port_again.place(dict(OUVERTURE))
        _port_again.place(dict(OUVERTURE))


def test_the_runner_attaches_the_stop_under_its_derived_cloid(tmp_path):
    _accord(tmp_path, **LIMIT)
    signer = GroupedSigner(reponse=both())
    runner = _runner(tmp_path, signer)
    try:
        runner.envoyer(ID, boundary=FRONTIERE, stop=STOP)
    finally:
        runner.close()
    [call] = signer.appels
    assert [r["cloid"] for r in call["requests"]] == [CLOID, CHILD]


def test_the_child_is_announced_before_the_network_and_a_failed_announce_sends_nothing():
    said, signer = [], GroupedSigner(reponse=both())
    fiche = _fiche_ordre(**LIMIT)
    port = AO.ApprovedOrderPort(transport(signer), fiche, stop=STOP, child_cloid=CHILD,
                                announce=lambda line: said.append((line, len(signer.appels))))
    port.place(dict(OUVERTURE))
    [(line, calls_before)] = said
    assert calls_before == 0 and line["cloid"] == CHILD and line["intent"] == "attached_stop"
    assert line["reduce_only"] and line["kind"] == "stop" and line["side"] == -1 and line["qty"] == QUANTITE

    def fails(_line):
        raise OSError("journal")
    signer = GroupedSigner(reponse=both())
    with pytest.raises(OSError):
        AO.ApprovedOrderPort(transport(signer), fiche, stop=STOP, child_cloid=CHILD, announce=fails).place(
            dict(OUVERTURE))
    assert signer.appels == []
