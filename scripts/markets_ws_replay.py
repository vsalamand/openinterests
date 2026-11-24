#!/usr/bin/env python3
"""THE COMPOSITION REPLAYED ON HISTORY (framing 68, the revised switching criterion, point 1): for every market of
the universe Markets shows, Hyperliquid's 1h candles of the last `--days` whole UTC days, held as the collector would
hold them — a candle an hour, `none` an hour without one —, composed into 4h, 12h and Daily candles by the serving
path's own functions (`candle_tails.servable`, `composed`, `verdict`) and compared field by field with Hyperliquid's own
4h, 12h and Daily candles. What the stream itself does at a close (a candle delivered closed, a correction after it) is
not replayed here: that is the live criterion's.

Run from the Mac — its own address, never the VPS's read budget —, paced under `--per-min` weight a minute:

    PYTHONPATH=src nice -n 19 python3 scripts/markets_ws_replay.py --days 7 --out <file.json>

It prints, per interval, the candles compared and their verdicts, and every difference; `--out` keeps them all. Exit 0
when no candle served would differ from REST (`candle_tails.agree`) and every market was read, 1 otherwise."""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.market import candle_tails as ct  # noqa: E402
from openinterests.market import candles as cd  # noqa: E402
from openinterests.market.hl_info import Unavailable, post_json  # noqa: E402

H, DAY = 3_600_000, 86_400_000
COMPOSED = ("4h", "12h", "1d")


def hold(held: ct.Held, coin: str, hours: list, start: int, end: int) -> int:
    """The collector's lines for `[start, end)` from REST's 1h candles: an hour without one is quiet (`none`), as the
    collector writes it for a market subscribed the whole hour; the quiet hours counted."""
    have, quiet = {r["t"]: r for r in hours}, 0
    for t in range(start, end, H):
        r = have.get(t)
        if r is None:
            held.lines[(coin, t)] = ("none",)
            quiet += 1
        else:
            #: closed by the next hour, its last update at its close: the stream's own proof is the live criterion's
            held.lines[(coin, t)] = ("c", t + H - 1, *(str(r[f]) for f in ct.FIELDS), "next", t + H - 1, "replay", 1)
    return quiet


def compare(held: ct.Held, coin: str, interval: str, rest: list, start: int, end: int, out: dict) -> None:
    """Each candle of `interval` in `[start, end)`: served (`servable`, the serving path) and compared with REST's, or
    refused by the gate — then its composition still compared, for the record, never served. o, h, l, c as written;
    the volume's gap apart (`candle_tails.gap`)."""
    step = cd.INTERVAL_MS[interval]
    theirs = {r["t"]: r for r in rest}
    for t in range(start, end, step):
        served = ct.servable(held, coin, interval, t, t + step, live=("replay", {coin: 1}))
        candle, state, _corrected = ct.composed(held, coin, interval, t)
        if served is not None:
            v, fields, gap = ct.verdict(served[0], "c", theirs.get(t))
            #: THE SERVICE'S OWN ACCEPTANCE (`agree`: o, h, l, c to the digit, the volume within `VOLUME_GAP`), never
            #: o, h, l, c alone (Codex's review of 865af75d)
            if t in theirs and v == "equal" and not ct.agree(served, [theirs[t]]):
                v, fields = "differs", ["v"]
            key = f"served {v}"
        else:
            #: THE GATE SENT IT TO REST: never a composed guess (its state never « c » here)
            assert state != "c", (coin, interval, t, state)
            v, fields, gap = ct.verdict(candle, "c" if state == "quiet" else state, theirs.get(t))
            key = f"to REST ({state}) {v}"
        out["counts"][interval][key] += 1
        if gap is not None:
            #: THE VOLUME APART: its gap to REST's, never folded into « equal »
            vol = out["volume"][interval]
            vol["compared"] += 1
            vol["differs"] += 1 if gap else 0
            vol["max_gap"] = str(max(ct.Decimal(vol["max_gap"]), gap))
        if v != "equal" and not (v == "both_absent" or (served is None and state == "none" and v == "ws_absent")):
            out["differences"].append({"coin": coin, "iv": interval, "t": t, "served": served is not None,
                                       "state": state, "verdict": v, "fields": fields,
                                       "composed": None if candle is None else {k: str(x) for k, x in candle.items()},
                                       "rest": None if t not in theirs else {k: str(x) for k, x in theirs[t].items()}})


