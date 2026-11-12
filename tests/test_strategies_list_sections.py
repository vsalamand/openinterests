"""THE STRATEGIES LIST IN TWO SECTIONS (Vincent, 2026-10-15): « Strategies » — every strategy with a saved version,
Active first, then Observed, then Inactive — and « Drafts · N » — the strategies that are only a draft. No folding, no
filter; « + New strategy » at the very top — beside the title on a desktop, right under it on a phone — before any
list; archived strategies are not listed (2026-10-15).

A strategy with a saved version AND unsaved changes is a strategy: listed under « Strategies » at its version's
state (Active, Observed or Inactive), its draft's conditions and side.

EVERY ROW CARRIES AN ACTIVE / INACTIVE SWITCH, NO LABEL (Builder lot A; Vincent, 2026-11-01: « je ne veux pas de
label comme Observed et Draft »): the order still says Observed, the switch says only whether it is in service."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.research.strategies import momentum, pages, store
from tests.momentum_register import in_service
from tests.test_strategies_initial_configurations import CONFIGS

NOW = "2026-10-15T12:00:00.000Z"


def _cfg(stem):
    return json.loads((CONFIGS / f"{stem}.json").read_text())


def _saved(root, ident, stem, name=None):
    d = _cfg(stem)
    store.create(root, ident=ident, name=name or ident, rules=d, now=NOW)
    store.save(root, ident, now=NOW)


def _draft(root, ident, stem):
    store.create(root, ident=ident, name=ident, rules=_cfg(stem), now=NOW)


def scene(root):
    store.seed(root)
    in_service(root)                                                  # Momentum, active (v6), the register's first line
    _saved(root, "ttttt", "4-short-rejected-breakout")
    store.activate(root, "ttttt", now=NOW)
    _saved(root, "watched", "3-long-pullback-in-a-trend")
    store.observe(root, "watched", now=NOW)
    _saved(root, "resting", "5-long-reversal-after-capitulation")
    _saved(root, "edited", "2-long-expansion-after-compression")       # a version, then unsaved changes
    store.edit(root, "edited", rules=dict(_cfg("2-long-expansion-after-compression"), clock="session-openings"), now=NOW)
    _saved(root, "edited-live", "1-long-breakout-after-consolidation")
    store.activate(root, "edited-live", now=NOW)                      # in each group, the store's order (by id)
    store.edit(root, "edited-live", rules=dict(_cfg("1-long-breakout-after-consolidation"), clock="session-openings"),
               now=NOW)
    for i, stem in enumerate(("6a-short-deleveraging-breakdown", "6b-short-deleveraging-sweep", "1-short-breakout-after-consolidation")):
        _draft(root, f"draft-{i}", stem)
    _saved(root, "shelved", "4-long-rejected-breakout")
    store.archive(root, "shelved", now=NOW)


def _sections(html):
    """[(heading, [(id, [its switch's word])])] in the page's order; « new » where « + New strategy » sits."""
    out, cur = [], None
    #: PORTFOLIO'S TABS SAY THE PAGE (UX-I2): the lit tab is its heading
    html = re.sub(r'<nav class="btabs pnav".*?aria-current="page">([^<]*)</a>.*?</nav>', r'<div class="ptitle">\1</div>', html)
    for m in re.finditer(r'<div class="(ptitle|sgroup)">([^<]*)</div>|<a class="row" data-sid="([^"]+)"[^>]*>(.*?)</a>|(id="oinew")', html):
        if m.group(1):
            cur = (m.group(2), [])
            out.append(cur)
        elif m.group(3):
            assert 'class="pill' not in m.group(4)
            cur[1].append((m.group(3), re.findall(r'role="switch"[^>]*><span class="sw" aria-hidden="true"></span>(Active|Inactive)</span>',
                                                  m.group(4))))
        else:
            out.append(("new", []))
    return out


def test_two_sections_active_then_observed_then_inactive_then_drafts_counted(tmp_path):
    scene(tmp_path)
    s = _sections(pages.catalogue(tmp_path))
    heads = [h for h, _ in s]
    assert heads == ["Playbook", "Drafts · 3", "new"]                      # no « Archived » group (2026-10-15)
    strategies = dict(s)["Playbook"]
    assert [i for i, _ in strategies] == ["edited-live", momentum.ID, "ttttt", "watched", "edited", "resting"]
    assert dict(strategies) == {momentum.ID: ["Active"], "ttttt": ["Active"], "edited-live": ["Active"],
                                "watched": ["Inactive"], "resting": ["Inactive"], "edited": ["Inactive"]}
    assert [i for i, _ in dict(s)["Drafts · 3"]] == ["draft-0", "draft-1", "draft-2"]
    assert all(p == ["Inactive"] for _, p in dict(s)["Drafts · 3"])


def test_the_rows_are_unchanged_but_for_the_switch(tmp_path):
    scene(tmp_path)
    html = pages.catalogue(tmp_path)
    row = re.search(r'<a class="row" data-sid="draft-0".*?</a>', html).group(0)
    assert row.startswith('<a class="row" data-sid="draft-0" href="strategies/draft-0/edit/"><div class="mid"><div class="name">'
                          'draft-0</div><div class="sub">7 conditions · Short</div></div><div class="end">'
                          '<span class="actsw" role="switch" tabindex="0" aria-checked="false"><span class="sw" aria-hidden="true">'
                          '</span>Inactive</span></div>')
    #: ⋯ RENAME · ARCHIVE ON THE ROW (Portfolio mandate rev. 3 §1.8), in a sheet
    assert '<button type="button" class="pbmore" aria-label="More" data-sheet="oipb-draft-0">⋯</button>' in row
    assert 'data-pbrn="draft-0">Rename</button>' in row and 'data-pbar="draft-0">Archive</button>' in row


def test_no_draft_no_drafts_section(tmp_path):
    store.seed(tmp_path)
    heads = [h for h, _ in _sections(pages.catalogue(tmp_path))]
    assert heads == ["Playbook", "new"]



def test_new_strategy_comes_after_the_lists(tmp_path):
    """The v9 mockups' Playbook (Portfolio mandate rev. 3 §1.8): the pause, the strategies, the drafts, then « + New
    strategy » — in place of Vincent's 2026-10-15 top, the Playbook being a page of Portfolio's menu now."""
    scene(tmp_path)
    html = pages.catalogue(tmp_path)
    assert html.rindex('<a class="row" data-sid=') < html.index('id="oinew"')


@pytest.mark.render
@pytest.mark.parametrize("width", [400, 1280])
def test_new_strategy_under_the_lists_at_both_widths(tmp_path, width):
    playwright = pytest.importorskip("playwright.sync_api")
    from openinterests.research.momentum_breakout import ui
    scene(tmp_path)
    files = {"strategies/": pages.catalogue(tmp_path), "oi.css": ui.assets()[ui.STYLE_FILE], "oi.js": ui.LIVE_JS}
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": width, "height": 900})

        def site(route):
            path = route.request.url[len("http://oi.test/"):]
            body = files.get(path)
            route.fulfill(status=200 if body is not None else 404, body=body or "",
                          content_type="text/css" if path.endswith(".css") else "text/html")
        p.route("http://oi.test/**", site)
        p.route(re.compile(r"https://.*"), lambda r: r.abort())
        p.goto("http://oi.test/strategies/")
        new, last = p.locator("#oinew").bounding_box(), p.locator("a.row[data-sid]").last.bounding_box()
        assert new["y"] >= last["y"] + last["height"] - 1                     # after every row (the v9, §1.8)
        assert p.evaluate("document.documentElement.scrollWidth") <= width
        b.close()


@pytest.mark.render
def test_the_list_re_sorts_from_the_live_states(tmp_path):
    """Vincent, 2026-10-15: the list follows Activate, Deactivate, Discard, Archive at once — each row moves to
    its section from the editor's live states, an archived strategy leaves, the drafts count follows; also when
    the page comes back from the browser's history."""
    playwright = pytest.importorskip("playwright.sync_api")
    from openinterests.research.momentum_breakout import ui
    scene(tmp_path)
    files = {"strategies/": pages.catalogue(tmp_path), "oi.css": ui.assets()[ui.STYLE_FILE], "oi.js": ui.LIVE_JS}
    live = {"strategies": [
        {"id": momentum.ID, "name": "Momentum Breakout Swing", "versions": [6], "running": 6, "draft": False,
         "observed": None, "archived": False},
        {"id": "draft-0", "name": "draft-0", "versions": [1], "running": 1, "draft": False, "observed": None,
         "archived": False},                                                   # saved and activated since the render
        {"id": "draft-1", "name": "draft-1", "versions": [], "running": None, "draft": True, "observed": None,
         "archived": True},                                                    # archived since the render
        {"id": "draft-2", "name": "draft-2", "versions": [], "running": None, "draft": True, "observed": None,
         "archived": False},
        {"id": "ttttt", "name": "ttttt", "versions": [1], "running": None, "draft": False, "observed": None,
         "archived": False},                                                   # deactivated since the render
        {"id": "watched", "name": "watched", "versions": [1], "running": None, "draft": False,
         "observed": {"since": NOW}, "archived": False},
        {"id": "resting", "name": "resting", "versions": [1], "running": None, "draft": False, "observed": None,
         "archived": False},
        {"id": "edited", "name": "edited", "versions": [1], "running": None, "draft": False, "observed": None,
         "archived": False},                                                   # its changes discarded
        {"id": "edited-live", "name": "edited-live", "versions": [1], "running": 1, "draft": True, "observed": None,
         "archived": False}]}
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": 400, "height": 900})

        def site(route):
            path = route.request.url[len("http://oi.test/"):]
            if path == "api/strategies":
                return route.fulfill(status=200, body=json.dumps(live), content_type="application/json")
            body = files.get(path)
            route.fulfill(status=200 if body is not None else 404, body=body or "",
                          content_type="text/css" if path.endswith(".css") else "text/html")
        p.route("http://oi.test/**", site)
        p.route(re.compile(r"https://.*"), lambda r: r.abort())
        p.goto("http://oi.test/strategies/")
        p.wait_for_function("document.querySelector('[data-sid=\"draft-0\"] .actsw.on')")
        s = _sections(p.content())
        assert [h for h, _ in s] == ["Playbook", "Drafts · 1", "new"]
        assert [i for i, _ in dict(s)["Playbook"]] == [
            momentum.ID, "draft-0", "edited-live", "watched", "ttttt", "resting", "edited"]
        assert dict(dict(s)["Playbook"]) == {momentum.ID: ["Active"], "draft-0": ["Active"],
                                               "edited-live": ["Active"], "watched": ["Inactive"],
                                               "ttttt": ["Inactive"], "resting": ["Inactive"], "edited": ["Inactive"]}
        assert [i for i, _ in dict(s)["Drafts · 1"]] == ["draft-2"]
        assert p.locator('[data-sid="draft-1"]').count() == 0
        live["strategies"][3]["archived"] = True                               # back from the history: re-read
        p.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")
        p.wait_for_function("!document.querySelector('[data-sid=\"draft-2\"]')")
        assert [h for h, _ in _sections(p.content())] == ["Playbook", "new"]
        b.close()


def test_while_the_strategies_are_paused_the_pill_their_references_no_switch(tmp_path):
    """STRATEGIES PAUSED (Vincent, 2026-11-03; Portfolio mandate rev. 3 §1.8): nothing in service — the register says
    since when; each row its plans not taken and their reference net in place of its switch (never a switch while
    paused); a strategy without one « — »."""
    import json
    from decimal import Decimal as D
    from openinterests.research import activations
    store.seed(tmp_path)
    (tmp_path / activations.PATH).parent.mkdir(parents=True, exist_ok=True)
    with open(tmp_path / activations.PATH, "a") as f:
        f.write(json.dumps({"strategy": momentum.ID, "event": "activate", "version": 6, "at": "2026-10-10T08:00:00.000Z"})
                + "\n" + json.dumps({"strategy": momentum.ID, "event": "deactivate", "at": "2026-11-03T09:00:00.000Z"}) + "\n")
    plans = [{"execution": {"declared": None}, "specialist": "momentum-breakout-swing",
              "result": {"exit": {"price": "1"}, "state": "final", "net_usd": x, "final_r_net": "-1"}}
             for x in ("-20.07", "-16.50")]
    taken = dict(plans[0], execution={"declared": {"size": "1"}})
    html = pages.catalogue(tmp_path, fiches=plans + [taken])
    assert '<div class="ppill pbp"><i></i>Strategies paused since 3 Nov</div>' in html
    assert 'role="switch"' not in html.split('<div id="oisaved">')[1].split("<script>")[0]
    assert '<div class="px neg">−$36.57</div><div class="sub">2 not taken</div>' in html
    assert pages.paused_since(tmp_path) == "3 Nov"
    assert pages.references(plans) == {"Momentum Breakout Swing": (D("-36.57"), 2, 0)}


def test_in_service_no_pill_the_switches_kept(tmp_path):
    scene(tmp_path)
    assert pages.paused_since(tmp_path) is None and "Strategies paused" not in pages.catalogue(tmp_path)
