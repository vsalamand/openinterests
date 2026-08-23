#!/usr/bin/env python3
"""Intraday-2.2 detection runner — $0 cron, no LLM anywhere.

docs/INTRADAY-2.2-SELECTION.md is the pre-registration. Every 5 minutes
on the VPS (window-guarded, exits in milliseconds outside it) this
script:

  1. tops up the per-symbol Binance 5m spot/perp/OI + funding caches
     (incremental);
  2. rebuilds today's session context with the SAME builders the gate
     replayed (openinterests.intraday.context — one implementation);
  3. runs the wired families — T1 sweep (CVD-confirmed), T2 absorption,
     T3 capitulation fade, T4 impulse-pullback, T5 long-gamma liquidity
     sweep — scores each against its family's confluence (fade or the
     momentum mirror) and journals a raw + selected pair, plus a
     deterministic null arm;
  4. ALL WITNESS: every 2.2 setup journals to the filtered journal only
     — nothing reaches the product journal or the agent bot until a
     pre-registered promotion read (pooled N>=40) and Vincent's go;
  5. resolves open at_signal cards from the local Binance cache (the
     venue every replay used) and posts 3-line post-mortems;
  6. archives the smart-money watchlist's HL positions every 15
     minutes, on every cron fire (window or not — capture-or-lose).

Windows (UTC): 07:00-21:00 weekdays for the session families, plus
23:40-00:40 for the 00:00 funding event. Everything else: instant exit
(except the smart-money archive, which runs 24/7).
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.cards import journal as journal_mod
from openinterests.cards import resolver as cards_resolver
from openinterests.cards.ruleset import LAB_RULESET, X_SETUPS_RULESET, weekend_stamp
from openinterests.cards.schema import iso, new_card_id
from openinterests.intraday import aperture
from openinterests.intraday import dropped
from openinterests.intraday import freshness
from openinterests.intraday import hlflow
from openinterests.intraday import hlpos
from openinterests.intraday import instruments
from openinterests.intraday import session as S
from openinterests.intraday.context import build_states21
from openinterests.intraday.detect import A_PARAMS
from openinterests.intraday.detect22 import (
    SELECT_MIN, T2_PARAMS, T3_PARAMS, T4_PARAMS, T5_PARAMS,
    T6_PARAMS, T7_PARAMS, T8_PARAMS,
    confluence, confluence_momentum, detect_t1_sweep,
    detect_t6_cvd_oi, detect_t7_crowded, detect_t8_liq_compression,
    detect_t2_absorption,
    detect_t3_capitulation, detect_t4_pullback, detect_t5_liq_sweep,
    family_allowed,
    gamma_regime, is_frontier, null_setup, probe_axes,
    select_verdict, unjudgeable,
)

from datetime import datetime, timezone

#: 2.6 — THE APERTURE ROUND (2026-08-13, Vincent: *« Ok pour les 3
#: choses »*, adopting the panel's three unanimous recommendations).
#: Two things move together and the version records both: the detectors
#: look WIDER (`aperture.WIDEN`, signal thresholds only — geometry is
#: frozen) and the instrument set grows from three to seven.
#:
#: 2.5 had bumped for the instrument set alone. The version moves again
#: because the one remaining sin is silent drift, and because
#: `r_attribution` cohorts on this key: a wide-aperture population must
#: never be averaged with a strict one.
RULESET_ID = LAB_RULESET
#: The hashed management: fill at the signal close, resolve on 5m, no
#: BE, no scratch (the assumption audit removed the overlay; BE/scratch
#: are virtual arms computed at readout from the raw excursions).
MGMT21 = {"entry": "at_signal", "interval": "5m"}
LEXICON = "0.6"
MODEL_ID = "detector-2.2"   # no LLM: the model field names the machine
#: Instruments the lab SCANS. SOL joined 2026-08-12 on Vincent's
#: arbitration (*« Oui tu peux ouvrir »*), lifting chantier D's
#: card-emission gate for it.
#:
#: The reason is a measurement, not an appetite: `r_attribution.py` put
#: the selected funnel at 0.5 setups/day, which is ~4 months to the N any
#: read needs, and `harvest.py` — the source built to diagnose exactly
#: that — turned out to be circular, needing 5 observations per anomaly
#: from a journal holding 10. More instruments is the only lever that
#: raises N without touching a single threshold, and touching a threshold
#: to make the funnel wider is the definition of data mining.
#:
#: Honest about what it does NOT do: this raises N, not edge. At negative
#: expectancy more trades is more negative R. What it buys is knowing —
#: in weeks rather than months — whether any family pays, and knowing is
#: a precondition of R rather than a substitute for it.
#:
#: THE ANTI-CHERRY-PICKING RULE, pre-registered here BEFORE the first SOL
#: card resolves: every family is read POOLED across instruments. A
#: per-instrument read that promotes "the family works on SOL" is
#: forbidden — with three instruments, three looks at one hypothesis is
#: three tests, and the shared denominator cannot see the difference
#: unless we refuse to take them.
#: FIVE MORE, 2026-08-13, and the list is VINCENT'S. The panel's
#: first-ranked lever was detection throughput and its second was
#: instrument count, on a lab measured at 0.50 selected setups a day.
#:
#: The agent's first list was XRP/DOGE/BNB/AVAX under the banner "chosen
#: by a rule, not by taste — the most liquid perpetuals quoted on both
#: venues". Vincent rejected it: no AVAX, HYPE instead, and add ZEC. He
#: was right twice. On the substance, and on the method — the rule was
#: invented by the agent to justify a list picked by the agent, which
#: made a judgement call look checkable when it was not. An
#: objective-sounding selection rule invented alongside the selection it
#: justifies is decoration, and worse than an admitted choice because it
#: discourages the challenge.
#:
#: What the anti-cherry-picking guarantee actually needs is not a
#: liquidity rule but that the list be FIXED AND DECLARED BEFORE the
#: cards resolve — true of any list, this one included. It binds eight
#: instruments now: eight looks at one hypothesis is eight tests.
#:
#: HYPE carries two consequences, both stated rather than discovered
#: later. It is absent from Binance, so Hyperliquid serves its candles
#: (~2 weeks deep at 5m) and it can NEVER be vetoed by replay — that was
#: the archive-only gate, and Vincent's instruction lifts it. And HL
#: serves no taker split, so the flow families do not run there (see
#: FLOW_FAMILIES); T5 does, on the venue's own liquidation engine, which
#: is the one place this project holds a real data advantage.
ASSETS = ("BTC", "ETH", "SOL", "XRP", "DOGE", "BNB", "HYPE", "ZEC",
          # HIP-3 REAL-WORLD ASSETS (2026-08-13, Vincent's call). Not a
          # new product: five more instruments, on the same detectors,
          # pooled into the same read.
          #
          # The measurement that decided it: HIP-3 carries ~38% of
          # Hyperliquid's open interest, `xyz:SP500` alone holds MORE
          # than SOL, and all five serve 2017 candles over a
          # 2016-candle week with ZERO gaps. The session and gap
          # objections were real for a market that halts; these do not
          # halt, so both died on the data rather than on argument.
          #
          # And they are DECORRELATED from BTC, which the crypto alts
          # are not. Four more alts is one bet in four costumes — the
          # very thing stage 5's book exists to price. Gold, oil and the
          # S&P raise the EFFECTIVE N, not just the nominal one.
          "xyz:SP500", "xyz:XYZ100", "xyz:GOLD", "xyz:SILVER",
          "xyz:BRENTOIL")

#: Which venue serves an instrument's 5m candles. Binance unless named
#: here. Declared in `instruments.py` beside the asset class, because
#: both answer one question — what can this instrument tell us.
VENUES = dict(instruments.VENUE_OF)

#: Instruments whose venue serves a TAKER SPLIT, and therefore a delta.
#: Hyperliquid's `candleSnapshot` returns OHLCV with no buy/sell
#: breakdown, and `detect22` reads taker volume as `float(c.get("tb") or
#: 0)` — so a HYPE candle would compute delta = -volume and every bar
#: would look like maximum sell pressure. Not a weak signal: a
#: FABRICATED one, on an instrument in permanent fake capitulation.
#:
#: So the flow families do not run there. What does run is T5, whose
#: reference is Hyperliquid's own liquidation engine — price penetrates
#: an observed cluster and reclaims, no delta anywhere — plus the null
#: arm, which is deterministic. That is not a consolation prize: T5 is
#: the one family built on this project's only real data advantage, and
#: HYPE is the book the archived profitable-cohort watchlist trades.
#: Spelled out rather than referencing `T1_CVD_FAMILY`, which is defined
#: further down; a test asserts the two agree, so the literal cannot
#: drift away from the constant.
#: t6 joins them: it reads the taker split to build its CVD leg, so a
#: venue without one cannot judge it either. t7 (funding + OI) and t8
#: (liquidation clusters + OI) do NOT need a split — they read
#: positioning, which Hyperliquid serves on every book.
FLOW_FAMILIES = ("t3_capitulation", "t2_absorption", "t4_pullback",
                 "t1_sweep_cvd", "t6_cvd_oi")


def has_taker_flow(asset: str, candles: "list | None" = None) -> bool:
    """True when a taker split is actually available for this asset.

    VENUE first, DATA second. Binance serves the split natively. On
    Hyperliquid it is rebuilt by the `hlflow` daemon and only exists
    where the measured coverage cleared the bar — so the gate opens on
    the CANDLES, not on a venue name, and it opens by itself as coverage
    improves rather than needing a constant flipped.
    
    Every bar must carry it, not most: `detect22` reads taker volume as
    `float(c.get("tb") or 0)`, so a single bar without it computes
    delta = -volume and injects one fabricated capitulation into a
    percentile drawn from real ones. A partial split is worse than none.
    """
    if VENUES.get(asset, "binance") == "binance":
        return True
    if not candles:
        return False
    return all(c.get("tb") is not None for c in candles)
CACHE_DIR = Path("data")
#: The brief's assembled state, where the options block lives. The gamma
#: selector reads it rather than calling Deribit every five minutes:
#: dealer gamma is a DAILY regime — "le GEX ne bouge pas en 5 minutes" —
#: and the 06:30 assembly is strictly in the past for every signal in the
#: 07:00-21:00 window, so reading it is causal by construction.
BRIEFS_DIR = Path("briefs")
DAYS_KEPT = 45      # enough for the 28-day state warmup + margin


def _sym(asset: str) -> str:
    return f"{asset}USDT"


def _read_jsonl(path: Path) -> list:
    out = []
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


# Filesystem-safe instrument name (`xyz:SP500` -> `xyz-SP500`). Owned by
# `instruments` since 2026-08-16: smoke.py and r_attribution rebuilt this
# path by hand without the slug and read the five RWA caches as absent
# for three days — the twin-surface defect, in a file name.
from openinterests.intraday.instruments import slug  # noqa: E402


def cache_path(asset: str) -> Path:
    # The scan owns its OWN cache files (code-review 2026-08-09): the
    # gate's 200-day history cache stays untouched, and the scan's files
    # can be trimmed to DAYS_KEPT without eating the gate's replay depth.
    return CACHE_DIR / f"scan_5m_{slug(asset)}.jsonl"


#: How long a fetched day-context stays fresh. Dealer gamma is a daily
#: regime and the Coinbase premium moves slowly, so an hour is generous
#: for the signal and cheap for the venues — the scan fires every five
#: minutes and must not hammer Deribit twelve times an hour for a number
#: that barely moves.
DAY_CTX_TTL_S = 3600


def _fetch_day_context(asset: str, now_ts: int, chain_fetcher=None,
                       cb_fetcher=None, hl_fetcher=None) -> "dict | None":
    """TODAY's gamma regime and Coinbase premium, from the venues.

    Vincent, 2026-08-12: *"une fonctionnalité doit utiliser les données
    les plus récentes. Pas le brief le plus récent."* He is right, and
    the first two versions of this were both wrong in the same
    direction: reading the brief's cached state meant the selector ran
    on data that was at best hours old and at worst three days old, on
    a feature whose entire job is to describe TODAY's dealer regime.

    Both calls are public and free. Returns None on any failure — the
    caller falls back to the brief state, and if that is missing too the
    selector stays permissive, because missing data must never
    masquerade as a market reading.
    """
    from openinterests.data.adapters.coinbase import fetch_candles as cb_fetch
    from openinterests.data.adapters.deribit import fetch_option_chain
    from openinterests.data.compute.options import build_options
    from openinterests.intraday.detect22 import gamma_regime
    chain_fetcher = chain_fetcher or fetch_option_chain
    cb_fetcher = cb_fetcher or cb_fetch
    out: dict = {"gamma": None, "coinbase_premium_pct": None,
                 "gamma_age_days": 0, "source": "live"}
    try:
        chain = chain_fetcher(currency=asset)
        opts = build_options(chain, chain.get("spot"), now_ts)
        out["gamma"] = gamma_regime(opts.get("gex_musd_1pct"))
    except Exception:  # noqa: BLE001 — one venue never breaks the lab
        pass
    try:
        from openinterests.data.adapters.hyperliquid import (
            fetch_whale_positions)
        from openinterests.data.compute.liquidations import (
            build_hl_liquidations)
        fetch = hl_fetcher or fetch_whale_positions
        zones = build_hl_liquidations(fetch(coin=asset), _last_close(asset))
        for side, key in (("long_zones", "liq_below_px"),
                          ("short_zones", "liq_above_px")):
            z = (zones.get(side) or [None])[0]
            if z:
                out[key] = z.get("px")
    except Exception:  # noqa: BLE001 — the zone is T5's reference, and
        pass           # no reference simply means T5 does not fire today.
    try:
        cb = cb_fetcher(product=f"{asset}-USD")
        spot = float((cb or [{}])[-1].get("c") or 0)
        binance = _last_close(asset)
        if spot and binance:
            out["coinbase_premium_pct"] = round((spot / binance - 1) * 100, 3)
    except Exception:  # noqa: BLE001
        pass
    if out["gamma"] is None and out["coinbase_premium_pct"] is None:
        return None
    return out


def _last_close(asset: str) -> "float | None":
    """The scan's own most recent Binance 5m close — the reference the
    premium is measured against. Local, so the comparison is between two
    prices sampled minutes apart rather than against a stale brief."""
    path = cache_path(asset)
    try:
        last = path.read_text(encoding="utf-8").rstrip().rsplit("\n", 1)[-1]
        return float(json.loads(last)["c"])
    except (OSError, ValueError, KeyError, IndexError):
        return None


def _brief_context(asset: str, now_ts: int, briefs_dir=None,
                   max_age_days: int = 3) -> dict:
    """FALLBACK only: the most recent brief state, with its age.

    Kept because a venue outage should degrade the selector rather than
    switch it off — but it is the second choice now, not the first. The
    age rides every card so a stale fallback is visible in the journal
    instead of passing for a live reading.
    """
    from openinterests.intraday.detect22 import gamma_regime
    base = Path(briefs_dir or BRIEFS_DIR)
    for age in range(max_age_days + 1):
        day = datetime.fromtimestamp(now_ts - age * 86400,
                                     timezone.utc).strftime("%Y-%m-%d")
        try:
            state = json.loads(
                (base / f"{day}-{asset}.state.json").read_text(
                    encoding="utf-8"))
        except (OSError, ValueError):
            continue
        return {"gamma": gamma_regime(
                    (state.get("options") or {}).get("gex_musd_1pct")),
                "coinbase_premium_pct": (state.get("spot") or {}).get(
                    "coinbase_premium_pct"),
                "gamma_age_days": age, "source": "brief"}
    return {"gamma": None, "coinbase_premium_pct": None,
            "gamma_age_days": None, "source": None}


def day_context(asset: str, now_ts: int, briefs_dir=None,
                max_age_days: int = 3, chain_fetcher=None,
                cb_fetcher=None, hl_fetcher=None) -> dict:
    """TODAY's daily inputs: live from the venues, cached an hour, with
    the brief state as fallback and `source` naming which one answered.

    A consumer that cannot tell a live reading from a three-day-old one
    is the defect this project keeps paying for, so the distinction is
    journaled rather than assumed away.
    """
    cache = CACHE_DIR / f"day_ctx_{slug(asset)}.json"
    try:
        cached = json.loads(cache.read_text(encoding="utf-8"))
        if now_ts - cached.get("fetched_ts", 0) < DAY_CTX_TTL_S:
            return {k: v for k, v in cached.items() if k != "fetched_ts"}
    except (OSError, ValueError):
        pass
    ctx = _fetch_day_context(asset, now_ts, chain_fetcher, cb_fetcher,
                             hl_fetcher)
    if ctx is None:
        return _brief_context(asset, now_ts, briefs_dir, max_age_days)
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({**ctx, "fetched_ts": now_ts},
                                    sort_keys=True), encoding="utf-8")
    except OSError:
        pass
    return ctx


def in_window(now_ts: int) -> bool:
    """Mêmes horaires (07:00-21:00 + 23:40-00:40 UTC), 7 jours sur 7.

    LE GARDE JOUR-DE-SEMAINE EST PARTI D'ICI LE 2026-08-23 (Vincent :
    « je ne veux plus de solution qui nécessite d'attendre » ; round
    comex weekend-intraday-v1, 4/4). Il était GLOBAL alors que sa
    justification est PAR FAMILLE : cinq familles ont besoin de la
    session NY (impossible le week-end), trois lisent du positionnement
    pur (funding payé 7j/7, OI, clusters de liquidation observés). Le
    tri par famille vit dans `scan_once` (WEEKEND_FAMILIES), plus dans
    l'horloge — un garde codé ici fermait aussi, par accident, les
    fenêtres de funding du samedi et du dimanche 00:00 (voir
    docs/consult/2026-08-23-weekend-intraday-answers.md).
    """
    t = now_ts % S.DAY_S
    return (7 * 3600 <= t < 21 * 3600) or t >= 85200 or t < 2400


def refresh_candles(asset: str, now_ts: int, fetcher=None) -> list:
    """Incremental 5m top-up; returns the cache's candles (last DAYS_KEPT
    days). Same pagination-hole guard as the gate's fetch."""
    # Route by VENUE: HYPE is native to Hyperliquid and absent from
    # Binance. Both adapters return the same row shape (`t` in seconds,
    # `v` total) on purpose — two shapes for one concept is the
    # twin-drift defect — but only Binance carries the taker split, so
    # the HL branch omits `tb` rather than inventing one. A fabricated
    # zero there would read as maximum sell pressure on every candle.
    if fetcher is None:
        if VENUES.get(asset, "binance") == "hyperliquid":
            from openinterests.data.adapters.hyperliquid import (
                fetch_candles as hlf)

            def fetcher(_i, frm, to, symbol=None, market=None, _c=asset):
                return [{**c, "vb": None, "vs": 0.0}
                        for c in hlf("5m", frm * 1000, to * 1000, coin=_c)]
        else:
            from openinterests.data.adapters.binance import fetch_candles
            fetcher = fetch_candles
    path = cache_path(asset)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows, last = [], 0
    if path.exists():
        for ln in path.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                rows.append(json.loads(ln))
                last = max(last, rows[-1]["t"])
    frm = max(last + S.SPAN_5M, now_ts - DAYS_KEPT * S.DAY_S)
    with path.open("a", encoding="utf-8") as f:
        while frm < now_ts - S.SPAN_5M:
            chunk = fetcher("5m", frm, min(frm + 1500 * S.SPAN_5M, now_ts),
                            symbol=_sym(asset), market="spot")
            # Binance serves the IN-PROGRESS kline when endTime is now;
            # caching it would freeze a ~30s stub forever (the resume
            # logic never re-fetches a cached t) and let detection fire
            # on closes that never printed (code-review 2026-08-09).
            chunk = [c for c in chunk if c["t"] + S.SPAN_5M <= now_ts]
            if not chunk:
                # ADVANCE, never break. `DAYS_KEPT` is 45 and
                # Hyperliquid serves 5m about 14 days deep, so the first
                # window this loop asked for — days 45 to 40 ago —
                # came back empty and the break exited immediately.
                # HYPE cached ZERO candles, every run, silently: the
                # cache simply never existed, so nothing looked wrong.
                #
                # Advancing is the general fix rather than a per-venue
                # history constant: a venue that shortens its window
                # tomorrow self-heals instead of going quiet again. The
                # cost is a handful of empty calls per run on an
                # instrument younger than the retention, and only until
                # its cache is warm.
                if frm + 1500 * S.SPAN_5M >= now_ts:
                    break
                frm += 1500 * S.SPAN_5M
                continue
            for c in chunk:
                if c["t"] <= last:
                    continue
                # `tb` is OMITTED, never zeroed, when the venue serves
                # no taker split: `detect22` reads it as
                # `float(c.get("tb") or 0)`, so a zero would compute
                # delta = -volume and put the instrument in permanent
                # fabricated capitulation. Absent is a missing
                # measurement; zero is a wrong one.
                row = {"t": c["t"], "o": c["o"], "h": c["h"], "l": c["l"],
                       "c": c["c"],
                       "v": (c["vb"] or 0) + (c["vs"] or 0)
                            if c["vb"] is not None else c.get("v", 0.0)}
                if c["vb"] is not None:
                    row["tb"] = c["vb"]
                f.write(json.dumps(row, sort_keys=True) + "\n")
                rows.append(row)
            last = chunk[-1]["t"]
            frm = last + S.SPAN_5M
    # THE COLLECTED TAKER SPLIT (2026-08-13). Hyperliquid serves no
    # buy/sell breakdown, so the `hlflow` daemon subscribes to the
    # WebSocket `trades` feed, journals every trade to a WAL, and its
    # aggregator folds that into one row per 5m bucket — carrying `tb`
    # ONLY where the measured coverage clears `hlflow.MIN_COVERAGE`.
    #
    # Grafted here rather than inside the fetch loop so a bucket
    # collected AFTER its candle was cached still reaches the detectors:
    # the collector and the candle fetch run on different clocks, and
    # merging only at write time would silently drop every split that
    # arrived late.
    if VENUES.get(asset, "binance") != "binance":
        splits = hlflow.usable(_read_jsonl(
            CACHE_DIR / f"hlflow_5m_{slug(asset)}.jsonl"))
        if splits:
            for r in rows:
                tb = splits.get(r["t"])
                if tb is not None:
                    r["tb"] = tb
    cutoff = now_ts - DAYS_KEPT * S.DAY_S
    keep = sorted((r for r in rows if r["t"] >= cutoff),
                  key=lambda r: r["t"])
    # Bounded on disk too: rewrite once the file carries ~15 days of
    # dead weight (append-only otherwise — the rewrite is rare).
    if len(rows) > len(keep) + 15 * 288:
        path.write_text("\n".join(json.dumps(r, sort_keys=True)
                                  for r in keep) + "\n", encoding="utf-8")
    return keep


