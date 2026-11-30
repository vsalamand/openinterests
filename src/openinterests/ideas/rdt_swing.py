"""RDT SWING, THE FIVE DECIDING STEPS — Market (M1), Selection (M2), Levels (M3), Ranking (M4), Planning (M5): pure
functions of one module (lot C3, framing `openinterests-reviews/77-trade-like-a-machine/v2/17-checkpoint-final.md`
§4-§5 and `19-entree-opus.md`; the rules, `03-specifications-des-moteurs.md` revision 5 with its « Précisions de
lecture », cited below as « rev. 5, M1-3 » and so on).

EACH STEP takes the closed candles it needs, the upstream step's output, the rules of a released version
(`system_rules.load("rdt-swing", 1)`) and the reference instant `instant_ms`; it reads no clock, no file, no network,
and imports no order, account or execution module (`tests/test_rdt_swing_engines.py` says so). EVERY NUMBER comes
from the rules file: what is written here is the rule's shape (a box is +1, −1 or 0; a penalty moves the score one
point toward zero; « the last two pivots »), never one of its values.

CONVENTIONS (03, « Conventions »):
- candles are the shared measures' (`measures`): `{t, o, h, l, c, v}` in Decimal, oldest first; a candle still in
  progress at `instant_ms` is left aside, never read, and the rest passes `measures.require_closed` before any
  measure — a hole or a last candle missing makes the step « not evaluable », never a pass nor a fail (M1's 4h
  series alone carries a hole as one close « not evaluable », 03 « Cas limites »);
- `s = +1` for a long, `s = −1` for a short; each rule is written once, for both sides, by `s` (03, « Les deux
  sens, règle par règle »);
- in absolute-trend mode the three comparison rules are « not applicable »: never computed, never a pass, never zero
  (the M2 box « held / gave », M4's tie-break by the countermove's relative strength);
- an output is a plain JSON-safe dict (numbers as Decimal strings) carrying its identity — `system_id`, `version`,
  `sha256`, `setup_id` (null before M3), `mode`, `kind`, `close_ms` — so that lots C4 and C5 write it to the registry
  (`ideas/registry.py`) unchanged. Nothing here writes the registry or schedules anything.

THE READINGS THIS MODULE MAKES where 03 leaves a choice are named `READING` in the comments, each once.
"""
from __future__ import annotations

import re
from decimal import Decimal

from . import measures as ms
from ..simulation.strategy_ema import ema

D = Decimal
DAY = 86_400_000
LONG, SHORT = 1, -1
SIDES = {LONG: "long", SHORT: "short"}
RS, AT = "relative-strength", "absolute-trend"

# the spec's vocabulary, in English identifiers (03 M1 to M5)
UP, DOWN, RANGE, NOT_EVALUABLE = "up", "down", "range", "not_evaluable"
PASS, FAIL, NA = "pass", "fail", "not_applicable"
KEPT, LEFT_OUT, EMPTY = "kept", "left_out", "empty"
BOXES = ("liquid", "history", "right_side", "orderly_daily", "not_extended", "held_or_gave", "volume", "room")
BONUSES = ("record", "daily_event", "compression", "continuation")
COMPRESSION, BREAKOUT = "compression", "breakout"


class _Missing(Exception):
    """An input the step needs is absent: « not evaluable »."""


_NOT_EVALUABLE = (ms.NotEvaluable, ms.TooShort, _Missing)


# -- the rules ------------------------------------------------------------------------------------------------------

class Rules:
    """A released version's numbers, read by section and name; every value a Decimal or a list of them."""

    def __init__(self, doc: dict):
        self.doc = doc
        self.step = _hours(doc["parameters"]["conventions"]["candle_4h"]["value"])
        self.per_day = DAY // self.step

    def __call__(self, section: str, name: str):
        v = self.doc["parameters"][section][name]["value"]
        if v is None:
            raise _Missing(f"{section}.{name} has no value in {self.doc['id']} v{self.doc['version']}")
        return [D(str(x)) for x in v] if isinstance(v, list) else D(str(v))

    def n(self, section: str, name: str):
        v = self(section, name)
        return [int(x) for x in v] if isinstance(v, list) else int(v)

    def identity(self, *, mode: str, kind: str, instant_ms: int, setup_id=None) -> dict:
        return {"system_id": self.doc["id"], "version": self.doc["version"], "sha256": self.doc["sha256"],
                "setup_id": setup_id, "mode": mode, "kind": kind, "close_ms": instant_ms}


def _hours(text: str) -> int:
    m = re.fullmatch(r"(\d+)h", text)
    if not m:
        raise ValueError(f"a candle unit is written in hours, not {text!r}")
    return int(m.group(1)) * 3_600_000


def _rules(rules) -> Rules:
    return rules if isinstance(rules, Rules) else Rules(rules)


def _s(x) -> "str | None":
    return None if x is None else str(x)


def _side(state: str) -> "int | None":
    return {UP: LONG, DOWN: SHORT}.get(state)


# -- shared readings ----------------------------------------------------------------------------------------------

def _closed_by(daily: list, at_ms: int) -> list:
    """The daily candles closed at instant `at_ms` (`t + DAY ≤ at_ms`)."""
    return [k for k in daily if k["t"] + DAY <= at_ms]


def _atr_j(daily: list, at_ms: int, r: Rules) -> D:
    """ATR_j known at `at_ms`: Wilder over the `atr_daily_period` daily candles closed then — at the close judged
    (03 rev. 5, M1-9)."""
    atr = ms.atr_last(_closed_by(daily, at_ms), r.n("conventions", "atr_daily_period"))
    if atr == 0:
        raise ms.NotEvaluable("ATR_j is 0")
    return atr


