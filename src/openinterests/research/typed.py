"""A NUMBER AS THE USER TYPES IT — one rule for every typed number of the product, server and pages alike (Vincent,
2026-11-18: « possible de gérer les , comme les . pour saisir les prix ? »).

`plain(text)`: the text with a point for its decimal separator and no group separators; None when it cannot be read
without a guess. One comma and no point is the decimal point (« 6,94 »), unless exactly three digits follow it
(« 6,940 »: six or six thousand — never guessed). Commas grouping thousands are read in the display's own form only:
a leading « $ » (« $76,541 », what a page shows, typed back), a point after them (« 76,541.5 »), or several groups
(« 1,234,567 »). Anything else with a comma (« 1,2,3 », « 6.9,4 ») is refused. Without a comma the text is returned as
typed, its « $ » dropped: each caller's own grammar (a price, an amount, Markets' « 1.5M ») reads the rest.
`PLAIN_JS`, the same rule for the pages' scripts: `oiPlain(text)` (a string or null) and `oiNum(text)` (a number or
NaN)."""
from __future__ import annotations

import re

_GROUPS = re.compile(r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?")


def plain(text) -> "str | None":
    s = str(text if text is not None else "").strip()
    shown = s.startswith("$")
    body = s[1:].strip() if shown else s
    if "," not in body:
        return body
    if body.count(",") == 1 and "." not in body:
        whole, frac = body.split(",")
        if len(frac) != 3:
            return f"{whole}.{frac}"
        if not shown:
            return None
    if _GROUPS.fullmatch(body) and (shown or "." in body or body.count(",") > 1):
        return body.replace(",", "")
    return None


PLAIN_JS = r"""//: A NUMBER AS THE USER TYPES IT (`research/typed.py`, the server's same rule): « 6,94 » is 6.94, « 6,940 » refused
function oiPlain(t){var s=String(t==null?"":t).trim(),sh=s.charAt(0)==="$",b=sh?s.slice(1).trim():s,n=b.split(",").length-1;
  if(!n)return b;if(n===1&&b.indexOf(".")<0){var p=b.split(",");if(p[1].length!==3)return p[0]+"."+p[1];if(!sh)return null;}
  return /^-?\d{1,3}(,\d{3})+(\.\d+)?$/.test(b)&&(sh||b.indexOf(".")>=0||n>1)?b.replace(/,/g,""):null;}
function oiNum(t){var p=oiPlain(t);return p===null||p===""||!/^-?\d+(\.\d+)?$/.test(p)?NaN:+p;}
"""
