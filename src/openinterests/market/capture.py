"""HYPERLIQUID ASSET CONTEXTS, CAPTURED EVERY 5 MINUTES — Momentum Breakout
Swing, mandate §3bis (`docs/machine/MOMENTUM-BREAKOUT-SWING-MANDATE.md`).

WHAT ONE CAPTURE HOLDS
----------------------
One `metaAndAssetCtxs` read per Hyperliquid market (rules v2: all of them):
for every listed perpetual, `openInterest`
(in contracts, not dollars), `markPx`, `oraclePx`, `funding` (hourly) and
`dayNtlVlm`, as Hyperliquid serves them, with the read instant. A delisted
perpetual is not captured. A perpetual whose value cannot be read is left
out of that capture and named in `invalid`: its absence later reads as
missing history, never as a default.

WHY IT EXISTS
-------------
Hyperliquid serves no open-interest history. The filter compares the open
interest of the scan's own read, at instant t, with the capture closest to
t − 72 h, admitted only within ±10 minutes (`open_interest_at`).

ROLLING WINDOW
--------------
One gzip file per UTC day, `asset-ctx-YYYY-MM-DD.jsonl.gz`, one JSON line
per capture. `prune` keeps today and the seven previous days: raw data
roll; the decision values a scan draws from them are kept with its plans.
"""
from __future__ import annotations

import contextlib
import copy
import gzip
import io
import json
import math
import os
import re
import threading
import time
import zlib
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openinterests.market.hl_info import Unavailable, post_json

SOURCE = "metaAndAssetCtxs"
#: The five values kept, in this order.
FIELDS = ("openInterest", "markPx", "oraclePx", "funding", "dayNtlVlm")
#: KEPT BESIDE THEM, never in the five (the scan unpacks the five): the price
#: 24 hours ago, for the web's 24h change (frozen UX of 2026-10-05).
PREV_DAY = "prevDayPx"
RETENTION_DAYS = 7
D_MINUS_3_MS = 72 * 3600 * 1000
ADMITTED_MS = 10 * 60 * 1000
PREFIX, SUFFIX = "asset-ctx-", ".jsonl.gz"
#: A CAPTURE'S MARKETS AND CATEGORIES TAKEN AGAIN THIS LONG (`read`'s `known`) — never older once written: reused only
#: while they stay under it through a capture's longest run (its unit's deadline, deploy/openinterests-momentum-capture)
KNOWN_MS, CAPTURE_RUN_MS = 3_600_000, 360_000


def _value(field: str, text) -> "str | None":
    """The value as served, if it is a finite number within its field's range."""
    if not isinstance(text, str):
        return None
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None
    if not number.is_finite():
        return None
    if field in ("markPx", "oraclePx") and number <= 0:
        return None
    if field in ("openInterest", "dayNtlVlm") and number < 0:
        return None
    return text


#: HYPERLIQUID'S OWN MARKET; the others are named by their deployer (`xyz`…).
FIRST = "first"


#: `perpDexs` and `metaAndAssetCtxs` weigh 20 each (Hyperliquid's info weights).
INFO_WEIGHT = 20


#: THE PREDICTED FUNDING (epic-pre-order-review, technical design 2.5.0, AD-94; PRD 4.5 « Sources », 4): one
#: `predictedFundings` read after each capture is written, in the background's room until the next capture (the
#: funding filler's deadline, `kept_series.spender`; 20 more on the background), Hyperliquid's own venue's hourly rate
#: of each first-dex market, kept
#: two hours in its own file. Not the context's `funding`: that one is the instant's, this one the hour's so far (read
#: together on 2026-12-20, three times four seconds apart: 38 of 235 markets differ, the predicted rate unchanged
#: from one read to the next, the context's moving)
HL_PERP = "HlPerp"
PREDICTED_FILE = "predicted-funding.json"
PREDICTED_KEPT_MS = 2 * 3_600_000


