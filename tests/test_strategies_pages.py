"""THE STRATEGIES PAGES (mandate §1.1, §1.2, §1.6; mock-ups screens 1, 2 and 13): the
catalogue, a version read in the editor's words, the versions and their differences —
read-only, from the store or, before it is written, from the code."""
from __future__ import annotations

import json

from openinterests.research.strategies import document as doc
from openinterests.research.strategies import momentum, pages, store

NOW = "2026-10-08T09:00:00.000Z"


def test_one_page_per_strategy_its_builder_and_the_list_without_versions(tmp_path):
    """Vincent, 2026-10-09: no versions on screen, no read page — the list opens each builder."""
    files = pages.render(tmp_path)
    assert not (tmp_path / "strategies").exists()                     # read-only
    assert set(files) == {"strategies/index.html", "strategies/edit/index.html", "strategies/preview/index.html",
                          "strategies/momentum-breakout-swing/edit/index.html"}
    cat = files["strategies/index.html"]
    assert 'href="strategies/momentum-breakout-swing/edit/"' in cat and "9 conditions · Long" in cat
    assert '<span class="pill on">In service</span>' in cat and "v6" not in cat and "/v6/" not in cat


def test_a_draft_shows_on_its_strategy_s_row(tmp_path):
    store.seed(tmp_path)
    rules = doc.rules(store.load(tmp_path, momentum.ID, 6))
    rules["selection"]["criteria"][1]["enabled"] = False
    store.edit(tmp_path, momentum.ID, rules=rules, now=NOW)
    cat = pages.render(tmp_path)["strategies/index.html"]
    assert cat.count('href="strategies/momentum-breakout-swing/edit/"') == 1 and "8 conditions · Long" in cat
    assert '<span class="pill on">In service</span> <span class="pill draft">Draft</span>' in cat


def test_no_sentence_on_the_list(tmp_path):
    cat = pages.render(tmp_path)["strategies/index.html"]
    assert "+ New strategy" in cat and "aims at a trade plan" not in cat and "runs only after a separate decision" not in cat


def test_every_link_of_the_list_leads_to_a_rendered_page(tmp_path):
    """Found in production (2026-10-08): a strategy created and never saved was listed
    with a link to its builder, and the builder was not rendered — a 404."""
    import re

    from openinterests.research.strategies import editor as ed
    store.seed(tmp_path)
    ed.Editor(tmp_path).create("ttttt", "ttttt")
    files = pages.render(tmp_path)
    links = set(re.findall(r'href="(strategies/[^"?#]+)"', files["strategies/index.html"]))
    assert "strategies/ttttt/edit/" in links
    for link in links:
        assert link.rstrip("/") + "/index.html" in files or link + "index.html" in files, link
    assert '<h1 id="bname">ttttt</h1>' in files["strategies/ttttt/edit/index.html"]