#: CHANTIER D (docs/RESEARCH-INTEGRITY.md): instruments archived but NOT
#: traded by the lab. Its entry gate — the measurement guardrail green in
#: production four consecutive weeks plus one complete rotation cycle —
#: is not met, so no card is emitted on these and no arm exists for them.
#: What runs today is the half that CANNOT WAIT: the archive. Candle
#: history is served by the venue for a bounded window and never
#: retroactively, so a candidate born in six weeks can only ever be
#: measured on instruments whose capture started before it — the shadow
#: cohort's argument, applied to instruments instead of cards.
#:
#: The two are not interchangeable and the difference is the point.
#: SOL carries 5.5 years on Binance and can be VETOED by replay. HYPE is
#: absent from Binance, served ~2 weeks deep at 5m on Hyperliquid, and
#: can therefore never be backtested — but it is the only instrument
#: where the data advantage already exists, since the archived
#: profitable-cohort watchlist trades that same book.
ARCHIVE_ASSETS = (("SOL", "binance"), ("HYPE", "hyperliquid"))


def archive_instrument(asset: str, venue: str, now_ts: int,
                       fetcher=None) -> int:
    """Top up one archive-only instrument's 5m cache. Returns rows added.

    Best-effort by construction: an archive that breaks the scan would
    trade a live lab for a future one. Every failure is swallowed by the
    caller and reported, never raised.
    """
    path = CACHE_DIR / f"archive_5m_{slug(asset)}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    last = 0
    if path.exists():
        for ln in path.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                last = max(last, json.loads(ln)["t"])
    if fetcher is None:
        if venue == "hyperliquid":
            from openinterests.data.adapters.hyperliquid import fetch_candles
            def fetcher(frm, to, _c=asset):      # noqa: E306
                return fetch_candles("5m", frm * 1000, to * 1000, coin=_c)
        else:
            from openinterests.data.adapters.binance import fetch_candles as bf
            def fetcher(frm, to, _s=_sym(asset)):  # noqa: E306
                rows = bf("5m", frm, to, symbol=_s, market="spot")
                return [{"t": c["t"], "o": c["o"], "h": c["h"], "l": c["l"],
                         "c": c["c"], "v": c["vb"] + c["vs"]} for c in rows]
    frm = max(last + S.SPAN_5M, now_ts - DAYS_KEPT * S.DAY_S)
    added = 0
    with path.open("a", encoding="utf-8") as f:
        while frm < now_ts - S.SPAN_5M:
            chunk = fetcher(frm, min(frm + 1500 * S.SPAN_5M, now_ts))
            # Same in-progress guard as the traded caches: a forming
            # candle cached once is frozen forever, because the resume
            # logic never re-fetches a cached t.
            chunk = [c for c in chunk
                     if c["t"] + S.SPAN_5M <= now_ts and c["t"] > last]
            if not chunk:
                # Same defect, same fix: `archive_5m_HYPE.jsonl` held
                # ZERO lines despite the archive being wired since
                # 2026-08-11 — the instrument the archive exists FOR
                # never archived a candle, for exactly this reason.
                if frm + 1500 * S.SPAN_5M >= now_ts:
                    break
                frm += 1500 * S.SPAN_5M
                continue
            for c in chunk:
                f.write(json.dumps(c, sort_keys=True) + "\n")
                added += 1
            last = chunk[-1]["t"]
            frm = last + S.SPAN_5M
    return added