def predicted_rates(post=post_json) -> dict:
    """`{coin: hourly rate as a string}` of Hyperliquid's venue (« HlPerp ») in `predictedFundings`; a market whose
    interval is given and not one hour, or whose rate is not a number, is left out. Raises on a failed or misunderstood
    read, and on an answer that gives no market (a changed shape is said, never kept as empty)."""
    answer = post({"type": "predictedFundings"})
    if not isinstance(answer, list):
        raise Unavailable("predictedFundings: answer not understood")
    out = {}
    for item in answer:
        try:
            coin, venues = item
            for name, v in venues or ():
                if name == HL_PERP and v and int(v.get("fundingIntervalHours") or 1) == 1:
                    out[coin] = str(Decimal(str(v["fundingRate"])))
        except (TypeError, ValueError, KeyError, InvalidOperation):
            continue
    if not out:
        raise Unavailable("predictedFundings: no market's hourly rate read")
    return out


def keep_predicted(root, t_ms: int, rates: dict) -> None:
    """THE PREDICTED RATES READ AT `t_ms` kept beside the older ones of the last two hours (`PREDICTED_KEPT_MS`),
    `{t_ms: {coin: rate}}`, replaced whole on disk (a reader sees the file before or after, never half)."""
    p = Path(root) / PREDICTED_FILE
    kept = predicted_kept(root)
    kept = {t: r for t, r in kept.items() if int(t_ms) - PREDICTED_KEPT_MS < t < int(t_ms)}
    kept[int(t_ms)] = dict(rates)
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text(json.dumps({str(t): r for t, r in sorted(kept.items())}, separators=(",", ":")))
    os.replace(tmp, p)


def predicted_kept(root) -> dict:
    """`{t_ms: {coin: rate}}` as kept; {} when there is no file or it is not understood."""
    try:
        doc = json.loads((Path(root) / PREDICTED_FILE).read_text())
        return {int(t): r for t, r in doc.items() if isinstance(r, dict)}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def markets(post=post_json, pacer=None) -> list:
    """Every Hyperliquid perpetual market: `first`, then the deployed ones, as
    `perpDexs` lists them. Listed is not vetted: a deployer's market is not
    selected by Hyperliquid (rules v2, Vincent 2026-09-30)."""
    if pacer is not None:
        pacer.spend(INFO_WEIGHT)
    try:
        answer = post({"type": "perpDexs"})
    except Unavailable:
        raise
    except Exception as exc:                            # noqa: BLE001
        raise Unavailable(f"perpDexs: {type(exc).__name__}") from None
    if not isinstance(answer, list):
        raise Unavailable("perpDexs: answer not understood")
    names = [FIRST]
    for d in answer:
        if d is None:
            continue
        name = d.get("name") if isinstance(d, dict) else None
        if not isinstance(name, str) or not name or ":" in name:
            raise Unavailable(f"perpDexs: a market without a usable name {d!r}")
        names.append(name)
    return names


