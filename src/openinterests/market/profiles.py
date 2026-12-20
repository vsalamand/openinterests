"""THE CHART'S VOLUME PROFILE AND TPO, ON THE SERVER (epic-pre-order-review, technical design 2.8.0, S6: AD-110 to
AD-112; PRD 4.5, source 14, PO-REQ-35: « a POC, VAH or VAL in the review equals the one the chart draws »).

- THE CHART'S FUNCTIONS, PORTED LINE FOR LINE (AD-110): `profile` is `oiProfile`, `poc` `oiPoc`, `value_area`
  `oiValueArea`, `tpo` `oiTpo`, `per_start` `oiPerStart`, `sessions` `oiSessions`, `fine` `oiFine`, `tick` `oiTick`,
  `auto_ticks` `oiAutoTicks` (`market/chart_indicators.py`, `IND_JS`). Floats, as JavaScript's numbers, the same
  operations in the same order: every sum a plain loop from 0 (Python's `sum` of floats compensates since 3.12, the
  chart's `reduce` does not), `Math.round` as `floor(x + 0.5)`. `tests/test_profiles.py` runs the chart's own code in
  node beside this one on the same candles and holds every field equal: a change of the chart's rules fails it until
  this port follows.
- THE REVIEW'S SESSIONS (AD-111): `review_session` draws today's UTC day as the chart at 1h draws it, this week (from
  Monday 00:00 UTC) as the chart at 4h draws it, each with its previous session, on the fine candles `fine` picks.
- NODES AND THE NAKED POC, THE REVIEW'S OWN (AD-112): `nodes` (heavy runs at 1.5 times the session's mean row or more,
  thin runs at 0.5 times or less between two heavy ones), `naked` (a previous POC no later 1h candle traded through).

Pure: no clock, no file, no network. Candles are the chart's shape, `{t: seconds, o, h, l, c, v}` floats."""
from __future__ import annotations

import math

from openinterests.market import chart_indicators as ci

DAY_S = 86_400
#: THE CHART'S CONSTANTS, imported, never copied (`chart_indicators`)
UNITS = ci.UNITS
ROWS, VALUE_AREA, FINE_MAX = ci.ROWS, ci.VALUE_AREA, ci.FINE_MAX
TPO_S, AUTO_BARS, AUTO_ROWS, WEEK_FROM_S = ci.TPO_PERIOD_S, ci.AUTO_BARS, ci.AUTO_ROWS, ci.WEEK_FROM_S
#: THE REVIEW'S TWO CHARTS (AD-111): the day as the chart at 1h draws it, the week as the chart at 4h
DAY_UNIT_S, WEEK_UNIT_S = 3_600, 14_400
#: THE INITIAL BALANCE, the session's first 60 minutes (the chart's `start + 3600`)
IB_S = 3_600


def _sum(xs) -> float:
    """`xs.reduce((a, x) => a + x, 0)`: a plain left-to-right sum, never a compensated one."""
    total = 0.0
    for x in xs:
        total += x
    return total


def js_round(x: float) -> int:
    """`Math.round` on a number: half up, toward +∞."""
    return math.floor(x + 0.5)


# -- the chart's functions (`IND_JS`), line for line ---------------------------------------------------------------------

def fine(from_s: float, now_s: float, unit_s: int) -> tuple:
    """`oiFine`: the finest unit, not coarser than `unit_s`, whose candles from `from_s` to `now_s` stay under
    `FINE_MAX`; the coarsest allowed when none does."""
    u = [x for x in UNITS if x[1] <= unit_s]
    for x in u:
        if (now_s - from_s) / x[1] <= FINE_MAX:
            return x
    return u[-1] if u else UNITS[0]


def poc(tot: list) -> int:
    """`oiPoc`: the fullest row, the nearer the middle on a tie."""
    mid = (len(tot) - 1) / 2
    pi = 0
    for i, v in enumerate(tot):
        if v > tot[pi] or (v == tot[pi] and abs(i - mid) < abs(pi - mid)):
            pi = i
    return pi