#: Les familles qui LISENT le positioning (OI, funding). Elles ne
#: peuvent pas tourner sans, et une série vide ne doit surtout pas se
#: lire comme « pas de signal » : c'est l'inversion faux-négatif que le
#: veto a fermée (R-05). Absence de donnée n'est pas preuve contre.
POSITIONING_FAMILIES = ("t6_cvd_oi", "t7_crowded", "t8_liq_compression")


def positioning_holed(asset: str, oi_rows: list, funding: list,
                      now_ts: int) -> bool:
    """Les deux séries SERVIES portent-elles assez de points contigus ?

    UNE FONCTION NOMMÉE, pas trois lignes au milieu du scan : le drapeau
    doit être calculable — donc testable — à partir de ce que
    `refresh_oi`/`refresh_funding` viennent de rendre. La version
    précédente relisait le journal une TROISIÈME fois dans le même
    passage ; la série jugée et la série servie pouvaient alors diverger
    le jour où l'un des deux chemins change de filtre (constat [Q6]).

    `is_usable` ne lit que `t`, donc il juge indifféremment les lignes
    brutes ou les séries servies — et ce sont ces dernières qui comptent,
    parce que `refresh_funding` filtre sur la présence de `funding` APRÈS
    avoir découpé la fenêtre, ce qui peut la retrouer.

    Un book Binance sert un historique continu par construction : le
    drapeau ne le concerne pas (son cas est couvert par `axis_gate`, qui
    exige les DEUX séries non vides).
    """
    if serves_positioning(asset):
        return False
    return (not hlpos.is_usable(oi_rows, now_ts)
            or not hlpos.is_usable(funding, now_ts))