def _market(post, market: str) -> tuple:
    """(ctx, invalid, size decimals) of one market; `Unavailable` when its
    answer is not understood."""
    body = {"type": SOURCE} if market == FIRST else {"type": SOURCE, "dex": market}
    try:
        answer = post(body)
    except Unavailable:
        raise
    except Exception as exc:                            # noqa: BLE001
        raise Unavailable(f"{SOURCE} {market}: {type(exc).__name__}") from None
    if not (isinstance(answer, list) and len(answer) == 2
            and isinstance(answer[0], dict) and isinstance(answer[1], list)
            and isinstance(answer[0].get("universe"), list)):
        raise Unavailable(f"{SOURCE} {market}: answer not understood")
    universe, contexts = answer[0]["universe"], answer[1]
    if len(universe) != len(contexts):
        raise Unavailable(f"{SOURCE} {market}: {len(universe)} perpetuals, "
                          f"{len(contexts)} contexts")
    ctx, invalid, sizes, fees, prev = {}, [], {}, {}, {}
    for listing, context in zip(universe, contexts):
        name = listing.get("name") if isinstance(listing, dict) else None
        if not isinstance(name, str) or not name:
            raise Unavailable(f"{SOURCE} {market}: a perpetual without a name")
        if (market == FIRST) == (":" in name):
            raise Unavailable(f"{SOURCE} {market}: {name!r} is not a name of this market")
        if listing.get("isDelisted"):
            continue
        values = [_value(f, context.get(f)) if isinstance(context, dict) else None
                  for f in FIELDS]
        if None in values:
            invalid.append(name)
        else:
            ctx[name] = values
            before = _value("markPx", context.get(PREV_DAY))
            if before is not None:
                prev[name] = before
            if isinstance(listing.get("szDecimals"), int):
                sizes[name] = listing["szDecimals"]
            fees[name] = {"deployer_fee_scale": listing.get("deployerFeeScale"),
                          "growth_mode": listing.get("growthMode") == "enabled"}
    return ctx, invalid, sizes, fees, prev


def market_of(contract: str) -> str:
    return contract.split(":", 1)[0] if ":" in contract else FIRST


def read(*, post=post_json, clock=time.time, sizes: bool = False, pacer=None, known=None) -> dict:
    """One capture of EVERY Hyperliquid perpetual market. A market whose
    answer is not understood is named in `unread`, the others are kept; only
    when none reads is the capture `Unavailable`. With `sizes`, each listed
    contract's size decimals come along (for a plan's size). With `pacer`,
    each request spends its weight first. `known`: a capture of less than an hour (`KNOWN_MS`) whose markets and
    categories are taken as they are — `perpDexs` and `perpCategories` read once an hour (Fable's decision of
    2026-11-24: 260 -> 220 a capture on Testnet, sized on 61 a minute)."""
    known = known if known and known.get("markets") and known.get("categories") else None
    names = list(known["markets"]) if known else markets(post, pacer)
    #: WHEN ITS MARKETS WERE READ — `perpDexs`' answer, before the markets' reads (Codex adversarial review of ce326595:
    #: stamped after them, a paced capture's names looked younger than they were); its categories read after, never older
    read_ms = int(known.get("known_ms", known["t_ms"])) if known else int(clock() * 1000)
    ctx, invalid, unread, size, fee, prev = {}, [], [], {}, {}, {}
    for m in names:
        if pacer is not None:
            pacer.spend(INFO_WEIGHT)
        try:
            c, inv, sz, fe, pv = _market(post, m)
        except Unavailable:
            unread.append(m)
            continue
        ctx.update(c)
        invalid += inv
        size.update(sz)
        fee.update(fe)
        prev.update(pv)
    if len(unread) == len(names):
        raise Unavailable(f"{SOURCE}: no market could be read")
    t_ms = int(clock() * 1000)
    out = {"t_ms": t_ms, "source": SOURCE, "ctx": ctx, "invalid": sorted(invalid),
           "markets": names, "unread": unread, "prev_day": prev,
           "categories": dict(known["categories"]) if known else categories(post, pacer),
           #: WHEN ITS MARKETS AND CATEGORIES WERE READ (Codex code review of 5b20ff30: the hour counted from the latest
           #: capture renewed itself at each one) — inherited with them
           "known_ms": read_ms}
    if sizes:
        out["sizes"] = size
        out["fees"] = fee
    return out


#: HYPERLIQUID'S ASSET TYPES, its own words (`perpCategories`), as Markets names them (moved from `app.columns`: a
#: system's universes are these types, read by a process that imports no page)
CATEGORY = {"crypto": "Crypto", "stocks": "Stocks", "stock": "Stocks", "commodities": "Commodities",
            "indices": "Indices", "fx": "FX", "preipo": "Pre-IPO", "rates": "Rates"}


