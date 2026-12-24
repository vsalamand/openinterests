"""THE DAY COUNTERS (epic-spotting-notifications, S3, technical design AD-12, AD-21; contracts `day_counters_read`,
`spotting_state`): the account's day loss marked to market from 00:00 UTC and its trades of the day, one line per read
in `<account>/spotting/counters-<YYYY-MM-DD>.jsonl`, and the one reader of the quiet and held states.

- DAY PnL (AD-12): for each perp coin, size_now × mark_now − size_00 × mark_00 − Σ (signed fill size × price) since
  00:00; size_00 = size_now − Σ signed fill sizes; mark_00 the close of its 23:00 1h candle; then the fees and builder
  fees since 00:00 out, the funding since 00:00 in. Spot fills left out. Its two parts (`profile.day_loss.info`): open,
  the positions held now against their day's basis (the 00:00 mark, the average price of what was added since);
  realized, the rest — the two add up to the line to the cent.
- A TRADE (SP-REQ-40): a perp fill that opens a position from zero, or carries it through zero — the ledger's
  `history_figures.trades_opened_today`, its perp fill `history_figures.is_perp`.
- A READ: every dex the account's fills name, besides the main dex and `xyz`; one dex unread, the read fails — never a
  flat position in its place (UNKNOWN is never FLAT). `reached` judged at the read against that read's limits, never
  recomputed (SP-REQ-43).
- THE STATE (AD-21): quiet when a successful read of the UTC day recorded `reached`; held when a limit is in force and
  no read succeeded for 15 minutes; else active."""
from __future__ import annotations

import fcntl
import json
import os
from contextlib import contextmanager
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from openinterests.app import history_figures as hf
from openinterests.app.history_figures import is_perp
from openinterests.spotting import limits as lm

D = Decimal
CENT, BP = D("0.01"), D("0.01")
#: THE LAST SUCCESSFUL READ SERVES 15 MINUTES (SP-REQ-66); PAST IT, WITH A LIMIT SET, ALERTS ARE HELD (SP-REQ-48)
SERVES_MS = 15 * 60_000
ACTIVE, QUIET, HELD = "active", "quiet", "held"
DAY_LOSS, TRADES = "day_loss", "trades"
#: THE DEXES ALWAYS READ (AD-12): the main dex and `xyz`; any other once a fill names it
DEXES = ("", "xyz")
HOUR_MS = 3_600_000
#: HYPERLIQUID'S WEIGHTS: `clearinghouseState` 2; `userFillsByTime`, `userFunding` 20 a page
STATE_WEIGHT, PAGE_WEIGHT = 2, 20
FILLS_CAP, FUNDING_CAP = 2000, 500
DIR = "spotting"


class Unread(Exception):
    """A part of the read not read: the read is written failed, with why."""


def _d(x) -> D:
    return D(str(x))


def dex_of(coin: str) -> str:
    return coin.split(":", 1)[0] if ":" in coin else ""


def signed(fill: dict) -> D:
    return _d(fill["sz"]) if fill["side"] == "B" else -_d(fill["sz"])


def _sign(x: D) -> int:
    return 1 if x > 0 else -1 if x < 0 else 0