def _sma_side(closes_candles: list, periods: list) -> "int | None":
    """+1 when the last close is above every SMA, −1 below every one, 0 otherwise."""
    smas = [ms.sma_last(closes_candles, p) for p in periods]
    c = closes_candles[-1]["c"]
    if all(c > x for x in smas):
        return LONG
    if all(c < x for x in smas):
        return SHORT
    return 0


def _green(k) -> int:
    return 1 if k["c"] > k["o"] else -1 if k["c"] < k["o"] else 0


def _beyond(x, level, s: int) -> bool:
    """`x` strictly beyond `level` in the direction `s`."""
    return x > level if s == LONG else x < level



# == M1 · MARKET ======================================================================================================

def market(daily: list, four_h: list, rules, instant_ms: int, *, mode: str, reference: str) -> dict:
    """M1 for one reference (in absolute-trend, the asset itself): the background state, the score `n` and the aligned
    score `a`, the countermove and the window, the size factor — at the 4h close `instant_ms`.

    THE STATE IS REPLAYED from the given candles, close by close, from the first 4h close at which the background and
    the score are evaluable: a countermove's life (03 M1, « La vie d'un Repli ») is a function of the closes before.
    A 4h candle missing at a close makes that close « not evaluable »: nothing new, nothing cancelled for that sole
    motive, the durations run on (03, « Cas limites »; rev. 5, M1-3). The background is read at every close: a close
    at which it is not evaluable (its daily history too short then) starts nothing. The window covers the turn's
    close and the five after it (rev. 5, M1-2)."""
    r = _rules(rules)
    out = r.identity(mode=mode, kind="market", instant_ms=instant_ms)
    out.update(reference=reference, state=NOT_EVALUABLE, n=None, a=None, boxes=None, penalties=None,
               countermove=None, last_countermove=None, window=None, window_open=False, plans_allowed=False,
               factor=None, events=[], reason=None)
    try:
        daily = _closed(daily, DAY, instant_ms)
        state = _background(daily, r)
        four_h = [k for k in four_h if k["t"] + r.step - 1 < instant_ms]
        replay = _Replay(daily, four_h, r)
        replay.run(instant_ms)
    except _NOT_EVALUABLE as exc:
        out["reason"] = str(exc)
        return out
    out.update(state=state, events=replay.events)
    last = replay.last
    if last is not None and last["t"] == instant_ms and last["n"] is not None:
        out.update(n=last["n"], a=_s(last["a"]), boxes=last["boxes"], penalties=last["penalties"])
    else:
        out["reason"] = "the score is not evaluable at this close"
    cm = replay.last_cm
    window_open = replay.window is not None and replay.window["closed_ms"] is None
    if cm is not None:
        shown = {k: (_s(v) if isinstance(v, D) else v) for k, v in cm.items()}
        if cm["ended_ms"] is None or cm["ended_ms"] == instant_ms or (window_open and cm["turn_ms"]):
            out["countermove"] = shown
        else:
            out["last_countermove"] = shown
    if replay.window is not None:
        out["window"] = dict(replay.window)
    out["window_open"] = window_open
    out["plans_allowed"] = replay.cm is not None or window_open
    out["factor"] = _s(_factor(last["a"] if out["n"] is not None else None, r)) if window_open else None
    return out


def _closed(candles: list, step: int, instant_ms: int) -> list:
    """The candles closed at `instant_ms` — a candle still in progress is left aside, never read — through the shared
    guard: contiguous, the last one closed present (`measures.require_closed`)."""
    return ms.require_closed([k for k in candles if k["t"] + step - 1 < instant_ms], step, instant_ms)


def _factor(a, r: Rules):
    """03 M1, the size factor at the instant of the signal: full from `size_factor_full_from_aligned`, half from
    `min_aligned_score`, none below."""
    if a is None:
        return None
    if a >= r("M1", "size_factor_full_from_aligned"):
        return r("M1", "size_factor_full")
    if a >= r("M1", "min_aligned_score"):
        return r("M1", "size_factor_half")
    return None


