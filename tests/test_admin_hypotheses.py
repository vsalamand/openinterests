"""THE ADMIN'S HYPOTHESIS REGISTRY AND ONE HYPOTHESIS'S PAGE (A1, validated by Vincent on 2026-11-30, night:
`openinterests-reviews/77-trade-like-a-machine/v2/build/A1/`; `81-trading-intelligence/DECISIONS-2026-11-30.md`), and
the service that serves them to the operators only (`scripts/machine/hypotheses_admin.py`).

The registry is the engine's own, written by the passes on the built series of `tests/test_hypotheses_pass.py` (a
range broken at candle 176, a Ready at its close, its position filled in the next 4h block) — never lines typed here,
except where a state the scene does not reach (an exit, a refused plan) is the point.

The pages' own fixtures (`tests/fixtures/admin-hypotheses/`, not validated yet: they will be presented as integrated
screens) are rewritten with `OI_ADMIN_GOLDENS=write`.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from openinterests.app import admin_hypotheses as ah
from openinterests.ideas import hypotheses as hx
from openinterests.ideas import hypotheses_pass as hp
from openinterests.ideas import hypothesis_registry as hr
from openinterests.market import kept_candles
from tests.test_hypotheses_pass import CONFIRM, HOURS, LATE_HOURS, Venue, run_pass

ROOT = Path(__file__).resolve().parents[1]
H, H4, DAY = hx.H, hx.H4, hx.DAY
NOW = CONFIRM + H + 5 * 60_000
GOLDENS = ROOT / "tests" / "fixtures" / "admin-hypotheses"


def _admin():
    spec = importlib.util.spec_from_file_location("hypotheses_admin", ROOT / "scripts" / "machine" / "hypotheses_admin.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def scene(tmp_path):
    run_pass(tmp_path, range(160, 178), Venue(HOURS))
    return tmp_path


def _page(root, now_ms=NOW, q=None):
    return ah.registry_page(hr.hypotheses(root), now_ms=now_ms, q=q, views=hp.views_doc(root),
                            known=(root / hp.SELECTION).exists())


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).replace("&amp;", "&")


def _golden(name: str, html: str) -> None:
    p = GOLDENS / f"{name}.html"
    if os.environ.get("OI_ADMIN_GOLDENS") == "write":
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html)
    assert p.read_text() == html, f"{p.name} differs: OI_ADMIN_GOLDENS=write after looking at the page"


# -- the registry ---------------------------------------------------------------------------------------------------

def test_the_registry_shows_the_engines_hypotheses_their_state_marks_and_position(scene):
    html = _page(scene)
    text = _text(html)
    ready = next(x for x in hr.hypotheses(scene).values() if "ready" in x)
    assert "Ready · In zone" in text and "Retained On Home" in text and "Open" in text and "Watching" in text
    #: the cards: Watching now, Ready living and how many in zone, Ended over the period
    assert re.search(r"Watching .*? 1 Now", text) and re.search(r"Ready .*? 1 1 in zone", text)
    assert href_in(html, ah.href_of(ready["id"]))
    #: « Last UTC ▾ »: the row whose last line is the latest first
    rows = re.findall(r'<a class="hr1" id="[^"]+" href="([^"]+)"', html)
    assert rows[0] == ah.href_of(ready["id"])
    _golden("registry-normal", ah.frame("Hypotheses", html))


def href_in(html, href):
    return f'href="{href}"' in html


def test_the_filters_keep_what_they_name_and_count_every_end_reason_zeros_included(scene):
    hyps = hr.hypotheses(scene)
    rows = list(hyps.values())
    assert [x["state"] for x in ah.filtered(rows, {"state": hx.READY})] == [hx.READY]
    assert ah.filtered(rows, {"q": "nope"}) == []
    assert {x["state"] for x in ah.filtered(rows, {"selection": "on_home"})} == {hx.READY}
    assert ah.filtered(rows, {"reason": "ready:late"}) == []
    menu = _text(_page(scene))
    for words in ("Invalidated", "4H trend reversed", "Level out of window", "Event close not judged",
                  "Refused · not read", "Refused · net RR under 1", "Refused · target in zone",
                  "Refused · stop too far", "Refused · no target", "Market taken", "Late", "Validity"):
        assert words in menu, words
    #: the menu's links keep the period and the other filters, and toggle a reason
    assert ah.link({"period": "30d", "side": "long"}, reason="ready:late") == \
        "/hypotheses/?period=30d&reason=ready%3Alate&side=long"


def test_an_ended_hypothesis_is_said_ended_with_the_engines_reason_and_still_on_home_at_its_last_living_close(tmp_path):
    run_pass(tmp_path, range(160, 178), Venue(LATE_HOURS))
    hp.hour_pass(tmp_path, now_ms=CONFIRM + 2 * H, read=Venue(LATE_HOURS))
    html = _page(tmp_path, now_ms=CONFIRM + 2 * H + 5 * 60_000)
    assert "Ended · Late" in _text(html)
    assert ah.filtered(list(hr.hypotheses(tmp_path).values()), {"reason": "ready:late", "selection": "on_home"})
    x = next(x for x in hr.hypotheses(tmp_path).values() if x["state"] == hx.ENDED)
    text = _text(ah.hypothesis_page(x, candles=[], now_ms=CONFIRM + 2 * H + 5 * 60_000))
    #: ITS HISTORY (O71): retained and shown at its end, between which closes
    assert "Retained for its market Yes at its end ·" in text and "Shown on the Home Yes at its end ·" in text
    assert re.search(r"Shown on the Home Yes at its end · \d+ closes? · (first )?\d+ \w+ \d\d:\d\d", text)


def test_no_registry_yet_is_empty_said_with_the_next_close(tmp_path):
    html = _page(tmp_path)
    assert "No hypothesis · first close" in _text(html)
    _golden("registry-empty", ah.frame("Hypotheses", ah.registry_page({}, now_ms=NOW, views=None)))


def test_a_registry_not_read_is_said_never_an_empty_registry():
    """UNKNOWN IS NEVER FLAT: no « 0 » for what could not be read."""
    html = ah.registry_page(None, now_ms=NOW)
    text = _text(html)
    assert "Registry not read" in text and "Not read" in text
    assert not re.search(r'class="kv2">0<', html)
    _golden("registry-not-read", ah.frame("Hypotheses", html))


def test_late_passes_are_said_the_cards_dimmed_and_their_instant_named(scene):
    stale = _page(scene, now_ms=NOW + 4 * H)
    assert "kc stale" in stale and f"At {ah.when(CONFIRM)} UTC" in _text(stale) and " Now " not in _text(stale)
    assert "kc stale" not in _page(scene)
    _golden("registry-stale", ah.frame("Hypotheses", stale))


def test_a_living_ready_no_view_carries_is_not_read_never_in_zone(scene):
    (scene / hp.VIEWS).unlink()
    text = _text(_page(scene))
    assert "Ready · Not read" in text and "In zone ·" not in text
    assert "0 in zone · 1 not read" in text and "Last close not read" in text


def test_selection_lines_not_read_never_say_no_and_hide_the_filter(scene):
    (scene / hp.SELECTION).unlink()
    html = _page(scene)
    assert "Selection All" not in _text(html) and "On Home<" not in html and "Retained<" not in html
    assert "Selection not read</i>" in html
    x = next(x for x in hr.hypotheses(scene).values() if "ready" in x)
    text = _text(ah.hypothesis_page(x, candles=[], now_ms=NOW, known=False))
    assert "Retained for its market Not read" in text and "Shown on the Home Not read" in text


def test_retained_for_its_market_is_told_apart_from_shown_on_the_home(tmp_path):
    """O71: a held universe's Ready is retained for its market, never on the Home."""
    run_pass(tmp_path, range(160, 178), Venue(HOURS), universe="stocks")
    x = next(x for x in hr.hypotheses(tmp_path).values() if "ready" in x)
    s = ah.selection(x)
    assert (s["retained"], s["on_home"]) == (True, False)
    html = _page(tmp_path)
    assert "Retained</i>" in html and "On Home</i>" not in html and "Not published</i>" in html
    assert ah.filtered([x], {"selection": "retained"}) == [x] and ah.filtered([x], {"selection": "on_home"}) == []
    text = _text(ah.hypothesis_page(x, candles=[], now_ms=NOW))
    assert "Retained for its market Yes at the last close" in text and "Shown on the Home No at the last close · 0 closes" in text
    assert "Published No" in text


