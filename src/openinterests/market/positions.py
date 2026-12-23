"""THE STORE OF EXACT HYPERLIQUID POSITIONS (study 102-oi-levels, slice 1): every market's open interest walls (open
positions by entry price) and liquidation clusters, kept current, for every asset. One collector unit,
`openinterests-positions` (`scripts/machine/positions.py collect`), on the Testnet machine and its IP only: Mainnet's
background minute is spoken for (192 a minute, saturated on 2026-12-21); Mainnet pulls one small file. No consumer yet:
the chart's indicator, the Market data tile and the review's line read the files later, after the mock-ups.

A PERIODIC SWEEP OF THE LARGEST ACCOUNTS (Vincent, 2026-12-21: « Je veux pas non plus qu'on monte une usine à gaz »):
each account is read whole with `clearinghouseState` (weight 2, one call per dex it holds: « » for Hyperliquid's own,
then each HIP-3 dex, « xyz » for « xyz:GOLD »), again once its turn has come — every hour from $1M of positions, every
`TIERS` after that, dropped below $10K. A trade-by-trade roll-forward was built first and left: a liquidation price
moves with the account's margin, so it needs the read anyway, and the sweep reads everything the same way. On
2026-12-14 (Hydromancer's snapshot), 1 146 accounts of $1M or more held 80 % of all open interest, 4 518 of $100K more
13.8 %, 15 063 of $10K more 4.9 %.

THE ACCOUNTS: a one-off seed (`<root>/seed.json`, the snapshot's accounts of $10K or more, `scripts/oi_levels_seed.py`),
then every account a trade of `LARGE_USD` or more names on the `trades` stream (`users`: buyer, seller), which the
collector holds as `market.hl_flow` does (its `Collector`: one WebSocket, the 150 markets of the largest volume) and
taps (`Tap`). The stream costs no read.

THE BUDGET: every read through the machine's shared minute (`candles.SharedPacer`, reader `positions`, its share
`SHARE` a minute at most) and below a token bucket of `RATE` weight a minute (`SEED_RATE` while the seed lasts),
`BURST` ahead at most (`Budget`); no read while a signed Testnet asset page is open (`candles.present`). Past the
budget, the turns simply come later.

THE STORE (`<root>`, the collecting machine's): `state.json.gz` and `status.json` private (0600: the addresses never
leave this machine); `public/oi-levels/` what may leave it, each file passed through `oi_levels.public`: every
`PUBLISH_MS`, `<coin>.json` per market, `summary.json`, and `latest.json.gz` (the summary and every market's document:
the one file Mainnet pulls); `hours/<day>.jsonl.gz`, each closed hour's documents, kept `KEEP_DAYS`. Public reads only:
no key, no order."""
from __future__ import annotations

import gzip
import json
import logging
import math
import os
import threading
import time
from collections import deque
from pathlib import Path

from openinterests.market import hl_flow, oi_levels

