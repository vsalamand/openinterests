"""TRADE IDEAS, LOT F (`docs/machine/IDEAS-MANDATE.md` §6), as Strategies' lot 4 changed it (framing 61 §4): the library
lists the strategies, the former ones greyed; the Playbook those followed; the fiche; the Builder whose Save serves the
next ideas, an active strategy's new version served at once — the user's own strategy, the starting ones the
platform's."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from openinterests.research import ideas
from openinterests.research.strategies import editor, starting, store
from openinterests.app import playbook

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


def test_the_library_lists_the_simple_strategies_then_the_former_greyed_the_playbook_those_followed(root):
    """Since lot 4 (framing 61 §4): the library lists every published strategy — the former ones after, greyed, their
    former Builder kept —; the Playbook only those followed, no creation there."""
    from openinterests.research.strategies import library
    store.unfollow(root, "volume-spike-breakout", now=NOW)
    html = library.page(root).split('class="slib" data-list="archived"')[0]
    assert re.findall(r'class="slr[^"]*" data-sid="([^"]+)"', html) == [
        "short-build-up-breakdown", "spot-bid-breakout", "volume-spike-breakout", "old-one"]
    assert 'href="watchlist/old-one/edit/"' in html and html.count('data-follow="') == 3
    #: THE PLAYBOOK IS « FOLLOWED » (Strategies › Ideas mandate §4): those followed, marked for the toggle
    assert re.findall(r'data-sid="([^"]+)" data-followed="1"', html) == ["short-build-up-breakdown", "spot-bid-breakout"]
    assert "v1" not in html and "Observed" not in html


def test_the_fiche_its_three_parts_by_question_its_size_and_not_evaluated(root):
    html = playbook.fiche(root, "short-build-up-breakdown")
    import html as _html
    text = _html.unescape(re.sub(r"<[^>]+>", "|", html))
    from openinterests.research.momentum_breakout import readings
    for words in ("Conditions|", f"{readings.family_name('positioning')}|", "Price ↓ · OI ↑ · 24h", "Price|",
                  "Price % · 7d < 0",
                  "Trigger|", "Unit|", "4H", "Breakdown|", "Close below the 20-candle low", "Plan|", "Entry|",
                  "Up to 1 % below the trigger close", "Stop|", "Above the trigger candle", "Target|", "2 R", "Validity|",
                  "6 candles", "Size|", "Your risk settings", "0 trades"):
        assert words in text, words
    assert "Short build-up · 24h" not in text                                 # a thesis, never a fact (framing 61 §2)
    assert 'href="watchlist/short-build-up-breakdown/duplicate/">Duplicate' in html
    #: NONE, NOTHING TO OPEN (review of the journeys): never the whole Journal behind « 0 › »
    assert "/portfolio/journal/" not in html


def test_the_builder_saves_a_new_strategy_active_its_name_written_from_its_parts(root):
    e = editor.Editor(root)
    got = e.simple("short-covering-breakdown", {"name": "", "fields": FIELDS, "new": True})
    assert got["name"] == "Short covering · Breakdown" and got["version"] == 1
    #: ITS ID THE SERVER'S (plan A6, lot 3): its name's short form and ten random characters
    assert got["id"].startswith("short-covering-breakdown-") and len(got["id"]) == len("short-covering-breakdown-") + 10
    v = store.load(root, got["id"], 1)
    comp = v["result"]["composition"]
    assert comp["entry"]["max_over"] == "0.005" and comp["target"]["r"] == "3" and comp["validity"]["n"] == "4"
    assert store.observed(root)[got["id"]] == 1                         # active once saved (decision 7)
    assert list(dict.fromkeys(p[0] for p in playbook.parts(v))) == ["Conditions", "Trigger", "Plan"]


def _mine(root, ident="mine-one"):
    """A strategy of the user's own, in service (the starting strategies are the user's): the editor and its id."""
    e = editor.Editor(root)
    got = e.simple(ident, {"name": "Mine one", "fields": dict(FIELDS, direction="long"), "new": True, "active": True})
    return e, got["id"]


def test_save_on_an_active_strategy_serves_its_new_version_at_once(root):
    e, mine = _mine(root)
    got = e.simple(mine, {"name": "Mine one", "fields": dict(FIELDS, direction="long", candles="5")})
    assert got["version"] == 2 and store.observed(root)[mine] == 2
    assert [d["version"] for d in ideas.active(root) if d["id"] == mine] == [2]


def test_the_owner_s_service_switch_answers_its_state(root):
    e, mine = _mine(root)
    assert e.unobserve(mine) == {"id": mine, "observed": None}
    assert e.observe(mine)["observed"] == 1


@pytest.mark.parametrize("bad", [dict(FIELDS, unit="1h"), dict(FIELDS, n="30"), dict(FIELDS, context=[{"reading": "Moon"}]),
                                 dict(FIELDS, setup=[dict(FIELDS["setup"][0], value="x")])])
def test_a_field_outside_the_four_parts_is_refused_nothing_written(root, bad):
    with pytest.raises(editor.Refused):
        editor.Editor(root).simple("x-y", {"name": "X", "fields": bad, "new": True})
    assert store.versions(root, "x-y") == [] if (root / store.ROOT_NAME / "x-y").exists() else True


def test_the_pages_are_written_for_each_simple_strategy(root):
    _, mine = _mine(root)
    assert {"watchlist/new/index.html", "watchlist/index.html", "watchlist/spot-bid-breakout/index.html",
            "watchlist/spot-bid-breakout/duplicate/index.html", f"watchlist/{mine}/simple/index.html"} <= set(got := playbook.files(root))
    assert "watchlist/old-one/index.html" not in got and "watchlist/spot-bid-breakout/simple/index.html" in got  # the user's: its Builder
    assert starting.default_name({"direction": "long", "context": [{"reading": "Volume spike"}]}) == "Volume spike · Breakout"


def test_new_and_duplicate_never_change_a_strategy_that_exists(root):
    """Independent review of UX-I2 (BLOCKER): the name writes the id; a new strategy never edits the active one."""
    e = editor.Editor(root)
    with pytest.raises(editor.Refused, match="already named"):
        e.simple("spot-bid-breakout", {"name": "Spot bid · Breakout", "fields": dict(FIELDS, direction="long"), "new": True})
    got = e.simple("spot-bid-breakout", {"name": "Spot bid · Breakout · Daily", "fields": dict(FIELDS, direction="long"),
                                         "new": True})
    assert got["id"].startswith("spot-bid-breakout-daily-") and [v["version"] for v in store.versions(root, "spot-bid-breakout")] == [1]
    assert store.observed(root)["spot-bid-breakout"] == 1 and store.observed(root)[got["id"]] == 1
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
    assert got["name"] == "Spot bid · Breakout 2" and got["id"].startswith("spot-bid-breakout-2-")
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
    from openinterests.app import ui
    import os
    site = tmp_path / "site"
    site.mkdir()
    #: THE USER'S OWN STRATEGY (lot 4): only its owner has its Builder
    mine = editor.Editor(root).simple("mine-one", {"name": "Mine one", "fields": FIELDS, "new": True})["id"]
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
            p.goto(f"http://127.0.0.1:{srv.server_address[1]}/watchlist/{mine}/simple/")
            #: ONE PART, « CONDITIONS » (Vincent, 2026-11-13): its « + Add », Data's families in Data's order and words
            #: SINCE LOT 4, THE SCREENER: a period and a threshold on each row, « + »
            from openinterests.research.strategies import picker
            fams = [q["name"] for q in picker.catalogue()]
            p.click('[data-addto="context"]')
            assert p.locator("#blayer .pkg > span:first-child").all_text_contents() == fams
            p.select_option('[data-pk="m:rsi"] [data-op]', "above")
            p.fill('[data-pk="m:rsi"] [data-val]', "70")
            p.click('[data-pk="m:rsi"] [data-pkadd]')
            p.click("#bsx")
            assert "RSI 14" in p.inner_text("#rsec-conditions") and "24h · > 70" in p.inner_text("#rsec-conditions")
            assert p.locator("#rsec-conditions .rfam").all_text_contents() == [
                q["name"] for q in picker.catalogue() if q["id"] in ("price", "positioning")]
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
    #: THE SAVE, among the cards' and the screener's counts (lot 4 review: « N of M markets now »)
    path, body = [x for x in posted if x[0] != "/api/strategies/counts"][-1]
    assert path == f"/api/strategies/{mine}/simple"
    f = body["fields"]
    assert f["stop"] == {"kind": "extreme_n", "n": "10"} and f["context"][-1] == {"metric": "rsi", "window": "24h",
                                                                                 "op": "above", "value": "70"}
    rules = starting.simple_rules(f)
    assert rules["result"]["composition"]["stop"] == {"kind": "extreme_n", "n": "10"}
    assert [c["role"] for c in rules["selection"]["criteria"] if c["params"] == {"metric": "rsi", "window": "24h"}] \
        == ["context"]                                  # a condition added: a Condition, judged as every other