def axis_gate(family: str, asset: str, day_candles: list,
              state: dict) -> "str | None":
    """Le nom du compteur si la famille ne peut PAS juger ici, sinon None.

    UNE FONCTION PURE, et pas quatre lignes noyées dans la boucle : le
    gate QA a signalé que le test de ce comportement assérait du TEXTE
    SOURCE — donc qu'il survivrait à un compteur incrémenté au mauvais
    endroit, qui est précisément la forme du défaut du 13 août.

    SAUTER, JAMAIS DÉGRADER. Une série absente se lirait comme « pas de
    crowding », donc comme une preuve CONTRE le setup : l'inversion
    faux-négatif fermée par R-05. Absence de donnée n'est pas evidence.
    """
    if family in FLOW_FAMILIES and not has_taker_flow(asset, day_candles):
        return "no_flow"
    st = state or {}
    if family in POSITIONING_FAMILIES:
        # ET, PAS OU. Le OU laissait passer une série OI vide tant que le
        # funding était présent, et l'inverse — alors que ces familles
        # lisent les DEUX. Sur un book Binance le drapeau de
        # discontinuité est faux par construction, donc rien d'autre ne
        # rattrapait le cas : `_flow_fn` ne calculait rien et l'axe se
        # lisait comme calculé à zéro. R-05 restait ouverte pour tout
        # instrument Binance dont l'API OI ou funding tombe (constat
        # [Q2] du gate).
        if not st.get("oi_series") or not st.get("funding_series"):
            return "no_positioning"
        # ET LE DRAPEAU DE DISCONTINUITÉ (siège CTO, 2026-08-13). Une
        # fenêtre tronquée n'est pas vide : elle laisse `_flow_fn` ne
        # RIEN calculer, et un axe non calculé se lit comme un axe
        # calculé à zéro. L'inversion R-05 revenue par la porte du
        # correctif censé la fermer.
        if st.get("oi_holed"):
            return "no_positioning"
    return None


def serves_positioning(asset: str) -> bool:
    """Binance sert OI et funding par `{ASSET}USDT`. Aucun de nos six
    books Hyperliquid n'y est coté.

    LE CRASH QUE ÇA FERME (trouvé en production le 2026-08-13, il tirait
    toutes les 5 minutes depuis la mise en service des RWA) :
    `refresh_perp` demandait `xyz:GOLDUSDT` à fapi, l'HttpError remontait
    jusqu'au `except` de l'asset, et le scan de l'instrument s'arrêtait
    AVANT toute détection. Cinq instruments sur treize ne détectaient
    donc rien du tout — pas « peu de setups » : zéro, par exception.

    Hyperliquid SERT ce positioning (`metaAndAssetCtxs` avec `dex`), et
    le commentaire de FLOW_FAMILIES l'affirmait déjà — mais la plomberie
    n'a jamais été écrite. Tant qu'elle ne l'est pas, ces axes sont
    ABSENTS là-bas, et les familles qui en dépendent sont sautées et
    COMPTÉES, jamais devinées.
    """
    return VENUES.get(asset, "binance") == "binance"


def refresh_perp(asset: str, now_ts: int, fetcher=None) -> list:
    """Perp 5m candles (fapi) — the perp-side taker delta for axes 5-6.
    Same incremental + stub-guard logic as the spot cache."""
    if not serves_positioning(asset):
        return []
    from openinterests.data.adapters.binance import fetch_candles
    fetcher = fetcher or fetch_candles
    path = CACHE_DIR / f"scan_5m_perp_{slug(asset)}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows, last = [], 0
    if path.exists():
        for ln in path.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                rows.append(json.loads(ln))
                last = max(last, rows[-1]["t"])
    frm = max(last + S.SPAN_5M, now_ts - 7 * S.DAY_S)
    with path.open("a", encoding="utf-8") as f:
        while frm < now_ts - S.SPAN_5M:
            chunk = fetcher("5m", frm, min(frm + 1500 * S.SPAN_5M, now_ts),
                            symbol=_sym(asset), market="fapi")
            chunk = [c for c in chunk if c["t"] + S.SPAN_5M <= now_ts]
            if not chunk:
                break
            for c in chunk:
                if c["t"] <= last:
                    continue
                row = {"t": c["t"], "c": c["c"],
                       "v": c["vb"] + c["vs"], "tb": c["vb"]}
                f.write(json.dumps(row, sort_keys=True) + "\n")
                rows.append(row)
            last = chunk[-1]["t"]
            frm = last + S.SPAN_5M
    return sorted((r for r in rows if r["t"] >= now_ts - 7 * S.DAY_S),
                  key=lambda r: r["t"])


def refresh_oi(asset: str, now_ts: int, fetcher=None) -> list:
    """5m open-interest history (fapi, ~30d served) — axis 4. The
    endpoint hard-caps at 500 rows/call (~41.6h of 5m data): a single
    unpaginated call over a multi-day gap (cold start, or the scan down
    for a while) would silently return only its most recent slice and
    leave the rest of the gap unfilled forever — the same pagination
    loop refresh_candles/refresh_perp already use for this reason."""
    if not serves_positioning(asset):
        # HYPERLIQUID : pas de Binance, mais une ARCHIVE que l'agrégateur
        # écrit toutes les 5 minutes (la venue ne sert qu'un instantané,
        # jamais un historique — la contrainte qui avait imposé le
        # daemon). `usable_window` refuse une fenêtre trouée plutôt que
        # d'interpoler : `_flow_fn` lit past_oi[-1] contre past_oi[-13],
        # et deux points distants de plus de dix minutes produiraient une
        # variation FABRIQUÉE que rien dans la donnée ne signalerait.
        rows = hlpos.load(asset, CACHE_DIR)
        return [{"t": r["t"], "oi_btc": r["oi_btc"]}
                for r in hlpos.usable_window(rows, now_ts, 7 * S.DAY_S)]
    from openinterests.data.adapters.binance import fetch_oi_hist
    fetcher = fetcher or fetch_oi_hist
    path = CACHE_DIR / f"scan_oi_{asset}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows, last = [], 0
    if path.exists():
        for ln in path.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                rows.append(json.loads(ln))
                last = max(last, rows[-1]["t"])
    frm = max(last + S.SPAN_5M, now_ts - 3 * S.DAY_S)
    fresh = []
    try:
        with path.open("a", encoding="utf-8") as f:
            while frm < now_ts:
                chunk = [r for r in fetcher("5m", frm,
                                            min(frm + 499 * S.SPAN_5M, now_ts),
                                            symbol=_sym(asset))
                         if r["t"] > last]
                if not chunk:
                    break
                for r in chunk:
                    f.write(json.dumps(r, sort_keys=True) + "\n")
                fresh += chunk
                last = chunk[-1]["t"]
                frm = last + S.SPAN_5M
    except Exception:  # noqa: BLE001 — a missing axis is unfavorable, not fatal
        pass
    rows += fresh
    return sorted((r for r in rows if r["t"] >= now_ts - 7 * S.DAY_S),
                  key=lambda r: r["t"])


