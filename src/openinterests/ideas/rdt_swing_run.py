"""RDT SWING, RUN AT EACH 4H CLOSE — lot C5, « Faire tourner » (framing
`openinterests-reviews/77-trade-like-a-machine/v2/17-checkpoint-final.md` §4-§6; the rules `03-specifications-des-moteurs.md`
revision 5, « Précisions de lecture » cited « rev. 5, M1-14 » and so on).

At the 4h close `close_ms`, for every market Hyperliquid classifies (`perpCategories`, every DEX; a first-DEX market it
does not list is Crypto, as Markets says it — `capture.category_of`; any other unlisted market is not covered), the
nine steps of the last released version (`system_rules.latest`) run in order — M1 for each reference, M2 to M5 for each
asset, M6 to M9 for each universe (`rdt_swing.measure_close`) — and their lines are appended to the registry
(`ideas/registry.py`) in ONE write, the market lines last.

WHAT IT READS, NOTHING ELSE — the collection that exists, Hyperliquid's public candles through the machine's one read
budget (`candles.SharedPacer`, the background's ceiling, reader `rdt-swing`):
- the captures of the asset contexts (`market/capture.py`, every five minutes): the markets listed and their types at
  the close, the 24h volume at the last daily close (M2's boxes are judged at the daily close, rev. 5 M2-5: the
  product's measure as it is) and the liquidity rank at the close (the slippage model's rank, 08 « Coûts »);
- the 1h and 4h candles kept by Markets' facts pass (`market/kept_candles.py`: its tails, the 4h composed from the
  hours), the Daily candles kept for the day (`market/daily_cache.py`) — what this run reads, the facts pass then finds
  read; Volume × is Markets' own (`kept_candles.volume_x_kept`), at the daily close (24h, M2) and at the close (4h, M4-3
  and M6);
- the price step and the deployers' fee scales (`capture.read(sizes=True)`), only when a plan or a cost needs them;
  the hourly funding of a market only while one of its theoretical trades is open or about to be.

THE STATE OF M1 IS THE REGISTRY'S (rev. 5, M1-14): each reference starts from its market line of the last close written
and the candles closed since. A reference without one — the first close of a version — starts from the 4h candles
Hyperliquid serves that day (`FOUR_H_SERVED`), read once. THAT COLD START IS SPREAD (`COLD_WEIGHT`): at most so much
history weight a close, the Crypto and Stocks references first, then by 24h volume; a market whose history is not read
yet is « not evaluable » at this close, said so, and read at a later one — the product's reads are never starved by it.

A MISSING INPUT IS « NOT EVALUABLE » FOR WHAT READS IT ONLY (03, « Donnée manquante »): a series that cannot be read
makes its market not evaluable, never the universe; nothing is guessed.

WRITTEN ONCE (M1-14: « sa ligne est écrite une fois et jamais recalculée »): a close whose market lines are in the
registry is not run again — a second run writes nothing, but the publication lines its first run could not write; a
close older than one written is refused. A run killed before its write wrote nothing: the next close resumes from the
last close written. Which lines: a selection line per asset whose reference allows plans (or whose plan is armed) —
when it does not, the reference's market line is the reason, for every asset of its universe —; a plan or
cancellation line for each plan computed or armed; the trade lines of M6 to M9; a market line per reference.

THE EFFECTIVE PUBLICATION (08 « Publication »; the instant the theoretical fill starts from): for now, the instant an
admitted signal's line is written to the registry and readable by the product's API — a `published` line appended right
after the write, with the clock's instant after it. No page reads it yet (lot R).

THE AGGREGATES THE ADMINISTRATION READS (`rdt_swing.aggregate`, pages never recompute) are written after each close,
`<root>/system-registry/<system>.v<n>.aggregate.json`, replaced whole.

Imports no order, account, execution or page module, and reads no account (`tests/test_rdt_swing_run.py` says so)."""
from __future__ import annotations

import json
import math
import os
import time
from decimal import Decimal as D
from pathlib import Path

from . import rdt_swing as rs
from . import registry, system_rules
from .strategies import levels as level_matrix
from ..market import candles as cd
from ..market import capture, daily_cache
from ..market import kept_candles as kc
from ..market.hl_info import Unavailable, post_json