def value_area(tot: list, pi: int, va: float = VALUE_AREA) -> tuple:
    """`oiValueArea`: grown from the POC row by row toward the fuller side (the upper on a tie) until it holds `va`."""
    total = _sum(tot)
    got, a, z = tot[pi], pi, pi
    while got < total * va and (a > 0 or z < len(tot) - 1):
        up = tot[z + 1] if z < len(tot) - 1 else -1
        dn = tot[a - 1] if a > 0 else -1
        if up >= dn:
            z += 1
            got += up
        else:
            a -= 1
            got += dn
    return a, z


def profile(cs: list, rows: int = 0, step: float = 0) -> "dict | None":
    """`oiProfile`: each candle's volume spread evenly between its low and its high, Up when it closes at or over its
    open; rows of `step` aligned on it (the Row size), else `rows` rows over the range."""
    rows = rows or ROWS
    lo, hi = math.inf, -math.inf
    for k in cs:
        lo, hi = min(lo, k["l"]), max(hi, k["h"])
    if not hi > lo:
        return None
    if step > 0:
        lo = math.floor(lo / step + 1e-9) * step
        rows = max(1, math.ceil((hi - lo) / step - 1e-9))
        if rows > 1000:
            rows = 1000
            step = (hi - lo) / rows
    st = step if step > 0 else (hi - lo) / rows
    up, dn = [0.0] * rows, [0.0] * rows
    for k in cs:
        v = float(k["v"])
        b = up if k["c"] >= k["o"] else dn
        if not v > 0:
            continue
        r0 = min(rows - 1, math.floor((k["l"] - lo) / st))
        r1 = min(rows - 1, math.floor((k["h"] - lo) / st))
        #: A ROW UNDER THE FIRST (-1: the low a hair under `lo` once `lo` is aligned on the step) is the chart's
        #: `b[-1]`, a property no row reads: its share is lost there, never added to the last row as Python's index
        if r0 == r1:
            if r0 >= 0:
                b[r0] += v
            continue
        for r in range(r0, r1 + 1):
            a = max(k["l"], lo + r * st)
            z = min(k["h"], lo + (r + 1) * st)
            if z > a and r >= 0:
                b[r] += v * (z - a) / (k["h"] - k["l"])
    tot = [u + dn[j] for j, u in enumerate(up)]
    if not _sum(tot) > 0:
        return None
    pi = poc(tot)
    ai, zi = value_area(tot, pi)
    return {"lo": lo, "hi": hi, "st": st, "up": up, "dn": dn, "tot": tot, "pi": pi, "ai": ai, "zi": zi,
            "poc": lo + (pi + .5) * st, "vah": lo + (zi + 1) * st, "val": lo + ai * st}


def tpo(cs: list, start: float, row: float, block: int = 0, unit: int = 0) -> "dict | None":
    """`oiTpo`: the blocks of `block` seconds from `start` that traded at each row of `row`; the initial balance the
    candles wholly inside the session's first 60 minutes."""
    block, unit = block or TPO_S, unit or TPO_S
    per: dict = {}
    lo, hi, ib = math.inf, -math.inf, None
    for k in cs:
        j = math.floor((k["t"] - start) / block)
        if j < 0:
            continue
        q = per.setdefault(j, [math.inf, -math.inf])
        q[0], q[1] = min(q[0], k["l"]), max(q[1], k["h"])
        if k["t"] + unit <= start + IB_S:
            ib = [min(ib[0], k["l"]), max(ib[1], k["h"])] if ib else [k["l"], k["h"]]
        lo, hi = min(lo, k["l"]), max(hi, k["h"])
    if not hi >= lo:
        return None

    def ix(x):
        return math.floor(x / row + 1e-9)
    r0 = ix(lo)
    p = [[] for _ in range(ix(hi) - r0 + 1)]
    for j in sorted(per):
        q = per[j]
        for r in range(ix(q[0]), ix(q[1]) + 1):
            p[r - r0].append(j)
    tot = [len(r) for r in p]
    pi = poc(tot)
    ai, zi = value_area(tot, pi)
    return {"r0": r0 * row, "row": row, "p": p, "tot": tot, "pi": pi, "ai": ai, "zi": zi,
            "poc": (r0 + pi + .5) * row, "vah": (r0 + zi + 1) * row, "val": (r0 + ai) * row, "ib": ib}


def per_start(t: float, per: int) -> int:
    """`oiPerStart`: a session's open, Monday 00:00 UTC for a week (the epoch's first day a Thursday), else 00:00 UTC."""
    d = math.floor(t / DAY_S)
    return (d - (d + 3) % 7 if per > DAY_S else d) * DAY_S


