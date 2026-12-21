"""THE BOOK'S DEPTH KEPT OVER 24 HOURS, FOR I5 SWING (epic-pre-order-review, technical design 2.8.0, S6: AD-115,
AD-116; Mary, round 28: « in swing, the median depth of the last 24h of book reads; without it, intraday only »).

One thread of the decisions service, « preorder-depth », started with the service when the packaged catalogue version
holds an I5 swing row (v0004 keeps no depth). Every `rules.DEPTH_EVERY_S` it reads, for each depth market, `l2Book`
twice, at `nSigFigs` 3 and 2, through the order network's raw reader (the pages' share never pays) and spent first on
the background pacer « preorder » (`preorder.book`'s own, deferred never refused: a read past its turn is skipped), and
keeps `<root>/preorder/depth/<coin>.json`, the reads of the last 24 hours, replaced whole. THE DEPTH MARKETS: spotting's
watched markets and every coin whose map the worker built in the last `rules.DEPTH_WANTED_S` (its cache's close), the
most recent first, `rules.DEPTH_MARKETS` at most.

`Depth.of(coin, now_ms)` gives a review the kept reads, from memory after the first load: no read, no wait (AD-33)."""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from pathlib import Path

from openinterests.preorder import book as bk
from openinterests.preorder import rules

log = logging.getLogger(__name__)
DIR = Path("preorder") / "depth"
#: THE TWO AGGREGATIONS KEPT (AD-115): 20 levels a side at 3 and 2 significant figures
NSIGS = (3, 2)
KEEP_MS = 24 * 3_600_000


def _safe(coin: str) -> str:
    from openinterests.market.candles import _safe as safe
    return safe(coin)


def _encode(read: dict) -> dict:
    return {"t_ms": read["t_ms"], "nsig": read["nsig"],
            "bids": [[str(p), str(s)] for p, s in read["bids"]], "asks": [[str(p), str(s)] for p, s in read["asks"]]}


def _decode(doc: dict) -> "dict | None":
    from decimal import Decimal as D
    try:
        return {"t_ms": int(doc["t_ms"]), "nsig": doc["nsig"],
                "bids": [(D(p), D(s)) for p, s in doc["bids"]], "asks": [(D(p), D(s)) for p, s in doc["asks"]]}
    except (KeyError, TypeError, ValueError, ArithmeticError):
        return None


def markets(root, now_ms: int) -> list:
    """THE DEPTH MARKETS AT `now_ms` (AD-115): the coins whose map was built in the last `DEPTH_WANTED_S` (a review
    asked it: the markets he trades), the most recent first, then spotting's watched markets; `DEPTH_MARKETS` at
    most."""
    root = Path(root)
    built = []
    for path in (root / "preorder" / "map-cache").glob("*.json"):
        try:
            m = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(m, dict) and isinstance(m.get("coin"), str) and isinstance(m.get("close_ms"), int) \
                and now_ms - m["close_ms"] < rules.DEPTH_WANTED_S * 1000:
            built.append((-m["close_ms"], m["coin"]))
    out = [c for _t, c in sorted(built)]
    try:
        from openinterests.spotting import store
        out += [c for c in sorted(store.markets(root)) if c not in out]
    except Exception:                                   # noqa: BLE001 — spotting not kept here: its markets none
        pass
    return out[:rules.DEPTH_MARKETS]


