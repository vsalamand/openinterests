"""THE PROFILES OF AN ACCOUNT'S TRADES (epic history report, S2: HR-REQ-37 to HR-REQ-53, HR-REQ-57, HR-REQ-58, HR-REQ-82
to HR-REQ-86) — pure, from each trade's dimension values (`account.context`), its net and its R (`account.insights`).

The rules are the validated mock-ups' (`ux-epic-history-report/scripts/scenes.py` `profiles`, `listed`, `report`;
`insight.py` `short`, `mark`, reviews commit 8383bacc) as the PRD states them, ported, never imported:
- THE DIMENSION TABLE (PRD, DIM-1 to DIM-11): each dimension's id, its name, whether it is known at order time
  (HR-REQ-37: Holding time and Added while losing are known only during the trade) and its values' short names — a
  closed vocabulary (INV-2, HR-REQ-58): a word outside it fails, never written.
- A PROFILE: the trades sharing one value, or two values of different dimensions (HR-REQ-38), of one account only
  (INV-7, HR-REQ-39); a trade whose value on a dimension is not read is in no profile on it (HR-REQ-33). The groupings
  tried are every such profile holding a trade, listed or not (HR-REQ-53).
- LISTED: from 2 trades (HR-REQ-41), never the whole account (HR-REQ-40) and, from 10 account trades, never a profile
  holding more than half of them, alone or as a pair's term (HR-REQ-82, HR-REQ-83); What costs below zero, What pays
  above (HR-REQ-48, HR-REQ-49). Candidates taken by absolute dollars, one dropped when it nests in, shares more than
  half of the larger one's trades with, or shares a value with (two pairs) a profile already kept (HR-REQ-51, HR-REQ-52,
  HR-REQ-84); each list ranked by sample, 10 trades or more first, then by absolute dollars (HR-REQ-50).
- EACH LISTED PROFILE carries its sample, its wins and its dollars (INV-5, HR-REQ-42 to HR-REQ-44), its R and the number
  of trades it covers only while more than half of the account's trades have *stop known* (HR-REQ-45, HR-REQ-86), and
  its mark (HR-REQ-46, HR-REQ-47, HR-REQ-85): « few trades » while the account holds 2 to 9 trades; from 10, none on a
  profile of 2 to 9 trades, else « N % from one trade », « steady » or « mixed ».
- ITS NAME (HR-REQ-57): its values' short names, side then market first, then the table's order, joined by « · ».
No language model, no sentence (INV-9): names, figures and the fixed marks only."""
from __future__ import annotations

import itertools
from decimal import Decimal as D

#: A VALUE THE DATA DID NOT GIVE (HR-REQ-32): in no profile on its dimension (HR-REQ-33)
NOT_READ = "not read"
#: THE MARKS AND THE LISTS' FIRST TIER FROM THIS MANY TRADES (HR-REQ-46, HR-REQ-50, HR-REQ-82, HR-REQ-85)
MARKS_FROM = 10
#: NO PROFILE ON FEWER TRADES (HR-REQ-41)
LISTED_FROM = 2
FEW = "few trades"
STEADY, MIXED = "steady", "mixed"


def trend_names(scale: str) -> tuple:
    """DIM-8 and DIM-9's seven short names on `scale` (« 1D », « 4h »), the PRD's state mapping's order."""
    return (f"With {scale} trend", f"Stretched {scale} trend", f"Against {scale} trend", f"{scale} breakout",
            f"Against {scale} breakout", f"No {scale} trend", f"{scale} trend turning")


#: THE DIMENSION TABLE (PRD, DIM-1 to DIM-11), in its order: (id, name, known at order time, short names — None: the
#: market, its coin)
DIMENSIONS = (
    ("market", "Market", True, None),
    ("side", "Side", True, ("Longs", "Shorts")),
    ("hold", "Holding time", False, ("Under 1h", "Held 1–4h", "Held 4–24h", "1–3 days", "Over 3 days")),
    ("hour", "Entry hour", True, ("Opened 00–08 UTC", "Opened 08–13 UTC", "Opened 13–21 UTC", "Opened 21–24 UTC")),
    ("weekend", "Weekend", True, ("Weekend", "Weekday")),
    ("size", "Size", True, ("Large size", "Small size", "Usual size")),
    ("added", "Added while losing", False, ("Added to losers", "No adds to losers")),
    ("daily", "Daily read against the side", True, trend_names("1D")),
    ("h4", "4h read against the side", True, trend_names("4h")),
    ("prior", "Prior high or low", True, ("Near prior high", "Near prior low", "Away from levels")),
    ("funding", "Funding", True, ("Paying funding", "No funding paid")),
)
IDS = tuple(d[0] for d in DIMENSIONS)
VOCABULARY = {d[0]: d[3] for d in DIMENSIONS}


