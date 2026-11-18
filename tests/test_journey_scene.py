"""THE FOUR JOURNEYS' TEST SCENE (`tests/journey_scene.py`) SERVES THE REAL PAGES AND THE REAL DESK, OFFLINE: a page and
the desk's state read through its server, a press on the page's own API, the scene's events, its Telegram chat — every
page labelled « TEST SCENE ». `OI_JOURNEY_SCENE_PORT` set, `test_serve` keeps it running for a browser."""
from __future__ import annotations

import json
import os
import socket
import threading

import pytest

from tests.journey_scene import COINS, JourneyScene, serve
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture


def _free() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _http(port, path, data=None, headers=None):
    """A local read through the scene's own server — the suite seals `urlopen`, this is the browser's side."""
    import http.client
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    c.request("POST" if data is not None else "GET", path, body=data, headers=headers or {})
    r = c.getresponse()
    return r.status, r.read().decode()


def test_the_scene_serves_the_pages_the_desk_and_its_events_labelled(tmp_path, sdk_types):
    js = JourneyScene(tmp_path)
    #: A VIEW THAT RANKS EVERY MARKET (Explore opens a profile that kept nothing, Trade Ideas mandate §4.1)
    from openinterests.research.momentum_breakout import columns
    columns.save_view(js.sc.root, "overview")
    port, api = _free(), _free()
    server = serve(js, port, api)
    try:
        code, home = _http(port, "/markets/")
        assert code == 200 and "TEST SCENE" in home
        #: THE IMMEDIATE ENTRY AND A, ON MARKETS: in what its columns draw from — the page everybody's, its rows drawn at
        #: the account's view once its part is in place (plan A3, lot 2)
        for coin in ("COIND", "COINB"):
            assert f'"{coin}":{{' in home
        code, state = _http(port, f"/api/state?plan={js.ids['immediate']}")
        assert code == 200 and json.loads(state)["panel"] == "to_decide"
        body = json.dumps({"plan": js.ids["immediate"]}).encode()
        code, out = _http(port, "/api/approve", body, {"X-OI-Decide": "1", "Content-Type": "application/json"})
        assert code == 200 and json.loads(out)["state"]["panel"] == "confirming"
        assert _http(port, "/scene/trigger", b"")[0] == 200
        code, got = _http(port, "/scene/candles?coin=COINC&interval=1h")
        assert code == 200 and json.loads(got) and json.loads(got)[0]["s"] == "COINC"
        code, chat = _http(port, "/scene/telegram")
        assert code == 200 and "TEST SCENE" in chat and "Markets ›" in chat
    finally:
        server.shutdown()


@pytest.mark.skipif(not os.environ.get("OI_JOURNEY_SCENE_PORT"), reason="serves the scene for a browser only on demand")
def test_serve(tmp_path, sdk_types):
    js = JourneyScene(tmp_path)
    port = int(os.environ["OI_JOURNEY_SCENE_PORT"])
    serve(js, port, port + 1)
    print(f"TEST SCENE on http://127.0.0.1:{port}/ — ids {json.dumps(js.ids)}", flush=True)
    stop = threading.Event()
    stop.wait(float(os.environ.get("OI_JOURNEY_SCENE_SECONDS", "3600")))
