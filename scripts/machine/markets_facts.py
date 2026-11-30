#!/usr/bin/env python3
"""MARKETS' HOURLY FACTS PASS (manual trade process, lot 3): every market of the latest capture, its Context metrics
valued by the Builder's functions (`strategies.markets_facts`), written to `markets-facts.json` under the Momentum data
folder. Public reads only, no key, no message. Paced by the shared pacer under a lower ceiling than the engine's, so that
the engine always finds its room (A5).

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout python3 scripts/machine/markets_facts.py

ITS FRESHNESS, READ ONLY (framing 67, compromise 1: the background's one ceiling slows the pass): what the last pass
wrote, the markets the latest capture lists, the background's ceiling and minute, the pass's reads in the last hour —
one line a sample, every `--every` seconds `--times` times, then whether the lag is stable or growing across the passes
seen (`markets_facts.lag_trend`). Nothing written, nothing read at Hyperliquid:

    OI_NETWORK=testnet OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout \\
        python3 scripts/machine/markets_facts.py --freshness [--every 300 --times 24]
"""
from __future__ import annotations

import logging
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

#: ITS CEILING IN THE SHARED MINUTE (A5): it reads only while the whole VPS spent less than this in the last minute
CEILING = 600
#: IT STARTS NO MARKET AFTER THIS (review of 2026-11-02): it ends before its unit's limit (TimeoutStartSec=3540) and
#: before the next pass at :20; the next pass starts with what this one did not reach. What the unit allows less
#: CLOSING_S (the coordinator, 2026-11-24: the pass, about 7 600 a pass since its longer tails are composed, stopped at
#: 54 minutes short of its markets)
#: CLOSING_S — MEASURED ON THE VPS (journal of 2026-11-24, every pass of the day): the unit starts at :20:00, its first
#: line about 3 s later; the verdict 0 to 14 s past the deadline (the market started before it, the trade ideas' and
#: the table's writes), the unit done within the second: those 17 s and a minute, and at worst a last market renewed
#: behind a capture (four whole reads, 124, at 200 a minute: 37 s, behind a capture's 66 s) — 120 s
CLOSING_S = 120
DEADLINE_S = 3540 - CLOSING_S
#: EVERY OUTBOUND READ ENDS BY LAST_S, WHATEVER THE CEILING (Codex's reviews of 8cf3dd91 and 1994b139: a signed asset
#: page open on Testnet lowers the background to 61 a minute, a capture then lasting 240 to 295 s; a renewed market
#: admitted at the last minute reads four times up to 20 s): a read starts only if its longest (READ_S: Hyperliquid's
#: 20 s timeout; Binance's 10) ends by LAST_S, a wait only if a read still fits after it — else `Interrupted`: the market
#: being valued keeps what was published, the pass publishes and writes (17 s measured) before the unit's limit
READ_S = 20
LAST_S = 3540 - 30
#: THE OTHER SOURCES' REQUESTS (`data.http.get_json`'s timeout): each of them guarded (Codex's review of 98f7557b: a
#: reader makes up to five, and goes on past their failures)
SOURCE_READ_S = 25


def guard(t0: float, *, clock=time.monotonic):
    """`due(seconds)`: raises `Interrupted` when `seconds` more from now would end past LAST_S (the pass started at
    `t0`)."""
    from openinterests.market import markets_facts as mf

    def due(seconds: float = READ_S) -> None:
        if clock() - t0 + seconds > LAST_S:
            raise mf.Interrupted("past the pass's last read")
    return due


def guarded(fn, due):
    """`fn`, an outbound read, started only when it ends by LAST_S (`guard`)."""
    def call(*a, **k):
        due()
        return fn(*a, **k)
    return call