def category_of(coin: str, categories: dict) -> "str | None":
    """A market's asset type, Hyperliquid's word; a first-DEX market it does not list is Crypto; unlisted elsewhere,
    None — never guessed."""
    got = (categories or {}).get(coin)
    if got:
        return CATEGORY.get(str(got).lower())
    return "Crypto" if ":" not in coin else None


def price_step(price: Decimal, sz_decimals: int) -> Decimal:
    """Hyperliquid's price grid near `price`: five significant figures, and no more than 6 − size decimals (moved from
    `ideas.plans`, so that a reader of prices imports no order module)."""
    exponent = math.floor(price.log10()) - 4
    return max(Decimal(10) ** exponent, Decimal(10) ** -(6 - sz_decimals))


def categories(post=post_json, pacer=None) -> dict:
    """`{market: category}` AS HYPERLIQUID CLASSES ITS MARKETS (`perpCategories`: crypto, stocks, commodities, indices,
    fx, preipo, rates) — Markets' asset types (manual trade process mandate, revision 6); {} unread, never guessed."""
    if pacer is not None:
        pacer.spend(INFO_WEIGHT)
    try:
        answer = post({"type": "perpCategories"})
    except Exception:                                   # noqa: BLE001
        return {}
    if not isinstance(answer, list):
        return {}
    return {x[0]: x[1] for x in answer
            if isinstance(x, list) and len(x) == 2 and isinstance(x[0], str) and isinstance(x[1], str)}


def _day(t_ms: int) -> str:
    return datetime.fromtimestamp(t_ms / 1000, timezone.utc).strftime("%Y-%m-%d")


#: A SPLIT IS ONE STEP BETWEEN TWO NEIGHBOUR CAPTURES (one missed at most, `STEP_MS`), judged on a deployer's market, where
#: shares split: 1.9 times catches a 2-for-1 with 5 % of drift in those minutes, and not para:ANSEM's fall of 2026-11-24,
#: ÷1.79 in five minutes; a 3-for-2 steps less than that fall did and is not told from it. Kept while a window reaches it
STEP, STEP_MS, STEP_KEPT_MS = Decimal("1.9"), 12 * 60_000, 7 * 24 * 3600 * 1000 + ADMITTED_MS


def _steps(before: dict, capture: dict) -> dict:
    """What `append` adds to a capture: `steps`, `{coin: the instant its price was first read after its last step}`, and
    `away`, the last mark of a deployer's market it does not hold (xyz halts one four hours around its split)."""
    t, ctx = capture["t_ms"], capture["ctx"]
    near = 0 < t - before["t_ms"] <= STEP_MS
    was = {**before.get("away", {}), **{c: v[MARK] for c, v in before["ctx"].items() if ":" in c and (near or c not in ctx)}}
    steps = {c: s for c, s in before.get("steps", {}).items() if t - s <= STEP_KEPT_MS}
    for c in was.keys() & ctx.keys():
        a, b = sorted((Decimal(str(ctx[c][MARK])), Decimal(str(was[c]))))
        if b >= a * STEP:
            steps[c] = t
    out = {"steps": steps, "away": {c: m for c, m in was.items() if c not in ctx}}
    return {k: v for k, v in out.items() if v}


