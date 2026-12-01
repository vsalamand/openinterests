"""THE BREAK / BOUNCE ENGINE ON THE MACHINE — its passes, its views, its registry and the server's pre-send control
(framing `openinterests-reviews/81-trading-intelligence/DECISIONS-2026-11-30.md`, « Suite du 2026-11-30 (soir) » and
« Construction »: « les lots moteur, scheduler, contrôle serveur et registre continuent »; `SPEC-HYPOTHESES.md` §4
« Mémoire minimale »; `O56-O58.md`, O59 and O62). The engine is `ideas/hypotheses.py`, used as it is: this module reads
the candles, writes what the engine returns, and decides nothing of trading.

- `four_hour_pass`, AT EACH 4h CLOSE: every market judged (`judged`: the product's liquid markets — `pivot4h.liquid` on
  the capture's 24h notional — and every market with a living hypothesis in the registry, so that a market that falls
  under the floor still has its hypotheses ended) by `hypotheses.judge`, its new lines appended to the system registry
  (`ideas/registry.py`, written once, never erased), then the views of that close written whole and atomically under
  `<root>/VIEWS` — the file the Home reads (`ideas/home_ideas.py`, its contract: `{system_id, version, close_ms, at_ms,
  views}`). Stocks and Indices are judged and written to the registry like any market; their views say `publishable`
  False and the Home never shows them (`hypotheses.publishable`, spec §9.4). A market whose data cannot be read is
  named in `not_read` with its reason, never given a view: UNKNOWN IS NEVER FLAT.
- `hour_pass`, AT EACH OTHER HOURLY CLOSE: the Ready ideas' ends (stop, target, `late`, validity, invalidation —
  `hypotheses.idea_end_at`, the engine's one definition) written to the registry as the 4h pass would write them, and
  the views brought up to the hour: a Ready ended gives way to its market's next hypothesis in view (`hypotheses.view`,
  on the basis its 4h close left), a living one carries its execution state on the last closed hour
  (constructor's reading Q-CURRENT-PRICE: the state at the closes reads the last closed 1h candle).
- `pre_send`, THE SERVER'S PRE-SEND CONTROL (O59): `hypotheses.send_check` on the registry the passes wrote, the market's
  closed candles and the price the server read itself — refused when anything cannot be read. The display never
  enters it. Nothing here prepares or sends an order: the ticket's preparation and the user's explicit confirmation
  stay the order path's (R8).

IDEMPOTENT FOR ONE CLOSE: the lines of a close are judged from the lines written before it, at the publication instant
its first pass wrote (`published_at`), so that a pass run again for the same close returns the same lines, which the
registry writes once; the views are written whole, never half. No clock: every instant is passed in. No order, account,
execution or page module is imported (`tests/test_hypotheses_pass.py`).
"""
from __future__ import annotations

import json
import math
import os
from decimal import Decimal
from pathlib import Path

from openinterests.market import candles as cd
from openinterests.market import capture as cap
from openinterests.market import daily_cache, kept_candles
from openinterests.market import market_reading as mr
from openinterests.market.series_break import since_break

from . import hypotheses as hx
from . import pivot4h, registry, system_rules
from . import theoretical as th

D = Decimal
H, H4, DAY = hx.H, hx.H4, hx.DAY
SYSTEM = hx.SYSTEM
#: WHERE THE VIEWS OF THE LAST CLOSE ARE WRITTEN, under the state root — `home_ideas.VIEWS`, the Home's reader
VIEWS = f"hypotheses/{SYSTEM}-views.json"
#: EACH CLOSE'S SELECTION, kept: one line a close, appended once, never rewritten — the views file, rewritten at each
#: close, cannot say it afterwards (O71, `selection_line`)
SELECTION = f"hypotheses/{SYSTEM}-selection.jsonl"
#: WHAT THE CLOSE BEING JUDGED WAS FIXED ON BY ITS FIRST ATTEMPT (`frozen_close`)
CLOSE = f"hypotheses/{SYSTEM}-close.json"
#: THE ROLE THIS PASS SAVES THE KEPT SERIES UNDER (`kept_candles._save`): never the temporary file of Markets' pass.
#: The series file itself is shared: at :03 Markets' pass (:20) is not running; a retry that overlaps it may replace a
#: series Markets just read whole by its own (its tail appended) — never a wrong candle, a read Markets makes again
WRITER = "hypotheses"
#: THE DAILY HISTORY READ: at least Markets' pass's 800 days, and as much of its 1 500 as the cache already holds
#: (`markets_facts.reading`, `renew=False`: a hit, nothing more read) — the same series, the same reads
DAYS, LONG_DAYS = 800, 1_500
#: THE FIRST DEX'S TAKER FEE (`orders.fees.BASE_TAKER`, Hyperliquid 2026-08-31: 0.045 %); a deployed market's is
#: Hyperliquid's formula on the capture's scale (`theoretical.market_costs`)
BASE_TAKER = "0.00045"
#: FUNDING HISTORY: Hyperliquid answers at most this many hours a request
FUNDING_PAGE = 500