def _flow_fn(spot: list, perp: list, oi_rows: list, funding: list,
             day_ctx: "dict | None" = None):
    """flow_at(ts) — the causal intraday inputs of the confluence axes,
    all computed from data CLOSED before ts.

    `day_ctx` carries the DAILY values the intraday caches do not hold —
    today the Coinbase premium, read from the brief's 06:30 state. It is
    constant across the session by nature, so it conditions the DAY more
    than the bar; it varies across days, which is all an axis needs to be
    able to order outcomes. Causal because 06:30 precedes every signal in
    the 07:00-21:00 window."""
    spot_by_t = {c["t"]: c for c in spot}
    perp_by_t = {c["t"]: c for c in perp}

    def _delta_1h(by_t, ts):
        vals = []
        t0 = ts - ts % 300
        for i in range(1, 13):
            c = by_t.get(t0 - i * 300)
            if c is None:
                return None
            vals.append(2 * float(c.get("tb") or 0) - float(c.get("v") or 0))
        return sum(vals)

    def flow_at(ts: int) -> dict:
        out = {"spot_delta_1h": _delta_1h(spot_by_t, ts),
               "perp_delta_1h": _delta_1h(perp_by_t, ts),
               **(day_ctx or {})}
        past_oi = [r for r in oi_rows if r["t"] <= ts]
        if len(past_oi) >= 13 and past_oi[-13]["oi_btc"]:
            out["oi_delta_1h_pct"] = round(
                100 * (past_oi[-1]["oi_btc"] / past_oi[-13]["oi_btc"] - 1), 3)
        else:
            out["oi_delta_1h_pct"] = None
        settled = [r for r in funding if r["t"] <= ts]
        if settled:
            rate = settled[-1]["fr"]
            trail = sorted(abs(r["fr"]) for r in settled
                           if r["t"] > ts - 90 * S.DAY_S)
            out["funding_sign"] = 1 if rate > 0 else (-1 if rate < 0 else 0)
            out["funding_pctile"] = (
                round(100 * sum(1 for x in trail if x <= abs(rate))
                      / len(trail)) if len(trail) >= 60 else None)
        else:
            out["funding_sign"] = out["funding_pctile"] = None
        return out
    return flow_at


def archive_smart_money(now_ts: int, poster=None, out=print) -> int:
    """The capture-or-lose axis (2.2 §4): positions of the PROFITABLE HL
    cohort (watchlist written by analysis/hl_traders.py), one poll per
    15-minute slot, appended to data/hl_smart.jsonl with a heartbeat row
    (a flat book is information too). Archive-only — the axis may join
    the confluence solely through its pre-registered ablation."""
    if now_ts % 900 >= 300:
        return 0
    wl = CACHE_DIR / "hl_watchlist.json"
    if not wl.exists():
        return 0
    try:
        addrs = (json.loads(wl.read_text(encoding="utf-8")) or {}).get(
            "addrs") or []
    except ValueError:
        return 0
    if poster is None:
        from openinterests.data.http import post_json
        poster = post_json
    from openinterests.data.adapters.hyperliquid import HL
    rows = []
    for addr in addrs[:12]:
        try:
            st = poster(HL, {"type": "clearinghouseState", "user": addr})
        except Exception:  # noqa: BLE001 — one account never kills the poll
            continue
        for ap in (st or {}).get("assetPositions") or []:
            pos = ap.get("position") or {}
            if pos.get("coin") not in ("BTC", "ETH", "SOL"):
                continue
            rows.append({"ts": now_ts, "addr": addr, "coin": pos["coin"],
                         "szi": pos.get("szi"), "entry_px": pos.get("entryPx"),
                         "value_usd": pos.get("positionValue")})
    with (CACHE_DIR / "hl_smart.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": now_ts, "heartbeat": True,
                            "polled": len(addrs[:12]),
                            "positions": len(rows)}, sort_keys=True) + "\n")
        for r in rows:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    return len(rows)


def refresh_funding(asset: str, now_ts: int, fetcher=None) -> list:
    if not serves_positioning(asset):
        # Même archive, même refus des trous. Hyperliquid publie un
        # funding CONTINU (par heure, pas par tranche de huit) : la
        # valeur est celle de l'instantané, pas un règlement.
        rows = hlpos.load(asset, CACHE_DIR)
        # `fr`, la clé exacte de l'adaptateur Binance (`_flow_fn` lit
        # `settled[-1]["fr"]`) : deux producteurs d'une même série qui
        # nomment le champ différemment, c'est le défaut de jumeau que
        # ce projet paie en boucle — et il aurait levé un KeyError en
        # production, sur les seuls instruments concernés.
        return [{"t": r["t"], "fr": r["funding"]}
                for r in hlpos.usable_window(rows, now_ts, 7 * S.DAY_S)
                if r.get("funding") is not None]
    from openinterests.data.adapters.binance import fetch_funding
    fetcher = fetcher or fetch_funding
    path = CACHE_DIR / ("binance_funding.jsonl" if asset == "BTC"
                        else f"binance_funding_{asset}.jsonl")
    path.parent.mkdir(parents=True, exist_ok=True)
    rows, last = [], 0
    if path.exists():
        for ln in path.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                rows.append(json.loads(ln))
                last = max(last, rows[-1]["t"])
    frm = max(last + 1, now_ts - 100 * S.DAY_S)
    try:
        fresh = [r for r in fetcher(frm, now_ts, symbol=_sym(asset))
                 if r["t"] > last]
    except Exception:  # noqa: BLE001 — funding gap = quiet events, never a crash
        fresh = []
    if fresh:
        with path.open("a", encoding="utf-8") as f:
            for r in fresh:
                f.write(json.dumps(r, sort_keys=True) + "\n")
        rows += fresh
    return sorted(rows, key=lambda r: r["t"])


#: T1 sweep-reclaim, CVD-CONFIRMED ONLY (2026-08-11). The detector
#: computes its own flow confirmation and tags every setup grade B
#: (confirmed) / C — 2.0's product/witness split, +0.38R vs -0.36R at
#: its own gate. That split survived untouched into 2.2 and every pass
#: read straight past it, pooling both populations into the -0.166R
#: that killed the family (docs/RESEARCH-FINDINGS.md R-01). Only B is
#: wired, and under a DIFFERENT family name than the pooled record:
#: mixing the confirmed population with the dead one is the exact
#: error this whole correction exists to prevent.
T1_CVD_FAMILY = "t1_sweep_cvd"


def _t1_confirmed(day_candles: list, state: dict,
                  params: "dict | None" = None) -> list:
    """Same signature as the other detectors so the aperture's double
    pass can drive it uniformly — a special case here would be one more
    place for the strict/wide pair to drift apart."""
    return [{**s, "family": T1_CVD_FAMILY}
            for s in detect_t1_sweep(day_candles, state, params)
            if s.get("grade") == "B"]


