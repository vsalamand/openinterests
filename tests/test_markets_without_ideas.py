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


def _sections(page: str) -> list:
    """Each column drawn: its `data-col`, its title, the `from` of each of its rows."""
    out = []
    for i, body in re.findall(r'<section class="rd[^"]*" data-col="(\d+)">(.*?)</section>', page, re.S):
        out.append((int(i), re.search(r'<span class="ctn">([^<]+)</span>', body).group(1),
                    set(re.findall(r'\?from=(\d+)', body))))
    return out


def test_no_view_the_product_proposes_holds_a_column_of_ideas_nor_offers_one(tmp_path):
    got = columns.load(tmp_path)
    assert [columns.title(c) for c in columns.view_columns(got)] == ["Gainers", "Losers", "Most traded", "Heavy volume"]
    assert not any(columns.is_ideas(c) for v in columns.PROPOSED.values() for c in v)
    page = _board(dict(got, scope=NO_FILTER))
    assert 'class="rd ideas' not in page and columns.TRADE_IDEAS not in page.split('<script id="oidata"')[0]
    #: THE COLUMN'S MENU NO LONGER OFFERS IT: no « Ideas » family, no « Trade Ideas » chip
    assert '"__all"' not in columns.SCRIPT and "<span>Ideas</span>" not in columns.SCRIPT


@pytest.mark.parametrize("where", ["overview", "flows"])
@pytest.mark.parametrize("at", [0, 1, 3], ids=["first", "middle", "last"])
def test_a_kept_column_of_ideas_is_set_aside_the_others_in_their_place(tmp_path, at, where):
    saved = _keep(tmp_path, at, where)
    before = (mine(tmp_path) / "profile.json").read_bytes()
    cfg = columns.load(tmp_path)
    page = _board(cfg)
    want = [(i, columns.title(s), {str(i)}) for i, s in enumerate(saved) if not columns.is_ideas(s)]
    assert _sections(page) == want
    #: NOTHING REWRITTEN NOR LOST: the file as it was; the setting the page's script saves from still holds the column
    assert (mine(tmp_path) / "profile.json").read_bytes() == before
    kept = cfg["custom"][where]["columns"]
    assert [columns.is_ideas(c) for c in kept] == [columns.is_ideas(s) for s in saved]
    data = json.loads(page.split('<script id="oidata" type="application/json">')[1].split("</script>")[0])
    assert data["config"] == json.loads(json.dumps(cfg))
    #: ON A PHONE, THE CHIPS ARE THE COLUMNS DRAWN (M2)
    chips = page.split('<div class="csw" id="oichips">')[1].split("</div>")[0]
    assert re.findall(r'data-ct="(\d)"', chips) == [str(i) for i, s in enumerate(saved) if not columns.is_ideas(s)]


@pytest.mark.parametrize("at", [0, 1, 3], ids=["first", "middle", "last"])
def test_a_kept_from_link_opens_the_column_it_named_and_the_ideas_place_a_valid_one(tmp_path, at):
    saved = _keep(tmp_path, at, "overview")
    shown = columns.view_columns(columns.load(tmp_path))
    assert len(shown) == len(saved) and not any(columns.is_ideas(c) for c in shown)
    first = next(s for s in saved if not columns.is_ideas(s))
    for n, s in enumerate(saved):
        assert shown[n] == (first if columns.is_ideas(s) else s), n


def test_a_view_of_ideas_alone_opens_no_column(tmp_path):
    (mine(tmp_path) / "profile.json").write_text(json.dumps({"markets": {"views": {"view": "overview", "custom": {
        "overview": {"columns": [IDEA]}}}, "views_set_at_ms": 5}}))
    cfg = columns.load(tmp_path)
    assert columns.view_columns(cfg) == [] and _sections(_board(dict(cfg, scope=NO_FILTER))) == []


def test_a_phone_lands_on_the_first_column_with_rows_never_on_the_one_set_aside(tmp_path):
    _keep(tmp_path, 0, "overview", phone=0)
    page = _board(columns.load(tmp_path))
    #: THE FULLEST OF THE COLUMNS DRAWN (M2's landing), never the one set aside
    assert '<section class="rd ph" data-col="0"' not in page and 'data-col="0"' not in page.split('id="oichips"')[1]
    assert re.search(r'<section class="rd ph" data-col="[123]">', page)


def test_an_asset_opened_from_a_kept_link_shows_the_column_it_named(tmp_path, sdk_types):
    from tests.test_asset_page import scene
    s = scene(tmp_path)
    saved = _saved(0)
    (mine(s.root) / "profile.json").write_text(json.dumps({"markets": {
        "views": {"view": "overview", "custom": {"overview": {"columns": saved}}}, "views_set_at_ms": 5,
        "scope": NO_FILTER, "scope_set_at_ms": 7, "scope_floor": True}}))

    def left(origin):                       # the pane's column and the index its rows link with, ready with the page
        s.desk.asset_pane("avax", origin)
        return s.desk.asset_page("avax", origin).split('<aside class="lp">')[1].split("</aside>")[0]
    for origin, n, name in ((None, 0, A), ("0", 0, A), ("2", 2, B), ("3", 3, C)):
        got = re.sub(r"(?s)<script.*?</script>", "", left(origin))
        assert f'<span class="ctn">{columns.title(name)}</span>' in got and columns.TRADE_IDEAS not in got, origin
        assert re.findall(r'<section class="rd[^"]*" data-col="(\d+)">', got) == [str(n)], origin

