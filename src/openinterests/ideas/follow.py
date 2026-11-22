"""THE REFERENCE FOLLOW, PURE — Momentum Breakout Swing, mandate §3 and §3bis.

A `Leg` follows one long position from its entry to its outcome, fed with
the Hyperliquid mark and oracle prices in the order they were received, the
CLOSED 4-hour candles, and at the end the hourly funding rates. The same
class follows the plan's reference outcome (from the fiche's entry) and a
taken trade (from its declared execution); `apply` writes both into the
shared fiche (`record.py`), whose format this module never redefines.

THE RULES, in the order an observation is judged:
1. A silence of MORE than 10 seconds since the previous observation, or a
   dropped connection, is an interruption from a (last observation) to b
   (this one). The stop active at a can only have risen since, so a mark at
   b at or below it proves the exit, taken at b's mark ("stop crossed during
   interruption"); otherwise the order of events is unknown and the outcome
   is INCOMPLETE from a, for good. The path is still followed and shown.
   The entry counts as the first observation. UNLESS PROVED HARMLESS (Vincent,
   2026-10-06): Hyperliquid's 1-minute candles covering the WHOLE gap, their
   lowest low and highest high written in the stream (`evidence`), keep every
   level out of reach by `GAP_MARGIN` — the stop, the +2R not reached, the
   Target not sold — with no 4-hour boundary inside the gap once the trailing
   stop runs: nothing can have happened, the interruption has no effect.
   Anything short of that proof stays incomplete.
2. Once the trailing stop is active, each 4-hour boundary passed updates it
   from the candle that closed there: the more protective (higher) of the
   4-hour EMA 10 (seeded by the SMA of its first 10 closes, over the last 50
   candles) and the lowest low of the last three candles; never lower than
   before, never below the initial stop. A candle not served yet is WAITED
   for: observations queue and are replayed in order once it is served, so a
   late candle gives the same outcome as an on-time one.
3. A mark at or below the active stop exits at that mark (initial stop, or
   trailing stop once active): the first observable price.
4. The first mark at or after the 14-day limit exits at that mark; the stop
   wins over it. Rules v3 have no such limit (`time_limit_at` null): the
   stop or the trailing stop ends the position.
5. Rules v3: the first mark at or above the TARGET sells the WHOLE
   position, at that mark (the first observable price): the exit « target »
   (Vincent, 2026-10-07: « tout vendre à la Target »); the stop wins over it.
   No Target on rules v2.
6. Rules v2 only: a mark at or above +2 R activates the trailing stop on the
   whole position; it is not an exit. Rules v3 have no trailing stop
   (Vincent, 2026-10-07: « on supprime le stop suiveur »): their legs carry
   no activation.

THE RESULT: gross R = (exit − entry) / (entry − initial stop); fees are the
Hyperliquid taker rate, 0.045 %, of the notional at entry and at exit;
funding, for each hour strictly between entry and exit, is size × oracle
price × hourly rate (a long pays a positive rate), the oracle price being
the observation nearest the hour within ±10 seconds. A rate not read yet or
an hour without an oracle read leaves the result PROVISIONAL with the hours
listed, never estimated; FINAL only when nothing is missing.
"""
from __future__ import annotations

from collections import Counter
from decimal import ROUND_HALF_EVEN, Decimal

from openinterests.simulation.strategy_ema import ema

from openinterests.orders import fees as _fees
from openinterests.orders import record

D = Decimal
SECOND_MS, HOUR_MS, FOUR_HOURS_MS = 1_000, 3_600_000, 14_400_000
SILENCE_MS = 10_000                  # more than this between two observations interrupts
#: THE CANDLES ARE TRADED PRICES, THE LEVELS ARE JUDGED ON THE MARK: a level within
#: this fraction of the gap's extremes is not proved out of reach.
GAP_MARGIN = Decimal("0.005")
ORACLE_WINDOW_MS = 10_000
TAKER = D("0.00045")
EMA_N, EMA_WINDOW, LOW_N = 10, 50, 3
USD, R_UNIT = D("0.000001"), D("0.0001")
#: THE SHARE SOLD AT THE TARGET: the whole position (Vincent, 2026-10-07; a third
#: from 2026-10-02 to then).
TARGET_SHARE = D(1)