def sources(due) -> dict:
    """THE OTHER SOURCES' READERS (`markets_sources.READERS`), each of their requests guarded with its own timeout —
    their `getter`, `data.http.get_json` started only when it ends by LAST_S."""
    from openinterests.data import http
    from openinterests.market import markets_sources as ms
    get = guarded(lambda *a, **k: http.get_json(*a, **k), lambda: due(SOURCE_READ_S))
    return {name: (lambda reader: lambda coin, t, want: reader(coin, t, want, getter=get))(r)
            for name, r in ms.READERS.items()}


def _capture_read(**k):
    from openinterests.market import capture
    return capture.read(**k)


def post_json(body):
    from openinterests.market.hl_info import post_json as post
    return post(body)


def read_sizes(*, pacer, due) -> dict:
    """THE TRADE IDEAS' SIZE DECIMALS (`capture.read(sizes=True)`, several requests), each request guarded (Codex's
    review of 81a0d148: admitted at once by the pacer, slow answers could carry it past the unit's limit)."""
    return _capture_read(post=guarded(lambda body: post_json(body), due), sizes=True, pacer=pacer).get("sizes") or {}


def bounded(t0: float, *, sleep=time.sleep, clock=time.monotonic):
    """The pacer's `sleep` for the pass started at `t0`: waits only if a read still fits after it (`guard`)."""
    due = guard(t0, clock=clock)

    def wait(seconds: float) -> None:
        due(seconds + READ_S)
        sleep(seconds)
    return wait


def _columns(root) -> dict:
    """MARKETS' COLUMNS THIS PASS ASKS FOR: the account named's when one is, else the product's default — no personal
    file asked by a process of nobody (Mainnet's first day, 2026-11-25: asked, refused, logged at ERROR once a pass)."""
    from openinterests.account import files as account_files
    from openinterests.app import columns
    return columns.load(root) if account_files.named() is not None else columns.default()


def main(argv=None) -> int:
    from openinterests.market import candles as cd
    from openinterests.market import capture
    from openinterests.market import daily_cache, markets_facts as mf
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    root = Path(os.environ.get("OI_MOMENTUM_DIR", "/var/lib/openinterests/momentum-breakout"))
    args = sys.argv[1:] if argv is None else argv
    if args[:1] == ["--freshness"]:
        import argparse
        a = argparse.ArgumentParser()
        a.add_argument("--freshness", action="store_true")
        a.add_argument("--every", type=float, default=0)
        a.add_argument("--times", type=int, default=1)
        got = a.parse_args(args)
        return freshness(root, every=got.every, times=got.times)
    from openinterests.account import files as account_files
    #: ITS SOURCES ARE THE CONFIGURED ACCOUNT'S COLUMNS (plan A2, lot L2), until one fixed set (A3)
    with account_files.acting(root):
        return _pass(root, cd, capture, mf, daily_cache)


#: ONE LINE A PASS (lot A0, framing `openinterests-reviews/77-trade-like-a-machine/v2/build/D1/KPI.md`, « Data freshness »
#: and « Systems — exécutions »): its history, beside `markets-facts.json` which keeps the last pass only
PASSES = "passes.jsonl"


def record_pass(root, seen: dict, *, end_ms: int) -> None:
    """The pass's line in `<root>/passes.jsonl` — `{start, end, valued, universe, complete, late, born, ended, weight,
    exit}`; `exit` null when the pass raised. Appended as the usage events are (O_APPEND, fsync); never raises: a line
    lost is said, the pass's own exit unchanged."""
    try:
        from openinterests.account.usage import append
        doc, judge, pacer = seen.get("doc") or {}, seen.get("judge"), seen.get("pacer")
        append(Path(root) / PASSES, [{
            "start": seen["start"], "end": end_ms, "valued": len(seen.get("valued") or ()),
            "universe": doc.get("universe"), "complete": bool(doc.get("complete")), "late": len(doc.get("late") or ()),
            "born": len(judge.born) if judge is not None else None,
            "ended": len(judge.ended) if judge is not None else None,
            "weight": getattr(pacer, "total", None), "exit": seen.get("exit")}])
    except Exception as exc:                            # noqa: BLE001 — the pass is what it was
        logging.warning("pass not recorded in %s: %s", PASSES, type(exc).__name__)