#: THE UNIVERSES PUBLISHED IN V1, THE ONE LIST (O68, Vincent, 2026-11-30, night: « Documente explicitement les univers
#: publiables, notamment le Forex […] Stocks et Indices restent non publiés tant que leur règle de séance n'est pas
#: résolue »): Hyperliquid's types (`capture.CATEGORY`). Outside it a hypothesis is judged and written to the registry,
#: never published, never sendable (`publishable`, `pre_send`). It only narrows the rules file's publication
#: (`hypotheses.publishable`), never widens it. To align on `81-trading-intelligence/PERIMETRE-PUBLIABLE.md`.
PUBLISHED_UNIVERSES = ("Crypto", "Commodities", "FX")


def publishable(rules: dict, universe) -> tuple:
    """`(published, why held)`: the rules file's publication (`hypotheses.publishable`: a session rule pending, a
    universe not read), then the V1 perimeter (`PUBLISHED_UNIVERSES`)."""
    ok, held = hx.publishable(rules, universe)
    if not ok:
        return ok, held
    if universe not in PUBLISHED_UNIVERSES:
        return False, f"{universe}: outside the V1 published perimeter (O68)"
    return True, None


class NotRead(Exception):
    """A market's data that cannot be read at this close: said, never guessed."""


# -- what is judged, and with what ----------------------------------------------------------------------------------

def rules_in_force() -> dict:
    """The system's version in force: its last released (`system_rules.latest`)."""
    return system_rules.latest(SYSTEM)


def living_coins(lines: list) -> set:
    """The markets with a hypothesis born and not ended in the registry."""
    born, ended = {}, set()
    for x in lines:
        if x.get("kind") == hx.KIND and x.get("event") == hx.BORN:
            born[x["hypothesis"]] = x["coin"]
        elif x.get("kind") == hx.KIND and x.get("event") == hx.END:
            ended.add(x["hypothesis"])
    return {c for i, c in born.items() if i not in ended}


def ready_coins(lines: list) -> set:
    """The markets with a Ready idea not ended in the registry."""
    ready, ended = {}, set()
    for x in lines:
        if x.get("kind") == hx.KIND and x.get("event") == hx.CONFIRMED:
            ready[x["hypothesis"]] = x["coin"]
        elif x.get("kind") == hx.KIND and x.get("event") == hx.END:
            ended.add(x["hypothesis"])
    return {c for i, c in ready.items() if i not in ended}


def _notional(values) -> "Decimal | None":
    try:
        v = values[cap.DAY_NOTIONAL]
        return None if v is None else D(str(v))
    except (IndexError, TypeError, ArithmeticError):
        return None


def judged(capture_now: dict, lines: list) -> list:
    """THE MARKETS JUDGED AT A CLOSE: the capture's liquid markets (`pivot4h.liquid`, the product's floor) and every
    market with a living hypothesis in the registry, in name order."""
    liquid = {c for c, v in (capture_now.get("ctx") or {}).items()
              if _notional(v) is not None and pivot4h.liquid(_notional(v))}
    return sorted(liquid | living_coins(lines))


def liquidity_ranks(capture_now: dict) -> dict:
    """`{coin: rank}` by 24h notional, 1 the deepest (the slippage schedule's rank, `theoretical.market_costs`)."""
    got = [(n, c) for c, v in (capture_now.get("ctx") or {}).items() if (n := _notional(v)) is not None]
    return {c: i + 1 for i, (_n, c) in enumerate(sorted(got, key=lambda x: (-x[0], x[1])))}


def costs_of(coin: str, capture_now: dict, ranks: dict) -> dict:
    """The market's costs (`theoretical.market_costs`): the capture's fee scale for a deployed market, its rank."""
    return th.market_costs(coin, base_taker=BASE_TAKER, fees=(capture_now.get("fees") or {}).get(coin),
                           liquidity_rank=ranks.get(coin))


def universe_of(coin: str, capture_now: dict) -> "str | None":
    """The market's universe, Hyperliquid's word (`capture.category_of`); None not listed — never guessed."""
    return cap.category_of(coin, capture_now.get("categories") or {})