def sessions(cs: list, sec: int, per: int = DAY_S) -> list:
    """`oiSessions`: the candles by session, oldest first, a session kept only when its first candle opens within `sec`
    of its open."""
    by: dict = {}
    for k in cs:
        by.setdefault(per_start(k["t"], per or DAY_S), []).append(k)
    return [{"start": d, "cs": by[d]} for d in sorted(by) if by[d][0]["t"] < d + sec]


#: `Math.pow(10, -d)` AS V8 COMPUTES IT (Chrome, node 20; measured 2026-12-20): not the correctly rounded power for 4
#: and 5 decimals (one unit in the last place under), so a table, never Python's `10 ** -d`. Another engine
#: (Safari's) may round otherwise: a limit of the proof (technical design 2.8.0, S6)
V8_TICKS = (1.0, 0.1, 0.01, 0.001, 9.999999999999999e-05, 9.999999999999999e-06, 1e-06)


def tick(dec: int) -> float:
    """`oiTick`: a tick, the price's last decimal as the chart writes it (`p.dec`, `chart.price_decimals`, 0 to 6)."""
    return V8_TICKS[dec]


def auto_ticks(bars: list, tk: float) -> int:
    """`oiAutoTicks`: Row size Auto, the range of the chart's last `AUTO_BARS` bars over `AUTO_ROWS` rows, in whole
    ticks. `bars`: the chart's candles `{l, h}`."""
    lo, hi = math.inf, -math.inf
    for k in bars[-AUTO_BARS:]:
        lo, hi = min(lo, k["l"]), max(hi, k["h"])
    return max(1, js_round((hi - lo) / AUTO_ROWS / tk)) if hi > lo else 1


# -- the review's own notions (AD-112) -----------------------------------------------------------------------------------

def nodes(tot: list, lo: float, step: float, heavy_x: float, thin_x: float) -> dict:
    """THE HEAVY AND THIN NODES of one profile's rows (`tot`, row i spanning `lo + i·step` to `lo + (i+1)·step`): a
    heavy node a run of rows each at `heavy_x` times the mean row (empty rows counted) or more, `[low, high, peak]` with
    `peak` the middle of its fullest row; a thin node a run at `thin_x` times the mean or less lying between two heavy
    nodes, `[low, high]`."""
    if not tot:
        return {"heavy": [], "thin": []}
    mean = _sum(tot) / len(tot)

    def runs(test):
        out, i = [], 0
        while i < len(tot):
            if test(tot[i]):
                j = i
                while j + 1 < len(tot) and test(tot[j + 1]):
                    j += 1
                out.append((i, j))
                i = j + 1
            else:
                i += 1
        return out
    heavy = runs(lambda x: mean > 0 and x >= heavy_x * mean)
    thin = [(i, j) for i, j in runs(lambda x: x <= thin_x * mean)
            if any(b < i for _a, b in heavy) and any(a > j for a, _b in heavy)]
    out_heavy = []
    for i, j in heavy:
        top = max(range(i, j + 1), key=lambda r: (tot[r], -r))
        out_heavy.append([lo + i * step, lo + (j + 1) * step, lo + (top + .5) * step])
    return {"heavy": out_heavy, "thin": [[lo + i * step, lo + (j + 1) * step] for i, j in thin]}


def naked(price: float, after: list) -> bool:
    """A previous session's POC still naked: no candle of `after` (`{l, h}`) traded through it."""
    return not any(k["l"] <= price <= k["h"] for k in after)


# -- the review's sessions, as the chart draws them (AD-111) -------------------------------------------------------------

def _summary(p: "dict | None", *, kind: str, heavy_x: float, thin_x: float) -> "dict | None":
    if p is None:
        return None
    if kind == "volume":
        lo, step = p["lo"], p["st"]
        out = {"lo": lo, "hi": p["hi"], "step": step}
    else:
        lo, step = p["r0"], p["row"]
        out = {"lo": lo, "hi": lo + len(p["tot"]) * step, "step": step, "ib": p["ib"]}
    out.update({"poc": p["poc"], "vah": p["vah"], "val": p["val"], "tot": list(p["tot"]),
                **nodes(p["tot"], lo, step, heavy_x, thin_x)})
    return out


