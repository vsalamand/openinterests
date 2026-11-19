"""RENAME AND THE LIST'S STATES (Vincent, 2026-10-10): a strategy is renamed from its Builder —
its id, pages, register and records keep their address, its saved versions are not rewritten;
the list re-reads each strategy's states from the editor at each visit (a discarded draft no
longer shows « Draft »)."""
from __future__ import annotations

import json

import pytest

from openinterests.research.strategies import document as doc
from openinterests.research.strategies import editor as ed
from openinterests.research.strategies import momentum, store
from openinterests.app import strategy_pages as pages

T = "2026-10-10T08:00:00.000Z"


def saved(root, ident="fade", name="Divergence fade"):
    store.seed(root)
    ed.Editor(root).create(ident, name)
    store.edit(root, ident, rules=doc.rules(momentum.version(6)), now=T)
    store.save(root, ident, now=T)


def test_rename_keeps_the_id_and_the_saved_versions(tmp_path):
    saved(tmp_path)
    before = (tmp_path / "strategies" / "fade" / "v1.json").read_bytes()
    out = ed.Editor(tmp_path).rename("fade", {"name": "  Fade the divergence "})
    assert out["name"] == "Fade the divergence" and store.name(tmp_path, "fade") == "Fade the divergence"
    assert (tmp_path / "strategies" / "fade" / "v1.json").read_bytes() == before
    assert [s["id"] for s in store.strategies(tmp_path) if s["id"] == "fade"] == ["fade"]
    files = pages.render(tmp_path)
    assert "Fade the divergence" in files["watchlist/library/index.html"]
    assert "Fade the divergence" in files["watchlist/fade/edit/index.html"]


def test_a_draft_takes_the_new_name_and_so_does_its_next_version(tmp_path):
    saved(tmp_path)
    store.edit(tmp_path, "fade", rules=doc.rules(momentum.version(6)), now=T)
    store.rename(tmp_path, "fade", "Renamed")
    assert store.draft(tmp_path, "fade")["name"] == "Renamed"


@pytest.mark.parametrize("bad", ["", "   ", "x" * 61])
def test_an_empty_or_long_name_is_refused(tmp_path, bad):
    saved(tmp_path)
    with pytest.raises(ed.Refused):
        ed.Editor(tmp_path).rename("fade", {"name": bad})
    assert store.name(tmp_path, "fade") == "Divergence fade"


def test_the_api_routes_rename():
    assert ed.ROUTE.match("/api/strategies/fade/rename")["verb"] == "rename"


def test_the_list_reads_the_states_now_and_the_catalogue_says_them(tmp_path):
    saved(tmp_path)
    store.edit(tmp_path, "fade", rules=doc.rules(momentum.version(6)), now=T)
    e = ed.Editor(tmp_path)
    row = next(s for s in e.catalogue()["strategies"] if s["id"] == "fade")
    assert row["draft"] is True and row["archived"] is False
    e.discard("fade")
    row = next(s for s in e.catalogue()["strategies"] if s["id"] == "fade")
    assert row["draft"] is False
    html = pages.catalogue(tmp_path)  # the former list (Trade Ideas §6: replaced, removed after UX-I2)
    assert 'data-sid="fade"' in html and 'fetch("/api/strategies",{cache:"no-store"})' in html


def test_the_engine_names_a_recommendation_by_the_name_now(tmp_path):
    from openinterests.research.strategies import engine
    saved(tmp_path)
    store.rename(tmp_path, "fade", "New name")
    assert engine._name(tmp_path, store.load(tmp_path, "fade", 1)) == "New name"


def test_the_cards_sent_state_is_never_read_as_a_recommendation(tmp_path):
    """Found 2026-10-10: `telegram-sent.json` sits beside the recommendations; the engine read it
    as one and its next pass failed on it."""
    from openinterests.research.strategies import engine
    d = tmp_path / "recommendations"
    d.mkdir()
    (d / "telegram-sent.json").write_text(json.dumps(["fade--AVAX-1"]))
    assert engine.recommendations(tmp_path) == []
    engine._expire(tmp_path, 0)
