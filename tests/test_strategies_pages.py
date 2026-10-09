"""THE STRATEGIES PAGES (mandate §1.1, §1.2, §1.6; mock-ups screens 1, 2 and 13): the
catalogue, a version read in the editor's words, the versions and their differences —
read-only, from the store or, before it is written, from the code."""
from __future__ import annotations

import json

from openinterests.research.strategies import document as doc
from openinterests.research.strategies import momentum, pages, store

NOW = "2026-10-08T09:00:00.000Z"


def test_before_the_store_is_written_momentum_s_versions_come_from_the_code_and_nothing_is_written(tmp_path):
    files = pages.render(tmp_path)
    assert not (tmp_path / "strategies").exists()                     # read-only
    assert set(files) == {"strategies/index.html", "strategies/momentum-breakout-swing/versions/index.html",
                          "strategies/momentum-breakout-swing/edit/index.html", "strategies/edit/index.html",
                          "strategies/preview/index.html",
                          *(f"strategies/momentum-breakout-swing/v{n}/index.html" for n in (1, 2, 3, 4, 6))}
    cat = files["strategies/index.html"]
    assert "Momentum Breakout Swing" in cat and "v6 · running · 9 criteria · Plan · 4h structure long" in cat
    assert pages.NOTE in cat and 'href="strategies/momentum-breakout-swing/v6/"' in cat


def test_a_version_reads_in_the_editor_s_words(tmp_path):
    (tmp_path / "capital.json").write_text(json.dumps({"reference_usd": "500", "set_at": NOW}))
    fiches = [{"scan_at": "2026-10-07T12:00:09.212Z"}, {"scan_at": "2026-10-06T04:00:00.000Z"}]
    page = pages.render(tmp_path, fiches=fiches)["strategies/momentum-breakout-swing/v4/index.html"]
    assert "v4 since 7 Oct · 1 plan issued · detection after each 4h close" in page
    v6 = pages.render(tmp_path, fiches=fiches)["strategies/momentum-breakout-swing/v6/index.html"]
    assert "v6 · running" in v6 and "no limit on plans per detection" in v6
    assert "<dt>Markets</dt><dd>Every Hyperliquid market over $5M</dd>" in v6 and "9 conditions, all passing" in v6
    assert "<dt>Trade</dt>" not in v6 and "Result · " in v6                      # the Trade said once
    assert "read at detection" not in v6 and "Selection · 4h and at the detection" in v6
    assert "1 % of the reference capital ($500) at the worst allowed entry price" in v6 and "6 plans per detection (until 2026-10-08)" in page
    for label, rule in (("Trend", "close above EMA 50"), ("RSI 14", "55 to 75"), ("Pullback in an uptrend (A–B–C)", "A‑B‑C confirmed"),
                        ("24h volume", "over $5M · every Hyperliquid market"), ("Funding", "under 0.01 %/h")):
        assert f"<b>{label}</b>" in page and rule in page
    assert "Result · Plan · 4h structure long" in page and "at least 2 % above B" in page
    assert '<a href="strategies/preview/?id=momentum-breakout-swing&amp;v=4">Preview</a>' in page
    assert "Base reference amount $500 · 1 % per plan" in page and "v3 · kept" in \
        pages.render(tmp_path)["strategies/momentum-breakout-swing/v3/index.html"]


def test_the_versions_page_links_the_same_instant_under_two_versions(tmp_path):
    page = pages.render(tmp_path)["strategies/momentum-breakout-swing/versions/index.html"]
    for a in (1, 2, 3):
        assert (f'href="strategies/preview/?id=momentum-breakout-swing&amp;v={a + 1}&amp;base={a}"' in page
                and f"The same instant under v{a} and v{a + 1}" in page)


def test_the_versions_page_lists_them_newest_first_with_each_difference(tmp_path):
    store.seed(tmp_path)
    rules = doc.rules(store.load(tmp_path, momentum.ID, 4))
    rules["selection"]["criteria"][1]["values"] = ["50", "75"]
    store.edit(tmp_path, momentum.ID, rules=rules, now=NOW)
    store.save(tmp_path, momentum.ID, now=NOW)
    page = pages.render(tmp_path)["strategies/momentum-breakout-swing/versions/index.html"]
    assert page.index(">v7<") < page.index(">v6<") < page.index(">v4<") < page.index(">v1<")
    assert ">saved<" in page and ">running<" in page and ">kept<" in page
    v45 = page[page.index("v6 → v7"):page.index("v4 → v6")]
    assert "RSI 14" in v45 and "50 to 75" in v45 and "was 55 to 75" in v45 and "chg changed" in v45
    v34 = page[page.index("v3 → v4"):]
    assert "Result" in v34 and "chg changed" in v34


def test_a_draft_shows_in_the_catalogue(tmp_path):
    store.seed(tmp_path)
    store.edit(tmp_path, momentum.ID, rules=doc.rules(store.load(tmp_path, momentum.ID, 4)), now=NOW)
    cat = pages.render(tmp_path)["strategies/index.html"]
    assert "Draft · from v6" in cat and ">Draft<" in cat


def test_one_plan_is_singular_on_the_versions_list(tmp_path):
    page = pages.render(tmp_path, fiches=[{"scan_at": "2026-10-07T12:00:09.212Z"}])[
        "strategies/momentum-breakout-swing/versions/index.html"]
    assert "from v3 · 1 plan</div>" in page and "· 0 plans</div>" in page


def test_the_list_shows_drafts_activation_and_the_last_preview(tmp_path):
    from openinterests.research.strategies import editor as ed
    from tests.test_strategies_attach import run
    store.seed(tmp_path)
    e = ed.Editor(tmp_path)
    e.create("rsi-watch", "RSI watch")
    run(tmp_path, version=6)
    page = pages.render(tmp_path)["strategies/index.html"]
    assert "RSI watch</div><div class=\"sub\">Draft · new · not activated · 0 criteria" in page
    assert 'href="strategies/rsi-watch/edit/"' in page
    assert "v6 · running" in page and "last preview" in page and "· outdated" not in page
    e.edit(momentum.ID, {"op": "set", "index": 1, "values": ["50", "75"]})
    page = pages.render(tmp_path)["strategies/index.html"]
    assert "· outdated" in page and "Draft · from v6</div>" in page and "unsaved changes" in page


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


def test_the_new_strategy_line_says_it_aims_at_a_plan(tmp_path):
    """Builder v3 §8.7 (Vincent, 2026-10-08): a new strategy is no Watch any more."""
    store.seed(tmp_path)
    listing = pages.render(tmp_path)["strategies/index.html"]
    assert "a draft that aims at a trade plan — plans in preview only" in listing and "a Watch until" not in listing
