"""THE ADMIN'S ENGINE SETTINGS, READ ONLY (A2 revision 3, Consultation; Vincent, 2026-12-02: « ok vas y », first read
only): served by the hypotheses' Admin beside the registry, each value read where the engine reads it.

The scene is the registry the passes write on the built series of `tests/test_hypotheses_pass.py` (a range broken at
candle 176, a Ready at its close, its position filled in the next 4h block)."""
from __future__ import annotations

import ast
import importlib.util
import json
import re
from pathlib import Path

import pytest

from openinterests.app import admin_engine as ae
from openinterests.app import admin_hypotheses as ah
from openinterests.ideas import hypotheses as hx
from openinterests.ideas import hypotheses_pass as hp
from openinterests.ideas import system_rules
from tests.test_hypotheses_pass import CONFIRM, HOURS, Venue, run_pass

ROOT = Path(__file__).resolve().parents[1]
H = hx.H
NOW = CONFIRM + H + 5 * 60_000


def _admin():
    spec = importlib.util.spec_from_file_location("hypotheses_admin", ROOT / "scripts" / "machine" / "hypotheses_admin.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def scene(tmp_path):
    run_pass(tmp_path, range(160, 178), Venue(HOURS))
    return tmp_path


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).replace("&amp;", "&")


def _get(root, path="/engine/"):
    status, kind, body = _admin().answer(root, path, now_ms=NOW)
    return status, kind, body.decode()


def _released(where: Path, version: int, **values) -> dict:
    """A released version under `where`: version 1's file with `values` changed in its parameters, its pin computed."""
    doc = json.loads((system_rules.DIR / hx.SYSTEM / "v1.json").read_text())
    doc["version"] = version
    for section in doc["parameters"].values():
        for name in section:
            if name in values:
                section[name]["value"] = values[name]
    doc["sha256"] = system_rules.fingerprint(doc)
    d = where / hx.SYSTEM
    d.mkdir(parents=True, exist_ok=True)
    (d / f"v{version}.json").write_text(json.dumps(doc))
    return doc


@pytest.fixture
def systems(tmp_path, monkeypatch):
    """THE ENGINE'S VERSION FILES MOVED TO A FOLDER OF THE TEST: version 1 as released, and what a test adds."""
    where = tmp_path / "systems"
    _released(where, 1)
    monkeypatch.setitem(system_rules.latest.__kwdefaults__, "where", where)
    return where


# -- one source for every value ------------------------------------------------------------------------------------

def test_a_value_changed_in_the_engines_version_changes_the_page(scene, systems, monkeypatch):
    """THE PAGE READS THE VALUES WHERE THE ENGINE READS THEM: a new released version whose minimum net RR is 1.5 and
    whose level window is 240 candles is the one the passes judge with — and the one the page shows, its number, its
    fingerprint, its values; nothing on the page is a copy of version 1."""
    before = _text(_get(scene)[2])
    assert "Version 1" in before and "1 minimum" in before and "180 4H candles · 30 days" in before
    v2 = _released(systems, 2, min_net_rr="1.5", window_candles=240)
    monkeypatch.setitem(system_rules.PINNED[hx.SYSTEM], 2, v2["sha256"])
    assert hp.rules_in_force()["version"] == 2 and hx.parameters(hp.rules_in_force())["min_net_rr"] == 1.5
    status, _kind, html = _get(scene)
    text = _text(html)
    assert status == 200
    assert "Version 2" in text and v2["sha256"][:7] in text and "Version 1" not in text
    assert "1.5 minimum" in text and "1 minimum" not in text
    assert "240 4H candles · 40 days" in text and "180" not in text


def test_every_parameter_of_the_version_in_force_is_on_the_page_once_with_its_value(scene):
    """EACH OF THE VERSION'S TWELVE NUMBERS, ONCE: the four a version may change in Parameters, the eight the method
    sets in Fixed values — a parameter the version adds without its place here fails this test, never left out
    silently."""
    rules = hp.rules_in_force()
    p = hx.parameters(rules)
    shown = [n for n, *_ in ae.PARAMETERS] + [n for n, *_ in ae.FIXED]
    assert sorted(shown) == sorted(p) and len(shown) == len(set(shown)) == 12
    text = _text(_get(scene)[2])
    for name, label, unit, _tip in ae.PARAMETERS:
        assert f"{label} {ae.value_text(name, p[name])} {unit}" in text, name
    assert "Entry zone 0.5 R" in text and "Stop distance 10 % maximum" in text
    assert "Net RR from worst entry 1 minimum" in text and "Watching on the Home 5 shown" in text
    for row in ("Level window 180 4H candles · 30 days Method", "Validity 6 4H candles · 24 h Method",
                "Strong pivot 5 candles each side Method · measured", "Level grouping 0.5 × ATR 14 Daily Method",
                "Range edge 2 contacts Method", "Bounce tolerance 0.5 × ATR 14 4H Method",
                "Fine pivot 2 candles each side Convention · Williams", "ATR period 14 Convention · Wilder"):
        assert row in text, row
    assert f'Version {rules["version"]} {rules["sha256"][:7]} In force' in text