def plus_2r(entry: Decimal, stop: Decimal) -> Decimal:
    return entry + 2 * (entry - stop)


def _q(x: Decimal, unit: Decimal) -> str:
    return str(x.quantize(unit, rounding=ROUND_HALF_EVEN))


def trail_level(candles: dict, closed: list, level: Decimal) -> Decimal:
    """THE TRAILING RULE, one definition for every position that trails: the
    more protective of the 4-hour EMA 10 (seeded by the SMA of its first 10
    closes, over the last 50 closed candles) and the lowest low of the last
    three, never lower than `level`. `closed` are the openings of the closed
    candles used, in order (at least 10)."""
    ema10 = ema([candles[t]["c"] for t in closed], EMA_N)[-1]
    low3 = min(candles[t]["l"] for t in closed[-LOW_N:])
    return max(level, ema10, low3)


class Leg:
    """One long position followed on mark prices; see the module's rules."""

    def __init__(self, *, entry_price, entry_ms, stop, size, risk_usd, activation,
                 time_limit_ms, taker=TAKER, fee_confirmed=True, target=None, sales=()):
        self.entry_price, self.entry_ms = D(entry_price), int(entry_ms)
        self.initial_stop, self.size, self.risk_usd = D(stop), D(size), D(risk_usd)
        #: NONE ON RULES v3: no trailing stop, no +2R (Vincent, 2026-10-07)
        self.activation = None if activation is None else D(activation)
        self.limit_ms = None if time_limit_ms is None else int(time_limit_ms)
        #: THE REFERENCE TAKER RATE frozen on the plan (fees.py); a deployed
        #: contract's rate is not confirmed and keeps the result provisional.
        self.taker, self.fee_confirmed = D(taker), bool(fee_confirmed)
        self.target = None if target is None else D(target)
        self.sale = None                        # (t, price) of the Target sale
        #: SALES ACTUALLY MADE ON A DECLARED TRADE: (t, price, size), in order.
        self.pending_sales = sorted((int(t), D(p), D(z)) for t, p, z in sales)
        self.sold = []                          # every sale applied: (t, price, size)
        self.level = self.initial_stop          # the active stop
        self.trailing_active = False
        self.trailing_updated_ms = None
        self.boundary_done = None               # last 4-hour boundary applied
        self.exit = None
        self.incomplete = None
        self.interruptions = []
        self.observations = 0
        self.intervals = Counter()              # milliseconds → count
        self.oracle_at_hour = {}                # hour → (distance, t, oracle)
        self.last_ms = self.entry_ms            # the entry is the first observation
        self.dropped = False
        self.proof = None                       # (from, to, low, high) of the next gap
        self.queue = []                         # observations waiting for a candle
        self.waiting_for = None                 # opening of the 4-hour candle awaited

    # -- intake ---------------------------------------------------------------

    def drop(self, t_ms: int) -> None:
        """The connection dropped: the next observation follows an interruption."""
        self.queue.append(("drop", int(t_ms)))

    def evidence(self, from_ms, to_ms, *, low, high) -> None:
        """What Hyperliquid's 1-minute candles say of a whole gap: its lowest low and
        its highest high (rule 1). Judged when the observation that ends it is."""
        self.queue.append(("gap", int(from_ms), int(to_ms), D(low), D(high)))

    def observe(self, t_ms, mark, oracle, candles) -> list:
        self.queue.append(("obs", int(t_ms), D(mark), D(oracle)))
        return self.resume(candles)

    def resume(self, candles) -> list:
        """Process the queued observations in order, as far as the candles allow."""
        events = []
        while self.queue:
            item = self.queue[0]
            if item[0] == "drop":
                self.queue.pop(0)
                if item[1] >= self.entry_ms:
                    self.dropped = True
                continue
            if item[0] == "gap":
                self.queue.pop(0)
                self.proof = item[1:]
                continue
            _, t, mark, oracle = item
            need = self._candle_needed(t, mark)
            if need is not None and need not in candles:
                self.waiting_for = need
                return events
            self.waiting_for = None
            self.queue.pop(0)
            events += self._step(t, mark, oracle, candles)
        return events

    # -- the rules ----------------------------------------------------------------

    def _open(self) -> bool:
        return self.exit is None

    def _boundary(self, t: int) -> int:
        return t // FOUR_HOURS_MS * FOUR_HOURS_MS

    def _candle_needed(self, t: int, mark: Decimal) -> "int | None":
        """The opening of the 4-hour candle this observation needs, if any."""
        if not self._open() or t < self.entry_ms:
            return None
        activating = (not self.trailing_active and self.activation is not None
                      and mark >= self.activation and mark > self.level)
        if not (self.trailing_active or activating):
            return None
        boundary = self._boundary(t)
        if self.trailing_active and self.boundary_done is not None \
                and boundary <= self.boundary_done:
            return None
        return boundary - FOUR_HOURS_MS

    def _event(self, kind: str, t: int, detail: str) -> dict:
        return {"kind": kind, "at_ms": t, "detail": detail}

    def _exit(self, reason, t, price) -> dict:
        self.exit = {"reason": reason, "at_ms": t, "price": price}
        return self._event("exit", t, f"{reason} at {price}")

    def _trail(self, boundary: int, candles) -> "dict | None":
        """Update the trailing level from the candles closed at `boundary`."""
        closed = sorted(t for t in candles if t + FOUR_HOURS_MS <= boundary)[-EMA_WINDOW:]
        self.boundary_done = boundary
        if len(closed) < EMA_N:
            # Hyperliquid serves no older history for this instrument: the EMA 10
            # cannot be computed, and a level is never guessed.
            if self.incomplete is None:
                self.incomplete = {"from_ms": boundary, "reason":
                                   "4-hour history too short for the trailing stop"}
                return self._event("incomplete", boundary, self.incomplete["reason"])
            return None
        new = trail_level(candles, closed, self.level)
        if new > self.level or self.trailing_updated_ms is None:
            self.level = max(new, self.initial_stop)
            self.trailing_updated_ms = boundary
            return self._event("trailing_update", boundary, f"trailing stop {self.level}")
        return None

    def _step(self, t, mark, oracle, candles) -> list:
        if t < self.entry_ms:
            return []
        self._note_oracle(t, oracle)
        events = self._apply_sales(t)
        gap = t - self.last_ms
        interrupted = gap > SILENCE_MS or self.dropped
        if self._open():
            self.observations += 1
            self.intervals[gap] += 1
        a = self.last_ms
        self.last_ms, self.dropped = t, False
        proof, self.proof = self.proof, None
        if not self._open():
            return events
        if interrupted:
            span = f"interruption {record.iso(a)} → {record.iso(t)}"
            if mark <= self.level:
                self.interruptions.append({"from_ms": a, "to_ms": t,
                                           "effect": "exit at first observable price"})
                events.append(self._event("interruption", t, span))
                events.append(self._exit("stop crossed during interruption", t, mark))
                return events
            if proof is not None and self._out_of_reach(a, t, proof):
                self.interruptions.append({"from_ms": a, "to_ms": t, "effect": "none"})
                events.append(self._event("interruption", t, f"{span}, no level reached "
                                          f"(Hyperliquid 1-minute candles)"))
                interrupted = False
        if interrupted:
            self.interruptions.append({"from_ms": a, "to_ms": t, "effect": "incomplete"})
            events.append(self._event("interruption", t, span))
            if self.incomplete is None:
                self.incomplete = {"from_ms": a, "reason": f"{span}, order of events unknown"}
                events.append(self._event("incomplete", t, self.incomplete["reason"]))
        if self.trailing_active:
            boundary = self._boundary(t)
            start = self.boundary_done + FOUR_HOURS_MS
            for b in range(start, boundary + 1, FOUR_HOURS_MS):
                ev = self._trail(b, candles)
                if ev:
                    events.append(ev)
        if mark <= self.level:
            reason = "trailing stop" if self.trailing_active else "initial stop"
            events.append(self._exit(reason, t, mark))
            return events
        if self.limit_ms is not None and t >= self.limit_ms:
            events.append(self._exit("14-day limit", t, mark))
            return events
        if self.target is not None and self.sale is None and mark >= self.target:
            self.sale = (t, mark)
            events.append(self._event("target_reached", t, f"Target {self.target} reached at "
                                      f"{mark}: the position sold"))
            events.append(self._exit("target", t, mark))
            return events
        if not self.trailing_active and self.activation is not None and mark >= self.activation:
            self.trailing_active = True
            events.append(self._event("plus_2r", t, f"+2 R reached at {mark}"))
            ev = self._trail(self._boundary(t), candles)
            if ev:
                events.append(ev)
        return events

    def _out_of_reach(self, a: int, t: int, proof) -> bool:
        """Rule 1's proof: the evidence covers this gap, and every level stays out of
        its extremes' reach by `GAP_MARGIN`."""
        start, end, low, high = proof
        if start > a or end != t:
            return False
        if self.trailing_active and self._boundary(a) != self._boundary(t):
            return False
        if low <= self.level * (1 + GAP_MARGIN):
            return False
        if not self.trailing_active and self.activation is not None \
                and high >= self.activation * (1 - GAP_MARGIN):
            return False
        if self.target is not None and self.sale is None and high >= self.target * (1 - GAP_MARGIN):
            return False
        return True

    def _note_oracle(self, t: int, oracle: Decimal) -> None:
        hour = (t + ORACLE_WINDOW_MS) // HOUR_MS * HOUR_MS
        distance = abs(t - hour)
        if distance > ORACLE_WINDOW_MS:
            return
        best = self.oracle_at_hour.get(hour)
        if best is None or (distance, t) < (best[0], best[1]):
            self.oracle_at_hour[hour] = (distance, t, oracle)

    # -- statistics and result -------------------------------------------------------

    def _median_ms(self) -> "int | None":
        n = sum(self.intervals.values())
        if not n:
            return None
        seen, target = 0, (n - 1) // 2
        for gap in sorted(self.intervals):
            seen += self.intervals[gap]
            if seen > target:
                return gap
        return None

    def median_interval_s(self) -> "Decimal | None":
        m = self._median_ms()
        return None if m is None else D(m) / 1000

    def max_interval_s(self) -> "Decimal | None":
        return D(max(self.intervals)) / 1000 if self.intervals else None

    def funding_hours(self) -> list:
        if self.exit is None:
            return []
        first = self.entry_ms // HOUR_MS * HOUR_MS + HOUR_MS
        return [h for h in range(first, self.exit["at_ms"], HOUR_MS)]

    def _held(self, at_ms: int) -> Decimal:
        """The size still held at `at_ms`: after the Target's third, and
        after every declared sale."""
        return self.size - sum((z for t, _p, z in self.sold if t <= at_ms), D(0))

    def _apply_sales(self, t_ms: int) -> list:
        """Apply the declared sales up to `t_ms`; selling all ends the trade."""
        events = []
        while self.pending_sales and self.pending_sales[0][0] <= t_ms and self._open():
            at, price, size = self.pending_sales.pop(0)
            self.sold.append((at, price, size))
            events.append(self._event("sale_declared", at, f"{size} sold at {price}"))
            if self._held(at) <= 0:
                events.append(self._exit("sold by hand", at, price))
        return events

    def running(self, rates: dict) -> "dict | None":
        """While the position is open: how long it has been held (to the last
        observation) and the funding paid so far over the hours whose rate
        and oracle price were read — the others counted as missing, never
        estimated. None once it has exited."""
        if self.exit is not None:
            return None
        first = self.entry_ms // HOUR_MS * HOUR_MS + HOUR_MS
        paid, read, missing = D(0), 0, 0
        for h in range(first, self.last_ms + 1, HOUR_MS):
            rate, oracle = rates.get(h), self.oracle_at_hour.get(h)
            if rate is None or oracle is None:
                missing += 1
            else:
                paid += self._held(h) * oracle[2] * D(rate)
                read += 1
        return {"as_of": record.iso(self.last_ms), "held_s": (self.last_ms - self.entry_ms) // 1000,
                "funding_usd": _q(paid, USD), "funding_hours": read, "missing_hours": missing,
                "stop": str(self.level)}

    def result(self, rates: dict) -> dict:
        """The outcome in the fiche's `result` format; `rates`: hour → rate."""
        r = {"state": "open", "exit": None, "gross_r": None, "fees_usd": None,
             "funding_usd": None, "net_usd": None, "final_r_net": None, "missing": [],
             "incomplete_from": None, "incomplete_reason": None, "target_sale": None}
        if self.exit is not None:
            r["exit"] = {"reason": self.exit["reason"], "at": record.iso(self.exit["at_ms"]),
                         "price": str(self.exit["price"])}
        if self.sale is not None:
            r["target_sale"] = {"at": record.iso(self.sale[0]), "price": str(self.sale[1]),
                                "share": _q(TARGET_SHARE, R_UNIT)}
        if self.incomplete is not None:
            r.update(state="incomplete", incomplete_from=record.iso(self.incomplete["from_ms"]),
                     incomplete_reason=self.incomplete["reason"])
            return r
        if self.exit is None:
            return r
        price = self.exit["price"]
        rest = self._held(self.exit["at_ms"])
        if self.exit["reason"] == "sold by hand":
            rest = D(0)
        gross = (sum(((p - self.entry_price) * z for _t, p, z in self.sold), D(0))
                 + (price - self.entry_price) * rest)
        fees = self.taker * (self.size * self.entry_price
                             + sum((p * z for _t, p, z in self.sold), D(0)) + price * rest)
        funding, missing = D(0), []
        for h in self.funding_hours():
            rate = rates.get(h)
            read = self.oracle_at_hour.get(h)
            if read is None:
                missing.append(f"oracle price {record.iso(h)}")
            elif rate is None:
                missing.append(f"funding rate {record.iso(h)}")
            else:
                funding += self._held(h) * read[2] * D(rate)
        funding_complete = not missing
        net = gross - fees - (funding if funding_complete else D(0))
        if not self.fee_confirmed:
            missing.append(_fees.UNCONFIRMED)
        r.update(gross_r=_q(gross / self.size / (self.entry_price - self.initial_stop), R_UNIT),
                 fees_usd=_q(fees, USD), missing=missing)
        if missing:
            # Provisional: the missing hours or the unconfirmed fee named; net of
            # fees, and of funding only when every hour was read.
            r.update(state="provisional", net_usd=_q(net, USD),
                     funding_usd=_q(funding, USD) if funding_complete else None,
                     final_r_net=_q(net / self.risk_usd, R_UNIT))
        else:
            r.update(state="final", funding_usd=_q(funding, USD), net_usd=_q(net, USD),
                     final_r_net=_q(net / self.risk_usd, R_UNIT))
        return r


