"""READING MARKETS' TABLE IN A TEST (framing 107): the lists and their counts, the conditions said, the rows and their
figures as the server draws them — `columns.board` or a whole page, its data and script aside."""
from __future__ import annotations

import html as _html
import re


def drawn(page: str) -> str:
    return page.split('<script id="oidata"')[0]


def words(markup: str) -> str:
    return " ".join(_html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def alone(spec: dict, view: str = "positioning", scope: "dict | None" = None) -> dict:
    """A profile whose theme `view` holds one list, `spec`: the board opens on it."""
    return {"view": view, "custom": {view: {"columns": [dict(spec)]}}, "scope": scope or {"tf": "24h", "types": [], "where": []}}


def lists(page: str) -> list:
    """`[(place, name, count)]`: the pills of the theme's lists; a count None when nothing is read."""
    part = drawn(page).split('id="oilists"')[1].split('<div class="mfs"')[0]
    return [(int(i), _html.unescape(n), int(c) if c else None)
            for i, n, c in re.findall(r'data-l="(-?\d+)"[^>]*><span>([^<]*)</span>(?:<b>(\d+)</b>)?', part)]


def conditions(page: str) -> list:
    """Each condition said beside the lists, in its words."""
    part = drawn(page).split('id="oifilters"')[1].split('id="oicbar"')[0]
    return [_html.unescape(x) for x in re.findall(r'data-edit="[^"]*">([^<]*)<', part)]


def heads(page: str) -> list:
    return [words(x) for x in re.findall(r"<th [^>]*>(.*?)</th>", drawn(page))][1:]


def coins(page: str) -> list:
    return re.findall(r'<tr data-net="main" data-coin="([^"]+)"', drawn(page))


def row(page: str, coin: str) -> str:
    return re.search(rf'<tr data-net="main" data-coin="{re.escape(coin)}">.*?</tr>', drawn(page)).group(0)


def cell(page: str, coin: str, cls: str) -> tuple:
    """`(words, tone)` of a market's cell, by its column's class (« m-ch »)."""
    c, body = re.search(rf'<td class="({cls}(?: [^"]*)?)"[^>]*>(.*?)</td>', row(page, coin)).groups()
    return words(body), next((t for t in ("pos", "neg") if t in c.split()), "")


def foot(page: str) -> str:
    got = re.search(r'<div class=mfoot>(.*?)</div>', drawn(page))
    return words(got.group(1)) if got else ""
