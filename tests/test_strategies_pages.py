"""THE STRATEGIES PAGES (mandate §1.1, §1.2, §1.6; mock-ups screens 1, 2 and 13): the
catalogue, a version read in the editor's words, the versions and their differences —
read-only, from the store or, before it is written, from the code."""
from __future__ import annotations

import json

from openinterests.research.strategies import document as doc
from openinterests.research.strategies import momentum, store
from openinterests.app import strategy_pages as pages
from tests.momentum_register import in_service

NOW = "2026-10-08T09:00:00.000Z"


def test_one_page_per_strategy_its_builder_and_the_list_without_versions(tmp_path):
    """Vincent, 2026-10-09: no versions on screen, no read page — the list opens each builder. Momentum listed from
    the store, active from the register (timeframe mandate §5, lot 6)."""
    store.seed(tmp_path)
    in_service(tmp_path)
    kept = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    files = pages.render(tmp_path)
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == kept   # read-only
    #: and Profile › Notifications, rendered with them (Notifications framing, rev 2.1): it names the strategies in service
    #: AND THE FOUR PARTS' NEW STRATEGY (Trade Ideas mandate §6.4)
    assert set(files) == {"portfolio/playbook/index.html", "watchlist/index.html", "watchlist/library/index.html",
                          "watchlist/edit/index.html", "watchlist/preview/index.html",
                          "watchlist/momentum-breakout-swing/edit/index.html", "profile/notifications/index.html",
                          "watchlist/new/index.html", "watchlist/library/index.html"}
    #: THE PLAYBOOK OF THE FOUR PARTS lists Momentum Inactive, greyed (Trade Ideas mandate §6.1)
    assert 'data-sid="momentum-breakout-swing"' in files["watchlist/library/index.html"]
    cat = pages.catalogue(tmp_path)                    # the former list (replaced, removed after UX-I2)
    assert 'href="watchlist/momentum-breakout-swing/edit/"' in cat and "9 conditions · Long" in cat
    #: ITS VERSION ON ITS ROW (Portfolio mandate rev. 3 §1.8, the v9's « · v6 »)
    assert 'role="switch" tabindex="0" aria-checked="true"' in cat and "9 conditions · Long · v6" in cat and "/v6/" not in cat


def test_a_draft_of_an_active_strategy_never_replaces_what_runs_on_its_row(tmp_path):
    """Its row once showed the draft's conditions WITH « Draft » beside « Active »; the label gone (lot A), the row
    says what runs — the version in service (independent review, 2026-11-01); the draft is the Builder's."""
    store.seed(tmp_path)
    in_service(tmp_path)
    rules = doc.rules(store.load(tmp_path, momentum.ID, 6))
    rules["selection"]["criteria"][1]["enabled"] = False
    store.edit(tmp_path, momentum.ID, rules=rules, now=NOW)
    cat = pages.catalogue(tmp_path)  # the former list (Trade Ideas §6: replaced, removed after UX-I2)
    assert cat.count('href="watchlist/momentum-breakout-swing/edit/"') == 1 and "9 conditions · Long" in cat
    assert "8 conditions" not in cat
    #: NO « DRAFT » LABEL ON THE LIST (Builder lot A; Vincent, 2026-11-01): the row keeps its switch, the Builder says it
    assert 'aria-checked="true"' in cat and "Draft</span>" not in cat


def test_no_sentence_on_the_list(tmp_path):
    cat = pages.catalogue(tmp_path)  # the former list (Trade Ideas §6: replaced, removed after UX-I2)
    assert "+ New strategy" in cat and "aims at a trade plan" not in cat and "runs only after a separate decision" not in cat


def test_every_link_of_the_list_leads_to_a_rendered_page(tmp_path):
    """Found in production (2026-10-08): a strategy created and never saved was listed
    with a link to its builder, and the builder was not rendered — a 404."""
    import re

    from openinterests.research.strategies import editor as ed
    store.seed(tmp_path)
    ed.Editor(tmp_path).create("ttttt", "ttttt")
    files = pages.render(tmp_path)
    #: NEVER SAVED, ITS OWNER'S ALONE (plan A3, lot 2): not in the library everybody reads; its row given to its owner by
    #: the editor, put in place by the page
    assert "watchlist/ttttt/" not in files["watchlist/library/index.html"]
    rows = ed.Editor(tmp_path).catalogue()["rows"]["library"]
    links = set(re.findall(r'href="(watchlist/[^"?#]+)"', files["watchlist/library/index.html"] + rows))
    assert "watchlist/ttttt/edit/" in links
    for link in links:
        assert link.rstrip("/") + "/index.html" in files or link + "index.html" in files, link
    assert '<h1 id="bname">ttttt</h1>' in files["watchlist/ttttt/edit/index.html"]




def test_an_empty_store_renders_no_strategy_from_the_code(tmp_path):
    """Timeframe mandate §5, lot 6: no fallback on Momentum — an empty store lists none and writes no Builder of the
    code's versions; Momentum's page is its store's, as any strategy's."""
    from openinterests.research.strategies import momentum
    from openinterests.app import strategy_pages as sp
    files = sp.render(tmp_path)
    assert not [p for p in files if p.startswith(f"watchlist/{momentum.ID}/")]
    assert momentum.ID not in files["watchlist/library/index.html"]
