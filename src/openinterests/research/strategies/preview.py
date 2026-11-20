"""THE PREVIEW (mandate §1.4, §5.1): up to ten instruments judged at the last closes, every
criterion with its value, its data instant, its state and its reason; for a selected
instrument, the plan the template would compute under the draft's risk rules, with the
dated preview capital; and the same instant under the base version. A preview explains
one instant; it measures nothing, issues nothing and sends nothing.

The reads are Hyperliquid's public ones (one capture of the asset contexts, each
instrument's Daily and 4h candles, the comparators'), every request spending from the
pacer it is given — on the VPS, the shared one; the open interest of 72 h and 24 h before
comes from the 5-minute captures under the root.
"""
from __future__ import annotations

from contextlib import nullcontext
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from openinterests.research.momentum_breakout import candles as cd
from openinterests.market import capture
from openinterests.research.momentum_breakout import indicators, pivot4h

from . import composer, plan_chart
from openinterests.market import binance
from openinterests.research.strategies import registry
from . import evaluate as ev
from . import story, template, words

D = Decimal
MAX_INSTRUMENTS = 10
#: Hyperliquid's minimum order, a read-only fact (mandate §6): shown, never reached by raising a size.
MIN_NOTIONAL = D(10)
BASES = {"reference": "the allocated capital", "hyperliquid_account_value": "the Testnet account value"}
ORDER_RULE = "An order's capital is re-read at Confirm; the order rule stays the code's until decided. Nothing is sent."
DAY, H4, HOUR = ev.DAY, ev.H4, 3_600_000
#: Daily candles read per instrument: the previous calendar year for the level matrix.
DAILY_DAYS = 800
FULL_HISTORY_DAYS = 3000


def _closed(rows: list, step: int, end_ms: int) -> list:
    return [k for k in rows if k["t"] + step <= end_ms]


def _oi_at(root):
    """(open interest 72 h before, 24 h before) of a coin at an instant, from the captures."""
    def at(coin, t):
        if not root:
            return None, None
        return (capture.open_interest_at(root, coin, t - capture.D_MINUS_3_MS),
                capture.value_at(root, coin, t - capture.D_MINUS_1_MS, capture.OI))
    return at


def cvd_intervals(*docs) -> set:
    """The candle intervals whose Binance USDⓈ-M deltas the documents' divergence criteria need (a criterion saved before
    lot C; one added now reads Binance spot, `spot_intervals`)."""
    return {ev.DIVERGENCE_TF[c["params"]["timeframe"]][1] for d in docs if d
            for c in d["selection"]["criteria"] if c["element"] == "divergence" and c["params"]["indicator"] != "rsi"
            and c["params"].get("cvd") != "spot"}


def spot_intervals(*docs) -> set:
    """THE BINANCE SPOT INTERVALS THE DOCUMENTS NEED (Builder cadrage 42, § 7, lot C): 1h for the spot Context (volume
    change, CVD), a divergence's own interval for one on spot."""
    out = set()
    for d in docs:
        for c in (d or {"selection": {"criteria": []}})["selection"]["criteria"]:
            if c.get("enabled") is False:
                continue
            if c["element"] in ev.SPOT_METRICS:
                out.add("1h")
            elif (c["element"] == "divergence" and c["params"]["indicator"] != "rsi"
                  and c["params"].get("cvd") == "spot"):
                out.add(ev.DIVERGENCE_TF[c["params"]["timeframe"]][1])
    return out


#: how far back each spot interval is read: 1h for two 24h windows and a divergence's pivots, the others as USDⓈ-M's
SPOT_DAYS = {"1h": 41, "4h": 40, "1d": 400, "1w": 1000}


#: The intraday timeframes read for a builder criterion; 4h, 1D and 1W come from the 4h
#: and Daily candles every preview reads.
INTRADAY = {"15m": "15m", "1h": "1h", "12h": "12h"}


def candle_intervals(*docs) -> set:
    """The intraday intervals the documents' builder criteria need."""
    out = set()
    for d in docs:
        for c in (d or {"selection": {"criteria": []}})["selection"]["criteria"]:
            w = (c.get("params") or {}).get("window")
            if (c["element"] == "level.condition" and c["params"]["candle"] == "1H") or (
                    c["element"] == "divergence" and c["params"]["timeframe"] == "1h"):
                out.add("1h")
            #: a composed plan's signal candle on 1h (Builder v3 §1bis); a configuration or its entry on 1h
            comp = ((d or {}).get("result") or {}).get("composition") or {}
            if "1h" in ((comp.get("entry") or {}).get("timeframe"), (comp.get("configuration") or {}).get("timeframe")):
                out.add("1h")
            #: a window's name is its timeframe whenever that timeframe is intraday (1h, 12h)
            if w in INTRADAY and (c["element"] in registry.CANDLE_KINDS or (c["element"], w) in registry.WINDOW_SOURCE):
                out.add(w)
    return out


