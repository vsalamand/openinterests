"""A PRICE SERIES BROKEN BY A SPLIT, ONE RULE FOR EVERY READER — Markets' facts and Data (`markets_facts.unbroken`,
`interpretation`) and the Break / Bounce engine's pass (`ideas/hypotheses_pass.candles_at`; Vincent, 2026-12-01, « ok »
to the same cut in the engine's context: openinterests-reviews 81, DECISIONS-2026-11-30.md). Moved here from
`markets_facts` (#1617), which re-exports it, so that the engine reads it without loading Markets' pass and its modules.

Hyperliquid's candles are never adjusted for a split (framing 84, fourth review W2; read on the candles 2026-12-01) —
xyz:SNDK opened at 92.583 on 2026-11-20 after a close of 753.69 (a split by 8), io:SNDK went from 756.9 to 92.98 inside
its 21:00 hour of 2026-11-19, xyz:KIOXIA from 357 to 114 inside its Daily candle of 2026-09-28. A CHANGE OF SCALE, NOT
A MOVE: a candle opening 1.5 times away from the previous close (`GAP`, framing 84: a market trading round the clock
opens where it closed), or, on a deployer's market (HIP-3, where shares split), closing 2 times away from it (`JUMP`;
measured on 359 markets' Daily candles, no deployer's market moved that much in 300 days — xyz:KORU −39 %, io:GPRO
+64 % stay read —, while crypto markets do: WLFI −53 % on 2026-11-28 is a move).

THE LIMIT, SAID: each threshold is the ratio of a common split (3-for-2 at a gap, 2-for-1 inside a candle), so such a
split is a break only when the price did not move against it in the same candle, and a 3-for-2 inside a candle never
is; a lower `JUMP` would cut real moves (para:ANSEM fell 1.79 times in its hour of 2026-11-24 08:00). The splits
measured (by 8 and 3.1) are far beyond. Never adjusted by a factor guessed (8.14 is not 8), never two scales in one
average: the series is read from the candle after its last break, as a market listed then — each value as long as its
own history is read since. A CHANGE BETWEEN TWO CAPTURES, which holds no candle, is judged by `crosses`.
Pure: no network, no file."""
from __future__ import annotations

from decimal import Decimal as D

GAP, JUMP = D("1.5"), D("2")
#: BETWEEN TWO CAPTURES (`crosses`), under the smallest common split (3-for-2) by what the price may drift against it until
#: the pass reads its candle: 1.25 leaves 20 %. On the real capture of 2026-11-30, no true figure of 178 deployers'
#: markets is that far from its closed candles (1.13 at most, xyz:SHAZ on 1h); without a fresh pass, three 7d ones are
UNSEEN = D("1.25")


def _away(x: D, ref: D, k: D) -> bool:
    return ref > 0 and (x >= ref * k or x * k <= ref)


def broken(coin: str, cs) -> "int | None":
    """The index of the last candle of `cs` (oldest first) that changes the price's scale (`GAP`, `JUMP`); None when
    the series is whole."""
    shares = ":" in coin
    for i in range(len(cs) - 1, 0, -1):
        prev = D(str(cs[i - 1]["c"]))
        if _away(D(str(cs[i]["o"])), prev, GAP) or (shares and _away(D(str(cs[i]["c"])), prev, JUMP)):
            return i
    return None


def crosses(coin: str, now: D, before: D, closed: "D | None" = None) -> bool:
    """DOES THE CHANGE FROM `before` TO `now` CROSS A SPLIT NO CANDLE HAS SHOWN YET (the facts pass runs hourly, a capture
    every five minutes)? On a deployer's market, when `now` is `UNSEEN` times away from where the window's closed candles
    left the price: `before` moved by `closed`, their change in percent (para:ANSEM fell 58 % in the 7 days to
    2026-11-30, its candles too: a move), or `before` itself when they were not read. A first-DEX market never splits."""
    return ":" in coin and _away(now, before * (1 + (closed or D(0)) / 100), UNSEEN)


def since_break(coin: str, cs) -> tuple:
    """`(series, index of its last break or None)`: `cs` read from the candle after its last break (`broken`), whole
    when it has none; a reason given instead of candles (a `str`) is returned as it is."""
    i = None if isinstance(cs, str) else broken(coin, cs)
    return (cs, None) if i is None else (cs[i + 1:], i)