def test_the_selection_is_decided_in_one_place():
    """A1 and O71: the meaning of « In view », told apart, lives in `selection` alone — nothing else reads it."""
    tree = ast.parse((ROOT / "src" / "openinterests" / "app" / "admin_hypotheses.py").read_text())
    users = {fn.name for fn in ast.walk(tree) if isinstance(fn, ast.FunctionDef)
             for n in ast.walk(fn) if isinstance(n, ast.Constant) and isinstance(n.value, str)
             and n.value.startswith(("retained_", "on_home_"))}
    assert users == {"selection"}
    assert ah.selection({"retained_at_last_close": True}, known=False) is None
    #: A CLOSE WITHOUT ITS SELECTION LINE: unknown, never « No » (71f6ccc4)
    unknown = {"retained_at_last_close": None, "on_home_at_last_close": None, "state": hx.WATCHING}
    assert ah.selection(unknown)["retained"] is None and ah.filtered([unknown], {"selection": "retained"}) == []
    assert "Selection not read" in ah.marks(unknown)
    assert ah.selection_text(ah.selection(unknown), "on_home", "at the last close").startswith("Not read")
    s = ah.selection({"retained_at_last_close": False, "on_home_at_last_close": False,
                      "retained_closes": [3 * H4, H4], "on_home_closes": []})
    assert ah.selection_text(s, "retained", "at its end") == (
        f"No at its end · 2 closes · first {ah.when(H4)} · last {ah.when(3 * H4)} UTC")


