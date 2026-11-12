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
    for words in ("Context|", "Short build-up · 24h", "Price ↓ · OI ↑", "Setup|", "Price % · 7d < 0", "Trigger|",
                  "4H close below the 20-candle low", "Plan|", "Entry up to 1 % below the trigger close",
                  "Stop above the trigger candle", "Target 2 R", "Valid 6 candles", "Size|", "Your risk settings",
                  "Evaluation|", "Not evaluated", "Your trades|", "0 ›"):
        assert words in text, words
    assert 'href="strategies/short-build-up-breakdown/duplicate/">Duplicate' in html


def test_the_builder_saves_a_new_strategy_inactive_its_name_written_from_its_parts(root):
    e = editor.Editor(root)
    got = e.simple("short-covering-breakdown", {"name": "", "fields": FIELDS, "new": True})
    assert got["name"] == "Short covering · Breakdown" and got["version"] == 1
    v = store.load(root, "short-covering-breakdown", 1)
    comp = v["result"]["composition"]
    assert comp["entry"]["max_over"] == "0.005" and comp["target"]["r"] == "3" and comp["validity"]["n"] == "4"
    assert "short-covering-breakdown" not in store.observed(root)
    assert list(dict.fromkeys(p[0] for p in playbook.parts(v))) == ["Context", "Setup", "Trigger", "Plan"]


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
    with pytest.raises(editor.Refused, match="Context"):
        editor.Editor(root).simple("bare", {"name": "Bare", "fields": dict(FIELDS, context=[], setup=[]), "new": True})
    page = playbook.builder(root, None)
    assert '"context": []' in page and '"setup": []' in page


def test_the_builder_s_selects_keep_their_values_whole():
    """Re-review of UX-I2 (BLOCKER): a plain value — « 24h », « 20 » — is one option, never its characters."""
    import shutil
    import subprocess
    node = shutil.which("node")
    if node is None:
        pytest.skip("node not installed")
    js = playbook.BUILDER_JS
    fn = js[js.index("function sel("):js.index("//: ONE ITEM, ONE LINE")]
    out = subprocess.run([node, "-e", "function esc(s){return String(s);}" + fn
                          + "console.log(sel('w',['1h','24h'],'24h')+sel('d',[['long','Long']],'long'))"],
                         capture_output=True, text=True).stdout
    assert '<option value="24h" selected>24h</option>' in out and '<option value="long" selected>Long</option>' in out
