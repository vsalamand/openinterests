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

THE FOUR MEASURING STEPS (lot C4, `17-checkpoint-final.md` §5: « Trigger, portefeuille théorique, politique du ticket,
R net avec les frais du marché, témoin, un intervalle »): `signal` and `fill` (M6), `admit` and `book` (M7, with M4's
daily debit: rev. 5, M4-2), `manage` (M8, the ticket's policy, the one that is graded), `evaluate`, `witness` and
`aggregate` (M9); `measure_close` gives one universe's registry lines at one close, each with a deterministic `id`
(a replayed close gives the same lines). Theoretical only: the costs are the market's fee rate — Hyperliquid's
formula, `market/fees_formula.py`, never `orders/fees.py` — and the product's slippage model
(`simulation/exp1/engine.py`), both read through the version file (`market_costs`), never a user's fills.

"""
from __future__ import annotations

import re
from bisect import bisect_right
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

from . import measures as ms
from ..market import fees_formula
from ..simulation.exp1.engine import MODELS, slip_for_rank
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


# =====================================================================================================================
# LOT C4 · MEASURE — Trigger (M6), System Risk (M7), the ticket's policy (M8), Evaluation (M9). Theoretical only: what
# the system would have done, never what a user did; nothing here reads a journal, a portfolio, an order or an account.
# The trade's lines go to the registry (`ideas/registry.py`) with a deterministic `id`, so that a close replayed on the
# same inputs writes the same lines and none twice. No comparison is computed (17-checkpoint-final.md §0): only the
# result under the ticket's policy, its witness and one interval.
# =====================================================================================================================

HOUR = 3_600_000
#: the values a version file may give `M9.fee_per_side_other_dex` and `M6.slippage`: the product's own models, named
PRODUCT_FEES = "product-formula"            # market/fees_formula.py on the market's deployerFeeScale and growthMode
PRODUCT_SLIPPAGE = "product-pessimistic"    # simulation/exp1/engine.py: slip_for_rank(rank, pessimistic), MODELS
ADMITTED, ALREADY_HELD, PORTFOLIO_FULL, DEBIT_REACHED = ("admitted", "already_held", "portfolio_full",
                                                         "daily_debit_reached")
FILLED, UNFILLED, PENDING, OPEN, ENDED = "filled", "unfilled", "pending", "open", "ended"
STOP, TARGET, FORCED_END = "stop", "target", "forced_end"
TOO_FEW_WINDOWS = "too_few_windows"


def _raw(r: Rules, section: str, name: str):
    """A parameter's value as written (a string names a model): « not evaluable » when the version has none."""
    v = r.doc["parameters"].get(section, {}).get(name, {}).get("value")
    if v is None:
        raise _Missing(f"{section}.{name} has no value in {r.doc['id']} v{r.doc['version']}")
    return v


def _tick(x: D, tick: D, up: bool) -> D:
    return (x / tick).to_integral_value(rounding=ROUND_CEILING if up else ROUND_FLOOR) * tick


def _close_after(t_ms: int, r: Rules) -> int:
    """The first 4h close at or after `t_ms`: the close at which what happened before `t_ms` is known."""
    return -(-t_ms // r.step) * r.step


def _trade_key(line: dict) -> str:
    return f"{line['coin']}/{line['setup_id']}/{line['signal_ms']}"


def _line_id(r: Rules, coin: str, setup: str, signal_ms: int, event: str) -> str:
    """A trade line's identity: system, version, the signal it comes from, the event — deterministic, never a clock."""
    return f"{r.doc['id']}/v{r.doc['version']}/{coin}/{setup}/{signal_ms}/{event}"


def _mine(r: Rules, line: dict) -> bool:
    return line.get("system_id") == r.doc["id"] and line.get("version") == r.doc["version"]


# -- costs: the market's fees, the product's slippage model ---------------------------------------------------------

def _model(x: float) -> D:
    """A rate of the product's slippage model, written in basis points and computed in binary floats (3 × 1e-4 × 2 is
    0.0006000000000000001): read back at twelve significant digits, its decimal value."""
    return D(f"{x:.12g}")


def market_costs(rules, coin: str, *, fees: "dict | None" = None, liquidity_rank: "int | None" = None) -> dict:
    """03 M9 and 08 « Coûts » for one market: the taker fee per side — the first DEX's from the version; a deployed
    market's by Hyperliquid's formula (`market/fees_formula.py`) on its public `deployer_fee_scale` and `growth_mode`,
    when the version names that model — and the model's slippage at entry and at the stop — the product's pessimistic
    model (`simulation/exp1/engine.py`) by the market's liquidity rank, when the version names it. A value the version
    does not give makes the costs « not evaluable », with the reason: nothing is guessed."""
    r = _rules(rules)
    out = {"fee_rate": None, "fee_basis": None, "entry_slip": None, "stop_slip": None, "slippage_basis": None,
           "reason": None}
    try:
        base = r("M9", "fee_per_side_first_dex")
        if ":" not in coin:
            fee, basis = base, "first DEX taker"
        else:
            how = _raw(r, "M9", "fee_per_side_other_dex")
            if how != PRODUCT_FEES:
                raise _Missing(f"M9.fee_per_side_other_dex names no known model: {how!r}")
            scale = (fees or {}).get("deployer_fee_scale")
            if scale is None:
                raise _Missing(f"{coin}: deployer fee scale not published")
            growth = bool((fees or {}).get("growth_mode"))
            fee = fees_formula.deployed_taker(base, scale, growth)
            basis = f"deployed market: scale {scale}" + (", growth mode" if growth else "") + " (not confirmed)"
        how = _raw(r, "M6", "slippage")
        if how != PRODUCT_SLIPPAGE:
            raise _Missing(f"M6.slippage names no known model: {how!r}")
        if liquidity_rank is None:
            raise _Missing(f"{coin}: no liquidity rank")
        out.update(fee_rate=_s(fee), fee_basis=basis,
                   entry_slip=_s(_model(slip_for_rank(int(liquidity_rank), pessimistic=True))),
                   stop_slip=_s(_model(MODELS["pessimistic"]["stop_slip"])),
                   slippage_basis=f"product pessimistic model, liquidity rank {int(liquidity_rank)}")
    except _NOT_EVALUABLE as exc:
        out["reason"] = str(exc)
    return out


# == M6 · TRIGGER ======================================================================================================

def signal(plan: dict, market_out: dict, rules, instant_ms: int, *, four_h: list, volume_x_4h,
           now: "dict | None" = None) -> dict:
    """M6's signal for one asset at the 4h close `instant_ms` (t0), from the plan armed at the previous close — its
    `N` and its `E` (03 M6: « N calculé à la clôture précédente … et en deçà de la borne E de ce même plan »): the
    reference's window open with its size factor set; the close of t0 strictly beyond `N` and not beyond `E` (a close
    at `E` is a signal: rev. 5, M6-1); the 4h Volume × at least `signal_min_volume_x`. A close already beyond `E`: no
    signal, the plan stays armed. `now`, the plan's M5 output at t0: cancelled there, no signal; not verified there,
    « not evaluable ». The admission — M4's order, the debit, M7's places — is `admit`'s."""
    r = _rules(rules)
    out = r.identity(mode=plan["mode"], kind="signal", instant_ms=instant_ms, setup_id=plan.get("setup_id"))
    out.update(coin=plan["coin"], side=plan["side"], s=plan["s"], status=NOT_EVALUABLE, reason=None, plan_armed=True,
               close=None, factor=None, window=None, reference=market_out.get("reference"))
    if plan.get("status") != "planned":
        out.update(status="no_signal", reason="no plan armed", plan_armed=False)
        return out
    if now is not None and now.get("status") == "cancelled":
        out.update(status="no_signal", reason=f"plan cancelled: {now.get('reason')}", plan_armed=False)
        return out
    if (now is not None and now.get("status") in (NOT_EVALUABLE, "not_verified")) or \
            market_out.get("state") == NOT_EVALUABLE:
        out["reason"] = "an input of this close is missing"
        return out
    if not market_out.get("window_open"):
        out.update(status="no_signal", reason="window_closed")
        return out
    if market_out.get("factor") is None:
        out.update(status="no_signal", reason="aligned_score_below")
        return out
    k = next((k for k in four_h if k["t"] + r.step == instant_ms), None)
    if k is None:
        out["reason"] = "the 4h candle closing at this instant is missing"
        return out
    s, c = plan["s"], k["c"]
    out["close"] = _s(c)
    if not _beyond(c, D(plan["N"]), s):
        out.update(status="no_signal", reason="not_beyond_N")
        return out
    if _beyond(c, D(plan["E"]), s):
        out.update(status="no_signal", reason="beyond_E")
        return out
    if volume_x_4h is None:
        out["reason"] = "no 4h Volume x"
        return out
    if D(str(volume_x_4h)) < r("M6", "signal_min_volume_x"):
        out.update(status="no_signal", reason="volume_x_below")
        return out
    win = market_out.get("window") or {}
    out.update(status="signal", plan_armed=False, factor=market_out["factor"],
               window=f"{market_out.get('reference')}@{win.get('opened_ms')}")
    return out


# == M7 · SYSTEM RISK ==================================================================================================

def admit(signals: list, book_now: dict, rules, instant_ms: int) -> list:
    """M4's debit and M7's System Risk for one universe at the close `instant_ms` (rev. 5, M4-2: the trigger holds
    them): the signals, in M4's order at this instant, each admitted for `theoretical_risk_per_signal_r × factor`, or
    logged « already held » (`positions_per_asset` taken on its asset, whatever the side: 03 « Cas limites »),
    « portfolio full » (`max_open_positions_per_universe` places taken — an admitted signal not yet filled holds one:
    rev. 5, M7-1) or « daily debit reached » (`entries_per_day_per_universe` admitted this UTC day). READING: when
    several hold, the first in that order is the reason. `book_now`: `{"held": {coin: n}, "places": n,
    "entries_today": n}`, as `book` reads it from the registry."""
    r = _rules(rules)
    held = dict(book_now.get("held", {}))
    places, today = book_now.get("places", 0), book_now.get("entries_today", 0)
    out = []
    for x in signals:
        coin = x["coin"]
        if held.get(coin, 0) >= r.n("M7", "positions_per_asset"):
            out.append({"coin": coin, "status": ALREADY_HELD, "weight_r": None})
        elif places >= r.n("M7", "max_open_positions_per_universe"):
            out.append({"coin": coin, "status": PORTFOLIO_FULL, "weight_r": None})
        elif today >= r.n("M4", "entries_per_day_per_universe"):
            out.append({"coin": coin, "status": DEBIT_REACHED, "weight_r": None})
        else:
            weight = r("M7", "theoretical_risk_per_signal_r") * D(str(x["factor"]))
            out.append({"coin": coin, "status": ADMITTED, "weight_r": _s(weight)})
            held[coin] = held.get(coin, 0) + 1
            places += 1
            today += 1
    return out


def book(lines: list, rules, instant_ms: int, *, universe: str) -> dict:
    """The theoretical portfolio of one universe at `instant_ms`, read from the registry's lines only: the assets held
    and the places taken — an admitted signal holds one from its signal until its exit or its end unfilled (rev. 5,
    M7-1) — and the signals admitted this UTC day (00:00 to 00:00, the day of `instant_ms`)."""
    r = _rules(rules)
    own = [x for x in lines if _mine(r, x) and x.get("universe") == universe and x["close_ms"] <= instant_ms]
    done = {_trade_key(x) for x in own if x["kind"] in ("unfilled", "end") or (x["kind"] == "step"
                                                                               and x.get("event") == "exited")}
    held, places, today = {}, 0, 0
    for x in own:
        if x["kind"] != "signal":
            continue
        if x["close_ms"] // DAY == instant_ms // DAY:
            today += 1
        if _trade_key(x) not in done:
            held[x["coin"]] = held.get(x["coin"], 0) + 1
            places += 1
    return {"held": held, "places": places, "entries_today": today}


# == M6 · THEORETICAL EXECUTION, M8 · THE TICKET'S POLICY =============================================================

def _unit(r: Rules) -> int:
    return _hours(r.doc["parameters"]["M6"]["fill_candle"]["value"])


def publication_ms(signal_ms: int, effective_ms: "int | None", rules) -> int:
    """The instant the theoretical fill starts from (08 « Publication »): the idea's effective publication, read in
    the registry — never before its signal's close; in a replay, where none exists, `replay_publication_delay_hours`
    after the close."""
    r = _rules(rules)
    if effective_ms is None:
        return signal_ms + r.n("M6", "replay_publication_delay_hours") * HOUR
    if effective_ms < signal_ms:
        raise ValueError("an idea is never published before its signal's close")
    return effective_ms


def fill(sig: dict, rules, instant_ms: int, *, hourly: list, cancelled_ms: "int | None" = None) -> dict:
    """M6's theoretical execution of an admitted signal (`sig`: its `s`, `E`, `signal_ms` — t0 — `published_ms` and
    `costs`): on the 1h candles closed at `instant_ms`, from the first opening at the idea's effective publication or
    after (never before: 08 « Publication »), while the idea lives — `idea_life_4h_candles` after t0, or until its
    plan's cancellation `cancelled_ms`, the first of the two. The first retained hour opening on the right side of
    `E`, slippage included: filled at its open plus slippage (minus, for a short); else the limit waits: filled at `E`
    in the first hour whose low (high, for a short) reaches it — never beyond `E`. Not filled before the idea ends:
    « unfilled ». READING, as rev. 5, M8-3: an absent hour is skipped, the next present one is judged."""
    r = _rules(rules)
    unit, s, E = _unit(r), sig["s"], D(sig["E"])
    life = sig["signal_ms"] + r.n("M6", "idea_life_4h_candles") * r.step
    end = min(life, cancelled_ms) if cancelled_ms is not None and cancelled_ms > sig["signal_ms"] else life
    out = {"status": PENDING, "price": None, "hour_t": None, "how": None, "idea_end_ms": end, "reason": None}
    costs = sig.get("costs") or {}
    if costs.get("entry_slip") is None:
        out.update(status=NOT_EVALUABLE, reason=costs.get("reason") or "no slippage")
        return out
    slip = D(costs["entry_slip"])
    first = -(-sig["published_ms"] // unit) * unit
    ks = sorted((k for k in hourly if first <= k["t"] < end and k["t"] + unit <= instant_ms), key=lambda k: k["t"])
    if ks and not _beyond(ks[0]["o"] * (1 + s * slip), E, s):
        out.update(status=FILLED, price=_s(ks[0]["o"] * (1 + s * slip)), hour_t=ks[0]["t"], how="open")
        return out
    for k in ks:
        if (k["l"] <= E) if s == LONG else (k["h"] >= E):
            out.update(status=FILLED, price=_s(E), hour_t=k["t"], how="limit")
            return out
    if instant_ms >= end:
        out.update(status=UNFILLED, reason="plan_cancelled" if end < life else "idea_life_elapsed")
    return out


def manage(sig: dict, filled: dict, rules, instant_ms: int, *, hourly: list) -> dict:
    """M8, the graded policy — the ticket's: a stop at `P` and a Target at `C` on the whole size, the first touched
    ends it; no partial exit, no stop moved, no exit on the thesis, no maximum duration. In each closed hour from the
    entry's: an hour opening beyond the stop exits at its open, slippage included (rev. 5, M9-9; the entry hour
    included: never the favourable exit at `P`); an hour touching `P` exits at `P` minus the stop slippage (plus, for a short);
    the Target counts from the hour after the entry (rev. 5, M8-2) and exits at `C`, without slippage (M8-1); one
    hour touching both: the stop first. An absent hour exits nothing; the next present one is judged (M8-3)."""
    r = _rules(rules)
    unit, s = _unit(r), sig["s"]
    P, C = D(sig["P"]), D(sig["C"])
    slip = D(sig["costs"]["stop_slip"])
    out = {"status": OPEN, "kind": None, "price": None, "hour_t": None, "gap": False}
    for k in sorted((k for k in hourly if k["t"] >= filled["hour_t"] and k["t"] + unit <= instant_ms),
                    key=lambda k: k["t"]):
        entry = k["t"] == filled["hour_t"]
        if _beyond(P, k["o"], s):
            out.update(status=ENDED, kind=STOP, price=_s(k["o"] * (1 - s * slip)), hour_t=k["t"], gap=True)
            return out
        if (k["l"] <= P) if s == LONG else (k["h"] >= P):
            out.update(status=ENDED, kind=STOP, price=_s(P * (1 - s * slip)), hour_t=k["t"])
            return out
        if not entry and ((k["h"] >= C) if s == LONG else (k["l"] <= C)):
            out.update(status=ENDED, kind=TARGET, price=_s(C), hour_t=k["t"])
            return out
    return out


# == M9 · EVALUATION ===================================================================================================

def _settlements(fill_hour: int, exit_hour: int) -> list:
    """rev. 5, M9-2: the hourly settlements strictly after the fill and up to the exit included."""
    return list(range(fill_hour + HOUR, exit_hour + HOUR, HOUR))


def evaluate(trade: dict, rules, *, fee_rate, funding: dict, prices: dict) -> dict:
    """03 M9, a theoretical trade's result in R (`1 R = |E − P|`): gross `Σ part × (exit − fill) × s ÷ R`; the fee of
    each execution at its own price and the market's rate (rev. 5, M9-1); the funding of each hourly settlement
    strictly after the fill and up to the exit included, at that hour's rate, on the position's value at the hour's
    open (`prices`), paid by a long on a positive rate and received by a short (M9-2): `funding_r` is what it adds to
    the result. A rate or a price missing: the net result is « not evaluable », counted apart, never estimated (M9-8).
    Also `return`, the net result over the capital engaged (the fill's notional), the witness's unit (08)."""
    r = _rules(rules)
    s = trade["s"]
    fill_px, exit_px = D(trade["fill_price"]), D(trade["exit_price"])
    R = abs(D(trade["E"]) - D(trade["P"]))
    gross = r("M8", "ticket_target_share") * (exit_px - fill_px) * s / R
    fees = D(str(fee_rate)) * (fill_px + exit_px) / R
    out = {"gross_r": _s(gross), "fees_r": _s(fees), "funding_r": None, "net_r": None, "return": None,
           "status": NOT_EVALUABLE, "reason": None}
    hours = _settlements(trade["fill_hour_t"], trade["exit_hour_t"])
    missing = [h for h in hours if funding.get(h) is None or prices.get(h) is None]
    if missing:
        out["reason"] = f"funding rate or hour price missing at {missing}"
        return out
    paid = sum((D(str(funding[h])) * D(str(prices[h])) for h in hours), D(0))
    funding_r = -s * paid / R
    net = gross - fees + funding_r
    out.update({"funding_r": _s(funding_r), "net_r": _s(net), "return": _s(net * R / fill_px), "status": "evaluated"})
    return out


def witness(trade: dict, *, mode: str, hourly: list, funding: dict, fee_rate, slip) -> "dict | str":
    """08 « Témoin de marché », for a trade in relative strength: its twin on the universe's reference — same side,
    same capital engaged, entering at the open of the hour the trade was filled in and leaving at the close of the
    hour it exited in (rev. 5, M9-7), paying its own instrument's slippage at both, its fees and its funding (M9-6) —
    read as the net return on the capital engaged. In absolute trend: « not applicable », never a 0 %."""
    if mode == AT:
        return NA
    s = trade["s"]
    at = {k["t"]: k for k in hourly}
    k_in, k_out = at.get(trade["fill_hour_t"]), at.get(trade["exit_hour_t"])
    out = {"status": NOT_EVALUABLE, "entry_price": None, "exit_price": None, "return": None, "reason": None}
    if k_in is None or k_out is None or fee_rate is None or slip is None:
        out["reason"] = "a reference hour, its fee or its slippage is missing"
        return out
    slip = D(str(slip))
    x0, x1 = k_in["o"] * (1 + s * slip), k_out["c"] * (1 - s * slip)
    out.update(entry_price=_s(x0), exit_price=_s(x1))
    hours = _settlements(trade["fill_hour_t"], trade["exit_hour_t"])
    if any(funding.get(h) is None or h not in at for h in hours):
        out["reason"] = "a reference funding rate or hour is missing"
        return out
    paid = sum((D(str(funding[h])) * at[h]["o"] for h in hours), D(0))
    out.update({"status": "evaluated",
                "return": _s((s * (x1 - x0) - D(str(fee_rate)) * (x0 + x1) - s * paid) / x0)})
    return out


# == ONE CLOSE, ONE UNIVERSE: THE LINES TO WRITE =======================================================================

def _trade_line(r: Rules, sig: dict, kind: str, event: str, close_ms: int, **kw) -> dict:
    line = r.identity(mode=sig["mode"], kind=kind, instant_ms=close_ms, setup_id=sig["setup_id"])
    line.update(id=_line_id(r, sig["coin"], sig["setup_id"], sig["signal_ms"], event), event=event,
                universe=sig["universe"], coin=sig["coin"], side=sig["side"], s=sig["s"], signal_ms=sig["signal_ms"],
                window=sig["window"], factor=sig["factor"], weight_r=sig["weight_r"], **kw)
    return line


def _market_data(m: dict) -> tuple:
    hourly = m.get("hourly") or []
    return hourly, {int(h): v for h, v in (m.get("funding") or {}).items()}, {k["t"]: k["o"] for k in hourly}


def _written(lines: list, sig: dict, event: str) -> "dict | None":
    """The line of this trade and this event already in the registry, if any."""
    return next((x for x in lines if x.get("event") == event and x.get("signal_ms") == sig["signal_ms"]
                 and x.get("coin") == sig["coin"] and x.get("setup_id") == sig["setup_id"]
                 and x.get("kind") in ("step", "unfilled", "end")), None)


def published(sig: dict, published_ms: int, rules) -> dict:
    """The line that records an idea's effective publication (08 « Publication »), appended by whoever publishes it,
    once: the theoretical fill of a live signal starts from it, never before."""
    r = _rules(rules)
    return _trade_line(r, sig, "step", "published", sig["signal_ms"],
                       published_ms=publication_ms(sig["signal_ms"], published_ms, r))


def follow(sig: dict, lines: list, markets: dict, rules, instant_ms: int) -> list:
    """The new lines an admitted signal has produced by `instant_ms`: its fill (a `step`) or its end unfilled; its exit
    (a `step`); its result (the `end`), once every rate and price it needs exists (rev. 5, M9-8) — an exit without its
    `end` is a trade « not evaluable », counted apart. WHAT IS WRITTEN IS READ, NEVER RECOMPUTED: a fill or an exit
    already in `lines` (this system's lines up to `instant_ms`) is the one the next steps use. A market without data at
    this close is « not evaluable »: nothing new. Each line's `close_ms` is the 4h close at which its event is known,
    so that a replay writes the same line. A market unavailable at this close (03 « Cas limites »): a pending idea
    ends unfilled, an open position ends at the last price known, « forced end ».

    A signal whose costs are not evaluable cannot be filled in theory: its idea holds its place for its life (rev. 5,
    M7-1) and then ends « not evaluable » — an `end` without result, counted apart, so that no place stays taken."""
    r = _rules(rules)
    unit = _unit(r)
    m = markets.get(sig["coin"])
    if m is None:
        return []
    hourly, funding, prices = _market_data(m)
    life = sig["signal_ms"] + r.n("M6", "idea_life_4h_candles") * r.step
    cancelled = min((x["close_ms"] for x in lines if x.get("kind") == "cancel" and x.get("coin") == sig["coin"]
                     and x.get("setup_id") == sig["setup_id"] and sig["signal_ms"] < x["close_ms"] <= instant_ms),
                    default=None)
    end_of_idea = min(life, cancelled) if cancelled is not None else life
    out = []
    got = _written(lines, sig, "filled")
    if got is not None:
        f = {"status": FILLED, "price": got["price"], "hour_t": got["hour_t"], "how": got["how"]}
    else:
        pub = sig.get("published_ms")
        if pub is None:
            pub = (_written(lines, sig, "published") or {}).get("published_ms")
        if pub is None:
            f = {"status": UNFILLED if instant_ms >= end_of_idea else PENDING, "idea_end_ms": end_of_idea,
                 "reason": "never_published"}
        else:
            f = fill(dict(sig, published_ms=pub), r, instant_ms, hourly=hourly, cancelled_ms=cancelled)
        if f["status"] == NOT_EVALUABLE:
            if instant_ms < end_of_idea:
                return []
            return [_trade_line(r, sig, "end", "end", end_of_idea, status=NOT_EVALUABLE, net_r=None,
                                exit_kind=None, reason=f"the theoretical fill is not evaluable: {f['reason']}")]
        if f["status"] == UNFILLED:
            return [_trade_line(r, sig, "unfilled", "unfilled", f["idea_end_ms"], reason=f["reason"])]
        if f["status"] == PENDING:
            if m.get("unavailable"):
                return [_trade_line(r, sig, "unfilled", "unfilled", instant_ms, reason="market_unavailable")]
            return []
        out.append(_trade_line(r, sig, "step", "filled", _close_after(f["hour_t"] + unit, r), price=f["price"],
                               hour_t=f["hour_t"], how=f["how"]))
    got = _written(lines, sig, "exited")
    if got is not None:
        g, exit_close = {"kind": got["exit_kind"], "price": got["price"], "hour_t": got["hour_t"]}, got["close_ms"]
    else:
        g = manage(sig, f, r, instant_ms, hourly=hourly)
        if g["status"] == OPEN and m.get("unavailable"):
            last = max((k for k in hourly if k["t"] + unit <= instant_ms), key=lambda k: k["t"])
            g, exit_close = {"kind": FORCED_END, "price": _s(last["c"]), "hour_t": last["t"], "gap": False}, \
                instant_ms
        elif g["status"] == OPEN:
            return out
        else:
            exit_close = _close_after(g["hour_t"] + unit, r)
        out.append(_trade_line(r, sig, "step", "exited", exit_close, exit_kind=g["kind"], price=g["price"],
                               hour_t=g["hour_t"], gap=g["gap"]))
    if _written(lines, sig, "end") is not None:
        return out
    trade = {"s": sig["s"], "E": sig["E"], "P": sig["P"], "fill_price": f["price"], "fill_hour_t": f["hour_t"],
             "exit_price": g["price"], "exit_hour_t": g["hour_t"]}
    ev = evaluate(trade, r, fee_rate=sig["costs"]["fee_rate"], funding=funding, prices=prices)
    if ev["status"] != "evaluated":
        return out
    tw = NA
    if sig["mode"] == RS:
        rc = sig.get("reference_costs") or {}
        ref = markets.get(sig["reference"])
        if ref is None and rc.get("fee_rate") is not None and rc.get("entry_slip") is not None:
            return out                                     # the reference's data at a later close: the end waits
        rh, rf, _ = _market_data(ref or {})
        tw = witness(trade, mode=sig["mode"], hourly=rh, funding=rf, fee_rate=rc.get("fee_rate"),
                     slip=rc.get("entry_slip"))
        if tw["status"] != "evaluated" and rc.get("fee_rate") is not None and rc.get("entry_slip") is not None:
            return out                                     # a reference hour or rate missing: the end waits for it
    out.append(_trade_line(r, sig, "end", "end", exit_close, status="evaluated", exit_kind=g["kind"],
                           fill_price=f["price"], fill_hour_t=f["hour_t"], exit_price=g["price"],
                           exit_hour_t=g["hour_t"], gross_r=ev["gross_r"], fees_r=ev["fees_r"],
                           funding_r=ev["funding_r"], net_r=ev["net_r"], witness=tw, **{"return": ev["return"]}))
    return out


def measure_close(universe: str, lines: list, candidates: list, markets: dict, rules, instant_ms: int, *,
                  replay: bool) -> list:
    """C4 for one universe at the 4h close `instant_ms`: the lines to append to the registry. First the admitted
    signals still alive are followed — fills, unfilled ends, exits, results — reading what the registry already holds;
    then the theoretical portfolio is read (`book`) and this close's signals are admitted in M4's order (`admit`).
    Pure: the same `lines` and inputs give the same lines; a line already written with the same content is not
    returned again, one that would differ is returned, for the registry to refuse it.

    `replay`: True when the close is replayed from the archive — the fill starts `replay_publication_delay_hours`
    after the close; False live — it starts at the idea's effective publication, the candidate's `published_ms` when
    known, else the `published` line appended once the idea is out (08 « Publication »).

    `candidates`: the universe's assets at this close, each `{"plan": its M5 output at the previous close, "now": its
    M5 output at this close, "rank": its M4 row at this close, "market": its reference's M1 output at this close,
    "four_h": its 4h candles, "volume_x_4h", "tick": its price step now, "published_ms"}`. `markets`: `{coin:
    {"hourly": its 1h candles, "funding": {hour_ms: rate}, "fees": {"deployer_fee_scale", "growth_mode"},
    "liquidity_rank", "unavailable"}}`, the references included."""
    r = _rules(rules)
    upto = [x for x in lines if _mine(r, x) and x["close_ms"] <= instant_ms]
    before = [x for x in upto if x["close_ms"] < instant_ms]
    written = {x["id"]: {k: v for k, v in x.items() if k != "schema"} for x in upto if x.get("id")}
    ended = {_trade_key(x) for x in before if x["kind"] in ("end", "unfilled")}
    out = []
    for sig in (x for x in before if x["kind"] == "signal" and x.get("universe") == universe):
        if _trade_key(sig) not in ended:
            out += follow(sig, upto, markets, r, instant_ms)
    #: the portfolio before this close's admissions: every trade line up to now, never this close's own decisions
    state = [x for x in upto if not (x["close_ms"] == instant_ms and x.get("event") in ("signal", "not_admitted"))]
    port = book(state + out, r, instant_ms, universe=universe)
    ready = sorted((c for c in candidates if (c.get("rank") or {}).get("status") == "ready"),
                   key=lambda c: c["rank"]["position"])
    signals = []
    for c in ready:
        x = signal(c["plan"], c["market"], r, instant_ms, four_h=c.get("four_h") or [],
                   volume_x_4h=c.get("volume_x_4h"), now=c.get("now"))
        if x["status"] == "signal":
            signals.append((c, x))
    decided = admit([{"coin": x["coin"], "factor": x["factor"]} for _c, x in signals], port, r, instant_ms)
    out += [_signal_line(r, universe, c, x, d, markets, instant_ms, replay)
            for (c, x), d in zip(signals, decided)]
    seen, fresh = set(), []
    for x in out:
        if x["id"] in seen or written.get(x["id"]) == x:
            continue
        seen.add(x["id"])
        fresh.append(x)
    return fresh


def _signal_line(r: Rules, universe: str, c: dict, x: dict, d: dict, markets: dict, instant_ms: int,
                 replay: bool) -> dict:
    """The admitted signal's line — everything its follow reads: its plan, `E` rounded toward `N` and `P` away from
    the entry at the price step in force (03 « Cas limites »; `C` kept raw), its costs, its publication — or, not
    admitted, a selection line with its reason (M4: « débit du jour atteint », « portefeuille plein », « déjà
    tenu »)."""
    plan, s = c["plan"], x["s"]
    base = {"universe": universe, "coin": x["coin"], "side": x["side"], "s": s, "signal_ms": instant_ms,
            "window": x["window"], "factor": x["factor"], "weight_r": d["weight_r"],
            "rank": c["rank"].get("rank"), "position": c["rank"].get("position")}
    if d["status"] != ADMITTED:
        line = r.identity(mode=plan["mode"], kind="selection", instant_ms=instant_ms, setup_id=plan["setup_id"])
        line.update(base, id=_line_id(r, x["coin"], plan["setup_id"], instant_ms, "not_admitted"),
                    event="not_admitted", status=d["status"])
        return line
    tick = c.get("tick")
    E, P = D(plan["E"]), D(plan["P"])
    if tick is not None:
        E, P = _tick(E, D(str(tick)), s == SHORT), _tick(P, D(str(tick)), s == SHORT)
    m = markets.get(x["coin"]) or {}
    costs = market_costs(r, x["coin"], fees=m.get("fees"), liquidity_rank=m.get("liquidity_rank"))
    ref_costs = None
    if plan["mode"] == RS:
        rm = markets.get(x["reference"]) or {}
        ref_costs = market_costs(r, x["reference"], fees=rm.get("fees"), liquidity_rank=rm.get("liquidity_rank"))
    published = c.get("published_ms")
    line = r.identity(mode=plan["mode"], kind="signal", instant_ms=instant_ms, setup_id=plan["setup_id"])
    line.update(base, id=_line_id(r, x["coin"], plan["setup_id"], instant_ms, "signal"), event="signal",
                reference=x["reference"], close=x["close"], N=plan["N"], I=plan.get("I"), E=_s(E), P=_s(P),
                C=plan["C"], E_raw=plan["E"], P_raw=plan["P"], tick=_s(tick),
                published_ms=publication_ms(instant_ms, None, r) if replay
                else None if published is None else publication_ms(instant_ms, published, r),
                published_from="replay" if replay else "effective" if published is not None else "awaited",
                fill_candle=r.doc["parameters"]["M6"]["fill_candle"]["value"], costs=costs,
                reference_costs=ref_costs)
    return line


# == M9 · THE MEASURES, READ FROM THE REGISTRY ONLY ====================================================================

def aggregate(lines: list, rules, instant_ms: int) -> dict:
    """03 M9 « Les mesures » and 08, from the registry's lines only — every figure the administration shows is one of
    these, re-read from the lines, never recomputed elsewhere: per universe × mode × side (`rows`), and per setup
    within them, descriptively (`by_setup`); never added together, no total. Theoretical only: a line that is not
    this system's theoretical line is refused, never mixed in.

    Per row: `signals` (admitted), `unfilled`, `unfilled_rate` over the signals whose fate is known (filled or
    unfilled), `trades` (ended and evaluated), `not_evaluable` (ended, its result missing a rate or a price: counted
    apart, rev. 5 M9-8), `forced_ends` (counted, and readable apart), `win_rate` (R net > 0), `mean_r_net` (simple)
    and `mean_r_net_factor_weighted`, `profit_factor` (none without a loss; an R net of 0 counts on neither side,
    M9-3), `worst_streak` (most consecutive losses, R net < 0, in exit order: M9-4), `windows` and `window_means`,
    the one `interval` on the displayed mean (M9-5), and the `witness` (relative strength; « not applicable » in
    absolute trend)."""
    r = _rules(rules)
    for x in lines:
        if x.get("system_id") != r.doc["id"] or x.get("kind") not in ("market", "selection", "plan", "cancel",
                                                                     "signal", "unfilled", "step", "end"):
            raise ValueError("only this system's theoretical registry lines are measured: an executed result never "
                             "shares their table")
    own = [x for x in lines if _mine(r, x) and x["close_ms"] <= instant_ms and x.get("universe")]
    groups, by_setup = {}, {}
    for x in own:
        if x["kind"] in ("signal", "unfilled", "step", "end"):
            key = (x["universe"], x["mode"], x["side"])
            groups.setdefault(key, []).append(x)
            by_setup.setdefault(key + (x["setup_id"],), []).append(x)
    names = ("universe", "mode", "side", "setup_id")
    level = r("M9", "interval_level")
    rows = [dict(zip(names, k), **_row(v, k[1], level)) for k, v in sorted(groups.items())]
    setups = [dict(zip(names, k), **_row(v, k[1], level)) for k, v in sorted(by_setup.items())]
    return {"system_id": r.doc["id"], "version": r.doc["version"], "sha256": r.doc["sha256"], "as_of_ms": instant_ms,
            "rows": rows, "by_setup": setups}


def _row(lines: list, mode: str, level: D) -> dict:
    signals = [x for x in lines if x["kind"] == "signal"]
    unfilled = {_trade_key(x) for x in lines if x["kind"] == "unfilled"}
    filled = {_trade_key(x) for x in lines if x["kind"] == "step" and x.get("event") == "filled"}
    exited = {_trade_key(x) for x in lines if x["kind"] == "step" and x.get("event") == "exited"}
    ends = sorted((x for x in lines if x["kind"] == "end" and x.get("net_r") is not None),
                  key=lambda x: (x["exit_hour_t"], x["coin"]))
    unknown = {_trade_key(x) for x in lines if x["kind"] == "end" and x.get("net_r") is None}
    known = len(unfilled) + len(filled)
    rn = [D(x["net_r"]) for x in ends]
    n = len(rn)
    wins, losses = [v for v in rn if v > 0], [v for v in rn if v < 0]
    weights = [D(x["factor"]) for x in ends]
    streak = worst = 0
    for v in rn:
        streak = streak + 1 if v < 0 else 0
        worst = max(worst, streak)
    windows = {}
    for x, v in zip(ends, rn):
        windows.setdefault(x["window"], []).append(v)
    mean = sum(rn, D(0)) / n if n else None
    out = {"signals": len(signals), "unfilled": len(unfilled),
           "unfilled_rate": _s(D(len(unfilled)) / known) if known else None,
           "trades": n, "not_evaluable": len((exited - {_trade_key(x) for x in ends}) | unknown),
           "forced_ends": sum(1 for x in ends if x["exit_kind"] == FORCED_END),
           "win_rate": _s(D(len(wins)) / n) if n else None, "mean_r_net": _s(mean),
           "mean_r_net_factor_weighted": _s(sum((w * v for w, v in zip(weights, rn)), D(0)) / sum(weights, D(0)))
           if n else None,
           "profit_factor": _s(sum(wins, D(0)) / -sum(losses, D(0))) if losses else None,
           "worst_streak": worst, "windows": len(windows),
           "window_means": {k: _s(sum(v, D(0)) / len(v)) for k, v in sorted(windows.items())},
           "interval": _interval(windows, mean, n, level)}
    if mode == AT:
        out["witness"] = NA
    else:
        twins = [(D(x["return"]), D(x["witness"]["return"])) for x in ends
                 if isinstance(x.get("witness"), dict) and x["witness"].get("status") == "evaluated"]
        out["witness"] = {"trades": len(twins),
                          "mean_trade_return": _s(sum((a for a, _b in twins), D(0)) / len(twins)) if twins else None,
                          "mean_witness_return": _s(sum((b for _a, b in twins), D(0)) / len(twins)) if twins else None}
    return out


def _interval(windows: dict, mean, n: int, level: D) -> dict:
    """rev. 5, M9-5: on the displayed mean `m = Σ n_v·m_v ÷ Σ n_v` (`m_v` the mean of the `n_v` trades born in window
    `v`, `W` windows), the standard error `√(W ÷ (W − 1)) · √(Σ n_v²·(m_v − m)²) ÷ Σ n_v` and Student's quantile at
    `W − 1` degrees, at the version's `M9.interval_level`; fewer than two windows: no interval."""
    w = len(windows)
    if w < 2:
        return {"status": TOO_FEW_WINDOWS, "level": _s(level), "windows": w, "trades": n}
    spread = sum((D(len(v)) ** 2 * (sum(v, D(0)) / len(v) - mean) ** 2 for v in windows.values()), D(0))
    se = (D(w) / (w - 1)).sqrt() * spread.sqrt() / n
    t = ms.student_t_quantile(1 - (1 - level) / 2, w - 1)
    return {"status": "computed", "level": _s(level), "windows": w, "trades": n, "se": _s(se),
            "t": _s(t), "low": _s(mean - t * se), "high": _s(mean + t * se)}
