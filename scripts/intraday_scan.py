#!/usr/bin/env python3
"""Intraday-2.1/2.2 detection runner — $0 cron, no LLM anywhere.

docs/INTRADAY-2.1-LAUNCH.md and docs/INTRADAY-2.2-SELECTION.md (Vincent's
go, 2026-08-09: "Go sur les 3") are the pre-registrations. Every 5
minutes on the VPS (window-guarded, exits in milliseconds outside it)
this script:

  1. tops up the per-symbol Binance 5m spot + perp + funding caches
     (incremental) and the once-per-day funding/OI/L-S positioning
     snapshot (openinterests.intraday.positioning);
  2. rebuilds today's session context with the SAME builders the gate
     replayed (openinterests.intraday.context — one implementation);
  3. runs 2.1's witness detectors (absorption / vwap-causal / funding@95
     demoted / funding@92) and 2.2's two triggers (T1 sweep-reclaim, T3
     capitulation fade — openinterests.intraday.detect22), each scored
     against the six-axis confluence (openinterests.intraday.selection22)
     and journaled in RAW + SELECTED pairs, plus a NULL arm per
     (asset, family, day) when a raw setup fired;
  4. everything here is WITNESS — nothing publishes to the agent bot,
     the funding_fade candidate slot stays empty (2026-08-09 pivot) and
     2.2 has no candidate slot yet (needs a pre-registered promotion read
     at pooled N>=40 and Vincent's explicit go);
  5. enforces the 90s staleness SLA on any FUTURE candidate slot, one
     card per family/direction/day, resolves open 2.1 cards from the
     local Binance cache and posts 3-line post-mortems (2.2 arms resolve
     in BULK at the eventual read, via intraday.replay.walk on the
     archived candle caches — no live per-card resolution needed for a
     witness-only arm);
  6. polls the smart-money archiver (openinterests.intraday.smart_money,
     internally throttled to ~15min) — archive-only, no confluence entry
     until its own ablation on forward fills.

Windows (UTC): 07:00-21:00 weekdays for the session families, plus
23:40-00:40 for the 00:00 funding event. Everything else: instant exit.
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
from openinterests.cards.schema import (
    CardSource, EntryZone, SetupCard, iso, new_card_id,
)
from openinterests.intraday import session as S
from openinterests.intraday import smart_money
from openinterests.intraday.context import build_states21, funding_ctx_for
from openinterests.intraday.detect21 import (
    F4_PARAMS, detect_absorption, detect_funding_fade, detect_vwap_break,
)
from openinterests.intraday.detect22 import FAMILIES22
from openinterests.intraday.positioning import daily_positioning_snapshot
from openinterests.intraday.selection22 import (
    confluence_score, null_entry, price_null_entry,
)

from datetime import datetime, timezone

RULESET_ID = "intraday-2.1"
RULESET22_ID = "intraday-2.2"
#: The hashed management: fill at the signal close, resolve on 5m, no
#: BE, no scratch (the assumption audit removed the overlay; BE/scratch
#: are virtual arms computed at readout from the raw excursions).
MGMT21 = {"entry": "at_signal", "interval": "5m"}
SLA_S = 90          # a signal older than this at emission time is stale
LEXICON = "0.6"
MODEL_ID = "detector-2.1"   # no LLM: the model field names the machine
MODEL22_ID = "detector-2.2"
ASSETS = ("BTC", "ETH")
CACHE_DIR = Path("data")
DAYS_KEPT = 45      # enough for the 28-day state warmup + margin
#: The pre-signal window the confluence score reads (causal: candles
#: strictly BEFORE the setup's own signal candle).
CONFLUENCE_WINDOW_CANDLES = 12   # 1h at 5m


def _sym(asset: str) -> str:
    return f"{asset}USDT"


def cache_path(asset: str) -> Path:
    # The scan owns its OWN cache files (code-review 2026-08-09): the
    # gate's 200-day history cache stays untouched, and the scan's files
    # can be trimmed to DAYS_KEPT without eating the gate's replay depth.
    return CACHE_DIR / f"scan_5m_{asset}.jsonl"


def perp_cache_path(asset: str) -> Path:
    # 2.2's perp-CVD confluence axis needs futures taker flow — the
    # existing scan_5m_ cache is SPOT (2.1's own detection venue), a
    # separate file so neither cache's incremental top-up logic touches
    # the other's history.
    return CACHE_DIR / f"scan_5m_perp_{asset}.jsonl"


def in_window(now_ts: int) -> bool:
    if not S.is_weekday(S.day_of(now_ts)) \
            and not S.is_weekday(S.day_of(now_ts + 1200)):
        return False
    t = now_ts % S.DAY_S
    return (7 * 3600 <= t < 21 * 3600) or t >= 85200 or t < 2400


def _refresh_candles(path: Path, asset: str, now_ts: int, market: str,
                     fetcher=None) -> list:
    """Incremental 5m top-up for one venue; returns the cache's candles
    (last DAYS_KEPT days). Same pagination-hole guard as the gate's
    fetch."""
    from openinterests.data.adapters.binance import fetch_candles
    fetcher = fetcher or fetch_candles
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
                            symbol=_sym(asset), market=market)
            # Binance serves the IN-PROGRESS kline when endTime is now;
            # caching it would freeze a ~30s stub forever (the resume
            # logic never re-fetches a cached t) and let detection fire
            # on closes that never printed (code-review 2026-08-09).
            chunk = [c for c in chunk if c["t"] + S.SPAN_5M <= now_ts]
            if not chunk:
                break
            for c in chunk:
                if c["t"] <= last:
                    continue
                row = {"t": c["t"], "o": c["o"], "h": c["h"], "l": c["l"],
                       "c": c["c"], "v": c["vb"] + c["vs"], "tb": c["vb"]}
                f.write(json.dumps(row, sort_keys=True) + "\n")
                rows.append(row)
            last = chunk[-1]["t"]
            frm = last + S.SPAN_5M
    cutoff = now_ts - DAYS_KEPT * S.DAY_S
    keep = sorted((r for r in rows if r["t"] >= cutoff),
                  key=lambda r: r["t"])
    # Bounded on disk too: rewrite once the file carries ~15 days of
    # dead weight (append-only otherwise — the rewrite is rare).
    if len(rows) > len(keep) + 15 * 288:
        path.write_text("\n".join(json.dumps(r, sort_keys=True)
                                  for r in keep) + "\n", encoding="utf-8")
    return keep


def refresh_candles(asset: str, now_ts: int, fetcher=None) -> list:
    """The SPOT 5m cache — 2.1's own detection venue."""
    return _refresh_candles(cache_path(asset), asset, now_ts, "spot",
                            fetcher=fetcher)


