"""Best-effort BTC-ETF net-flow adapter (Farside).

`fetch_etf_flow` attempts to fetch and parse Farside's daily-flow table. In
practice Farside 403s stdlib requests, so this almost always returns None --
that is expected and honest; the manual override in `data/etf_manual.json` is
the reliable primary path. The parser is kept here so the architecture is ready
if a scriptable free source appears, and is exercised by tests against a
Farside-like payload.

On ANY failure (network error, non-HTML payload, unparseable/empty table) the
function returns None so it can never break assembly.
"""
from __future__ import annotations

from datetime import datetime
from html.parser import HTMLParser

from openinterests.data.http import get_json

FARSIDE_URL = "https://farside.co.uk/btc/"
#: Farside serves the same Date/Total table shape per asset (ETH page
#: confirmed by the reader, 2026-07-30) — the parser is column-generic.
FARSIDE_URLS = {"BTC": FARSIDE_URL, "ETH": "https://farside.co.uk/eth/"}

_DATE_FORMATS = ("%d %b %Y", "%Y-%m-%d")


class _TableParser(HTMLParser):
    """Collect every table row as a list of cell texts (defensive, tag-agnostic)."""

    def __init__(self):
        super().__init__()
        self.rows: list[list[str]] = []
        self._row: "list[str] | None" = None
        self._cell: "list[str] | None" = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append("".join(self._cell).strip())
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def _parse_date(text: str) -> "str | None":
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text.strip(), fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def _parse_number(text: str) -> "float | None":
    s = text.strip().replace(",", "").replace("$", "")
    neg = s.startswith("(") and s.endswith(")")
    if neg:
        s = s[1:-1]
    if not s or s in ("-", "–", "N/A"):
        return None
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


def _parse_table(html: str) -> "dict | None":
    parser = _TableParser()
    parser.feed(html)
    rows = parser.rows
    if not rows:
        return None

    # Locate the header row: the one carrying a "Date" cell and a "Total" cell.
    date_col = total_col = None
    for row in rows:
        lowered = [c.lower() for c in row]
        if "date" in lowered and "total" in lowered:
            date_col = lowered.index("date")
            total_col = lowered.index("total")
            break
    if date_col is None:
        return None

    best_ts = None
    best = None
    for row in rows:
        if len(row) <= max(date_col, total_col):
            continue
        date = _parse_date(row[date_col])
        if date is None:
            continue
        total = _parse_number(row[total_col])
        if total is None:
            continue
        ts = datetime.strptime(date, "%Y-%m-%d").timestamp()
        if best_ts is None or ts >= best_ts:
            best_ts = ts
            best = {"net_musd": total, "date": date, "source": "Farside", "status": "confirmed"}
    return best


def fetch_etf_flow(getter=get_json, asset: str = "BTC") -> "dict | None":
    url = FARSIDE_URLS.get(asset)
    if url is None:
        return None
    try:
        raw = getter(url)
        if not isinstance(raw, str) or not raw.strip():
            return None
        return _parse_table(raw)
    except Exception:
        return None