class Depth:
    """THE KEPT DEPTH OF ONE DECISIONS SERVICE (AD-115). `post`: the order network's raw info reader (`body →
    answer`); `pacer`: the background's « preorder » (built from `root` when None)."""

    def __init__(self, root, *, post, clock=time.time, sleep=time.sleep, pacer=None):
        self.root, self.post, self.clock, self.sleep = Path(root), post, clock, sleep
        self._pacer = pacer
        self._lock = threading.Lock()
        self._kept: dict = {}           # coin: [read], oldest first
        self._loaded: set = set()
        self._last_round_ms = None
        self._thread = None
        self._stop = threading.Event()
        self.status = {"read": 0, "skipped": 0, "failed": 0, "last_error": None}

    def _now_ms(self) -> int:
        return int(self.clock() * 1000)

    def _path(self, coin: str) -> Path:
        return self.root / DIR / f"{_safe(coin)}.json"

    def _load(self, coin: str) -> list:
        """The coin's kept reads, read from its file once."""
        with self._lock:
            if coin in self._loaded:
                return list(self._kept.get(coin, ()))
        try:
            doc = json.loads(self._path(coin).read_text(encoding="utf-8"))
            reads = [r for r in (_decode(x) for x in doc.get("reads") or ()) if r is not None]
        except (OSError, ValueError, AttributeError):
            reads = []
        with self._lock:
            if coin not in self._loaded:
                self._kept[coin] = sorted(reads, key=lambda r: (r["t_ms"], r["nsig"]))
                self._loaded.add(coin)
            return list(self._kept[coin])

    def keep(self, coin: str, reads: list, now_ms: int) -> None:
        """New reads of `coin` kept beside the last 24 hours' and written whole."""
        kept = [r for r in self._load(coin) + list(reads) if now_ms - KEEP_MS < r["t_ms"] <= now_ms + bk.CLOCK_SLACK_MS]
        kept.sort(key=lambda r: (r["t_ms"], r["nsig"]))
        with self._lock:
            self._kept[coin] = kept
        path = self._path(coin)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps({"coin": coin, "reads": [_encode(r) for r in kept]}), encoding="utf-8")
        os.replace(tmp, path)

    def of(self, coin: str, now_ms: int) -> dict:
        """THE COIN'S KEPT DEPTH FOR A REVIEW AT `now_ms` (AD-116): `{reads: [...]}`, the last 24 hours' reads, oldest
        first; `kept: False` when the coin is not a depth market kept here."""
        reads = [r for r in self._load(coin) if now_ms - KEEP_MS < r["t_ms"] <= now_ms + bk.CLOCK_SLACK_MS]
        return {"reads": reads, "kept": bool(reads)}

    # -- the round ----------------------------------------------------------------------------------------------------

    def due(self, now_ms: int) -> bool:
        return self._last_round_ms is None or now_ms - self._last_round_ms >= rules.DEPTH_EVERY_S * 1000

    def _spend(self) -> bool:
        from openinterests.market import candles as cd
        if self._pacer is None:
            self._pacer = cd.pacer_for(self.root, bk.WHO, clock=self.clock, sleep=self.sleep, within=bk.TURN_S)
        try:
            self._pacer.spend(bk.WEIGHT)
        except cd.Deferred:
            return False
        return True

    def read(self, coin: str, nsig: int, now_ms: int) -> "dict | None":
        """One read of `coin`'s book at `nsig`, spent first; None when deferred or failed (said in `status`)."""
        if not self._spend():
            self.status["skipped"] += 1
            return None
        try:
            answer = self.post({"type": "l2Book", "coin": coin, "nSigFigs": nsig})
        except Exception as exc:                        # noqa: BLE001 — a failed read is a read missing, nothing more
            self.status["failed"] += 1
            self.status["last_error"] = f"{coin}: {type(exc).__name__}: {exc}"[:200]
            return None
        got = bk.parse(answer, now_ms, nsig)
        if got is None:
            self.status["failed"] += 1
            return None
        self.status["read"] += 1
        return got

    def run_once(self, now_ms: "int | None" = None) -> int:
        """One round when due: every depth market read at each aggregation and kept; the count read."""
        now_ms = self._now_ms() if now_ms is None else now_ms
        if not self.due(now_ms):
            return 0
        self._last_round_ms = now_ms
        n = 0
        for coin in markets(self.root, now_ms):
            got = [r for r in (self.read(coin, nsig, now_ms) for nsig in NSIGS) if r is not None]
            if got:
                self.keep(coin, got, now_ms)
                n += len(got)
        return n

    def start(self) -> "Depth":
        with self._lock:
            if self._thread is None:
                self._thread = threading.Thread(target=self._loop, name="preorder-depth", daemon=True)
                self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.run_once()
            except Exception:                           # noqa: BLE001 — the thread never dies of one round
                log.exception("depth round")
            self._stop.wait(5.0)
