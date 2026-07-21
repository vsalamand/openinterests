from __future__ import annotations

import re

from openinterests.data.http import get_json

DERIBIT = "https://www.deribit.com/api/v2/public/get_book_summary_by_currency"
_OPT_RE = re.compile(r"BTC-(\d+[A-Z]{3}\d+)-(\d+)-([CP])$")


def fetch_option_chain(*, currency="BTC", getter=get_json) -> dict:
    url = f"{DERIBIT}?currency={currency}&kind=option"
    data = getter(url)["result"]
    spot = None
    options = []
    for o in data:
        m = _OPT_RE.match(o.get("instrument_name", ""))
        if not m or not o.get("mark_iv"):
            continue
        spot = o.get("underlying_price") or spot
        options.append({
            "K": int(m.group(2)),
            "exp": m.group(1),
            "iv": o["mark_iv"] / 100,
            "oi": o.get("open_interest") or 0,
            "call": m.group(3) == "C",
        })
    return {"spot": spot, "options": options}
