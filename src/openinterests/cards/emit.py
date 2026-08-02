"""Card emission (SPEC §8.2), adapted to this pipeline.

The spec suggests extracting a JSON block produced by the LLM. This repo
already forces the trade plan through a STRUCTURED schema (Level.trigger /
first_target / invalidation atoms, provenance-checked against the facts
file), so cards are DERIVED deterministically from the gated read instead —
no second extraction, no chance of narrative/card divergence. The card is
still emitted at generation time only, validated, hashed and journaled.

Both directional branches become cards: they are conditional breakout plans,
and an untriggered side resolves `no_fill` (a tracked metric, not a failure).
"""
from __future__ import annotations

import hashlib
from datetime import timedelta

from openinterests.cards import journal as journal_mod
from openinterests.read import branch_rr, effective_grade
from openinterests.cards.schema import (
    CardSource, EntryZone, SetupCard, iso, new_card_id, parse_iso,
)

#: Horizon fixed by the pipeline, inside the validator's bounds (SPEC §4).
HORIZON = {"swing": timedelta(days=5), "intraday": timedelta(hours=12)}


def _regime_from_state(state: dict) -> "str | None":
    """Kaufman-ER regime over the state's 4h series (~20 daily closes)."""
    candles = ((state.get("series") or {}).get("candles_4h")) or []
    days: dict = {}
    for c in candles:
        days.setdefault(c["t"] - (c["t"] % 86400), []).append(c)
    closes = [float(sorted(cs, key=lambda x: x["t"])[-1]["c"])
              for d, cs in sorted(days.items()) if len(cs) == 6]
    if len(closes) < 15:
        return None
    n = min(20, len(closes) - 1)
    net = abs(closes[-1] - closes[-1 - n])
    path = sum(abs(closes[i] - closes[i - 1])
               for i in range(len(closes) - n, len(closes)))
    if not path:
        return None
    return "trending" if net / path > 0.3 else "ranging"


def _extremes(state: dict) -> dict:
    """Asymmetry markers: where spot sits vs the recent extremes (post-purge?
    in extension?). The 4h series carries ~20 days — 7d and 20d windows."""
    spot = (state.get("structure") or {}).get("spot_usd")
    candles = ((state.get("series") or {}).get("candles_4h")) or []
    out: dict = {}
    if not spot or not candles:
        return out
    for label, n in (("7d", 42), ("20d", 120)):
        window = candles[-n:]
        try:
            hi = max(float(c["h"]) for c in window)
            lo = min(float(c["l"]) for c in window)
        except (KeyError, TypeError, ValueError):
            continue
        out[f"dist_{label}_high_pct"] = round(100 * (hi - spot) / spot, 2)
        out[f"dist_{label}_low_pct"] = round(100 * (spot - lo) / spot, 2)
    return out


def _liq_zones(state: dict) -> dict:
    """Observed whale liquidation magnets (HL clearinghouse): the biggest
    zone by notional on each side of spot, plus the aggregate whale posture.
    Absent when the block is."""
    hl = state.get("liquidations_hl") or {}
    out: dict = {}
    for side, key in (("long_zones", "liq_below"), ("short_zones", "liq_above")):
        zones = hl.get(side) or []
        if zones:
            out[f"{key}_px"] = zones[0].get("px")
            out[f"{key}_musd"] = zones[0].get("musd")
    if hl.get("whale_net_musd") is not None:
        out["whale_net_musd"] = hl["whale_net_musd"]
    return out


def _orderflow(state: dict) -> dict:
    """Orderflow proxies at emission (absorption / delta divergence / OI
    flush) — present only when the assemble-time detector fired."""
    ofl = state.get("orderflow") or {}
    return {k: ofl[k] for k in
            ("absorption_px", "cvd_divergence", "oi_flush_24h_pct") if k in ofl}


def _context(state: "dict | None", lv, rr: "float | None") -> "dict | None":
    """The market's fingerprint at emission — deterministic, from state only.

    These are the slicers the six-month cohort analysis will need (does the
    read outperform in ranging regimes? with funding below the 70th pctile?
    on rotations vs breakouts?). Unrecoverable later if not captured now.
    """
    if not state:
        return None
    perps = state.get("perps") or {}
    posi = state.get("positioning") or {}
    opts = state.get("options") or {}
    spot_blk = state.get("spot") or {}
    spot = (state.get("structure") or {}).get("spot_usd")
    trigger = float(lv.trigger.value)
    return {
        **_extremes(state),
        "spot": spot,
        "trigger_dist_pct": (round(100 * (trigger - spot) / spot, 2)
                             if spot else None),
        "regime": _regime_from_state(state),
        "funding_8h_pct": perps.get("funding_8h_pct"),
        "funding_pctile_90d": perps.get("funding_pctile_90d"),
        "oi_btc": perps.get("oi_btc"),
        "oi_d24h_pct": perps.get("oi_d24h_pct"),
        "oi_pctile_30d": perps.get("oi_pctile_30d"),
        "ls_global": posi.get("ls_global"),
        "ls_pctile_30d": posi.get("ls_pctile_30d"),
        "iv_front_pct": opts.get("iv_front_pct"),
        "iv_30d_pct": opts.get("iv_30d_pct"),
        "gex_musd_1pct": opts.get("gex_musd_1pct"),
        "flip_usd": opts.get("flip_usd", opts.get("flip_display")),
        "taker_4h": perps.get("taker_4h"),
        "cvd_24h_btc": spot_blk.get("cvd_24h_btc"),
        "stablecoin_7d_z": (state.get("stablecoins") or {}).get("change_7d_z"),
        **_liq_zones(state),
        **_orderflow(state),
        "declared_grade": lv.grade,
        "effective_grade": effective_grade(lv),
        "rr_at_emit": round(rr, 2) if rr else None,
        "setup_type": _setup_type(state, lv),
    }