log = logging.getLogger(__name__)
H = 3_600_000
DAY_MS = 24 * H
#: AN ACCOUNT FOLLOWED FROM THIS MANY DOLLARS, ITS POSITIONS OR ONE TRADE OF IT
LARGE_USD = 10_000.0
#: EACH ACCOUNT READ AGAIN AFTER THIS, BY ITS DOLLARS HELD (the largest first when the budget is short)
TIERS = ((1_000_000.0, H), (100_000.0, 8 * H), (LARGE_USD, 48 * H))
#: THE BUDGET, IN HYPERLIQUID'S WEIGHT: a minute on average, while the seed lasts, the most ahead, its share of a minute
#: (Hyperliquid's 1 200 a minute per IP)
RATE, SEED_RATE, BURST, SHARE = 150, 240, 60, 300
STATE_WEIGHT, INFO_WEIGHT = 2, 20
#: WHAT AN ACCOUNT IS (epic positioning, 2026-12-23), from its `portfolio` (its week's volume, its profit since it
#: opened): read again after this, by its dollars held, in what the positions' turns leave of the budget; none below
PORTFOLIO_TIERS = ((1_000_000.0, DAY_MS), (100_000.0, 3 * DAY_MS))
#: A TOP TRADER: this much profit closed, the gain still open left out (a crowd up on today's move is not one)
TOP_USD = 100_000.0
#: A MARKET MAKER, only the plain ones: its positions traded this many times over a day; or this many markets at once,
#: its net under this share of its gross. No platform read publishes a rule: this one is ours
MAKER_TURNOVER, MAKER_MARKETS, MAKER_NET = 3.0, 30, 0.3
#: EVERY DEX'S MARKETS (`metaAndAssetCtxs`: open interest and mark), read again after this
CTX_MS = 30 * 60_000
PUBLISH_MS = 5 * 60_000
SAVE_MS = 5 * 60_000
#: THE CLOSED HOURS' OI WALLS AND LIQUIDATION LEVELS KEPT, so spotting can be replayed on them: 12.5 MB a day on
#: 2026-12-22, about 2.3 GB in all, on a disk of 13 GB free
KEEP_DAYS = 180
#: THE ACCOUNTS NEVER READ KEPT AS CANDIDATES, AT MOST (the largest trades kept)
CANDIDATES_KEPT = 20_000
#: A MARKET'S DOCUMENT IS CURRENT WHILE AT MOST THIS SHARE OF ITS DOLLARS IS PAST ITS TURN (`as_of`)
LATE_SHARE = 0.05
#: A READ THAT FAILED IS TRIED AGAIN AFTER THIS; A SEED'S, AT MOST SEED_TRIES TIMES
RETRY_MS, SEED_TRIES = 10 * 60_000, 3
#: A READ'S ANSWER WAITED FOR AT MOST (under the stream's own silence bound, `hl_flow.SILENT_S`)
READ_TIMEOUT_S = 8.0
#: THE MESSAGES READ AT MOST BETWEEN TWO READS (the stream's backlog after one)
DRAIN = 1_000
STATE = "state.json.gz"
STATUS = "status.json"
SEED = "seed.json"
PUBLIC = Path("public") / "oi-levels"
LATEST = "latest.json.gz"


def dex_of(coin: str) -> str:
    return coin.split(":", 1)[0] if ":" in coin else ""


def as_of(positions, now_ms: int) -> int:
    """A MARKET'S DOCUMENT DATED BY ITS OWN READS (both adversarial passes on #1808: dated by the publication, positions
    days old read « read »; by the first tier alone, the accounts under $1M did): `now_ms` while at most LATE_SHARE of
    its dollars (`|size| × entry`) are past their turn, else the instant that share was passed. `positions`:
    `(szi, entry, liq, read_ms, due_ms)` each."""
    total = sum(abs(p[0]) * p[1] for p in positions)
    late = 0.0
    for p in sorted(positions, key=lambda p: p[4]):
        if p[4] > now_ms:
            break
        late += abs(p[0]) * p[1]
        if late > LATE_SHARE * total:
            return int(p[4])
    return int(now_ms)


def every(size: float) -> "int | None":
    """How long an account of `size` dollars waits for its next read; None below the last tier (no longer followed)."""
    for floor, wait in TIERS:
        if size >= floor:
            return wait
    return None


class Budget:
    """A TOKEN BUCKET: `rate` weight a minute on average, at most `burst` ahead; `take` never waits."""

    def __init__(self, rate: float, burst: float, now_s: float):
        self.rate, self.burst = float(rate), float(burst)
        self.tokens, self.at = float(burst), now_s

    def take(self, w: float, now_s: float) -> bool:
        self.tokens = min(self.burst, self.tokens + max(0.0, now_s - self.at) * self.rate / 60.0)
        self.at = max(self.at, now_s)
        if self.tokens < w:
            return False
        self.tokens -= w
        return True

    def give_back(self, w: float) -> None:
        self.tokens = min(self.burst, self.tokens + w)


