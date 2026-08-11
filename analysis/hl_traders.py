#!/usr/bin/env python3
"""What the best Hyperliquid intraday traders ACTUALLY do — on-chain study.

Vincent, 2026-08-09: *"Regarde ce que font les meilleurs traders intraday
sur Hyperliquid… je pense qu'il y a quelque chose qu'on rate sur les
triggers / la sélection des trades."* Hyperliquid fills are public: this
script reads them instead of asking anyone's opinion.

Method (deterministic, read-only):
  1. Leaderboard → accounts ranked by 30-day ROI with meaningful size.
  2. userFills per account (~2000 most recent) → round-trips
     reconstructed from startPosition (flat→flat, sign flips split).
     Pass --full-history to forward-paginate userFillsByTime instead —
     an account's entire ~2.5-year HL lifetime (probe 2026-08-11: the
     endpoint serves ascending from startTime, page-capped at 2000, not
     "most recent N" — ideal for a longer-horizon read across more of
     HL's own history, though still capped at HL's ~2023-08 mainnet
     start, so no bear-market cycle is reachable this way).
  3. The INTRADAY cohort = traders whose median hold sits in
     [10min, 24h] with ≥10 BTC/ETH/SOL round-trips.
  4. Aggregates: hold times, win rate, profit factor, long/short split,
     scale-in behavior, maker share of entries.
  5. THE JOIN (our question): each BTC entry matched against our Binance
     5m cache — was the entry WITH or AGAINST the 1h momentum? above or
     below the session VWAP? with or against the 5m taker delta? Do the
     WINNING trips differ from the losing ones on those axes?

Runs on the VPS (leaderboard is geo-blocked from the dev container):
  PYTHONPATH=src ./.venv/bin/python analysis/hl_traders.py [--full-history]
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.data.http import get_json, post_json
from openinterests.data.adapters.hyperliquid import HL, LEADERBOARD

COINS = ("BTC", "ETH", "SOL")
MIN_ACCOUNT_USD = 100_000
TOP_N = 150
MIN_TRIPS = 10
HOLD_LO_S, HOLD_HI_S = 600, 24 * 3600
#: 2023-01-01 UTC, pre-mainnet — the earliest an account could have a fill.
GENESIS_MS = 1672531200000


def _month_roi(row: dict) -> float:
    for w in row.get("windowPerformances") or []:
        if isinstance(w, (list, tuple)) and len(w) == 2 and w[0] == "month":
            try:
                return float(w[1].get("roi") or 0)
            except (TypeError, ValueError, AttributeError):
                return 0.0
    return 0.0


def _value(row: dict) -> float:
    try:
        return float(row.get("accountValue") or 0)
    except (TypeError, ValueError):
        return 0.0


def top_accounts(getter=get_json) -> list:
    data = getter(LEADERBOARD)
    rows = data.get("leaderboardRows") if isinstance(data, dict) else data
    rows = [r for r in (rows or [])
            if isinstance(r, dict) and r.get("ethAddress")
            and _value(r) >= MIN_ACCOUNT_USD]
    rows.sort(key=_month_roi, reverse=True)
    return [r["ethAddress"] for r in rows[:TOP_N]]


def full_fills(addr: str, poster=post_json, start_ms: int = GENESIS_MS,
              sleep=None, page_cap: int = 500, max_retries: int = 4) -> list:
    """Every fill for `addr` from HL genesis to now, forward-paginated.

    Probe 2026-08-11 (VPS, job 31488630800): userFillsByTime serves fills
    ASCENDING from `startTime`, page-capped at 2000 — a 7-day window
    returned all 1119 rows up to now, well under the cap, so 2000 is a
    PAGE SIZE, not a "most recent N" window. Walking `startTime =
    last_fill_time + 1` therefore reconstructs an account's entire
    ~2.5-year HL lifetime for free — no need for the paid Requester-Pays
    S3 archive. `main()`'s userFills call only ever saw the last ~2000.

    A first full-history run (2026-08-11, 150 accounts) found ZERO
    intraday traders in 149s — deep multi-page pagination across many
    accounts back-to-back tripped HL's rate limit (429), and the caller's
    bare `except Exception: continue` silently dropped every throttled
    account, not a real null result (instrumented: round_trips() itself
    was fine — 5 and 4 closed trips reconstructed correctly on two test
    accounts). Retry with backoff on 429 specifically; anything else
    still raises immediately (a real failure should not hide as 429).
    """
    out: list = []
    start = start_ms
    _sleep = sleep if sleep is not None else time.sleep
    for _ in range(page_cap):
        page = None
        for attempt in range(max_retries):
            try:
                page = poster(HL, {"type": "userFillsByTime", "user": addr,
                                   "startTime": start}) or []
                break
            except Exception as e:  # noqa: BLE001 — only 429 is retried
                if "429" not in str(e) or attempt == max_retries - 1:
                    raise
                _sleep(2 * 2 ** attempt)  # 2s, 4s, 8s
        if not page:
            break
        out.extend(page)
        if len(page) < 2000:
            break  # short page: nothing left after it
        start = max(f["time"] for f in page) + 1
        if sleep is not None:
            sleep(0.3)
    return out


def round_trips(fills: list) -> list:
    """Flat→flat episodes per coin from the fills' own startPosition."""
    by_coin: dict = {}
    for f in sorted(fills, key=lambda x: x.get("time") or 0):
        if f.get("coin") not in COINS:
            continue
        by_coin.setdefault(f["coin"], []).append(f)
    trips = []
    for coin, rows in by_coin.items():
        cur = None
        for f in rows:
            try:
                start = float(f.get("startPosition") or 0)
                sz = float(f["sz"]) * (1 if f.get("side") == "B" else -1)
                t = int(f["time"]) // 1000
                px = float(f["px"])
            except (TypeError, ValueError, KeyError):
                continue
            after = start + sz
            if cur is None:
                if abs(start) > 1e-12:
                    continue   # mid-trip history truncation: skip to flat
                cur = {"coin": coin, "open_t": t, "dir": "long" if sz > 0
                       else "short", "entry_px": px, "pnl": 0.0, "fees": 0.0,
                       "n_fills": 0, "maker_entries": 0, "entry_fills": 0}
            cur["n_fills"] += 1
            try:
                cur["pnl"] += float(f.get("closedPnl") or 0)
                cur["fees"] += float(f.get("fee") or 0)
            except (TypeError, ValueError):
                pass
            opening = (cur["dir"] == "long") == (sz > 0)
            if opening:
                cur["entry_fills"] += 1
                if not f.get("crossed", True):
                    cur["maker_entries"] += 1
            if abs(after) < 1e-12 or after * (start or after) < 0:
                cur["close_t"] = t
                cur["hold_s"] = t - cur["open_t"]
                cur["net"] = cur["pnl"] - cur["fees"]
                trips.append(cur)
                cur = None if abs(after) < 1e-12 else {
                    "coin": coin, "open_t": t,
                    "dir": "long" if after > 0 else "short", "entry_px": px,
                    "pnl": 0.0, "fees": 0.0, "n_fills": 0,
                    "maker_entries": 0, "entry_fills": 0}
    return trips


