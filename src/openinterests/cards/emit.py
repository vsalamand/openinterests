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
from openinterests.cards.ruleset import (
    RULESET, emission_filter_reason, management_for,
)
from openinterests.read import FRICTION_R, branch_rr, effective_grade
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
    zone by notional on each side of spot, plus the aggregate whale posture
    (net + gross sides — crowding reads differently at net -5 = 100-105 than
    at net -5 = 5-10). Absent when the block is."""
    hl = state.get("liquidations_hl") or {}
    out: dict = {}
    for side, key in (("long_zones", "liq_below"), ("short_zones", "liq_above")):
        zones = hl.get(side) or []
        if zones:
            out[f"{key}_px"] = zones[0].get("px")
            out[f"{key}_musd"] = zones[0].get("musd")
    for k in ("whale_net_musd", "whale_long_musd", "whale_short_musd"):
        if hl.get(k) is not None:
            out[k] = hl[k]
    return out


def _orderbook_walls(state: dict) -> dict:
    """Top resting walls at emission. Depth snapshots are the one axis that
    is gone the second after it is sampled — no API serves order-book
    history — so this is captured or lost. `stable` = the wall survived all
    depth samples (a spoof filter, computed at assemble). Absent when the
    block is."""
    ob = state.get("orderbook") or {}
    out: dict = {}
    for side in ("bid", "ask"):
        px = ob.get(f"top_{side}_wall_price")
        if px is None:
            continue
        out[f"wall_{side}_px"] = px
        out[f"wall_{side}_btc"] = ob.get(f"top_{side}_wall_btc")
        out[f"wall_{side}_stable"] = ob.get(f"top_{side}_wall_stable")
    return out


def _orderflow(state: dict) -> dict:
    """Orderflow proxies at emission (absorption / delta divergence / OI
    flush) — present only when the assemble-time detector fired."""
    ofl = state.get("orderflow") or {}
    return {k: ofl[k] for k in
            ("absorption_px", "cvd_divergence", "oi_flush_24h_pct") if k in ofl}


def market_fingerprint(state: dict) -> dict:
    """The market-level snapshot shared by card context AND the daily
    market_history archive — ONE field list, so the two journals can never
    drift apart (capture audit 2026-08-03; they were hand-maintained twins
    before). Deterministic, from state only.

    These are the slicers the six-month cohort analysis and the round-2
    selection policy will need. The ephemeral axes — depth walls, options
    skew, quarterly basis, top-trader L/S divergence, whale gross sides —
    ride along because no API serves their history: what is not captured at
    emission is unrecoverable.
    """
    perps = state.get("perps") or {}
    posi = state.get("positioning") or {}
    opts = state.get("options") or {}
    spot_blk = state.get("spot") or {}
    return {
        **_extremes(state),
        "spot": (state.get("structure") or {}).get("spot_usd"),
        "regime": _regime_from_state(state),
        "funding_8h_pct": perps.get("funding_8h_pct"),
        "funding_pctile_90d": perps.get("funding_pctile_90d"),
        "oi_btc": perps.get("oi_btc"),
        "oi_d24h_pct": perps.get("oi_d24h_pct"),
        "oi_pctile_30d": perps.get("oi_pctile_30d"),
        "ls_global": posi.get("ls_global"),
        "ls_pctile_30d": posi.get("ls_pctile_30d"),
        "ls_divergence": posi.get("ls_divergence"),
        "basis_annualized_pct": posi.get("basis_annualized_pct"),
        "iv_front_pct": opts.get("iv_front_pct"),
        "iv_30d_pct": opts.get("iv_30d_pct"),
        "skew_7d_pts": opts.get("skew_7d_pts"),
        "skew_30d_pts": opts.get("skew_30d_pts"),
        "gex_musd_1pct": opts.get("gex_musd_1pct"),
        "flip_usd": opts.get("flip_usd", opts.get("flip_display")),
        "taker_4h": perps.get("taker_4h"),
        "cvd_24h_btc": spot_blk.get("cvd_24h_btc"),
        "coinbase_premium_pct": spot_blk.get("coinbase_premium_pct"),
        "etf_net_musd": (state.get("etf") or {}).get("net_musd"),
        "stablecoin_7d_z": (state.get("stablecoins") or {}).get("change_7d_z"),
        **_liq_zones(state),
        **_orderflow(state),
        **_orderbook_walls(state),
    }


def _context(state: "dict | None", lv, rr: "float | None",
             friction: float = 0.0) -> "dict | None":
    """The fingerprint plus the card-specific facts (trigger distance,
    grades, R:R, setup class) — hashed with the card, ignored by the
    resolver."""
    if not state:
        return None
    spot = (state.get("structure") or {}).get("spot_usd")
    trigger = float(lv.trigger.value)
    return {
        **market_fingerprint(state),
        "trigger_dist_pct": (round(100 * (trigger - spot) / spot, 2)
                             if spot else None),
        "declared_grade": lv.grade,
        "effective_grade": effective_grade(lv, friction),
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
    near = spot * 0.015  # the trigger must sit AT the edge, not far past it
    if vah - val < 2 * tol:
        return "structural"  # degenerate one-price value week: unclassifiable
    # Audit 2026-08-03 (pre-data, before the first classified card): the
    # original rule had no distance bound — a trigger 5% below the VAL (a
    # breakdown retest) classified as "reclaim" identically to one on the
    # edge, and a collapsed value area matched both branches. H-S/H-R ride
    # on this label, so it must mean what the auction words mean.
    if lv.direction == "up":
        if val - near <= trigger <= val + tol:
            return "reclaim"
        if vah - tol <= trigger <= vah + near:
            return "breakout"
    else:
        if vah - tol <= trigger <= vah + near:
            return "reclaim"
        if val - near <= trigger <= val + tol:
            return "breakout"
    return "structural"


def cards_from_read(read, brief_md: str, model_id: str,
                    state: "dict | None" = None,
                    now_iso: "str | None" = None) -> tuple:
    """Derive setup cards from a gated read. Returns (cards, errors).

    A branch missing its structured endpoints (first_target/invalidation) is
    skipped with an explicit error; a branch failing validation is rejected
    the same way. The narrative is never blocked by a bad card (SPEC §4).
    """
    cadence = read.meta.cadence or ""
    timeframe = "swing" if "swing" in cadence else "intraday"
    created = parse_iso(_norm_ts(read.meta.timestamp))
    # Anteriority guard (audit 2026-08-03): read.meta.timestamp is
    # LLM-emitted and unvalidated — a model echoing the exemplar's date
    # would mint a BACKDATED, hash-stamped "prediction" that then resolves
    # against price action that already happened. The journal clock is the
    # authority: any drift beyond 2h snaps created_at (and therefore the
    # fill window and expiry) to emission time. Normal runs are unaffected
    # (the read timestamp is the assemble timestamp, minutes before emit).
    if now_iso is not None:
        now_dt = parse_iso(_norm_ts(now_iso))
        if abs((now_dt - created).total_seconds()) > 2 * 3600:
            created = now_dt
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
                    effective_grade(lv, FRICTION_R[timeframe]) or "", "mod"),
                context=_context(state, lv, branch_rr(lv),
                                 FRICTION_R[timeframe]),
                ruleset=RULESET.get(timeframe),
                management=management_for(RULESET.get(timeframe)),
            ))
        except ValueError as e:
            errors.append(f"{lv.direction}: {e}")
    return cards, errors


def _norm_ts(ts: str) -> str:
    """Read timestamps are minute-precision ('2026-07-28T06:30Z'); cards use seconds."""
    return ts.replace("Z", ":00Z") if ts.count(":") == 1 else ts


def emit_cards(read, brief_md: str, model_id: str, journal_path,
               now_iso: str, state: "dict | None" = None,
               filtered_path=None) -> tuple:
    """Validate + journal the cards for one brief. Returns (n_emitted, errors).

    A same-day regeneration often re-issues the SAME plan (observed
    2026-07-30: the 07:24 regen duplicated the 06:30 pair). An identical
    prediction journaled twice would double-count in the cohort stats, so a
    card whose plan matches a still-open card is skipped, not re-emitted.

    Emission filter (swing-2.0): a card the ruleset filters out is routed to
    `filtered_path` — its own journal, own dedupe, resolved identically,
    never published, never in product stats. Published-vs-filtered is the
    filter's comparison arm at full N. With no filtered_path the card is
    dropped with an explicit error (never silently).
    """
    cards, errors = cards_from_read(read, brief_md, model_id, state=state,
                                    now_iso=now_iso)
    # Dedupe against the UNION of both arms: a same-day regeneration whose
    # regime label flipped must not journal the same plan in the product
    # arm while its twin sits open in the filtered arm (that would
    # contaminate the pre-registered published-vs-filtered comparison).
    # timeframe is part of the plan identity: a swing card and an intraday
    # card CAN legitimately share the same levels (two products, two
    # cohorts, different fill/expiry semantics) — they must not dedupe
    # each other.
    open_plans = set()
    for path in (journal_path, filtered_path):
        if path is None:
            continue
        jstate = journal_mod.cards_state(journal_mod.load_events(path))
        open_plans |= {
            (c["timeframe"], c["direction"], c["entry_zone"]["min"],
             c["entry_zone"]["max"], c["invalidation"], tuple(c["targets"]))
            for s in jstate.values() if s["status"] in ("open", "filled")
            for c in [s["card"]] if c["direction"] != "flat"
        }
    n = 0
    for card in cards:
        ctx = card.context or {}
        reason = emission_filter_reason(card.timeframe,
                                        ctx.get("setup_type"),
                                        ctx.get("regime"))
        if reason is not None and filtered_path is None:
            errors.append(f"{card.direction}: filtered ({reason}) but no "
                          "filtered journal configured — dropped")
            continue
        key = (card.timeframe, card.direction, card.entry_zone.min,
               card.entry_zone.max, card.invalidation, tuple(card.targets))
        if key in open_plans:
            errors.append(f"{card.direction}: identical open card already "
                          "journaled, skipped")
            continue
        journal_mod.emit_event(card, now_iso,
                               journal_path if reason is None else filtered_path)
        open_plans.add(key)
        if reason is None:
            n += 1
        else:
            errors.append(f"{card.direction}: filtered ({reason}) — "
                          "journaled in the filtered arm")
    return n, errors