# -- the conditional entry (rules v3) ------------------------------------------------------

class ConditionalEntry:
    """Rules v3: the plan is sent BEFORE the move, its entry conditional on
    the price crossing the entry level. Fed with the marks from the plan's
    issuance, in order:

    - waiting: the first mark at or under the stop INVALIDATES the plan; the
      first at or above the Target closes it (the Target reached before any
      entry); a mark at or after the signal's expiry closes it (expired
      before entry); the first mark within the entry zone — at or above the
      entry level, at or under its top — TRIGGERS the reference entry, at
      that mark. A mark above the zone's top triggers nothing (noted once).
    - triggered: the Target reached once closes the approval for good (the
      reference sells its third, `Leg`); the stop reached invalidates it.

    Every closure is for good: a price back inside does not reopen it. Only
    observed marks count; interruptions are the follow's own record."""

    CLOSED = ("invalidated", "target reached", "expired before entry", "withdrawn")

    def __init__(self, fiche: dict):
        w = fiche["entry_window"]
        self.level, self.top = D(w["level"]), D(w["max_price"])
        self.stop = D(fiche["initial_stop"])
        t = fiche.get("target")
        self.target = None if t is None else D(t["price"])
        self.issued_ms = record.ms(fiche["entry"]["at"])
        self.expires_ms = record.ms(fiche["signal_expires_at"])
        self.state = "waiting"
        self.triggered = self.closed = None
        self.target_at = self.above = None
        self.observations = 0
        #: A WITHDRAWN PLAN STAYS WITHDRAWN: the operator's act (`withdraw`) is
        #: not a price event, so no replay of the marks can reopen it.
        if w["state"] == "withdrawn":
            self.state = "withdrawn"
            self.closed = (record.ms(w["closed_at"]), D(w["closed_price"]))

    def _close(self, state, t, mark, detail, kind) -> list:
        self.state, self.closed = state, (int(t), mark)
        return [{"kind": kind, "at_ms": int(t), "detail": detail}]

    def observe(self, t_ms: int, mark) -> list:
        mark = D(mark)
        if t_ms < self.issued_ms or self.state in self.CLOSED:
            return []
        self.observations += 1
        if self.target is not None and self.target_at is None and mark >= self.target:
            self.target_at = int(t_ms)
            return self._close("target reached", t_ms, mark,
                               f"Target {self.target} reached at {mark}: the occasion is "
                               f"closed for good", "entry_closed")
        if mark <= self.stop:
            return self._close("invalidated", t_ms, mark,
                               f"price {mark} at the stop {self.stop}: plan invalidated",
                               "invalidated")
        if self.state == "waiting":
            if t_ms >= self.expires_ms:
                return self._close("expired before entry", t_ms, mark,
                                   "the signal expired before any entry",
                                   "expired_before_entry")
            #: THE ORDER AT CONFIRM, NO CROSSING OF THE PIVOT (Vincent,
            #: 2026-10-02/03): the reference buys at the first mark at or
            #: under the buy limit.
            if mark <= self.top:
                self.state, self.triggered = "triggered", (int(t_ms), mark)
                return [{"kind": "triggered", "at_ms": int(t_ms),
                         "detail": f"price {mark} at or under the buy limit {self.top}"}]
        if mark > self.top and self.above is None:
            self.above = int(t_ms)
        return []

    def window(self, w: dict) -> dict:
        iso = lambda x: None if x is None else record.iso(x)
        return dict(w, state=self.state,
                    triggered_at=iso(self.triggered and self.triggered[0]),
                    triggered_price=None if not self.triggered else str(self.triggered[1]),
                    closed_at=iso(self.closed and self.closed[0]),
                    closed_price=None if not self.closed else str(self.closed[1]),
                    target_reached_at=iso(self.target_at),
                    first_above_max_at=iso(self.above))


