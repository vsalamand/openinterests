"""LOT A OF THE BUILDER FRAMING (dossier 42, R1–R5 ratified by Vincent 2026-11-01): « Rename » in the Builder's ⋯ menu,
a name another strategy already bears refused; on the Playbook list an Active / Inactive switch on every row and NO
label (« je ne veux pas de label comme Observed et Draft », Vincent 2026-11-01); the switch opens the Builder's OWN
Activate / Deactivate sheet — the same component, endpoint and refusals — over the list."""
from __future__ import annotations

import functools
import re
import threading
from http.server import ThreadingHTTPServer

import pytest

from openinterests.app import builder_page, strategy_pages as pages
from openinterests.ideas.strategies import editor as ed, store
from tests.test_strategies_list_sections import NOW, scene
from tests.test_strategies_rename_and_live_list import saved


# ── Rename ────────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_a_name_another_strategy_bears_is_refused(tmp_path):
    saved(tmp_path)
    saved(tmp_path, "other", "Other setup")
    with pytest.raises(ed.Refused, match="another strategy is already named"):
        ed.Editor(tmp_path).rename("fade", {"name": "  other SETUP "})
    assert store.name(tmp_path, "fade") == "Divergence fade"


def test_a_strategy_keeps_or_recases_its_own_name(tmp_path):
    saved(tmp_path)
    assert ed.Editor(tmp_path).rename("fade", {"name": "Divergence fade"})["name"] == "Divergence fade"
    assert ed.Editor(tmp_path).rename("fade", {"name": "Divergence Fade"})["name"] == "Divergence Fade"


def test_rename_is_in_the_builder_s_more_menu_and_opens_the_name_sheet():
    html = builder_page.builder_page("fade", "Divergence fade")
    menu = re.search(r'<div class="bmenu" id="bmenu" hidden>(.*?)</div>', html).group(1)
    assert re.findall(r"<button id=\"(\w+)\">([^<]+)</button>", menu)[0] == ("brename", "Rename")
    assert 'el("brename").onclick' in html and 'el("bname").click()' in html


# ── The list: a switch, no label ──────────────────────────────────────────────────────────────────────────────────────

def _rows(html):
    return {m.group(1): m.group(2) for m in re.finditer(r'<a class="row" data-sid="([^"]+)"[^>]*>(.*?)</a>', html)}


def test_every_row_has_a_switch_and_no_label(tmp_path):
    scene(tmp_path)
    rows = _rows(pages.catalogue(tmp_path))
    assert rows and all('class="pill' not in r for r in rows.values())
    on = {i: re.search(r'role="switch"[^>]*aria-checked="(true|false)"', r).group(1) for i, r in rows.items()}
    assert {i for i, v in on.items() if v == "true"} == {"ttttt", "edited-live", "momentum-breakout-swing"}
    assert on["watched"] == on["resting"] == on["edited"] == on["draft-0"] == "false"
    assert all(re.search(r">(Active|Inactive)</span>", r) for r in rows.values())


def test_the_live_list_writes_the_switch_never_a_pill(tmp_path):
    scene(tmp_path)
    html = pages.catalogue(tmp_path)
    live = re.search(r'<script>\(function\(\)\{function go\(\).*?</script>', html).group(0)
    assert "pill" not in live and "aria-checked" in live


def test_the_switch_opens_the_builder_s_own_sheet(tmp_path):
    scene(tmp_path)
    html = pages.catalogue(tmp_path)
    assert "/edit/?sheet=switch" in html and "oi-sheet-closed" in html
    b = builder_page.builder_page("fade", "Divergence fade")
    assert 'get("sheet") === "switch"' in b and 'el("bact").click()' in b and "oi-sheet-closed" in b


# ── In a browser: the library's row, its Builder, the Builder's own sheet ───────────────────────────────────────────