class _Replay:
    """The reference's 4h closes, one after the other; `cm` the countermove alive, `window` the last window."""

    def __init__(self, daily, four_h, r: Rules):
        self.daily, self.f, self.r = daily, four_h, r
        self.events, self.cm, self.last_cm, self.window, self.last = [], None, None, None, None
        self.search_after = -1                      # 03 M1 rule 4: the next H only on the candles after this index
        self.ha = ms.heikin_ashi(four_h) if four_h else []
        closes = [x["c"] for x in four_h]
        fast, slow = r.n("M1", "turn_ema_fast"), r.n("M1", "turn_ema_slow")
        self.ema_fast = _aligned(ema(closes, fast), fast) if len(closes) >= fast else {}
        self.ema_slow = _aligned(ema(closes, slow), slow) if len(closes) >= slow else {}
        self._big = _big_candles(four_h, r)

    def run(self, instant_ms: int):
        """Every 4h close from the first candle's to `instant_ms`, a missing candle included as a close « not
        evaluable »."""
        if not self.f:
            return
        step, at = self.r.step, {k["t"]: i for i, k in enumerate(self.f)}
        ms.require_closed([self.f[-1]], step, self.f[-1]["t"] + step)
        prev_state, started = None, False
        for slot in range(self.f[0]["t"], instant_ms - step + 1, step):
            t = slot + step
            try:
                state = _background(_closed_by(self.daily, t), self.r)
            except _NOT_EVALUABLE:
                continue
            changed = prev_state is not None and state != prev_state
            prev_state = state
            i, score = at.get(slot), None
            if i is not None:
                try:
                    score = _score(self, i)
                except _NOT_EVALUABLE:
                    score = None
            if score is None:
                if started:
                    self._idle(t, state, changed)
                    self.last = {"t": t, "n": None}
                continue
            started = True
            n, boxes, penalties = score
            a = None if state == RANGE else (n if state == UP else -n)
            self._step(i, t, state, a, changed)
            self.last = {"t": t, "n": n, "a": a, "boxes": boxes, "penalties": penalties}

    def _event(self, t, name, **kw):
        self.events.append({"event": name, "at_ms": t, **{k: _s(v) if isinstance(v, D) else v for k, v in kw.items()}})

    def _close_window(self, t, why):
        self.window.update(closed_ms=t, reason=why)
        self._event(t, "window_closed", reason=why)
        self.search_after = self._index_before(t)

    def _end_cm(self, t, why):
        self.cm.update(ended_ms=t, end_reason=why)
        self._event(t, f"{self.cm['kind']}_ended", reason=why)
        self.cm = None
        self.search_after = self._index_before(t)

    def _index_before(self, t) -> int:
        """The index of the last candle closed at `t`: the next start point is searched after it (03 M1, rule 4)."""
        return max((i for i, k in enumerate(self.f) if k["t"] + self.r.step <= t), default=-1)

    def _timeouts(self, t, changed) -> None:
        """What ends at a close whatever its candle: a background change, the window's six candles, the
        countermove's age."""
        r = self.r
        if self.window is not None and self.window["closed_ms"] is None:
            if t >= self.window["ends_ms"]:
                self._close_window(t, "elapsed")
            elif changed:
                self._close_window(t, "background_changed")
        if self.cm is not None:
            if changed:
                self._end_cm(t, "background_changed")
            elif (t - self.cm["start_ms"]) // r.step >= r.n("M1", "countermove_max_4h_candles"):
                self._end_cm(t, "no_turn_in_time")

    def _idle(self, t, state, changed):
        """A close whose 4h candle is missing or whose score cannot be computed: only the durations and the
        background run."""
        self._timeouts(t, changed)

    def _step(self, i, t, state, a, changed):
        r, f = self.r, self.f
        floor = r("M1", "min_aligned_score")
        was_window = self.window is not None and self.window["closed_ms"] is None
        if was_window:
            # the window open: elapsed, the background changed, or the aligned score fell below the floor
            self._timeouts(t, changed)
            if self.window["closed_ms"] is None and (a is None or a < floor):
                self._close_window(t, "aligned_score_below")
            return
        if self.cm is not None:
            # READING: at one close, a background change first, then the turn, then a close beyond the frozen start
            # point, then the countermove's age
            s = self.cm["s"]
            if changed:
                self._end_cm(t, "background_changed")
                return
            if t > self.cm["start_ms"] and self._turn(i, s) and a is not None and a >= floor:
                self.cm.update(turn_ms=t, ended_ms=t, end_reason="turn")
                self._event(t, "turn", kind=self.cm["kind"])
                self.cm = None
                self.window = {"opened_ms": t, "ends_ms": t + r.n("M1", "window_4h_candles") * r.step,
                               "closed_ms": None, "reason": None}
                self._event(t, "window_opened")
                return
            if _beyond(f[i]["c"], self.cm["start_close"], s):
                self._end_cm(t, "start_point_regained")
                return
            self._timeouts(t, False)
            return
        # no countermove, no window: a new one starts at the first close a full ATR_j against the start point
        s = _side(state)
        if s is None:
            return
        lookback = r.n("M1", "start_point_lookback_days") * r.per_day
        first = max(self.search_after + 1, 0)
        span = [x for x in range(first, i + 1) if f[x]["t"] > f[i]["t"] - lookback * r.step]
        if not span:
            return
        # equal extreme closes: the most recent is the start point (rev. 5, M1-4)
        j = max(span, key=lambda x: (f[x]["c"] * s, x))
        atr = _atr_j(self.daily, t, r)
        if s * (f[j]["c"] - f[i]["c"]) >= r("M1", "countermove_atr_daily") * atr:
            kind = "pullback" if s == LONG else "bounce"
            self.cm = {"kind": kind, "s": s, "side": SIDES[s], "start_ms": t, "start_close": f[j]["c"],
                       "start_candle_ms": f[j]["t"], "atr_j": atr,
                       "threshold": f[j]["c"] - s * r("M1", "countermove_atr_daily") * atr,
                       "ended_ms": None, "end_reason": None, "turn_ms": None}
            self.last_cm = self.cm
            self._event(t, f"{kind}_started", start_close=f[j]["c"], start_candle_ms=f[j]["t"], atr_j=atr)

    def _turn(self, i: int, s: int) -> bool:
        """The fast EMA crosses the slow one at close `i`, in the direction `s` (03 M1, « Retournement »): the two
        closes consecutive."""
        if i - 1 not in self.ema_slow or i - 1 not in self.ema_fast:
            return False
        if self.f[i]["t"] - self.f[i - 1]["t"] != self.r.step:
            return False
        before = self.ema_fast[i - 1] - self.ema_slow[i - 1]
        now = self.ema_fast[i] - self.ema_slow[i]
        return s * before <= 0 < s * now