SYSTEM = "rdt-swing"
HOUR, H4, DAY = 3_600_000, 14_400_000, 86_400_000
#: WHAT HYPERLIQUID SERVES OF A 4H SERIES (rev. 5, M1-14: « environ 5 000 bougies 4 h »), read once at a reference's
#: first close of a version
FOUR_H_SERVED = 5_000
#: THE DAILY HISTORY ASKED: the facts pass's longest (`markets_facts.LONG_DAYS`), which its weekly renewals keep — the
#: whole history of every Hyperliquid market today (200 days for the history box, the SMA 200 and the all-time extremes,
#: rev. 5 M2-9, M5-3)
DAILY_DAYS = 1_500
#: THE HISTORY WEIGHT A CLOSE MAY READ (the cold start's spread): five references' 4h series (`cd.weight(5 000)`: 104)
#: — about three minutes of the background's ceiling (190 a minute on Mainnet), once per version and market
COLD_WEIGHT = 520
#: Hyperliquid's `fundingHistory`: 500 rows an answer at most, weighing 20 and one more per 20 rows
FUNDING_PAGE, FUNDING_BASE, FUNDING_PER = 500, 20, 20
NOT_READ = "history not read yet at this close (cold start, spread under the read budget)"


def close_of(now_ms: int) -> int:
    """The last 4h close at or before `now_ms` (00:00, 04:00 … UTC)."""
    return now_ms // H4 * H4


def aggregate_path(root, rules: dict) -> Path:
    return registry.path(root, rules["id"]).with_name(f"{rules['id']}.v{rules['version']}.aggregate.json")


