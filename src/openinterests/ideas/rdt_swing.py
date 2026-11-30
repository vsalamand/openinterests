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
  progress at `instant_ms` is left aside, never read;
- A HOLE COUNTS ONLY FOR WHAT READS IT (rev. 5, M1-12, M1-13): a short measure — Wilder's ATR 14, a box over 12 4h
  candles, a window of a few daily candles, the last close — reads its candles through `measures.require_closed`
  (contiguous, the last one closed present) and is « not evaluable » when one of them is missing; the long averages
  (SMA 50, 100, 200, the EMAs) run on the candles present, in order; Wilder's ATR runs on the contiguous candles that
  end at the close judged. A missing input is « not evaluable », never a pass nor a fail;
- `s = +1` for a long, `s = −1` for a short; each rule is written once, for both sides, by `s` (03, « Les deux
  sens, règle par règle »);
- in absolute-trend mode the comparison rules are « not applicable »: never computed, never a pass, never zero (the
  M2 box « held / gave », its two relative strengths, M4's tie-break by the countermove's relative strength);
- an output is a plain JSON-safe dict (numbers as Decimal strings) carrying its identity — `system_id`, `version`,
  `sha256`, `setup_id` (null before M3), `mode`, `kind`, `close_ms` — so that lots C4 and C5 write it to the registry
  (`ideas/registry.py`) unchanged. Nothing here writes the registry or schedules anything.