def _aligned(series: list, n: int) -> dict:
    """`ema`'s series is aligned on `closes[n − 1:]`: {candle index: value}."""
    return {n - 1 + k: v for k, v in enumerate(series)}


def _background(daily: list, r: Rules) -> str:
    """03 M1, « État de fond », at the last daily close: above the three SMAs Up, below the three Down, else Range."""
    side = _sma_side(daily, r.n("M1", "background_sma_days"))
    return {LONG: UP, SHORT: DOWN}.get(side, RANGE)


def _big_candles(f: list, r: Rules) -> list:
    """For each 4h candle: None, or the index of the first later candle whose close retraces half of it (03 rev. 5,
    M1-6) — a candle is big when its range exceeds `big_candle_range_multiple` times the mean range of the
    `big_candle_average_period` candles before it; retraced when a later close passes its middle (below for a green
    one, above for a red one), the middle at `big_candle_defended_retrace` of its range. A doji has no colour: never
    retraced, and its box is 0."""
    period, mult = r.n("M1", "big_candle_average_period"), r("M1", "big_candle_range_multiple")
    frac = r("M1", "big_candle_defended_retrace")
    out = []
    for j, k in enumerate(f):
        if j < period:
            out.append(None)
            continue
        mean = sum((x["h"] - x["l"] for x in f[j - period:j]), D(0)) / period
        if not k["h"] - k["l"] > mult * mean:
            out.append(None)
            continue
        colour = _green(k)
        mid = k["l"] + frac * (k["h"] - k["l"])
        hit = len(f)
        for m in range(j + 1, len(f)):
            if colour and _beyond(mid, f[m]["c"], colour):
                hit = m
                break
        out.append(hit)
    return out


def _score(rp: _Replay, i: int) -> tuple:
    """03 M1, « Note de court terme », at the 4h close of candle `i`: seven boxes of +1, −1 or 0, then two penalties
    each moving the score one point toward zero. ATR_j is the one known at this close (03 rev. 5, M1-9)."""
    r, f = rp.r, rp.f
    look = r.n("M1", "score_lookback_4h_candles")
    if i < look:
        raise ms.TooShort(f"the score reads {look + 1} 4h candles")
    if f[i]["t"] - f[i - look]["t"] != look * r.step:
        raise ms.Gap("a 4h candle is missing among the score's")
    t = f[i]["t"] + r.step
    win = f[i - look + 1:i + 1]
    atr = _atr_j(rp.daily, t, r)
    boxes = {}
    move = f[i]["c"] - f[i - look]["c"]
    edge = r("M1", "net_move_atr_daily") * atr
    boxes["net_move"] = 1 if move > edge else -1 if move < -edge else 0
    # the pivots known on the 4h candles of the last `start_point_lookback_days` days (03 rev. 5, M1-5)
    side_n = r.n("M1", "pivot_side_candles")
    span = [k for k in f[max(0, i - r.n("M1", "start_point_lookback_days") * r.per_day + 1):i + 1]
            if k["t"] > f[i]["t"] - r.n("M1", "start_point_lookback_days") * DAY]
    lows = [p for _, p in ms.pivots(span, side_n, "low")][-2:]
    highs = [p for _, p in ms.pivots(span, side_n, "high")][-2:]
    box = 0
    if len(lows) == 2 and len(highs) == 2:
        rising_lows, falling_highs = lows[1] > lows[0], highs[1] < highs[0]
        if rising_lows and not falling_highs:
            box = 1
        elif falling_highs and not rising_lows:
            box = -1
    boxes["pivots"] = box
    lower = sum((min(k["o"], k["c"]) - k["l"] for k in win), D(0))
    upper = sum((k["h"] - max(k["o"], k["c"]) for k in win), D(0))
    boxes["wicks"] = 1 if lower > upper else -1 if lower < upper else 0
    nh = r.n("M1", "heikin_ashi_candles")
    colours = {_green(k) for k in rp.ha[i - nh + 1:i + 1]}
    boxes["heikin_ashi"] = colours.pop() if len(colours) == 1 else 0
    boxes["big_candle"] = 0
    for j in range(i, -1, -1):                        # the last big candle: its colour unless retraced by half since
        if rp._big[j] is not None:
            boxes["big_candle"] = _green(f[j]) if rp._big[j] > i else 0
            break
    green = [k["v"] for k in win if _green(k) > 0]
    red = [k["v"] for k in win if _green(k) < 0]
    box = 0
    if green and red:                                 # without a green or a red candle: 0 (03 rev. 5, M1-7)
        g, rd = sum(green, D(0)) / len(green), sum(red, D(0)) / len(red)
        box = 1 if g > rd else -1 if g < rd else 0
    boxes["volume"] = box
    ns = r.n("M1", "stacked_candles")
    last = f[i - ns + 1:i + 1]
    colours = {_green(k) for k in last}
    box = 0
    if len(colours) == 1 and 0 not in colours:
        limit = r("M1", "stacked_body_overlap_max")
        if all(_body_overlap(a, b) < limit * _smaller_body(a, b) for a, b in zip(last, last[1:])):
            box = colours.pop()
    boxes["stacked"] = box
    n = sum(boxes.values())
    penalties = {}
    rng = max(k["h"] for k in win) - min(k["l"] for k in win)
    penalties["compression"] = rng <= r("M1", "penalty_compression_range_atr_daily") * atr
    days = _closed_by(rp.daily, t)
    med_n = r.n("M1", "penalty_volume_median_days")
    if len(days) < med_n + 1:
        raise ms.TooShort(f"the volume penalty reads {med_n + 1} daily candles")
    median = _median([k["v"] for k in days[-1 - med_n:-1]])
    penalties["volume"] = days[-1]["v"] < r("M1", "penalty_volume_ratio") * median
    for hit in penalties.values():
        if hit and n:
            n -= 1 if n > 0 else -1
    return n, boxes, penalties