#: 30 trailing days of realized PnL, evaluated at each trip's own open —
#: the point-in-time cohort window (2026-08-11).
TRAILING_WINDOW_S = 30 * 86400
MIN_TRAILING_TRIPS = 3


def label_trailing_pnl(trips: list, window_s: int = TRAILING_WINDOW_S,
                       min_trailing_trips: int = MIN_TRAILING_TRIPS) -> list:
    """Point-in-time cohort label per trip, no lookahead.

    Vincent, 2026-08-11: "possible d'étudier... différentes structures de
    marché ?" The leaderboard-ROI split (winners/losers in main()) can
    only ask "how did today's survivors ALWAYS trade" — every trip from
    an account that ends up profitable counts as a winner's trip, even
    the ones from its worst month. This asks a different, lookahead-free
    question: was the account's OWN realized PnL over the `window_s`
    seconds immediately BEFORE this trip opened positive? Only CLOSED
    trips before the trip's own open_t count toward its trailing window
    — a trip can never see its own future or a still-open sibling's.
    Labeled None when there isn't enough trailing history yet to trust
    the label (min_trailing_trips), which is common early in an
    account's life and is why address-seed survivorship (today's
    leaderboard picks which accounts get fetched at all) is NOT solved
    by this — only the within-account regime-conditioning is.
    """
    closed = sorted(trips, key=lambda t: t["close_t"])
    out = []
    for t in sorted(trips, key=lambda t: t["open_t"]):
        window_start = t["open_t"] - window_s
        trailing = [c for c in closed
                   if window_start <= c["close_t"] < t["open_t"]]
        t2 = dict(t)
        if len(trailing) < min_trailing_trips:
            t2["trailing_cohort"] = None
        else:
            t2["trailing_cohort"] = ("winner" if sum(
                c["net"] for c in trailing) > 0 else "loser")
        out.append(t2)
    return out


def load_btc_5m(path=Path("data/binance_5m.jsonl")) -> dict:
    """{t: candle} for the join axes."""
    out = {}
    if not path.exists():
        return out
    for ln in path.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            c = json.loads(ln)
            out[c["t"]] = c
    return out