def append(root, capture: dict) -> Path:
    """Append one capture to its UTC day's file, with the markets whose price stepped (`_steps`)."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    try:
        before = latest(root, now_ms=capture["t_ms"])
        capture = {**capture, **_steps(before, capture)} if before else capture
    except Exception:                                   # noqa: BLE001 — a day file cut short never costs a capture
        pass
    path = root / f"{PREFIX}{_day(capture['t_ms'])}{SUFFIX}"
    with gzip.open(path, "at") as f:
        f.write(json.dumps(capture, separators=(",", ":")) + "\n")
    return path


def prune(root, *, now_ms: int) -> list:
    """Remove the day files older than the window; return their names."""
    oldest = (datetime.fromtimestamp(now_ms / 1000, timezone.utc).date()
              - timedelta(days=RETENTION_DAYS)).isoformat()
    removed = []
    for path in sorted(Path(root).glob(f"{PREFIX}*{SUFFIX}")):
        if path.name[len(PREFIX):-len(SUFFIX)] < oldest:
            path.unlink()
            removed.append(path.name)
    return removed


#: A LINE'S INSTANT, READ BEFORE THE LINE (2026-10-14, the minute's render): `append` writes `t_ms` first; a line
#: written otherwise is decoded whole to learn it — never skipped.
_T_MS = re.compile(r'\{"t_ms":\s*(-?\d+)\s*[,}]')
#: ONE RENDER'S DAY FILES (`memo`): {path: (stat, compressed bytes, index, {index: decoded})}; None outside a
#: render. The file is kept COMPRESSED (the memory limit of 200 MB of the minute's service): `append` writes one gzip
#: member per capture, and a capture is decoded by decompressing its own member again.
_MEMO: "dict | None" = None
_CHUNK = 1 << 16


@contextlib.contextmanager
def memo():
    """WITHIN ONE RENDER, EACH DAY FILE IS DECOMPRESSED ONCE and each capture decoded once, whatever the number
    of readers — a file changed meanwhile (its size or time) is read again; nothing is kept afterwards."""
    global _MEMO
    outer = _MEMO
    if outer is None:
        _MEMO = {}
    try:
        yield
    finally:
        if outer is None:
            _MEMO = None


def _t_of(line: str) -> int:
    m = _T_MS.match(line)
    return int(m.group(1)) if m else int(json.loads(line)["t_ms"])


def _read_day(path: Path) -> bytes:
    return path.read_bytes()


def _members(data: bytes) -> "list | None":
    """`[(t_ms, start, end, k)]`: each line, its gzip member's bounds in `data` and its rank in the member; None when
    a member does not end its last line (a line across members: the caller reads the file whole)."""
    view, pos, n, out = memoryview(data), 0, len(data), []
    while pos < n:
        d, parts, fed = zlib.decompressobj(31), [], pos
        while not d.eof:
            if fed >= n:
                raise EOFError("Compressed file ended before the end-of-stream marker was reached")
            chunk = view[fed:fed + _CHUNK]
            parts.append(d.decompress(chunk))
            fed += len(chunk)
        end = fed - len(d.unused_data)
        text = b"".join(parts).decode()
        if text and not text.endswith("\n"):
            return None
        out += [(_t_of(line), pos, end, k) for k, line in enumerate(text.split("\n")[:-1])]
        pos = end
    return out


def _memo_of(path: Path):
    st = os.stat(path)
    key, got = str(path), _MEMO.get(str(path))
    if got is None or got[0] != (st.st_mtime_ns, st.st_size):
        data = _read_day(path)
        index = _members(data)
        if index is None:                               # never written so: its lines, decompressed
            with gzip.open(io.BytesIO(data), "rt") as f:
                lines = list(f)
            data, index = lines, [(_t_of(line), i, i, 0) for i, line in enumerate(lines)]
        got = _MEMO[key] = ((st.st_mtime_ns, st.st_size), data, index, {})
    return got


#: EACH DAY FILE'S INDEX, KEPT FOR THE PROCESS OUTSIDE A RENDER (2026-11-20, the served asset views: the bases of an
#: asset's changes took a median 370 ms in 437 of 673 views — every day file they span decompressed whole at each
#: minute): {path: (stat, [(t_ms, start, end, k)] or None)}. A past day never changes; today's only grows by one
#: member per capture (`append`), so only its new members are read. Holds offsets only, a few kB a day.
_INDEX: dict = {}
#: THE LAST CAPTURES DECODED OUTSIDE A RENDER, by (path, stat, start, k): each answer a fresh copy of them
_DECODED: "dict" = {}
_KEPT_DAYS, _KEPT_CAPTURES = 10, 16
_LOCK = threading.Lock()


def _kept_index(path: Path) -> tuple:
    """`(the file's version, its members)` (`_members`), indexed once per version of the file: grown since (`append`),
    its new members only; otherwise — another size or time, shorter — anew. Members None: not written one line per
    member, or a member being written (read whole, as before). The least recently read files dropped first."""
    st = os.stat(path)
    stat, key = (st.st_mtime_ns, st.st_size), str(path)
    with _LOCK:
        got = _INDEX.pop(key, None)
        if got is not None:
            _INDEX[key] = got                           # read now: the last one dropped
    if got is not None and got[0] == stat:
        return got
    index = None
    try:
        if got is not None and got[1] and got[0][1] < st.st_size and got[1][-1][2] == got[0][1]:
            with open(path, "rb") as f:
                f.seek(got[0][1])
                more = _members(f.read())
            if more is not None:
                index = got[1] + [(t, a + got[0][1], b + got[0][1], k) for t, a, b, k in more]
        if index is None:
            index = _members(_read_day(path))
    except (EOFError, zlib.error):                      # a member being written: read as before, indexed next time
        return stat, None
    with _LOCK:
        _INDEX.pop(key, None)
        _INDEX[key] = (stat, index)
        while len(_INDEX) > _KEPT_DAYS:
            del _INDEX[next(iter(_INDEX))]
    return stat, index


def _decode_member(path: Path, stat, start: int, end: int, k: int) -> dict:
    """One capture, its own gzip member read and decompressed — a copy, never shared with the next reader."""
    key = (str(path), stat, start, k)
    with _LOCK:
        got = _DECODED.get(key)
    if got is None:
        with open(path, "rb") as f:
            f.seek(start)
            got = json.loads(zlib.decompress(f.read(end - start), 31).decode().split("\n")[k])
        with _LOCK:
            _DECODED[key] = got
            while len(_DECODED) > _KEPT_CAPTURES:
                del _DECODED[next(iter(_DECODED))]
    return copy.deepcopy(got)


def _indexed(path: Path):
    """`(t_ms, decode)` of each line of a day file, in order; `decode()` gives the capture."""
    if _MEMO is None:
        stat, index = _kept_index(path)
        if index is None:
            with gzip.open(path, "rt") as f:
                for line in f:
                    yield _t_of(line), (lambda line=line: json.loads(line))
            return
        for t, start, end, k in index:
            yield t, (lambda start=start, end=end, k=k: _decode_member(path, stat, start, end, k))
        return
    _stat, data, index, decoded = _memo_of(path)
    for i, (t, start, end, k) in enumerate(index):
        def decode(i=i, start=start, end=end, k=k):
            if i not in decoded:
                line = (data[start] if isinstance(data, list)
                        else zlib.decompress(data[start:end], 31).decode().split("\n")[k])
                decoded[i] = json.loads(line)
            return decoded[i]
        yield t, decode


def _captures(root, first_ms: int, last_ms: int):
    """Every capture read between two instants, from the day files they span — only those lines decoded."""
    days = {_day(first_ms), _day(last_ms)}
    for day in sorted(days):
        path = Path(root) / f"{PREFIX}{day}{SUFFIX}"
        if not path.exists():
            continue
        for t, decode in _indexed(path):
            if first_ms <= t <= last_ms:
                capture = decode()
                if first_ms <= capture["t_ms"] <= last_ms:
                    yield capture


#: The fields of a captured context, in the order they are written.
OI, MARK, ORACLE, FUNDING, DAY_NOTIONAL = range(5)
#: 24 hours, for the list's Δ OI (display only, never a filter).
D_MINUS_1_MS = 24 * 3600 * 1000


def value_at(root, coin: str, target_ms: int, field: int) -> "tuple | None":
    """(value, read instant) of `field` in the capture closest to
    `target_ms`, admitted within ±10 minutes; the earlier one at equal
    distance; None when no capture of `coin` is admitted."""
    best = None
    for capture in _captures(root, target_ms - ADMITTED_MS, target_ms + ADMITTED_MS):
        values = capture["ctx"].get(coin)
        if values is None:
            continue
        key = (abs(capture["t_ms"] - target_ms), capture["t_ms"])
        if best is None or key < best[0]:
            best = (key, Decimal(values[field]), capture["t_ms"])
    return None if best is None else (best[1], best[2])


def at(root, target_ms: int) -> "dict | None":
    """THE ONE CAPTURE closest to `target_ms`, admitted within ±10 minutes (the earlier at equal distance); None when
    none."""
    best = None
    for capture in _captures(root, target_ms - ADMITTED_MS, target_ms + ADMITTED_MS):
        key = (abs(capture["t_ms"] - target_ms), capture["t_ms"])
        if best is None or key < best[0]:
            best = (key, capture)
    return None if best is None else best[1]


def ctx_at(root, target_ms: int) -> dict:
    """`{coin: values}` of the ONE capture closest to `target_ms` (`at`); {} when none — Markets' 24h bases (open
    interest, volume), read once a render."""
    best = at(root, target_ms)
    return {} if best is None else {c: v for c, v in best["ctx"].items() if v is not None}


def open_interests_at(root, target_ms: int) -> dict:
    """`{coin: open interest}` of the ONE capture closest to `target_ms` (`ctx_at`)."""
    return {c: Decimal(v[OI]) for c, v in ctx_at(root, target_ms).items()}


def latest(root, *, now_ms: int) -> "dict | None":
    """The last capture written by `now_ms` (today's file, else yesterday's); None
    when there is none — the web then shows no volume, never an old one as new."""
    for day_ms in (now_ms, now_ms - 86_400_000):
        path = Path(root) / f"{PREFIX}{_day(day_ms)}{SUFFIX}"
        if not path.exists():
            continue
        last = None
        for t, decode in _indexed(path):
            if t <= now_ms:
                last = decode
        if last is not None:
            return last()
    return None


def day_change(capture: dict, coin: str) -> "Decimal | None":
    """The 24h change of `coin` in one capture: mark ÷ the price 24 hours ago − 1;
    None when either is missing — an unknown change, never a zero."""
    values, before = capture["ctx"].get(coin), capture.get("prev_day", {}).get(coin)
    if values is None or before is None:
        return None
    return Decimal(values[MARK]) / Decimal(before) - 1


def samples(root, coin: str, targets, field: int = OI) -> list:
    """`[(read instant, value)]` of `field` for `coin` at each instant of `targets`: the capture nearest it within ±10
    minutes, ONE DECODED PER INSTANT (the index's times compared first); an instant without one left out, never
    filled. The Market data column's open interest curve (framing 88, lot 2)."""
    out, seen = [], set()
    for target in targets:
        best = None
        for day in sorted({_day(target - ADMITTED_MS), _day(target + ADMITTED_MS)}):
            path = Path(root) / f"{PREFIX}{day}{SUFFIX}"
            if not path.exists():
                continue
            for t, decode in _indexed(path):
                key = (abs(t - target), t)
                if key[0] <= ADMITTED_MS and (best is None or key < best[0]):
                    best = (key, decode)
        if best is None or best[0][1] in seen:
            continue
        values = best[1]()["ctx"].get(coin)
        if values is not None and values[field] is not None:
            seen.add(best[0][1])
            out.append((best[0][1], Decimal(values[field])))
    return out


def open_interest_at(root, coin: str, target_ms: int) -> "tuple | None":
    """(open interest, read instant) of the capture closest to `target_ms`."""
    return value_at(root, coin, target_ms, OI)