def _existing_keys(paths: list) -> set:
    """(asset, family, arm, direction, SIGNAL INSTANT) for every card
    already journaled.

    NO DAILY CAP (2026-08-13, Vincent: *« Plafond : aucun »*). The key
    used to end in the DAY, which meant one card per family per side per
    asset per day — and a setup beyond it was not merely unpublished, it
    was dropped before the journal, leaving no trace anywhere. Two real
    cases it cost, both named by Vincent: a second, larger cascade after
    the US open on a day the morning one already fired, and a valid
    setup whose first entry filled badly.

    The legitimate worry the cap addressed was ONE episode multiplying
    into ten cards as it re-fires bar after bar, which would inflate N
    without adding information. That worry is about the EPISODE, not the
    day — so the key now ends in the setup's own signal instant. The
    same episode re-scanned every five minutes dedupes exactly; a
    distinct episode later the same day emits, however many there are.

    (The arm belongs to the key: a raw card and its selected twin share
    everything else by design)."""
    out = set()
    for path in paths:
        for ev in journal_mod.load_events(path):
            if ev.get("event") != "emitted":
                continue
            c = ev.get("card") or {}
            ctx = c.get("context") or {}
            if not ctx.get("family"):
                continue
            # THE EPISODE, not the day. `created_at` IS the setup's
            # signal instant, so the same episode re-scanned every five
            # minutes dedupes exactly while a DIFFERENT episode later
            # the same day emits normally.
            out.add((c.get("asset"), ctx["family"], ctx.get("arm"),
                     c.get("direction"), c.get("created_at")))
    return out


def _witness_dict(setup: dict, asset: str, arm: str = "witness") -> dict:
    """Witness cards keep the TRUE session expiry the gate replayed
    (21:00 for the session families) even when that sits under the
    schema's 4h floor — the raw-emit path exists for exactly this
    (code-review 2026-08-09: the silent 4h floor gave late-session
    witnesses overnight tape the replay never saw)."""
    expiry_ts = setup.get("expiry_ts") or (S.day_of(setup["ts"]) + S.EXPIRY)
    return {"card_id": new_card_id(),
            "created_at": iso(datetime.fromtimestamp(setup["ts"],
                                                     timezone.utc)),
            "source": {"brief_id": f"scan-{RULESET_ID}",
                       "brief_hash": "0" * 64,
                       "lexicon_version": LEXICON, "model_id": MODEL_ID},
            "asset": asset, "timeframe": "intraday",
            "direction": setup["direction"],
            "entry_zone": {"min": setup["entry"], "max": setup["entry"]},
            "invalidation": round(setup["stop"], 2),
            "targets": [round(setup["target"], 2)],
            "horizon_expiry": iso(datetime.fromtimestamp(expiry_ts,
                                                         timezone.utc)),
            "confidence": "low", "status": "open",
            "context": {"family": setup["family"], "arm": arm,
                        # THE ASSET CLASS (2026-08-13, Vincent: « assure-toi
                        # que nous pourrons distinguer le type d'instruments
                        # dans l'analyse et le tracking »). It rides the
                        # card, so `strata.categorical_axes` DISCOVERS it
                        # and every readout reports it without anyone
                        # remembering to ask.
                        #
                        # A SLICE, never a cohort: the R chain keeps
                        # cohorting on the ruleset alone, because splitting
                        # cohorts by class would divide N by the number of
                        # classes — exactly the constraint the instrument
                        # programme exists to relieve. Pooled to
                        # accumulate, sliced to understand.
                        "asset_class": instruments.asset_class(asset),
                        "rr_gross": setup.get("rr_gross"),
                        "grade": setup.get("grade"),
                        # Audit keys (comex round 2): the T4 impulse's
                        # first candle, and the T2/T3 co-fire tag.
                        **({"episode_ts": setup["episode_ts"]}
                           if setup.get("episode_ts") else {}),
                        **({"overlap": setup["overlap"]}
                           if setup.get("overlap") else {})},
            "ruleset": RULESET_ID, "management": dict(MGMT21)}