def test_the_page_writes_no_number_of_the_system():
    """THE WORDS AROUND THE NUMBERS ONLY: no numeric literal in the page's module but its own arithmetic (100 for a
    percent) — every figure of the system comes from the version or the engine."""
    tree = ast.parse((ROOT / "src" / "openinterests" / "app" / "admin_engine.py").read_text())
    literals = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and type(n.value) in (int, float)}
    assert literals <= {1, 7, 100}, literals


def test_the_method_reads_its_held_universes_and_unranked_elements_from_the_version_and_the_engine(scene):
    text = _text(_get(scene)[2])
    assert "Crypto · Commodities · FX Stocks · Indices · judged, not published" in text
    assert "Relative strength Not read · not in the rank" in text
    assert "Elements Daily trend · reference Daily trend · maturity · Volume × 4H · OI 4H" in text
    assert "Touch within 0.5 × ATR 14 4H" in text and "no trend: 2 contacts" in text


# -- what lives under the version ---------------------------------------------------------------------------------

def test_the_synthesis_counts_what_lives_under_the_version_and_says_the_closes(scene):
    from openinterests.ideas import hypothesis_registry as hr
    hyps = hr.hypotheses(scene)
    living = [x for x in hyps.values() if x["state"] != hx.ENDED]
    opened = sum((x.get("position") or {}).get("status") == "open" for x in hyps.values())
    assert living and opened == 1
    text = _text(_get(scene)[2])
    n = len(living)
    assert f'Living {n} hypothes{"is" if n == 1 else "es"} · 1 market' in text
    assert "Open positions 1" in text
    assert f"Last close {ah.when(ah.judged_at(hp.views_doc(scene)))} UTC" in text
    assert f'Next close {ah.when(ah.next_close(NOW), "%H:%M")} UTC' in text


def test_late_passes_are_said_with_their_delay_as_the_registry_says_them(scene):
    """THE PASSES STOPPED (review of 765c88b4, finding 1): the last close judged said with how long ago, marked late,
    by the registry's own rule (`admin_hypotheses.STALE_MS`) — never a close that reads as current."""
    at = ah.judged_at(hp.views_doc(scene))
    later = at + ah.STALE_MS + 3 * H + 1
    status, kind, body = _admin().answer(scene, "/engine/", now_ms=later)
    assert f'<b class="late">{ah.when(at)} UTC · {(later - at) // H} h ago</b>' in body.decode()
    assert '<b class="late">' not in _get(scene)[2]           # on time: the close alone


def test_the_last_close_is_the_4h_clocks_and_an_hourly_pass_never_hides_it_stopped(scene):
    """THE 4H CLOCK READ ALONE (second pass of the review, IMPORTANT): the hourly pass rewrites `hour_ms` each hour even
    when the 4h close failed — « Last close » is the 4h close the views say, late once the next one is past its retry
    hour, and a close left incomplete is said."""
    views = hp.views_doc(scene)
    close = views["close_ms"]
    stopped = dict(views, hour_ms=close + 2 * hx.H4 + 2 * H)       # the hours went on, the 4h clock did not
    later = close + 2 * hx.H4 + 2 * H + 5 * 60_000
    rules = hp.rules_in_force()
    html = ae.summary(rules, {}, stopped, now_ms=later)
    assert f'<b class="late">{ah.when(close)} UTC · {(later - close) // H} h ago</b>' in html
    #: on time: the close alone, through the block and its retry hour
    for now in (close + 5 * 60_000, close + hx.H4 + H):
        assert f"<b>{ah.when(close)} UTC</b>" in ae.summary(rules, {}, views, now_ms=now), now
    assert '<b class="late">' in ae.summary(rules, {}, views, now_ms=close + hx.H4 + H + 1)
    #: judged in part: said, never a close that reads as complete
    part = dict(views, complete=False)
    assert f'<b class="late">{ah.when(close)} UTC · incomplete</b>' in ae.summary(rules, {}, part, now_ms=close + H + 1)
    assert f"<b>{ah.when(close)} UTC</b>" in ae.summary(rules, {}, part, now_ms=close + 5 * 60_000)


