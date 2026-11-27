"""HYPERLIQUID'S WEBSOCKET FEED, standard library only — mandate §3bis.

The follow subscribes to `activeAssetCtx` for each followed instrument.
Measured on the VPS on 2026-09-29: one message per second per instrument,
even when the price does not move, and pings answered within 5.5 s; so a
silence is a measured fact. `Connection.recv` returns one decoded message,
None when nothing arrived within the timeout, and raises `Dropped` when
the connection is gone. The follow pings every 5 seconds (`ping`).
Markets' candle collector (`candle_feed`) subscribes to the 1h `candle`
and the `trades` feeds of every market Markets shows, on its own connection
(`subscribe_to`); measured on 2026-11-23 from the Mac, a subscription to
a coin Hyperliquid does not know closed the connection.

No key and no signing: a public read feed. The framing (`encode`,
`read_frame`) is tested without a network.
"""
from __future__ import annotations

import base64
import json
import os
import select
import socket
import ssl
import struct
import threading

HOST, PATH = "api.hyperliquid.xyz", "/ws"


class Dropped(Exception):
    """The connection is closed or broken."""


def encode(payload: bytes, opcode: int = 0x1, *, mask: bytes = None) -> bytes:
    """A client frame (always masked, FIN set)."""
    mask = os.urandom(4) if mask is None else mask
    n = len(payload)
    if n < 126:
        head = bytes([0x80 | opcode, 0x80 | n])
    elif n < 65536:
        head = bytes([0x80 | opcode, 0x80 | 126]) + struct.pack(">H", n)
    else:
        head = bytes([0x80 | opcode, 0x80 | 127]) + struct.pack(">Q", n)
    return head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload))


def read_frame(read) -> tuple:
    """(fin, opcode, payload) of one frame; `read(n)` returns exactly n bytes."""
    b1, b2 = read(2)
    n = b2 & 0x7F
    if n == 126:
        n = struct.unpack(">H", read(2))[0]
    elif n == 127:
        n = struct.unpack(">Q", read(8))[0]
    mask = read(4) if b2 & 0x80 else None
    data = read(n)
    if mask:
        data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
    return bool(b1 & 0x80), b1 & 0x0F, data


class Connection:
    def __init__(self, sock):
        self.sock = sock
        self.lock = threading.Lock()
        self.buffer = b""

    def _read(self, n: int) -> bytes:
        while len(self.buffer) < n:
            try:
                chunk = self.sock.recv(65536)
            except (OSError, ssl.SSLError) as exc:
                raise Dropped(type(exc).__name__) from None
            if not chunk:
                raise Dropped("closed")
            self.buffer += chunk
        out, self.buffer = self.buffer[:n], self.buffer[n:]
        return out

    def _ready(self, timeout: float) -> bool:
        if self.buffer or (hasattr(self.sock, "pending") and self.sock.pending()):
            return True
        try:
            readable, _, _ = select.select([self.sock], [], [], timeout)
        except (OSError, ValueError) as exc:
            raise Dropped(type(exc).__name__) from None
        return bool(readable)

    def send(self, obj: dict) -> None:
        self._send(encode(json.dumps(obj).encode()))

    def _send(self, frame: bytes) -> None:
        with self.lock:
            try:
                self.sock.sendall(frame)
            except (OSError, ssl.SSLError) as exc:
                raise Dropped(type(exc).__name__) from None

    def subscribe(self, coin: str) -> None:
        self.send({"method": "subscribe", "subscription": {"type": "activeAssetCtx", "coin": coin}})

    def unsubscribe(self, coin: str) -> None:
        self.send({"method": "unsubscribe",
                   "subscription": {"type": "activeAssetCtx", "coin": coin}})

    def subscribe_to(self, subscription: dict) -> None:
        """Any public subscription (`candle`, …): the Markets candle collector's (`candle_tails`)."""
        self.send({"method": "subscribe", "subscription": subscription})

    def unsubscribe_from(self, subscription: dict) -> None:
        self.send({"method": "unsubscribe", "subscription": subscription})

    def ping(self) -> None:
        self.send({"method": "ping"})

    def recv(self, timeout: float = 1.0) -> "dict | None":
        """One decoded text message, None on timeout; control frames handled."""
        payload = b""
        while True:
            if not payload and not self._ready(timeout):
                return None
            fin, opcode, data = read_frame(self._read)
            if opcode == 0x8:
                raise Dropped("close frame")
            if opcode == 0x9:
                self._send(encode(data, 0xA))
                continue
            if opcode == 0xA:
                continue
            payload += data
            if fin:
                try:
                    return json.loads(payload)
                except ValueError:
                    return None

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


def connect(*, host: str = HOST, timeout: float = 15.0) -> Connection:
    try:
        raw = socket.create_connection((host, 443), timeout=timeout)
        sock = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
        key = base64.b64encode(os.urandom(16)).decode()
        sock.sendall((f"GET {PATH} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\n"
                      f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
                      f"Sec-WebSocket-Version: 13\r\n\r\n").encode())
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = sock.recv(1)
            if not chunk:
                raise Dropped("closed during the handshake")
            head += chunk
    except (OSError, ssl.SSLError) as exc:
        raise Dropped(type(exc).__name__) from None
    if b" 101 " not in head.split(b"\r\n")[0]:
        raise Dropped("handshake refused")
    conn = Connection(sock)
    conn.buffer = head.split(b"\r\n\r\n", 1)[1]
    return conn
