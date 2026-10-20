"""THE P1 MEASUREMENT TOOL (Mainnet readiness plan, M3): Testnet only, far from the price, the port's exact grouped
shape, every reading raw in its journal — proved on a double, nothing sent anywhere."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from openinterests.research.machine.execution import client_id

_spec = importlib.util.spec_from_file_location(
    "measure", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "prepared_entry_measure.py")
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)


def both(parent):
    return {"status": "ok", "response": {"type": "order", "data": {"statuses": [parent, "waitingForFill"]}}}


class Signer:
    def __init__(self, answer):
        self.calls, self.answer, self.expires = [], answer, "unset"

    def set_expires_after(self, v):
        self.expires = v

    def bulk_orders(self, requests, builder, grouping):
        self.calls.append((requests, grouping, self.expires))
        return self.answer


class Transport:
    network, account_address = "testnet", "0x" + "c2" * 20

    def __init__(self, mid=2000.0, answer=None, cancel="accepted"):
        self.signer = Signer(answer or both({"resting": {"oid": 5}}))
        self.mid, self.infos, self.cancels, self.cancel_outcome = mid, [], [], cancel

    def _info(self, body):
        self.infos.append(body["type"])
        return {"ETH": str(self.mid)} if body["type"] == "allMids" else {"type": body["type"]}

    def _signing(self):
        return self.signer

    def cancel(self, cloid, coin):
        self.cancels.append((cloid, coin))
        return {"outcome": self.cancel_outcome}


def _run(tmp_path, transport, **kw):
    args = dict(coin="ETH", side_buy=True, price=1500.0, size=0.01, stop=1400.0)
    args.update(kw)
    out = tmp_path / "measure.jsonl"
    code = M.measure(transport, out=out, clock=lambda: 1792400000.0, sleep=lambda s: None, **args)
    return code, [json.loads(l) for l in out.read_text().splitlines()] if out.exists() else []


def test_it_places_the_ports_exact_grouped_shape_far_from_the_price_and_reads_everything(tmp_path):
    t = Transport()
    code, lines = _run(tmp_path, t)
    assert code == 0
    [(requests, grouping, expires)] = t.signer.calls
    parent, child = client_id(M.NAME, "ETH", 1792400000, "open"), client_id(M.NAME, "ETH", 1792400000, "attached_stop")
    assert grouping == "normalTpsl" and expires is None
    assert requests[0] == {"coin": "ETH", "is_buy": True, "sz": 0.01, "limit_px": 1500.0,
                           "order_type": {"limit": {"tif": "Gtc"}}, "reduce_only": False, "cloid": parent}
    assert requests[1]["order_type"] == {"trigger": {"triggerPx": 1400.0, "isMarket": True, "tpsl": "sl"}}
    assert requests[1]["cloid"] == child and requests[1]["reduce_only"] is True
    assert t.cancels == [(parent, "ETH")]
    assert [l["step"] for l in lines] == ["intent", "before", "placed", "resting", "resting_later", "cancel",
                                          "after_cancel"]
    for step in ("before", "resting", "after_cancel"):
        line = next(l for l in lines if l["step"] == step)
        assert set(line) >= {"clearinghouse", "open_orders", "statuses"} and set(line["statuses"]) == {parent, child}
    assert next(l for l in lines if l["step"] == "placed")["answer"]["attached_stop"]["status"] == "waitingForFill"


@pytest.mark.parametrize("kw, why", [
    (dict(price=1900.0), "not far"),
    (dict(side_buy=False, price=2100.0, stop=2300.0), "not far"),
    (dict(stop=1600.0), "wrong side"),
    (dict(side_buy=False, price=2500.0, stop=2400.0), "wrong side"),
])
def test_a_price_not_far_or_a_stop_on_the_wrong_side_is_refused_before_any_order(tmp_path, kw, why):
    t = Transport()
    with pytest.raises(M.Refused, match=why):
        _run(tmp_path, t, **kw)
    assert t.signer.calls == [] and t.cancels == []


@pytest.mark.parametrize("answer, cancel", [
    (both({"filled": {"oid": 5, "totalSz": "0.01", "avgPx": "1500"}}), "accepted"),
    (both({"error": "Insufficient margin"}), "accepted"),
    (None, "unknown"),
])
def test_an_outcome_to_look_at_exits_3(tmp_path, answer, cancel):
    assert _run(tmp_path, Transport(answer=answer, cancel=cancel))[0] == 3


@pytest.mark.parametrize("net", ["mainnet", ""])
def test_any_network_but_testnet_is_refused_before_anything(net, tmp_path):
    assert M.main(["--coin", "ETH", "--price", "1500", "--size", "0.01", "--stop", "1400", "--out",
                   str(tmp_path / "m.jsonl")], environ={"OI_NETWORK": net}) == 2
    assert not (tmp_path / "m.jsonl").exists()