def withdraw(fiche: dict, *, at_ms: int, mark, why: str) -> dict:
    """THE PLAN WITHDRAWN BY THE OPERATOR (Vincent, 2026-10-03): a rules-v3
    plan still waiting, never approved into a trade, closed for good with its
    reason — the first use, a plan issued under the superseded rule that
    measured from B. Raises ValueError on any other plan."""
    w = fiche.get("entry_window")
    if not w or w["state"] != "waiting" or fiche["execution"]["state"] != "not entered":
        raise ValueError("only a waiting plan with no execution can be withdrawn")
    f = dict(fiche, status="closed",
             entry_window=dict(w, state="withdrawn", closed_at=record.iso(at_ms),
                               closed_price=str(mark)))
    f["events"] = list(fiche["events"]) + [{"kind": "entry_closed", "at": record.iso(at_ms),
                                            "detail": f"withdrawn: {why}"}]
    return f


def conditional_entry(fiche: dict) -> "ConditionalEntry | None":
    return ConditionalEntry(fiche) if fiche["entry"]["mode"] == "conditional" else None


def reference_leg_at(fiche: dict, t_ms: int, price) -> Leg:
    """The reference position of a conditional plan, from its trigger: its own entry
    sets its risk — never B (Vincent, 2026-10-03); no trailing stop (2026-10-07)."""
    entry, stop = D(price), D(fiche["initial_stop"])
    return Leg(entry_price=entry, entry_ms=int(t_ms), stop=stop,
               size=fiche["size_ref"], risk_usd=D(fiche["size_ref"]) * (entry - stop),
               activation=None, time_limit_ms=None, **_fee(fiche),
               target=(fiche.get("target") or {}).get("price"))


