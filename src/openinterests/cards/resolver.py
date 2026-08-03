"""Card resolver (SPEC §5): pure state machine over candles + HL candle fetch.

open -> no_fill | invalidated | target_hit | expired

Design constraints, in order:
- DETERMINISM: `resolve_card(card, candles)` is a pure function — replaying it
  on the same candles produces the same transitions (acceptance criterion).
  Cron frequency therefore only affects latency, never outcomes.
- CONSERVATISM: entry_ref is the worst bound of the zone for the direction
  (long -> zone.max, short -> zone.min), and whenever invalidation and target
  (or fill and invalidation) fall inside the SAME candle's range, the card
  resolves `invalidated` — candle granularity cannot prove the favorable
  ordering, so the unfavorable one is assumed (SPEC §5.6).
"""
from __future__ import annotations

from datetime import datetime, timezone

from openinterests.cards.schema import parse_iso
from openinterests.cards import journal as journal_mod
from openinterests.data.http import post_json

HL = "https://api.hyperliquid.xyz/info"
#: Resolution granularity by timeframe (SPEC §5) — both verified available on
#: the Hyperliquid Info API candleSnapshot endpoint (1m..1M; ~5000 candles max
#: per request, enough for 7 days of 1h or 24h of 5m).
INTERVAL = {"swing": "1h", "intraday": "5m"}
_SPAN_S = {"1h": 3600, "5m": 300}


def fetch_hl_candles(coin: str, interval: str, start_ms: int, end_ms: int,
                     *, poster=post_json) -> list:
    """candleSnapshot -> [{'t': open_s, 'o','h','l','c'}] sorted by t."""
    data = poster(HL, {"type": "candleSnapshot",
                       "req": {"coin": coin, "interval": interval,
                               "startTime": int(start_ms), "endTime": int(end_ms)}})
    out = []
    for c in data or []:
        out.append({"t": int(c["t"]) // 1000, "o": float(c["o"]), "h": float(c["h"]),
                    "l": float(c["l"]), "c": float(c["c"])})
    out.sort(key=lambda c: c["t"])
    return out


def _touches(candle: dict, price: float) -> bool:
    return candle["l"] <= price <= candle["h"]