#: THE CHART'S OPENING FRAME AT EACH OF THE REVIEW'S UNITS (`chart.FRAMES`: five days of hours, fifteen days of 4h)
OPENING = {DAY_UNIT_S: 120, WEEK_UNIT_S: 90}


def fine_unit(per: int, unit_s: int, close_s: int) -> int:
    """THE FINE UNIT THE CHART OF `unit_s` DRAWS ITS SESSIONS ON AT ITS OPENING FRAME (AD-111): `oiFine` from the open
    of the session holding the frame's first candle (`oiI3Range`'s `start`, the Session profile on) to `close_s`. The
    frame's candles count the one forming at `close_s` (`chart.py`: from `n − shown`), so its first opens `FRAMES − 1`
    units before the forming one's open. The day at 1h: 5m; the week at 4h: 5m while that Monday is within 17.36 days,
    else 15m."""
    first = close_s // unit_s * unit_s - (OPENING[unit_s] - 1) * unit_s
    return fine(per_start(first, per), close_s, unit_s)[1]


def forming(hours: list, unit_s: int, close_s: int) -> list:
    """THE CHART'S CANDLE OF `unit_s` FORMING AT `close_s`, as far as its closed hours draw it (`[{l, h}]`), for Row size
    Auto (review of 2.8.0, pass 2): a 4h candle with one to three hours closed holds their range; none (an hour's chart,
    or a 4h close) is a candle flat at the last close, inside the closed candles' range: `[]`."""
    start = close_s // unit_s * unit_s
    got = [k for k in hours if start <= k["t"] and k["t"] + 3_600 <= close_s]
    if unit_s <= 3_600 or not got:
        return []
    return [{"l": min(k["l"] for k in got), "h": max(k["h"] for k in got)}]


def review_session(fine_cs: list, unit_cs: list, hours: list, *, per: int, unit_s: int, close_s: int, dec: int,
                   heavy_x: float, thin_x: float) -> "dict | None":
    """ONE OF THE REVIEW'S SESSIONS AND ITS PREVIOUS ONE, as the chart of unit `unit_s` draws them at its opening
    frame at the instant `close_s` (AD-111): `fine_cs` the candles of `fine_unit` from the previous session's open,
    `unit_cs` the chart's own candles of `unit_s` (Row size Auto on its last 300 bars, the one forming at `close_s`
    taken flat at the last close, so the 299 closed before it; the TPO's blocks), every candle closed by `close_s`;
    `hours`, the closed 1h candles the previous POC is judged naked on (AD-112). `per` a day or a week. `current` None
    in the session's first unit, no fine candle of it closed yet (« no profile yet »); None when no candle is given."""
    cur = per_start(close_s, per)
    prev = cur - per
    f = [k for k in fine_cs if prev <= k["t"] < close_s]
    bars = [k for k in unit_cs if k["t"] + unit_s <= close_s]
    if not f or not bars:
        return None
    fsec = fine_unit(per, unit_s, close_s)
    step = auto_ticks(bars[-(AUTO_BARS - 1):] + forming(hours, unit_s, close_s), tick(dec)) * tick(dec)
    vol = {x["start"]: profile(x["cs"], 0, step) for x in sessions(f, fsec, per)}
    block = max(unit_s, TPO_S)
    tp = {x["start"]: tpo(x["cs"], x["start"], step, block, unit_s)
          for x in sessions([k for k in bars if k["t"] >= prev], unit_s, per)}
    current = _summary(vol.get(cur), kind="volume", heavy_x=heavy_x, thin_x=thin_x)
    previous = _summary(vol.get(prev), kind="volume", heavy_x=heavy_x, thin_x=thin_x)
    hours_after = [k for k in hours if k["t"] >= cur and k["t"] + 3_600 <= close_s]
    return {"start_s": cur, "unit_s": unit_s, "fine_s": fsec, "step": step,
            "current": None if current is None else {
                "volume": current, "tpo": _summary(tp.get(cur), kind="tpo", heavy_x=heavy_x, thin_x=thin_x)},
            "previous": {"volume": previous,
                         "tpo": _summary(tp.get(prev), kind="tpo", heavy_x=heavy_x, thin_x=thin_x)},
            "naked_poc": previous["poc"] if previous and naked(previous["poc"], hours_after) else None}
