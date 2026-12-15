"""A MANUAL TRADE'S ASSISTED PRICES, SERVED BY THE STRATEGY EDITOR'S PROCESS (manual trade process mandate §1.3, lot 2b):
Entry Limit, Stop, Target on the chart's unit (`entry_options.manual_options`, the Builder's own levels, Fib, EMAs and
swings), from the candles of the network the order goes to, closed now and kept a minute; the preparation's own prices as
anchors. Here and not in the approval service: no order path imports the strategies package (`test_strategies_guard`) —
a price offered is only typed into the preparation, which the desk then sizes and gates as any typed price."""
from __future__ import annotations

import time
from decimal import Decimal

from openinterests.orders import manual
from openinterests.market import candles as cd
from openinterests.ideas import plans

from . import entry_options as eo

#: THE CANDLES READ PER UNIT: the unit's own for its swings and EMAs, the Daily and 4h for the key levels
READS = (("unit", 320), ("1d", 800), ("4h", 60))
#: CLOSED CANDLES DO NOT CHANGE BEFORE THEIR UNIT'S NEXT CLOSE (Vincent's test, 2026-11-03: the menu was slow to fill):
#: kept until it, an hour at most
KEEP_S = 3600
#: THE MARKET READ ONCE FOR A FEW SECONDS (Vincent, 2026-11-04: « charger les prix proposés »): Entry then Stop opened
#: within seconds read it twice; its mid only says which side of the price now an option stands — Confirm reads afresh
MARKET_KEEP_S = 5


#: THE DAILY CANDLES THE KEY LEVELS READ (framing 88, C23): last month from its first day, two months of 31 days at most
KEY_DAYS = 64

def _kept(root, coin: str, interval: str):
    """THE CLOSED CANDLES THE MACHINE ALREADY KEEPS FOR `coin` (Mainnet, 2026-11-25: every cold opening read again what
    the Markets pass had read): its 1h and 4h series (`markets_facts.CACHE`) and the engine's Daily (`daily_cache`) —
    Mainnet's candles, so only on Mainnet — as `(rows, the first instant they cover)`; None when absent or unreadable.
    Nothing written."""
    from openinterests.execution import network
    try:
        if network.current() != "mainnet":
            return None
        if interval == "1d":
            from openinterests.market import daily_cache
            doc = daily_cache._load(root, coin)
            return (doc["rows"], doc["from_day"] * daily_cache.DAY) if doc and doc["rows"] else None
        from openinterests.market import markets_facts
        doc = markets_facts._load(root, coin, interval)
        return (doc["rows"], doc["rows"][0]["t"]) if doc and doc["rows"] else None
    except Exception:                                   # noqa: BLE001 — not kept: read
        return None