def _setup_type(state: dict, lv) -> "str | None":
    """Deterministic plan-geometry class (UX v2, 2026-08-02, Grok's mentor
    review): does the success rate differ by setup shape? Classified against
    the weekly value area at emission — descriptive instrumentation for the
    cohort report, NEVER decisional.

    - reclaim:  the trigger re-enters value from outside (long at/below the
      VAL, short at/above the VAH);
    - breakout: the trigger leaves value (long at/above the VAH, short
      at/below the VAL);
    - structural: anything else (flip, composite shelf, session level).
    """
    vp = ((state or {}).get("structure") or {}).get("vp_week") or {}
    vah, val = vp.get("vah"), vp.get("val")
    spot = ((state or {}).get("structure") or {}).get("spot_usd")
    if vah is None or val is None or not spot:
        return None
    trigger = float(lv.trigger.value)
    tol = spot * 0.001
    if lv.direction == "up":
        if trigger <= val + tol:
            return "reclaim"
        if trigger >= vah - tol:
            return "breakout"
    else:
        if trigger >= vah - tol:
            return "reclaim"
        if trigger <= val + tol:
            return "breakout"
    return "structural"


def cards_from_read(read, brief_md: str, model_id: str,
                    state: "dict | None" = None) -> tuple:
    """Derive setup cards from a gated read. Returns (cards, errors).

    A branch missing its structured endpoints (first_target/invalidation) is
    skipped with an explicit error; a branch failing validation is rejected
    the same way. The narrative is never blocked by a bad card (SPEC §4).
    """
    cadence = read.meta.cadence or ""
    timeframe = "swing" if "swing" in cadence else "intraday"
    created = parse_iso(_norm_ts(read.meta.timestamp))
    source = CardSource(
        brief_id=read.meta.timestamp,
        brief_hash=hashlib.sha256(brief_md.encode("utf-8")).hexdigest(),
        lexicon_version=read.meta.lexicon_version,
        model_id=model_id,
    )
    cards, errors = [], []
    for lv in read.levels:
        if lv.first_target is None or lv.invalidation is None:
            errors.append(f"{lv.direction}: missing structured first_target/invalidation")
            continue
        trigger = float(lv.trigger.value)
        try:
            cards.append(SetupCard(
                card_id=new_card_id(),
                created_at=iso(created),
                source=source,
                asset=read.meta.asset,
                timeframe=timeframe,
                direction="long" if lv.direction == "up" else "short",
                entry_zone=EntryZone(min=trigger, max=trigger),
                invalidation=float(lv.invalidation.value),
                targets=[float(lv.first_target.value)],
                horizon_expiry=iso(created + HORIZON[timeframe]),
                # Confidence = the branch's EFFECTIVE setup grade (declared,
                # demoted to C when the computed R:R is under the 2:1
                # minimum): A -> high, B -> mod, C -> low; ungraded keep mod.
                confidence={"A": "high", "B": "mod", "C": "low"}.get(
                    effective_grade(lv) or "", "mod"),
                context=_context(state, lv, branch_rr(lv)),
            ))
        except ValueError as e:
            errors.append(f"{lv.direction}: {e}")
    return cards, errors


def _norm_ts(ts: str) -> str:
    """Read timestamps are minute-precision ('2026-07-28T06:30Z'); cards use seconds."""
    return ts.replace("Z", ":00Z") if ts.count(":") == 1 else ts


def emit_cards(read, brief_md: str, model_id: str, journal_path,
               now_iso: str, state: "dict | None" = None) -> tuple:
    """Validate + journal the cards for one brief. Returns (n_emitted, errors).

    A same-day regeneration often re-issues the SAME plan (observed
    2026-07-30: the 07:24 regen duplicated the 06:30 pair). An identical
    prediction journaled twice would double-count in the cohort stats, so a
    card whose plan matches a still-open card is skipped, not re-emitted.
    """
    cards, errors = cards_from_read(read, brief_md, model_id, state=state)
    jstate = journal_mod.cards_state(journal_mod.load_events(journal_path))
    # timeframe is part of the plan identity: a swing card and an intraday
    # card CAN legitimately share the same levels (two products, two cohorts,
    # different fill/expiry semantics) — they must not dedupe each other.
    open_plans = {
        (c["timeframe"], c["direction"], c["entry_zone"]["min"],
         c["entry_zone"]["max"], c["invalidation"], tuple(c["targets"]))
        for s in jstate.values() if s["status"] in ("open", "filled")
        for c in [s["card"]] if c["direction"] != "flat"
    }
    n = 0
    for card in cards:
        key = (card.timeframe, card.direction, card.entry_zone.min,
               card.entry_zone.max, card.invalidation, tuple(card.targets))
        if key in open_plans:
            errors.append(f"{card.direction}: identical open card already "
                          "journaled, skipped")
            continue
        journal_mod.emit_event(card, now_iso, journal_path)
        n += 1
    return n, errors
