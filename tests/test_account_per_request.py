"""THE ACCOUNT IS CARRIED BY EACH REQUEST, NEVER BY THE PROCESS (beta Mainnet mandate rev. 3, §4.1, §10.2; plan A2, lot L1).

The decisions service is a threaded HTTP server. The account a page names — the chip, its menu, the risk dot — and the
figures Portfolio reads were module globals swapped by a context manager: two requests rendering at once could each
show the other's account. These tests are the exact counter-case: two renders interleaved on two threads, and a
background job started inside one render while the other runs; each shows only its own account."""
from __future__ import annotations

import threading

from openinterests.research.momentum_breakout import portfolio_page, ui

A, B = "0x" + "a" * 40, "0x" + "b" * 40


def _interleaved(render_a, render_b):
    """A enters its account, then B enters its own, then A renders while B is still inside: the order that mixed them."""
    a_in, b_in, out = threading.Event(), threading.Event(), {}

    def first():
        with ui.account(A, 3):
            a_in.set()
            b_in.wait(5)
            out["a"] = render_a()

    def second():
        a_in.wait(5)
        with ui.account(B, 1):
            b_in.set()
            out["b"] = render_b()
            done.wait(5)

    done = threading.Event()
    t1, t2 = threading.Thread(target=first), threading.Thread(target=second)
    t1.start(), t2.start()
    t1.join(5)
    done.set()
    t2.join(5)
    return out


def test_two_renders_at_once_each_name_their_own_account():
    out = _interleaved(lambda: ui.account_chip(None), lambda: ui.account_chip(None))
    assert "0xaaaa…aaaa" in out["a"] and "0xbbbb" not in out["a"]
    assert "0xbbbb…bbbb" in out["b"] and "0xaaaa" not in out["b"]


def test_the_risk_dot_is_the_render_s_own():
    out = _interleaved(lambda: ui.risk_incomplete(), lambda: ui.risk_incomplete())
    assert out == {"a": False, "b": True}


def test_no_account_outside_a_render():
    assert ui.account_chip(None) == ""
    with ui.account(A, 3):
        assert ui.account_chip(None)
    assert ui.account_chip(None) == "" and ui.ACCOUNT is None and ui.RISK_STEPS is None


def test_a_background_job_keeps_the_account_it_was_started_in():
    """`Desk._background` starts a thread: it must carry the account of the request that started it, not none and not
    another request's."""
    from openinterests.research.momentum_breakout.web_decide import Desk
    seen, started = {}, threading.Event()

    def job():
        started.wait(5)
        seen["job"] = ui.account_chip(None)

    with ui.account(A, 3):
        Desk._background(None, job)
    with ui.account(B, 3):
        started.set()
        for _ in range(500):
            if "job" in seen:
                break
            threading.Event().wait(0.01)
    assert "0xaaaa…aaaa" in seen["job"]


def test_portfolio_s_figures_are_the_render_s_own(monkeypatch):
    """Portfolio's head, stats and value are read once per render (`scope`): two renders at once keep their own."""
    def reads(root, address, now_ms, read=None, state=None):
        return {"portfolio": None, "state": None, "fills": None, "funding": None, "spot": None, "address": address}
    monkeypatch.setattr(portfolio_page, "reads", reads)
    monkeypatch.setattr(portfolio_page, "head", lambda portfolio, state, now_ms: f"HEAD:{threading.current_thread().name}")
    monkeypatch.setattr(portfolio_page, "stats", lambda *a: f"STATS:{threading.current_thread().name}")
    a_in, b_in, done, out = threading.Event(), threading.Event(), threading.Event(), {}

    def first():
        with portfolio_page.scope("r", A, now_ms=1):
            a_in.set()
            b_in.wait(5)
            out["a"] = (portfolio_page.HEAD, portfolio_page.STATS)

    def second():
        a_in.wait(5)
        with portfolio_page.scope("r", B, now_ms=1):
            b_in.set()
            done.wait(5)

    t1 = threading.Thread(target=first, name="ta")
    t2 = threading.Thread(target=second, name="tb")
    t1.start(), t2.start()
    t1.join(5)
    done.set()
    t2.join(5)
    assert out["a"] == ("HEAD:ta", "STATS:ta")
    assert portfolio_page.HEAD == "" and portfolio_page.VALUE is None


def test_portfolio_s_figures_end_with_their_render(monkeypatch):
    """In the same thread: once the render's `scope` is left, Portfolio reads no figure of it any more."""
    monkeypatch.setattr(portfolio_page, "reads", lambda root, address, now_ms, read=None, state=None: {
        "portfolio": None, "state": None, "fills": None, "funding": None, "spot": None})
    monkeypatch.setattr(portfolio_page, "head", lambda portfolio, state, now_ms: "HEAD:A")
    monkeypatch.setattr(portfolio_page, "stats", lambda *a: "STATS:A")
    with portfolio_page.scope("r", A, now_ms=1):
        assert portfolio_page.HEAD == "HEAD:A"
    assert portfolio_page.HEAD == "" and portfolio_page.STATS == "" and portfolio_page.NOW_MS is None