def assisted(root, *, post, clock=time.time, pacer=None):
    """`run(body)` for `/api/strategies/assisted`: `{coin, unit}` → `{entry, stop, target, unknown, chosen}`, or why none
    in `unknown["*"]` — never a guessed price."""
    import threading
    cache = {}
    #: EACH SERIES ONCE PER COIN AND INTERVAL (Mainnet, 2026-11-25: the requests of one opening each read the same
    #: series, the pages' share spent before any was answered): `(coin, interval)` → `(kept at, its last close, the
    #: first instant it covers, its closed candles)`, served to every unit that needs it, sliced. A series a deferred
    #: request read is kept the same way (Codex adversarial review of fbefbab2): asked again, only the rest is read
    series_kept = {}
    #: ONE READ IN FLIGHT PER SERIES AND FOR THE MARKET: the requests asking it meanwhile wait for its answer
    flights, flying = {}, threading.Lock()

    def once(key, fetch):
        """`fetch()` for the first request asking `key`; those asking it before it answers wait for that answer — a
        value, a wait or an exception, theirs as well."""
        with flying:
            f = flights.get(key)
            mine = f is None
            if mine:
                f = flights[key] = {"done": threading.Event()}
        if mine:
            try:
                f["got"] = ("ok", fetch())
            except BaseException as exc:            # noqa: BLE001 — said to every request waiting for it
                f["got"] = ("raise", exc)
            finally:
                with flying:
                    flights.pop(key, None)
                f["done"].set()
        elif not f["done"].wait(2 * cd.PAGES_WITHIN_S + 10):
            raise cd.Deferred(1)
        kind, value = f["got"]
        if kind == "raise":
            raise value
        return value

    def series(coin, interval, n, now_ms):
        """The closed candles of `coin` on `interval` from `n` candles before `now_ms` — kept, the machine's (`_kept`)
        or read; else the wait (`cd.Deferred`) or why not read."""
        step = cd.INTERVAL_MS[interval]
        start, last = now_ms - n * step, now_ms // step * step - step
        #: ITS FIRST CANDLE, THE ONE HOLDING `start`, as Hyperliquid answers a read from it (Codex review of 54937043:
        #: sliced from the next one, 319, 799 and 59 candles instead of 320, 800 and 60)
        first = start // step * step

        def fresh(e):
            return isinstance(e, tuple) and e[1] == last and e[2] <= first and time.monotonic() - e[0] <= KEEP_S

        def fetch():
            e = series_kept.get((coin, interval))
            if fresh(e):
                return e
            got = _kept(root, coin, interval)
            if got is not None and got[0][-1]["t"] == last and got[1] <= first:
                e = (time.monotonic(), last, got[1], got[0])
            else:
                try:
                    rows = cd.read(coin, interval, start, now_ms, post=post, pacer=pacer)
                except cd.Deferred as later:        # its bound reached: the request answers the wait
                    return later
                except Exception as exc:            # noqa: BLE001 — not read: said, never guessed
                    return f"{interval} candles not read ({type(exc).__name__})"
                e = (time.monotonic(), last, first, rows)
            for k in [k for k, x in list(series_kept.items()) if time.monotonic() - x[0] > KEEP_S]:
                series_kept.pop(k, None)                    # what no request may serve any more, forgotten
            series_kept[(coin, interval)] = e
            return e
        for _ in range(3):                          # the read in flight was for fewer candles: asked again
            e = series_kept.get((coin, interval))
            if not fresh(e):
                e = once(("series", coin, interval), fetch)
            if not isinstance(e, tuple):
                return e
            if fresh(e):
                return [r for r in e[3] if r["t"] >= first]
        return cd.Deferred(1)

    def candles(coin, unit, now_ms):
        """THE UNIT'S, THE DAILY AND THE 4H CANDLES THE OPTIONS ARE COMPUTED FROM (each a list, or why not read); a wait
        (`cd.Deferred`) raised while one of them is not read yet."""
        roles = [(unit if r == "unit" else r, n) for r, n in READS]
        #: EACH INTERVAL READ ONCE, AS LONG AS ITS LONGEST USE (the 4h unit's 320 serves the key levels' 60)
        need = {}
        for interval, n in roles:
            need[interval] = max(need.get(interval, 0), n)
        #: THE SERIES ASKED TOGETHER (2026-11-04: one after the other, 0.38 s each from the VPS)
        from concurrent.futures import ThreadPoolExecutor
        from openinterests.account.files import carried
        with ThreadPoolExecutor(max_workers=len(need)) as pool:              # each read in the request's context
            got = dict(zip(need, pool.map(carried(lambda kv: series(coin, kv[0], kv[1], now_ms)), list(need.items()))))
        later = [x for x in got.values() if isinstance(x, cd.Deferred)]
        if later:
            raise cd.Deferred(max(x.seconds for x in later))

        def cut(interval, n):
            rows = got[interval]
            return rows if isinstance(rows, str) else \
                [r for r in rows if r["t"] >= (now_ms - n * cd.INTERVAL_MS[interval]) // cd.INTERVAL_MS[interval]
                 * cd.INTERVAL_MS[interval]]
        return tuple(cut(i, n) for i, n in roles)

    def options(coin, unit, d, mid, sizes, now_ms, read):
        """The options of `unit` for the preparation `d`, each carrying its unit and the close it was computed at."""
        unit_c, daily, four = read
        out = eo.manual_options(unit_c, daily, four, unit=unit, at_ms=now_ms, direction=d.get("direction", "long"),
                                price=Decimal(str(mid)), entry=d.get("entry") if d.get("kind") == "limit" else None,
                                stop=d.get("stop"), target=d.get("target"), sz=sizes[coin],
                                reference="price" if d.get("reference") == "price" else "entry",
                                #: THE MOVE A FIB'S PRICE WAS TAKEN ON (R2): kept, first, whatever the unit shown
                                frozen=(d.get("entry_opt") or {}).get("move") if d.get("kind") == "limit" else None)
        #: EACH OPTION ITS UNIT AND THAT UNIT'S LAST CLOSE — a move's levels their move's (a 4H move kept, read on 1H)
        def stamped(o):
            u = o.get("unit") or unit
            return dict(o, unit=u, close_ms=manual.last_close(u, now_ms))
        for k in ("entry", "stop", "target"):
            out[k] = [stamped(o) for o in out.get(k) or ()]
        out["moves"] = [dict(m, levels=[stamped(o) for o in m.get("levels") or ()]) for m in out.get("moves") or ()]
        #: A MARKET WITHOUT CANDLES ON THIS UNIT SAYS SO (Vincent's test, 2026-11-06: ZEC's windows empty on Testnet,
        #: its reasons kept but never shown) — the window's one line, never an empty list
        if isinstance(unit_c, list) and not unit_c and not any(out[k] for k in ("entry", "stop", "target")):
            out["unknown"] = dict(out.get("unknown") or {}, **{"*": f"No {eo.ui_unit(eo.MANUAL_UNITS[unit])} candles for {coin}"})
        return out

    def key_levels(coin: str) -> dict:
        """THE CHART'S KEY LEVELS (framing 88, lot 3): `levels.key_levels` on the closed Daily and 4h candles, the same
        series the assisted prices read; a wait or why none, never a guessed level."""
        from . import levels
        now_ms = int(clock() * 1000)
        #: LAST MONTH FROM ITS FIRST DAY: 62 days at most before today, read in whole
        got = [series(coin, "1d", KEY_DAYS, now_ms), series(coin, "4h", 60, now_ms)]
        later = [x for x in got if isinstance(x, cd.Deferred)]
        if later:
            return {"wait": max(x.seconds for x in later)}
        why = next((x for x in got if isinstance(x, str)), None)
        if why:
            return {"key_levels": [], "unknown": why}
        return {"key_levels": levels.key_levels(got[0], got[1], at_ms=now_ms)}

    def run(body: dict) -> dict:
        coin, unit = str(body.get("coin") or ""), str(body.get("unit") or "")
        none = {"unit": unit, "entry": [], "stop": [], "target": []}
        #: A BUILDER'S MARKET LISTED ON ITS OWN DEX (Vincent, 2026-12-09, xyz:MSTR on Mainnet: « Les kill levels ne
        #: s'affichent quasiment jamais »): Hyperliquid's own `metaAndAssetCtxs` lists no `xyz:` market, so every
        #: builder's market answered « not listed »; « xyz:MSTR » is asked of « xyz », each dex its own read and cache
        dex = coin.split(":")[0] if ":" in coin else ""
        mk = f"market:{dex}"

        #: ONE READ OF THE MARKET PER OPENING (2026-11-03): the contracts' steps and the mid together, kept a few
        #: seconds (2026-11-04)
        def market(within=MARKET_KEEP_S):
            seen = cache.get(mk)
            if seen is not None and clock() - seen[0] <= within:
                return seen
            #: SPENT AS ITS CANDLES ARE (Codex adversarial review of 5f181104: read outside every share, 20 each
            #: time its few seconds passed — 200 in a minute of refreshes): Hyperliquid's weight, 20
            if pacer is not None:
                pacer.spend(cd.BASE_WEIGHT)
            seen = (clock(), post({"type": "metaAndAssetCtxs", **({"dex": dex} if dex else {})}))
            cache[mk] = seen
            return seen
        def dexes():
            """The builders' dexes Hyperliquid lists, kept `KEEP_S`."""
            seen = cache.get("dexes")
            if seen is not None and clock() - seen[0] <= KEEP_S:
                return seen[1]
            if pacer is not None:
                pacer.spend(cd.BASE_WEIGHT)
            named = frozenset(d["name"] for d in post({"type": "perpDexs"}) or ()
                              if isinstance(d, dict) and isinstance(d.get("name"), str))
            cache["dexes"] = (clock(), named)
            return named
        def lists(seen):
            try:
                return any(a.get("name") == coin for a in seen[1][0]["universe"])
            except Exception:                               # noqa: BLE001 — unread: not known
                return None
        if body.get("key_levels"):
            #: LISTED FIRST, AS THE ASSISTED PRICES (security review of 42a1c304: any coin read its two series, the
            #: shared read budget spent on a name the market does not list)
            if not coin or len(coin) > 32 or not coin.isprintable() or " " in coin:
                return {"key_levels": [], "unknown": "not listed"}
            #: A DEX HYPERLIQUID LISTS (`perpDexs`, read once an hour), before its market is read (security review of
            #: daaf6d09: the route open to visitors, any name made a dex had its market read and kept)
            if dex:
                try:
                    named = once("dexes", dexes)
                except cd.Deferred as later:
                    return {"wait": later.seconds}
                except Exception as exc:                    # noqa: BLE001 — not read: said, never guessed
                    return {"key_levels": [], "unknown": f"market not read ({type(exc).__name__})"}
                if dex not in named:
                    return {"key_levels": [], "unknown": "not listed"}
            seen = cache.get(mk)
            if seen is None or clock() - seen[0] > KEEP_S or lists(seen) is False:
                try:
                    seen = once(mk, market)
                except cd.Deferred as later:
                    return {"wait": later.seconds}
                except Exception as exc:                    # noqa: BLE001 — not read: said, never guessed
                    return {"key_levels": [], "unknown": f"market not read ({type(exc).__name__})"}
            if lists(seen) is not True:
                return {"key_levels": [], "unknown": "not listed"}
            return key_levels(coin)
        if unit not in eo.MANUAL_UNITS and not body.get("refresh"):
            return dict(none, unknown={"*": "not available on this unit"})
        read, now_ms = None, int(clock() * 1000)
        if not body.get("refresh"):
            #: THE CANDLES FIRST, THE MARKET LAST (Mainnet, 2026-11-25: read first, the market was read again by every
            #: request asked again after a wait, 20 each time): a request deferred has read nothing it will read again;
            #: its mid read only once its candles are there. A coin a recent read does not list is asked to the market
            #: first — never a coin's candles read for « not listed »
            seen = cache.get(mk)
            #: ITS LISTING NOT KNOWN — no market read yet, or a recent one without it (Codex review of 54937043: a coin
            #: not listed read its three series, 82, before « not listed »): the market first, then its candles
            if seen is None or clock() - seen[0] > KEEP_S or lists(seen) is False:
                try:
                    once(mk, market)
                except cd.Deferred as later:
                    return dict(none, wait=later.seconds)
                except Exception:                           # noqa: BLE001 — said below, as any market not read
                    pass
            seen = cache.get(mk)
            #: THE CLOSE THE CANDLES ARE READ AT, TAKEN AFTER THE MARKET'S READ AND ITS WAIT (Codex adversarial review of
            #: 73e4d9bf: taken before, a wait across the hour computed the options on the previous close)
            now_ms = int(clock() * 1000)
            if seen is not None and lists(seen) is True:
                try:
                    read = candles(coin, unit, now_ms)
                except cd.Deferred as later:
                    #: DEFERRED (Codex adversarial review of fbefbab2: held inside the request up to the proxy's 120 s,
                    #: 502): the wait said, the series read kept — its page asks again then
                    return dict(none, wait=later.seconds)
        try:
            seen = cache.get(mk)
            if seen is None or clock() - seen[0] > MARKET_KEEP_S:
                #: ONE READ FOR THE REQUESTS ASKING TOGETHER (Mainnet, 2026-11-25: six at 14:34:44, each its own 20)
                seen = once(mk, market)
            meta, ctxs = seen[1]
            sizes = {a["name"]: int(a["szDecimals"]) for a in meta["universe"]}
            ctx = next((c for a, c in zip(meta["universe"], ctxs) if a["name"] == coin), {})
            mid = ctx.get("midPx") or ctx.get("markPx")
        except cd.Deferred as later:                        # past its pacer's bound: asked again after the wait
            return dict(none, wait=later.seconds)
        except Exception as exc:                            # noqa: BLE001 — not read: said, never guessed
            return dict(none, unknown={"*": f"market not read ({type(exc).__name__})"})
        if coin not in sizes:
            return dict(none, unknown={"*": f"{coin} is not listed"})
        if mid is None:
            return dict(none, unknown={"*": "no price read"})
        if read is None:
            now_ms = int(clock() * 1000)
        #: A POSITION'S MOVE STOP (§0quinquies.9, UX-M1 t6): its side, from the price now — never the preparation's
        if body.get("reference") == "price":
            d = {"direction": "short" if body.get("direction") == "short" else "long", "reference": "price"}
        elif body.get("reference") == "order":
            #: AN ORDER ON THE BOOK (manual trade mandate §0decies): its Stop and Target measured from its entry
            d = {"direction": "short" if body.get("direction") == "short" else "long", "kind": "limit",
                 **{k: str(body[k]) for k in ("entry", "stop", "target") if body.get(k)}}
        else:
            d = dict(manual.draft(root, coin) or {"direction": "long"})
        if body.get("refresh"):
            return {"refresh": refresh(coin, d, mid, sizes, now_ms)}
        if read is None:                                    # a coin the market lists only now: its candles now
            try:
                read = candles(coin, unit, now_ms)
            except cd.Deferred as later:
                return dict(none, wait=later.seconds)
        out = options(coin, unit, d, mid, sizes, now_ms, read)
        #: THE PRICES SET, FOR THE FIELD'S RR (R5): a limit's entry, the stop, the Target
        return dict(out, unit=unit,
                    chosen={k: d.get(f"{k}_from") for k in ("entry", "stop", "target") if d.get(f"{k}_from")},
                    set={k: d.get(k) for k in ("stop", "target") if d.get(k)}
                    | ({"entry": d["entry"]} if d.get("kind") == "limit" and d.get("entry") else {}))

    def refresh(coin, d, mid, sizes, now_ms) -> dict:
        """EACH ASSISTED PRICE TAKEN, CHECKED AT ITS UNIT'S CLOSE (R2, reviews/47, ratified by Vincent 2026-11-07: « un
        prix pris ne bouge jamais tout seul » — never recomputed): its price kept; its side judged — the Entry against
        the price now, the Stop against the Entry —, why said when it no longer serves. A typed price and the Target are
        never here."""
        got = {}
        short = d.get("direction") == "short"
        for k in ("entry", "stop"):
            opt = d.get(f"{k}_opt")
            if not opt or opt.get("unit") not in eo.MANUAL_UNITS or (k == "entry" and d.get("kind") != "limit") \
                    or d.get(k) in (None, ""):
                continue
            v = Decimal(str(d[k]))
            ref = Decimal(str(mid)) if k == "entry" else Decimal(str(d["entry"])) if d.get("kind") == "limit" and d.get("entry") \
                else Decimal(str(mid))
            word = "price" if k == "entry" or d.get("kind") != "limit" else "entry"
            #: A STOP AT THE ENTRY IS SAID SO, AS THE WINDOW SAYS IT (independent review of the built windows)
            if k == "stop" and v == ref:
                why = f"at the {word}"
            elif k == "entry":
                why = None if (v > ref if short else v < ref) else ("under the price" if short else "above the price")
            else:
                why = None if (v > ref if short else v < ref) else (f"under the {word}" if short else f"above the {word}")
            close = manual.last_close(opt["unit"], now_ms)
            item = {"name": opt["name"], "unit": opt["unit"], "close_ms": close, **({"move": opt["move"]} if opt.get("move") else {})}
            got[k] = dict(item, why=why) if why else dict(item, price=d[k], words=d.get(f"{k}_from") or opt["name"])
        return got
    return run