def _body_overlap(a: dict, b: dict) -> D:
    """The height two consecutive bodies share."""
    lo_a, hi_a = sorted((a["o"], a["c"]))
    lo_b, hi_b = sorted((b["o"], b["c"]))
    return max(min(hi_a, hi_b) - max(lo_a, lo_b), D(0))


def _smaller_body(a: dict, b: dict) -> D:
    """03 rev. 5, M1-8: the overlap is measured against the smaller of the two bodies."""
    return min(abs(a["c"] - a["o"]), abs(b["c"] - b["o"]))


def _median(xs: list) -> D:
    xs = sorted(xs)
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


# == M2 · SELECTION ===================================================================================================

def selection(asset: dict, market_out: dict, rules, instant_ms: int, *, reference: "dict | None" = None) -> dict:
    """M2 for one asset at the 4h close `instant_ms`, in the direction its reference's market allows.

    `asset`: `{coin, daily, four_h, volume_24h_usd, volume_x_24h, levels}` — the 24h volume in dollars and the
    product's Volume × over 24 hours (03, conventions), both read at the last daily close by the caller; `levels`
    the daily levels (`daily_levels`) — a missing value is « not evaluable ». `reference`: `{daily, four_h}` of the
    reference in relative-strength mode; unused in absolute-trend, where the asset is its own reference."""
    r = _rules(rules)
    mode = market_out["mode"]
    out = r.identity(mode=mode, kind="selection", instant_ms=instant_ms)
    out.update(coin=asset["coin"], reference=market_out.get("reference"), side=None, s=None, status=NOT_EVALUABLE,
               box=None, reason=None, boxes=[], bonuses={}, bonus_count=0, countermove_rs=None, background_rs=None,
               volume_x=_s(asset.get("volume_x_24h")))
    if market_out["state"] == NOT_EVALUABLE:
        out["reason"] = "the reference's market is not evaluable"
        return out
    s = _side(market_out["state"])
    if s is None:
        out.update(status=EMPTY, reason="range: no direction")
        return out
    if not market_out["plans_allowed"]:
        out.update(status=EMPTY, reason="no countermove and no window open")
        return out
    out.update(side=SIDES[s], s=s)
    try:
        daily = _closed(asset["daily"], DAY, instant_ms)
        four_h = _closed(asset["four_h"], r.step, instant_ms)
    except _NOT_EVALUABLE as exc:
        out["reason"] = str(exc)
        return out
    ctx = {"r": r, "s": s, "daily": daily, "four_h": four_h, "asset": asset, "market": market_out,
           "reference": reference, "instant": instant_ms, "mode": mode}
    for name in BOXES:
        try:
            result, value = _BOX[name](ctx)
        except _NOT_EVALUABLE as exc:
            out["boxes"].append({"box": name, "result": NOT_EVALUABLE, "reason": str(exc)})
            out.update(status=NOT_EVALUABLE, box=name, reason=str(exc))
            break
        out["boxes"].append({"box": name, "result": result, "value": value})
        if result == FAIL:
            out.update(status=LEFT_OUT, box=name)
            break
    else:
        out["status"] = KEPT
    out["countermove_rs"] = _s(ctx.get("countermove_rs"))
    out["background_rs"] = _s(ctx.get("background_rs"))
    for name in BONUSES:
        try:
            out["bonuses"][name] = bool(_BONUS[name](ctx))
        except _NOT_EVALUABLE:
            out["bonuses"][name] = None                # not evaluable: never counted
    out["bonus_count"] = sum(1 for v in out["bonuses"].values() if v)
    return out


def _box_liquid(c):
    v = c["asset"].get("volume_24h_usd")
    if v is None:
        raise _Missing("no 24h volume")
    return (PASS if D(str(v)) >= c["r"]("M2", "liquidity_min_volume_24h_usd") else FAIL), _s(v)


def _box_history(c):
    n = len(c["daily"])
    return (PASS if n >= c["r"].n("M2", "history_min_daily_candles") else FAIL), n


def _box_right_side(c):
    side = _sma_side(c["daily"], c["r"].n("M2", "side_sma_days"))
    return (PASS if side == c["s"] else FAIL), side


def _box_orderly_daily(c):
    r, s = c["r"], c["s"]
    n = r.n("M2", "heikin_ashi_daily_candles")
    ha = ms.heikin_ashi(c["daily"])[-n:]
    if len(ha) < n:
        raise ms.TooShort("Heikin-Ashi daily candles")
    # a green candle with a flat base has no lower shadow (its low is its open); a red one with a flat top, no upper
    flat = all(_green(k) == s and (k["l"] == k["o"] if s == LONG else k["h"] == k["o"]) for k in ha)
    overlap = ms.overlap_mean(c["daily"], r.n("M2", "overlap_lookback_daily_candles"))
    ok = flat and overlap <= r("M2", "overlap_max")
    return (PASS if ok else FAIL), {"heikin_ashi": flat, "overlap": _s(overlap)}


def _box_not_extended(c):
    r, s, daily = c["r"], c["s"], c["daily"]
    ema8 = ms.ema_last(daily, r.n("M2", "extension_ema_days"))
    atr = _atr_j(daily, c["instant"], r)
    gap = s * (daily[-1]["c"] - ema8)
    return (PASS if gap <= r("M2", "extension_max_atr_daily") * atr else FAIL), _s(gap / atr)