def candles_at(root, coin: str, *, now_ms: int, read) -> dict:
    """The market's closed candles at `now_ms` from the series the product keeps (`kept_candles.kept`, its 1h and 4h,
    under this pass's own role; `daily_cache`, its Daily): `{four_hours, hourly, daily}`, each closed by `now_ms`.
    `read` is `candles.read`'s signature, paced by the caller. A read that fails raises `NotRead`.

    ONE READ A MARKET, WARM (Testnet, 2026-12-01: a read every 14 s under the background's one ceiling): its 1h tail;
    its 4h and Daily tails composed from the hours kept (`kept_candles.composing`, Markets' own), REST read only where
    an hour is missing or a history is asked."""
    read = kept_candles.composing(root, read, writer=WRITER)
    try:
        hours = kept_candles.kept(root, coin, "1h", now_ms=now_ms, read=read, renew=False, writer=WRITER)
        fours = kept_candles.kept(root, coin, "4h", now_ms=now_ms, read=read, renew=False, writer=WRITER)
        held = daily_cache.from_day(root, coin)
        start = min(now_ms - DAYS * DAY,
                    max(now_ms - LONG_DAYS * DAY, held * DAY if held is not None else now_ms))
        daily = daily_cache.reader(root, read)(coin, "1d", start, now_ms, renew=False)
    except cd.Unavailable as exc:
        raise NotRead(f"candles not read: {exc}") from None
    #: EACH SERIES READ FROM AFTER ITS LAST BREAK (Vincent, 2026-12-01, « ok »: Markets' cut, #1617, `series_break`):
    #: a split Hyperliquid never adjusts — xyz:SNDK by 8 — is no move; across it a Daily trend and a Daily ATR are false
    #: (two Watching SNDK born so on Testnet). Read as a market listed then: what needs a longer history is not read
    return {"hourly": since_break(coin, [k for k in hours if k["t"] + H <= now_ms])[0],
            "four_hours": since_break(coin, [k for k in fours if k["t"] + H4 <= now_ms])[0],
            "daily": since_break(coin, [k for k in daily if k["t"] + DAY <= now_ms])[0]}


def capture_line(root, coin: str, capture_then: "dict | None", universe) -> tuple:
    """`(capture, oi_before)` for `market_reading`: the market's line of the capture closest before the close and the
    open interest one 4h window earlier (`capture.open_interest_at`) — None and {} when not captured."""
    values = ((capture_then or {}).get("ctx") or {}).get(coin)
    if not capture_then or values is None:
        return None, {}
    try:
        line = {"t_ms": int(capture_then["t_ms"]), "oi": D(str(values[cap.OI])),
                "funding": D(str(values[cap.FUNDING])), "universe": universe}
    except (IndexError, TypeError, ArithmeticError, KeyError):
        return None, {}
    before = cap.open_interest_at(root, coin, line["t_ms"] - H4)
    return line, ({} if before is None else {"4h": {"oi": before[0], "t_ms": before[1]}})


def row_of(reading: dict, universe) -> dict:
    """THE ROW OF MARKETS' FACTS `hypotheses.context_from` READS, from lot 1's reading of the candles at the close
    (`market_reading.market_reading`): each scale's trend inputs as the hourly facts pass computes them, the 4h Volume ×,
    price change and open interest change — so that the context is the engine's own function on the product's own
    readings, at the close judged, never at the facts pass's hour."""
    f = {"type": universe, "levels": {}}
    for unit, tag in (("1D", "1D"), ("4h", "4H")):
        inputs = reading["trend"][unit].get("inputs") or {}
        for m in ("close", "di_plus", "di_minus", "adx", "atr"):
            if inputs.get(m) is not None:
                f.setdefault(m, {})[unit] = inputs[m]
        for n in (20, 50):
            if inputs.get(f"ema_{n}") is not None:
                f["levels"][f"EMA {n} · {tag}"] = inputs[f"ema_{n}"]
    four = reading["participation"]["4h"]
    for m in ("volume_x", "price_change", "oi_change"):
        f[m] = {"4h": four[m]["value"]}
    return f


def atr_daily(daily: list, close_ms: int, rules: dict) -> "Decimal | None":
    """The Daily ATR 14 `judge` reads (`indicators.atr_last` on the last `indicators.WINDOW` closed days), kept in the
    views' basis for the hourly pass; None when not read."""
    from . import indicators
    try:
        x = indicators.atr_last([k for k in daily if k["t"] + DAY <= close_ms][-indicators.WINDOW:],
                                hx.parameters(rules)["atr_period"])
    except indicators.TooShort:
        return None
    return None if x is None else D(str(x))


def funding_since(lines: list, coin: str) -> "int | None":
    """The first hour of funding a theoretical position of this market still needs for its result: the earliest fill
    of a position without its `end`; None when none."""
    hyps = hx.fold(lines, coin)
    got = [int(x["trade"]["filled"]["fill_hour_t"]) for x in hyps.values()
           if "filled" in x["trade"] and "end" not in x["trade"]]
    return min(got) if got else None


