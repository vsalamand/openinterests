#!/usr/bin/env python3
"""Build the Golden Deck fixture (docs/RESEARCH-INTEGRITY.md, P1).

    python3 scripts/dev/build_golden_deck.py

P1 says a rebuilt instrument must reproduce a KNOWN result before use. The
word doing the work is *known* — a deck built by running today's resolver
and freezing whatever it prints is a snapshot, and a snapshot certifies
nothing: it locks in the current bugs with the same confidence it locks in
the current correctness. So every `expect` below is derived BY HAND from
the card's geometry and the candle series, written before the resolver is
run, and the build fails if the resolver disagrees. When it does disagree,
that is a finding — either the derivation or the resolver is wrong, and
somebody has to say which.

Each case states WHY it exists. A deck of twenty green cases nobody can
explain is twenty lines of false comfort.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.cards.resolver import resolve_card          # noqa: E402
from openinterests.cards.schema import SetupCard, canonical_hash  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "golden_deck.json"

T0 = 1785542400          # 2026-08-01T00:00:00Z
HOUR = 3600
SOURCE = {"brief_id": "golden", "brief_hash": "0" * 64,
          "lexicon_version": "v0.6", "model_id": "golden-deck"}


def _iso(epoch: int) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def card(case_id, direction, zone, inv, targets, *, timeframe="swing",
         hours=72, management=None) -> dict:
    """A valid card — built through SetupCard so the deck can never contain
    a shape the product would refuse to emit."""
    c = SetupCard(
        card_id=f"golden-{case_id}", created_at=_iso(T0), source=SOURCE,
        asset="BTC", timeframe=timeframe, direction=direction,
        entry_zone=None if zone is None else {"min": zone[0], "max": zone[1]},
        invalidation=inv, targets=targets,
        horizon_expiry=_iso(T0 + hours * HOUR), confidence="mod",
        context={"grade": "B", "regime": "ranging"}, ruleset="golden",
        management=management)
    return json.loads(c.model_dump_json())


def cdl(i, high, low, close=None, *, span=HOUR):
    """One candle, i spans after T0. `o` is unused by the walk; `c` only
    matters for the expiry case."""
    return {"t": T0 + i * span, "o": low, "h": high, "l": low,
            "c": low if close is None else close}


# The long geometry every swing case reuses: entry_ref = zone.max = 100500
# (conservative bound), risk = 100500 - 99500 = 1000, target 102500 = +2.0R.
LZ, LINV, LTGT = (100000.0, 100500.0), 99500.0, [102500.0]
# The short mirror: entry_ref = zone.min = 100000, risk = 1000, -2.0R target.
SZ, SINV, STGT = (100000.0, 100500.0), 101000.0, [98000.0]

PARTIAL = {"partial_frac": 0.5, "partial_r": 0.5, "be_after_partial": True}

CASES = [
    dict(
        case_id="long-target",
        why="The textbook win: fills, breathes against the entry, then "
            "reaches the target. Locks r = +2.0R and MAE = -0.3R (the fill "
            "candle contributes its adverse extreme only).",
        card=card("long-target", "long", LZ, LINV, LTGT),
        candles=[cdl(0, 100600, 100200), cdl(1, 101500, 100500),
                 cdl(2, 102600, 101000)],
        now_ts=T0 + 72 * HOUR,
        expect={"status": "target_hit", "r": 2.0, "mfe_r": 2.0, "mae_r": -0.3},
    ),
    dict(
        case_id="long-invalidated",
        why="The mirror loss. MFE = -1.0R is not a typo: no favorable "
            "excursion was ever RECORDED, because the fill candle "
            "contributes only its adverse side. A rewrite that starts "
            "reporting a positive MFE here has quietly changed what the "
            "excursion means, and the virtual policies feed on it.",
        card=card("long-invalidated", "long", LZ, LINV, LTGT),
        candles=[cdl(0, 100600, 100200), cdl(1, 100300, 99400)],
        now_ts=T0 + 72 * HOUR,
        expect={"status": "invalidated", "r": -1.0, "mfe_r": -1.0,
                "mae_r": -1.0},
    ),
    dict(
        case_id="long-no-fill",
        why="Price never enters the zone. no_fill carries r = None and must "
            "stay OUT of expectancy — zone quality is not plan quality.",
        card=card("long-no-fill", "long", LZ, LINV, LTGT),
        candles=[cdl(0, 102000, 101000), cdl(1, 102400, 101200)],
        now_ts=T0 + 72 * HOUR,
        expect={"status": "no_fill", "r": None},
    ),
    dict(
        case_id="long-expired",
        why="Fills, drifts, hits nothing. Expiry marks to the last usable "
            "close (100800 = +0.3R), and the excursions keep the full range "
            "the position actually saw.",
        card=card("long-expired", "long", LZ, LINV, LTGT),
        candles=[cdl(0, 100600, 100200), cdl(1, 101000, 100400, 100800)],
        now_ts=T0 + 72 * HOUR,
        expect={"status": "expired", "r": 0.3, "mfe_r": 0.5, "mae_r": -0.3},
    ),
    dict(
        case_id="long-fill-and-stop-same-candle",
        why="SPEC 5.6 conservatism: one candle spans the zone AND the "
            "invalidation. Candle granularity cannot prove the favorable "
            "ordering, so the unfavorable one is assumed. This is the rule "
            "that keeps a replay from inventing wins.",
        card=card("long-fill-and-stop", "long", LZ, LINV, LTGT),
        candles=[cdl(0, 100600, 99400)],
        now_ts=T0 + 72 * HOUR,
        expect={"status": "invalidated", "r": -1.0, "mfe_r": -1.0,
                "mae_r": -1.0},
    ),
    dict(
        case_id="long-fill-and-target-same-candle",
        why="The other half of the same rule: fill and target in one candle "
            "with NO adverse level touched resolves as a win. Conservatism "
            "is not pessimism — it only bites where an adverse level was "
            "actually traded.",
        card=card("long-fill-and-target", "long", LZ, LINV, LTGT),
        candles=[cdl(0, 102600, 100200)],
        now_ts=T0 + 72 * HOUR,
        expect={"status": "target_hit", "r": 2.0, "mfe_r": 2.0, "mae_r": 2.0},
    ),
    dict(
        case_id="long-fill-on-zone-boundary",
        why="A candle whose low is EXACTLY zone.max fills. Touch semantics "
            "are inclusive, and an off-by-one here silently converts wins "
            "into no_fills across a whole cohort.",
        card=card("long-boundary", "long", LZ, LINV, LTGT),
        candles=[cdl(0, 101200, 100500), cdl(1, 102600, 101000)],
        now_ts=T0 + 72 * HOUR,
        expect={"status": "target_hit", "r": 2.0, "mfe_r": 2.0, "mae_r": 0.0},
    ),
    dict(
        case_id="short-target",
        why="The short mirror, entry_ref = zone.min. Sign errors are the "
            "classic asymmetry bug — half a cohort silently inverted.",
        card=card("short-target", "short", SZ, SINV, STGT),
        candles=[cdl(0, 100300, 99900), cdl(1, 99800, 98800),
                 cdl(2, 99000, 97900)],
        now_ts=T0 + 72 * HOUR,
        expect={"status": "target_hit", "r": 2.0, "mfe_r": 2.0, "mae_r": -0.3},
    ),
    dict(
        case_id="short-invalidated",
        why="The short loss: r = -1.0R exactly, whatever the wick beyond "
            "the stop. A resolver marking to the wick rather than to the "
            "stop inflates every loss in the journal.",
        card=card("short-invalidated", "short", SZ, SINV, STGT),
        candles=[cdl(0, 100300, 99900), cdl(1, 101400, 100200)],
        now_ts=T0 + 72 * HOUR,
        expect={"status": "invalidated", "r": -1.0, "mfe_r": -1.0,
                "mae_r": -1.0},
    ),
    dict(
        case_id="short-expired",
        why="Short expiry marks to the last close (99700 = +0.3R). MAE is "
            "-0.3R, from the FILL candle's high — not the -0.1R of the "
            "later candle. The excursion keeps the worst point the "
            "position ever saw, and my own first derivation of this case "
            "got it wrong, which is the argument for the deck.",
        card=card("short-expired", "short", SZ, SINV, STGT),
        candles=[cdl(0, 100300, 99900), cdl(1, 100100, 99500, 99700)],
        now_ts=T0 + 72 * HOUR,
        expect={"status": "expired", "r": 0.3, "mfe_r": 0.5, "mae_r": -0.3},
    ),
    dict(
        case_id="flat-expired",
        why="A flat card predicts no trade: it expires at 0.0R and must "
            "never contribute a fill. Dropping it from the aggregate "
            "instead is how a no-trade call disappears from the record.",
        card=card("flat-expired", "flat", None, None, None),
        candles=[cdl(0, 101000, 99000)],
        now_ts=T0 + 72 * HOUR,
        expect={"status": "expired", "r": 0.0},
    ),
    dict(
        case_id="still-open",
        why="Filled, horizon not yet past: the resolver must emit the fill "
            "and STOP. An instrument that resolves an open card early is "
            "reading the future.",
        card=card("still-open", "long", LZ, LINV, LTGT),
        candles=[cdl(0, 100600, 100200)],
        now_ts=T0 + 2 * HOUR,
        expect={"status": None, "filled": True},
    ),
    dict(
        case_id="candles-outside-the-window-ignored",
        why="A candle BEFORE created_at that would have filled, and one "
            "AFTER expiry that would have hit target. Both must be "
            "invisible. This is the lookahead class that produced a fake "
            "+0.50R edge in the 2.1 loop.",
        card=card("outside-window", "long", LZ, LINV, LTGT),
        candles=[{"t": T0 - 2 * HOUR, "o": 100200, "h": 100600, "l": 100200,
                  "c": 100400},
                 {"t": T0 + 80 * HOUR, "o": 102000, "h": 102600, "l": 100200,
                  "c": 102500}],
        now_ts=T0 + 96 * HOUR,
        expect={"status": "no_fill", "r": None},
    ),
    dict(
        case_id="unclosed-candle-ignored",
        why="The last candle is still forming (t + span > now_ts). Acting "
            "on it is the intrabar lookahead a live runner would never "
            "have had.",
        card=card("unclosed", "long", LZ, LINV, LTGT),
        candles=[cdl(0, 100600, 100200), cdl(1, 102600, 101000)],
        now_ts=T0 + 2 * HOUR - 1,
        expect={"status": None, "filled": True},
    ),
    dict(
        case_id="partial-then-target",
        why="swing-2.0 management, and the arithmetic Vincent rejected on "
            "sight: banking 50% at +0.5R turns a +2.0R winner into +1.25R "
            "(0.25 banked + half of 2.0). The deck holds the number so the "
            "trade-off stays visible rather than argued.",
        card=card("partial-target", "long", LZ, LINV, LTGT,
                  management=PARTIAL),
        candles=[cdl(0, 100600, 100200), cdl(1, 101200, 100600),
                 cdl(2, 102600, 101100)],
        now_ts=T0 + 72 * HOUR,
        expect={"status": "target_hit", "r": 1.25, "mfe_r": 2.0,
                "mae_r": -0.3},
    ),
    dict(
        case_id="partial-then-break-even",
        why="The other side of that trade-off: the partial banks +0.25R, "
            "price returns to entry, the break-even stop exits at 0.0R. "
            "Net +0.25R instead of -1.0R — the salvage the policy is "
            "actually for.",
        card=card("partial-be", "long", LZ, LINV, LTGT, management=PARTIAL),
        candles=[cdl(0, 100600, 100200), cdl(1, 101200, 100600),
                 cdl(2, 101000, 100400)],
        now_ts=T0 + 72 * HOUR,
        expect={"status": "invalidated", "r": 0.25, "mfe_r": 0.7,
                "mae_r": -0.3},
    ),
    dict(
        case_id="partial-never-reached",
        why="A target closer than the partial level (+0.4R < +0.5R). "
            "Nothing may be banked at a price that never traded, so the "
            "card resolves at its raw +0.4R. MFE is +0.4R and not the "
            "+0.45R of the resolving candle's high: the EXIT candle "
            "contributes only its exit price, because the ordering inside "
            "it is unprovable.",
        card=card("partial-unreached", "long", LZ, LINV, [100900.0],
                  management=PARTIAL),
        candles=[cdl(0, 100600, 100200), cdl(1, 100950, 100550)],
        now_ts=T0 + 72 * HOUR,
        expect={"status": "target_hit", "r": 0.4, "mfe_r": 0.4,
                "mae_r": -0.3},
    ),
    dict(
        case_id="intraday-target",
        why="Same machine on 5m candles and a 12h horizon. The intraday "
            "cohort is counted separately and must resolve on its own "
            "granularity.",
        card=card("intraday-target", "long", LZ, LINV, LTGT,
                  timeframe="intraday", hours=12),
        candles=[cdl(0, 100600, 100200, span=300),
                 cdl(1, 101500, 100500, span=300),
                 cdl(2, 102600, 101000, span=300)],
        now_ts=T0 + 12 * HOUR,
        expect={"status": "target_hit", "r": 2.0, "mfe_r": 2.0, "mae_r": -0.3},
    ),
    dict(
        case_id="intraday-invalidated",
        why="The intraday loss on 5m. A timeframe that silently resolved on "
            "1h would read the same here and be wrong everywhere else.",
        card=card("intraday-invalidated", "long", LZ, LINV, LTGT,
                  timeframe="intraday", hours=12),
        candles=[cdl(0, 100600, 100200, span=300),
                 cdl(1, 100300, 99400, span=300)],
        now_ts=T0 + 12 * HOUR,
        expect={"status": "invalidated", "r": -1.0, "mfe_r": -1.0,
                "mae_r": -1.0},
    ),
    dict(
        case_id="intraday-no-fill",
        why="An intraday card whose zone is never touched inside its 12h "
            "horizon. no_fill, r = None, out of expectancy — the same rule "
            "as swing, on the cohort that turns over fastest.",
        card=card("intraday-no-fill", "long", LZ, LINV, LTGT,
                  timeframe="intraday", hours=12),
        candles=[cdl(0, 102000, 101000, span=300),
                 cdl(1, 102200, 101100, span=300)],
        now_ts=T0 + 12 * HOUR,
        expect={"status": "no_fill", "r": None},
    ),
]


def observed(case: dict) -> dict:
    """What the resolver actually produces, in the deck's vocabulary."""
    events = resolve_card(case["card"], case["candles"], case["now_ts"])
    final = events[-1] if events else None
    if final is None or final.get("event") != "resolved":
        return {"status": None,
                "filled": any(e.get("event") == "filled" for e in events)}
    out = {"status": final["status"], "r": final.get("r")}
    for k in ("mfe_r", "mae_r"):
        if final.get(k) is not None:
            out[k] = final[k]
    return out


def main() -> int:
    deck, mismatches = [], []
    for case in CASES:
        got = observed(case)
        want = case["expect"]
        for key, value in want.items():
            if got.get(key) != value:
                mismatches.append(
                    f"{case['case_id']}: expected {key}={value!r}, "
                    f"resolver produced {got.get(key)!r}")
        deck.append({"case_id": case["case_id"], "why": case["why"],
                     "card": case["card"],
                     "card_hash": canonical_hash(SetupCard(**case["card"])),
                     "candles": case["candles"], "now_ts": case["now_ts"],
                     "expect": want})
    if mismatches:
        print("HAND-DERIVED EXPECTATION vs RESOLVER — disagreement:")
        for m in mismatches:
            print(f"  - {m}")
        print("\nOne of the two is wrong. Decide which before writing the "
              "deck; do NOT copy the resolver's answer into the fixture.")
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(deck, indent=2, sort_keys=True) + "\n",
                   encoding="utf-8")
    print(f"{len(deck)} cases -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
