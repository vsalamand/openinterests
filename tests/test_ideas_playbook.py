"""TRADE IDEAS, LOT F (`docs/machine/IDEAS-MANDATE.md` §6): the Playbook of the four parts — Active then Inactive, side
and unit, a switch that observes; the strategies of before listed Inactive, greyed; the fiche; the Builder whose Save
serves the next ideas, an active strategy's new version served at once."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from openinterests.research import ideas
from openinterests.research.strategies import editor, playbook, starting, store

NOW = "2026-11-12T12:00:00.000Z"
FIELDS = {"direction": "short", "unit": "4h", "context": [{"reading": "Short covering", "window": "24h"}],
          "setup": [{"metric": "price_change", "window": "7d", "op": "below", "value": "0"}], "n": "55",
          "entry_pct": "0.5", "r": "3", "candles": "4"}


@pytest.fixture
def root(tmp_path):
    ideas.install(tmp_path, now_iso=NOW)
    cfg = json.loads(next(Path("docs/strategies/configs").glob("*.json")).read_text())
    store.create(tmp_path, ident="old-one", name="Old one", rules=cfg, now=NOW)
    store.save(tmp_path, "old-one", now=NOW)
    return tmp_path


def _rows(html):
    return re.findall(r'data-sid="([^"]+)"[^>]*><a[^>]*>[^<]*(?:<small>([^<]*)</small>)?</a>.*?aria-checked="(true|false)"'
                      r'( disabled)?', html)


def test_the_list_active_then_inactive_with_side_and_unit_the_former_greyed(root):
    store.unobserve(root, "volume-spike-breakout", now=NOW)
    html = playbook.listing(root)
    assert html.index(">Active<") < html.index(">Inactive<") < html.index("+ New strategy")
    assert _rows(html) == [("short-build-up-breakdown", "Short · 4H", "true", ""), ("spot-bid-breakout", "Long · 4H", "true", ""),
                           ("volume-spike-breakout", "Long · Daily", "false", ""), ("old-one", "", "false", " disabled")]
    assert "v1" not in html and "Observed" not in html


def test_the_fiche_its_four_parts_its_size_and_not_evaluated(root):
    html = playbook.fiche(root, "short-build-up-breakdown")
    import html as _html
    text = _html.unescape(re.sub(r"<[^>]+>", "|", html))
    for words in ("Conditions|", "Positioning change|", "Short build-up · 24h", "Price ↓ · OI ↑", "Price|", "Price % · 7d < 0",
                  "Trigger|",
                  "4H close below the 20-candle low", "Plan|", "Entry up to 1 % below the trigger close",
                  "Stop above the trigger candle", "Target 2 R", "Valid 6 candles", "Size|", "Your risk settings",
                  "Evaluation|", "Not evaluated", "Your trades|"):
        assert words in text, words
    assert 'href="strategies/short-build-up-breakdown/duplicate/">Duplicate' in html
    #: NONE, NOTHING TO OPEN (review of the journeys): never the whole Journal behind « 0 › »
    assert '<span class="pk">Your trades</span><span class="pv">0</span></div>' in html and "/portfolio/journal/" not in html


def test_the_builder_saves_a_new_strategy_inactive_its_name_written_from_its_parts(root):
    e = editor.Editor(root)
    got = e.simple("short-covering-breakdown", {"name": "", "fields": FIELDS, "new": True})
    assert got["name"] == "Short covering · Breakdown" and got["version"] == 1
    v = store.load(root, "short-covering-breakdown", 1)
    comp = v["result"]["composition"]
    assert comp["entry"]["max_over"] == "0.005" and comp["target"]["r"] == "3" and comp["validity"]["n"] == "4"
    assert "short-covering-breakdown" not in store.observed(root)
    assert list(dict.fromkeys(p[0] for p in playbook.parts(v))) == ["Conditions", "Trigger", "Plan"]


def test_save_on_an_active_strategy_serves_its_new_version_at_once(root):
    e = editor.Editor(root)
    got = e.simple("spot-bid-breakout", {"name": "Spot bid · Breakout", "fields": dict(FIELDS, direction="long")})
    assert got["version"] == 2 and store.observed(root)["spot-bid-breakout"] == 2
    assert [d["version"] for d in ideas.active(root) if d["id"] == "spot-bid-breakout"] == [2]


def test_the_switch_observes_and_answers_its_state(root):
    e = editor.Editor(root)
    assert e.unobserve("spot-bid-breakout") == {"id": "spot-bid-breakout", "observed": None}
    assert e.observe("spot-bid-breakout")["observed"] == 1


@pytest.mark.parametrize("bad", [dict(FIELDS, unit="1h"), dict(FIELDS, n="30"), dict(FIELDS, context=[{"reading": "Moon"}]),
                                 dict(FIELDS, setup=[dict(FIELDS["setup"][0], value="x")])])
def test_a_field_outside_the_four_parts_is_refused_nothing_written(root, bad):
    with pytest.raises(editor.Refused):
        editor.Editor(root).simple("x-y", {"name": "X", "fields": bad, "new": True})
    assert store.versions(root, "x-y") == [] if (root / store.ROOT_NAME / "x-y").exists() else True


def test_the_pages_are_written_for_each_simple_strategy(root):
    got = playbook.files(root)
    assert {"strategies/new/index.html", "strategies/spot-bid-breakout/index.html",
            "strategies/spot-bid-breakout/simple/index.html"} <= set(got)
    assert "strategies/old-one/index.html" not in got
    assert starting.default_name({"direction": "long", "context": [{"reading": "Volume spike"}]}) == "Volume spike · Breakout"


def test_new_and_duplicate_never_change_a_strategy_that_exists(root):
    """Independent review of UX-I2 (BLOCKER): the name writes the id; a new strategy never edits the active one."""
    e = editor.Editor(root)
    with pytest.raises(editor.Refused, match="already named"):
        e.simple("spot-bid-breakout", {"name": "Spot bid · Breakout", "fields": dict(FIELDS, direction="long"), "new": True})
    got = e.simple("spot-bid-breakout", {"name": "Spot bid · Breakout · Daily", "fields": dict(FIELDS, direction="long"),
                                         "new": True})
    assert got["id"] == "spot-bid-breakout-2" and [v["version"] for v in store.versions(root, "spot-bid-breakout")] == [1]
    assert "spot-bid-breakout-2" not in store.observed(root)
    with pytest.raises(editor.Refused, match="no such strategy"):
        e.simple("nothing-here", {"name": "X", "fields": FIELDS})


def test_context_and_setup_take_readings_and_measures_several_each(root):
    fields = dict(FIELDS, context=[{"reading": "Spot bid", "window": "24h"},
                                   {"metric": "volume_x", "window": "24h", "op": "at_least", "value": "2"}],
                  setup=[{"metric": "price_change", "window": "7d", "op": "above", "value": "0"},
                         {"reading": "Long build-up", "window": "4h"}])
    rules = starting.simple_rules(fields)
    assert [(c["element"], c["role"]) for c in rules["selection"]["criteria"]] == [
        ("m.reading", "context"), ("m.data", "context"), ("m.data", "precondition"), ("m.reading", "precondition"),
        ("m.breakdown_low", "setup")]


def test_a_name_the_builder_wrote_takes_the_next_free_one_a_typed_one_is_refused_before_anything(root):
    e = editor.Editor(root)
    got = e.simple("spot-bid-breakout", {"name": "Spot bid · Breakout", "fields": dict(FIELDS, direction="long"),
                                         "new": True, "auto": True})
    assert got["name"] == "Spot bid · Breakout 2" and got["id"] == "spot-bid-breakout-2"
    with pytest.raises(editor.Refused, match="already named"):
        e.simple("short-build-up-breakdown", {"name": "Spot bid · Breakout", "fields": FIELDS})
    assert store.draft(root, "short-build-up-breakdown") is None       # refused before any draft is written


def test_a_strategy_reads_at_least_one_context_and_a_new_one_opens_empty(root):
    with pytest.raises(editor.Refused, match="Condition"):
        editor.Editor(root).simple("bare", {"name": "Bare", "fields": dict(FIELDS, context=[], setup=[]), "new": True})
    page = playbook.builder(root, None)
    assert '"context": []' in page and '"setup": []' in page


@pytest.mark.render
def test_the_builder_of_the_validated_components_adds_a_measure_of_data_and_a_stop_and_saves_them(root, tmp_path):
    """Vincent's GO (UX-I2): the validated Builder's components on the four parts — « + Add » opens Data's families,
    RSI 14 chosen and set; the Stop's sheet, « N candles »; Save posts these fields, which the editor reads as rules
    (`starting.simple_rules`), the Stop and the Target in the composition's kinds."""
    import threading
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    from playwright.sync_api import sync_playwright
    from openinterests.research.momentum_breakout import ui
    import os
    site = tmp_path / "site"
    site.mkdir()
    for k, v in {**ui.assets(), **playbook.files(root)}.items():
        (site / k).parent.mkdir(parents=True, exist_ok=True)
        (site / k).write_text(v)
    posted = []

    class H(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(site), **k)

        def log_message(self, *a):
            return

        def do_POST(self):
            posted.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            body = b'{"say": "kept"}'
            self.send_response(409)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(**({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM") else {}))
            p = b.new_page(viewport={"width": 1280, "height": 900})
            p.goto(f"http://127.0.0.1:{srv.server_address[1]}/strategies/short-build-up-breakdown/simple/")
            #: ONE PART, « CONDITIONS » (Vincent, 2026-11-13): its « + Add », Data's families, Price last
            p.click('[data-addto="context"]')
            assert p.locator("#blayer .rsub").all_inner_texts() == ["Activity", "Positioning", "Flows",
                                                                     "Risk & liquidity", "Price"]
            p.click('#blayer [data-add="m:rsi"]')
            p.fill("#bval", "70")
            p.click('#blayer [data-sa="1"]')
            assert "RSI 14" in p.inner_text("#rsec-conditions") and "24h · > 70" in p.inner_text("#rsec-conditions")
            assert p.locator("#rsec-conditions .rfam").all_inner_texts() == ["Positioning", "Price"]
            p.click('[data-plan="stop"]')
            p.click('#blayer [data-seg="kind"] [data-v="extreme_n"]')
            p.fill("#bval", "10")
            p.click('#blayer [data-sa="1"]')
            assert "Above the 10-candle high" in p.inner_text("#rsec-plan")
            p.click("#bsave")
            p.wait_for_timeout(300)
            b.close()
    finally:
        srv.shutdown()
    path, body = posted[-1]
    assert path == "/api/strategies/short-build-up-breakdown/simple"
    f = body["fields"]
    assert f["stop"] == {"kind": "extreme_n", "n": "10"} and f["context"][-1] == {"metric": "rsi", "window": "24h",
                                                                                 "op": "above", "value": "70"}
    rules = starting.simple_rules(f)
    assert rules["result"]["composition"]["stop"] == {"kind": "extreme_n", "n": "10"}
    assert [c["role"] for c in rules["selection"]["criteria"] if c["params"] == {"metric": "rsi", "window": "24h"}] \
        == ["context"]                                  # a condition added: a Condition, judged as every other