class _Reads:
    """Every Hyperliquid read of one close, through the pacer given, counted (`reads`, `weight`); each series read once
    in the run."""

    def __init__(self, root, close_ms: int, post, pacer):
        self.root, self.close, self.post, self.pacer = Path(root), close_ms, post, pacer
        self.reads, self.weight, self.history_weight = 0, 0, 0
        self._memo, self._meta = {}, None
        self._daily = daily_cache.reader(self.root, self.base)

    def base(self, coin: str, interval: str, start_ms: int, now_ms: int, **_k) -> list:
        self.reads += 1
        self.weight += cd.weight(max(0, (now_ms - start_ms) // cd.INTERVAL_MS[interval] + 1))
        return cd.read(coin, interval, start_ms, now_ms, post=self.post, pacer=self.pacer)

    def _once(self, key, fn):
        if key not in self._memo:
            try:
                self._memo[key] = fn()
            except (Unavailable, cd.Unavailable, OSError, ValueError, ArithmeticError) as exc:
                self._memo[key] = Missing(f"{key[0]} {key[1]} not read: {type(exc).__name__}: {exc}")
        got = self._memo[key]
        return got

    def hours(self, coin: str):
        return self._once(("1h", coin), lambda: kc.kept(self.root, coin, "1h", now_ms=self.close, read=self.base,
                                                        renew=False))

    def four_h(self, coin: str):
        return self._once(("4h", coin), lambda: kc.kept(self.root, coin, "4h", now_ms=self.close,
                                                        read=kc.composing(self.root, self.base), renew=False))

    def four_h_served(self, coin: str):
        def read():
            self.history_weight += cd.weight(FOUR_H_SERVED + 1)
            return self.base(coin, "4h", self.close - FOUR_H_SERVED * H4, self.close)
        return self._once(("4h-served", coin), read)

    def daily_start(self) -> int:
        return self.close - DAILY_DAYS * DAY

    def daily_covered(self, coin: str) -> bool:
        return daily_cache.covers(self.root, coin, self.daily_start())

    def daily(self, coin: str):
        def read():
            if not self.daily_covered(coin):
                self.history_weight += cd.weight(DAILY_DAYS + 1)
            return self._daily(coin, "1d", self.daily_start(), self.close, renew=False)
        return self._once(("1d", coin), read)

    def meta(self, coin: str) -> dict:
        """The size decimals and fee scale of `coin`'s DEX (`capture.read(sizes=True)` on that DEX alone, one request),
        once per DEX, when first needed: `{"sizes": {contract: decimals}, "fees": {contract: {...}}}`."""
        dex = capture.market_of(coin)
        if self._meta is None:
            self._meta = {}
        if dex not in self._meta:
            known = capture.at(self.root, self.close) or {}
            known = dict(known, markets=[dex], categories=known.get("categories") or {"-": "-"})
            try:
                got = capture.read(post=_Counting(self.post, self), sizes=True, pacer=self.pacer, known=known)
                self._meta[dex] = {"sizes": got.get("sizes") or {}, "fees": got.get("fees") or {}}
            except (Unavailable, OSError, ValueError, KeyError) as exc:
                self._meta[dex] = {"sizes": {}, "fees": {}, "reason": f"{type(exc).__name__}: {exc}"}
        return self._meta[dex]

    def funding(self, coin: str, start_ms: int):
        """{settlement hour: rate} from `start_ms` to the close (Hyperliquid's `fundingHistory`, paged)."""
        def read():
            out, since = {}, start_ms
            while True:
                hours = max(1, (self.close - since) // HOUR)
                w = FUNDING_BASE + math.ceil(min(hours, FUNDING_PAGE) / FUNDING_PER)
                if self.pacer is not None:
                    self.pacer.spend(w)
                self.reads += 1
                self.weight += w
                try:
                    rows = self.post({"type": "fundingHistory", "coin": coin, "startTime": since,
                                      "endTime": self.close})
                except Exception as exc:                    # noqa: BLE001 — a read that failed is a missing input
                    raise Unavailable(f"fundingHistory: {type(exc).__name__}") from None
                if not isinstance(rows, list):
                    raise Unavailable("fundingHistory: answer is not a list")
                last = None
                for x in rows:
                    if not isinstance(x, dict) or x.get("coin") != coin or not isinstance(x.get("time"), int):
                        raise Unavailable(f"fundingHistory: unexpected row {x!r}")
                    rate = D(str(x.get("fundingRate")))
                    if not rate.is_finite():
                        raise Unavailable("fundingHistory: a rate that is no number")
                    out[x["time"] // HOUR * HOUR] = str(rate)
                    last = x["time"]
                if len(rows) < FUNDING_PAGE or last is None or last + 1 >= self.close:
                    return out
                since = last + 1
        return self._once(("funding", coin, start_ms), read)


class _Counting:
    """`post`, its requests counted as the run's (the meta read spends its own weight from the pacer)."""

    def __init__(self, post, reads: _Reads):
        self.post, self.reads = post, reads

    def __call__(self, body):
        self.reads.reads += 1
        self.reads.weight += capture.INFO_WEIGHT
        return self.post(body)


class Missing(str):
    """A series that could not be read: its reason."""


def _ok(x) -> bool:
    return isinstance(x, list)


def _rows(x) -> list:
    return x if isinstance(x, list) else []


def _flat_levels(daily: list, four_h: list, at_ms: int) -> list:
    """EVERY OUTPUT OF THE PRODUCT'S LEVEL MATRIX (rev. 5, M2-4: `ideas/strategies/levels.py`, `matrix`), as it gives
    them: each cell's value, a cell without one left aside."""
    m = level_matrix.matrix(daily, four_h, at_ms=at_ms)
    return [c["value"] for tf in level_matrix.TIMEFRAMES for c in m[tf].values() if c.get("value") is not None]


def _armed(lines: list, close_ms: int) -> dict:
    """{coin: the plan line armed before `close_ms`}: a coin's last plan line « planned » stays armed through the lines
    that could not verify it (« not verified », « not evaluable »); a cancellation, or a plan line of any other status,
    ends it."""
    out = {}
    for x in sorted((x for x in lines if x.get("kind") in ("plan", "cancel") and x["close_ms"] < close_ms),
                    key=lambda x: x["close_ms"]):
        coin = x.get("coin")
        if x["kind"] == "cancel":
            out[coin] = None
        elif x.get("status") == "planned":
            out[coin] = x
        elif x.get("status") not in ("not_verified", rs.NOT_EVALUABLE):
            out[coin] = None
    return {c: x for c, x in out.items() if x is not None}


def _signal_plan(held: "dict | None", now: dict, close_ms: int) -> dict:
    """THE PLAN A SIGNAL IS JUDGED ON: the one armed at the close before, its `N` and `E` computed then (03 M3: they
    judge the next close « et elle seule »; M6: « N calculé à la clôture précédente »); an older one — through a close
    that could not verify it, or a close not run — arms no signal, though it keeps its frozen `I`."""
    if held is not None and held.get("close_ms") == close_ms - H4:
        return held
    return dict(now, status="not_armed")


def _universes(rules: dict) -> tuple:
    """(mode by universe, reference by relative-strength universe, every reference) as the version says them."""
    modes = rules["modes"]
    by = {u: rs.RS for u in modes[rs.RS]["universes"]}
    by.update({u: rs.AT for u in modes[rs.AT]["universes"]})
    refs = dict(modes[rs.RS]["references"])
    return by, refs, set(refs.values())


def run_close(root, close_ms: int, *, post=post_json, pacer=None, clock=time.time, rules: "dict | None" = None,
              cold_weight: int = COLD_WEIGHT) -> dict:
    """RDT Swing at the 4h close `close_ms`: the lines appended to the registry under `root` (the Momentum data folder,
    where the captures and the kept candles are), and what the run read. `post` is Hyperliquid's info endpoint,
    `pacer` the machine's shared read budget."""
    t0 = time.monotonic()
    if close_ms % H4:
        raise ValueError(f"{close_ms} is not a 4h close")
    rules = rules or system_rules.latest(SYSTEM)
    r = rs.Rules(rules)
    mine = [x for x in registry.read(root, rules["id"]) if isinstance(x, dict) and x.get("version") ==
            rules["version"] and x.get("sha256") == rules["sha256"] and isinstance(x.get("close_ms"), int)]
    written = {x["close_ms"] for x in mine if x.get("kind") == "market"}
    out = {"close_ms": close_ms, "system_id": rules["id"], "version": rules["version"], "lines": 0, "published": 0,
           "reads": 0, "weight": 0, "history_weight": 0, "cold": [], "pending": [], "not_evaluable": {}}
    if close_ms in written:
        out["published"] = _publish(root, rules, [x for x in mine if x["close_ms"] == close_ms], mine, clock)
        out.update(status="already_written", seconds=round(time.monotonic() - t0, 3))
        _write_aggregate(root, rules, close_ms)
        return out
    if written and max(written) > close_ms:
        out.update(status="behind", seconds=round(time.monotonic() - t0, 3))
        return out
    cap = capture.at(root, close_ms)
    if cap is None:
        out.update(status="no_capture", seconds=round(time.monotonic() - t0, 3))
        return out
    reads = _Reads(root, close_ms, post, pacer)
    upto = [x for x in mine if x["close_ms"] <= close_ms]
    batch, market_lines = [], []

    # -- the markets covered, their universe and mode -----------------------------------------------------------------
    mode_of_universe, rs_refs, ref_coins = _universes(rules)
    listed = {c: v for c, v in (cap.get("ctx") or {}).items() if v is not None}
    unread, invalid = set(cap.get("unread") or ()), set(cap.get("invalid") or ())
    read_dexes = set(cap.get("markets") or ()) - unread

    def gone(coin) -> bool:
        """SUSPENDED, DELISTED OR WITHOUT A QUOTE (03 « Cas limites »): absent from a capture that read its DEX and named
        it nowhere — never a DEX unread or a context invalid, which are missing data."""
        return coin not in listed and coin not in invalid and capture.market_of(coin) in read_dexes

    categories = cap.get("categories") or {}
    if not categories:
        #: THE TYPES UNREAD at this capture: the deployed markets' universes unknown — not judged, nothing cancelled
        out["not_evaluable"]["categories"] = "perpCategories not read in the capture at this close"
    universe = {}
    for coin in listed:
        u = capture.category_of(coin, categories)
        if u in mode_of_universe:
            universe[coin] = u
    volume = {c: D(v[capture.DAY_NOTIONAL]) for c, v in listed.items()}
    rank = {c: i + 1 for i, c in enumerate(sorted(volume, key=lambda c: (-volume[c], c)))}
    day_close = close_ms // DAY * DAY
    day_ctx = listed if day_close == close_ms else capture.ctx_at(root, day_close)
    volume_day = {c: D(v[capture.DAY_NOTIONAL]) for c, v in day_ctx.items() if v is not None}

    def mode_of(coin):
        return rs.AT if coin in ref_coins else mode_of_universe[universe[coin]]

    def reference_of(coin):
        return rs_refs[universe[coin]] if mode_of(coin) == rs.RS else coin

    # -- M1, each reference: from its last market line and the candles since (M1-14) ---------------------------------
    wanted = [(rs_refs[u], rs.RS, u) for u in sorted(rs_refs) if any(universe.get(c) == u for c in universe)]
    wanted += [(c, rs.AT, universe[c]) for c in sorted(universe, key=lambda c: (-volume[c], c)) if mode_of(c) == rs.AT]
    lookback = r.n("M1", "start_point_lookback_days") * r.per_day
    priors = {}
    for x in upto:
        if x.get("kind") == "market":
            key = (x.get("reference"), x.get("mode"))
            if key not in priors or x["close_ms"] >= priors[key]["close_ms"]:
                priors[key] = x
    budget = [cold_weight]

    def history(key, cost: int, read):
        """A history read under the close's cold budget: read when already read in this run, or when its weight fits
        what is left; else « not read yet »."""
        if key in reads._memo:
            return read()
        if cost > budget[0]:
            out["pending"].append(f"{key[1]}:{key[0]}")
            return Missing(NOT_READ)
        budget[0] -= cost
        return read()

    def daily_of(coin):
        if coin not in listed:
            return Missing("the market is not listed at this close")
        if ("1d", coin) in reads._memo or reads.daily_covered(coin):
            return reads.daily(coin)
        return history(("1d", coin), cd.weight(DAILY_DAYS + 1), lambda: reads.daily(coin))

    markets_out, candles = {}, {}
    for coin, mode, u in wanted:
        prior = priors.get((coin, mode))
        carry = (prior or {}).get("carry")
        daily = daily_of(coin)
        four = Missing("the market is not listed at this close") if coin not in listed else reads.four_h(coin)
        if coin in listed and (carry is None or not _ok(four) or not four
                               or carry["close_ms"] - (lookback - 1) * H4 < four[0]["t"]):
            #: NO STATE CARRIED, OR ONE OLDER THAN THE SERIES KEPT: the 4h candles Hyperliquid serves (M1-14)
            four = history(("4h-served", coin), cd.weight(FOUR_H_SERVED + 1), lambda: reads.four_h_served(coin))
            if _ok(four):
                out["cold"].append(f"{coin}:{mode}")
        candles[coin] = {"daily": daily, "four_h": four}
        m = rs.market(_rows(daily), _rows(four), rules, close_ms, mode=mode, reference=coin, prior=prior)
        why = next((x for x in (daily, four) if not _ok(x)), None)
        if why is not None:
            m["reason"] = f"{why}; {m['reason']}" if m.get("reason") else str(why)
            out["not_evaluable"][f"{coin}:{mode}"] = str(why)
        m["universe"] = u
        markets_out[(coin, mode)] = m
        market_lines.append(m)

    # -- M2 to M5, each asset; M4 and M6 to M9 per universe ------------------------------------------------------------
    armed = _armed(upto, close_ms)
    for coin, plan in sorted(armed.items()):
        if gone(coin):                              # suspended, delisted or no quote: « marché indisponible » (03)
            line = r.identity(mode=plan["mode"], kind="cancel", instant_ms=close_ms, setup_id=plan["setup_id"])
            line.update(coin=coin, side=plan["side"], s=plan["s"], status="cancelled", reason="market_unavailable",
                        I=plan.get("I"), universe=plan.get("universe"))
            batch.append(line)
    liquid_min = r("M2", "liquidity_min_volume_24h_usd")
    for u in sorted(set(universe.values())):
        coins = sorted((c for c in universe if universe[c] == u), key=lambda c: (-volume[c], c))
        levelled, inputs, vx4 = [], {}, {}
        for coin in coins:
            mode, ref = mode_of(coin), reference_of(coin)
            m = markets_out.get((ref, mode))
            if m is None:
                continue
            plans_ok = m["state"] in (rs.UP, rs.DOWN) and m.get("countermove_evaluable") and m["plans_allowed"]
            held = armed.get(coin)
            if not plans_ok and held is None:
                continue                             # the reference's market line is the reason, for every asset
            v24 = volume_day.get(coin)
            need = plans_ok and ((v24 is not None and v24 >= liquid_min) or held is not None)
            asset = {"coin": coin, "daily": [], "four_h": [], "volume_24h_usd": v24, "volume_x_24h": None,
                     "levels": None}
            why = None
            if held is not None and not need:
                #: AN ARMED PLAN, ITS REFERENCE NOT ALLOWING PLANS OR NOT EVALUABLE: « closed beyond I » still reads its
                #: own 4h close (rev. 5, M5-5) — each reason judged with what it reads
                four = candles[coin]["four_h"] if coin in candles else reads.four_h(coin)
                asset["four_h"] = _rows(four)
            if need:
                if coin in candles:
                    daily, four = candles[coin]["daily"], candles[coin]["four_h"]
                else:
                    daily, four = daily_of(coin), reads.four_h(coin)
                hours = reads.hours(coin)
                why = next((x for x in (daily, four, hours) if not _ok(x)), None)
                asset.update(daily=_rows(daily), four_h=_rows(four))
                if _ok(hours):
                    asset["volume_x_24h"] = kc.volume_x_kept(hours, day_close, 24)[0]
                    vx4[coin] = kc.volume_x_kept(hours, close_ms, 4)[0]
                if _ok(daily) and _ok(four):
                    asset["levels"] = _flat_levels(daily, four, close_ms)
            ref_candles = None
            if mode == rs.RS and ref in candles:
                ref_candles = {"daily": _rows(candles[ref]["daily"]), "four_h": _rows(candles[ref]["four_h"])}
            sel = rs.selection(asset, m, rules, close_ms, reference=ref_candles)
            if why is not None and sel["status"] == rs.NOT_EVALUABLE:
                sel["reason"] = f"{why}; {sel['reason']}"
                out["not_evaluable"][coin] = str(why)
            lv = rs.levels(asset, sel, rules, close_ms)
            levelled.append(lv)
            inputs[coin] = {"asset": asset, "market": m, "selection": sel, "held": held}
        rows = rs.ranking(levelled, rules, close_ms, volume_x_4h=vx4)
        ranked = {x["coin"]: x for x in rows}
        candidates = []
        for lv in levelled:
            coin = lv["coin"]
            got = inputs[coin]
            row = ranked.get(coin)
            line = dict(row if row is not None else got["selection"], universe=u)
            batch.append(line)
            if row is None and got["held"] is None:
                continue
            asset, m = got["asset"], got["market"]
            tick = None
            if asset["four_h"] and (row is not None and row["status"] != "without_plan" or got["held"] is not None):
                sizes = reads.meta(coin)["sizes"]
                last = [k for k in asset["four_h"] if k["t"] + H4 <= close_ms]
                if coin in sizes and last:
                    #: THE PRICE STEP IN FORCE AT THIS CLOSE, near its last close (rev. 5, M5-2)
                    tick = capture.price_step(last[-1]["c"], sizes[coin])
            pl = rs.planning(row if row is not None else lv, m, rules, close_ms, daily=asset["daily"],
                             four_h=asset["four_h"], levels=asset["levels"], tick=tick, armed=got["held"])
            if pl["kind"] in ("plan", "cancel"):
                batch.append(dict(pl, universe=u))
            if row is not None and row["status"] == "ready":
                held = got["held"]
                candidates.append({"plan": _signal_plan(held, pl, close_ms), "now": pl,
                                   "rank": row, "market": m, "four_h": asset["four_h"],
                                   "volume_x_4h": vx4.get(coin), "tick": tick, "published_ms": None})
        markets = _trade_markets(u, upto, candidates, reads, listed, rank, rules, gone)
        batch += rs.measure_close(u, upto, candidates, markets, rules, close_ms, replay=False)
    batch += market_lines
    out["lines"] = registry.append(root, batch)
    after = [x for x in registry.read(root, rules["id"]) if isinstance(x, dict) and x.get("version") ==
             rules["version"] and x.get("sha256") == rules["sha256"]]
    out["published"] = _publish(root, rules, batch, after, clock)
    _write_aggregate(root, rules, close_ms)
    out.update(status="written", reads=reads.reads, weight=reads.weight, history_weight=reads.history_weight,
               seconds=round(time.monotonic() - t0, 3), universes=sorted(set(universe.values())),
               markets=len(universe))
    return out


def _trade_markets(u: str, lines: list, candidates: list, reads: _Reads, listed: dict, rank: dict,
                   rules: dict, gone) -> dict:
    """`measure_close`'s markets for the universe `u`: each market of a signal alive or of a ready candidate, and their
    references — its 1h candles kept, its fee scale and liquidity rank (when a cost may need them), its funding while a
    theoretical trade may be filled, whether it is listed at the close. A market whose hours cannot be read is left out:
    « not evaluable », nothing new for it at this close."""
    ended = {rs._trade_key(x) for x in lines if x.get("kind") in ("end", "unfilled")}
    alive = [x for x in lines if x.get("kind") == "signal" and x.get("universe") == u and rs._trade_key(x) not in ended]
    coins = {x["coin"]: x for x in alive}
    wanted = set(coins) | {c["rank"]["coin"] for c in candidates}
    wanted |= {x.get("reference") for x in alive if x.get("mode") == rs.RS and x.get("reference")}
    wanted |= {c["market"].get("reference") for c in candidates if c["market"].get("mode") == rs.RS}
    wanted.discard(None)
    since = {}
    for x in alive:
        costs, ref_costs = x.get("costs") or {}, x.get("reference_costs") or {}
        if costs.get("fee_rate") is None or costs.get("entry_slip") is None:
            continue                                  # never filled in theory (C4): no funding to read
        since[x["coin"]] = min(since.get(x["coin"], x["signal_ms"]), x["signal_ms"])
        if x.get("mode") == rs.RS and ref_costs.get("fee_rate") is not None:
            ref = x.get("reference")
            since[ref] = min(since.get(ref, x["signal_ms"]), x["signal_ms"])
    out = {}
    #: A DEPLOYED MARKET'S FEE SCALE, read only when the version names the product's formula for it (`market_costs`):
    #: a version naming none leaves its deployed markets' costs « not evaluable » whatever is read
    fees_named = rules["parameters"]["M9"]["fee_per_side_other_dex"].get("value") == rs.PRODUCT_FEES
    for coin in sorted(wanted):
        if gone(coin):
            #: GONE FROM THE CAPTURE: its last hours kept, nothing read — a read answering nothing would empty them
            hours = (kc._load(reads.root, coin, "1h") or {}).get("rows") or []
        else:
            hours = reads.hours(coin)
        if not _ok(hours) or not hours:
            continue
        funding = {}
        if coin in since:
            got = reads.funding(coin, since[coin])
            funding = got if isinstance(got, dict) else {}
        fees = reads.meta(coin)["fees"].get(coin) if fees_named and ":" in coin and coin in listed else None
        out[coin] = {"hourly": hours, "funding": funding, "fees": fees,
                     "liquidity_rank": rank.get(coin), "unavailable": gone(coin)}
    return out


def _publish(root, rules: dict, batch: list, lines: list, clock) -> int:
    """THE EFFECTIVE PUBLICATION of each admitted signal of `batch` still awaiting it: the instant its line is written
    and readable, taken after the write (never before: the fill starts from it)."""
    done = {(x.get("coin"), x.get("setup_id"), x.get("signal_ms")) for x in lines
            if x.get("kind") == "step" and x.get("event") == "published"}
    todo = [x for x in batch if x.get("kind") == "signal" and x.get("published_from") == "awaited"
            and (x.get("coin"), x.get("setup_id"), x.get("signal_ms")) not in done]
    if not todo:
        return 0
    now_ms = int(clock() * 1000)
    return registry.append(root, [rs.published(x, now_ms, rules) for x in todo])


def _write_aggregate(root, rules: dict, close_ms: int) -> None:
    """The measures of every line written (`rdt_swing.aggregate`), replaced whole: what the administration reads."""
    lines = [x for x in registry.read(root, rules["id"]) if isinstance(x, dict) and x.get("system_id") == rules["id"]
             and x.get("version") == rules["version"] and x.get("sha256") == rules["sha256"]]
    doc = rs.aggregate(lines, rules, close_ms)
    path = aggregate_path(root, rules)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(doc, sort_keys=True, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, path)