def day_pnl(fills, positions: dict, marks_00: dict, funding, *, day_ms: int) -> dict:
    """THE DAY'S P&L OF THE ACCOUNT (AD-12), exact: `{pnl, realized, open, fees, funding}` in dollars, `realized + open`
    equal to `pnl` once both are to the cent (`parts`). `fills`: the account's fills since 00:00 (spot ones left out);
    `positions`: `{coin: (size_now, mark_now)}` of every dex read; `marks_00`: `{coin: close of its 23:00 candle}`, for
    each coin held at 00:00 — Unread when one is missing."""
    start = lm.day_start(day_ms)
    perps = sorted((f for f in fills if is_perp(f) and int(f["time"]) >= start), key=lambda f: (int(f["time"]),
                                                                                              str(f.get("tid"))))
    by_coin: dict = {}
    for f in perps:
        by_coin.setdefault(f["coin"], []).append(f)
    total, opened, fees = D(0), D(0), D(0)
    for coin in sorted(set(by_coin) | {c for c, (s, _m) in positions.items() if s != 0}):
        rows = by_coin.get(coin, [])
        size_now, mark_now = positions.get(coin, (D(0), None))
        size_now = _d(size_now)
        moved = sum((signed(f) for f in rows), D(0))
        size_00 = size_now - moved
        mark_00 = None
        if size_00 != 0:
            if marks_00.get(coin) is None:
                raise Unread(f"{coin} mark at 00:00 unread")
            mark_00 = _d(marks_00[coin])
        if size_now != 0 and mark_now is None:
            raise Unread(f"{coin} mark unread")
        now_value = size_now * _d(mark_now) if size_now != 0 else D(0)
        start_value = size_00 * mark_00 if size_00 != 0 else D(0)
        total += now_value - start_value - sum((signed(f) * _d(f["px"]) for f in rows), D(0))
        #: THE OPEN PART: what is held now against its day's basis, the 00:00 mark then the average of what was added
        pos, basis = size_00, (mark_00 or D(0))
        for f in rows:
            q, px = signed(f), _d(f["px"])
            if pos == 0 or _sign(pos) == _sign(q):
                basis = (basis * abs(pos) + px * abs(q)) / (abs(pos) + abs(q))
                pos += q
            elif abs(q) <= abs(pos):
                pos += q
            else:
                pos, basis = pos + q, px
        if pos != 0 and size_now != 0:
            opened += pos * (_d(mark_now) - basis)
        for f in rows:
            #: `fee` IS THE TOTAL, ITS `builderFee` INCLUDED (Hyperliquid's info docs; review of S3, finding 2), as the
            #: Trade journal counts it
            fees += _d(f.get("fee") or 0)
    paid = sum((_d((x.get("delta") or {}).get("usdc") or 0) for x in funding or []
                if int(x.get("time") or 0) >= start), D(0))
    pnl = total - fees + paid
    return {"pnl": pnl, "open": opened, "realized": pnl - opened, "fees": fees, "funding": paid}


def parts(got: dict) -> tuple:
    """`(line, realized, open)` to the cent, the two parts adding up to the line exactly (COPY.md `profile.day_loss.info`)."""
    line = got["pnl"].quantize(CENT, ROUND_HALF_UP)
    opened = got["open"].quantize(CENT, ROUND_HALF_UP)
    return line, line - opened, opened


def loss_pct(pnl: D, capital: "D | None") -> "D | None":
    """Day loss % = max(0, −day P&L) ÷ the day's capital × 100, to the hundredth as shown; None without a capital."""
    if capital is None:
        return None
    return (max(D(0), -pnl.quantize(CENT, ROUND_HALF_UP)) / capital * 100).quantize(BP, ROUND_HALF_UP)


def judge(pct: "D | None", count: int, limits: dict) -> "str | None":
    """The limit a successful read reached against its own limits (SP-REQ-41, SP-REQ-42), the daily loss first."""
    if limits.get("day_loss_pct") is not None and pct is not None and pct >= limits["day_loss_pct"]:
        return DAY_LOSS
    if limits.get("trades_per_day") is not None and count >= limits["trades_per_day"]:
        return TRADES
    return None


# -- the file ----------------------------------------------------------------------------------------------------------

def path(account_dir, day: str) -> Path:
    return Path(account_dir) / DIR / f"counters-{day}.jsonl"


def write(account_dir, line: dict) -> None:
    from openinterests.spotting import store
    store.append(path(account_dir, line["day"]), line)


def lines(account_dir, day: str) -> list:
    from openinterests.spotting import store
    return [x for x in store._lines(path(account_dir, day)) if isinstance(x, dict) and isinstance(x.get("t_ms"), int)]


@contextmanager
def reading(account_dir):
    """ONE READ AT A TIME PER ACCOUNT: the counters job and the hourly run's read before a message share its kept
    state (`counters-state.json`)."""
    p = Path(account_dir) / DIR / "counters.lock"
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


# -- the state ---------------------------------------------------------------------------------------------------------

