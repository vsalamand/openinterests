"""THE ASSET PAGE FOR NOBODY, ONE RENDER AT A TIME, ITS BYTES KEPT A FEW SECONDS (Fable's decision of 2026-11-24; the
measure on the local stack, each render made to cost the VPS's 0.7 s of CPU: one sessionless page a second took Cancel
from 3.84 s to 5.01 s, two a second to 10.37 s — the renders took the single CPU, and the GIL, from the exits).

- At most one render at a time, process-wide (PAGE_ONE): an exit shares the CPU with one render, never with K.
- Its bytes kept PAGE_KEPT_S per exact query (slug, from, trade, idea, closed — never a cookie nor an account: the page
  is rendered for nobody, the same bytes for everyone), its gzip made once: K requests of one page in the window, one
  render.
- A request waits for the render at most PAGE_WAIT_S; past it, the bytes kept within the window if any, else « Busy »
  (503) — never an unbounded queue. A kept answer is never older than PAGE_KEPT_S."""
from __future__ import annotations

import gzip
import http.client
import threading
import time

import pytest

from openinterests.app import web_decide as W
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


@pytest.fixture
def served(tmp_path, sdk_types, monkeypatch):  # noqa: F811
    from types import SimpleNamespace
    from tests.test_asset_page import scene
    s = scene(tmp_path)
    renders, live, most = [], [0], [0]
    real = type(s.desk).asset_page
    guard = threading.Lock()

    def page(self, slug, *a, **k):
        with guard:
            live[0] += 1
            most[0] = max(most[0], live[0])
        try:
            time.sleep(getattr(s, "render_s", 0.0))
            renders.append(slug)
            return real(self, slug, *a, **k)
        finally:
            with guard:
                live[0] -= 1
    monkeypatch.setattr(type(s.desk), "asset_page", page)
    clock = [1000.0]
    monkeypatch.setattr(W, "_page_now", lambda: clock[0])
    server = W.serve(s.desk, 0)
    yield SimpleNamespace(s=s, port=server.server_address[1], renders=renders, most=most, clock=clock)
    server.shutdown()


def _get(port, query, **headers):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    c.request("GET", f"{W.ASSET_PAGE_PATH}?{query}", headers=headers)
    r = c.getresponse()
    got = r.status, r.read(), dict(r.getheaders())
    c.close()
    return got