class Store:
    """THE ACCOUNTS FOLLOWED, THEIR POSITIONS AS LAST READ, AND WHOSE TURN IT IS. Deterministic: every instant given."""

    def __init__(self, coins=(), doc: "dict | None" = None):
        self.coins = set(coins)
        doc = doc or {}
        #: address → {"size": dollars held, "read_ms", "dexes": [...], "pos": {coin: [szi, entry, liq]}}
        self.accounts = dict(doc.get("accounts") or {})
        #: address → [the instant its `portfolio` was read, its week's volume, its closed profit], followed accounts only
        self.portfolios = {a: list(p) for a, p in (doc.get("portfolios") or {}).items() if a in self.accounts}
        self.portfolio_turns, self.portfolio_turns_at, self.portfolio_retry = [], None, {}
        self.seed = deque((a, list(d)) for a, d in (doc.get("seed") or ()))
        #: address → [the largest trade's dollars, its dexes]: named by the stream, never read yet
        self.candidates = {a: [float(u), list(d)] for a, (u, d) in (doc.get("candidates") or {}).items()}
        self.marks = {}
        self.turns, self.turns_at = [], None
        #: address → the instant a read that failed may be tried again; a seed's failures
        self.retry, self.tries = {}, {}

    # -- the stream: the accounts it names -----------------------------------------------------------------------------
    def message(self, msg, now_ms: int) -> None:
        if isinstance(msg, dict) and msg.get("channel") == "trades" and isinstance(msg.get("data"), list):
            for t in msg["data"]:
                self.trade(t)

    def trade(self, t) -> None:
        """ONE TRADE OF THE STREAM: its price the market's mark; an account it names that is not followed, a candidate
        when the trade is large; a followed account's new dex read at its next turn."""
        try:
            coin, px, sz = t["coin"], float(t["px"]), float(t["sz"])
            users = [u for u in t["users"] if isinstance(u, str)]
        except (KeyError, TypeError, ValueError):
            return
        if not px > 0 or not sz > 0:
            return
        self.marks[coin] = px
        usd, dex = px * sz, dex_of(coin)
        for user in users:
            rec = self.accounts.get(user)
            if rec is not None:
                if dex not in rec["dexes"]:
                    rec["dexes"].append(dex)
            elif usd >= LARGE_USD:
                got = self.candidates.setdefault(user, [0.0, [""]])
                got[0] = max(got[0], usd)
                if dex not in got[1]:
                    got[1].append(dex)
                if len(self.candidates) > CANDIDATES_KEPT:
                    del self.candidates[min(self.candidates, key=lambda a: self.candidates[a][0])]

    # -- the reads -----------------------------------------------------------------------------------------------------
    def add_seed(self, accounts) -> int:
        """Accounts to read once, in the order given (`[[address, [dexes]], ...]`): those not followed yet."""
        queued = {a for a, _d in self.seed}
        n = 0
        for a, dexes in accounts:
            if isinstance(a, str) and a not in queued and a not in self.accounts:
                self.seed.append((a, sorted(set([""] + [str(d) for d in dexes]))))
                queued.add(a)
                n += 1
        return n

    def next_read(self, now_ms: int) -> "tuple[str, list, str] | None":
        """THE NEXT ACCOUNT TO READ, its dexes and why: the seed, the stream's candidates (largest trade first), then
        the followed account most past its turn — None when no turn has come."""
        while self.seed:
            a, d = self.seed[0]
            if a in self.accounts:
                self.seed.popleft()
                continue
            return a, d, "seed"
        #: THE FIRST TIER'S TURNS BEFORE THE STREAM'S CANDIDATES (relecteur of #1808): candidates named faster than the
        #: budget reads them would otherwise hold the accounts of $1M or more past their hour. The same one is given
        #: again until it is read or fails (adversarial delta review: marked as given, a candidate took the tokens a
        #: three-dex account waited for); one that failed waits RETRY_MS (one failing for good never takes every turn)
        for a, r in self.accounts.items():
            if r["size"] >= TIERS[0][0] and now_ms - r["read_ms"] >= TIERS[0][1] and self.retry.get(a, 0) <= now_ms:
                return a, sorted(set(r["dexes"])), "turn"
        if self.candidates:
            a = max(self.candidates, key=lambda x: self.candidates[x][0])
            return a, sorted(set(self.candidates[a][1])), "new"
        if self.turns_at is None or now_ms - self.turns_at >= 60_000:
            late = []
            for a, r in self.accounts.items():
                wait = every(r["size"]) or TIERS[-1][1]
                if now_ms - r["read_ms"] >= wait:
                    late.append(((now_ms - r["read_ms"]) / wait, a))
            self.turns, self.turns_at = [a for _x, a in sorted(late)], now_ms
        while self.turns:
            #: GIVEN AGAIN UNTIL READ OR FAILED (adversarial review of #1865: dropped when the budget refused it, the turn
            #: came back a minute later and a portfolio took the weight meanwhile)
            a = self.turns[-1]
            rec = self.accounts.get(a)
            if rec is not None and self.retry.get(a, 0) <= now_ms and \
                    now_ms - rec["read_ms"] >= (every(rec["size"]) or TIERS[-1][1]):
                return a, sorted(set(rec["dexes"])), "turn"
            self.turns.pop()
        return None

    def next_portfolio(self, now_ms: int) -> "str | None":
        """THE NEXT ACCOUNT WHOSE `portfolio` IS READ: the accounts of $1M first, never read before read, None when no turn
        has come."""
        if self.portfolio_turns_at is None or now_ms - self.portfolio_turns_at >= 60_000:
            due = []
            for a, rec in self.accounts.items():
                tier = next((i for i, (f, _w) in enumerate(PORTFOLIO_TIERS) if rec["size"] >= f), None)
                if tier is None or self.portfolio_retry.get(a, 0) > now_ms:
                    continue
                read = self.portfolios.get(a, [0])[0]
                if now_ms - read >= PORTFOLIO_TIERS[tier][1]:
                    due.append((-tier, -read, rec["size"], a))
            self.portfolio_turns, self.portfolio_turns_at = [x[-1] for x in sorted(due)], now_ms
        return self.portfolio_turns[-1] if self.portfolio_turns else None

    def ported(self, address: str, answer, now_ms: int, ctx: dict) -> None:
        """A `portfolio` READ: ValueError when it is not one, nothing kept. Its profit is live: the gain still open is taken
        off at the marks of now (the stream's, else `ctx`'s), never at the positions' last read."""
        try:
            got = dict(answer)
            week, pnl = float(got["perpWeek"]["vlm"]), float((got["perpAllTime"]["pnlHistory"] or [[0, 0]])[-1][1])
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ValueError("not a portfolio") from exc
        if not math.isfinite(week) or not math.isfinite(pnl):
            raise ValueError("not a portfolio")
        rec = self.accounts.get(address)
        if rec is not None:
            still = sum(p[0] * ((self.marks.get(c) or (ctx.get(c) or (None, None))[1] or p[1]) - p[1])
                        for c, p in rec["pos"].items() if p[1] > 0)
            self.portfolios[address] = [int(now_ms), round(week), round(pnl - still)]
        self._portfolio_done(address)

    def unported(self, address: str, now_ms: int) -> None:
        self.portfolio_retry[address] = now_ms + RETRY_MS
        self._portfolio_done(address)

    def _portfolio_done(self, address: str) -> None:
        if address in self.portfolio_turns:
            self.portfolio_turns.remove(address)

    def kinds(self, address: str, marks: dict) -> tuple:
        """THE GROUPS AN ACCOUNT IS IN (`oi_levels.GROUPS`), none for a market maker; `marks` each market's. One not read
        yet is taken for no maker by its volume and for no top trader: the document's `known` says how much is read."""
        rec, port = self.accounts[address], self.portfolios.get(address)
        size = rec["size"]
        if len(rec["pos"]) >= MAKER_MARKETS:
            held = [p[0] * (marks.get(c) or p[1]) for c, p in rec["pos"].items()]
            if abs(sum(held)) < MAKER_NET * sum(map(abs, held)):
                return ()
        #: AGAINST THE MOST IT HELD THAT WEEK: a trader out of a large position is no maker
        if port and size >= PORTFOLIO_TIERS[-1][0] and port[1] / 7 >= MAKER_TURNOVER * max(size, (rec.get("peak") or [0])[0]):
            return ()
        out = ("top",) if port and port[2] >= TOP_USD and size >= PORTFOLIO_TIERS[-1][0] else ()
        return out + (("whales",) if size >= 1_000_000 else ("retail",) if size < 100_000 else ())

    def applied(self, address: str, states: dict, now_ms: int) -> None:
        """AN ACCOUNT READ (`states`: each dex's `clearinghouseState` answer): its positions replaced; below
        `LARGE_USD`, no longer followed — a trade of `LARGE_USD` on the stream brings it back."""
        pos, size = {}, 0.0
        for answer in states.values():
            rows = answer.get("assetPositions") if isinstance(answer, dict) else None
            for row in rows if isinstance(rows, list) else ():
                p = row.get("position") if isinstance(row, dict) else None
                if not isinstance(p, dict):
                    continue
                try:
                    coin, szi, entry = str(p["coin"]), float(p["szi"]), float(p["entryPx"])
                    liq = None if p.get("liquidationPx") in (None, "") else float(p["liquidationPx"])
                    value = abs(float(p.get("positionValue") or 0.0))
                except (KeyError, TypeError, ValueError):
                    continue
                if szi:
                    pos[coin] = [szi, entry, liq]
                    size += value
        self.candidates.pop(address, None)
        if self.seed and self.seed[0][0] == address:
            self.seed.popleft()
        if size < LARGE_USD:
            self.accounts.pop(address, None)
            self.portfolios.pop(address, None)
            return
        dexes = sorted(set(states) | {dex_of(c) for c in pos})
        peak = (self.accounts.get(address) or {}).get("peak")           # the most it held, and when: a week at most
        if not peak or size >= peak[0] or now_ms - peak[1] > 7 * DAY_MS:
            peak = [round(size, 2), int(now_ms)]
        self.accounts[address] = {"size": round(size, 2), "read_ms": int(now_ms), "dexes": dexes, "pos": pos,
                                  "peak": peak}

    def failed(self, address: str, now_ms: int) -> None:
        """A READ NOT ANSWERED: a followed account tried again after RETRY_MS; a seed's at the back of the seed, dropped
        from it after SEED_TRIES (the stream brings it back if it trades); a candidate's later."""
        self.retry[address] = now_ms + RETRY_MS
        if self.seed and self.seed[0][0] == address:
            self.tries[address] = self.tries.get(address, 0) + 1
            if self.tries[address] >= SEED_TRIES:
                self.seed.popleft()
                self.tries.pop(address)
            else:
                self.seed.rotate(-1)
        if address in self.candidates:
            self.candidates[address][0] *= 0.5

    # -- the documents -------------------------------------------------------------------------------------------------
    def docs(self, now_ms: int, ctx: dict) -> dict:
        """EVERY MARKET'S DOCUMENT (`oi_levels.aggregate`) — every market some account followed holds: `ctx`
        `{coin: (oi, mark)}` from the markets' read; the mark the stream's last trade, else the context's. Each dated by
        its own positions' reads (`as_of`), never by the publication; with who holds each side, by account size (`sides`)."""
        held = {}
        marks = {c: self.marks.get(c) or (ctx.get(c) or (None, None))[1] for r in self.accounts.values() for c in r["pos"]}
        for a, rec in self.accounts.items():
            kinds = self.kinds(a, marks)
            #: KNOWN: read within twice its turn; None for the accounts whose portfolio is never read
            wait = next((w for f, w in PORTFOLIO_TIERS if rec["size"] >= f), None)
            read = None if wait is None else now_ms - self.portfolios.get(a, [0])[0] <= 2 * wait
            due = rec["read_ms"] + (every(rec["size"]) or TIERS[-1][1])
            for coin, (szi, entry, liq) in rec["pos"].items():
                held.setdefault(coin, []).append((szi, entry, liq, rec["read_ms"], due, rec["size"], kinds, read))
        out = {}
        for coin, positions in sorted(held.items()):
            oi, mark = ctx.get(coin, (None, None))
            mark = self.marks.get(coin) or mark
            if mark:
                out[coin] = oi_levels.aggregate(coin, [p[:4] for p in positions], mark=mark, oi=oi,
                                                now_ms=as_of(positions, now_ms))
                out[coin]["mark_ms"] = int(now_ms)
                out[coin]["sides"] = oi_levels.sides([(p[0], p[5]) for p in positions if p[1] > 0], mark=mark)
                #: WHO THEY ARE, and the share of the dollars held by accounts of $100K or more whose `portfolio` is read
                known = [(abs(p[0]), p[7]) for p in positions if p[1] > 0 and p[7] is not None]
                total = sum(x for x, _r in known)
                out[coin]["groups"] = {**oi_levels.groups([(p[0], p[6]) for p in positions if p[1] > 0], mark=mark),
                                       "known": round(sum(x for x, r in known if r) / total, 3) if total else 1.0}
        return out

    def counts(self) -> dict:
        tiers = {f"{int(f):,}": 0 for f, _w in TIERS}
        for r in self.accounts.values():
            for f, _w in TIERS:
                if r["size"] >= f:
                    tiers[f"{int(f):,}"] += 1
                    break
        return {"accounts": len(self.accounts), "by_size": tiers, "seed_left": len(self.seed),
                "candidates": len(self.candidates), "late": len(self.turns), "portfolios": len(self.portfolios)}

    def to_doc(self) -> dict:
        return {"v": 2, "accounts": self.accounts, "seed": [list(x) for x in self.seed], "candidates": self.candidates,
                "portfolios": self.portfolios}