def _day_lines(account_dir, now_ms: int) -> list:
    return [x for x in lines(account_dir, lm.day_of(now_ms)) if x["t_ms"] <= now_ms]


def view(account_dir, now_ms: int) -> dict:
    """WHAT THE SEND LOOP, THE BANNERS AND RISK READ (AD-21): `{state, limits, capital, waiting, reached (the read that
    reached, or None), last (the day's last successful read, or None), since (held: when the alerts stopped)}`."""
    in_force, capital, hist = lm.of_account(account_dir, now_ms)
    today = _day_lines(account_dir, now_ms)
    ok = [x for x in today if x.get("ok")]
    reached = next((x for x in ok if x.get("reached")), None)
    last = ok[-1] if ok else None
    out = {"limits": in_force, "capital": capital, "waiting": lm.waiting(hist, now_ms), "reached": reached,
           "last": last, "since": None, "history": hist}
    if reached is not None:
        return dict(out, state=QUIET)
    if not in_force:
        return dict(out, state=ACTIVE)
    #: THE 15 MINUTES COUNT FROM THE LAST SUCCESSFUL READ — YESTERDAY'S LAST ONE AT THE DAY'S TURN — OR FROM THE MOMENT
    #: A LIMIT WAS SET WHERE NONE WAS, WHICHEVER IS LATER: a first limit waits for the job's first read; changing a limit
    #: already set never lifts a hold (adversarial review of S3, finding 3)
    before = [x for x in lines(account_dir, lm.day_of(lm.day_start(now_ms) - 1)) if x.get("ok")]
    ref = max([x["t_ms"] for x in ok + before[-1:]] + [lm.first_set(hist, now_ms), 0])
    if now_ms - ref >= SERVES_MS:
        return dict(out, state=HELD, since=ref + SERVES_MS)
    return dict(out, state=ACTIVE)


def state(account_dir, now_ms: int) -> str:
    """Contract `spotting_state`: `active`, `quiet` or `held`."""
    return view(account_dir, now_ms)["state"]


# -- a read ------------------------------------------------------------------------------------------------------------

STATE_FILE = "counters-state.json"


def _kept(account_dir) -> dict:
    try:
        got = json.loads((Path(account_dir) / DIR / STATE_FILE).read_text())
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def _keep(account_dir, kept: dict) -> None:
    p = Path(account_dir) / DIR / STATE_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(kept, default=str))
    tmp.replace(p)


def _positions(answer: dict) -> tuple:
    """`({coin: (size, mark)}, account value)` of one dex's `clearinghouseState`; the mark from its position value."""
    if not isinstance(answer, dict) or not isinstance(answer.get("assetPositions"), list):
        raise Unread("positions unread")
    out = {}
    for row in answer["assetPositions"]:
        p = (row or {}).get("position") or {}
        size = _d(p.get("szi") or 0)
        if size == 0:
            continue
        out[p["coin"]] = (size, _d(p["positionValue"]) / abs(size))
    value = (answer.get("marginSummary") or {}).get("accountValue")
    return out, value, answer.get("withdrawable")