#: THE UNITS AN EMA IS READ ON, read `indicators.EMA_HISTORY` candles deep (Builder cadrage 42, § 3, R4): a criterion's
#: EMA, an EMA against an EMA, a configuration invalidated by a close beyond an EMA
EMA_ELEMENTS = ("m.close_vs_ema", "m.ema_vs_ema")
_UNIT = {"1h": "1h", "4h": "4h", "Daily": "1D", "1D": "1D", "15m": "15m", "12h": "12h"}


def ema_units(*docs) -> set:
    """The intraday and 4h units on which the documents read an EMA (the Daily is always read deep: `DAILY_DAYS`) —
    a version on its units' closes, its Setup's unit: its limits at the trade offer EMA 20 · 50 · 200 there."""
    out = set()
    for d in docs:
        if not d:
            continue
        for c in d["selection"]["criteria"]:
            if c["element"] in EMA_ELEMENTS and c.get("enabled") is not False:
                out.add((c.get("params") or {}).get("window"))
        cfg = (((d.get("result") or {}).get("composition") or {}).get("configuration") or {})
        if any(x.get("of") == "ema" for x in cfg.get("invalidation") or ()):
            out.add(_UNIT.get(cfg.get("timeframe")))
        #: THE LIMITS CHOSEN AT THE TRADE (Builder cadrage 42, § 2): EMA 20 · 50 · 200 on the Setup's unit
        if cfg.get("timeframe"):
            out.add(_UNIT.get(cfg.get("timeframe")))
    return {u for u in out if u in ("15m", "1h", "4h", "12h")}


def capture_needs(*docs) -> tuple:
    """(the open-interest windows to read in the captures, whether the 24 h funding average is)."""
    cs = [c for d in docs if d for c in d["selection"]["criteria"]]
    return ({c["params"]["window"] for c in cs if c["element"] == "m.oi_change" and c["params"]["window"] in ("1h", "4h")},
            any(c["element"] == "m.funding" and c["params"]["window"] == "24h avg" for c in cs))