def _pass(root, cd, capture, mf, daily_cache) -> int:
    seen = {"start": int(time.time() * 1000)}
    try:
        seen["exit"] = _judged(root, cd, capture, mf, daily_cache, seen)
        return seen["exit"]
    finally:
        record_pass(root, seen, end_ms=int(time.time() * 1000))


def _judged(root, cd, capture, mf, daily_cache, seen: dict) -> int:
    now_ms = seen["start"]
    latest = capture.latest(root, now_ms=now_ms)
    if not latest:
        logging.error("no capture: nothing to read")
        return 1
    #: AND ITS OWN SHARE OF THE MINUTE (`candles.PASS_SHARE`, the read budget's): the entries keep theirs while it reads
    t0, valued = time.monotonic(), []
    pacer = cd.pacer_for(root, "markets-facts", budget_per_min=CEILING, share=cd.PASS_SHARE, sleep=bounded(t0))
    seen.update(valued=valued, pacer=pacer)
    stop = lambda: time.monotonic() - t0 > DEADLINE_S                                         # noqa: E731
    #: THE ENGINE FIRST (review of 2026-11-02): no read while it has read in the last minute, its pass or a scan
    #: THE 1H TAILS IN SHADOW (framing 68, step A, first slice): each 1h read compared with the WebSocket collector's
    #: tails when it runs, REST answering as before (`candle_tails`; its switch off)
    from openinterests.market import candle_tails
    due = guard(t0)
    rest = guarded(lambda coin, iv, start, now, **_k: cd.read(coin, iv, start, now, pacer=pacer), due)
    #: THE 4H, 12H AND DAILY TAILS COMPOSED FROM THE 1H READ BY REST (framing 68, step α), REST read by read their
    #: fallback — its reads still yield to the engine and are still shadowed
    read = mf.composing(root, mf.yielding(candle_tails.shadowed(root, rest),
                                          busy=lambda: mf.engine_reading(root, now_s=time.time()), sleep=time.sleep,
                                          stop=stop))
    from openinterests.app import columns
    rows = _rows(root)
    judge = _ideas(root, now_ms=now_ms, pacer=pacer, rows=rows, due=due)
    seen["judge"] = judge
    #: THE BUILDER CHECK'S TABLE (2026-11-18), whether a strategy is active or not: the Check filters it
    table = _table(root, sorted(latest["ctx"]), rows=rows)

    def on_valued(coin, r, got, t):
        if table is not None:
            table(coin, r, got, t)
        if judge is not None:
            judge(coin, r, got, t)
    #: THE OTHER SOURCES MARKETS' COLUMNS ASK (§0quinquies.12), read for those metrics only
    #: EACH MARKET AT ITS OWN INSTANT, on the candles closed then
    try:
        doc = mf.run(root, sorted(latest["ctx"]), now_ms=now_ms, read=read, daily_read=daily_cache.reader(root, read),
                     sources=mf.asked(_columns(root)), stop=stop, progress=valued.append,
                     clock=lambda: int(time.time() * 1000),
                     #: THE NIGHT'S MEASURE (Portfolio mandate revision 3, §1.6): when every market held the day just
                     #: closed
                     on_daily=lambda n: n and logging.info("daily close first: %d markets read", n),
                     on_valued=on_valued,
                     #: EVERY OUTBOUND READ BY LAST_S: Binance's spot and USDⓈ-M, the other sources too
                     spot_rows=guarded(lambda *a, **k: mf.binance.spot_rows(*a, **k), due),
                     perps_rows=guarded(lambda *a, **k: mf.usdm_rows(*a, **k), due),
                     readers=sources(due))
    finally:
        #: THE BOOK WRITTEN AT THE PASS'S END, whatever ended it: the closes judged since its last write (`ideas.PENDING`)
        if judge is not None:
            judge.flush()
        if table is not None:
            table.flush()
    if judge is not None:
        logging.info("trade ideas: %d born, %d ended", len(judge.born), len(judge.ended))
        if judge.late:
            #: A CLOSE NOT JUDGED IN ITS PASS IS LOST (plan A6, lot 7): said, by strategy, with the markets it missed
            logging.warning("trade ideas: closes not judged, past their pass: %s",
                            ", ".join(f"{s} {n}" for s, n in sorted(judge.late.items())))
    seen["doc"] = doc
    code, line = mf.verdict(doc, valued=len(valued), seconds=time.monotonic() - t0)
    (logging.error if code else logging.info)("%s; weight %s", line, pacer.total)
    return code


