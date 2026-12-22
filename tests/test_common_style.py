"""THE COMMON STYLE SHEET'S PAGES DO NOT STYLE ONE ANOTHER (review of 19065e315): `oi.css` goes to every page with the rules
of Markets, the asset page, the ideas and the trades' insights; a short class of one (`.mk`, `.rng`) moved the journal's
market cell and the asset page's 24h range. Judged by the browser on the markup, as the server writes it, of the Home (not
its watchlist, the account's part), the journal, Risk, Set my risk and an asset page; Markets' own page is not judged."""
from __future__ import annotations

import pytest

from openinterests.app import asset_page, columns, idea_card, idea_list, markets_filters, portfolio_page as pf, signal_card, ui, your_trades
from tests import home_scene, test_portfolio_risk_pages as risk, test_trade_journal_page as journal
from tests.test_asset_page import browser, scene  # noqa: F401
from tests.test_wiring_frontier import sdk_types  # noqa: F401

#: EACH PAGE'S RULES IN THE COMMON SHEET
MARKETS = {"markets": columns.CSS + columns.POP_CSS + markets_filters.CSS}
ASSET = {"asset": asset_page.CSS, "ideas": idea_card.CSS + idea_list.CSS + signal_card.CSS, "insights": your_trades.CSS}
#: WHAT PAGES SHARE BY INTENT: a wide page, a market's letter, the tabs (`portfolio_page.tabs`), the one drawing of a range (`columns.range_drawing`, `gauge`)
SHARED = (".page.wide", ".wrap:has(.page.wide)", ".logo.lt", ".btabs", ".oigauge")

MATCHED = """(sheets) => { const out = [], state = /::?(before|after|hover|focus-visible|focus-within|active|focus)/g;
  for (const [name, css] of Object.entries(sheets)) { const s = new CSSStyleSheet(); s.replaceSync(css);
    const walk = rs => { for (const r of rs) { if (r.selectorText) { if (r.selectorText.includes('.') &&
      document.querySelector(r.selectorText.replace(state, ''))) out.push(name + ' ' + r.selectorText); } else if (r.cssRules) walk(r.cssRules); } };
    walk(s.cssRules); } return out; }"""


@pytest.mark.render
def test_no_page_is_styled_by_another_page_s_rules(browser, tmp_path, sdk_types):
    risk._set(tmp_path)
    looks = {"home": (home_scene.page("several"), {**MARKETS, **ASSET}), "journal": (journal.page(), {**MARKETS, **ASSET}),
             "asset": (scene(tmp_path / "asset").desk.asset_page("avax"), MARKETS)}
    for name, html in risk._render(tmp_path).items():
        looks[name] = (html, {**MARKETS, **ASSET})
    p = browser.new_page()
    p.route("**/*", lambda r: r.abort())
    for name, (html, sheets) in looks.items():
        p.set_content(html, wait_until="commit")
        got = [r for r in p.evaluate(MATCHED, sheets) if not r.split(" ", 1)[1].startswith(SHARED)]
        assert got == [], (name, got)
    p.close()


@pytest.mark.render
@pytest.mark.parametrize("width", (1280, 400))
def test_the_journal_s_market_stands_on_its_row(browser, width):
    p = journal.opened(browser, journal.page(), width=width)
    off = p.evaluate("""() => [...document.querySelectorAll('.jnr')].map(r => { const b = e => r.querySelector(e).getBoundingClientRect(),
        m = b('.jnk'), n = b('.net'); return [Math.abs(m.top + m.height / 2 - n.top - n.height / 2) < 3, Math.round(m.left)]; })""")
    assert all(x[0] for x in off) and len({x[1] for x in off}) == 1, off
    p.close()


@pytest.mark.render
@pytest.mark.parametrize("width", (1728, 1280, 400))
def test_the_tabs_never_move_between_portfolio_s_pages(browser, tmp_path, sdk_types, width):
    """Portfolio, Risk and the Trade journal: the same tabs, at the same place, with the same line under the page's own."""
    risk._set(tmp_path)
    pages = {"Trade journal": journal.page(), "Portfolio": ui.shell("Portfolio", "Portfolio", pf.frame("Portfolio", "<p>x</p>")),
             "Risk": next(h for h in risk._render(tmp_path).values() if 'class="pfo pfr"' in h)}
    got = {}
    for name, html in pages.items():
        p = journal.opened(browser, html, width=width)
        got[name] = p.evaluate("""() => { const n = document.querySelector('.pnav'), top = document.querySelector('.page').getBoundingClientRect().top,
            box = e => { const b = e.getBoundingClientRect(); return [b.left, b.top - top, b.width, b.height].map(x => Math.round(x * 10) / 10); },
            on = getComputedStyle(n.querySelector('a.on'), '::after');
            return {bar: box(n), tabs: [...n.querySelectorAll('a')].map(a => [...box(a), getComputedStyle(a).font, getComputedStyle(a).borderBottomWidth]),
                    line: [on.height, on.backgroundColor], wide: document.documentElement.scrollWidth <= innerWidth}; }""")
        p.close()
    assert got["Portfolio"] == got["Trade journal"] == got["Risk"], got
    assert got["Portfolio"]["wide"] and got["Portfolio"]["line"][0] == "2px"


@pytest.mark.render
@pytest.mark.parametrize("width", (1280, 400))
def test_a_rule_that_starts_at_a_root_itself_reaches_it(browser, width):
    """Markets' menu is its own root (`class="cpop mpop"`): Min, Max and the name typed are its field, not the browser's."""
    p = browser.new_page(viewport={"width": width, "height": 800})
    p.set_content(f"<style>{ui.CSS}{MARKETS['markets']}</style>" + "".join(
        f'<div class="cpop mpop"><div class="mmm{x}"><label><span>Min</span><input></label></div></div>' for x in ("", " one nm")))
    got = p.eval_on_selector_all("input", "l => l.map(e => { const s = getComputedStyle(e); return [s.borderTopWidth, s.textAlign]; })")
    assert got == [["0px", "right"], ["0px", "left"]]
    p.close()