def funding_averages(root, coins, t: int) -> dict:
    """{coin: (average hourly funding over the 24 hours before `t`, captures)} — or why not:
    one pass over the 5-minute captures, at least one capture in each of the 24 hours."""
    vals, hours = {c: [] for c in coins}, {c: set() for c in coins}
    for cap in (capture._captures(root, t - 24 * 3_600_000, t) if root else ()):
        for c in coins:
            v = cap["ctx"].get(c)
            if v is not None and v[capture.FUNDING] is not None:
                vals[c].append(D(v[capture.FUNDING]))
                hours[c].add((t - cap["t_ms"]) // 3_600_000)
    return {c: ((sum(vals[c]) / len(vals[c]), len(vals[c])) if hours[c] >= set(range(24))
                else "captures missing in the last 24 h") for c in coins}


#: THE CRITERIA THAT READ BTC'S AND ETH'S DAILY CHANGES: none of them, no comparator read (timeframe mandate §3.1)
COMPARED = ("daily.relative_strength_7d", "daily.relative_strength_24h_7d", "m.relative_strength")


def needs_comparators(*docs) -> bool:
    return any(c["element"] in COMPARED and c.get("enabled") is not False
               for d in docs if d for c in d["selection"]["criteria"])


def needs_4h_comparators(*docs) -> bool:
    return any(c["element"] == "m.relative_strength" and c["params"].get("window") == "4h"
               for d in docs if d for c in d["selection"]["criteria"])


def resolve(names, served) -> list:
    """THE MARKETS' NAMES AS HYPERLIQUID SERVES THEM (Vincent, checkpoint A, 2026-10-17: kPEPE typed, KPEPE read,
    then declared unknown): a name served is kept; else the one name served that equals it but for the case; else it
    is kept as typed, and said not served. One rule for the preview and the scan."""
    served = list(served)
    by = {}
    for s in served:
        by.setdefault(s.lower(), []).append(s)
    out = []
    for n in names:
        n = str(n).strip()
        if n in served or len(by.get(n.lower(), [])) != 1:
            out.append(n)
        else:
            out.append(by[n.lower()][0])
    return list(dict.fromkeys(out))


def readings(coins: list, *, root, now_ms: int, read=cd.read, contexts=capture.read, pacer=None,
             oi_at=None, cvd=(), klines=binance.deltas, intraday=(), comparators_4h=False, oi_windows=(),
             funding_24h=False, limit=MAX_INSTRUMENTS, ctx=None, one_thread=False, compare=False, deep=(),
             spot=(), spot_klines=binance.spot_rows) -> tuple:
    """({coin: Reading}, {"four_hours", "daily", "read"} instants, the capture itself). The
    engine passes its own `limit` and the capture it already read (`ctx`), read once a close.

    ONE DECOMPRESSION PER DAY FILE (measured 2026-10-15): each market's open interest of 72 h and 24 h before
    decompressed a whole day file of captures again — two thirds of the engine pass's CPU. A caller that is ONE
    THREAD (`one_thread`: the engine) reads the markets' lookups within `capture.memo`, which is process-wide and
    so never entered by the editor's threads; the funding average stays outside it (its 288 captures, not kept).
    BTC's and ETH's Daily candles are read only when `compare`: a criterion names them (`needs_comparators`; timeframe
    mandate §5, lot 6 — never read for nothing, the engine, its re-reading and the preview alike)."""
    if not coins or len(coins) > limit:
        raise ValueError(f"a preview reads 1 to {limit} instruments")
    signal = now_ms // H4 * H4 - H4
    ctx = ctx or contexts(pacer=pacer, sizes=True)
    t = ctx["t_ms"]

    def candles(coin, interval, days):
        step = cd.INTERVAL_MS[interval]
        try:
            return _closed(read(coin, interval, now_ms - days * DAY, now_ms, pacer=pacer), step, signal + H4)
        except cd.Unavailable:
            return f"{interval} candles not served"

    #: THE JUDGED INSTANT (timeframe mandate §3.1): the hour closed by the read; the comparators' Daily closed by it
    #: beside those of the rule before, from the same read
    closed_at = now_ms // HOUR * HOUR
    comparators, closed = {}, {}
    for n in ("BTC", "ETH") if compare else ():
        got = candles(n, "1d", indicators.WINDOW + 10)
        if not isinstance(got, str):
            for out, end in ((comparators, signal), (closed, closed_at)):
                cs = [k for k in got if k["t"] + DAY <= end][-indicators.WINDOW:]
                if len(cs) >= 8:
                    out[n] = (indicators.change(cs, 1), indicators.change(cs, 7))
    four = {}
    for n in (("BTC", "ETH") if comparators_4h else ()):    # their last closed 4h change
        cs = candles(n, "4h", 2)
        if not isinstance(cs, str) and len(cs) >= 2:
            four[n] = indicators.change(cs, 1)
    averages = funding_averages(root, coins, t) if funding_24h else {}
    out = {}
    with (capture.memo() if one_thread else nullcontext()):
        for coin in coins:
            values = ctx["ctx"].get(coin)
            reads = None if values is None else {"oi_now": values[0], "mark": values[1], "funding": values[3],
                                                 "day_notional": values[4]}
            if values is None and ctx["ctx"]:
                #: NOT A MARKET HYPERLIQUID SERVES: nothing more is read for it; `run` names it
                out[coin] = ev.Reading(coin=coin, signal_candle_ms=signal, at_ms=t, daily=[], four_hours=[], ctx=None,
                                       closed_at_ms=closed_at)
                continue
            d3, d1 = (oi_at or _oi_at(root))(coin, t)
            deltas = {}
            for iv in sorted(cvd):                          # one Binance request per contract and interval
                try:
                    deltas[iv] = klines(coin, iv, now_ms - {"1h": 13, "4h": 40}.get(iv, DAILY_DAYS) * DAY,
                                        now_ms if iv == "1h" else signal + H4)
                except binance.Unavailable as exc:
                    deltas[iv] = str(exc)
            spots = {}
            for iv in sorted(spot):                         # one Binance spot request per contract and interval (lot C)
                try:
                    spots[iv] = spot_klines(coin, iv, now_ms - SPOT_DAYS[iv] * DAY,
                                            now_ms if iv == "1h" else signal + H4)
                except binance.Unavailable as exc:
                    spots[iv] = str(exc)
            bars = {}
            for iv in sorted(intraday):                     # closed by the read instant, the last 300
                step = cd.INTERVAL_MS[iv]
                try:
                    depth = max(indicators.WINDOW, indicators.EMA_HISTORY) if iv in deep else indicators.WINDOW
                    bars[iv] = _closed(read(coin, iv, now_ms - (depth + 2) * step, now_ms, pacer=pacer), step, now_ms)
                except cd.Unavailable:
                    bars[iv] = f"{iv} candles not served"
            out[coin] = ev.Reading(coin=coin, signal_candle_ms=signal, at_ms=t,
                                   daily=candles(coin, "1d", DAILY_DAYS),
                                   four_hours=candles(coin, "4h", -(-indicators.EMA_HISTORY // 6) if "4h" in deep else 40),
                                   ctx=reads, oi_d3=d3, oi_d1=d1, comparators=comparators, deltas=deltas or None,
                                   candles=bars or None, comparators_4h=four or None, spot=spots or None,
                                   oi_past={w: (capture.open_interest_at(root, coin, t - {"1h": 1, "4h": 4}[w] * 3_600_000)
                                                if root else None) for w in oi_windows} or None,
                                   funding_24h=averages.get(coin), closed_at_ms=closed_at,
                                   comparators_closed=closed)
    instants = {"four_hours": signal + H4, "daily": signal // DAY * DAY, "read": t}
    return out, instants, ctx


def _verdict(v: ev.Verdict, c: "dict | None") -> dict:
    label, where, rule = words.criterion(c) if c else ("24h volume", "read", "")
    return {"element": v.element, "label": label, "where": where, "rule": rule, "state": v.state,
            "value": v.value, "shown": words.shown(v.element, v.value), "at_ms": v.at_ms, "reason": v.reason}


def _day(iso: str) -> str:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).strftime("%-d %b")


def _clock(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).astimezone(ZoneInfo("Europe/Paris")).strftime("%H:%M:%S")


def _usd(x: Decimal) -> str:
    """Dollars in three figures: $156, $28.2, $9.06."""
    return f"${x.quantize(D(1) if x >= 100 else D('0.1') if x >= 10 else D('0.01'), rounding=ROUND_HALF_UP):f}"


def _money(x: Decimal) -> str:
    """Dollars to the cent, half up: 2.50 AVAX × 0.362 = $0.905 reads $0.91 (mandate §6)."""
    return f"${x.quantize(D('0.01'), rounding=ROUND_HALF_UP):f}"


def _bases(capital: dict) -> dict:
    """{base: (amount, how it reads)} for the bases read: the reference typed and dated,
    the account's value with its read instant."""
    out, ref, acct = {}, capital.get("reference"), capital.get("account")
    if ref:
        out["reference"] = (D(ref["amount"]), f"of ${D(ref['amount']).normalize():f} allocated capital, set {_day(ref['at'])}")
    if acct:
        out["hyperliquid_account_value"] = (D(acct["value"]), f"of {D(acct['value']).quantize(D('0.01')):f} USDC, "
                                            f"{acct['network']} account at {_clock(acct['at_ms'])}")
    return out


def capital_line(capital: dict, base: str) -> str:
    """The line that dates the preview capital (mandate §6)."""
    got = _bases(capital).get(base)
    if got is None:
        return f"Preview capital: {BASES[base]}, not read — no size. {ORDER_RULE}"
    acct = capital.get("account") or {}
    when = (f"read at {_clock(acct['at_ms'])} Paris" if base == "hyperliquid_account_value"
            else f"set {_day(capital['reference']['at'])}")
    unit = f"{got[0].quantize(D('0.01')):f} USDC" if base == "hyperliquid_account_value" else f"${got[0].normalize():f}"
    return f"Preview capital: {BASES[base]}, {unit}, {when}. {ORDER_RULE}"


def plan_rows(plan: "dict | str", capital: dict, coin: str, doc: dict, sz: int) -> list:
    """The plan block, row by row (label, figure, how it was reached): the size under the
    document's base, then under the other base beside it, the leverage the notional implies
    on the account, the $10 minimum when missed, and what the account can fund."""
    if isinstance(plan, str):
        return [["No plan", "", plan]]
    t, limit, stop = plan["target"], D(plan["buy_limit"]), D(plan["initial_stop"])
    fraction, distance = D(doc["risk"]["risk_per_plan"]), limit - stop
    share, bases = (fraction * 100).normalize(), _bases(capital)
    acct = capital.get("account")
    #: TWO PRICES (Builder v3 §1bis.4): the reference price at detection, and the worst allowed
    #: entry price — for a long, the maximum buy price — at which size, loss and RR are computed
    rr = ((D(t["price"]) - limit) / distance).quantize(D("0.1")) if distance > 0 else None
    rows = [["Reference price", plan.get("reference_price") or plan.get("plan_reference_price") or "—", "the mark at detection"],
            ["Maximum buy price", plan["buy_limit"], f"{plan['limit_basis']} · the worst allowed entry price"],
            ["Stop", plan["initial_stop"], "one step under C"],
            ["Target", t["price"], f"{t['kind']} · {_day(t['level_at'])}" if t.get("level_at") else t["kind"]],
            ["Risk-reward", "—" if rr is None else f"{rr:f} R", "at the maximum buy price"]]
    if plan.get("structure_high"):
        rows.insert(2, ["B (structure high)", plan["structure_high"],
                        "recognises the structure; not the execution price"])
    first = doc["risk"]["capital_base"]
    notional_used = None
    for base in sorted(bases, key=lambda b: b != first):
        amount, how = bases[base]
        size = template.size_at(amount, fraction, distance, sz)
        notional, risk = size * limit, size * distance
        under = " · under the $10 minimum" if notional < MIN_NOTIONAL else ""
        if base == first:
            notional_used = notional
            lev = f" · {(notional / D(acct['value'])).quantize(D('0.01')):f}× the account" if acct and D(acct["value"]) > 0 else ""
            rows += [["Size", f"{size:f}", f"{coin} · {_usd(notional)}{lev}{under} · at the maximum buy price"],
                     ["Loss at the stop", _money(risk), f"{share:f} % {how} · at the maximum buy price"]]
        else:
            rows.append(["On the account" if base == "hyperliquid_account_value" else "On the allocated capital",
                         _money(risk), f"{share:f} % {how} · {size:f} {coin} · {_usd(notional)}{under}"])
    if acct and notional_used is not None:
        w = D(acct["withdrawable"])
        rows.append(["Withdrawable", f"{w.quantize(D('0.01')):f} USDC", "a capacity, not a base · " + (
            "covers this notional without leverage" if w >= notional_used else
            "cannot fund it" if w <= 0 else f"this notional needs {(notional_used / w).quantize(D('0.01')):f}× leverage")])
    return rows


def trade_block(rows: list, coin: str) -> "dict | None":
    """THE PLAN AS THE TRADE PAGE'S VALIDATED « TRADE » BLOCK SAYS IT (#746, pinned in `strategies/web/VALIDATED.json`;
    Vincent, 2026-10-29: the Builder preview reuses it, no other layout): Entry · Stop · Target · RR · Risk · Size in its
    words — « ≤ $11.211 » at once (« ≥ » a Short), « $10.989 · limit » for a limit —, and its status line, « Not
    takeable · » and why, or nothing."""
    from openinterests.research.momentum_breakout import trade_view as tv
    from openinterests.app import ui
    by = {r[0]: r for r in rows}
    if "No plan" in by or "Stop" not in by:
        return None
    lim = by.get("Limit")
    w = lim or by.get("Maximum buy price") or by.get("Minimum sell price")
    px = D(w[1])
    entry = f"{ui.price_text(px)} · limit" if lim else f"{'≤' if w[0] == 'Maximum buy price' else '≥'} {ui.price_text(px)}"
    size = D(by["Size"][1])
    ex = by.get("Execution")
    takeable = ex is None or ex[1] == "Within the trader's limits today"
    #: EVERY ROW OF THE BLOCK, in its order: the two the desk alone reads (the book at the stops after this trade, the
    #: order's leverage) « — » here, as the block says a figure it has not; its status line, as the block's: empty when the
    #: plan can be taken, « Not takeable · » and why otherwise
    return {"rows": [["Entry", entry], ["Stop", ui.price_text(D(by["Stop"][1]))], ["Target", ui.price_text(D(by["Target"][1]))],
                     ["RR", by["Risk-reward"][1].replace(" R", "")], ["Risk", by["Loss at the stop"][1]], ["At the stops after", "—"],
                     ["Size", f"{size.normalize():f} {ui.short(coin)} · ${tv._q(size * px, '1'):,}"], ["Leverage", "—"]],
            "status": "" if takeable else "Not takeable · " + ex[2],
            "entry": ui.price_text(px), "stop": ui.price_text(D(by["Stop"][1])), "target": ui.price_text(D(by["Target"][1]))}


def _limit_words(doc: dict, long: bool) -> str:
    """A limit's rule in the page's words: « at B », « 1 % under the close », « on the level »."""
    from . import configuration as cf
    o = cf.read(doc)["entry"]["order"]
    if o["price"] == "at_b":
        return "at B" if long else "at B′"
    if o["price"] == "breakout_level":
        return "on the level"
    return f"{(D(o['pct']) * 100).normalize():f} % {'under' if long else 'above'} the close"


def at_order(doc: dict, r, a: dict, plan: dict, *, sz: int, capital_usd) -> "dict | str":
    """THE PLAN AT THE ORDER ITS ENTRY PLACES (Playbook preview, 2026-10-28): at once, unchanged — its worst allowed
    entry price; a limit at the engine's own price (`engine.entry_order`), representable as the trade sends it, its
    size, loss, risk-reward and verdict at that price, its Target in R from it (option b); a limit not beyond the stop, none."""
    from openinterests.research.machine.l4.intention import BUY, SELL, representable_price
    from . import engine
    long_ = plan["direction"] == "long"
    order = engine.entry_order(doc, r, a, {"direction": plan["direction"], "entry": {"reference_price": plan["reference_price"]},
                                           "configuration": {"structure": (a.get("configuration") or {}).get("structure") or {}}})
    if order is None or isinstance(order, str):
        return plan if order is None else order
    px = representable_price(float(D(order["price"])), side=BUY if long_ else SELL, sz_decimals=sz, ecart=D(0))
    if px is None:
        return "the limit price is not representable on this contract"
    px, stop = D(str(px)), D(plan["initial_stop"])
    #: THE STOP'S SIDE, as the order's size rule refuses it (`sizing.size_at`): a Long's limit above its stop
    if (px <= stop) if long_ else (px >= stop):
        side = "at" if px == stop else ("under" if px < stop else "above")
        return f"Limit {px.normalize():f} is {side} the stop {plan['initial_stop']}"           # as the plan writes it
    distance = abs(px - stop)
    size = template.size_at(capital_usd, D(doc["risk"]["risk_per_plan"]), distance, sz)
    if size <= 0:
        return "size below the asset's minimum step"
    #: ITS TARGET IN R FROM ITS LIMIT (Vincent, 2026-10-30, option b): the engine's own (`composer.at_limit`)
    target = composer.at_limit(plan["direction"], order["price"], plan["initial_stop"], plan["target"], sz)
    tp = D(target["price"])
    return dict(plan, target=target, order=dict(order, price=format(px.normalize(), "f")), size_ref=str(size), loss=str(size * distance),
                rr=str((abs(tp - px) / distance).quantize(D("0.1"))),
                status=composer.statuses(doc, doc["result"]["composition"], px, stop, at="the limit"))


def composed_rows(plan: "dict | str", capital: dict, coin: str, doc: dict) -> list:
    """A composed plan, row by row (label, figure, how): the two prices named by the
    direction, the stop, the Target, the risk-reward, the validity, the size and the loss at
    the worst allowed entry price, then its two statuses (Builder v3 §1bis.4–5)."""
    if isinstance(plan, str):
        return [["No plan", "", plan]]
    long = plan["direction"] == "long"
    first = doc["risk"]["capital_base"]
    amount, how = _bases(capital or {})[first]
    share = (D(doc["risk"]["risk_per_plan"]) * 100).normalize()
    st = plan["status"]
    #: AT THE ORDER'S PRICE: a limit's, named by its rule; at once, the worst allowed entry price
    o = plan.get("order")
    at = "at the limit" if o else "at the worst allowed entry price"
    entry = (["Limit", o["price"], _limit_words(doc, long)] if o else
             ["Maximum buy price" if long else "Minimum sell price", plan["worst_entry"], "the worst allowed entry price"])
    return [["Direction", "Long" if long else "Short", ""],
            ["Reference price", plan["reference_price"], plan["reference_how"]],
            entry,
            ["Stop", plan["initial_stop"], ""], ["Target", plan["target"]["price"], plan["target"]["kind"]],
            ["Risk-reward", f"{plan['rr']} R", at],
            ["Valid until", _clock(plan["valid_until_ms"]) + " Paris · " + datetime.fromtimestamp(
                plan["valid_until_ms"] / 1000, timezone.utc).strftime("%-d %b"), ""],
            ["Size", plan["size_ref"], f"{coin} · {at}"],
            ["Loss at the stop", _money(D(plan["loss"])), f"{share:f} % {how} · {at}"],
            ["Status", "Preview exploration", st["exploration"]],
            ["Execution", "Within the trader's limits today" if st["executable"] else "Not executable today",
             " · ".join(st["reasons"])]]


def _armed_row(doc: dict, coin: str, r: ev.Reading, *, ctx, capital, read, now_ms, pacer, chart) -> dict:
    """A market of a version on its units' closes (timeframe mandate §2): « entry » with its plan, « waiting » with
    its configuration and the candles left, or none; every criterion's verdict where its role reads it — Setup at
    the confirmation, Entry at the entry's close, the others at their last close."""
    from . import arming
    a = arming.state(doc, r)
    #: A NAME HYPERLIQUID DOES NOT SERVE is said so, never read as a short history (Builder v3 §4.3)
    if r.ctx is None and (ctx or {}).get("ctx") and coin not in ctx["ctx"]:
        a = dict(a, state=arming.UNDECIDABLE, configuration=None, reasons=[f"{coin} is not a Hyperliquid market name"])
    conf, crit = a["configuration"], doc["selection"]["criteria"]
    vs = arming.verdicts(doc, a)
    #: A CRITERION CONFIGURED BUT NOT COMPUTED: no verdict, the instrument incomplete — as before the mandate
    row = {"coin": coin, "selected": a["state"] == arming.ENTRY, "mark": (r.ctx or {}).get("mark"),
           "incomplete": any(v.state == ev.NOT_COMPUTED for v in a["context"]["verdicts"]),
           "armed": {"state": a["state"], "reasons": a["reasons"], "candles_left": a["candles_left"],
                     "entry_ms": a.get("entry_ms"),
                     "configuration": conf and {k: (str(v) if k != "confirmed_ms" else v) for k, v in conf.items()
                                                if k in ("kind", "timeframe", "confirmed_ms", "id")} | (
                         {"structure": {k: str(v) for k, v in conf["structure"].items()}} if conf.get("structure") else {})},
           "first": None if a["state"] == arming.ENTRY else _said(doc, (a["reasons"] or [None])[0]),
           "verdicts": [_verdict(a["context"]["universe"], None)] + [_verdict(v, c) for v, c in zip(vs, crit)],
           "passed": sum(v.state == ev.PASS for v in vs), "undecidable": sum(v.state == ev.UNDECIDABLE for v in vs),
           "plan": None, "base": None}
    chosen = _bases(capital or {}).get(doc["risk"]["capital_base"])
    if a["state"] == arming.ENTRY and chosen is None:
        row["plan_rows"] = [["No plan", "", f"{BASES[doc['risk']['capital_base']]} not read: no size"]]
    elif a["state"] == arming.ENTRY:
        try:
            daily = _closed(read(coin, "1d", now_ms - FULL_HISTORY_DAYS * DAY, now_ms, pacer=pacer), DAY, r.closed_at_ms)
        except cd.Unavailable:
            daily = []
        sz = (ctx.get("sizes") or {}).get(coin)
        row["plan"] = (composer.plan(doc, r, sz=sz, capital_usd=chosen[0], daily_full=daily, armed=a)
                       if sz is not None else "size decimals not served")
        if isinstance(row["plan"], dict):
            row["plan"] = at_order(doc, r, a, row["plan"], sz=sz, capital_usd=chosen[0])
        row["plan_rows"] = composed_rows(row["plan"], capital, coin, doc)
        if isinstance(row["plan"], dict) and chart in (None, coin):
            row["chart"] = plan_chart.from_reading(row["plan"], r)
            #: the trigger's level, named in the chart: the high (a short: the low) its close broke
            row["chart"]["named"] += arming.trigger_named(doc, a)
    #: WHAT THE ENTRY READ, for the preview's line: its close, its level, its instant
    if a.get("entry_close") is not None:
        row["armed"]["entry_close"] = str(a["entry_close"])
        row["armed"]["entry"] = [{"element": v.element, "value": v.value, "state": v.state, "reason": v.reason,
                                  "at_ms": v.at_ms} for v in a["entry_verdicts"] or []]
    return row


def _said(doc: dict, reason: "str | None") -> "str | None":
    """A reason as the preview words it: without the criterion's code before it (« RSI out of band »)."""
    for c in doc["selection"]["criteria"]:
        if reason and reason.startswith(c["element"] + ": "):
            return reason[len(c["element"]) + 2:]
    return reason


def _base_row(base: dict, r: ev.Reading) -> dict:
    """The same instant under the version `base`: selected, or its first reason — on its units' closes, its entry."""
    from . import arming, configuration
    if configuration.is_v2((base["result"] or {}).get("composition")):
        a = arming.state(base, r)
        return {"selected": a["state"] == arming.ENTRY,
                "first": None if a["state"] == arming.ENTRY else _said(base, (a["reasons"] or [None])[0])}
    b = ev.evaluate(base, r)
    return {"selected": b["selected"], "first": None if b["first"] is None else b["first"].reason}


def run(doc: dict, coins: list, *, root, now_ms: int, base: "dict | None" = None, capital: "dict | None" = None,
        read=cd.read, contexts=capture.read, pacer=None, oi_at=None, klines=binance.deltas,
        chart: "str | None" = None, spot_klines=binance.spot_rows) -> dict:
    """The preview of `doc` on `coins` (and of `base` on the same reads). Every market with a
    plan carries its chart, so the page switches market without reading again (UX review
    2026-10-09); `chart` keeps that market's alone."""
    cvd = cvd_intervals(doc, base)
    ctx = contexts(pacer=pacer, sizes=True)
    coins = resolve(coins, (ctx or {}).get("ctx") or {})
    rs, instants, ctx = readings(coins, root=root, now_ms=now_ms, read=read, contexts=contexts, pacer=pacer, ctx=ctx,
                                 oi_at=oi_at, cvd=cvd, klines=klines, intraday=candle_intervals(doc, base), deep=ema_units(doc, base),
                                 compare=needs_comparators(doc, base), comparators_4h=needs_4h_comparators(doc, base),
                                 oi_windows=capture_needs(doc, base)[0], funding_24h=capture_needs(doc, base)[1],
                                 spot=spot_intervals(doc, base), spot_klines=spot_klines)
    rows = []
    from . import configuration
    v2 = configuration.is_v2((doc["result"] or {}).get("composition"))
    for coin, r in rs.items():
        if v2:                                           # CONFIGURATION → ENTRY: its state, then its plan
            row = _armed_row(doc, coin, r, ctx=ctx, capital=capital, read=read, now_ms=now_ms, pacer=pacer, chart=chart)
            if base is not None:
                row["base"] = _base_row(base, r)
            rows.append(row)
            continue
        out = ev.evaluate(doc, r)
        #: A NAME HYPERLIQUID DOES NOT SERVE is said so, never silently dropped (Builder v3 §4.3)
        if r.ctx is None and (ctx or {}).get("ctx") and coin not in ctx["ctx"] and out["universe"].state != ev.FAIL:
            out["universe"] = ev.Verdict("universe", ev.UNDECIDABLE, None, r.at_ms,
                                         f"{coin} is not a Hyperliquid market name")
            out["first"] = out["universe"]
        row = {"coin": coin, "selected": out["selected"], "mark": (r.ctx or {}).get("mark"),
               #: a criterion configured but not computed: no verdict, the instrument incomplete
               "incomplete": any(v.state == ev.NOT_COMPUTED for v in out["verdicts"]),
               "first": None if out["first"] is None else _verdict(out["first"], None)["reason"],
               "verdicts": [_verdict(out["universe"], None)] + [
                   _verdict(v, c) for v, c in zip(out["verdicts"], doc["selection"]["criteria"])],
               "passed": sum(v.state == ev.PASS for v in out["verdicts"]),
               "undecidable": sum(v.state == ev.UNDECIDABLE for v in out["verdicts"]),
               "plan": None, "base": None}
        for v, c in zip(row["verdicts"][1:], doc["selection"]["criteria"]):
            if c["element"] == "divergence":
                v["story"] = story.tell(r, c, now_ms)
        if base is not None:
            row["base"] = _base_row(base, r)
        chosen = _bases(capital or {}).get(doc["risk"]["capital_base"])
        if out["selected"] and doc["result"]["kind"] in ("plan:4h-structure-long", "plan:composed") and chosen is None:
            row["plan_rows"] = [["No plan", "", f"{BASES[doc['risk']['capital_base']]} not read: no size"]]
        elif out["selected"] and doc["result"]["kind"] == "plan:composed":
            try:
                daily = _closed(read(coin, "1d", now_ms - FULL_HISTORY_DAYS * DAY, now_ms, pacer=pacer),
                                DAY, r.signal_candle_ms + H4)
            except cd.Unavailable:
                daily = []
            sz = (ctx.get("sizes") or {}).get(coin)
            row["plan"] = (composer.plan(doc, r, sz=sz, capital_usd=chosen[0], daily_full=daily)
                           if sz is not None else "size decimals not served")
            row["plan_rows"] = composed_rows(row["plan"], capital, coin, doc)
        elif out["selected"] and doc["result"]["kind"] == "plan:4h-structure-long":
            facts = pivot4h.structure_facts([k for k in r.four_hours if k["t"] <= r.signal_candle_ms])
            try:
                daily = _closed(read(coin, "1d", now_ms - FULL_HISTORY_DAYS * DAY, now_ms, pacer=pacer),
                                DAY, r.signal_candle_ms + H4)
            except cd.Unavailable:
                daily = []
            sz = (ctx.get("sizes") or {}).get(coin)
            row["plan"] = (template.plan(doc, {"facts": facts, "mark": r.ctx["mark"]}, sz=sz,
                                         capital_usd=chosen[0], daily=daily, decision_ms=r.at_ms)
                           if sz is not None else "size decimals not served")
            row["plan_rows"] = plan_rows(row["plan"], capital, coin, doc, sz)
            if isinstance(row["plan"], dict):                # the template's plan, anchored as the composer's
                row["plan"] = dict(row["plan"], signal_close_ms=r.signal_candle_ms + H4, structure=facts["structure"])
        if isinstance(row["plan"], dict) and chart in (None, coin):
            row["chart"] = plan_chart.from_reading(row["plan"], r)
        rows.append(row)
    for row in rows:
        if row.get("plan_rows"):
            row["trade"] = trade_block(row["plan_rows"], row["coin"])
    return {"instants": instants, "capital": capital, "instruments": rows,
            "capital_line": capital_line(capital or {}, doc["risk"]["capital_base"]),
            "cvd": binance.coverage() if cvd else None,
            "say": "A preview explains one instant. It measures nothing."}