def resolve_card(card: dict, candles: list, now_ts: int) -> list:
    """Pure transition computation. Returns journal events (possibly empty).

    Only candles FULLY CLOSED (t + span <= now_ts) and inside
    [created_at, horizon_expiry) are considered. Events carry no wall-clock
    randomness: their ts fields derive from candle times / expiry only.
    """
    interval = INTERVAL.get(card["timeframe"], "1h")
    span = _SPAN_S[interval]
    created = parse_iso(card["created_at"]).timestamp()
    expiry = parse_iso(card["horizon_expiry"]).timestamp()
    cid = card["card_id"]

    if card["direction"] == "flat":
        if now_ts >= expiry:
            return [{"event": "resolved", "card_id": cid, "status": "expired",
                     "ts": card["horizon_expiry"], "entry_ref": None,
                     "exit_price": None, "r": 0.0}]
        return []

    zone = card["entry_zone"]
    inv = card["invalidation"]
    target = min(card["targets"]) if card["direction"] == "long" else max(card["targets"])
    sign = 1.0 if card["direction"] == "long" else -1.0
    # Conservative entry: the worst bound of the zone for the direction.
    entry_ref = zone["max"] if card["direction"] == "long" else zone["min"]

    usable = [c for c in candles
              if created <= c["t"] and c["t"] + span <= min(expiry, now_ts)]

    def _r(exit_price: float) -> float:
        return round(sign * (exit_price - entry_ref) / abs(entry_ref - inv), 4)

    # MFE/MAE (added 2026-07-30): the excursion bounds the cohort analysis
    # needs to price scale-outs/runners (was there more than the target?) and
    # retest entries (how far did price breathe against the fill?). Same
    # conservatism as SPEC §5.6 at candle granularity: the FILL candle
    # contributes only its adverse extreme (its favorable side may pre-date
    # the fill), the EXIT candle contributes only the exit price (ordering
    # inside it is unprovable) — MFE is never overstated, MAE never understated.
    mfe = mae = None

    def _acc(fav=None, adv=None):
        nonlocal mfe, mae
        if fav is not None:
            r = _r(fav)
            mfe = r if mfe is None else max(mfe, r)
        if adv is not None:
            r = _r(adv)
            mae = r if mae is None else min(mae, r)

    def _resolved(status: str, ts: str, exit_price: float) -> dict:
        r = _r(exit_price)
        return {"event": "resolved", "card_id": cid, "status": status, "ts": ts,
                "entry_ref": entry_ref, "exit_price": exit_price, "r": r,
                "mfe_r": r if mfe is None else max(mfe, r),
                "mae_r": r if mae is None else min(mae, r)}

    filled_ts = None
    events: list = []
    for c in usable:
        if filled_ts is None:
            if c["l"] <= zone["max"] and c["h"] >= zone["min"]:
                filled_ts = c["t"] + span
                events.append({"event": "filled", "card_id": cid,
                               "ts": iso_from_epoch(filled_ts), "entry_ref": entry_ref})
                # Same-candle rule at fill time: candle granularity cannot
                # prove fill happened before the adverse move -> conservative.
                if _touches(c, inv):
                    events.append(_resolved("invalidated", iso_from_epoch(filled_ts), inv))
                    return events
                if _touches(c, target):
                    # Fill and target in one candle but NOT invalidation: the
                    # favorable ordering is still unproven for the target, yet
                    # no adverse level was touched — resolve target_hit.
                    events.append(_resolved("target_hit", iso_from_epoch(filled_ts), target))
                    return events
                _acc(adv=c["l"] if sign > 0 else c["h"])
            continue
        hit_inv = _touches(c, inv)
        hit_tgt = _touches(c, target)
        end = c["t"] + span
        if hit_inv:  # same-candle rule (SPEC §5.6): invalidated wins over target
            events.append(_resolved("invalidated", iso_from_epoch(end), inv))
            return events
        if hit_tgt:
            events.append(_resolved("target_hit", iso_from_epoch(end), target))
            return events
        _acc(fav=c["h"] if sign > 0 else c["l"],
             adv=c["l"] if sign > 0 else c["h"])

    # No terminal level hit: expire once the horizon is fully past.
    if now_ts >= expiry:
        if filled_ts is None:
            events.append({"event": "resolved", "card_id": cid, "status": "no_fill",
                           "ts": card["horizon_expiry"], "entry_ref": None,
                           "exit_price": None, "r": None})
        else:
            last_close = usable[-1]["c"] if usable else entry_ref
            events.append(_resolved("expired", card["horizon_expiry"], last_close))
    return events


def iso_from_epoch(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_resolver(journal_path, *, poster=post_json, now_ts: int,
                 fetcher=fetch_hl_candles, events_out: "list | None" = None) -> int:
    """Resolve every open card in the journal. Returns the number of new events.

    Already-journaled fill events are not duplicated (resolve_card recomputes
    the full history deterministically; only unseen events are appended).
    `events_out`, when given, collects the newly appended events — the
    caller notifies the reader per resolution (reader UX, 2026-08-02).
    """
    events = journal_mod.load_events(journal_path)
    state = journal_mod.cards_state(events)
    seen = {(ev.get("card_id"), ev.get("event")) for ev in events}
    appended = 0
    for cid, st in state.items():
        if st["status"] in ("no_fill", "invalidated", "target_hit", "expired"):
            continue
        card = st["card"]
        if card["direction"] == "flat":
            candles: list = []
        else:
            start_ms = int(parse_iso(card["created_at"]).timestamp() * 1000)
            end_ms = int(min(parse_iso(card["horizon_expiry"]).timestamp(),
                             now_ts) * 1000)
            candles = fetcher(card["asset"], INTERVAL.get(card["timeframe"], "1h"),
                              start_ms, end_ms, poster=poster)
            if not candles:
                # A 200 with an empty candle window is a DATA GAP, not
                # evidence: it cannot prove no_fill (audit 2026-08-03 — an
                # empty response at expiry used to rewrite a filled card to
                # no_fill, deleting a real outcome from the cohort). Defer;
                # the next cron retries.
                continue
        for ev in resolve_card(card, candles, now_ts):
            if (ev["card_id"], ev["event"]) in seen:
                continue
            if (ev["event"] == "resolved" and ev.get("status") == "no_fill"
                    and st["status"] == "filled"):
                # The journal already proved the fill; the fetched window
                # just missed it (partial data). Never contradict a
                # journaled fill with a no_fill — defer to a later run.
                continue
            journal_mod.append_event(ev, journal_path)
            seen.add((ev["card_id"], ev["event"]))
            if events_out is not None:
                events_out.append(ev)
            appended += 1
    return appended