# -- the fiche -------------------------------------------------------------------------

def _fee(fiche: dict) -> dict:
    ref = fiche["reference_fee"]
    return {"taker": ref["taker_rate"], "fee_confirmed": ref["confirmed"]}


def reference_leg(fiche: dict) -> Leg:
    return Leg(entry_price=fiche["entry"]["price"], entry_ms=record.ms(fiche["entry"]["at"]),
               stop=fiche["initial_stop"], size=fiche["size_ref"],
               risk_usd=fiche["risk_ref_usd"],
               activation=None if fiche.get("entry_window") else fiche["activation_2r_price"],
               time_limit_ms=None if fiche["time_limit_at"] is None
               else record.ms(fiche["time_limit_at"]), **_fee(fiche),
               target=(fiche.get("target") or {}).get("price"))


def trade_leg(fiche: dict) -> "Leg | None":
    """The taken trade, from its confirmed declaration; None before it."""
    ex = fiche["execution"]
    if ex["state"] != "declared" or not ex["declared"] or not ex["risk_taken_usd"]:
        return None
    #: A TESTNET EXECUTION IS NOT MEASURED on Mainnet prices (Vincent, 2026-09-30).
    if not record.measured(fiche):
        return None
    d = ex["declared"]
    entry = D(d["entry_price"])
    stop = D(fiche["initial_stop"])
    at = record.ms(d["at"])
    #: THE DECLARATION READS THE MINUTE: an execution declared in the plan's
    #: own minute may precede the plan's entry, the first observation. Nothing
    #: is observed before the plan exists, so the trade is followed from that
    #: entry at the latest; its 14-day limit still counts from the declared time.
    start = max(at, record.ms(fiche["entry"]["at"]))
    return Leg(**_fee(fiche), entry_price=entry, entry_ms=start, stop=stop, size=d["size"],
               risk_usd=ex["risk_taken_usd"],
               activation=None if fiche.get("entry_window") else plus_2r(entry, stop),
               time_limit_ms=None if fiche["time_limit_at"] is None
               else at + (record.ms(fiche["time_limit_at"]) - record.ms(fiche["entry"]["at"])),
               sales=[(record.ms(x["at"]), x["price"], x["size"]) for x in ex.get("sales", [])])