def read(account_dir, address: str, *, now_ms: int, info, mark_00, kept: "dict | None" = None) -> dict:
    """ONE READ OF THE DAY COUNTERS, WRITTEN AS ONE LINE (contract `day_counters_read`) and returned. `info(body, weight)`
    asks Hyperliquid's public `info` within the reader's ceiling; `mark_00(coin, day_ms)` the close of its 23:00 1h
    candle, None unread. Positions of every dex at each read; the fills since 00:00 only when a position or the account
    value moved since the last read (or at the day's first); the funding once an hour. A part unread: the line `ok`
    False with why, its kept state untouched."""
    day, start = lm.day_of(now_ms), lm.day_start(now_ms)
    in_force, capital, _hist = lm.of_account(account_dir, now_ms)
    kept = _kept(account_dir) if kept is None else kept
    if kept.get("day") != day:
        kept = {"day": day, "dexes": sorted(set(kept.get("dexes") or [])), "fills": [], "funding": [],
                "funding_ms": None, "sig": None, "listed": None}
    line = {"t_ms": int(now_ms), "ok": False, "day": day,
            "limits_effective": {k: (format(v, "f") if isinstance(v, D) else v) for k, v in in_force.items()}}
    try:
        #: EVERY PERP DEX THE NETWORK LISTS (`perpDexs`, read once a day; adversarial review of S3, finding 2): a
        #: position held since yesterday on a dex today's fills never name is read, never taken for flat
        if not kept.get("listed"):
            got_dexes = info({"type": "perpDexs"}, PAGE_WEIGHT)
            if not isinstance(got_dexes, list):
                raise Unread("dexes unread")
            kept["listed"] = sorted({str(d["name"]) for d in got_dexes if isinstance(d, dict) and d.get("name")})
        dexes = sorted(set(DEXES) | set(kept.get("dexes") or []) | set(kept["listed"]))
        positions, values, free = {}, {}, None

        def dex(d):
            nonlocal free
            try:
                answer = info({"type": "clearinghouseState", "user": address, "dex": d}, STATE_WEIGHT)
            except Exception as exc:                    # noqa: BLE001 — a dex unread fails the read
                raise Unread(f"dex {d or 'main'} unread ({type(exc).__name__})") from None
            got, value, withdrawable = _positions(answer)
            positions.update(got)
            values[d] = value
            if d == "":
                free = withdrawable
        for d in dexes:
            dex(d)
        sig = json.dumps([sorted((c, str(s)) for c, (s, _m) in positions.items()), sorted(values.items())])
        fills = list(kept.get("fills") or [])
        reread = sig != kept.get("sig") or not kept.get("fills_read")
        if reread:
            seen = {str(f.get("tid")) for f in fills}
            since = max([int(f["time"]) for f in fills] + [start])
            while True:
                #: TO THE INSTANT OF THE ASK, NOT OF THE READ'S START (review of S3, finding 1): the positions read
                #: again after, and compared
                page = info({"type": "userFillsByTime", "user": address, "startTime": since,
                             "endTime": int(now_ms) + HOUR_MS}, PAGE_WEIGHT)
                if not isinstance(page, list):
                    raise Unread("fills unread")
                new = [f for f in page if str(f.get("tid")) not in seen and int(f["time"]) >= start]
                seen.update(str(f.get("tid")) for f in new)
                fills += new
                if len(page) < FILLS_CAP or not new:
                    break
                since = max(int(f["time"]) for f in page)
            kept["fills_read"] = True
        #: A DEX FIRST NAMED BY TODAY'S FILLS: its positions read in this very read, never taken for flat
        found = {dex_of(f["coin"]) for f in fills if is_perp(f)} - set(dexes)
        if reread:
            #: A FILL BETWEEN THE POSITIONS' READ AND THE FILLS' (review of S3, finding 1): the positions read again
            #: once the fills are; a size that moved meanwhile fails the read — never a position without its fill
            first = {c: s for c, (s, _m) in positions.items()}
            positions.clear()
            for d in sorted(set(dexes) | found):
                dex(d)
            sig = json.dumps([sorted((c, str(s)) for c, (s, _m) in positions.items()), sorted(values.items())])
            if {c: s for c, (s, _m) in positions.items() if dex_of(c) not in found} != first:
                raise Unread("a position moved during the read")
        else:
            for d in sorted(found):
                dex(d)
        funding = list(kept.get("funding") or [])
        if kept.get("funding_ms") is None or now_ms - int(kept["funding_ms"]) >= HOUR_MS:
            got = info({"type": "userFunding", "user": address, "startTime": start, "endTime": int(now_ms)},
                       PAGE_WEIGHT)
            if not isinstance(got, list):
                raise Unread("funding unread")
            funding = [x for x in got if int(x.get("time") or 0) >= start]
            kept["funding_ms"] = int(now_ms)
        sizes_00 = {}
        for coin in {f["coin"] for f in fills if is_perp(f)} | set(positions):
            moved = sum((signed(f) for f in fills if is_perp(f) and f["coin"] == coin), D(0))
            sizes_00[coin] = positions.get(coin, (D(0), None))[0] - moved
        #: THE 00:00 MARKS, READ ONCE A DAY: the 23:00 candle never changes once closed
        marks = dict(kept.get("marks") or {})
        for c, s in sizes_00.items():
            if s != 0 and marks.get(c) is None:
                got_mark = mark_00(c, start)
                if got_mark is not None:
                    marks[c] = str(got_mark)
        kept["marks"] = marks
        got = day_pnl(fills, positions, marks, funding, day_ms=now_ms)
        pnl, realized, opened = parts(got)
        #: THE LEDGER'S « TRADES OPENED TODAY », THE ONE COUNT RISK'S CARD AND THE REVIEW READ (coach spine AD-53)
        count = hf.trades_opened_today(fills, now_ms)
        pct = loss_pct(got["pnl"], capital)
        line.update(ok=True, day_pnl_usd=format(pnl, "f"), realized_usd=format(realized, "f"),
                    open_usd=format(opened, "f"), day_loss_pct=None if pct is None else format(pct, "f"),
                    trades=count, capital_usd=None if capital is None else format(capital, "f"),
                    account_value_usd=_sum(values.values()), available_usd=None if free is None else str(free),
                    reached=judge(pct, count, in_force))
        kept.update(dexes=sorted(set(dexes) | found), fills=fills, funding=funding, sig=sig)
        _keep(account_dir, kept)
    except Unread as exc:
        line.update(ok=False, reached=None, why=str(exc))
    except Exception as exc:                            # noqa: BLE001 — a read that failed is said, never a zero
        line.update(ok=False, reached=None, why=f"{type(exc).__name__}: {exc}"[:200])
    write(account_dir, line)
    return line


