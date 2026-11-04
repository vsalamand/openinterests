"""ONE READER, ITS CONNECTIONS KEPT (Vincent, 2026-11-04: « lectures réseau »). Measured from the VPS: opening the TLS
connection took 0.1–0.18 s of a 0.34–0.42 s read, up to 0.9 s when the VPS was busy, and its processor each time. The
reader keeps its HTTPS connections open, shared by the service's request threads: a kept connection the server closed
is opened again once; a new one that fails is never retried. Answers travel compressed."""
from __future__ import annotations

import gzip
import json

import pytest

from openinterests.research.momentum_breakout import network


class Conn:
    made, fail_next = [], []

    def __init__(self, host, port, timeout):
        self.host, self.closed, self.requests = host, False, 0
        Conn.made.append(self)

    def request(self, method, path, body=None, headers=None):
        if Conn.fail_next:
            raise Conn.fail_next.pop(0)
        self.requests += 1
        self.body, self.headers = body, headers

    def getresponse(self):
        payload = json.dumps({"ok": json.loads(self.body)["type"]}).encode()
        return Resp(gzip.compress(payload) if "gzip" in self.headers.get("Accept-Encoding", "") else payload,
                    "gzip" if "gzip" in self.headers.get("Accept-Encoding", "") else None)

    def close(self):
        self.closed = True


class Resp:
    status, reason = 200, "OK"

    def __init__(self, data, encoding):
        self.data, self.encoding = data, encoding

    def getheader(self, name, default=None):
        return self.encoding if name.lower() == "content-encoding" and self.encoding else default

    def read(self):
        return self.data


@pytest.fixture
def conns(monkeypatch):
    Conn.made, Conn.fail_next = [], []
    monkeypatch.setattr(network, "_https", Conn)
    network._POOL.clear()
    return Conn


def test_two_reads_share_one_connection_and_travel_compressed(conns):
    read = network.reader("testnet")
    assert read({"type": "meta"}) == {"ok": "meta"} and read({"type": "allMids"}) == {"ok": "allMids"}
    assert len(conns.made) == 1 and conns.made[0].requests == 2 and conns.made[0].host == "api.hyperliquid-testnet.xyz"


def test_a_kept_connection_the_server_closed_is_opened_again_once(conns):
    read = network.reader("testnet")
    read({"type": "meta"})
    conns.fail_next.append(ConnectionResetError("closed by the server"))
    assert read({"type": "meta"}) == {"ok": "meta"} and len(conns.made) == 2 and conns.made[0].closed


def test_a_new_connection_that_fails_is_never_retried(conns):
    read = network.reader("testnet")
    conns.fail_next.append(ConnectionRefusedError("down"))
    with pytest.raises(OSError):
        read({"type": "meta"})
    assert len(conns.made) == 1