def _rows(root):
    """Each market's row of Markets' facts, built once for the Check's table and the trade ideas' judge."""
    from openinterests.ideas import trade_ideas as ideas
    from openinterests.market import capture
    from openinterests.app import columns
    return ideas.Rows(latest=lambda t: capture.latest(root, now_ms=t),
                      bases_at=lambda t: {w: capture.ctx_at(root, t - ms) for w, ms in columns.WINDOW_MS.items()})


def _table(root, coins, *, rows):
    """THE BUILDER CHECK'S TABLE (`ideas.Table`), written as the markets are valued and at the pass's end, or None when
    it cannot start. A failure here is logged and never stops the facts pass nor the trade ideas."""
    from openinterests.ideas import trade_ideas as ideas
    try:
        t = ideas.Table(root, coins, rows=rows)
    except Exception:                                   # noqa: BLE001 — the facts pass goes on without the table
        logging.exception("check table: not kept this pass")
        return None

    def hook(coin, r, got, at):
        try:
            t(coin, r, got, at)
        except Exception:                               # noqa: BLE001 — one market's failure never stops the pass
            logging.exception("check table: %s not kept", coin)

    def flush():
        try:
            t.write()
        except Exception:                               # noqa: BLE001 — the former table stays, whole
            logging.exception("check table: not written at the pass's end")
    hook.flush = flush
    return hook


def _ideas(root, *, now_ms: int, pacer, rows=None, due=lambda *a: None):
    """THE TRADE IDEAS' JUDGE (Trade Ideas mandate §4.3), or None when no simple strategy is active: the starting
    strategies installed and switched on once; each market valued then judged by every active simple strategy. A
    failure here is logged and never stops the facts pass."""
    import datetime as dt
    from openinterests.ideas import trade_ideas as ideas
    try:
        now_iso = dt.datetime.fromtimestamp(now_ms / 1000, dt.timezone.utc).isoformat(timespec="milliseconds")
        ideas.install(root, now_iso=now_iso.replace("+00:00", "Z"))
        from openinterests.ideas.strategies import store
        held = set(store.observed(root))                # before its strategies: a Delete meanwhile never escapes
        docs = ideas.active(root)
    except Exception:                                   # noqa: BLE001 — the facts pass goes on without ideas
        logging.exception("trade ideas: not judged this pass")
        return None
    try:
        ideas.begin_ledger(root)                        # once, on an installation without it (Delete's history)
    except Exception:                                   # noqa: BLE001 — not begun: Delete reads it unknown, judged anyway
        logging.exception("trade ideas: the ledger of strategies that produced ideas not begun")
    if not docs:
        try:
            ideas.recover(root)                         # what a pass stopped early had judged, written to the book
        except Exception:                               # noqa: BLE001
            logging.exception("trade ideas: the records pending not read")
        return None
    seen = {}

    def sizes():
        #: THE MARKETS' SIZE DECIMALS, read once a pass and only when a plan needs them (the price grid)
        if "sizes" not in seen:
            try:
                seen["sizes"] = read_sizes(pacer=pacer, due=due)
            except Exception:                           # noqa: BLE001 — unread: no plan, never a guessed grid
                logging.exception("trade ideas: size decimals not read")
                seen["sizes"] = {}
        return seen["sizes"]

    try:
        j = ideas.Judge(root, docs, sizes=sizes, now_ms=now_ms, rows=rows or _rows(root), held=held)
    except Exception:                                   # noqa: BLE001 — the records pending not read: kept, no judge
        logging.exception("trade ideas: not judged this pass")
        return None

    def hook(coin, r, got, t):
        try:
            j(coin, r, got, t)
        except Exception:                               # noqa: BLE001 — one market's failure never stops the pass
            logging.exception("trade ideas: %s not judged", coin)

    def flush():
        try:
            j.flush()
        except Exception:                               # noqa: BLE001 — kept pending, written by the next pass
            logging.exception("trade ideas: the book not written at the pass's end")
    hook.born, hook.ended, hook.late, hook.flush = j.born, j.ended, j.late, flush
    return hook


