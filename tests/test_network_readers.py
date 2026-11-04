"""EVERY READING OF THE ACCOUNT GOES TO THE CIRCUIT'S NETWORK (Mainnet readiness plan, M1, part 2).

The approval service's quote, the pages' account and positions, the resting orders, the fills, the funding, the
order card's funding rate, the Profile's account and the Builder preview's account all read the network the units
declare — Testnet's `info` on Testnet, Mainnet's on Mainnet —, and the pages' live prices follow it. A request is
caught before it leaves: nothing reaches a network.
"""
from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import market, network, order_funding, profile, trades, web

ROOT = Path(__file__).resolve().parents[1]
URLS = {"testnet": "https://api.hyperliquid-testnet.xyz/info", "mainnet": "https://api.hyperliquid.xyz/info"}


def _editor():
    spec = importlib.util.spec_from_file_location("strategy_editor", ROOT / "scripts" / "machine" / "strategy_editor.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


READS = {
    "the one reader": lambda: network.reader()({"type": "meta"}),
    "the account (pages)": lambda: market.account_state("0xabc"),
    "the marks (pages)": lambda: web.testnet_marks(dexes=()),
    "the fills": lambda: trades._read_fills("0xabc"),
    "the funding": lambda: trades._read_funding("0xabc", 0),
    "the book (positions)": lambda: trades.read_book({"type": "frontendOpenOrders", "user": "0xabc"}),
    "the order card's funding rate": lambda: order_funding._post({"type": "fundingHistory", "coin": "BTC"}),
    "the Profile's account": lambda: profile._post({"type": "userAbstraction", "user": "0xabc"}),
    "the Builder preview's account": lambda: _editor()._testnet({"type": "clearinghouseState", "user": "0xabc"}),
}


@pytest.mark.parametrize("net", ["testnet", "mainnet"])
@pytest.mark.parametrize("what", sorted(READS))
def test_every_reading_goes_to_the_circuit_s_network(what, net, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", net)
    seen = []

    def urlopen(req, timeout=None):
        seen.append(req.full_url)
        return io.BytesIO(json.dumps({} if "allMids" in req.data.decode() else []).encode())
    monkeypatch.setattr("urllib.request.urlopen", urlopen)

    class Kept:
        """The one reader's kept connection (2026-11-04): where it goes, caught before it leaves."""
        def __init__(self, host, port, timeout):
            self.host = host

        def request(self, method, path, body=None, headers=None):
            seen.append(f"https://{self.host}{path}")
            raise ConnectionRefusedError("caught")

        def close(self):
            pass
    monkeypatch.setattr(network, "_https", Kept)
    network._POOL.clear()
    try:
        READS[what]()
    except Exception:                                   # noqa: BLE001 — the answer's shape is not the point here
        pass
    assert seen and set(seen) == {URLS[net]}, (what, seen)


@pytest.mark.parametrize("net, tag", [("testnet", "test"), ("mainnet", "main")])
def test_the_pages_live_prices_follow_the_circuit(net, tag, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", net)
    assert market.net_tag() == tag
    assert market._price_now("BTC", None, {"BTC": "100"})[1] == tag