def refresh_perp_candles(asset: str, now_ts: int, fetcher=None) -> list:
    """The PERP 5m cache — 2.2's perp-CVD confluence axis; funding itself
    is a futures-only quantity, so a real "spot vs perp" divergence needs
    both venues' own taker flow, not one cache read twice."""
    return _refresh_candles(perp_cache_path(asset), asset, now_ts, "fapi",
                            fetcher=fetcher)


def refresh_funding(asset: str, now_ts: int, fetcher=None) -> list:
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


def _existing_keys(paths: list) -> set:
    """(asset, family, direction, day) for every card already journaled —
    the one-per-family-per-direction-per-day cap, across both arms."""
    out = set()
    for path in paths:
        for ev in journal_mod.load_events(path):
            if ev.get("event") != "emitted":
                continue
            c = ev.get("card") or {}
            ctx = c.get("context") or {}
            if not ctx.get("family"):
                continue
            day = S.day_of(int(datetime.strptime(
                c["created_at"], "%Y-%m-%dT%H:%M:%SZ")
                .replace(tzinfo=timezone.utc).timestamp()))
            out.add((c.get("asset"), ctx["family"], c.get("direction"), day))
    return out


def _card_from_setup(setup: dict, asset: str, arm: str) -> SetupCard:
    """Candidate cards go through the validated schema (funding_fade's 4h
    horizon sits exactly on the intraday floor)."""
    expiry_ts = setup.get("expiry_ts") or (setup["ts"] + 4 * 3600)
    return SetupCard(
        card_id=new_card_id(),
        created_at=iso(datetime.fromtimestamp(setup["ts"], timezone.utc)),
        source=CardSource(brief_id=f"scan-{RULESET_ID}",
                         brief_hash="0" * 64, lexicon_version=LEXICON,
                         model_id=MODEL_ID),
        asset=asset, timeframe="intraday", direction=setup["direction"],
        entry_zone=EntryZone(min=setup["entry"], max=setup["entry"]),
        invalidation=round(setup["stop"], 2),
        targets=[round(setup["target"], 2)],
        horizon_expiry=iso(datetime.fromtimestamp(expiry_ts, timezone.utc)),
        confidence="low",   # exploratory by construction
        context={"family": setup["family"], "arm": arm,
                 "rr_gross": setup.get("rr_gross"),
                 "grade": setup.get("grade")},
        ruleset=RULESET_ID, management=dict(MGMT21))


def _witness_dict(setup: dict, asset: str) -> dict:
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
            "context": {"family": setup["family"], "arm": "witness",
                        "rr_gross": setup.get("rr_gross"),
                        "grade": setup.get("grade")},
            "ruleset": RULESET_ID, "management": dict(MGMT21)}


