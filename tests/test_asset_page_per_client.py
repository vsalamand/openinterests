"""THE ASSET PAGE'S RENDERS, A SHARE PER ADDRESS — on top of one render at a time (#1523).

One render at a time, a duty ceiling and a line of four bound what the renders take from the exits; they did not bound
what ONE address takes from the others: streaming distinct pages, one address took 109 of 169 renders at one page a
second, and a signed trader's page waited in the same line. A page that misses the kept bytes — a render asked — is
counted per address (`limits.RENDERS` per `limits.RENDERS_WINDOW_S`, the client as the sign-in's limits name it); past
it, that address is answered « Busy » as the line answers, before taking a place in it. A page served from the kept
bytes never counts; this machine's own requests (the tunnel, a check) never count."""
from __future__ import annotations

import time

from openinterests.account import limits as L
from openinterests.app import web_decide as W
from tests.test_asset_page_one_render import _get, served  # noqa: F401 — the scene of one render at a time
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

X, Y = "203.0.113.7", "198.51.100.9"
FLOOD = 60


def test_one_address_streaming_distinct_pages_is_refused_past_its_share_and_another_is_still_rendered(served):
    refused = None
    for n in range(FLOOD):
        status, body, _ = _get(served.port, f"slug=avax&from={n}", **{"X-Forwarded-For": X})
        if status != 200:
            refused = (n, status, body)
            break
    assert refused is not None, "one address rendered 60 distinct pages in a row: no share per address"
    n, status, body = refused
    assert status == 503 and b"Busy" in body and n <= 12
    rendered = len(served.renders)
    t0 = time.perf_counter()
    other = _get(served.port, "slug=btc&from=0", **{"X-Forwarded-For": Y})
    assert other[0] == 200 and b"BTC" in other[1] and time.perf_counter() - t0 < W.PAGE_WAIT_S
    assert len(served.renders) == rendered + 1


def test_a_page_served_from_the_kept_bytes_is_never_charged(served):
    assert _get(served.port, "slug=avax&from=500", **{"X-Forwarded-For": Y})[0] == 200        # kept for everyone
    for n in range(FLOOD):
        if _get(served.port, f"slug=avax&from={n}", **{"X-Forwarded-For": X})[0] != 200:
            break
    rendered = len(served.renders)
    for _ in range(20):
        assert _get(served.port, "slug=avax&from=500", **{"X-Forwarded-For": X})[0] == 200
    assert len(served.renders) == rendered


def test_this_machine_s_own_requests_are_never_charged(served):
    """The tunnel and the checks run on the machine: a loopback peer, no X-Forwarded-For (`web_decide.from_machine`)."""
    for n in range(L.RENDERS + 5):
        assert _get(served.port, f"slug=avax&from={n}")[0] == 200


def test_the_share_comes_back_and_a_person_never_reaches_it():
    now = [0.0]
    door = L.renders(clock=lambda: now[0])
    for _ in range(L.RENDERS):
        door.take(X)
    try:
        door.take(X)
        raise AssertionError("past its share")
    except L.Limited:
        pass
    now[0] += L.RENDERS_WINDOW_S / L.RENDERS
    door.take(X)
    #: A PERSON OPENS A FEW ASSET PAGES A MINUTE: ten in a row, then one every ten seconds
    assert L.RENDERS >= 10 and L.RENDERS_WINDOW_S / L.RENDERS <= 10