def _together(port, queries) -> list:
    out = [None] * len(queries)

    def one(i, q):
        out[i] = _get(port, q)
    threads = [threading.Thread(target=one, args=(i, q)) for i, q in enumerate(queries)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return out


def test_k_requests_of_one_page_in_the_window_render_it_once(served):
    served.s.render_s = 0.3
    got = _together(served.port, ["slug=avax&from=0"] * 6)
    assert {g[0] for g in got} == {200} and len({g[1] for g in got}) == 1
    assert served.renders == ["avax"]


def test_two_pages_render_one_at_a_time_and_both_are_served(served, monkeypatch):
    served.s.render_s = 0.3
    #: four renders in a row: the wait for a turn (4 s) is not what this test judges, and a loaded Mac passed it (503)
    monkeypatch.setattr(W, "PAGE_WAIT_S", 30.0)
    got = _together(served.port, ["slug=avax&from=0", "slug=btc&from=0", "slug=avax&from=1", "slug=btc&from=1"])
    assert [g[0] for g in got] == [200] * 4
    assert served.most[0] == 1 and sorted(served.renders) == ["avax", "avax", "btc", "btc"]


def test_the_key_is_the_exact_query_never_a_cookie(served):
    a = _get(served.port, "slug=avax&from=0", Cookie="oi_session=one")
    b = _get(served.port, "slug=avax&from=0", Cookie="oi_session=two")
    c = _get(served.port, "slug=avax&from=0&closed=7")
    assert a[1] == b[1] and served.renders == ["avax", "avax"] and c[0] == 200


def test_a_kept_page_is_never_older_than_the_window(served):
    _get(served.port, "slug=avax&from=0")
    served.clock[0] += W.PAGE_KEPT_S - 0.1
    _get(served.port, "slug=avax&from=0")
    assert served.renders == ["avax"]
    served.clock[0] += 0.2
    _get(served.port, "slug=avax&from=0")
    assert served.renders == ["avax", "avax"]


def test_its_gzip_is_made_once_and_served_to_a_client_that_accepts_it(served, monkeypatch):
    made = []
    real = gzip.compress
    monkeypatch.setattr(W.gzip, "compress", lambda data, level=9: (made.append(len(data)), real(data, level))[1])
    first = _get(served.port, "slug=avax&from=0", **{"Accept-Encoding": "gzip"})
    second = _get(served.port, "slug=avax&from=0", **{"Accept-Encoding": "gzip, br"})
    plain = _get(served.port, "slug=avax&from=0")
    assert first[2].get("Content-Encoding") == "gzip" and first[1] == second[1] and len(made) == 1
    assert gzip.decompress(first[1]) == plain[1] and "Content-Encoding" not in plain[2]


def test_a_request_past_its_wait_gets_the_kept_bytes_else_busy_never_an_unbounded_queue(served, monkeypatch):
    monkeypatch.setattr(W, "PAGE_WAIT_S", 0.2)
    kept = _get(served.port, "slug=avax&from=0")
    W._PAGE_ONE.acquire()                                   # a render under way that does not end
    try:
        t0 = time.perf_counter()
        again = _get(served.port, "slug=avax&from=0")      # within its window: the kept bytes, at once
        other = _get(served.port, "slug=btc&from=0")       # none kept: « Busy » after PAGE_WAIT_S
        took = time.perf_counter() - t0
        served.clock[0] += W.PAGE_KEPT_S + 1
        late = _get(served.port, "slug=avax&from=0")       # past the window: never the old bytes
    finally:
        W._PAGE_ONE.release()
    assert again[0] == 200 and again[1] == kept[1]
    assert other[0] == 503 and b"Busy" in other[1] and late[0] == 503
    assert took < 2 and served.renders == ["avax"]


def test_a_render_that_fails_frees_the_turn(served, monkeypatch):
    def broken(self, *a, **k):
        raise RuntimeError("down")
    monkeypatch.setattr(type(served.s.desk), "asset_page", broken)
    assert _get(served.port, "slug=avax&from=0")[0] == 500
    assert W._PAGE_ONE.acquire(timeout=0.1)
    W._PAGE_ONE.release()


def test_the_line_of_waiters_is_bounded_one_past_it_answered_at_once(served, monkeypatch):
    """Distinct pages on a cold cache (nothing kept helps): at most PAGE_LINE requests wait for the render's turn; one past
    them is answered at once — « Busy » here, nothing kept."""
    monkeypatch.setattr(W, "PAGE_WAIT_S", 1.0)
    W._PAGE_ONE.acquire()
    try:
        t0 = time.perf_counter()
        got = _together(served.port, [f"slug=avax&from={i}" for i in range(W.PAGE_LINE + 3)])
        took = time.perf_counter() - t0
    finally:
        W._PAGE_ONE.release()
    assert [g[0] for g in got] == [503] * (W.PAGE_LINE + 3) and took < 3 and served.renders == []
    assert W._PAGE_WAITING == [0]


def test_renders_keep_a_duty_ceiling_a_pause_after_each_proportional_to_it(served, monkeypatch):
    """Distinct pages back to back (the local measure, each render 0.7 s of CPU: one a second took Cancel to 5.27 s even
    one at a time — the GIL's convoy): after a render of d seconds, the next one begins PAGE_PAUSE × d later at the
    earliest — renders take at most 1 / (1 + PAGE_PAUSE) of the time, the exits the rest."""
    served.s.render_s = 0.2
    starts = []
    real = type(served.s.desk).asset_page

    def page(self, *a, **k):
        starts.append(time.perf_counter())
        return real(self, *a, **k)
    monkeypatch.setattr(type(served.s.desk), "asset_page", page)
    got = _together(served.port, ["slug=avax&from=1", "slug=btc&from=2"])
    assert [g[0] for g in got] == [200, 200]
    gap = abs(starts[1] - starts[0])
    assert gap >= 0.2 * (1 + W.PAGE_PAUSE) - 0.05, gap


def test_the_pause_is_never_waited_holding_the_turn_a_request_during_it_answers_within_its_own_wait(served, monkeypatch):
    """Security review of the duty ceiling (MEDIUM): a render's pause slept while holding the turn queued every page
    behind it. The pause is waited before the turn, counted in the request's own PAGE_WAIT_S: longer than what remains
    of it, the request answers at once — the kept bytes, else « Busy »; the turn itself is never held by a pause."""
    monkeypatch.setattr(W, "PAGE_WAIT_S", 0.5)
    served.s.desk.__dict__["_next_render"] = time.monotonic() + 2.0       # the last render's pause: 2 s more
    t0 = time.perf_counter()
    got = _get(served.port, "slug=btc&from=3")
    took = time.perf_counter() - t0
    assert got[0] == 503 and took < 0.4 and served.renders == []
    assert W._PAGE_ONE.acquire(timeout=0.01)                              # the turn free all along
    W._PAGE_ONE.release()


@pytest.mark.parametrize("render_s", (2.0, 5.0))
def test_a_slow_render_s_pause_is_kept_whole_renders_a_quarter_of_the_time_at_most(served, monkeypatch, render_s):
    """Independent adversarial review of e8a8a077 ([medium]): the pause capped at 3 s let a render slower than 1 s take
    more than a quarter of the time (2 s: 40 %, 5 s: 62.5 %) — exactly when the machine is slow. The debt kept whole:
    the next render begins PAGE_PAUSE × the last one's duration later, whatever it was (a driven clock)."""
    now = [5_000.0]
    monkeypatch.setattr(W, "_duty_clock", lambda: now[0])
    real = type(served.s.desk).asset_page

    def page(self, *a, **k):
        now[0] += render_s                                  # the render's own time, on the driven clock
        return real(self, *a, **k)
    monkeypatch.setattr(type(served.s.desk), "asset_page", page)
    assert _get(served.port, "slug=avax&from=1")[0] == 200
    debt = served.s.desk.__dict__["_next_render"] - now[0]
    assert debt == pytest.approx(W.PAGE_PAUSE * render_s)
    assert render_s / (render_s + debt) <= 0.25 + 1e-9


def test_a_debt_longer_than_the_wait_answers_before_any_priming_or_admission(served, monkeypatch):
    """Codex adversarial review of 28f3b332 ([medium]): the « pause longer than what is left » check ran only after the
    priming — with a slow render's whole debt, a cold request spent its allowance priming (network reads, an admission
    held) before « Busy ». The same check made first: answered at once, nothing primed, no admission taken."""
    import time as _t
    primed, admitted = [], []
    monkeypatch.setattr(W, "PAGE_WAIT_S", 0.5)
    monkeypatch.setattr(type(served.s.desk), "prime_display", lambda self, coin: (primed.append(coin), _t.sleep(0.3)))
    real = W._PAGE_ADMITTED.acquire
    monkeypatch.setattr(W._PAGE_ADMITTED, "acquire", lambda *a, **k: (admitted.append(1), real(*a, **k))[1])
    served.s.desk.__dict__["_next_render"] = _t.monotonic() + 15.0          # a 5 s render's debt
    t0 = _t.perf_counter()
    assert _get(served.port, "slug=btc&from=11")[0] == 503
    assert _t.perf_counter() - t0 < 0.2 and primed == [] and admitted == []
    assert W._PAGE_ADMITTED._value == W.PAGE_ADMIT


def test_no_request_sleeps_past_its_own_wait_whatever_the_debt(served, monkeypatch):
    """The pause is waited before the turn only when it ends within the request's own PAGE_WAIT_S; a longer debt (a slow
    render's) answers it at once — the kept bytes, else « Busy » —, never a sleep past its wait."""
    import time as _t
    monkeypatch.setattr(W, "PAGE_WAIT_S", 0.5)
    served.s.desk.__dict__["_next_render"] = _t.monotonic() + 15.0          # a 5 s render's debt
    t0 = _t.perf_counter()
    assert _get(served.port, "slug=btc&from=9")[0] == 503
    assert _t.perf_counter() - t0 < 0.4


def test_the_key_is_what_the_render_reads_junk_and_repeated_parameters_never_force_a_render(served):
    for q in ("slug=avax&from=0", "slug=avax&from=0&junk=1&x=;", "slug=avax&from=0&from=9", "slug=avax&from=00",
              "slug=avax&slug=btc&from=0", "slug=avax&from=0&utm_source=z%zz"):
        assert _get(served.port, q)[0] == 200, q
    assert served.renders == ["avax"]
    #: A TRADE OR A CLOSED TRADE NAMED: the page for nobody reads only that one is named, never which
    for q in ("slug=avax&from=0&closed=1", "slug=avax&from=0&closed=2", "slug=avax&from=0&trade=3"):
        assert _get(served.port, q)[0] == 200, q
    assert served.renders == ["avax", "avax"]


def test_the_kept_pages_are_bounded(served, monkeypatch):
    monkeypatch.setattr(W, "PAGES_KEPT_MAX", 3)
    for i in range(6):
        _get(served.port, f"slug=avax&from={i}")
    assert len(served.s.desk.__dict__["_kept_pages"]) <= 3


def test_the_desk_s_process_hands_the_interpreter_over_every_half_millisecond(served):
    """Set where the desk is served (`serve`), process-wide: the GIL's convoy — an exit's request waiting at each file or
    socket operation for the interpreter a render holds — bounded by it."""
    import sys
    assert sys.getswitchinterval() == W.SWITCH_INTERVAL_S == 0.0005


def test_a_flood_is_admitted_up_to_a_bound_followers_and_priming_included(served, monkeypatch):
    """Codex adversarial review of 166c61ca (high): the requests for a page in flight waited outside any bound, and a
    page's priming (network, up to its 10 s timeout) ran before any admission. At most PAGE_ADMIT requests are handled
    at once beyond the kept bytes — followers, priming and waiters for the turn among them —; one past them is answered
    at once; and a priming slower than the request's own wait never holds it longer."""
    monkeypatch.setattr(W, "PAGE_WAIT_S", 0.6)
    slow = threading.Event()
    monkeypatch.setattr(type(served.s.desk), "prime_display", lambda self, coin: slow.wait(3.0))
    t0 = time.perf_counter()
    got = _together(served.port, ["slug=avax&from=0"] * (W.PAGE_ADMIT + 6))
    took = time.perf_counter() - t0
    slow.set()
    assert {g[0] for g in got} == {503} and took < 1.5 and served.renders == []


def test_the_turn_is_never_held_past_the_wait_for_the_press_lock(served, monkeypatch):
    """Codex adversarial review of 166c61ca (medium): the render's turn held while waiting, without end, for the press
    lock a close or a modification holds. The press lock waited within the request's own PAGE_WAIT_S; past it, the turn
    released and the request answered — the kept bytes, else « Busy »."""
    monkeypatch.setattr(W, "PAGE_WAIT_S", 0.5)
    served.s.desk.service._verrou.acquire()
    try:
        t0 = time.perf_counter()
        got = _get(served.port, "slug=btc&from=5")
        took = time.perf_counter() - t0
        assert got[0] == 503 and took < 1.2 and served.renders == []
        assert W._PAGE_ONE.acquire(timeout=0.01)
        W._PAGE_ONE.release()
    finally:
        served.s.desk.service._verrou.release()


def test_a_priming_that_outlives_its_request_keeps_the_admission_until_it_ends(served, monkeypatch):
    """The admission handed to a priming still running is released by it, once: the bound counts it, never twice."""
    monkeypatch.setattr(W, "PAGE_WAIT_S", 0.3)
    gate = threading.Event()
    monkeypatch.setattr(type(served.s.desk), "prime_display", lambda self, coin: gate.wait(2.0))
    assert _get(served.port, "slug=btc&from=8")[0] == 503
    assert W._PAGE_ADMITTED._value == W.PAGE_ADMIT - 1                    # held by the priming still running
    gate.set()
    for _ in range(50):
        if W._PAGE_ADMITTED._value == W.PAGE_ADMIT:
            break
        time.sleep(0.02)
    assert W._PAGE_ADMITTED._value == W.PAGE_ADMIT


def test_clients_that_leave_never_raise_the_renders_above_the_ceiling_nor_hold_an_admission_past_their_wait(served,
                                                                                                             monkeypatch):
    """The property Codex's third pass on 1626ddc1 was set aside on (a client gone during priming or queueing still gets
    its render): the render WORK stays bounded whatever clients do — renders one at a time, each the next one PAGE_PAUSE
    × its duration later at the earliest, every admission released within its own PAGE_WAIT_S (and its render)."""
    import socket
    monkeypatch.setattr(W, "PAGE_WAIT_S", 1.0)
    served.s.render_s = 0.15
    starts = []
    real = type(served.s.desk).asset_page

    def page(self, *a, **k):
        starts.append(time.perf_counter())
        return real(self, *a, **k)
    monkeypatch.setattr(type(served.s.desk), "asset_page", page)
    for i in range(12):                                  # each request sent, its client gone at once
        c = socket.create_connection(("127.0.0.1", served.port))
        c.sendall(f"GET {W.ASSET_PAGE_PATH}?slug={('avax', 'btc')[i % 2]}&from={i} HTTP/1.1\r\nHost: x\r\n\r\n".encode())
        c.close()
    time.sleep(W.PAGE_WAIT_S + 0.15 * (1 + W.PAGE_PAUSE) + 0.5)
    assert W._PAGE_ADMITTED._value == W.PAGE_ADMIT and W._PAGE_WAITING == [0]
    assert served.most[0] <= 1
    gaps = [b - a for a, b in zip(starts, starts[1:])]
    assert len(starts) >= 2, starts                     # renders made for clients already gone
    assert all(g >= 0.15 * (1 + W.PAGE_PAUSE) - 0.05 for g in gaps), gaps