# -- one hypothesis -------------------------------------------------------------------------------------------------

def test_a_hypothesis_page_draws_it_on_the_products_chart_and_says_its_plan_and_position(scene):
    x = next(x for x in hr.hypotheses(scene).values() if "ready" in x)
    candles = kept_candles.stored(scene, x["coin"], "4h")
    assert candles, "the pass keeps its 4h series"
    p = ah.chart_payload(x, candles, now_ms=NOW)
    pl = x["ready"]["plan"]
    held = {l["title"]: l["price"] for l in p["held"]}
    assert held["Stop"] == float(pl["stop"]) and held["Target"] == float(pl["target"])
    assert held["Level"] == float(x["level"]) and held["Entry"] == float(pl["worst"])
    #: the risk and reward from the worst entry (« Net RR from worst entry »), from the confirmation
    assert (p["entry"], p["stop"], p["target"]) == (float(pl["worst"]), float(pl["stop"]), float(pl["target"]))
    assert p["from"] == x["ready"]["close_ms"] // 1000            # the candle the close opened, drawn
    names = [m["name"] for m in p["abc"]]
    assert "Born" in names and "Confirmed" in names and names.count("") == len(x["contacts"])
    assert p["fills"] == [{"time": x["position"]["fill_hour_t"] // 1000, "price": float(x["position"]["fill_price"])}]
    assert all(b["time"] * 1000 + H4 <= NOW for b in p["bars"])
    #: FROZEN ON ITS PERIOD (a living one: up to the last candle kept): the browser never swaps in a longer history
    #: under a frame counted on these candles
    assert p["to"] == p["bars"][-1]["time"] and 0 <= p["frame"]["from"] < p["frame"]["to"] <= len(p["bars"]) + 6
    html = ah.hypothesis_page(x, candles=candles, now_ms=NOW)
    text = _text(html)
    for words in ("Net RR from worst entry", "Theoretical", "Entry zone", "Registry lines", "Born · Watching",
                  "Confirmed · Ready", "Position · Filled", "Shown on the Home Yes at the last close", "Break / Bounce · 1"):
        assert words in text, words
    assert 'id="oichart"' in html and 'src="lwc.js"' in html          # the asset page's chart
    _golden("hypothesis-ready", ah.frame(x["coin"], html))


def _exited(net_r="-1.0104", reason=hx.STOP, kind="stop"):
    """A Ready ended and its position exited, as the registry folds it — the state the built series never reaches."""
    return {"id": "SKY:short:bounce:1", "coin": "SKY", "side": "short", "scenario": "bounce", "configuration": "Pullback",
            "level": "0.049888", "invalidation": "0.050604", "contacts": [0, H4], "first_contact": 0, "born": 2 * H4,
            "system_id": hx.SYSTEM, "version": 1, "sha256": "eafd9664", "state": hx.ENDED, "last": 9 * H4,
            "ready": {"close_ms": 5 * H4, "publishable": True,
                      "plan": {"close": "0.046072", "worst": "0.045542", "stop": "0.050096", "target": "0.036223",
                               "target_kind": "extreme since the level's last contact", "net_rr": "2.0213",
                               "valid_until_ms": 11 * H4}},
            "ended": {"close_ms": 7 * H4, "at": 6 * H4 + 3 * H, "reason": reason, "state": hx.READY},
            "position": {"status": "exited", "fill_price": "0.045593", "fill_hour_t": 5 * H4 + H, "exit_kind": kind,
                         "exit_price": "0.050146", "exit_at": 6 * H4 + 3 * H, "evaluated": net_r is not None,
                         "net_r": net_r, "gross_r": "-1.0", "fees_r": "0.0094", "funding_r": "-0.001"},
            "retained_at_last_close": True, "on_home_at_last_close": True, "retained_closes": [1] * 23,
            "on_home_closes": [1] * 23, "lines": []}


def test_an_exited_position_says_its_net_r_from_the_fill_and_its_parts():
    x = _exited()
    assert ah.position_cell(x) == "−1.01 · Stop"
    text = _text(ah.hypothesis_page(x, candles=[], now_ms=10 * H4))
    for words in ("Gross R −1.00", "Fees −0.01 R", "Funding −0.001 R", "Net R from fill", "−1.01",
                  "low since last contact", "Idea end Stop", "Candles not read"):
        assert words in text, words
    assert ah.position_cell(_exited(net_r=None)) == "— · Stop"
    assert ah.r_text("0.004") == "+0.004" and ah.r_text("2.7186") == "+2.72" and ah.r_text("0") == "0.00"


def test_each_figure_behind_a_reason_is_read_in_the_hypothesiss_version():
    p = ah.params(hx.SYSTEM, 1)
    assert ah.reason_tip(hx.VALIDITY, p).startswith(f'{p["ready_validity_4h"]} candles of 4 hours')
    assert ah.reason_label("plan refused: " + hx.RR_BELOW, p) == f'Refused · net RR under {p["min_net_rr"]}'
    #: a version not loaded: its figure left out, never guessed
    assert ah.reason_tip(hx.VALIDITY, ah.params(hx.SYSTEM, 99)) == ""
    assert ah.reason_label("plan refused: " + hx.RR_BELOW, {}) == "Refused · net RR under minimum"


def test_no_page_says_at_most_or_about_before_a_figure(scene):
    x = next(x for x in hr.hypotheses(scene).values() if "ready" in x)
    pages = [_page(scene), ah.hypothesis_page(x, candles=kept_candles.stored(scene, x["coin"], "4h"), now_ms=NOW),
             ah.hypothesis_page(_exited(), candles=[], now_ms=10 * H4), ah.registry_page(None, now_ms=NOW)]
    for html in pages:
        assert not re.search(r"[≤≥≈]\s*[$\d+−-]", _text(html))


# -- the service: the operators only ----------------------------------------------------------------------------------

def test_the_service_listens_on_the_loopback_only_a_fixed_address_never_a_setting():
    """ITS PORT IS ITS NETWORK'S (Trade Signals on Mainnet, 2026-12-01): Testnet's 8792, Mainnet's plus 1000 as every
    Mainnet port — the network the unit declares, never a default, never an argument; the host the loopback always."""
    a = _admin()
    assert a.HOST == "127.0.0.1" and a.PORTS == {"testnet": 8792, "mainnet": 9792}
    assert a.address({"OI_NETWORK": "testnet"}) == ("127.0.0.1", 8792)
    assert a.address({"OI_NETWORK": "mainnet"}) == ("127.0.0.1", 9792)
    for net in ({}, {"OI_NETWORK": ""}, {"OI_NETWORK": "main"}, {"OI_NETWORK": "0.0.0.0"}):
        with pytest.raises(a.PilotRefusal):
            a.address(net)
    src = (ROOT / "scripts" / "machine" / "hypotheses_admin.py").read_text()
    assert "ThreadingHTTPServer((host, port)" in src and "host, port = address(environ)" in src
    assert "environ.get(\"OI_ADMIN" not in src


def test_a_request_named_for_another_site_is_refused():
    a = _admin()
    for ok in ("127.0.0.1:8792", "localhost:8792", "localhost", "[::1]:8792", "127.0.0.1"):
        assert a.host_allowed(ok), ok
    for bad in (None, "", "evil.example", "evil.example:8792", "127.0.0.1.evil.example", "localhost.evil:8792",
                "192.168.1.2:8792", "app.openinterests.trade"):
        assert not a.host_allowed(bad), bad


def test_the_service_serves_reads_only_and_refuses_any_other_method(scene):
    import http.client
    a = _admin()
    server = ThreadingHTTPServer(("127.0.0.1", 0), a.handler_for(scene, clock=lambda: NOW / 1000))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]

    def ask(path, method="GET", host=None, body=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        c.request(method, path, body=body, headers={"Host": host or f"127.0.0.1:{port}"})
        r = c.getresponse()
        out = (r.status, dict(r.getheaders()), r.read().decode())
        c.close()
        return out
    try:
        status, head, body = ask("/hypotheses/")
        assert status == 200 and "Hypotheses" in body
        assert head["X-Frame-Options"] == "DENY" and "frame-ancestors 'none'" in head["Content-Security-Policy"]
        assert "Access-Control-Allow-Origin" not in head
        assert ask("/")[0:2][0] == 302
        x = next(x for x in hr.hypotheses(scene).values() if "ready" in x)
        assert ask(ah.href_of(x["id"]))[0] == 200
        assert ask("/admin.css")[1]["Content-Type"].startswith("text/css")
        assert ask("/lwc.js")[1]["Content-Type"].startswith("application/javascript")
        for method in ("POST", "PUT", "DELETE"):
            assert ask("/hypotheses/", method, body="x")[0] == 405
        assert ask("/hypotheses/", host="evil.example")[0] == 421
        assert ask("/hypotheses/", host=f"evil.example:{port}")[0] == 421
        assert ask("/hypotheses/NOPE%3Along")[0] == 404
        assert ask("/../../etc/passwd")[0] == 404
        assert ask("/hypotheses/%2e%2e%2f%2e%2e%2fetc%2fpasswd")[0] == 404
    finally:
        server.shutdown()
        server.server_close()


def test_the_service_refuses_to_start_next_to_a_key_or_without_its_root(tmp_path):
    a = _admin()
    assert a.main([], {"OI_MOMENTUM_DIR": str(tmp_path), "OI_PRIVATE_KEY": "x"}, serve=False) == 2
    assert a.main([], {}, serve=False) == 2
    assert a.main(["--port", "1"], {"OI_MOMENTUM_DIR": str(tmp_path)}, serve=False) == 2
    #: ITS NETWORK UNDECLARED: no port chosen for it, never a default
    assert a.main([], {"OI_MOMENTUM_DIR": str(tmp_path)}, serve=False) == 2


def test_the_unit_reads_no_settings_file_and_only_the_tunnel_reaches_it():
    unit = (ROOT / "deploy" / "openinterests-hypotheses-admin.service").read_text()
    assert "EnvironmentFile" not in unit and "scripts/machine/hypotheses_admin.py" in unit
    assert "OnFailure=openinterests-alert@%n.service" in unit
    assert "-L 8792:127.0.0.1:8792" in (ROOT / "deploy" / "dashboard-tunnel.sh").read_text()
    assert "8792" in re.search(r'^LOCAL_PORTS="([^"]+)"', (ROOT / "deploy" / "public-gate.sh").read_text(), re.M).group(1)
    #: NO CADDY SITE NAMES IT, on Testnet's gate or on Mainnet, at either network's port
    for f in [*(ROOT / "deploy" / "gate").rglob("*"), *(ROOT / "deploy" / "mainnet").rglob("*")]:
        if f.is_file():
            text = f.read_text(errors="ignore")
            assert "8792" not in text and "9792" not in text, f
    #: OFF MAINNET SINCE 2026-12-18 (Vincent: « Ok go » to stopping the engine there, « il calcule pour personne »):
    #: left out of its units, its port no longer among those `mainnet-env.sh` reads on the loopback (LOCAL_PORTS)
    spec = importlib.util.spec_from_file_location("mainnet_units", ROOT / "deploy" / "mainnet" / "units.py")
    mainnet_units = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mainnet_units)
    assert "openinterests-hypotheses-admin.service" in mainnet_units.LEFT_OUT
    assert "openinterests-hypotheses-admin.service" not in mainnet_units.RENDERED
    assert 8792 not in mainnet_units.PORTS
    assert "9792" not in re.search(r'^LOCAL_PORTS="([^"]+)"', (ROOT / "deploy" / "mainnet-env.sh").read_text(),
                                   re.M).group(1).split()
    install = (ROOT / "deploy" / "install-hypotheses.sh").read_text()
    assert "openinterests-hypotheses-admin.service" in install


def test_the_admin_imports_no_order_account_or_execution_module():
    for f in (ROOT / "src" / "openinterests" / "app" / "admin_hypotheses.py",
              ROOT / "scripts" / "machine" / "hypotheses_admin.py"):
        tree = ast.parse(f.read_text())
        mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module} | {
            a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        assert not any(m.startswith(("openinterests.orders", "openinterests.account", "openinterests.execution"))
                       for m in mods), (f, mods)


# -- after the correctness review of d4178e61 -----------------------------------------------------------------------

def _bars(first_ms, n, price=1.0):
    return [{"t": first_ms + i * H4, "o": price, "h": price + 0.1, "l": price - 0.1, "c": price, "v": 1} for i in range(n)]


def test_a_ready_confirmed_at_the_last_close_draws_its_plan_from_a_candle_drawn(scene):
    """Finding 1: the box started at the confirmation close — the candle still open, not drawn — and was not drawn."""
    x = next(x for x in hr.hypotheses(scene).values() if "ready" in x)
    p = ah.chart_payload(x, kept_candles.stored(scene, x["coin"], "4h"), now_ms=NOW)
    assert p["from"] // 14400 * 14400 in {b["time"] for b in p["bars"]}
    #: CONFIRMED AT THE LAST CLOSE KEPT: no candle drawn at the close yet — one second before it, the confirmation's
    y = _exited()
    close = y["ready"]["close_ms"]
    q = ah.chart_payload(y, _bars(-20 * H4, close // H4 + 20), now_ms=close + H)
    assert q["bars"][-1]["time"] == (close - H4) // 1000 and q["from"] == close // 1000 - 1


def test_the_plan_starts_at_its_confirmation_close_on_every_unit():
    """Second pass on f37f4f14: from the confirmation candle's open, the box began four hours early on 1H and 15m."""
    x = _exited()
    p = ah.chart_payload(x, _bars(-20 * H4, 40), now_ms=20 * H4)
    assert p["from"] == x["ready"]["close_ms"] // 1000
    for unit in (900, 3600, 14400):                       # where `DRAW_JS` starts the box: the candle of `from`
        assert p["from"] // unit * unit == x["ready"]["close_ms"] // 1000


def test_a_hypothesis_older_than_the_candles_kept_is_read_from_hyperliquid_never_drawn_on_later_ones():
    """Finding 2: an ended hypothesis before the 340 candles kept was framed on the first ones kept, weeks later."""
    x = _exited()
    p = ah.chart_payload(x, _bars(100 * H4, 340), now_ms=500 * H4)
    #: no candle kept: the chart reads its period from Hyperliquid (`chart.SWITCH_JS`, a closed chart's window)
    assert p["bars"] == [] and "frame" not in p and p["to"] and p["end"]
    covered = ah.chart_payload(x, _bars(-20 * H4, 40), now_ms=20 * H4)
    assert covered["bars"] and covered["frame"]["from"] >= 0


def test_event_marks_are_drawn_on_the_4h_chart_only():
    """Finding 3: on 1H and 15m a mark priced at its 4h candle's high landed on the hour that made that high."""
    p = ah.chart_payload(_exited(), _bars(-20 * H4, 40), now_ms=20 * H4)
    assert p["abc_tf_s"] == 14400


def test_the_exit_line_says_the_last_result_written_for_the_trade():
    """Finding 4: a result not evaluable, then evaluated at a later close: the exit line kept the first."""
    x = _exited()
    exit_ = {"kind": "step", "event": "exited", "exit_kind": "stop", "exit_price": "0.050146", "exit_hour_t": 6 * H4,
             "close_ms": 7 * H4, "version": 1}
    x["lines"] = [exit_, {"kind": "end", "event": "end_not_evaluable", "close_ms": 7 * H4, "version": 1},
                  {"kind": "end", "event": "end", "net_r": "-1.0104", "close_ms": 8 * H4, "version": 1}]
    text = _text(ah.hypothesis_page(x, candles=[], now_ms=10 * H4))
    assert "net −1.01 R from fill" in text and "not evaluable" not in text


def test_an_ended_idea_whose_position_is_not_written_yet_is_never_pending():
    """Finding 5: between an hour's end and the next 4h close the position is unknown, never « Pending »."""
    x = dict(_exited(), position={"status": "pending"})
    assert ah.position_cell(x) == "Not judged yet"
    assert "Fill Not judged yet" in _text(ah.hypothesis_page(x, candles=[], now_ms=10 * H4))
    living = dict(x, state=hx.READY)
    living.pop("ended")
    assert ah.position_cell(living) == "Pending"


def test_an_open_position_after_its_idea_ended_keeps_its_chart_live_to_the_last_close():
    """Finding 6: the chart froze at the idea's end while the position still held its stop and target."""
    x = dict(_exited(), position={"status": "open", "fill_price": "0.045593", "fill_hour_t": 5 * H4 + H})
    bars = _bars(-20 * H4, 40)
    p = ah.chart_payload(x, bars, now_ms=20 * H4)
    assert p["to"] == p["bars"][-1]["time"]


def test_small_r_figures_keep_a_significant_digit_and_a_hidden_filter_is_not_applied(scene):
    assert ah.r_text("0.0003") == "+0.0003" and ah.r_text("-0.00004") == "−0.00004"
    (scene / hp.SELECTION).unlink()
    rows = list(hr.hypotheses(scene).values())
    assert ah.filtered(rows, {"selection": "retained"}, known=False) == rows


# -- after the product review --------------------------------------------------------------------------------------

def test_back_from_a_hypothesis_finds_the_registry_as_it_was_left(scene):
    """The operator filters, opens a hypothesis, comes back: the period and the filters are still there."""
    q = {"period": "30d", "state": hx.READY, "selection": "on_home"}
    html = _page(scene, q=q)
    x = next(x for x in hr.hypotheses(scene).values() if "ready" in x)
    href = ah.href_of(x["id"], q)
    assert f'href="{ui_h(href)}"' in html and "period=30d" in href
    page = ah.hypothesis_page(x, candles=[], now_ms=NOW, q=q)
    assert f'href="{ui_h(ah.link(q) + "#" + ah.row_anchor(x["id"]))}">Hypotheses</a>' in page
    assert ah.href_of(x["id"]) == ah.BASE + x["id"].replace(":", "%3A")


def ui_h(s):
    from openinterests.app import ui
    return ui.h(s)


def test_an_ended_hypothesis_says_its_selection_in_the_past_and_the_home_now_is_one_choice(scene):
    """Product review, finding 2: an ended row's « On Home » read as the present; the Home now took two passes."""
    ended = dict(_exited(), state=hx.ENDED)
    assert "Was retained</i>" in ah.marks(ended) and "Was on Home</i>" in ah.marks(ended)
    assert "On Home</i>" not in ah.marks(ended).replace("Was on Home</i>", "")
    rows = list(hr.hypotheses(scene).values()) + [ended]
    now = ah.filtered(rows, {"selection": "home_now"})
    assert now and all(x["state"] != hx.ENDED and x["on_home_at_last_close"] for x in now)
    assert "On Home now" in _text(_page(scene))


def test_back_keeps_see_all_and_returns_to_the_row_opened(scene):
    """Product review, finding 3: past « See all », the way back showed the first 24 rows again."""
    x = next(x for x in hr.hypotheses(scene).values() if "ready" in x)
    q = {"all": "1", "period": "90d"}
    href = ah.href_of(x["id"], q)
    assert "all=1" in href
    page = ah.hypothesis_page(x, candles=[], now_ms=NOW, q=q)
    back = re.search(r'<div class="crumb"><a href="([^"]+)"', page).group(1)
    assert "all=1" in back and back.endswith("#" + ah.row_anchor(x["id"]))
    assert f'id="{ah.row_anchor(x["id"])}"' in _page(scene, q=q)


def test_the_chart_names_only_the_lines_a_decision_reads(scene):
    """Product review, finding 4: six names stacked at the left edge, off their lines; the zone is the box."""
    x = next(x for x in hr.hypotheses(scene).values() if "ready" in x)
    p = ah.chart_payload(x, kept_candles.stored(scene, x["coin"], "4h"), now_ms=NOW)
    assert [l["name"] for l in p["held"] if l.get("name")] == ["Level", "Invalidation", "Stop", "Target"]


def test_late_passes_say_how_late(scene):
    """Product review, finding 5: the delay was a grey and a date to compare with the clock."""
    text = _text(_page(scene, now_ms=CONFIRM + 5 * H))
    assert f"At {ah.when(CONFIRM)} UTC · 5 h ago" in text


def test_registry_lines_of_one_close_in_the_order_they_happened():
    """Product review, finding 8: « Ended · Late » before « Position · Filled » at one close read as an entry after an end."""
    x = _exited()
    x["lines"] = [{"kind": hx.KIND, "event": hx.END, "reason": hx.LATE, "ended_ms": 6 * H4 + 3 * H,
                   "close_ms": 7 * H4, "version": 1},
                  {"kind": "step", "event": "filled", "fill_price": "0.045593", "fill_hour_t": 5 * H4 + H,
                   "close_ms": 7 * H4, "version": 1}]
    text = _text(ah.hypothesis_page(x, candles=[], now_ms=10 * H4))
    assert text.index("Position · Filled") < text.index("Ended · Late")