def test_a_registry_not_read_is_said_never_zero(scene, monkeypatch):
    from openinterests.ideas import hypothesis_registry as hr

    def broken(root):
        raise OSError("unreadable")
    monkeypatch.setattr(hr, "hypotheses", broken)
    status, _kind, html = _get(scene)
    text = _text(html)
    assert status == 200 and "Living Not read" in text and "Open positions Not read" in text
    assert "Entry zone 0.5 R" in text                     # the version still read: its values shown


def test_a_version_the_engine_refuses_is_said_with_why_and_shows_no_value(scene, systems, monkeypatch):
    """THE VERSION REFUSED STOPS THE 4H PASS TOO (`four_hour_pass` reads `rules_in_force`; review of 765c88b4, finding
    2): said as the engine's state, with why — rewritten, not pinned, absent —, never as a page not read."""
    v1 = systems / hx.SYSTEM / "v1.json"
    v1.write_text(v1.read_text().replace(": 180", ": 181"))
    with pytest.raises(system_rules.RulesRefusal):
        hp.rules_in_force()
    with pytest.raises(system_rules.RulesRefusal):
        hp.four_hour_pass(scene, close_ms=NOW // hx.H4 * hx.H4, now_ms=NOW, read=None, capture_now={})
    status, _kind, html = _get(scene)
    assert status == 503 and "181" not in html
    assert "Version 1 refused · rewritten since its release · no 4H close judged" in _text(html)
    v1.unlink()
    _released(systems, 2)
    assert "Version 2 refused · not released · no 4H close judged" in _text(_get(scene)[2])
    monkeypatch.setitem(system_rules.PINNED[hx.SYSTEM], 2, "0" * 64)
    assert "Version 2 refused · rewritten since its release · no 4H close judged" in _text(_get(scene)[2])
    (systems / hx.SYSTEM / "v2.json").unlink()
    assert "No version · no 4H close judged" in _text(_get(scene)[2])
    assert "—" not in _get(scene)[2]


# -- read only, beside the registry -------------------------------------------------------------------------------

def test_the_page_offers_no_change(scene):
    """READ ONLY IN THIS LOT: no form, no field, no Edit — the only buttons are the ⓘ."""
    html = _get(scene)[2]
    assert "<form" not in html and "<input" not in html and "Edit" not in _text(html)
    assert re.findall(r"<button[^>]*>", html) and all('class="oii"' in b for b in re.findall(r"<button[^>]*>", html))


def test_the_registry_and_the_engine_settings_link_to_each_other_at_the_computer_and_on_a_phone(scene):
    """ONE NAVIGATION, TWO ENTRIES: the sidebar at the computer, the menu of the top bar on a phone; the page shown
    marked."""
    reg = _get(scene, "/hypotheses/")[2]
    eng = _get(scene)[2]
    for html, on, off in ((reg, ah.BASE, ae.BASE), (eng, ae.BASE, ah.BASE)):
        side = re.search(r'<aside class="sbar">.*?</aside>', html, re.S).group(0)
        phone = re.search(r'<header class="ptop">.*?</header>', html, re.S).group(0)
        for where in (side, phone):
            assert re.search(rf'<a class="[^"]*\bon\b[^"]*" href="{on}"', where), where
            assert re.search(rf'<a class="(?![^"]*\bon\b)[^"]*" href="{off}"', where), where
    assert "Trade Ideas" in reg and "Engine settings" in reg
    assert "<title>Engine settings · Admin · Open Interests</title>" in eng


def test_the_service_serves_the_page_to_a_get_and_a_head_only(scene):
    import http.client
    import threading
    from http.server import ThreadingHTTPServer
    a = _admin()
    server = ThreadingHTTPServer(("127.0.0.1", 0), a.handler_for(scene, clock=lambda: NOW / 1000))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    try:
        for method, code in (("GET", 200), ("HEAD", 200), ("POST", 405), ("PUT", 405), ("DELETE", 405)):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            c.request(method, "/engine/", headers={"Host": f"127.0.0.1:{port}"})
            r = c.getresponse()
            assert r.status == code, (method, r.status)
            body = r.read()
            if method == "GET":
                assert b"Parameters" in body
    finally:
        server.shutdown()
        server.server_close()