@pytest.fixture
def site(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    from openinterests.app import ui
    from tests.test_strategies_edit_page import _dashboard
    root, out = tmp_path / "root", tmp_path / "site"
    scene(root)
    for rel, text in pages.render(root).items():
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        (out / rel).write_text(text)
    for name, text in ui.assets().items():
        (out / name).write_text(text)
    editor = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(root)))
    from tests.part_wait import part_desk
    from tests.conftest import SCENE_ACCOUNT
    from openinterests.execution import network
    #: THE TRADER'S ACCOUNT NAMED, the editor's and the part's the same (plan A3, lot 2: its own rows beside its part)
    (root / network.current()).mkdir(parents=True, exist_ok=True)
    (root / network.current() / "state.json").write_text('{"account": "%s"}' % SCENE_ACCOUNT)
    desk = part_desk(root)                              # the library's account part (plan A3, lot 2)
    dash = _dashboard()
    dash.Handler.strategies_port, dash.Handler.api_port = editor.server_address[1], desk.server_address[1]
    front = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(dash.Handler, directory=str(out)))
    for s in (editor, front):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    with playwright.sync_playwright() as pw:
        import os
        b = pw.chromium.launch(**({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM") else {}))
        yield b, f"http://127.0.0.1:{front.server_address[1]}/watchlist/library/", root
        b.close()
    for s in (editor, desk, front):
        s.shutdown()


#: THE LIST NO LONGER SWITCHES A FORMER STRATEGY (Trade Ideas lot F, 3b0c5c33 via #1294, mandate rev. 7 §6.1 ratified by
#: Vincent 2026-11-12: « leur interrupteur est grisé »; Strategies lot 4, b4faf291 via #1305, screens validated by Vincent
#: 2026-11-13: /watchlist/ is the library, « the former strategies listed after, greyed, their former Builder kept »).
#: Lot A's guarantee holds on that structure: a former strategy is switched only through its Builder's OWN Activate /
#: Deactivate sheet — the same component, endpoint and refusals —, which its row opens; the row itself switches nothing.

def _open_from_the_library(p, url, ident):
    p.goto(url)
    row = p.locator(f'.slib[data-list="library"] .slr.old[data-sid="{ident}"]')
    row.wait_for()
    assert row.locator('[role="switch"]').count() == 0                # the list switches nothing (lot F, lot 4)
    row.locator("a").click()
    p.wait_for_url(f"**/watchlist/{ident}/edit/")
    p.wait_for_selector("#bact")
    return p.locator("#bact")


@pytest.mark.render
@pytest.mark.parametrize("width", [400, 1280])
@pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of the interface, its code kept")
def test_activate_from_the_list_through_the_builder_s_sheet(site, width):
    b, url, root = site
    p = b.new_page(viewport={"width": width, "height": 900})
    sw = _open_from_the_library(p, url, "resting")
    assert sw.get_attribute("aria-checked") == "false" and "resting" not in store.running(root)  # opening is not switching
    sw.click()
    p.locator(".sheet h3").wait_for()
    assert p.locator(".sheet h3").inner_text() == "Activate"         # the Builder's own sheet, in its own page
    assert p.locator("iframe.oisheet").count() == 0
    p.locator('.sheet [data-sa="1"]').click()
    p.wait_for_selector(".sheet", state="detached")
    p.wait_for_selector('#bact[aria-checked="true"]')
    assert "resting" in store.running(root)
    p.reload()                                                        # what the editor wrote, not the page's guess
    p.wait_for_selector('#bact[aria-checked="true"]')


@pytest.mark.render
@pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of the interface, its code kept")
def test_deactivate_from_the_list_and_cancel_changes_nothing(site):
    b, url, root = site
    p = b.new_page(viewport={"width": 1280, "height": 900})
    sw = _open_from_the_library(p, url, "ttttt")
    assert sw.get_attribute("aria-checked") == "true" and "ttttt" in store.running(root)
    sw.click()
    p.locator(".sheet h3").wait_for()
    assert p.locator(".sheet h3").inner_text() == "Deactivate"
    p.locator('.sheet [data-sa="0"]').click()                         # Cancel
    p.wait_for_selector(".sheet", state="detached")
    assert "ttttt" in store.running(root) and sw.get_attribute("aria-checked") == "true"
    sw.click()
    p.locator('.sheet [data-sa="1"]').click()
    p.wait_for_selector('#bact[aria-checked="false"]')
    assert "ttttt" not in store.running(root)


@pytest.mark.render
@pytest.mark.parametrize("width", [400, 1280])
@pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of the interface, its code kept")
def test_a_draft_s_switch_opens_its_builder_never_a_sheet_that_can_only_fail(site, width):
    """A draft has no saved version: Activate could only answer « Save first » — a gesture with no way out (review of
    #1118). Its row, no switch on it, opens the strategy's Builder, where Save then Activate are done: no sheet open,
    still Inactive."""
    b, url, root = site
    p = b.new_page(viewport={"width": width, "height": 900})
    sw = _open_from_the_library(p, url, "draft-0")
    assert sw.get_attribute("aria-checked") == "false" and sw.inner_text() == "Inactive"
    assert p.locator("iframe.oisheet").count() == 0 and p.locator(".sheet").count() == 0
    assert "draft-0" not in store.running(root)


# ── The version really in service (independent review, 2026-11-01) ───────────────────────────────────────────────────

def _conditions(version):
    return sum(1 for c in version["selection"]["criteria"] if c.get("enabled") is not False)


def test_an_active_row_describes_the_version_in_service_never_a_newer_saved_one_or_a_draft(tmp_path):
    """« Update » is gone with the labels (Vincent, 2026-11-01): the row of an ACTIVE strategy must then say what runs.
    Its conditions and side are the version in service's — never a newer version saved and not applied, never its
    draft; that newer work is the Builder's « Not live » / « Draft »."""
    from tests.test_strategies_list_sections import _cfg
    scene(tmp_path)
    cfg = _cfg("1-long-breakout-after-consolidation")
    live = store.running(tmp_path)["edited-live"]
    served = store.load(tmp_path, "edited-live", live)
    n = _conditions(served)
    fewer = dict(cfg, selection=dict(cfg["selection"], criteria=[dict(c, enabled=False) if i == len(cfg["selection"]["criteria"]) - 1 else c
                                                                  for i, c in enumerate(cfg["selection"]["criteria"])]))
    store.edit(tmp_path, "edited-live", rules=fewer, now=NOW)
    store.save(tmp_path, "edited-live", now=NOW)                       # a newer version, saved, not applied
    assert store.running(tmp_path)["edited-live"] == live and store.versions(tmp_path, "edited-live")[-1] != live
    sub = re.search(r'<div class="sub">([^<]*)</div>', _rows(pages.catalogue(tmp_path))["edited-live"]).group(1)
    assert sub.startswith(f"{n} condition") and 'aria-checked="true"' in _rows(pages.catalogue(tmp_path))["edited-live"]
    store.edit(tmp_path, "edited-live", rules=dict(fewer, clock="session-openings"), now=NOW)   # and a draft on top
    sub = re.search(r'<div class="sub">([^<]*)</div>', _rows(pages.catalogue(tmp_path))["edited-live"]).group(1)
    assert sub.startswith(f"{n} condition"), (sub, n)