def apply(fiche: dict, ref: "Leg | None", trade: "Leg | None", rates: dict, events: list,
          entry: "ConditionalEntry | None" = None) -> dict:
    """The fiche with the legs' state written in; `events` are appended. A
    conditional plan not triggered yet has no reference leg."""
    f = dict(fiche)
    if entry is not None:
        f["entry_window"] = entry.window(fiche["entry_window"])
    if ref is not None:
        f["trailing"] = {"basis": fiche["trailing"]["basis"], "active": ref.trailing_active,
                         "level": str(ref.level) if ref.trailing_active else None,
                         "updated_at": None if ref.trailing_updated_ms is None or not
                         ref.trailing_active else record.iso(ref.trailing_updated_ms)}
        med, mx = ref.median_interval_s(), ref.max_interval_s()
        #: THE ENTRY'S OWN MARKS COUNT: a reference entered at its first mark
        #: (the order at Confirm) is followed from that mark on.
        f["follow"] = {"observations": max(ref.observations,
                                           entry.observations if entry is not None else 0),
                       "median_interval_s": None if med is None else str(med),
                       "max_interval_s": None if mx is None else str(mx),
                       "interruptions": [{"from": record.iso(i["from_ms"]),
                                          "to": record.iso(i["to_ms"]), "effect": i["effect"]}
                                         for i in ref.interruptions]}
        f["result"] = ref.result(rates)
    elif entry is not None:
        f["follow"] = dict(fiche["follow"], observations=entry.observations)
    plan_run = None if ref is None else ref.running(rates)
    trade_run = None if trade is None else trade.running(rates)
    f["running"] = None if plan_run is None and trade_run is None else {
        "plan": plan_run, "trade": trade_run}
    added = [{"kind": e["kind"], "at": record.iso(e["at_ms"]), "detail": e["detail"]}
             for e in events]
    f["trade_result"] = None if trade is None else trade.result(rates)
    # The outcome, once, when the position ends (whatever the result's state).
    for key, label in (("result", "plan"), ("trade_result", "taken trade")):
        old, new = fiche.get(key), f[key]
        if new is not None and new["exit"] is not None and (old is None or old["exit"] is None):
            at = new["exit"]["at"]
            detail = f"{label}: {new['state']}"
            if new["final_r_net"] is not None:
                detail += f", {new['final_r_net']} R"
            added.append({"kind": "outcome", "at": at, "detail": detail})
    f["events"] = list(fiche["events"]) + added
    open_trade = trade is not None and trade.exit is None
    if ref is not None:
        ended = ref.exit is not None
    else:
        ended = entry is not None and entry.state in ConditionalEntry.CLOSED
    f["status"] = "closed" if ended and not open_trade else "active"
    return f


NOTIFIED = ("plus_2r", "exit", "outcome")


def new_events(before: dict, after: dict, kinds=NOTIFIED) -> list:
    """The events `after` adds to `before` that step 4 notifies: +2 R and the end."""
    added = after["events"][len(before["events"]):]
    return [e for e in added if e["kind"] in kinds]
