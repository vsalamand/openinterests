"""The tests' ports (`tests/ports.py`): outside every system's ephemeral range, one block per worker, never twice."""
from __future__ import annotations

import socket

from tests import ports


def test_a_test_s_ports_are_below_every_ephemeral_range_each_handed_out_once(monkeypatch):
    monkeypatch.setenv("PYTEST_XDIST_WORKER", "gw2")
    got = [ports.free_port() for _ in range(50)]
    assert len(set(got)) == 50
    assert all(ports.BASE + 2 * ports.BLOCK <= p < ports.BASE + 3 * ports.BLOCK < 32768 for p in got), got


def test_a_port_held_is_never_handed_out(monkeypatch):
    monkeypatch.setenv("PYTEST_XDIST_WORKER", "gw5")
    first = ports.free_port()
    with socket.socket() as held:
        held.bind(("127.0.0.1", first + 1))
        assert ports.free_port() != first + 1


def test_every_test_takes_its_ports_from_the_helper():
    """No test draws a port from the system's ephemeral range any more (binding port 0 and releasing it)."""
    from pathlib import Path
    here = Path(__file__).parent
    found = [p.name for p in here.glob("*.py") if p.name != "ports.py"
             and any(f'bind(("{h}", 0))' in p.read_text() for h in ("127.0.0.1", "localhost", ""))]
    assert not found, found
