"""THE REVIEW'S READS OUTSIDE HYPERLIQUID (epic-pre-order-review, technical design 2.8.0, S7: AD-118, AD-119; PRD 4.5
« Sources », 19 and 21). Two hourly series, each kept in a file under `<root>/preorder/outside/` and read again at most
once an hour, by the map's worker only (the review reads the map, AD-33):
- Binance's long and short accounts ratio (`globalLongShortAccountRatio`, period 1h), the last 30 days of a market
  Binance lists (`binance.facts_symbol`), for G13;
- Deribit's DVOL (`public/get_volatility_index_data`, resolution 1h), the last 31 days of BTC and ETH, for I8.

A read that fails leaves the kept file as it is (said in the log); the map then judges its age: two hours behind its
close, the series is « not read » (AD-118, AD-119). No key, no account: public data."""
from __future__ import annotations

import json
import logging
import os
import threading
from pathlib import Path

log = logging.getLogger(__name__)
H = 3_600_000
DIR = Path("preorder") / "outside"
#: THE HOURS KEPT: 30 days of the ratio (Binance serves no more), 31 days of DVOL (720 hours before the last)
RATIO_HOURS, DVOL_HOURS = 720, 744
#: A SERIES READ AGAIN AT MOST THIS OFTEN
EVERY_MS = H
BINANCE = "https://fapi.binance.com/futures/data/globalLongShortAccountRatio"
DERIBIT = "https://www.deribit.com/api/v2/public/get_volatility_index_data"
#: THE CURRENCIES DERIBIT PUBLISHES A DVOL FOR
DVOL_OF = {"BTC": "BTC", "ETH": "ETH"}
#: ONE PAGE'S SOCKET TIMEOUT, the decisions service's (`get_json`'s); spotting's review passes its own, shorter
TIMEOUT_S = 25


class Refused(Exception):
    """A READ THE CALLER REFUSED ITSELF BEFORE ANY REQUEST (spotting's review past its time): never the source's
    failure — nothing recorded, the next reader of the close reads it (adversarial review of #1801)."""


def _get(url: str, timeout: float = TIMEOUT_S):
    from openinterests.data.http import get_json
    return get_json(url, timeout=timeout)


def _load(path: Path) -> dict:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc, dict) else {}


def _save(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, path)


def _merge(old: list, new: list, keep: int) -> list:
    by = {int(t): v for t, v in old}
    by.update({int(t): v for t, v in new})
    return [[t, by[t]] for t in sorted(by)][-keep:]


def _kept(root, name: str, close_ms: int, keep: int, read) -> dict:
    """The kept series `name` brought to `close_ms`: read again (from its last hour, or whole) when its last hour is
    behind the close's last closed hour and its last read is an hour old; `{hours: [[t_ms, value]], read_ms}`."""
    path = Path(root) / DIR / f"{name}.json"
    doc = _load(path)
    hours = doc.get("hours") or []
    last = int(hours[-1][0]) if hours else None
    due = close_ms - H
    if last is not None and last >= due:
        return doc
    if doc.get("read_ms") is not None and close_ms - int(doc["read_ms"]) < EVERY_MS and last is not None \
            and close_ms - int(doc["read_ms"]) >= 0:
        return doc
    #: A READ THAT FAILED IS NOT TRIED AGAIN FOR THE SAME CLOSE (adversarial review of 3f0fea0a: each map of the hour
    #: paid the read's timeout again on the worker's one thread)
    if doc.get("tried_ms") == close_ms:
        return doc
    start = close_ms - keep * H if last is None else last
    try:
        got = read(start, close_ms)
    except Refused:
        return doc                                      # the caller's own bound: the file as it was, nothing recorded
    except Exception as exc:                            # noqa: BLE001 — the kept file stands, its age said by the map
        log.warning("%s not read: %s: %s", name, type(exc).__name__, exc)
        doc = dict(doc, tried_ms=close_ms)
        _save(path, doc)
        return doc
    doc = {"hours": _merge(hours, got, keep), "read_ms": close_ms}
    _save(path, doc)
    return doc


def ratio(root, coin: str, close_ms: int, *, get=_get) -> "dict | None":
    """G13'S SERIES (AD-118): the hourly `longShortRatio` of `coin`'s Binance contract, closed hours only; None when
    Binance lists none (G13 not applicable)."""
    from openinterests.market import binance
    sym = binance.facts_symbol(coin)
    if sym is None:
        return None

    def read(start_ms, end_ms):
        #: BACKWARDS FROM THE CLOSE (Binance refuses a `startTime` at its 30 days' edge, read 2026-12-21): pages of 500
        #: by `endTime`, until the start or a short page
        out, end = [], end_ms
        while True:
            rows = get(f"{BINANCE}?symbol={sym}&period=1h&endTime={end}&limit=500") or []
            got = [[int(x["timestamp"]) // H * H, str(x["longShortRatio"])] for x in rows]
            out += [g for g in got if start_ms <= g[0] and g[0] + H <= end_ms]
            if len(rows) < 500 or not got or got[0][0] <= start_ms:
                break
            end = got[0][0] - 1
        return out
    return _kept(root, f"ratio-{sym}", close_ms, RATIO_HOURS, read)


def dvol(root, coin: str, close_ms: int, *, get=_get) -> "dict | None":
    """I8'S SERIES (AD-119): Deribit's hourly DVOL closes of BTC or ETH, closed hours only; None for any other market
    (I8 not applicable)."""
    cur = DVOL_OF.get(coin)
    if cur is None:
        return None

    def read(start_ms, end_ms):
        out, end = [], end_ms
        while True:
            doc = get(f"{DERIBIT}?currency={cur}&start_timestamp={start_ms}&end_timestamp={end}&resolution=3600")
            res = (doc or {}).get("result") or {}
            rows = [[int(r[0]) // H * H, str(r[4])] for r in res.get("data") or ()]
            out += [r for r in rows if r[0] + H <= end_ms]
            cont = res.get("continuation")
            if not cont or not rows or int(cont) <= start_ms:
                break
            end = int(cont)
        return out
    return _kept(root, f"dvol-{cur}", close_ms, DVOL_HOURS, read)