"""
from __future__ import annotations

import re
from bisect import bisect_right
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


# -- the candles: what is present, and what a short measure reads (rev. 5, M1-12, M1-13) ------------------------------

def _present(candles: list, step: int, instant_ms: int) -> list:
    """The candles closed at `instant_ms`, a candle in progress left aside; in order and on the series' grid (a
    candle repeated, out of order or off the grid is refused: `measures.Gap`). Holes are kept as holes."""
    out = [k for k in candles if k["t"] + step - 1 < instant_ms]
    for a, b in zip(out, out[1:]):
        if b["t"] <= a["t"] or (b["t"] - a["t"]) % step:
            raise ms.Gap(f"candle {b['t']} after {a['t']}: the series is not on its {step} ms grid")
    return out


def _upto(present: list, step: int, at_ms: int) -> list:
    """The present candles closed at `at_ms` (in order: a bisection)."""
    return present[:bisect_right(present, at_ms - step, key=lambda k: k["t"])]


def _run(present: list, step: int, at_ms: int, n: int) -> list:
    """THE `n` CANDLES A SHORT MEASURE READS AT `at_ms`: the last `n` closed then, contiguous, the last one the last
    candle closed at `at_ms` — through the shared guard (`measures.require_closed`); else « not evaluable »."""
    window = _upto(present, step, at_ms)[-n:]
    if len(window) < n:
        raise ms.TooShort(f"{len(window)} candles, {n} needed")
    return ms.require_closed(window, step, at_ms)


def _tail(present: list, step: int, at_ms: int) -> list:
    """The contiguous candles that end with the last one closed at `at_ms` (that one present): what Wilder's ATR
    reads — a hole before them is read by no short measure at this close."""
    upto = _upto(present, step, at_ms)
    ms.require_closed(upto[-1:], step, at_ms)
    first = len(upto) - 1
    while first > 0 and upto[first]["t"] - upto[first - 1]["t"] == step:
        first -= 1
    return upto[first:]


def _atr_j(daily: list, at_ms: int, r: Rules) -> D:
    """ATR_j known at `at_ms`: Wilder over the `atr_daily_period` daily candles closed then (rev. 5, M1-9)."""
    atr = ms.atr_last(_tail(daily, DAY, at_ms), r.n("conventions", "atr_daily_period"))
    if atr == 0:
        raise ms.NotEvaluable("ATR_j is 0")
    return atr


def _sma_side(daily: list, at_ms: int, periods: list) -> int:
    """+1 when the last close at `at_ms` is above every SMA (on the present closes, M1-13), −1 below every one, 0
    otherwise."""
    close = _run(daily, DAY, at_ms, 1)[0]["c"]
    upto = _upto(daily, DAY, at_ms)
    smas = [ms.sma_last(upto, p) for p in periods]
    if all(close > x for x in smas):
        return LONG
    if all(close < x for x in smas):
        return SHORT
    return 0


def _green(k) -> int:
    return 1 if k["c"] > k["o"] else -1 if k["c"] < k["o"] else 0


def _beyond(x, level, s: int) -> bool:
    """`x` strictly beyond `level` in the direction `s`."""
    return x > level if s == LONG else x < level


def _extreme(daily: list, s: int) -> D:
    """The all-time high (low, for a short): of the daily candles Hyperliquid serves (03 rev. 5, M5-3)."""
    if not daily:
        raise ms.TooShort("no daily candle")
    return max(k["h"] for k in daily) if s == LONG else min(k["l"] for k in daily)


# == M1 · MARKET ======================================================================================================

def market(daily: list, four_h: list, rules, instant_ms: int, *, mode: str, reference: str,
           prior: "dict | None" = None) -> dict:
    """M1 for one reference (in absolute-trend, the asset itself): the background state, the score `n` and the aligned
    score `a`, the countermove and the window, the size factor — at the 4h close `instant_ms`.

    THE STATE OF M1 IS CARRIED BY THE REGISTRY (rev. 5, M1-14): Hyperliquid serves a sliding window of candles, so no
    replay has a fixed anchor. `prior` is this reference's market output at an earlier close, read back from the
    registry: its `carry` (the countermove alive or last, its frozen start point and ATR_j, the window, the point after
    which the next start point is searched, the last background) is continued over the closes since. Without a prior
    — the first close of a version — the state is computed from the history given. The output's `carry` is the next
    close's prior: JSON-safe, written to the registry with the rest. A close « not evaluable » keeps the prior's carry
    unchanged, so the next close resumes from it.

    The 4h candles given must cover the start point's lookback (`start_point_lookback_days`) before the first close
    computed; else the countermove and the window are « not evaluable » (`countermove_evaluable` false: never « no
    countermove », M2-10). A daily history shorter than the longest background SMA makes the whole market « not
    evaluable ».

    A MISSING CANDLE makes « not evaluable » only the measures that read it (M1-12, M1-15): the score (and so the turn
    and the window's early close by `a`) at the closes where a box reads it; the transitions that read no score — a
    close beyond the frozen start point, a countermove's start, its 60 candles, a background change — are judged at
    every close present; the durations run on (03, « Cas limites »; M1-3). No countermove starts at a close whose
    background cannot be computed (M2-8). The window covers the turn's close and the five after it (M1-2)."""
    r = _rules(rules)
    out = r.identity(mode=mode, kind="market", instant_ms=instant_ms)
    out.update(reference=reference, state=NOT_EVALUABLE, n=None, a=None, boxes=None, penalties=None,
               countermove=None, last_countermove=None, window=None, window_open=False, plans_allowed=False,
               countermove_evaluable=False, factor=None, events=[], reason=None, carry=None)
    carried = None
    if prior is not None:
        if (prior.get("sha256"), prior.get("reference"), prior.get("mode")) != (r.doc["sha256"], reference, mode):
            raise ValueError("a prior state is this reference's market output under the same version and mode")
        carried = prior.get("carry")
        if carried is not None and carried["close_ms"] >= instant_ms:
            raise ValueError(f"the prior state is at {carried['close_ms']}, not before {instant_ms}")
        out["carry"] = carried                       # until this close is computed, the state stays the prior's
    try:
        daily = _present(daily, DAY, instant_ms)
        four_h = _present(four_h, r.step, instant_ms)
        state = _background(daily, instant_ms, r)
    except _NOT_EVALUABLE as exc:
        out["reason"] = str(exc)
        return out
    out["state"] = state
    lookback = r.n("M1", "start_point_lookback_days") * r.per_day
    first = carried["close_ms"] if carried else (four_h[0]["t"] if four_h else instant_ms)
    covered = bool(four_h) and (four_h[0]["t"] <= first - (lookback - 1) * r.step if carried else
                                (instant_ms - four_h[0]["t"]) // r.step >= lookback)
    if not covered:
        out["reason"] = (f"the 4h history given does not cover the {lookback} candles the start point reads: the "
                         "countermove and the window are not evaluable")
        return out
    try:
        replay = _Replay(daily, four_h, r, carried)
        replay.run(first, instant_ms)
    except _NOT_EVALUABLE as exc:
        out["reason"] = str(exc)
        return out
    out.update(events=replay.events, countermove_evaluable=True, carry=replay.carry(instant_ms))
    last = replay.last
    scored = last is not None and last["t"] == instant_ms and last["n"] is not None
    if scored:
        out.update(n=last["n"], a=_s(last["a"]), boxes=last["boxes"], penalties=last["penalties"])
    else:
        out["reason"] = "the score is not evaluable at this close"
    cm = replay.last_cm
    window_open = replay.window is not None and replay.window["closed_ms"] is None
    if cm is not None:
        shown = _json_cm(cm)
        if cm["ended_ms"] is None or cm["ended_ms"] == instant_ms or (window_open and cm["turn_ms"]):
            out["countermove"] = shown
        else:
            out["last_countermove"] = shown
    if replay.window is not None:
        out["window"] = dict(replay.window)
    out["window_open"] = window_open
    out["plans_allowed"] = replay.cm is not None or window_open
    out["factor"] = _s(_factor(last["a"] if scored else None, r)) if window_open else None
    return out


def _json_cm(cm: dict) -> dict:
    return {k: (_s(v) if isinstance(v, D) else v) for k, v in cm.items()}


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


def _background(daily: list, at_ms: int, r: Rules) -> str:
    """03 M1, « État de fond », at the last daily close at `at_ms`: above the three SMAs Up, below the three Down,
    else Range."""
    side = _sma_side(daily, at_ms, r.n("M1", "background_sma_days"))
    return {LONG: UP, SHORT: DOWN}.get(side, RANGE)


_CM_DECIMALS = ("start_close", "atr_j", "threshold")


class _Replay:
    """The reference's 4h closes, one after the other, on the present candles (`f`); `cm` the countermove alive,
    `last_cm` the last one, `window` the last window, `search_from` the opening from which the next start point is
    searched (03 M1, rule 4), `prev_state` the last background judged — together, the carried state."""

    def __init__(self, daily, four_h, r: Rules, carried: "dict | None"):
        self.daily, self.f, self.r = daily, four_h, r
        self.events, self.cm, self.last_cm, self.window, self.last = [], None, None, None, None
        self.search_from, self.prev_state = None, None
        if carried:
            if carried.get("countermove"):
                self.last_cm = {k: (D(v) if k in _CM_DECIMALS and v is not None else v)
                                for k, v in carried["countermove"].items()}
                self.cm = self.last_cm if carried["countermove_alive"] else None
            self.window = dict(carried["window"]) if carried.get("window") else None
            self.search_from, self.prev_state = carried["search_from_ms"], carried["prev_state"]
        self.ha = ms.heikin_ashi(four_h)
        closes = [x["c"] for x in four_h]           # the EMAs on the closes present, in order (M1-12)
        fast, slow = r.n("M1", "turn_ema_fast"), r.n("M1", "turn_ema_slow")
        self.ema_fast = _aligned(ema(closes, fast), fast) if len(closes) >= fast else {}
        self.ema_slow = _aligned(ema(closes, slow), slow) if len(closes) >= slow else {}
        self._big = _big_candles(four_h, r)
        self._cache = {}

    def carry(self, close_ms: int) -> dict:
        """The state at `close_ms`, for the next close: JSON-safe."""
        return {"close_ms": close_ms, "prev_state": self.prev_state, "search_from_ms": self.search_from,
                "countermove": _json_cm(self.last_cm) if self.last_cm else None,
                "countermove_alive": self.cm is not None, "window": dict(self.window) if self.window else None}

    def atr_j(self, at_ms: int) -> D:
        """`_atr_j` at `at_ms`, computed once per day: it reads only the daily candles closed then."""
        return self._daily(("atr", at_ms // DAY), lambda: _atr_j(self.daily, at_ms, self.r))

    def background(self, at_ms: int) -> str:
        """`_background` at `at_ms`, computed once per day, for the same reason."""
        return self._daily(("state", at_ms // DAY), lambda: _background(self.daily, at_ms, self.r))

    def _daily(self, key, compute):
        if key not in self._cache:
            try:
                self._cache[key] = compute()
            except _NOT_EVALUABLE as exc:
                self._cache[key] = exc
        got = self._cache[key]
        if isinstance(got, Exception):
            raise ms.NotEvaluable(str(got))
        return got

    def run(self, first_slot: int, instant_ms: int):
        """Every 4h close from the one of the candle opening at `first_slot` to `instant_ms`, a missing candle
        included."""
        step, at = self.r.step, {k["t"]: i for i, k in enumerate(self.f)}
        for slot in range(first_slot, instant_ms - step + 1, step):
            t = slot + step
            i = at.get(slot)
            state = None
            if i is not None:
                try:
                    state = self.background(t)
                except _NOT_EVALUABLE:
                    state = None
            changed = state is not None and self.prev_state is not None and state != self.prev_state
            if state is not None:
                self.prev_state = state
            n, a, boxes, penalties = None, None, None, None
            if i is not None:
                try:
                    n, boxes, penalties = _score(self, i)
                except _NOT_EVALUABLE:
                    n = None
            if n is not None and state is not None and state != RANGE:
                a = n if state == UP else -n
            self._step(i, t, state, a, changed)
            self.last = {"t": t, "n": n if state is not None else None, "a": a, "boxes": boxes,
                         "penalties": penalties}

    def _event(self, t, name, **kw):
        self.events.append({"event": name, "at_ms": t, **{k: _s(v) if isinstance(v, D) else v for k, v in kw.items()}})

    def _close_window(self, t, why):
        self.window.update(closed_ms=t, reason=why)
        self._event(t, "window_closed", reason=why)
        self.search_from = t                        # the next start point among the candles opening from now

    def _end_cm(self, t, why):
        self.cm.update(ended_ms=t, end_reason=why)
        self._event(t, f"{self.cm['kind']}_ended", reason=why)
        self.cm = None
        self.search_from = t

    def _step(self, i, t, state, a, changed):
        """One close: `i` its candle's index, or None when it is missing; `state` the background or None when not
        evaluable; `a` the aligned score or None."""
        r, f = self.r, self.f
        floor = r("M1", "min_aligned_score")
        if self.window is not None and self.window["closed_ms"] is None:
            # the window open: elapsed (a duration: at any close), the background changed, a below the floor
            if t >= self.window["ends_ms"]:
                self._close_window(t, "elapsed")
            elif changed:
                self._close_window(t, "background_changed")
            elif a is not None and a < floor:
                self._close_window(t, "aligned_score_below")
            return
        if self.cm is not None:
            if i is None:
                return                              # nothing is judged at a missing close; the age runs on
            # several ends at one close: background change, turn, close beyond H, 60 candles (rev. 5, M1-11)
            s = self.cm["s"]
            if changed:
                self._end_cm(t, "background_changed")
            elif t > self.cm["start_ms"] and a is not None and a >= floor and self._turn(i, s):
                self.cm.update(turn_ms=t, ended_ms=t, end_reason="turn")
                self._event(t, "turn", kind=self.cm["kind"])
                self.cm = None
                self.window = {"opened_ms": t, "ends_ms": t + r.n("M1", "window_4h_candles") * r.step,
                               "closed_ms": None, "reason": None}
                self._event(t, "window_opened")
            elif _beyond(f[i]["c"], self.cm["start_close"], s):
                self._end_cm(t, "start_point_regained")
            elif (t - self.cm["start_ms"]) // r.step >= r.n("M1", "countermove_max_4h_candles"):
                self._end_cm(t, "no_turn_in_time")
            return
        # no countermove, no window: a new one starts at the first close a full ATR_j against the start point
        s = _side(state)
        if i is None or s is None:
            return
        lookback = r.n("M1", "start_point_lookback_days") * r.per_day
        span = [x for x in range(max(0, i - lookback + 1), i + 1) if f[x]["t"] > f[i]["t"] - lookback * r.step
                and (self.search_from is None or f[x]["t"] >= self.search_from)]
        if not span:
            return
        j = max(span, key=lambda x: (f[x]["c"] * s, x))      # equal extremes: the most recent (rev. 5, M1-4)
        try:
            atr = self.atr_j(t)
        except _NOT_EVALUABLE:
            return
        if s * (f[j]["c"] - f[i]["c"]) >= r("M1", "countermove_atr_daily") * atr:
            kind = "pullback" if s == LONG else "bounce"
            self.cm = {"kind": kind, "s": s, "side": SIDES[s], "start_ms": t, "start_close": f[j]["c"],
                       "start_candle_ms": f[j]["t"], "atr_j": atr,
                       "threshold": f[j]["c"] - s * r("M1", "countermove_atr_daily") * atr,
                       "ended_ms": None, "end_reason": None, "turn_ms": None}
            self.last_cm = self.cm
            self._event(t, f"{kind}_started", start_close=f[j]["c"], start_candle_ms=f[j]["t"], atr_j=atr)

    def _turn(self, i: int, s: int) -> bool:
        """The fast EMA crosses the slow one at close `i`, from the previous close present, in the direction `s`
        (03 M1, « Retournement »)."""
        if i - 1 not in self.ema_slow or i - 1 not in self.ema_fast:
            return False
        before = self.ema_fast[i - 1] - self.ema_slow[i - 1]
        now = self.ema_fast[i] - self.ema_slow[i]
        return s * before <= 0 < s * now


def _aligned(series: list, n: int) -> dict:
    """`ema`'s series is aligned on `closes[n − 1:]`: {candle index: value}."""
    return {n - 1 + k: v for k, v in enumerate(series)}


def _big_candles(f: list, r: Rules) -> list:
    """For each 4h candle: None, or the index of the first later candle whose close retraces half of it (rev. 5,
    M1-6, M1-10) — a candle is big when its range exceeds `big_candle_range_multiple` times the mean range of the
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
    each moving the score one point toward zero. The 12 candles (13 for the net move) must all be present; ATR_j is
    the one known at this close (rev. 5, M1-9)."""
    r, f = rp.r, rp.f
    look = r.n("M1", "score_lookback_4h_candles")
    t = f[i]["t"] + r.step
    run = _run(f[:i + 1], r.step, t, look + 1)
    win = run[1:]
    atr = rp.atr_j(t)
    boxes = {}
    move = run[-1]["c"] - run[0]["c"]
    edge = r("M1", "net_move_atr_daily") * atr
    boxes["net_move"] = 1 if move > edge else -1 if move < -edge else 0
    # the pivots known on the 4h candles of the last `start_point_lookback_days` days (rev. 5, M1-5)
    days = r.n("M1", "start_point_lookback_days")
    span = _run(f[:i + 1], r.step, t, days * r.per_day)    # all present (M1-15)
    side_n = r.n("M1", "pivot_side_candles")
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
    # the last big candle: its colour unless retraced by half since; the box reads from the candles its mean reads to
    # this close (or every candle, when none was big), all present (M1-15)
    j = next((j for j in range(i, -1, -1) if rp._big[j] is not None), None)
    read_from = j - r.n("M1", "big_candle_average_period") if j is not None else 0
    if f[i]["t"] - f[read_from]["t"] != (i - read_from) * r.step:
        raise ms.Gap("a 4h candle is missing among those the big-candle box reads")
    boxes["big_candle"] = 0 if j is None else _green(f[j]) if rp._big[j] > i else 0
    green = [k["v"] for k in win if _green(k) > 0]
    red = [k["v"] for k in win if _green(k) < 0]
    box = 0
    if green and red:                                 # without a green or a red candle: 0 (rev. 5, M1-7)
        g, rd = sum(green, D(0)) / len(green), sum(red, D(0)) / len(red)
        box = 1 if g > rd else -1 if g < rd else 0
    boxes["volume"] = box
    last = win[-r.n("M1", "stacked_candles"):]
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
    med_n = r.n("M1", "penalty_volume_median_days")
    days_read = _run(rp.daily, DAY, t, med_n + 1)    # the last UTC day closed and the days before it, all present
    last_day, before = days_read[-1], days_read[:-1]
    penalties["volume"] = last_day["v"] < r("M1", "penalty_volume_ratio") * _median([k["v"] for k in before])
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
    product's Volume × over 24 hours, both taken as the product measures them (rev. 5, M2-5); `levels` every output of
    the product's level matrix (M2-4) — a missing value is « not evaluable ». `reference`: `{daily, four_h}` of the
    reference in relative-strength mode; unused in absolute-trend, where the asset is its own reference. Each box reads
    only its own candles: a hole elsewhere leaves it evaluable (M1-13)."""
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
    if not market_out.get("countermove_evaluable", True):
        out["reason"] = "the reference's countermove is not evaluable"          # never « no countermove » (M2-10)
        return out
    if not market_out["plans_allowed"]:
        out.update(status=EMPTY, reason="no countermove and no window open")
        return out
    out.update(side=SIDES[s], s=s)
    if mode == AT:
        out.update(countermove_rs=NA, background_rs=NA)
    try:
        daily = _present(asset["daily"], DAY, instant_ms)
        four_h = _present(asset["four_h"], r.step, instant_ms)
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
    if mode == RS:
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
    # the days since the market's first daily candle, to the last one closed (rev. 5, M2-9)
    last = _run(c["daily"], DAY, c["instant"], 1)[0]
    n = (last["t"] - c["daily"][0]["t"]) // DAY + 1
    return (PASS if n >= c["r"].n("M2", "history_min_daily_candles") else FAIL), n


def _box_right_side(c):
    side = _sma_side(c["daily"], c["instant"], c["r"].n("M2", "side_sma_days"))
    return (PASS if side == c["s"] else FAIL), side


def _box_orderly_daily(c):
    r, s, daily, at = c["r"], c["s"], c["daily"], c["instant"]
    n = r.n("M2", "heikin_ashi_daily_candles")
    _run(daily, DAY, at, n)                          # the candles read, all present
    ha = ms.heikin_ashi(_upto(daily, DAY, at))[-n:]
    # flat base: no lower shadow (HA low = HA open), exactly; flat top for a short (rev. 5, M2-7)
    flat = all(_green(k) == s and (k["l"] == k["o"] if s == LONG else k["h"] == k["o"]) for k in ha)
    look = r.n("M2", "overlap_lookback_daily_candles")
    overlap = ms.overlap_mean(_run(daily, DAY, at, look + 1), look)      # real candles (M2-2)
    ok = flat and overlap <= r("M2", "overlap_max")
    return (PASS if ok else FAIL), {"heikin_ashi": flat, "overlap": _s(overlap)}


def _box_not_extended(c):
    r, s, daily, at = c["r"], c["s"], c["daily"], c["instant"]
    close = _run(daily, DAY, at, 1)[0]["c"]
    ema8 = ms.ema_last(_upto(daily, DAY, at), r.n("M2", "extension_ema_days"))
    atr = _atr_j(daily, at, r)
    gap = s * (close - ema8)
    return (PASS if gap <= r("M2", "extension_max_atr_daily") * atr else FAIL), _s(gap / atr)


def _box_held_or_gave(c):
    if c["mode"] == AT:
        return NA, None
    r, s, ref, at = c["r"], c["s"], c["reference"], c["instant"]
    if not ref:
        raise _Missing("no reference candles")
    cm = c["market"].get("countermove")
    if not cm:
        raise _Missing("no countermove")
    rdaily = _present(ref["daily"], DAY, at)
    rfour = _present(ref["four_h"], r.step, at)
    d = cm["start_candle_ms"]
    f = cm["turn_ms"] - r.step if cm.get("turn_ms") else at - r.step
    count = (f - d) // r.step
    if count < r.n("M2", "countermove_rs_min_4h_candles"):
        raise ms.NotEvaluable(f"the countermove's window counts {count} 4h candles")
    # each relative strength reads the contiguous candles up to the end of its window (its ATR at d included, M2-6)
    cm_rs = ms.relative_strength(_tail(c["four_h"], r.step, f + r.step), _tail(rfour, r.step, f + r.step), d, f,
                                 r.n("conventions", "atr_4h_period"))
    c["countermove_rs"] = cm_rs
    n_days, avg = r.n("M2", "background_rs_daily_candles"), r.n("M2", "background_rs_average_of")
    values = []
    for k in range(avg):                             # five rolling windows of 5 days (rev. 5, M2-1)
        end = _run(c["daily"], DAY, at, 1)[0]["t"] - k * DAY
        values.append(ms.relative_strength(_tail(c["daily"], DAY, end + DAY), _tail(rdaily, DAY, end + DAY),
                                           end - n_days * DAY, end, r.n("conventions", "atr_daily_period")))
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
    r, s, daily, at = c["r"], c["s"], c["daily"], c["instant"]
    close = _run(daily, DAY, at, 1)[0]["c"]
    # the all-time extreme beyond the close is a level like the others; none beyond it: all the room (rev. 5, M2-3)
    ahead = [x for x in _levels_of(c) + [_extreme(daily, s)] if _beyond(x, close, s)]
    if not ahead:
        return PASS, None
    nxt = min(ahead) if s == LONG else max(ahead)
    atr = _atr_j(daily, at, r)
    room = s * (nxt - close)
    return (PASS if room >= r("M2", "room_min_atr_daily") * atr else FAIL), _s(room / atr)


_BOX = {"liquid": _box_liquid, "history": _box_history, "right_side": _box_right_side,
        "orderly_daily": _box_orderly_daily, "not_extended": _box_not_extended, "held_or_gave": _box_held_or_gave,
        "volume": _box_volume, "room": _box_room}


def _bonus_record(c):
    r, s, daily, at = c["r"], c["s"], c["daily"], c["instant"]
    close = _run(daily, DAY, at, 1)[0]["c"]
    return s * (_extreme(daily, s) - close) < r("M2", "bonus_record_atr_daily") * _atr_j(daily, at, r)


def _bonus_daily_event(c):
    return bool(_daily_events(c["daily"], c["s"], c["r"], c["instant"]))


def _compression(four_h: list, daily: list, r: Rules, at_ms: int) -> "list | None":
    """The last `compression_4h_candles` 4h candles closed at `at_ms`, all present, when their range is within
    `compression_range_atr_daily` ATR_j (known at that close, as M1's compression penalty: rev. 5, M1-9); else
    None."""
    win = _run(four_h, r.step, at_ms, r.n("M2", "compression_4h_candles"))
    rng = max(k["h"] for k in win) - min(k["l"] for k in win)
    return win if rng <= r("M2", "compression_range_atr_daily") * _atr_j(daily, at_ms, r) else None


def _bonus_compression(c):
    return _compression(c["four_h"], c["daily"], c["r"], c["instant"]) is not None


def _bonus_continuation(c):
    r, s, daily, at = c["r"], c["s"], c["daily"], c["instant"]
    n = r.n("M2", "bonus_continuation_heikin_ashi_daily_candles")
    _run(daily, DAY, at, n)
    return all(_green(k) == s for k in ms.heikin_ashi(_upto(daily, DAY, at))[-n:])


_BONUS = {"record": _bonus_record, "daily_event": _bonus_daily_event, "compression": _bonus_compression,
          "continuation": _bonus_continuation}


def _daily_events(daily: list, s: int, r: Rules, at_ms: int) -> list:
    """03 M2 bonus « Événement journalier » and M3 « Cassure récente »: on each of the last
    `bonus_event_lookback_daily_candles` daily candles closed at `at_ms`, a close beyond the extreme of the
    `bonus_event_high_low_days` days before it, or an SMA regained (lost, for a short): the previous close strictly on
    the other side, this one strictly beyond (rev. 5, M3-3) — `[(candle, broken level, (event, days))]`, one per day,
    the latest first. On a day with both, the extreme of the days before is the broken level (M3-2); with two SMAs and
    no extreme, the shortest SMA (M3-4). The extremes and the SMAs run on the candles present (M1-13).

    A day that cannot be read — its candle missing, a history too short for one of its measures — is « not
    evaluable », never « no event » (review of #1584): it raises, unless a more recent day already holds an event."""
    look, n50 = r.n("M2", "bonus_event_lookback_daily_candles"), r.n("M2", "bonus_event_high_low_days")
    last = _run(daily, DAY, at_ms, 1)[0]["t"]
    out = []
    for back in range(look):
        day_close = last - back * DAY + DAY
        try:
            k = _run(daily, DAY, day_close, 2)[-1]
            upto = _upto(daily, DAY, day_close)
            ext = ms.high_before(upto, n50) if s == LONG else ms.low_before(upto, n50)
            if _beyond(k["c"], ext, s):
                out.append((k, ext, ("extreme", n50)))
                continue
            for p in r.n("M2", "bonus_event_sma_days"):
                now, before = ms.sma_last(upto, p), ms.sma_last(upto[:-1], p)
                if _beyond(k["c"], now, s) and _beyond(before, upto[-2]["c"], s):
                    out.append((k, now, ("sma", p)))
                    break
        except _NOT_EVALUABLE:
            if not out:
                raise
            break
    return out


# == M3 · CONFIGURATION AND LEVEL =====================================================================================

def levels(asset: dict, selected: dict, rules, instant_ms: int) -> dict:
    """M3 for one kept asset at the 4h close `instant_ms`: its setup and its levels `N` and `I`, computed on the
    candles closed up to `instant_ms` included, for the next close only. Compression first; else the most recent
    breakout (rev. 5, M3-1), if it holds; else no level — the asset stays kept, without a plan."""
    r = _rules(rules)
    out = r.identity(mode=selected["mode"], kind="selection", instant_ms=instant_ms)
    out.update(coin=selected["coin"], side=selected["side"], s=selected["s"], status=NOT_EVALUABLE, N=None, I=None,
               breakout_day_ms=None, broken_level=None, breakout_event=None, reason=None, selection=selected)
    if selected["status"] != KEPT:
        out.update(status=selected["status"], reason="not kept by the selection")
        return out
    s = selected["s"]
    try:
        daily = _present(asset["daily"], DAY, instant_ms)
        four_h = _present(asset["four_h"], r.step, instant_ms)
        win = _compression(four_h, daily, r, instant_ms)
        if win is not None:
            hi, lo = max(k["h"] for k in win), min(k["l"] for k in win)
            out.update(status="level", setup_id=COMPRESSION, N=_s(hi if s == LONG else lo),
                       I=_s(lo if s == LONG else hi))
            return out
        last = _run(four_h, r.step, instant_ms, 1)[0]
        frac = r("M3", "breakout_invalidation_daily_candle_fraction")
        events = _daily_events(daily, s, r, instant_ms)
        if events:
            k, broken, event = events[0]
            if _beyond(last["c"], broken, s):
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
    « without plan » (03 rev. 5, M4-1). Longs and shorts share the places. Ties: first the assets with a countermove
    relative strength, by `s × FR` decreasing, equal ones by name (M4-5); then by the 4h Volume × at this close
    (`volume_x_4h`, {coin: value}: M4-3) decreasing, a missing one last; then the market's name as Hyperliquid writes
    it, by code points (M4-4). The daily debit, « portfolio full » and « already held » are the trigger's, at the
    signal (M4-2: lot C4)."""
    r = _rules(rules)
    kept = [x for x in levelled if x["selection"]["status"] == KEPT]
    placed = [x for x in kept if x["status"] == "level"]

    def key(x):
        sel = x["selection"]
        fr = sel.get("countermove_rs")
        if sel["mode"] == RS and fr not in (None, NA):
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
    the break-even rate — or refused with its reason. `tick` is the market's price step (the one in force at the
    signal, which C4 applies again: rev. 5, M5-2); `daily` and `four_h` its candles; `levels` its daily levels.
    `armed`: the plan armed at an earlier close — its `I` stays frozen (03 M3), and it is cancelled at a close where
    03 M5 says so."""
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
        daily = _present(daily, DAY, instant_ms)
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
        # the next daily level strictly beyond E, the all-time extreme included (rev. 5, M5-1, M2-3, M5-3)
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
    """03 M5, an armed plan cancelled at this close: the reason, the first in this order (rev. 5, M5-4) — background,
    the end of the countermove or of its window, a box failed, a close beyond `I`, no more level. EACH REASON IS
    JUDGED WITH WHAT IT READS (M5-5): a missing input suspends only the reasons that read it. None when the plan
    stands; « not evaluable » when no reason holds and one could not be judged — never a cancellation for that sole
    motive (03, « Cas limites »)."""
    sel, s, unjudged = lv["selection"], armed["s"], False
    if market_out.get("state", NOT_EVALUABLE) == NOT_EVALUABLE:
        unjudged = True
    else:
        if _side(market_out["state"]) != s:
            return "background_changed"
        if not market_out.get("countermove_evaluable", True):
            unjudged = True                                  # the countermove's end not judged (M2-10)
        elif not market_out["plans_allowed"]:
            cm = market_out.get("countermove") or market_out.get("last_countermove")
            if cm and cm.get("end_reason") and cm.get("end_reason") != "turn":
                return f"countermove_ended:{cm['end_reason']}"      # its own reason, never « window closed »
            return "window_closed" if cm and cm.get("turn_ms") else "countermove_ended"
    if sel["status"] == LEFT_OUT:
        return f"box_failed:{sel['box']}"
    if sel["status"] != KEPT:
        unjudged = True
    try:
        last = _run(_present(four_h, r.step, instant_ms), r.step, instant_ms, 1)[0]
        if _beyond(D(armed["I"]), last["c"], s):
            return "closed_beyond_invalidation"
    except _NOT_EVALUABLE:
        unjudged = True
    if lv["status"] == "no_level":
        return "no_more_level"
    if lv["status"] != "level":
        unjudged = True
    return NOT_EVALUABLE if unjudged else None