def _box_held_or_gave(c):
    if c["mode"] == AT:
        return NA, None
    r, s, ref = c["r"], c["s"], c["reference"]
    if not ref:
        raise _Missing("no reference candles")
    cm = c["market"].get("countermove")
    if not cm:
        raise _Missing("no countermove")
    rdaily = _closed(ref["daily"], DAY, c["instant"])
    rfour = _closed(ref["four_h"], r.step, c["instant"])
    d = cm["start_candle_ms"]
    f = cm["turn_ms"] - r.step if cm.get("turn_ms") else c["four_h"][-1]["t"]
    count = (f - d) // r.step
    if count < r.n("M2", "countermove_rs_min_4h_candles"):
        raise ms.NotEvaluable(f"the countermove's window counts {count} 4h candles")
    cm_rs = ms.relative_strength(c["four_h"], rfour, d, f, r.n("conventions", "atr_4h_period"))
    c["countermove_rs"] = cm_rs
    n_days, avg = r.n("M2", "background_rs_daily_candles"), r.n("M2", "background_rs_average_of")
    daily = c["daily"]
    if len(daily) < n_days + avg:
        raise ms.TooShort("background relative strength")
    values = []
    for k in range(avg):
        f_i = len(daily) - 1 - k
        values.append(ms.relative_strength(daily, rdaily, daily[f_i - n_days]["t"], daily[f_i]["t"],
                                           r.n("conventions", "atr_daily_period")))
    bg = sum(values, D(0)) / avg
    c["background_rs"] = bg
    ok = s * cm_rs > 0 and s * bg > 0
    return (PASS if ok else FAIL), {"countermove_rs": _s(cm_rs), "background_rs": _s(bg)}


def _box_volume(c):
    v = c["asset"].get("volume_x_24h")
    if v is None:
        raise _Missing("no Volume × over 24 hours")
    return (PASS if D(str(v)) >= c["r"]("M2", "volume_x_min") else FAIL), _s(v)


def _levels_of(c) -> list:
    lv = c["asset"].get("levels")
    if lv is None:
        raise _Missing("no daily levels")
    return [D(str(x)) for x in lv]


def _box_room(c):
    r, s, daily = c["r"], c["s"], c["daily"]
    close = daily[-1]["c"]
    # the all-time extreme beyond the close is a level like the others; no level beyond it: all the room (03 rev. 5,
    # M2-3)
    ahead = [x for x in _levels_of(c) + [_extreme(daily, s)] if _beyond(x, close, s)]
    if not ahead:
        return PASS, None
    nxt = min(ahead) if s == LONG else max(ahead)
    atr = _atr_j(daily, c["instant"], r)
    room = s * (nxt - close)
    return (PASS if room >= r("M2", "room_min_atr_daily") * atr else FAIL), _s(room / atr)


_BOX = {"liquid": _box_liquid, "history": _box_history, "right_side": _box_right_side,
        "orderly_daily": _box_orderly_daily, "not_extended": _box_not_extended, "held_or_gave": _box_held_or_gave,
        "volume": _box_volume, "room": _box_room}


def _extreme(daily: list, s: int) -> D:
    """The all-time high (low, for a short): of the daily candles Hyperliquid serves (03 rev. 5, M5-3)."""
    return max(k["h"] for k in daily) if s == LONG else min(k["l"] for k in daily)


def _bonus_record(c):
    r, s, daily = c["r"], c["s"], c["daily"]
    atr = _atr_j(daily, c["instant"], r)
    return s * (_extreme(daily, s) - daily[-1]["c"]) < r("M2", "bonus_record_atr_daily") * atr


def _bonus_daily_event(c):
    return bool(_daily_events(c["daily"], c["s"], c["r"]))


def _compression(four_h: list, daily: list, r: Rules) -> "list | None":
    """The last `compression_4h_candles` 4h candles when their range is within `compression_range_atr_daily` ATR_j
    (known at their last close, as M1's compression penalty: 03 rev. 5, M1-9), else None."""
    n = r.n("M2", "compression_4h_candles")
    if len(four_h) < n:
        raise ms.TooShort(f"compression reads {n} 4h candles")
    win = four_h[-n:]
    rng = max(k["h"] for k in win) - min(k["l"] for k in win)
    atr = _atr_j(daily, win[-1]["t"] + r.step, r)
    return win if rng <= r("M2", "compression_range_atr_daily") * atr else None


def _bonus_compression(c):
    return _compression(c["four_h"], c["daily"], c["r"]) is not None


def _bonus_continuation(c):
    r, s = c["r"], c["s"]
    n = r.n("M2", "bonus_continuation_heikin_ashi_daily_candles")
    ha = ms.heikin_ashi(c["daily"])[-n:]
    return len(ha) == n and all(_green(k) == s for k in ha)


_BONUS = {"record": _bonus_record, "daily_event": _bonus_daily_event, "compression": _bonus_compression,
          "continuation": _bonus_continuation}