READER = "spotting-counters"
#: THE MOST A RUN WAITS FOR ITS ROOM, FROM ITS FIRST READ (review of #1825): short of the 240 s its unit gives it
#: beside the scan's messages (TimeoutStartSec, its kill counted a success): behind the night's slice of the background, a
#: read gives up (`candles.Deferred`) and its line says it, never a run killed in silence
WAIT_UNTIL_S = 180


def hyperliquid(root, net: str, *, clock, sleep):
    """`(info, mark_00, measures)` FOR A READ (AD-12): Hyperliquid's public `info` of the network within the background's
    one ceiling, as « spotting-counters », waiting for its room until WAIT_UNTIL_S at most — the seconds waited counted
    for the digest (AD-19); the close of a coin's 23:00 1h candle, from the series kept when it holds it (Mainnet's),
    else one read."""
    from openinterests.execution import network
    from openinterests.market import candles as cd
    from openinterests.market.kept_candles import stored
    waited = {"s": 0.0}

    def counted_sleep(s):
        waited["s"] += s
        sleep(s)
    pacer = cd.pacer_for(root, READER, clock=clock, sleep=counted_sleep)
    ask = network.reader(net)
    end = []

    def bound():
        if not end:                                     # from its first read (spotting's run makes it long before)
            end.append(clock() + WAIT_UNTIL_S)
        pacer.within = max(end[0] - clock(), 0.0)

    def info(body, weight):
        bound()
        pacer.spend(weight)
        return ask(body)

    def mark_00(coin, start_ms):
        at = start_ms - HOUR_MS
        #: THE SERIES KEPT ARE MAINNET'S MARKET DATA: Testnet's positions are marked on Testnet's own candles
        for row in stored(root, coin, "1h") if net == "mainnet" else ():
            if int(row["t"]) == at:
                return row["c"]
        try:
            bound()
            rows = cd.read(coin, "1h", at, start_ms, pacer=pacer, post=ask)
        except Exception:                               # noqa: BLE001 — unread: the read fails, never a mark guessed
            return None
        return next((r["c"] for r in rows if int(r["t"]) == at), None)

    def measures():
        return {"weight": pacer.total, "waited_s": round(waited["s"], 1)}
    return info, mark_00, measures


def _sum(values) -> "str | None":
    try:
        got = [_d(v) for v in values]
    except (ArithmeticError, ValueError, TypeError):
        return None
    return format(sum(got, D(0)), "f") if got and all(v is not None for v in got) else None