def funding_rows(coin: str, start_ms: int, now_ms: int, *, post, pacer=None) -> dict:
    """`{hour_ms: rate}` from Hyperliquid's `fundingHistory`, paged; a failure raises `candles.Unavailable` (the
    result then stays « not evaluable », `theoretical.evaluate`)."""
    out, t = {}, start_ms
    while t < now_ms:
        if pacer is not None:
            pacer.spend(cd.BASE_WEIGHT + math.ceil(FUNDING_PAGE / 20))
        try:
            rows = post({"type": "fundingHistory", "coin": coin, "startTime": t, "endTime": now_ms})
        except Exception as exc:                        # noqa: BLE001 — any failure is « not read »
            raise cd.Unavailable(f"fundingHistory: {type(exc).__name__}") from None
        if not isinstance(rows, list):
            raise cd.Unavailable("fundingHistory: answer is not a list")
        last = None
        for r in rows:
            if not isinstance(r, dict) or r.get("coin") != coin or not isinstance(r.get("time"), int):
                raise cd.Unavailable("fundingHistory: unexpected row")
            out[r["time"] // H * H] = D(str(r["fundingRate"]))
            last = r["time"]
        if last is None or len(rows) < FUNDING_PAGE:
            break
        t = last + 1
    return out


# -- the views ------------------------------------------------------------------------------------------------------

def _plain(x):
    """JSON's values: Decimals as strings (`home_ideas._thawed` reads them back), nothing else converted."""
    if isinstance(x, Decimal):
        return str(x)
    if isinstance(x, dict):
        return {k: _plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    return x


def views_doc(root) -> "dict | None":
    """The views written last, or None — absent or unreadable."""
    try:
        doc = json.loads((Path(root) / VIEWS).read_text())
        return doc if isinstance(doc, dict) and isinstance(doc.get("views"), list) else None
    except (OSError, ValueError):
        return None


def write_views(root, doc: dict) -> Path:
    """The views written whole: a temporary file, synced, then renamed over the last one — a reader sees the former
    document or this one, never half of one."""
    p = Path(root) / VIEWS
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    with open(tmp, "w") as f:
        f.write(json.dumps(_plain(doc), sort_keys=True, separators=(",", ":"), allow_nan=False))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)
    return p


def selection_line(close_ms: int, views: list, rules: dict) -> dict:
    """O71 (Vincent, 2026-11-30, night: « Distingue l'hypothèse retenue par marché de celles effectivement affichées
    dans la sélection Retail de la Home »), TWO STATUSES AT A CLOSE, NEVER ONE FOR THE OTHER:
    - `retained`: per market judged, THE HYPOTHESIS THE ENGINE RETAINS FOR IT (`hypotheses.view`: its living Ready,
      else its trigger nearest the price) — `[coin, identity, state, publishable]`, a held universe's included;
    - `on_home`: THE HYPOTHESES OF THE HOME'S SELECTION (`hypotheses.home`, spec §6, D6: every Ready of a publishable
      universe, then the first five Watching of the one ranking) — identities, in the engine's order.
    Shown on the Home implies retained at that close; retained never implies shown (a held universe, a sixth
    Watching). The Home's own display order and its « See all » are the page's, not a selection."""
    sel = hx.home(views, rules)
    return {"close_ms": close_ms,
            "retained": [[v["coin"], v["identity"], v["state"], bool(v.get("publishable"))] for v in views],
            "on_home": [v["identity"] for v in sel["ready"] + sel["watching"]]}


def record_selection(root, close_ms: int, views: list, rules: dict) -> bool:
    """The close's `selection_line`, appended unless the close already has one (a close run again adds nothing; its
    first complete line stands). Returns whether it was written."""
    import fcntl
    p = Path(root) / SELECTION
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(p, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        if any(x.get("close_ms") == close_ms for x in selections(root)):
            return False
        size = os.fstat(fd).st_size
        torn = size > 0 and os.pread(fd, 1, size - 1) != b"\n"
        line = selection_line(close_ms, views, rules)
        data = (("\n" if torn else "") + json.dumps(line, sort_keys=True, separators=(",", ":")) + "\n").encode()
        while data:
            data = data[os.write(fd, data):]
        os.fsync(fd)
        return True
    finally:
        os.close(fd)


def selections(root) -> list:
    """The selection lines kept, in the order written; a torn line is not one."""
    p = Path(root) / SELECTION
    out = []
    for raw in (p.read_bytes().split(b"\n") if p.exists() else []):
        try:
            x = json.loads(raw)
        except ValueError:
            continue
        if isinstance(x, dict):
            out.append(x)
    return out


def published_at(root, lines: list, close_ms: int, now_ms: int) -> int:
    """THE PUBLICATION INSTANT OF A CLOSE, fixed by its first pass: the one its Ready lines carry, else the one its
    views carry, else `now_ms` — so that a pass run again for the same close writes the same lines."""
    for x in lines:
        if x.get("close_ms") == close_ms and x.get("published_ms") is not None:
            return int(x["published_ms"])
    doc = views_doc(root)
    if doc and doc.get("close_ms") == close_ms and isinstance(doc.get("at_ms"), int):
        return doc["at_ms"]
    return now_ms


def _living(lines: list, coin: str, execution_of=None) -> list:
    """The market's living hypotheses as `judge` gives them to `view`, from the registry."""
    out = []
    for i, x in hx.fold(lines, coin).items():
        if x["born"] is None or x["ended"] is not None:
            continue
        ready = x["ready"]
        out.append(dict(hx._thawed(x["born"]), identity=i, state=hx.READY if ready is not None else hx.WATCHING,
                        ready=ready, execution=None if ready is None else (execution_of or (lambda _i, _r: None))(i, ready)))
    return out


def _view_of(coin: str, lines: list, basis: dict, rules: dict, execution_of=None) -> "dict | None":
    """`hypotheses.view` on the registry's living hypotheses and the basis of the market's last 4h close."""
    living = _living(lines, coin, execution_of)
    if not living or basis.get("atr_daily") is None:
        return None
    v = hx.view(coin, living, basis["context"], D(str(basis["close"])), D(str(basis["atr_daily"])))
    if v is not None:
        v["publishable"], v["held"] = publishable(rules, basis["context"].get("universe"))
    return v


# -- the 4h pass ----------------------------------------------------------------------------------------------------

#: A STORED CAPTURE SERVES A CLOSE WHEN TAKEN AT MOST THIS LONG BEFORE IT (`market_reading.CAPTURE_STALE_MS`)
CAPTURE_SERVES_MS = mr.CAPTURE_STALE_MS


def last_frozen(root) -> "dict | None":
    """What the last close froze (`frozen_close`), or None."""
    try:
        got = json.loads((Path(root) / CLOSE).read_text())
        return got if isinstance(got, dict) else None
    except (OSError, ValueError):
        return None


def capture_for_close(close_ms: int, *, stored: "dict | None", last_frozen: "dict | None",
                      living=()) -> "dict | None":
    """THE CLOSE'S CAPTURE WITHOUT READING ONE WHOLE (Testnet, 2026-12-01: the pass's own capture, with every market's
    size decimals and fees, cost about a minute of the background's ceiling at each close): the 5-minute capture stored
    (its markets, open interest, 24h notional, universes) with the size decimals and fees the previous 4h close froze —
    or None, the capture then read whole: at the day's close (once a day), without a stored capture taken within
    `CAPTURE_SERVES_MS` of the close, with a market list or the universes it could not read, without the previous
    close's freeze, or when a market judged — liquid, or with a hypothesis `living` — has no size decimals frozen (a new
    listing, a market back in the capture)."""
    if not stored or stored.get("unread") or not stored.get("categories") or close_ms % DAY == 0:
        return None
    if not isinstance(stored.get("t_ms"), int) or stored["t_ms"] < close_ms - CAPTURE_SERVES_MS:
        return None
    if not last_frozen or last_frozen.get("close_ms") != close_ms - H4:
        return None
    sizes, fees = last_frozen.get("sizes") or {}, last_frozen.get("fees") or {}
    ctx = stored.get("ctx") or {}
    if any(not isinstance(sizes.get(c), int) for c in set(judged(stored, [])) | {c for c in living if c in ctx}):
        return None
    return dict(stored, sizes=dict(sizes), fees=dict(fees))


def frozen_close(root, close_ms: int, now_ms: int, capture_now: dict) -> dict:
    """WHAT A CLOSE IS JUDGED ON BESIDE ITS CANDLES, FIXED BY ITS FIRST ATTEMPT (review of acaaaf41, finding 1: a retry
    read a new capture, a market's liquidity rank moved, its slippage and its fill price with it, and the registry
    refused the line written first): the publication instant, the markets judged, their ranks, fees, size decimals and
    universes, the market lists not read — kept under `<root>/CLOSE` for the close, read back by any later attempt."""
    p = Path(root) / CLOSE
    try:
        got = json.loads(p.read_text())
        got = got if isinstance(got, dict) and got.get("close_ms") == close_ms else None
    except (OSError, ValueError):
        got = None
    ctx = capture_now.get("ctx") or {}
    #: A FREEZE WITHOUT A MARKET LIST IS NEVER FINAL (second pass, finding 3): a later attempt whose capture reads
    #: more completes it — what the first froze kept as it was, only the markets it lacked added
    if got is not None and (not got.get("unread") or not ctx):
        return got
    if got is None and not ctx:
        raise NotRead("no capture: the markets to judge are unknown")
    ranks = liquidity_ranks(capture_now)
    doc = {"close_ms": close_ms, "at_ms": published_at(root, registry.read(root, SYSTEM), close_ms, now_ms),
           "liquid": judged(capture_now, []),
           "ranks": ranks,
           "fees": {c: f for c, f in (capture_now.get("fees") or {}).items() if c in ctx},
           "sizes": {c: z for c, z in (capture_now.get("sizes") or {}).items() if c in ctx},
           "categories": dict(capture_now.get("categories") or {}),
           "unread": list(capture_now.get("unread") or ())}
    if got is not None:
        doc = {"close_ms": close_ms, "at_ms": got["at_ms"],
               "liquid": sorted(set(got["liquid"]) | set(doc["liquid"])),
               "ranks": dict(doc["ranks"], **got["ranks"]), "fees": dict(doc["fees"], **got["fees"]),
               "sizes": dict(doc["sizes"], **got["sizes"]), "categories": dict(doc["categories"], **got["categories"]),
               "unread": doc["unread"]}
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    with open(tmp, "w") as f:
        f.write(json.dumps(doc, sort_keys=True, separators=(",", ":")))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)
    return doc


def four_hour_pass(root, *, close_ms: int, now_ms: int, read, capture_now: dict, rules: "dict | None" = None,
                   funding_of=None, context_of=hx.context_from, log=lambda *_a: None,
                   progress=lambda *_a: None, clock=None) -> dict:
    """ONE 4h CLOSE, every market `judged`: `hypotheses.judge` on its closed candles, the context of lot 1's readings at
    the close (`row_of`, `hypotheses.context_from`), its costs and price grid from the capture its first attempt froze
    (`frozen_close`), its lines appended to the registry market by market — one market's series in memory at a time,
    the reference markets' rows kept —; then the views written. `funding_of(coin, start_ms, now_ms)` gives a position's
    hourly funding when one needs it; `context_of`, the engine's `context_from` (a seam for the tests' built series,
    whose trend no reading would give). Returns the document written, with `errors` — the markets whose judgment failed,
    by name and reason (the pass then fails, said)."""
    if close_ms % H4:
        raise ValueError("a 4h close is on the 4h grid")
    rules = rules or rules_in_force()
    lines = registry.read(root, SYSTEM)
    fz = frozen_close(root, close_ms, now_ms, capture_now)
    at_ms = fz["at_ms"]
    frozen = {"categories": fz["categories"], "fees": fz["fees"]}
    coins = sorted(set(fz["liquid"]) | living_coins(lines))
    capture_then = cap.latest(root, now_ms=close_ms)
    not_read, errors, refs_not_read, rows = {}, {}, {}, {}
    #: A MARKET LIST THE CAPTURE COULD NOT READ: its liquid markets are unknown, said — never silently not judged
    for dex in fz["unread"]:
        not_read[f"market list {dex or 'first'}"] = "not read in the capture: its liquid markets not judged"

    def reading_of(coin):
        universe = universe_of(coin, frozen)
        k = candles_at(root, coin, now_ms=close_ms, read=read)
        line, before = capture_line(root, coin, capture_then, universe)
        reading = mr.market_reading(coin, at_ms=close_ms, daily=k["daily"], four_hours=k["four_hours"],
                                    hours=k["hourly"], capture=line, oi_before=before)
        return k, row_of(reading, universe)
    #: THE REFERENCE MARKETS FIRST: their Daily trend is an element of every market of their universe
    for ref in sorted(set(mr.REFERENCES.values())):
        try:
            rows[ref] = reading_of(ref)[1]
        except NotRead as exc:
            #: A REFERENCE NOT JUDGED ITSELF is said apart: its markets' reference element is then « not read »
            (not_read if ref in coins else refs_not_read)[ref] = str(exc)
    def _judged(coin, k, f):
        """One market's judgment on its candles: `(result, context)`, None when said not read or failed."""
        ref = mr.REFERENCES.get(f["type"]) if f["type"] else None
        context = context_of(coin, f, rows.get(ref) if ref else None)
        mine = [x for x in lines if x.get("coin") == coin and x.get("close_ms", 0) < close_ms]
        funding = {}
        since = funding_since(mine, coin)
        if since is not None and funding_of is not None:
            try:
                funding = funding_of(coin, since, close_ms)
            except cd.Unavailable as exc:
                log(f"{coin}: funding not read ({exc}): its positions' results stay not evaluable")
        sz = fz["sizes"].get(coin)
        if not isinstance(sz, int):
            #: NO PRICE GRID WITHOUT THE SIZE DECIMALS: no plan can be placed on it — the close not judged, said
            not_read[coin] = "size decimals not read in the capture"
            return None
        try:
            r = hx.judge(coin, rules=rules, close_ms=close_ms, at_ms=at_ms, four_hours=k["four_hours"],
                         daily=k["daily"], hourly=k["hourly"], context=context,
                         costs=costs_of(coin, frozen, fz["ranks"]), funding=funding,
                         step_of=lambda px, sz=sz: cap.price_step(px, sz), lines=mine)
            if r["why"] is None:
                registry.append(root, r["lines"])
        except Exception as exc:                        # noqa: BLE001 — one market's failure never stops the others
            errors[coin] = f"{type(exc).__name__}: {exc}"
            log(f"{coin}: not judged — {errors[coin]}")
            return None
        if r["why"] is not None:
            not_read[coin] = r["why"]
            return None
        return r, context

    views, basis = [], {}
    #: WHERE THE PASS'S TIME GOES (Testnet, 2026-12-01: killed at 15 minutes with 3 s of CPU): reading, judging,
    #: writing — in the document, and `progress(done, total, coin)` after each market for the run's journal
    import time as _time
    clock = clock or _time.monotonic
    spent = {"reading_s": 0.0, "judging_s": 0.0, "writing_s": 0.0}
    for i, coin in enumerate(coins, 1):
        t0 = clock()
        try:
            k, f = reading_of(coin)
        except NotRead as exc:
            not_read[coin] = str(exc)
            spent["reading_s"] += clock() - t0
            progress(i, len(coins), coin)
            continue
        t1 = clock()
        spent["reading_s"] += t1 - t0
        try:
            outcome = _judged(coin, k, f)
        finally:
            spent["judging_s"] += clock() - t1
            progress(i, len(coins), coin)
        if outcome is not None:
            r, context = outcome
            if r["view"] is not None:
                r["view"]["publishable"], r["view"]["held"] = publishable(rules, context.get("universe"))
                views.append(r["view"])
            basis[coin] = {"close": k["four_hours"][-1]["c"], "atr_daily": atr_daily(k["daily"], close_ms, rules),
                           "context": context}

    doc = {"system_id": rules["id"], "version": rules["version"], "sha256": rules["sha256"], "close_ms": close_ms,
           "at_ms": at_ms, "hour_ms": close_ms, "views": views, "basis": basis, "not_read": not_read,
           "references_not_read": refs_not_read, "errors": errors, "judged": len(basis),
           #: COMPLETE: every market judged or said not read for its own data — no judgment failed, no market list
           #: unread; an incomplete close is judged again by the next run of its block (the machine's script)
           "complete": not errors and not fz["unread"], "timing": spent}
    t2 = clock()
    write_views(root, doc)
    if doc["complete"]:
        #: ONLY A COMPLETE CLOSE'S LINE: the line is never rewritten (second pass, finding 1)
        record_selection(root, close_ms, views, rules)
    spent["writing_s"] = clock() - t2
    return doc


# -- the hourly pass ------------------------------------------------------------------------------------------------

def end_line(x: dict, end: dict, close_ms: int) -> dict:
    """A Ready idea's end as `judge` writes it (`hypotheses.judge`, step 1), under its birth's version."""
    b = x["born"]
    ident = b["hypothesis"]
    return {"system_id": b["system_id"], "version": b["version"], "sha256": b["sha256"], "mode": None,
            "close_ms": close_ms, "coin": b["coin"], "kind": hx.KIND, "event": hx.END, "hypothesis": ident,
            "setup_id": b["scenario"], "scenario": b["scenario"], "side": b["side"], "reason": end["why"],
            "state": hx.READY, "ended_ms": end["at"], "end_hour_ms": end["hour"],
            "end_hour_known": end["hour_known"], "id": f"{b['system_id']}/v{b['version']}/{ident}/{hx.END}"}


def hour_pass(root, *, now_ms: int, read, log=lambda *_a: None) -> dict:
    """ONE HOURLY CLOSE `now_ms` between two 4h closes: each living Ready idea's end on the closed candles up to it
    (`hypotheses.idea_end_at`), written to the registry; then the views brought up to the hour. Returns `{ended,
    not_read, views}`."""
    if now_ms % H:
        raise ValueError("an hourly close is on the hour")
    lines = registry.read(root, SYSTEM)
    new, not_read, state = [], {}, {}
    for coin in sorted(ready_coins(lines)):
        try:
            k = candles_at(root, coin, now_ms=now_ms, read=read)
        except NotRead as exc:
            not_read[coin] = str(exc)
            continue
        last = next((h for h in k["hourly"] if h["t"] + H == now_ms), None)
        for ident, x in hx.fold(lines, coin).items():
            if x["ready"] is None or x["ended"] is not None:
                continue
            end = hx.idea_end_at(x, hourly=k["hourly"], four_hours=k["four_hours"], now_ms=now_ms)
            if end["why"]:
                new.append(end_line(x, end, now_ms))
            elif end.get("not_read"):
                state[ident] = {"state": hx.NOT_READ, "toward": None, "why": end["not_read"]}
            elif last is None:
                state[ident] = {"state": hx.NOT_READ, "toward": None, "why": f"1h candle {now_ms - H} not read"}
            else:
                state[ident] = hx.execution(x["ready"]["plan"], x["ready"]["side"], last["c"])
    registry.append(root, new)
    doc = views_doc(root)
    if doc is None:
        return {"ended": new, "not_read": not_read, "views": None}
    lines = lines + new
    rules = system_rules.load(doc["system_id"], doc["version"])
    #: EVERY VIEW WHOSE HYPOTHESIS THE REGISTRY SAYS ENDED gives way — this hour's ends, and one a retry of the 4h close
    #: wrote back after an earlier hour ended it (review of efd2bb49)
    gone = {x["hypothesis"] for x in lines if x.get("kind") == hx.KIND and x.get("event") == hx.END}
    ended = {v.get("coin") for v in doc["views"] if v.get("identity") in gone}
    views = []
    for v in doc["views"]:
        coin = v.get("coin")
        if coin in ended:
            nv = _view_of(coin, lines, doc.get("basis", {}).get(coin) or {}, rules)
            if nv is not None:
                views.append(_plain(nv))
            continue
        if v.get("state") == hx.READY and v.get("identity") in state:
            v = dict(v, execution=state[v["identity"]])
        elif v.get("state") == hx.READY and coin in not_read:
            v = dict(v, execution={"state": hx.NOT_READ, "toward": None, "why": not_read[coin]})
        views.append(v)
    doc = dict(doc, views=views, hour_ms=now_ms, hour_not_read=not_read)
    write_views(root, doc)
    return {"ended": new, "not_read": not_read, "views": doc}


# -- the server's pre-send control (O59) ----------------------------------------------------------------------------

def signal_bound(root, coin: str, identity: str, side) -> "str | None":
    """THE BOUND « COPY TRADE »'S LIMIT MAY PASS AT (`manual.at_its_bound`; the same rule as an idea's, `Desk.
    _at_its_bound`): the zone's worst price of the Ready `identity` of `coin` AS THE REGISTRY HOLDS IT — of this side,
    not ended there, published (O68) —, else None: no pass. Files only, no price read: it decides nothing of the send,
    which `pre_send` judges at the press and at the entry's own step."""
    try:
        x = hx.fold(registry.read(root, SYSTEM), coin).get(identity)
        if x is None or x["ready"] is None or x["ended"] is not None or x["ready"].get("side") != side:
            return None
        if x["ready"].get("publishable") is not True:
            return None
        if ((x.get("trade") or {}).get("signal") or {}).get("universe") not in PUBLISHED_UNIVERSES:
            return None
        return str(D(x["ready"]["plan"]["worst"]))
    except (OSError, KeyError, TypeError, ValueError, ArithmeticError):
        return None


def pre_send(root, coin: str, identity: str, price, *, now_ms: int, candles) -> dict:
    """THE SERVER'S PRE-SEND CONTROL OF AN ORDER FROM A HYPOTHESIS (D6, D7; O59): `hypotheses.send_check` on the
    registry the passes wrote, the market's closed 1h and 4h candles up to `now_ms` (`candles(coin, interval, now_ms)`,
    the server's own read — `candles_at`'s series on the machine) and `price`, THE LIVE PRICE THE SERVER READ ITSELF,
    never one a page sent. Refused when the registry or the candles cannot be read. No default: an instant, a price
    and a reader are named by the caller. Decides only whether the idea may still be entered now; the ticket's
    preparation, its own checks and the user's explicit confirmation stay the order path's (R8)."""
    try:
        lines = registry.read(root, SYSTEM)
    except OSError as exc:
        return {"allowed": False, "why": f"not read: registry ({type(exc).__name__})"}
    try:
        hourly = [k for k in candles(coin, "1h", now_ms) if k["t"] + H <= now_ms]
        fours = [k for k in candles(coin, "4h", now_ms) if k["t"] + H4 <= now_ms]
    except (cd.Unavailable, NotRead) as exc:
        return {"allowed": False, "why": f"not read: candles ({exc})"}
    #: O68: an idea of a universe outside the V1 published perimeter is never sendable — its signal line names it
    signal = ((hx.fold(lines, coin).get(identity) or {}).get("trade") or {}).get("signal") or {}
    if signal.get("universe") not in PUBLISHED_UNIVERSES:
        #: no signal line, no universe: never inside the perimeter (review of efd2bb49, finding 2)
        return {"allowed": False, "why": f"{signal.get('universe')}: outside the V1 published perimeter (O68)"}
    return hx.send_check(lines, coin, identity, price, hourly=hourly, four_hours=fours, now_ms=now_ms)