def stale(profiles) -> bool:
    """PROFILES MADE WITH A SHORT NAME THE TABLE NO LONGER HAS (« Held over 1d », split into « 1–3 days » and « Over 3 days » in slice 0 of the pre-order
    review PRD, revision 4), or named with a former label: the next pass forms them again. A
    name the user gave such a profile stays on its former definition, archived (`history-names.json`, never listed):
    its successors are born unnamed (ARCHITECTURE-COACH 1.2.2, finding D: one name never two definitions)."""
    for t in ((profiles or {}).get("per_trade") or {}).values():
        for d, v in ((t or {}).get("values") or {}).items():
            if v is not None and VOCABULARY.get(d) is not None and v not in VOCABULARY[d]:
                return True
        #: A TRADE'S TWO NAMES WRITTEN WITH A FORMER LABEL (review of b760e167: a trade whose `two` reached its holding
        #: time kept « Held 1–4h » on its row)
        if "two" in (t or {}) and t["two"] != two((t or {}).get("values") or {}):
            return True
    #: AND A PROFILE NAMED WITH A FORMER LABEL (`LABELS`: « Held 1–4h » shown « 1–4h »)
    for p in ((profiles or {}).get("costs") or []) + ((profiles or {}).get("pays") or []):
        try:
            if name({d: v for d, v in p.get("key") or ()}) != p.get("name"):
                return True
        except (TypeError, ValueError):
            return True
    return False


KNOWN_AT_ORDER = {d[0]: d[2] for d in DIMENSIONS}
#: THE TABLE'S ORDER, A VALUE'S RANK IN A KEY
RANK = {d: i for i, d in enumerate(IDS)}
#: A NAME'S ORDER (HR-REQ-57): side then market first, then the table's order
NAME_ORDER = ("side", "market") + tuple(d for d in IDS if d not in ("side", "market"))
#: A TRADE'S TWO NAMES ON ITS ROW (HR-REQ-114): the first two read, in this order
TWO_ORDER = ("daily", "prior", "funding", "h4", "hold", "hour")

#: THE PRD'S STATE MAPPING (DIM-8, DIM-9): the market state's word without its qualifier → (long's, short's) index
#: in `trend_names`; « stretched » apart, on the trend's own side
_STATE = {
    "Uptrend": (0, 2), "Downtrend": (2, 0), "Breakout": (3, 4), "Breakdown": (4, 3),
    "No trend": (5, 5), "Compression": (5, 5), "Choppy": (5, 5),
    "Pullback": (6, 6), "Uptrend pausing": (6, 6), "Lower high": (6, 6), "Higher low": (6, 6), "Rebound": (6, 6),
    "Downtrend pausing": (6, 6),
}
_QUALIFIERS = ("accelerating", "stretched", "momentum fading")


def trend_name(word: str, side: str, scale: str) -> str:
    """THE SHORT NAME OF A MARKET STATE AGAINST THE TRADE'S SIDE (HR-REQ-36, the PRD's state mapping): `word` the
    product's state (`interpretation.WORDS`, with its qualifier after « · »), `side` « Long » or « Short », `scale`
    « 1D » or « 4h ». A short mirrors a long. A word outside the product's states fails (INV-2)."""
    base, _sep, qualifier = word.partition(" · ")
    if base not in _STATE or (qualifier and (qualifier not in _QUALIFIERS or base not in ("Uptrend", "Downtrend"))):
        raise ValueError(f"not a market state of the product: {word!r}")
    if side not in ("Long", "Short"):
        raise ValueError(f"not a side: {side!r}")
    long = side == "Long"
    if qualifier == "stretched":
        i = (1 if long else 2) if base == "Uptrend" else (2 if long else 1)
    else:
        i = _STATE[base][0 if long else 1]
    return trend_names(scale)[i]


def market_name(coin: str) -> str:
    """The market's short name: its coin, without its deployer (« xyz:TSLA » is « TSLA »)."""
    return str(coin).split(":")[-1]


