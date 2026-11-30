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


def served(proc, url: str, log=None, within: float = 60.0) -> None:
    """A TEST'S OWN SERVER ANSWERING, OR A FAILURE THAT SAYS WHY (lot 0 of discovery 79, 2026-11-30: at 24 workers the
    `stack` fixture's dashboard was not up within its 10 s, the loop gave up in silence, and the page failed 30 s later
    on `ERR_CONNECTION_REFUSED`): `url` read until it answers, `within` seconds at most; the process exiting first, or
    the time passing, raises with its exit code and its own log."""
    import http.client
    import time
    from urllib.parse import urlsplit
    #: PLAIN HTTP ON THIS MACHINE, BY `http.client` — `urllib.request.urlopen` is sealed in every test
    #: (`tests/conftest.py`): the loop this replaces never saw its server answer and always waited its 10 s
    where = urlsplit(url)
    end = time.monotonic() + within
    while True:
        if proc.poll() is not None:
            raise RuntimeError(f"the test server exited ({proc.returncode}) before {url} answered: {_tail(log)}")
        try:
            c = http.client.HTTPConnection(where.hostname, where.port, timeout=2)
            try:
                c.request("GET", where.path or "/")
                if c.getresponse().status < 500:
                    return
            finally:
                c.close()
        except OSError:
            pass
        if time.monotonic() > end:
            raise RuntimeError(f"the test server did not answer {url} within {within:.0f} s: {_tail(log)}")
        time.sleep(0.1)


def _tail(log) -> str:
    try:
        return "…" + open(log, errors="replace").read()[-800:] if log else "(no log)"
    except OSError:
        return "(its log unreadable)"
