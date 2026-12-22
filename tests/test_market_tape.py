"""THE MARKET BANNER ON EVERY PAGE (framing 93-markets-levels, lot 4; Vincent, 2026-12-14: « je veux bien que tu remettes
le bandeau […] pour qu'il soit affiché partout, y compris sur la Home », « il faut qu'il soit défilant », « sur les
sources du bandeau, oui, on peut faire en deux fois »): Hyperliquid's markets first — the references traded there, then
the top 10 by open interest."""
from __future__ import annotations

import json

from openinterests.app import ui
from tests import home_scene as S


def _rows():
    cap, bases, facts = S.real()
    return ui.tape_rows(cap, bases=bases, extra=facts, now_ms=cap["t_ms"] + 60_000)


def test_the_references_then_the_top_10_by_open_interest_one_venue_each():
    refs, top = _rows()["groups"]
    #: « S&P 500, Nasdaq. Gold aussi » and the dollar's two, under the product's names, in the mock-ups' order
    assert [r["c"] for r in refs] == ["xyz:EUR", "xyz:JPY", "xyz:SP500", "xyz:XYZ100", "xyz:GOLD"]
    assert [r["n"] for r in top] == ["BTC", "HYPE", "ETH", "ANT", "ZEC", "NVDA", "SOL", "SKHX", "GOOGL", "MU"]
    #: one venue per underlying, a reference's never twice
    tickers = [r["c"].rpartition(":")[2] for r in refs + top]
    assert len(tickers) == len(set(tickers))


def test_a_rate_is_no_dollar_and_the_change_says_its_sign_and_tone():
    refs, top = _rows()["groups"]
    eur = refs[0]
    assert eur["p"] == "1.0874" and eur["fx"] and not top[0]["fx"]
    assert top[0]["p"] == "$58,876" and top[0]["d"] == "−1.97%" and top[0]["t"] == "neg"
    assert top[0]["h"] == ui.asset_href("BTC")


def test_a_capture_too_old_shows_no_banner_never_old_prices_as_current():
    """Review of 2c3a3314: a stale capture's prices are not shown as current — no market, the place kept."""
    cap, bases, facts = S.real()
    got = ui.tape_rows(cap, bases=bases, extra=facts, now_ms=cap["t_ms"] + 3 * 3_600_000)
    assert got["groups"] == [[], []]


def test_every_page_holds_its_place_and_markets_writes_its_file():
    page = ui.shell("Portfolio", "Portfolio", "<p>x</p>", network="mainnet")
    assert page.index('<div class="top">') < page.index('id="oitape"') < page.index('<div class="page')
    assert 'id="oitape"' in S.page("several")
    cap, bases, facts = S.real()
    files = ui.pages([], capture=cap, now_ms=cap["t_ms"] + 60_000, bases=bases, extra=facts)
    #: IN THE MINUTE'S MARKET FILE EVERY PAGE MAY READ (search.json), no address of its own
    assert json.loads(files[ui.SEARCH_FILE])["tape"]["groups"][0][0]["c"] == "xyz:EUR"
    assert "tape.json" not in files and "tape.json" not in files[ui.SCRIPT_FILE]
    assert ".tape .tl" in files[ui.STYLE_FILE]