def check(dim: str, value: str) -> None:
    """A dimension's value from the table's vocabulary, else ValueError (HR-REQ-58): a market's, a coin."""
    if dim not in VOCABULARY:
        raise ValueError(f"not a dimension of the table: {dim!r}")
    vocab = VOCABULARY[dim]
    if vocab is None:
        if not isinstance(value, str) or not value.strip() or " · " in value:
            raise ValueError(f"not a market: {value!r}")
    elif value not in vocab:
        raise ValueError(f"{dim}: {value!r} is not a short name of the table")


#: A SHORT NAME SHOWN OTHERWISE THAN IT IS KEPT (slice 0 of the pre-order review PRD, revision 4; Vincent, 2026-12-18:
#: « Supprime le held. Under 1h, 1-3 days, Over 3 days. Il faut faire tjs au plus simple »): the value, a profile's
#: definition and the user's names by it unchanged
LABELS = {("hold", "Held 1–4h"): "1–4h", ("hold", "Held 4–24h"): "4–24h"}


def label(dim: str, value: str) -> str:
    """A value as the screens show it (`LABELS`), else itself."""
    return LABELS.get((dim, value), value)


def name(values: dict) -> str:
    """A PROFILE'S NAME (HR-REQ-57): the short names of its values, side then market first, then the table's order,
    joined by « · » — « Shorts · Near prior low », « Longs · ETH », « 1–4h »."""
    out = []
    for dim in NAME_ORDER:
        if dim in values:
            check(dim, values[dim])
            out.append(market_name(values[dim]) if dim == "market" else label(dim, values[dim]))
    if len(out) != len(values):
        raise ValueError(f"not dimensions of the table: {sorted(set(values) - set(IDS))}")
    return " · ".join(out)


def names(values: dict) -> list:
    """A trade's short names read, in a name's order (HR-REQ-41: one trade, no profile, its names)."""
    got = {d: v for d, v in values.items() if v is not None}
    return [name({d: got[d]}) for d in NAME_ORDER if d in got]


def two(values: dict) -> list:
    """A trade's first two short names read in HR-REQ-114's order."""
    return [label(d, values[d]) for d in TWO_ORDER if values.get(d) is not None][:2]


def _order(item) -> tuple:
    return RANK[item[0]], str(item[1])


def groups(trades: list) -> dict:
    """`{key: [trade indexes]}`: every profile of one value, or two values of different dimensions, holding at least one
    of `trades` (HR-REQ-38, HR-REQ-53) — `key` its `(dim, value)` pairs in the table's order; a value None (not read,
    or not yet) in none (HR-REQ-33)."""
    keys = {}
    for i, t in enumerate(trades):
        vals = sorted(((d, v) for d, v in t["values"].items() if v is not None), key=_order)
        for v in vals:
            check(*v)
            keys.setdefault((v,), []).append(i)
        for a, b in itertools.combinations(vals, 2):
            keys.setdefault((a, b), []).append(i)
    return keys


def _profile(key: tuple, ids: list, trades: list) -> dict:
    ts = [trades[i] for i in ids]
    nets = [t["net"] for t in ts]
    absum = sum((abs(x) for x in nets), D(0))
    top = max(nets, key=abs)
    #: OVER HALF, NEVER WRITTEN « 50 % »: 50.01 % rounds to 50 and would read as not over half — 51 at the least
    share = max(51, int((abs(top) / absum * 100).to_integral_value())) if absum and abs(top) * 2 > absum else None
    known = [t for t in ts if t.get("r") is not None]
    return {"key": key, "ids": frozenset(ids), "n": len(ts), "won": sum(1 for x in nets if x > 0),
            "dollars": sum(nets, D(0)), "share": share, "r": sum((t["r"] for t in known), D(0)), "r_trades": len(known),
            "closes": sorted((t["closed_ms"], t["net"]) for t in ts)}


def _clash(p: dict, q: dict) -> bool:
    """`p` dropped beside `q`, already kept: nested (HR-REQ-51), more than half of the larger one's trades shared
    (HR-REQ-52), or two pairs sharing a value (HR-REQ-84)."""
    a, b = set(p["key"]), set(q["key"])
    if a <= b or b <= a:
        return True
    if len(a) == 2 and len(b) == 2 and a & b:
        return True
    small, large = sorted((p["n"], q["n"]))
    return small * 2 > large and len(p["ids"] & q["ids"]) * 2 > large