def _daily_events(daily: list, s: int, r: Rules) -> list:
    """03 M2 bonus « Événement journalier » and M3 « Cassure récente »: on each of the last
    `bonus_event_lookback_daily_candles` closed daily candles, a close beyond the extreme of the
    `bonus_event_high_low_days` days before it, or an SMA regained (lost, for a short): the previous close strictly
    on the other side, this one strictly beyond (03 rev. 5, M3-3) — `[(index, broken level, (event, days))]`, one per
    day, the latest first. On a day with both, the extreme of the days before is the broken level (M3-2); with two
    SMAs and no extreme, READING: the shortest SMA. An event whose history is too short is not one."""
    look, n50 = r.n("M2", "bonus_event_lookback_daily_candles"), r.n("M2", "bonus_event_high_low_days")
    out = []
    for back in range(look):
        i = len(daily) - 1 - back
        if i < 1:
            break
        upto = daily[:i + 1]
        c = upto[-1]["c"]
        found = []
        try:
            ext = ms.high_before(upto, n50) if s == LONG else ms.low_before(upto, n50)
            if _beyond(c, ext, s):
                found.append((i, ext, ("extreme", n50)))
        except ms.TooShort:
            pass
        for p in r.n("M2", "bonus_event_sma_days"):
            try:
                now, before = ms.sma_last(upto, p), ms.sma_last(upto[:-1], p)
            except ms.TooShort:
                continue
            if _beyond(c, now, s) and _beyond(before, upto[-2]["c"], s):
                found.append((i, now, ("sma", p)))
        if found:
            out.append(found[0])
    return out


# == M3 · CONFIGURATION AND LEVEL =====================================================================================

def levels(asset: dict, selected: dict, rules, instant_ms: int) -> dict:
    """M3 for one kept asset at the 4h close `instant_ms`: its setup and its levels `N` and `I`, computed on the
    candles closed up to `instant_ms` included, for the next close only. Compression first; else a recent breakout
    that holds; else no level — the asset stays kept, without a plan."""
    r = _rules(rules)
    out = r.identity(mode=selected["mode"], kind="selection", instant_ms=instant_ms)
    out.update(coin=selected["coin"], side=selected["side"], s=selected["s"], status=NOT_EVALUABLE, N=None, I=None,
               breakout_day_ms=None, broken_level=None, breakout_event=None, reason=None, selection=selected)
    if selected["status"] != KEPT:
        out.update(status=selected["status"], reason="not kept by the selection")
        return out
    s = selected["s"]
    try:
        daily = _closed(asset["daily"], DAY, instant_ms)
        four_h = _closed(asset["four_h"], r.step, instant_ms)
        win = _compression(four_h, daily, r)
        if win is not None:
            hi, lo = max(k["h"] for k in win), min(k["l"] for k in win)
            out.update(status="level", setup_id=COMPRESSION, N=_s(hi if s == LONG else lo),
                       I=_s(lo if s == LONG else hi))
            return out
        last = four_h[-1]
        frac = r("M3", "breakout_invalidation_daily_candle_fraction")
        events = _daily_events(daily, s, r)
        if events:                                      # the most recent breakout is the breakout candle (M3-1)
            i, broken, event = events[0]
            if _beyond(last["c"], broken, s):
                k = daily[i]
                out.update(status="level", setup_id=BREAKOUT, N=_s(last["h"] if s == LONG else last["l"]),
                           I=_s(k["l"] + frac * (k["h"] - k["l"])), breakout_day_ms=k["t"], broken_level=_s(broken),
                           breakout_event={"event": event[0], "days": event[1]})
                return out
    except _NOT_EVALUABLE as exc:
        out["reason"] = str(exc)
        return out
    out.update(status="no_level", reason="neither a compression nor a recent breakout that holds")
    return out


# == M4 · RANKING AND CHOICE ==========================================================================================

def ranking(levelled: list, rules, instant_ms: int, *, volume_x_4h: dict) -> list:
    """M4 for one universe at the 4h close `instant_ms`: each kept asset with a level gets its rank (1 + its bonuses,
    a count, never a probability), its order, and « ready » (one of the `ready_max_per_universe` places), « rank 1 »
    or « list full » — a place is a plan: a kept asset without a level takes none and is not ranked, listed last as
    « without plan » (03 rev. 5, M4-1). Equal `s × FR`: the name decides (M4-5). Longs and shorts
    share the places. Ties: first the assets with a countermove relative strength, by `s × FR` decreasing; then by
    the 4h Volume × at this close (`volume_x_4h`, {coin: value}: 03 rev. 5, M4-3) decreasing, a missing one last;
    then the market's name as Hyperliquid writes it, by code points (M4-4). The daily debit, « portfolio full » and
    « already held » are the trigger's, at the signal (M4-2: lot C4)."""
    r = _rules(rules)
    kept = [x for x in levelled if x["selection"]["status"] == KEPT]
    placed = [x for x in kept if x["status"] == "level"]

    def key(x):
        sel = x["selection"]
        fr = sel.get("countermove_rs")
        if sel["mode"] == RS and fr is not None:
            return (0, -(sel["s"] * D(fr)), 0, D(0), x["coin"])
        vx = volume_x_4h.get(x["coin"])
        return (1, D(0), vx is None, -D(str(vx)) if vx is not None else D(0), x["coin"])

    rank = {id(x): 1 + x["selection"]["bonus_count"] for x in placed}
    ordered = sorted(placed, key=lambda x: (-rank[id(x)], key(x)))
    out, ready = [], 0
    for x in ordered:
        row = r.identity(mode=x["mode"], kind="selection", instant_ms=instant_ms, setup_id=x.get("setup_id"))
        row.update(coin=x["coin"], side=x["side"], s=x["s"], rank=rank[id(x)], status=None, position=None,
                   volume_x_4h=_s(volume_x_4h.get(x["coin"])), levelled=x)
        if rank[id(x)] < r.n("M4", "min_presented_rank"):
            row["status"] = "rank_1"
        elif ready >= r.n("M4", "ready_max_per_universe"):
            row["status"] = "list_full"
        else:
            ready += 1
            row.update(status="ready", position=ready)
        out.append(row)
    for x in sorted((x for x in kept if x["status"] != "level"), key=lambda x: x["coin"]):
        row = r.identity(mode=x["mode"], kind="selection", instant_ms=instant_ms)
        row.update(coin=x["coin"], side=x["side"], s=x["s"], rank=None, status="without_plan", position=None,
                   volume_x_4h=_s(volume_x_4h.get(x["coin"])), levelled=x)
        out.append(row)
    return out