def _witness22_dict(setup: dict, asset: str, arm: str,
                    score: "dict | None" = None) -> dict:
    """A 2.2 raw/selected/null entry — unmanaged by design (comex: "BE/
    scratch as virtual arms"), so `management` is empty rather than
    borrowed from 2.1's at-signal shape. Resolved in BULK later via
    `intraday.replay.walk` on the archived candle caches, not live
    per-card here — a witness-only arm needs no post-mortem send()."""
    return {"card_id": new_card_id(),
            "created_at": iso(datetime.fromtimestamp(setup["ts"],
                                                     timezone.utc)),
            "source": {"brief_id": f"scan-{RULESET22_ID}",
                       "brief_hash": "0" * 64,
                       "lexicon_version": LEXICON, "model_id": MODEL22_ID},
            "asset": asset, "timeframe": "intraday",
            "direction": setup["direction"],
            "entry_zone": {"min": setup["entry"], "max": setup["entry"]},
            "invalidation": round(setup["stop"], 2),
            "targets": [round(setup["target"], 2)],
            "horizon_expiry": iso(datetime.fromtimestamp(setup["expiry_ts"],
                                                         timezone.utc)),
            "confidence": "low", "status": "open",
            "context": {"family": setup["family"], "arm": arm,
                        "rr_gross": setup.get("rr_gross"),
                        "confluence": score},
            "ruleset": RULESET22_ID, "management": None}