def _steady(p: dict, sign: int, avg: D) -> bool:
    """HR-REQ-85: the older and the newer half of its trades, by closing date, each with an average trade on the list's
    side of the account's average trade (below it for What costs, above for What pays)."""
    nets = [x for _t, x in p["closes"]]
    half = len(nets) // 2
    halves = [sum(x, D(0)) / len(x) for x in (nets[:half], nets[half:]) if x]
    return all((x - avg) * sign > 0 for x in halves)


def mark(p: dict, sign: int, avg: D, account: int) -> "str | None":
    """THE MARK (HR-REQ-46, HR-REQ-47, HR-REQ-85): « few trades » on every profile while the account holds 2 to 9 trades;
    from 10, none on a profile of 2 to 9 trades, else the share of one trade carrying over half of its summed absolute
    nets, « steady » or « mixed »."""
    if account < MARKS_FROM:
        return FEW
    if p["n"] < MARKS_FROM:
        return None
    if p["share"] is not None:
        return f"{p['share']} % from one trade"
    return STEADY if _steady(p, sign, avg) else MIXED


def _tie(p: dict) -> tuple:
    return len(p["key"]), [_order(v) for v in p["key"]]


def listed(candidates: list, sign: int, avg: D, account: int) -> list:
    """ONE LIST (HR-REQ-48 to HR-REQ-52, HR-REQ-84): the candidates of its sign taken by absolute dollars, each kept
    unless it clashes with one kept before; ranked by sample, 10 trades or more first, then absolute dollars."""
    mine = sorted((p for p in candidates if p["dollars"] * sign > 0), key=lambda p: (-abs(p["dollars"]), _tie(p)))
    kept = []
    for p in mine:
        if not any(_clash(p, q) for q in kept):
            kept.append(dict(p, mark=mark(p, sign, avg, account)))
    return sorted(kept, key=lambda p: (0 if p["n"] >= MARKS_FROM else 1, -abs(p["dollars"]), _tie(p)))


def r_shown(trades: list, r_read: bool = True) -> bool:
    """R ON LISTS AND TILES only while more than half of the account's trades have *stop known* (HR-REQ-45, HR-REQ-86)."""
    return r_read and sum(1 for t in trades if t.get("r") is not None) * 2 > len(trades)


def report(trades: list, *, r_read: bool = True) -> dict:
    """THE ACCOUNT'S PROFILES from `trades` — each `{key, values: {dim: short name, None not read}, net (Decimal), closed_ms,
    r (Decimal, its *stop known* trades only, else None)}`, one account's only: `{costs, pays, tried, r_shown}`, each
    listed profile `{key, values, name, known_at_order, trades: [the keys of its trades], n, won, dollars, r, r_trades,
    mark}`, R and its count None while few stops are known."""
    n = len(trades)
    keys = groups(trades)
    #: FROM 10 TRADES, A VALUE HOLDING MORE THAN HALF OF THEM (the whole account included) is never a pair's term
    big = {k[0] for k, ids in keys.items() if len(k) == 1 and len(ids) * 2 > n} if n >= MARKS_FROM else set()
    candidates = []
    for key, ids in keys.items():
        if len(ids) == n or len(ids) < LISTED_FROM:
            continue
        if n >= MARKS_FROM and (len(ids) * 2 > n or (len(key) == 2 and set(key) & big)):
            continue
        candidates.append(_profile(key, ids, trades))
    avg = sum((t["net"] for t in trades), D(0)) / n if n else D(0)
    with_r = r_shown(trades, r_read)

    def out(p):
        values = dict(p["key"])
        return {"key": [list(v) for v in p["key"]], "values": values, "name": name(values),
                "known_at_order": all(KNOWN_AT_ORDER[d] for d in values),
                "trades": [trades[i]["key"] for i in sorted(p["ids"], key=lambda i: trades[i]["closed_ms"])],
                "n": p["n"], "won": p["won"], "dollars": p["dollars"],
                "r": p["r"] if with_r else None, "r_trades": p["r_trades"] if with_r else None, "mark": p["mark"]}
    return {"costs": [out(p) for p in listed(candidates, -1, avg, n)],
            "pays": [out(p) for p in listed(candidates, 1, avg, n)],
            "tried": len(keys), "r_shown": with_r}