# == M5 · PLAN ========================================================================================================

def planning(levelled: dict, market_out: dict, rules, instant_ms: int, *, daily: list, four_h: list, levels: list,
             tick, armed: "dict | None" = None) -> dict:
    """M5 for one asset at the 4h close `instant_ms`, from its M3 output (or its M4 row, which carries it) and its
    reference's market: the entry bound `E`, the stop `P`, the first target `C`, the planned risk and gain per unit and
    the break-even rate — or refused with its reason. `tick` is the market's price step; `daily` and `four_h` its
    candles; `levels` its daily levels. `armed`: the plan armed at an earlier close — its `I` stays frozen (03 M3),
    and it is cancelled at a close where 03 M5 says so."""
    r = _rules(rules)
    lv = levelled.get("levelled", levelled)
    sel = lv["selection"]
    setup = lv.get("setup_id") or (armed or {}).get("setup_id")
    out = r.identity(mode=sel["mode"], kind="plan" if setup else "selection", instant_ms=instant_ms, setup_id=setup)
    out.update(coin=sel["coin"], side=sel["side"], s=sel["s"], status=NOT_EVALUABLE, reason=None, N=None, I=None,
               E=None, P=None, C=None, target_from=None, risk=None, gain=None, breakeven=None)
    if armed is not None:
        why = _cancel(lv, market_out, armed, r, instant_ms, four_h)
        if why == NOT_EVALUABLE:
            out.update(status="not_verified", reason="an input is missing: the armed plan stands, not verified")
            return out
        if why:
            out.update(kind="cancel", status="cancelled", reason=why, side=armed["side"], s=armed["s"],
                       I=armed["I"])
            return out
    if lv["status"] != "level":
        out.update(status="no_plan" if lv["status"] == "no_level" else lv["status"],
                   reason=lv.get("reason") or "no level")
        return out
    s = lv["s"]
    try:
        daily = _closed(daily, DAY, instant_ms)
        if tick is None:
            raise _Missing("no price step")
        if levels is None:
            raise _Missing("no daily levels")
        tick = D(str(tick))
        N = D(lv["N"])
        I = D(armed["I"]) if armed is not None else D(lv["I"])
        atr = _atr_j(daily, instant_ms, r)
        E = N + s * r("M5", "entry_bound_atr_daily") * atr
        P = I - s * r("M5", "stop_offset_price_steps") * tick
        # the next daily level strictly beyond E, the all-time extreme included (03 rev. 5, M5-1, M2-3, M5-3)
        lvls = [x for x in (D(str(x)) for x in levels) if _beyond(x, E, s)]
        extreme = _extreme(daily, s)
        ahead = lvls + ([extreme] if _beyond(extreme, E, s) else [])
        if ahead:
            C = min(ahead) if s == LONG else max(ahead)
            source = "daily_level" if C in lvls else "all_time_extreme"
        else:
            C, source = E + s * r("M5", "target_fallback_atr_daily") * atr, "fallback_atr"
    except _NOT_EVALUABLE as exc:
        out["reason"] = str(exc)
        return out
    risk, gain = s * (E - P), s * (C - E)
    out.update(N=_s(N), I=_s(I), E=_s(E), P=_s(P), C=_s(C), target_from=source, risk=_s(risk), gain=_s(gain))
    if risk <= 0:
        out.update(status="refused", reason="risk_not_positive")
    elif gain < r("M5", "min_reward_to_risk") * risk:
        out.update(status="refused", reason="gain_below_half_risk")
    else:
        out.update(status="planned", breakeven=_s(risk / (risk + gain)))
    return out


def _cancel(lv: dict, market_out: dict, armed: dict, r: Rules, instant_ms: int, four_h: list) -> "str | None":
    """03 M5, an armed plan cancelled at this close: the reason; None when it stands; « not evaluable » when an input
    is missing — never a cancellation for that sole motive (03, « Cas limites »). READING: when several hold at one
    close, the first in this order is the reason."""
    sel = lv["selection"]
    if market_out["state"] == NOT_EVALUABLE:
        return NOT_EVALUABLE
    if _side(market_out["state"]) != armed["s"]:
        return "background_changed"
    if not market_out["plans_allowed"]:
        return "window_closed" if market_out.get("window") else "countermove_ended"
    if sel["status"] == LEFT_OUT:
        return f"box_failed:{sel['box']}"
    if sel["status"] != KEPT:
        return NOT_EVALUABLE
    try:
        closed = _closed(four_h, r.step, instant_ms)
    except _NOT_EVALUABLE:
        return NOT_EVALUABLE
    if not closed:
        return NOT_EVALUABLE
    last = closed[-1]
    if _beyond(D(armed["I"]), last["c"], armed["s"]):
        return "closed_beyond_invalidation"
    if lv["status"] == "no_level":
        return "no_more_level"
    if lv["status"] != "level":
        return NOT_EVALUABLE
    return None
