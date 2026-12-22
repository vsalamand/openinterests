"""Portfolio's render figures for a test (plan A2, lot L1): they are the render's own, in a context variable, no longer
module globals a test can assign. `given(monkeypatch, VALUE=…, SPOT=…)` makes Portfolio rendered in the test read
them over the current ones; monkeypatch puts everything back after the test."""
from __future__ import annotations

import re
from contextvars import ContextVar
from html import unescape

from openinterests.app import portfolio_page


def given(monkeypatch, **values):
    unknown = set(values) - set(portfolio_page._EMPTY)
    assert not unknown, f"unknown Portfolio figures {sorted(unknown)}"
    monkeypatch.setattr(portfolio_page, "_SCOPE",
                        ContextVar("oi_portfolio_scope_test", default={**portfolio_page._SCOPE.get(), **values}))


def said(html: str) -> str:
    """What a piece of HTML says, its parts a space apart; a figure loading, « ... »."""
    html = re.sub(r"<button[^>]*class=\"oii\".*?</button>", "", re.sub(r"<(\w+)[^>]*oi-sk[^>]*>", r"<\1>...", html))
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def positions(html: str) -> dict:
    """PORTFOLIO'S POSITIONS, `{market: {cell: what it says}}` (`account_bar.pf_row`): each cell by its head, its line of a
    phone under « row », its attributes under « attrs »."""
    out = {}
    for part in html.split('<div class="apr pfrow"')[1:]:
        coin = re.search(r'data-coin="([^"]+)"', part).group(1)
        body = part.split('<a class="pfb op"')[0]
        cells = {unescape(k): said(x) for k, x in re.findall(
            r'<span role="cell" class="c [^"]*" data-l="([^"]+)">(.*?)</span>(?=<span role="cell"|<button type="button" class="pfb|$)', body, re.S)}
        out[coin] = {**cells, "row": said(body.split('<div class="pfd">')[0].split(">", 1)[1]), "attrs": part.split(">", 1)[0]}
    return out


def orders(html: str) -> list:
    """THE OPEN ORDERS, each its cells `{class: what it says}` (`trades._order`)."""
    return [{k: said(x) for k, x in re.findall(r'<span role="cell" class="(\w+)[^"]*">(.*?)</span>(?=<span role="cell"|</div>)', row, re.S)}
            for row in re.findall(r'<div class="jnr pfo8" role="row">.*?</div>', html, re.S)]