class Tap:
    """`hl_flow.Hours` AND THE STORE ON ONE CONNECTION: every message given to both — the collector's own code
    (`hl_flow.Collector`) unchanged."""

    def __init__(self, hours, store: Store):
        self.hours, self.store = hours, store

    def __getattr__(self, name):
        return getattr(self.hours, name)

    def message(self, msg, now_ms: int) -> None:
        self.hours.message(msg, now_ms)
        self.store.message(msg, now_ms)


def _write(path: Path, data: bytes, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_bytes(data)
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def _json(obj) -> bytes:
    return json.dumps(obj, separators=(",", ":")).encode("utf-8")


def load_state(root) -> "dict | None":
    try:
        return json.loads(gzip.decompress((Path(root) / STATE).read_bytes()))
    except (OSError, ValueError, EOFError):
        return None


def read_seed(path) -> list:
    """A SEED FILE (`scripts/oi_levels_seed.py`): `{"accounts": [[address, [dexes]], ...]}`, the largest first."""
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []
    for row in doc.get("accounts") or ():
        if isinstance(row, list) and len(row) == 2 and isinstance(row[0], str) and oi_levels.ADDRESS.fullmatch(row[0]):
            out.append([row[0].lower(), [str(d) for d in row[1] or ()]])
    return out


class Collector(hl_flow.Collector):
    """THE STREAM OF `hl_flow.Collector`, ITS MESSAGES TAPPED BY THE STORE, AND BETWEEN TWO TURNS OF THE STREAM AT MOST
    ONE READ. `post(body)` Hyperliquid's public `info`; `pacer` the machine's shared minute (`admit` never waits)."""

    def __init__(self, root, *, pacer, post, connect=None, clock=time.time, sleep=time.sleep, present=lambda: False,
                 coins=None, stopping=lambda: False):
        from openinterests.market import ws
        self.root, self.post, self.pacer, self.present, self.stopping = Path(root), post, pacer, present, stopping
        self.clock, self.sleep = clock, sleep
        self.root.mkdir(parents=True, exist_ok=True)
        os.chmod(self.root, 0o711)
        self.budget = Budget(RATE, BURST, clock())
        self.ctx, self.ctx_at, self.dexes = {}, {}, None
        self.spent = deque()
        got = self._contexts()
        if coins is None:
            coins = hl_flow.choose({"ctx": got})
        super().__init__(root, connect=connect or ws.connect, clock=clock, sleep=sleep, coins=coins)
        self.store = Store(self.coins, load_state(root))
        self.hours = Tap(self.hours, self.store)
        self.published_at = self.saved_at = self.hour_written = None
        self.reads = {"ok": 0, "failed": 0}

    # -- Hyperliquid's reads -------------------------------------------------------------------------------------------
    def _spend(self, w: int, *, wait: bool) -> bool:
        """`w` within the bucket and the machine's minute; `wait` True: waited for (the markets' read at a start)."""
        while True:
            now = self.clock()
            if self.budget.take(w, now):
                if self.pacer.admit(w):
                    self.spent.append((now, w))
                    return True
                self.budget.give_back(w)
            if not wait:
                return False
            self.sleep(1.0)

    def _contexts(self) -> dict:
        """EVERY DEX'S MARKETS AT A START, WAITED FOR (the markets the stream holds are chosen from them)."""
        #: ASKED AGAIN UNTIL ANSWERED (both reviews of #1808: raised, five starts in a minute of Hyperliquid away left the
        #: unit failed for good, its start limit reached), a minute apart; Hyperliquid's own dex's markets as well — the
        #: stream's markets are chosen from them
        while True:
            self._spend(INFO_WEIGHT, wait=True)
            try:
                got = self.post({"type": "perpDexs"})
                if not isinstance(got, list):
                    raise ValueError("not a list")
                break
            except Exception as exc:                    # noqa: BLE001
                log.warning("positions: the dexes unread (%s), asked again in a minute", type(exc).__name__)
                self._pause(60.0)
        self.dexes = [""] + sorted({str(d["name"]) for d in got if isinstance(d, dict) and d.get("name")})
        out = {}
        for d in self.dexes:
            while True:
                self._spend(INFO_WEIGHT, wait=True)
                got = self._context(d)
                if got or d:
                    break
                log.warning("positions: Hyperliquid's own markets unread, asked again in a minute")
                self._pause(60.0)
            out.update(got)
        return out

    def _pause(self, seconds: float) -> None:
        """A START-UP RETRY'S WAIT, A SECOND AT A TIME: a SIGTERM meanwhile ends the start cleanly (adversarial delta
        review: the unit stopped during it was killed at its stop timeout, failed)."""
        for _ in range(int(seconds)):
            if self.stopping():
                raise SystemExit(0)
            self.sleep(1.0)

    def _context(self, d: str) -> dict:
        """ONE DEX'S MARKETS (`metaAndAssetCtxs`), its weight spent by the caller: `{coin: [oi, mark, oracle, funding,
        dayNtlVlm]}` as the capture writes them, the open interest and mark kept (`ctx`); unread, they age."""
        self.ctx_at[d] = self.now_ms()
        out = {}
        try:
            meta, rows = self.post({"type": "metaAndAssetCtxs", **({"dex": d} if d else {})})
            if not isinstance(meta, dict) or not isinstance(meta.get("universe"), list) or not isinstance(rows, list):
                raise ValueError("not the markets' answer")
        except Exception as exc:                        # noqa: BLE001
            log.warning("positions: %s contexts unread (%s)", d or "main", type(exc).__name__)
            return out
        for u, c in zip(meta["universe"], rows):
            try:
                out[u["name"]] = [float(c["openInterest"]), float(c["markPx"]), float(c.get("oraclePx") or 0),
                                  float(c.get("funding") or 0), float(c.get("dayNtlVlm") or 0)]
            except (KeyError, TypeError, ValueError):
                continue
            self.ctx[u["name"]] = (out[u["name"]][0], out[u["name"]][1])
        return out

    def _read_one(self) -> None:
        now_ms = self.now_ms()
        if self.present():
            return                                      # a signed Testnet asset page open: the background gives way
        due = [d for d in self.dexes or () if now_ms - self.ctx_at.get(d, 0) >= CTX_MS]
        if due:
            if self._spend(INFO_WEIGHT, wait=False):
                self._context(due[0])
            return
        self.budget.rate = SEED_RATE if self.store.seed else RATE
        got = self.store.next_read(now_ms)
        if got is None:
            self._read_portfolio(now_ms)
            return
        address, dexes, _why = got
        if not self._spend(STATE_WEIGHT * len(dexes), wait=False):
            return
        states = {}
        try:
            for d in dexes:
                states[d] = self.post({"type": "clearinghouseState", "user": address, **({"dex": d} if d else {})})
                #: AN ANSWER NOT UNDERSTOOD IS NO READ (adversarial review): never « flat » for an error object
                if not isinstance(states[d], dict) or not isinstance(states[d].get("assetPositions"), list):
                    raise ValueError("not an account's state")
        except Exception as exc:                      # noqa: BLE001 — unanswered: the account tried again later
            log.warning("positions: a read failed (%s)", type(exc).__name__)
            self.store.failed(address, self.now_ms())
            self.reads["failed"] += 1
            return
        self.store.applied(address, states, self.now_ms())
        self.reads["ok"] += 1

    def _read_portfolio(self, now_ms: int) -> None:
        """One account's volume and profit, only when no position's turn has come."""
        address = self.store.next_portfolio(now_ms)
        if address is None or not self._spend(INFO_WEIGHT, wait=False):
            return
        try:
            self.store.ported(address, self.post({"type": "portfolio", "user": address}), self.now_ms(),
                              self.ctx)
        except Exception as exc:                      # noqa: BLE001 — unanswered: tried again later
            log.warning("positions: a portfolio failed (%s)", type(exc).__name__)
            self.store.unported(address, self.now_ms())
            self.reads["failed"] += 1

    # -- the loop ------------------------------------------------------------------------------------------------------
    def step(self) -> None:
        super().step()
        #: THE STREAM DRAINED BEFORE ANY READ: a read holds the loop a few tenths of a second, its trades buffered meanwhile
        for _ in range(DRAIN):
            if self.conn is None or not self.conn._ready(0):
                break
            super().step()
        self._read_one()
        now = self.now_ms()
        if self.published_at is None or now // PUBLISH_MS > self.published_at // PUBLISH_MS:
            self.publish(now)
        if self.saved_at is None or now - self.saved_at >= SAVE_MS:
            self.save(now)

    def run(self, *, stop=lambda: False) -> None:
        try:
            super().run(stop=stop)
        finally:
            self.save(self.now_ms())

    def take_seed(self) -> None:
        path = self.root / SEED
        if not path.exists():
            return
        try:
            n = self.store.add_seed(read_seed(path))
            os.replace(path, path.with_name(SEED + ".taken"))
            log.info("positions: %s accounts seeded", n)
        except (OSError, ValueError) as exc:
            log.warning("positions: the seed file unread (%s)", exc)

    def save(self, now_ms: int) -> None:
        self.take_seed()
        _write(self.root / STATE, gzip.compress(_json(self.store.to_doc()), 5), 0o600)
        _write(self.root / STATUS, _json(self.report(now_ms)), 0o600)
        self.saved_at = now_ms

    def report(self, now_ms: int) -> dict:
        """The store's counts and the reads (`status.json`); the stream's own status stays `hl_flow`'s."""
        while self.spent and self.spent[0][0] <= now_ms / 1000 - 3600:
            self.spent.popleft()
        return {"at": now_ms, "pid": os.getpid(), **self.store.counts(), "reads": dict(self.reads),
                "weight_last_hour": sum(w for _t, w in self.spent), "rate": self.budget.rate,
                "connected": self.conn is not None}

    def publish(self, now_ms: int) -> None:
        """EVERY MARKET'S DOCUMENT, THE SUMMARY AND THE ONE FILE MAINNET PULLS; at the first publication of an hour,
        the hour closed appended to its day's file, the days past KEEP_DAYS removed."""
        docs = self.store.docs(now_ms, self.ctx)
        status = self.report(now_ms)
        #: THE BUNDLE'S OWN DATE: its oldest document's (each line carries its own, `oi_levels.state` reads it), 0 when
        #: none is published
        as_of = min((d["as_of_ms"] for d in docs.values()), default=0)
        summary = oi_levels.public({"as_of_ms": as_of, "published_ms": now_ms, "collector": {k: status[k] for k in (
            "accounts", "by_size", "seed_left", "late", "weight_last_hour")},
            "markets": [oi_levels.summary_line(d) for d in docs.values()]})
        out = self.root / PUBLIC
        for coin, doc in docs.items():
            _write(out / f"{oi_levels.safe(coin)}.json", _json(oi_levels.public(doc)), 0o644)
        _write(out / "summary.json", _json(summary), 0o644)
        _write(out / LATEST, gzip.compress(_json(oi_levels.public({**summary, "docs": docs})), 6), 0o644)
        hour = now_ms // H * H
        if self.hour_written is not None and hour > self.hour_written:
            path = out / "hours" / (time.strftime("%Y-%m-%d", time.gmtime((hour - H) / 1000)) + ".jsonl.gz")
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "ab") as f:                 # one gzip member a line: the file reads as one stream
                f.write(gzip.compress(_json(oi_levels.public({"t_ms": hour - H, "docs": docs})) + b"\n", 6))
            os.chmod(path, 0o644)
            oldest = time.strftime("%Y-%m-%d", time.gmtime((now_ms - KEEP_DAYS * DAY_MS) / 1000))
            for p in path.parent.glob("*.jsonl.gz"):
                if p.name[:10] < oldest:
                    p.unlink()
        self.hour_written = hour
        self.published_at = now_ms