def scan_once(now_ts: int, *, cards_path, filtered_path,
              send=None, candle_fetcher=None, funding_fetcher=None,
              perp_fetcher=None, oi_fetcher=None, ls_fetcher=None,
              smart_getter=None, smart_poster=None,
              out=print) -> dict:
    """One pass. Returns a summary dict (tests read it; cron logs it)."""
    summary = {"cards": 0, "witness": 0, "resolved": 0, "skipped_stale": 0,
              "raw22": 0, "selected22": 0, "null22": 0}
    seen = _existing_keys([cards_path, filtered_path])
    caches = {}
    for asset in ASSETS:
        # One asset's crash never blocks the next (CLAUDE.md) — nor the
        # resolution loop below (code-review 2026-08-09).
        try:
            candles = refresh_candles(asset, now_ts, fetcher=candle_fetcher)
            funding = refresh_funding(asset, now_ts, fetcher=funding_fetcher)
            caches[asset] = candles
            days: dict = {}
            for c in candles:
                days.setdefault(S.day_of(c["t"]), []).append(c)
            states = build_states21(days)
            today = S.day_of(now_ts)
            state = states.get(today)
            if state is None:
                continue
            day_candles = days.get(today) or []
            found = []
            # ALL ARMS WITNESS (2026-08-09, Vincent: "le funding rate est
            # l'indicateur le moins fiable… je veux qu'on revoit
            # l'expérience"): the candidate slot is EMPTY until the
            # selection-first proposal (HL top-trader study + panel
            # validation) replaces it. Everything still journals — the
            # measurement never stops, only the publication.
            fctx95 = funding_ctx_for(today, funding, 95)
            for setup in detect_funding_fade(day_candles, state,
                                             funding=fctx95):
                found.append((setup, "witness",
                              "2.1 witness: funding@95 (demoted)"))
            fctx92 = funding_ctx_for(today, funding, 92)
            for setup in detect_funding_fade(day_candles, state,
                                             funding=fctx92,
                                             params={"fund_pct": 92}):
                found.append((setup, "witness", "2.1 witness: funding@92"))
            for setup in detect_absorption(day_candles, state):
                found.append((setup, "witness",
                              "2.1 witness: absorption-unmanaged"))
            for setup in detect_vwap_break(day_candles, state):
                found.append((setup, "witness", "2.1 witness: vwap-causal"))
            for setup, arm, reason in found:
                key = (asset, setup["family"], setup["direction"], today)
                if key in seen:
                    continue
                if arm == "candidate" and now_ts - setup["ts"] > SLA_S:
                    # The staleness SLA (comex): a candidate signal we
                    # could not act on in time is NO signal — but the
                    # miss is measured, in the witness arm.
                    summary["skipped_stale"] += 1
                    arm, reason = "witness", "2.1 witness: stale (SLA)"
                ts_iso = iso(datetime.fromtimestamp(now_ts, timezone.utc))
                if arm == "candidate":
                    card = _card_from_setup(setup, asset, arm)
                    journal_mod.emit_event(card, ts_iso, cards_path)
                    summary["cards"] += 1
                    out(f"card: {asset} {setup['family']} "
                        f"{setup['direction']} @ {setup['entry']}")
                    if send is not None:
                        send("🧪 EXPLORATORY — intraday-2.1 forward "
                             "experiment\n"
                             f"{setup['family']} {setup['direction'].upper()}"
                             f" {asset} @ {setup['entry']:,.10g} · "
                             f"TP {setup['target']:,.10g} · "
                             f"SL {setup['stop']:,.10g} · expiry +4h.\n"
                             "Candidate card: counts toward N=30, "
                             "proves nothing yet.")
                else:
                    journal_mod.emit_raw(_witness_dict(setup, asset),
                                         ts_iso, filtered_path,
                                         reason=reason)
                    summary["witness"] += 1
                seen.add(key)

            # intraday-2.2 forward lab (Vincent's go, 2026-08-09): T1/T3,
            # each in a raw + selected pair, plus one null arm per family
            # that fired today. ALL WITNESS — no candidate slot exists yet.
            perp_candles = refresh_perp_candles(asset, now_ts,
                                                fetcher=perp_fetcher)
            perp_days: dict = {}
            for c in perp_candles:
                perp_days.setdefault(S.day_of(c["t"]), []).append(c)
            perp_day_candles = perp_days.get(today) or []
            snapshot = daily_positioning_snapshot(
                asset, now_ts, funding, oi_fetcher=oi_fetcher,
                ls_fetcher=ls_fetcher,
                cache_path=CACHE_DIR / f".positioning_{asset}.json")
            ts_iso = iso(datetime.fromtimestamp(now_ts, timezone.utc))
            for family, (detect_fn, _params) in FAMILIES22.items():
                ref_setup = None   # the FIRST fresh setup this pass, for
                # the null arm's geometry below — never the loop's last
                # value: a family firing BOTH directions the same day
                # must not let one direction's stop%/RR silently stand in
                # for the other's (code-review 2026-08-09).
                for setup in detect_fn(day_candles, state):
                    key = (asset, family, setup["direction"], today)
                    if key in seen:
                        continue
                    if ref_setup is None:
                        ref_setup = setup
                    w_perp = [c for c in perp_day_candles
                             if setup["ts"] - CONFLUENCE_WINDOW_CANDLES
                             * S.SPAN_5M <= c["t"] < setup["ts"]]
                    w_spot = [c for c in day_candles
                             if setup["ts"] - CONFLUENCE_WINDOW_CANDLES
                             * S.SPAN_5M <= c["t"] < setup["ts"]]
                    score = confluence_score(
                        setup, state, window_candles_perp=w_perp,
                        window_candles_spot=w_spot,
                        funding_pctile=snapshot.get("funding_pctile"),
                        oi_pctile=snapshot.get("oi_pctile"),
                        ls_pctile=snapshot.get("ls_pctile"))
                    journal_mod.emit_raw(
                        _witness22_dict(setup, asset, "raw", score),
                        ts_iso, filtered_path,
                        reason=f"2.2 {family} raw")
                    summary["raw22"] += 1
                    if score["selected"]:
                        journal_mod.emit_raw(
                            _witness22_dict(setup, asset, "selected", score),
                            ts_iso, filtered_path,
                            reason=f"2.2 {family} selected")
                        summary["selected22"] += 1
                    seen.add(key)
                if ref_setup is not None:
                    # Deterministic (hash of day/asset/family): the SAME
                    # direction every pass, so the dedupe key below matches
                    # what `_existing_keys` reconstructs from the journaled
                    # card's own `direction` field on the next pass — a
                    # sentinel like `None` there would never match a real
                    # direction on reload and re-fire the null arm forever.
                    null_setup = null_entry(today, asset, family, ref_setup)
                    null_key = (asset, f"{family}_null",
                               null_setup["direction"], today)
                    if null_key not in seen:
                        priced = price_null_entry(null_setup, day_candles)
                        if priced is not None:
                            journal_mod.emit_raw(
                                _witness22_dict(priced, asset, "null"),
                                ts_iso, filtered_path,
                                reason=f"2.2 {family} null")
                            summary["null22"] += 1
                        seen.add(null_key)
        except Exception as e:  # noqa: BLE001
            out(f"{asset}: scan failed ({type(e).__name__}); continuing")

    # Smart-money archiver: once per PASS, not per asset — its own
    # internal ~15min cooldown (smart_money.maybe_archive) means a
    # per-asset call would just no-op the second time within the same
    # pass, but the poll itself covers every tracked coin already.
    try:
        smart_money.maybe_archive(
            now_ts, getter=smart_getter, poster=smart_poster,
            last_poll_path=CACHE_DIR / ".hl_smart-last-poll",
            snapshot_path=CACHE_DIR / "hl_smart.jsonl",
            accounts_cache=CACHE_DIR / "hl_smart_accounts.json")
    except Exception as e:  # noqa: BLE001 — archiving never blocks detection
        out(f"smart-money archive failed ({type(e).__name__}); continuing")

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
                card_filter=lambda c: c.get("ruleset") == RULESET_ID)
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
