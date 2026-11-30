"""A TEST'S PORTS, NEVER ANOTHER'S (full proof 46389010085: a port chosen by binding 0 and released, then taken before
the test's own server bound it — by another worker's server or an outbound connection, both drawing from the system's
ephemeral range —; the dashboard died, the page waited 30 s for a server that was not its own).

Each pytest worker takes its ports from its own block, below every system's ephemeral range (Linux 32768–60999, macOS
49152–65535): no outbound connection takes one, no other worker draws from it, and this worker hands each out once."""
from __future__ import annotations

import itertools
import os
import socket
import threading

BASE, BLOCK, WORKERS = 20000, 1000, 12              # 20000 – 31999
_lock, _next = threading.Lock(), itertools.count()


def _worker() -> int:
    w = os.environ.get("PYTEST_XDIST_WORKER", "")   # "gw3" under xdist
    return int(w[2:]) % WORKERS if w.startswith("gw") and w[2:].isdigit() else 0


def free_port() -> int:
    """A port of this worker's block nothing listens on now, never handed out before by this worker."""
    start = BASE + _worker() * BLOCK
    with _lock:
        for _ in range(BLOCK):
            port = start + next(_next) % BLOCK
            with socket.socket() as s:
                try:
                    s.bind(("127.0.0.1", port))
                except OSError:
                    continue
            return port
    raise OSError(f"no free port in block {start}–{start + BLOCK - 1}")