def scan_once(now_ts: int, *, cards_path, filtered_path,
              send=None, candle_fetcher=None, funding_fetcher=None,
              oi_fetcher=None, smart_poster=None, archive_fetchers=None,
              briefs_dir=None, chain_fetcher=None, cb_fetcher=None,
              hl_fetcher=None, out=print) -> dict:
    """One pass. Returns a summary dict (tests read it; cron logs it).

    `archive_fetchers` is a {asset: fetcher} seam for chantier D's
    archive-only instruments. It exists so tests never reach the network
    — the `oi_fetcher` seam had to be added retroactively for exactly
    that reason (code-review 2026-08-09: every scan_once test call was
    silently hitting the real API), and a new fetch shipping without one
    would repeat it knowingly.
    """
    # `dropped_unwritten` PART DE ZÉRO ET EXISTE TOUJOURS. Sans clé, son
    # absence du log et « aucun échec » sont indistinguables : vert par
    # absence, la classe du 13 août (finding [Q5] de la revue). Sa
    # présence à 0 est la preuve que l'écrivain a tourné.
    summary = {"cards": 0, "witness": 0, "resolved": 0, "smart": 0,
               "archived": 0, "dropped_unwritten": 0}
    seen = _existing_keys([cards_path, filtered_path])
    caches = {}
    for asset in ASSETS:
        # One asset's crash never blocks the next (CLAUDE.md) — nor the
        # resolution loop below (code-review 2026-08-09).
        try:
            candles = refresh_candles(asset, now_ts, fetcher=candle_fetcher)
            # REFUSE TO DETECT ON STALE TAPE (the reference's
            # DataTooOld, 2026-08-13). The smoke has reported cache
            # freshness since this morning and the scan did nothing with
            # it — a three-hour-old cache produced cards on dead tape,
            # in silence. A check wired to no decision watches a defect
            # happen.
            #
            # Placed HERE, before the state build, because the state
            # build's own `continue` fires first on an empty cache and
            # would swallow the refusal — the skip has to be the one
            # that speaks.
            #
            # Skipped and NAMED, never raised: one instrument's silence
            # must not stop the other twelve, which is the rule the
            # asset loop already follows. What must never happen is the
            # third option we had: emitting anyway.
            stale = freshness.reason(asset, candles, now_ts)
            if stale:
                out(stale)
                summary["stale"] = summary.get("stale", 0) + 1
                continue
            funding = refresh_funding(asset, now_ts, fetcher=funding_fetcher)
            perp = refresh_perp(asset, now_ts, fetcher=candle_fetcher)
            oi_rows = refresh_oi(asset, now_ts, fetcher=oi_fetcher)
            caches[asset] = candles
            days: dict = {}
            for c in candles:
                days.setdefault(S.day_of(c["t"]), []).append(c)
            states = build_states21(days, include_weekends=True)
            today = S.day_of(now_ts)
            state = states.get(today)
            if state is None:
                continue
            # LA STRATE WEEK-END (2026-08-23, round weekend-intraday-v1,
            # 4/4). Le drapeau vient de l'état, pas d'un recalcul local :
            # une deuxième implémentation du calendrier divergerait du
            # constructeur à la première évolution.
            weekend = bool(state.get("weekend"))
            day_candles = days.get(today) or []
            day_ctx = day_context(asset, now_ts, briefs_dir=briefs_dir,
                                  chain_fetcher=chain_fetcher,
                                  cb_fetcher=cb_fetcher,
                                  hl_fetcher=hl_fetcher)
            gamma = day_ctx["gamma"]
            gamma_age = day_ctx.get("gamma_age_days")
            gamma_src = day_ctx.get("source")
            # T5's reference: the OBSERVED liquidation zones. They live
            # in the daily state, not the 5m context, so they are grafted
            # on rather than recomputed — one source, no twin.
            for k in ("liq_below_px", "liq_above_px"):
                if day_ctx.get(k) is not None:
                    state[k] = day_ctx[k]
            # POSITIONING, for T6/T7/T8. It lived only in the selection
            # layer until now; the three X-harvested families read it at
            # DETECTION time, causally (`_series_at` takes rows stamped
            # at or before the candle's close and nothing after).
            state["oi_series"] = oi_rows
            # Le drapeau vit à côté de la série, pas dans la tête du
            # lecteur : `hlpos.is_usable` répond pour Hyperliquid, et un
            # book Binance sert un historique continu par construction.
            # LE DRAPEAU DOIT JUGER LA SÉRIE QU'ON LIT, PAS UNE AUTRE.
            # Il ne testait que la continuité des lignes brutes, qui
            # portent TOUJOURS `oi_btc` — jamais la présence de
            # `funding`, que `refresh_funding` filtre ensuite. La série
            # funding pouvait donc tomber sous NEED_STEPS pendant que le
            # drapeau répondait « pas troué » : l'inversion R-05 que ce
            # lot prétend fermer, rouverte pour le seul axe funding
            # (constat [Q2] du gate).
            # LE DRAPEAU JUGE LES LIGNES DÉJÀ SERVIES, pas une troisième
            # lecture du même journal. `refresh_oi` et `refresh_funding`
            # viennent de le lire ; un drapeau qui relit peut diverger de
            # la série qu'il juge dès que l'un des deux chemins change de
            # filtre — la surface jumelle que ce projet paie en boucle
            # (constat [Q6] du gate).
            state["oi_holed"] = positioning_holed(asset, oi_rows, funding,
                                                  now_ts)
            state["funding_series"] = funding
            flow_at = _flow_fn(candles, perp, oi_rows, funding, day_ctx={
                "coinbase_premium_pct": day_ctx["coinbase_premium_pct"]})
            # THE 2.2 LAB (docs/INTRADAY-2.2-SELECTION.md): every trigger
            # journals RAW; its SELECTED twin journals only when the
            # six-axis confluence clears SELECT_MIN — the selection lift
            # is the paired difference, read forward. The null arm is the
            # zero line. ALL witness: nothing publishes before the
            # pre-registered promotion read + Vincent's go.
            # Veto ledger: T4 impulse-pullback joined 2026-08-10 (comex
            # rounds 1-2 + veto pass); its selected twin scores against
            # the MOMENTUM axis mirror — two selection layers, each
            # measured against its own raw arm.
            #
            # t1_sweep_cvd joined 2026-08-11 under its OWN
            # pre-registration (docs/RULESET.md), which is what the
            # doctrine required of any re-entry. The old pooled
            # `t1_sweep` death (#7) was overturned as a measurement
            # fault, not re-argued: `detect_sweep_reclaim` tags each
            # setup grade B (CVD-confirmed) / C, and every 2.2 pass
            # pooled both into one number. Split, B clears 7/7 readable
            # grid cells with EVERY cell net positive (+0.109R to
            # +0.289R) while C clears 0/9. Only B is wired — the family
            # name differs from the dead one on purpose, so nothing can
            # ever mix the confirmed population with the pooled record.
            # T2 absorption is un-vetoed too (6/6 readable) but stays
            # UNWIRED pending its own pre-registration; being killable
            # no longer is not the same as being worth an arm.
            # THE APERTURE (intraday-2.6). Each family is detected
            # TWICE: once at the pre-widening parameters and once at the
            # widened ones. Only the WIDE pass produces cards — the
            # strict pass exists solely to tag which of them would also
            # have fired before, so `strict` makes the old population
            # recoverable at READ time instead of duplicating it as
            # cards. Same mechanism as `sel_score` for SELECT_MIN, and
            # for the same reason: one population read once cannot
            # become two verdicts by accident.
            #
            # `widen` is monotone by construction (a widened signal
            # threshold can only admit more), and a test asserts it on
            # the detectors' own fixtures — without that property the
            # strict arm would not be a SUBSET and the response curve
            # would compare two different populations.
            def _detect(fn, params):
                strict_keys = {aperture.key(s)
                               for s in fn(day_candles, state)}
                out = []
                for s in fn(day_candles, state, aperture.widen(params)):
                    s["strict"] = aperture.key(s) in strict_keys
                    out.append(s)
                return out

            found = []
            # LE WEEK-END N'OFFRE QUE LES FAMILLES DE FLUX. Les cinq
            # familles de session (T1-T5) lisent la structure du jour de
            # bourse — Asia/London/Initial Balance — qui n'existe pas un
            # samedi : les faire tourner ne produirait pas un signal
            # faible mais un signal FABRIQUÉ sur des références vides.
            # T6/T7/T8 ne lisent que le positionnement (audit statique du
            # 2026-08-23, cité dans le doc de consult -answers) : delta
            # taker, OI, funding, clusters de liquidation — tous payés ou
            # observés 7 jours sur 7.
            weekend_families = (_detect(detect_t6_cvd_oi, T6_PARAMS)
                                + _detect(detect_t7_crowded, T7_PARAMS)
                                + _detect(detect_t8_liq_compression,
                                          T8_PARAMS))
            for setup in (weekend_families if weekend else
                          _detect(detect_t3_capitulation, T3_PARAMS)
                          # T2 absorption, WIRED 2026-08-12. It has been
                          # coded and un-vetoed since 2026-08-09 and sat
                          # on the shelf for one reason only: the ~1
                          # wiring per fortnight quota, which Vincent
                          # removed the same day ("pour du paper trade
                          # quel intérêt ?"). The rule was holding a
                          # ready detector out of a starved funnel.
                          #
                          # It is also the family Vincent's own first X
                          # harvest surfaced — "absorption of aggressive
                          # selling while price holds tends to precede a
                          # squeeze", from @Fin_CryptoAce. The mechanism
                          # is the SAME: extreme taker delta pressing
                          # into a level, price refusing to follow.
                          + _detect(detect_t2_absorption, T2_PARAMS)
                          + _detect(detect_t4_pullback, T4_PARAMS)
                          + _detect(detect_t5_liq_sweep, T5_PARAMS)
                          # T1 rides `detect_sweep_reclaim`'s own
                          # parameter set, not a T*_PARAMS dict, so its
                          # aperture opens on A_PARAMS.
                          + _detect(_t1_confirmed, A_PARAMS)
                          # T6/T7/T8 — the first families to reach a
                          # detector THROUGH STAGE 1, harvested from X
                          # on 2026-08-13 from named accounts. Every
                          # earlier family came from a panel
                          # consultation; this is the discovery cycle
                          # closing for the first time.
                          + weekend_families):
                # A venue with no taker split cannot judge a flow
                # family, and running one anyway would not produce a
                # weak signal but a FABRICATED one (delta = -volume on
                # every candle). Skipped, not scored as unfavourable:
                # missing data is not evidence against a setup — that
                # inversion is the false-negative class R-05 closed in
                # the veto.
                axis = axis_gate(setup["family"], asset, day_candles, state)
                if axis:
                    summary[axis] = summary.get(axis, 0) + 1
                    # PHASE 1.1 — LA SEULE VRAIE PERTE DE CAPTURE, ENFIN
                    # JOURNALISÉE (siège CTO, 4 voix sur 4, 2026-08-15).
                    # Le compteur ci-dessus finit en JSON dans cron.log :
                    # il répond « combien » et jamais « où », donc « pas
                    # d'alpha » et « pas de données » restaient
                    # indiscernables. Enregistrement SÉPARÉ, sans R, sans
                    # statut, jamais lu par un calcul de R — une carte à
                    # axes `None` contaminerait les dénominateurs et le
                    # résolveur, ce que trois voix sur quatre ont refusé.
                    if dropped.record(
                            Path(cards_path).parent,
                            ts=setup.get("ts") or now_ts, asset=asset,
                            family=setup["family"], reason=axis,
                            direction=setup.get("direction")) is None:
                        # LE JOURNAL DES REJETS PEUT LUI-MÊME ÉCHOUER,
                        # et il ne doit pas échouer en silence : sans ce
                        # compteur, l'instrument construit pour ne plus
                        # confondre « pas d'alpha » et « pas de données »
                        # porterait exactement ce défaut (constat
                        # [Q1/Q3] du gate). Le compteur part dans le
                        # résumé, donc dans cron.log.
                        summary["dropped_unwritten"] = summary.get(
                            "dropped_unwritten", 0) + 1
                    continue
                flow = flow_at(setup["ts"])
                if weekend:
                    # BRAS BRUT SEULEMENT. La couche de sélection (les
                    # six axes, SELECT_MIN) a été calibrée sur la
                    # population de semaine et son gamma vient du brief
                    # de 06:30 — qui n'existe pas le week-end (le dernier
                    # date du vendredi). Un jumeau « selected » scoré sur
                    # des axes d'un autre régime mesurerait autre chose
                    # en ayant l'air d'une mesure (clause du 2026-08-15).
                    # Les axes candidats restent capturés (probe_axes) :
                    # ce qui n'est pas capturé maintenant ne pourra pas
                    # être mesuré plus tard.
                    found.append((setup, "raw",
                                  f"2.2 raw: {setup['family']}",
                                  {"strict": bool(setup.get("strict")),
                                   "aperture": aperture.WIDEN,
                                   "gamma_regime": gamma,
                                   "probe_axes": probe_axes(
                                       setup, state, day_candles, flow)}))
                    continue
                select_fn = (confluence_momentum
                             if setup["family"] == "t4_pullback"
                             else confluence)
                score, detail = select_fn(setup, state, flow,
                                          candles=day_candles)
                # CHANTIER A′ (docs/RESEARCH-INTEGRITY.md): SELECT_MIN = 4
                # was chosen and never measured, and R-03 makes it
                # unmeasurable by replay — so the threshold is journaled
                # as a RESPONSE CURVE and the forward decides.
                #
                # The panel validated "parallel witness arms at >=3/>=4/
                # >=5". This ships the requirement by a better mechanism
                # than the one it scored: the exact score rides EVERY raw
                # card, so the arms are DERIVED at read time instead of
                # duplicated as cards. Same curve, no card multiplication,
                # no dedupe change, production untouched — and it makes
                # the panel's own condition structurally true rather than
                # promised, since one population read once cannot become
                # three pairwise verdicts by accident.
                #
                # `frontier` marks the band the arms actually differ on
                # (a score of exactly 3 or exactly 4). Fable's sharpest
                # objection was that a pooled N flatters: nested arms
                # share most of their setups, so the real N of the
                # comparison is this band. Marking it at emission means
                # the read cannot quietly report the flattering number.
                # The GAMMA SELECTOR (intraday-2.3): the dealers'
                # hedging regime decides WHICH family the day offers,
                # before any axis is scored. A blocked family still
                # journals its RAW arm — the counterfactual is the whole
                # point, and a selector that erased the setup would make
                # itself unfalsifiable.
                if not family_allowed(setup["family"], gamma):
                    found.append((setup, "raw",
                                  f"2.2 raw: {setup['family']}",
                                  {"strict": bool(setup.get("strict")),
                                   "aperture": aperture.WIDEN,
                                   "gamma_regime": gamma,
                                   "gamma_blocked": True,
                                   "probe_axes": probe_axes(
                                       setup, state, day_candles, flow)}))
                    continue
                miss = unjudgeable(detail)
                selected, refusal, n_judged = select_verdict(score, detail)
                found.append((setup, "raw", f"2.2 raw: {setup['family']}",
                              {# THE APERTURE'S RESPONSE CURVE
                               # (intraday-2.6): true when this setup
                               # ALSO fired at the pre-widening
                               # parameters. It is what keeps the strict
                               # population recoverable — without it the
                               # widening is irreversible in the journal
                               # and "was 30% the right amount" becomes
                               # an argument instead of a read.
                               "strict": bool(setup.get("strict")),
                               "aperture": aperture.WIDEN,
                               "sel_score": score, "sel_axes": detail,
                               "sel_missing": miss,
                               "sel_judged": n_judged,
                               "sel_frontier": is_frontier(score, n_judged),
                               # Candidate axes from the 2026-08-11 panel:
                               # journaled, never scored. The grid is
                               # frozen and four convergent opinions are
                               # not a measurement — but what is not
                               # captured now cannot be measured later.
                               "probe_axes": probe_axes(setup, state,
                                                        day_candles, flow),
                               "gamma_regime": gamma,
                               "gamma_age_days": gamma_age,
                               "gamma_source": gamma_src}))
                if selected:
                    found.append((dict(setup), "selected",
                                  f"2.2 selected: {setup['family']}",
                                  {"strict": bool(setup.get("strict")),
                                   "aperture": aperture.WIDEN,
                                   "score": score, "axes": detail,
                                   "sel_missing": miss,
                                   "sel_judged": n_judged,
                                   "gamma_regime": gamma,
                               "gamma_age_days": gamma_age,
                               "gamma_source": gamma_src}))
            nu = null_setup(today, asset, day_candles)
            if nu is not None:
                found.append((nu, "null", "2.2 null arm", None))
            ts_iso = iso(datetime.fromtimestamp(now_ts, timezone.utc))
            for setup, arm, reason, extra_ctx in found:
                key = (asset, setup["family"], arm, setup["direction"],
                       iso(datetime.fromtimestamp(setup["ts"],
                                                  timezone.utc)))
                if key in seen:
                    continue
                d = _witness_dict(setup, asset, arm=arm)
                if weekend:
                    # Strate hermétique : le ruleset distinct rend le
                    # mélange semaine/week-end impossible par accident
                    # dans chaque lecteur existant (ils cohortent tous
                    # par ruleset). Le bras null du week-end porte le
                    # même tampon — sa ligne zéro appartient à sa strate.
                    d["ruleset"] = weekend_stamp(d["ruleset"])
                # Deux clés additives sur TOUTES les cartes du scan
                # (siège ChatGPT, round weekend-intraday-v1) : le régime
                # calendaire, et l'heure — pour ne jamais confondre
                # « week-end » avec « nuit » au moment de lire.
                d["context"]["weekend"] = weekend
                d["context"]["hour_bucket"] = int(
                    (setup["ts"] % S.DAY_S) // 3600)
                if extra_ctx:
                    d["context"].update(extra_ctx)
                journal_mod.emit_raw(d, ts_iso, filtered_path, reason=reason)
                summary["witness"] += 1
                seen.add(key)
        except Exception as e:  # noqa: BLE001
            out(f"{asset}: scan failed ({type(e).__name__}); continuing")

    try:
        summary["smart"] = archive_smart_money(now_ts, poster=smart_poster,
                                               out=out)
    except Exception as e:  # noqa: BLE001
        out(f"smart-money archive failed ({type(e).__name__}); continuing")

    # Chantier D's archive: capture only, no card, no arm. One failure
    # never touches the traded lab.
    for asset, venue in ARCHIVE_ASSETS:
        try:
            n = archive_instrument(asset, venue, now_ts,
                                   fetcher=archive_fetchers.get(asset)
                                   if archive_fetchers else None)
            summary["archived"] = summary.get("archived", 0) + n
        except Exception as e:  # noqa: BLE001
            out(f"{asset} archive failed ({type(e).__name__}); continuing")

    def _local_fetcher(asset, interval, start_ms, end_ms, poster=None):
        if interval != "5m":
            return []   # never feed 5m data to another interval's walk
        return [c for c in caches.get(asset, [])
                if start_ms // 1000 <= c["t"] and
                c["t"] + S.SPAN_5M <= end_ms // 1000 + S.SPAN_5M]

    for path in (cards_path, filtered_path):
        if not Path(path).exists():
            continue
        events: list = []
        try:
            summary["resolved"] += cards_resolver.run_resolver(
                path, poster=None, now_ts=now_ts, fetcher=_local_fetcher,
                events_out=events,
                # Scope by SEMANTICS, not version string: every at_signal
                # card is the scan's (Binance venue), whatever 2.x stamped
                # it — symmetric with the pipeline's exclusion.
                card_filter=lambda c: (
                    (c.get("management") or {}).get("entry") == "at_signal"
                    # x-setups-1.0 (2026-08-23) : entrée TOUCH, mais la
                    # venue est la nôtre (whitelist Binance 5m locale) —
                    # le pipeline les exclut symétriquement.
                    or c.get("ruleset") == X_SETUPS_RULESET))
        except Exception as e:  # noqa: BLE001
            out(f"scan resolver failed ({type(e).__name__}); continuing")
        if path == cards_path and send is not None:
            for ev in events:
                if ev.get("event") != "resolved":
                    continue
                r = ev.get("r")
                send("🧪 EXPLORATORY card resolved — "
                     f"{ev.get('status')}"
                     + (f" · {r:+.2f}R" if r is not None else "") + ".")
    return summary


def main() -> int:
    now_ts = int(time.time())
    if not in_window(now_ts):
        # The smart-money archive runs 24/7 (2.2 §4, capture-or-lose:
        # HL trades nights and weekends; a window-bound archiver loses
        # unrecoverable rows). Only the detection/resolution lab keeps
        # the weekday window. The 15-minute slot gate lives inside.
        n = archive_smart_money(now_ts)
        if n:
            print(f"scan {datetime.fromtimestamp(now_ts, timezone.utc):%H:%M}"
                  f" smart archive {n} rows (off-window)")
        return 0
    env = dict(os.environ)
    send = None
    token = env.get("OI_TG_TOKEN_AGENT")
    chat = env.get("OI_TG_CHAT_AGENT") or env.get("TELEGRAM_CHAT_ID")
    if token and chat:
        from openinterests.notify.telegram import send_message

        def send(text):  # noqa: F811
            try:
                send_message(token, chat, text)
            except Exception as e:  # noqa: BLE001
                print(f"scan telegram failed ({type(e).__name__})")
    summary = scan_once(now_ts,
                        cards_path=CACHE_DIR / "cards.jsonl",
                        filtered_path=CACHE_DIR / "filtered_cards.jsonl",
                        send=send)
    if any(summary.values()):
        print(f"scan {datetime.fromtimestamp(now_ts, timezone.utc):%H:%M} "
              + json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