def _age(s) -> str:
    if s is None:
        return "—"
    return f"{s} s" if s < 120 else f"{s // 60} min" if s < 7200 else f"{s // 3600} h {s % 3600 // 60:02d} min"


def _background(folder: Path, now: float) -> "tuple[int | None, int]":
    """`(the background's units in the last minute — None unread —, the markets pass's in the last hour)`: from the
    shared minute (`window.json`) and the day's ledgers, read only."""
    import json
    from openinterests.market import candles as cd
    try:
        spends = json.loads((folder / "window.json").read_text())
        minute = sum(s[1] for s in spends if s[0] > now - 60 and s[2] in cd.BACKGROUND)
    except (OSError, ValueError, TypeError, IndexError):
        minute = None
    hour = 0
    for day in sorted({time.strftime("%Y-%m-%d", time.gmtime(now - 3600)), time.strftime("%Y-%m-%d", time.gmtime(now))}):
        try:
            lines = (folder / f"reads-{day}.jsonl").read_text().splitlines()
        except OSError:
            continue
        for line in lines:
            try:
                x = json.loads(line)
            except ValueError:
                continue
            if x.get("who") == "markets-facts" and x.get("t", 0) > now - 3600:
                hour += x.get("w", 0)
    return minute, hour


def freshness(root, *, every: float = 0, times: int = 1, clock=time.time, sleep=time.sleep, say=print) -> int:
    """MARKETS' FRESHNESS, READ ONLY (`markets_facts.freshness`): a line a sample — the pass, the coverage (markets with
    data / listed by the latest capture), the age of the newest and the oldest market's data, the background's minute
    against its ceiling (a signed asset page open or not), the pass's reads in the last hour —, then the lag's trend
    across the passes seen (`markets_facts.lag_trend`)."""
    from openinterests.market import candles as cd
    from openinterests.market import capture
    from openinterests.market import markets_facts as mf
    samples, folder = [], Path(root) / "reads"
    for i in range(max(1, times)):
        if i:
            sleep(every)
        now = clock()
        now_ms = int(now * 1000)
        latest = capture.latest(root, now_ms=now_ms)
        f = mf.freshness(mf.load(root), now_ms=now_ms, listed=sorted(latest["ctx"]) if latest else None)
        samples.append(f)
        minute, hour = _background(folder, now)
        started = time.strftime("%H:%M", time.gmtime(f["pass_ms"] / 1000)) if f["pass_ms"] else "—"
        share = "" if f["coverage"] is None else " ({:.0f}%)".format(f["coverage"] * 100)
        say(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(now))} pass {started} "
            f"{'complete' if f['complete'] else 'incomplete'} · markets {f['with_data']}/{f['listed']} with data"
            f"{share} · fresh {f['fresh']} · "
            f"newest {_age(f['newest_s'])} · oldest {_age(f['oldest_s'])} · pending {f['pending']} · late {f['late']} · "
            f"background {'—' if minute is None else minute}/{cd.background_share(folder, now)} a minute "
            f"({'signed asset page open' if cd.present(folder, now) else 'no signed asset page'}) · "
            f"pass read {hour} in the last hour")
    say(f"lag across passes: {mf.lag_trend(samples)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
