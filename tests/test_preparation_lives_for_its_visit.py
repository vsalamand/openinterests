"""A PREPARATION LIVES FOR ITS VISIT, WHATEVER FORM IT HAS TAKEN (Vincent, 2026-11-09, SOL: « il y a encore ce souci
comme sur Hype. Le correctif ne doit jamais être tactique, il doit englober l'ensemble du produit »). A Market buy was
shown with a stop at $91.618 over the price $86.313: a manual trade written at « Review order » on 2026-11-03, never
confirmed, kept six days — the visit's reset (2026-11-08, « à chaque fois que je change de page, il faut reset »)
dropped the draft only, never the trade written from it. Before Confirm, the trade is the preparation (mandate §1.4:
« Préparation : Cancel ; Confirm »): a new visit cancels it as Cancel does. Confirmed, it is an order — never touched;
a page served before it was written never cancels it; one a tool wrote (no page) is kept, as a tool's draft is."""
from __future__ import annotations

import json

from openinterests.research import manual, recommendations as recs
from tests.test_asset_page import _confirmed, scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _reviewed(s, page=True):
    """A Market buy prepared on the page, then « Review order »: the trade written, its quote shown — not confirmed."""
    s.desk.prepare("AVAX", {"direction": "long", "kind": "market", "stop": "10", "target": "12",
                            **({"page": True} if page else {})})
    got = s.desk.approve_asset("AVAX")
    st = got["state"]
    assert st["panel"] == "confirming", (got.get("say"), st.get("why"))
    return st["plan_id"]


def test_a_new_visit_cancels_the_trade_reviewed_and_never_confirmed(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan = _reviewed(s)
    got = s.desk.leave("AVAX", base=manual.revision(s.root, "AVAX"))
    assert got["ok"], got
    assert manual.live(s.root, "AVAX", s.desk.service._approval_dir) is None and recs.revoked(s.root, plan)
    assert s.desk.asset("AVAX")["panel"] == "prepare" and manual.draft(s.root, "AVAX") is None


def test_a_trade_reviewed_before_revisions_existed_is_cancelled_at_the_next_visit(tmp_path, sdk_types):
    """The SOL case itself: written on 2026-11-03, before the page's mark — reset as a draft older than revisions."""
    s = scene(tmp_path)
    plan = _reviewed(s)
    path = manual.folder(s.root) / f"{plan}.json"
    m = json.loads(path.read_text())
    m.pop("page", None)
    path.write_text(json.dumps(m))
    assert s.desk.leave("AVAX", base=manual.revision(s.root, "AVAX"))["ok"]
    assert recs.revoked(s.root, plan)


def test_a_page_served_before_the_trade_was_written_never_cancels_it(tmp_path, sdk_types):
    s = scene(tmp_path)
    old = manual.revision(s.root, "AVAX")
    plan = _reviewed(s)
    assert not s.desk.leave("AVAX", base=old)["ok"]
    assert not recs.revoked(s.root, plan)


def test_a_confirmed_trade_and_a_tool_s_trade_are_never_cancelled_by_a_visit(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan = _confirmed(s)
    assert not s.desk.leave("AVAX", base=manual.revision(s.root, "AVAX"))["ok"]
    assert not recs.revoked(s.root, plan)
    t = scene(tmp_path / "tool")
    tool = _reviewed(t, page=False)
    assert not t.desk.leave("AVAX", base=manual.revision(t.root, "AVAX"))["ok"]
    assert not recs.revoked(t.root, tool)


def test_the_trade_reviewed_carries_its_visit_s_reset_on_its_panel(tmp_path, sdk_types):
    s = scene(tmp_path)
    _reviewed(s)
    page = s.desk.asset_page("avax")
    tag = page.split('id="oiprep"')[0].rsplit("<div", 1)[1] + page.split('id="oiprep"')[1].split(">", 1)[0]
    assert f'data-rev="{manual.revision(s.root, "AVAX")}"' in tag and 'data-reset="1"' in tag, tag


def test_on_the_page_a_trade_reviewed_survives_a_reload_and_not_a_new_visit(tmp_path, sdk_types, browser):
    """The journey: « Review order », a reload keeps it (the same visit); another asset, then back: a fresh preparation,
    the trade withdrawn — never a stop kept from a visit past under the price now."""
    from tests.test_asset_page import Served
    from tests.test_asset_visit_reset import _opened
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _opened(browser, srv)
    plan = _reviewed(s)
    p.reload()
    p.wait_for_selector("#oiprep.conf")
    p.wait_for_timeout(500)
    assert manual.live(s.root, "AVAX", s.desk.service._approval_dir) is not None      # a reload keeps it
    _opened(browser, srv, srv.url("btc"), p)
    _opened(browser, srv, srv.url(), p)
    p.wait_for_selector("#oiprep:not(.conf)", timeout=8000)
    assert recs.revoked(s.root, plan) and manual.live(s.root, "AVAX", s.desk.service._approval_dir) is None
    srv.server.shutdown()


from tests.test_asset_page import browser  # noqa: E402,F401 — the fixture


def test_a_trade_reviewed_whose_press_was_lost_is_withdrawn_from_every_surface(tmp_path, sdk_types):
    """The SOL case as it stood: after a restart the press is forgotten — « Review order » again (to decide), its
    proposal never decided. Withdrawn by the visit, it is gone from the trade pages too, not only from its asset's."""
    from openinterests.research.momentum_breakout import pages
    s = scene(tmp_path)
    plan = _reviewed(s)
    s.desk.service.repondeur._premiers.clear()                                     # a restart forgets the press
    assert s.desk.state(plan)["panel"] == "to_decide"
    assert s.desk.leave("AVAX", base=manual.revision(s.root, "AVAX"))["ok"]
    now = int(s.tn.sc.t * 1000)
    assert not [f for f in pages.rec_fiches(s.root, s.desk.service._approval_dir, now) if f.get("id") == plan
                or (f.get("instrument") == "AVAX")]
    #: and the asset prepared again goes to « Review order » as any fresh preparation does
    s.tn.sc.t += 1
    again = _reviewed(s)
    assert again != plan and s.desk.state(again)["panel"] == "confirming"
