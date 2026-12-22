"""MARKETS WITHOUT THE TRADE IDEAS COLUMN (Strategies mandate rev. 1, §6, lot D; Vincent 2026-11-14: « le retrait de
Trade Ideas de Markets »): no view the product proposes holds a column of ideas, none is offered or drawn; a column of
ideas a profile kept is set aside on reading, never rewritten nor lost, and every other column keeps its place — the
same `data-col`, the same `?from=<n>` —; a kept link to the column set aside opens a valid column; a phone lands on its
general rule, the first column with rows (§8: « un profil qui gardait une colonne d'idées se relit, ses autres colonnes
à leur place »)."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.app import columns
from tests import markets_table as tb
from tests.test_markets_views import BASES, CAP, FACTS, NO_FILTER
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam, as `tests/test_asset_page.py`
from tests.account_scene import mine

IDEA = {"kind": "ideas", "strategies": "all", "order": "newest"}
A = {"metric": "oi_change", "order": "highest", "window": "24h"}
B = {"metric": "price_change", "order": "lowest", "window": "24h"}
C = {"metric": "funding", "order": "lowest", "window": "%/yr"}


def _saved(at: int) -> list:
    out = [dict(A), dict(B), dict(C)]
    out.insert(at, dict(IDEA))
    return out


def _keep(tmp_path, at: int, where: str, phone: int = 0) -> list:
    saved = _saved(at)
    #: « MY COLUMNS » AND EXPLORE RETIRED (M2): a column of ideas kept in a theme the user changed
    markets = {"views": {"view": where, "custom": {where: {"columns": saved}}}, "views_set_at_ms": 6}
    (mine(tmp_path) / "profile.json").write_text(json.dumps({"markets": dict(
        markets, scope=NO_FILTER, scope_set_at_ms=7, scope_floor=True)}))
    return saved


def _board(cfg) -> str:
    return columns.board(CAP, bases=BASES, extra=FACTS, config=cfg)


def test_no_view_the_product_proposes_holds_a_column_of_ideas_nor_offers_one(tmp_path):
    got = columns.load(tmp_path)
    #: THE OPENING THEME, LEVELS (framing 93-markets-levels)
    assert [columns.title(c) for c in columns.view_columns(got)] == ["Previous day", "Previous week", "Previous month",
                                                                     "Quarter · Year"]
    assert not any(columns.is_ideas(c) for v in columns.PROPOSED.values() for c in v)
    page = _board(dict(got, scope=NO_FILTER))
    assert columns.TRADE_IDEAS not in tb.drawn(page)


@pytest.mark.parametrize("where", ["movers", "flows"])
@pytest.mark.parametrize("at", [0, 1, 3], ids=["first", "middle", "last"])
def test_a_kept_column_of_ideas_is_set_aside_the_others_in_their_place(tmp_path, at, where):
    saved = _keep(tmp_path, at, where)
    before = (mine(tmp_path) / "profile.json").read_bytes()
    cfg = columns.load(tmp_path)
    page = _board(cfg)
    want = [(i, columns.list_name(s)) for i, s in enumerate(saved) if not columns.is_ideas(s)]
    assert [(i, n) for i, n, _c in tb.lists(page) if i >= 0] == want
    #: A ROW NAMES THE LIST IT CAME FROM, by its place among those saved; from « All », none
    came = set(re.findall(r'href="/asset/[^"?]+/(?:\?from=(\d+))?"', tb.drawn(page)))
    assert came == ({""} if where == "movers" else {re.search(r'data-l="(\d)" aria-pressed="true"', page).group(1)})
    #: NOTHING REWRITTEN NOR LOST: the file as it was; the setting the page's script saves from still holds the column
    assert (mine(tmp_path) / "profile.json").read_bytes() == before
    kept = cfg["custom"][where]["columns"]
    assert [columns.is_ideas(c) for c in kept] == [columns.is_ideas(s) for s in saved]
    data = json.loads(page.split('<script id="oidata" type="application/json">')[1].split("</script>")[0])
    assert data["config"] == json.loads(json.dumps(cfg))


@pytest.mark.parametrize("at", [0, 1, 3], ids=["first", "middle", "last"])
def test_a_kept_from_link_opens_the_column_it_named_and_the_ideas_place_a_valid_one(tmp_path, at):
    saved = _keep(tmp_path, at, "movers")
    shown = columns.view_columns(columns.load(tmp_path))
    assert len(shown) == len(saved) and not any(columns.is_ideas(c) for c in shown)
    first = next(s for s in saved if not columns.is_ideas(s))
    for n, s in enumerate(saved):
        assert shown[n] == (first if columns.is_ideas(s) else s), n


@pytest.mark.parametrize("where", ["movers", "flows"])
def test_a_view_of_ideas_alone_opens_no_list(tmp_path, where):
    (mine(tmp_path) / "profile.json").write_text(json.dumps({"markets": {"views": {"view": where, "custom": {
        where: {"columns": [IDEA]}}}, "views_set_at_ms": 5}}))
    cfg = columns.load(tmp_path)
    assert columns.view_columns(cfg) == []
    assert [i for i, _n, _c in tb.lists(_board(dict(cfg, scope=NO_FILTER))) if i >= 0] == []


def test_a_theme_lands_on_a_list_drawn_never_on_the_one_set_aside(tmp_path):
    _keep(tmp_path, 0, "flows", phone=0)
    page = _board(columns.load(tmp_path))
    assert re.search(r'data-l="[123]" aria-pressed="true"', page) and tb.coins(page)