def through_pass(coin: str, root: Path, rest, start: int, end: int, out: dict) -> None:
    """THE PASS'S OWN PATH (framing 68, step α: `markets_facts.composing`): the market's 1h series kept by REST in a
    scratch root as the pass keeps it, then each closed 4h, 12h and Daily candle of `[start, end)` asked of the wrapped
    read alone — composed from the hours kept, or read by REST when it refuses — and compared with REST's own candle:
    o, h, l, c as written, the volume's gap apart."""
    from openinterests.market import markets_facts as mf
    mf.kept(root, coin, "1h", now_ms=end, read=rest, renew=False)
    calls = []

    def refused(c, iv, s0, n, **k):
        calls.append((iv, s0))
        return rest(c, iv, s0, n, **k)
    read = mf.composing(root, refused)
    for iv in COMPOSED:
        step = cd.INTERVAL_MS[iv]
        theirs = {r["t"]: r for r in rest(coin, iv, start, end)}
        for t in range(start, end, step):
            before = len(calls)
            got = read(coin, iv, t, t + step + 1)
            if len(calls) > before:
                out["counts"][iv]["read by REST (refused)"] += 1
                continue
            mine = got[0] if got else None
            v, fields, gap = ct.verdict(mine, "c", theirs.get(t)) if mine else ("rest_absent", [], None)
            out["counts"][iv][f"composed {v}"] += 1
            if gap is not None:
                vol = out["volume"][iv]
                vol["compared"] += 1
                vol["differs"] += 1 if gap else 0
                vol["max_gap"] = str(max(ct.Decimal(vol["max_gap"]), gap))
            if v != "equal" or (gap or 0) > ct.VOLUME_GAP:
                out["differences"].append({"coin": coin, "iv": iv, "t": t, "served": True, "verdict": v,
                                           "fields": fields, "gap": None if gap is None else str(gap)})


def failed(out: dict) -> bool:
    """The replay fails on a candle served different from REST's (the service's acceptance) or on a market unread."""
    return any(d["served"] for d in out["differences"]) or bool(out["unread"])


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--days", type=int, default=7)
    p.add_argument("--per-min", type=int, default=300)
    p.add_argument("--out", type=Path)
    p.add_argument("--limit", type=int, default=0, help="the first markets only (a trial)")
    p.add_argument("--coins", default="", help="these markets only, comma-separated (a replay's differences again)")
    p.add_argument("--through-pass", action="store_true",
                   help="through the pass's own wrapped read (`markets_facts.composing`), the 1h kept by REST")
    p.add_argument("--every", type=int, default=1, help="one market in so many of the universe (a sample)")
    args = p.parse_args(argv)
    from openinterests.market import candle_feed, capture
    pacer = cd.Pacer(args.per_min)
    coins = candle_feed.universe_of(capture.read(post=post_json, pacer=pacer))
    if args.coins:
        coins = [c for c in coins if c in set(args.coins.split(","))]
    if args.every > 1:
        coins = coins[::args.every]
    if args.limit:
        coins = coins[:args.limit]
    end = int(time.time() * 1000) // DAY * DAY
    start = end - args.days * DAY
    out = {"window": [start, end], "markets": len(coins), "counts": {iv: Counter() for iv in COMPOSED},
           "volume": {iv: {"compared": 0, "differs": 0, "max_gap": "0"} for iv in COMPOSED},
           "quiet_hours": 0, "unread": [], "differences": []}
    t0 = time.time()
    for n, coin in enumerate(coins, 1):
        held = ct.Held(Path("/nonexistent"))

        def read(interval):
            for attempt in range(3):
                try:
                    return cd.read(coin, interval, start, end, post=post_json, pacer=pacer)
                except Unavailable:
                    time.sleep(10 * (attempt + 1))
            raise Unavailable(f"{coin} {interval}")
        try:
            if args.through_pass:
                import tempfile

                def rest(c, iv, s0, n, **_k):
                    for attempt in range(3):
                        try:
                            return cd.read(c, iv, s0, n, post=post_json, pacer=pacer)
                        except Unavailable:
                            time.sleep(10 * (attempt + 1))
                    raise Unavailable(f"{c} {iv}")
                with tempfile.TemporaryDirectory() as scratch:
                    through_pass(coin, Path(scratch), rest, start, end, out)
            else:
                out["quiet_hours"] += hold(held, coin, read("1h"), start, end)
                for iv in COMPOSED:
                    compare(held, coin, iv, read(iv), start, end, out)
        except Unavailable as exc:
            out["unread"].append(str(exc))
        if n % 25 == 0:
            print(f"{n}/{len(coins)} markets, {time.time() - t0:.0f} s, weight {pacer.total}", flush=True)
    out["weight"] = pacer.total
    out["counts"] = {iv: dict(c) for iv, c in out["counts"].items()}
    wrong = [d for d in out["differences"] if d["served"]]
    print(json.dumps({k: v for k, v in out.items() if k != "differences"}, indent=1))
    print(f"differences: {len(out['differences'])} (of them served: {len(wrong)})")
    for d in out["differences"][:40]:
        print(" ", json.dumps(d))
    if args.out:
        args.out.write_text(json.dumps(out, indent=1))
    return 1 if failed(out) else 0


if __name__ == "__main__":
    sys.exit(main())