def entry_axes(trip: dict, candles: dict) -> "dict | None":
    """Momentum / VWAP-side / delta-sign at the entry, from OUR cache."""
    t0 = trip["open_t"] - trip["open_t"] % 300
    c = candles.get(t0)
    if c is None:
        return None
    hist = [candles.get(t0 - i * 300) for i in range(1, 13)]
    if any(h is None for h in hist):
        return None
    mom = c["c"] - hist[-1]["c"]          # 1h momentum
    day0 = t0 - t0 % 86400
    day = [candles.get(day0 + i * 300) for i in range((t0 - day0) // 300 + 1)]
    day = [d for d in day if d]
    pv = sum((d["h"] + d["l"] + d["c"]) / 3 * d["v"] for d in day)
    vol = sum(d["v"] for d in day)
    vwap = pv / vol if vol else None
    delta = 2 * c.get("tb", 0) - c.get("v", 0)
    sign = 1 if trip["dir"] == "long" else -1
    return {"with_momentum": mom * sign > 0,
            "above_vwap": (c["c"] > vwap) if vwap else None,
            "with_delta": delta * sign > 0}


def fmt_pct(n, d):
    return f"{100 * n / d:.0f}%" if d else "n/a"


def main(full_history: "bool | None" = None) -> int:
    if full_history is None:
        full_history = "--full-history" in sys.argv[1:]
    t_start = time.time()
    addrs = top_accounts()
    span = "full HL lifetime (paginated)" if full_history else "last ~2000 fills"
    print(f"# HL top-trader study — {len(addrs)} accounts "
          f"(>=${MIN_ACCOUNT_USD // 1000}k, ranked by 30d ROI) — {span}")
    candles = load_btc_5m()
    scalpers = []
    skipped_errors = 0
    for addr in addrs:
        try:
            if full_history:
                fills = full_fills(addr, sleep=time.sleep)
            else:
                fills = post_json(HL, {"type": "userFills", "user": addr,
                                       "aggregateByTime": True})
        except Exception as e:  # noqa: BLE001
            # A run 2026-08-11 silently dropped every 429-throttled account
            # this way (retried inside full_fills now, but stay visible for
            # whatever still slips through — a swallowed error and a real
            # null result must never look the same in the output).
            skipped_errors += 1
            print(f"  ! {addr[:10]} skipped: {type(e).__name__}: {str(e)[:100]}")
            continue
        finally:
            # ALWAYS pace between accounts, not only on a qualifying scalper
            # — the prior placement let every filtered-out account fire
            # back-to-back, which is exactly the burst that tripped HL's
            # rate limit under --full-history's heavier per-account cost.
            time.sleep(0.15)
        trips = [t for t in round_trips(fills or []) if "hold_s" in t]
        if len(trips) < MIN_TRIPS:
            continue
        med_hold = statistics.median(t["hold_s"] for t in trips)
        if not HOLD_LO_S <= med_hold <= HOLD_HI_S:
            continue
        scalpers.append({"addr": addr, "trips": trips, "med_hold": med_hold,
                         "net": sum(t["net"] for t in trips)})
    if skipped_errors:
        print(f"({skipped_errors} account(s) skipped on fetch error)\n")
    # v2 (first pass: the top-ROI accounts' visible intraday perp legs
    # LOSE — their ROI lives in long holds or hedges): select directly on
    # PROFITABLE intraday behavior, and keep the losers as the contrast
    # group. Survivorship is acknowledged — this generates PRIORS for
    # forward testing, never proof.
    winners = [c for c in scalpers if c["net"] > 0]
    losers = [c for c in scalpers if c["net"] <= 0]
    print(f"intraday traders found: {len(scalpers)} "
          f"({len(winners)} PROFITABLE / {len(losers)} losing)\n")
    for c in sorted(winners, key=lambda x: -x["net"])[:10]:
        w = sum(1 for t in c["trips"] if t["net"] > 0)
        print(f"  {c['addr'][:8]}… n={len(c['trips'])} · "
              f"net {c['net']:+,.0f}$ · win {100*w//len(c['trips'])}% · "
              f"med hold {c['med_hold']//60}min")
    for label, group in (("PROFITABLE scalpers", winners),
                         ("losing scalpers (contrast)", losers)):
        trips_g = [t for c in group for t in c["trips"]]
        if not trips_g:
            continue
        print(f"\n## {label} — behavior")
        _behavior(trips_g, candles)
    # Point-in-time cohorts (2026-08-11): pool every scalper account's
    # trips (winners AND losers — the account-level label above is what
    # we're trying to get past) and re-slice by each trip's OWN trailing
    # 30d record instead of by which account it belongs to. No lookahead;
    # still seeded from today's leaderboard.
    all_scalper_trips = [t for c in scalpers for t in c["trips"]]
    if all_scalper_trips:
        labeled = label_trailing_pnl(all_scalper_trips)
        for cohort in ("winner", "loser"):
            trips_g = [t for t in labeled if t["trailing_cohort"] == cohort]
            if not trips_g:
                continue
            print(f"\n## Point-in-time trailing-30d {cohort}s — behavior")
            _behavior(trips_g, candles)
        unlabeled = sum(1 for t in labeled if t["trailing_cohort"] is None)
        print(f"\n(point-in-time: {len(labeled) - unlabeled}/{len(labeled)} "
              f"trips labeled, {unlabeled} too early in their account's "
              f"history for a trailing read)")
    # The smart-money watchlist (2.2 §4): the profitable cohort's
    # addresses, consumed by the scan's 15-minute position archiver.
    # Re-running this study refreshes it (weekly probe, or on demand).
    try:
        Path("data").mkdir(exist_ok=True)
        (Path("data") / "hl_watchlist.json").write_text(json.dumps(
            {"ts": int(time.time()),
             "addrs": [c["addr"] for c in
                       sorted(winners, key=lambda x: -x["net"])]},
            sort_keys=True) + "\n", encoding="utf-8")
        print(f"\nwatchlist written: {len(winners)} addrs")
    except OSError as e:
        print(f"watchlist write failed ({type(e).__name__})")
    all_trips = [t for c in winners for t in c["trips"]]
    print(f"\n({time.time() - t_start:.0f}s)")
    return 0


def _behavior(all_trips: list, candles: dict) -> None:
    wins = [t for t in all_trips if t["net"] > 0]
    gains = sum(t["net"] for t in wins)
    losses = -sum(t["net"] for t in all_trips if t["net"] <= 0)
    holds = sorted(t["hold_s"] for t in all_trips)
    print(f"- round-trips: {len(all_trips)} on {'/'.join(COINS)} · "
          f"win rate {fmt_pct(len(wins), len(all_trips))} · "
          f"profit factor {gains / losses if losses else float('inf'):.2f}")
    print(f"- hold: p25 {holds[len(holds)//4]//60}min · "
          f"med {holds[len(holds)//2]//60}min · "
          f"p75 {holds[3*len(holds)//4]//60}min")
    longs = sum(1 for t in all_trips if t["dir"] == "long")
    print(f"- direction: {fmt_pct(longs, len(all_trips))} long · "
          f"scale-ins avg {statistics.mean(t['entry_fills'] for t in all_trips):.1f} "
          "entry fills/trip")
    maker = sum(t["maker_entries"] for t in all_trips)
    entries = sum(t["entry_fills"] for t in all_trips)
    print(f"- MAKER share of entry fills: {fmt_pct(maker, entries)}")
    hours: dict = {}
    for t in all_trips:
        hours[(t["open_t"] // 3600) % 24] = hours.get(
            (t["open_t"] // 3600) % 24, 0) + 1
    top_hours = sorted(hours.items(), key=lambda kv: -kv[1])[:6]
    print("- entry hours (UTC, top 6): "
          + ", ".join(f"{h:02d}h x{n}" for h, n in top_hours))
    btc = [t for t in all_trips if t["coin"] == "BTC"]
    joined = [(t, entry_axes(t, candles)) for t in btc]
    joined = [(t, a) for t, a in joined if a]
    if joined:
        print(f"\n## The join — {len(joined)} BTC entries vs our 5m axes")
        for key, label in (("with_momentum", "WITH the 1h momentum"),
                           ("with_delta", "WITH the 5m taker delta"),
                           ("above_vwap", "above session VWAP")):
            yes = [(t, a) for t, a in joined if a[key] is True]
            no = [(t, a) for t, a in joined if a[key] is False]
            wy = sum(1 for t, _ in yes if t["net"] > 0)
            wn = sum(1 for t, _ in no if t["net"] > 0)
            py = sum(t["net"] for t, _ in yes)
            pn = sum(t["net"] for t, _ in no)
            print(f"- {label}: {fmt_pct(len(yes), len(joined))} of entries · "
                  f"win {fmt_pct(wy, len(yes))} (pnl {py:+,.0f}$) vs "
                  f"opposite win {fmt_pct(wn, len(no))} (pnl {pn:+,.0f}$)")


if __name__ == "__main__":
    raise SystemExit(main())
