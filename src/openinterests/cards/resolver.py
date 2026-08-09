"""Card resolver (SPEC §5): pure state machine over candles + HL candle fetch.

open -> no_fill | invalidated | target_hit | expired | scratched
(`scratched` is swing-2.2's 48h time-scratch — docs/RULESET.md)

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
_SPAN_S = {"1h": 3600, "15m": 900, "5m": 300}


def interval_for(card: dict) -> str:
    """Resolution interval: the card's own management rule may override the
    timeframe default (swing-2.2 resolves on 15m — its entry IS a 15m
    close; HL serves ~52 days of 15m, ample for a 5-day horizon)."""
    return ((card.get("management") or {}).get("interval")
            or INTERVAL.get(card["timeframe"], "1h"))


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

    Management (ruleset swing-2.0, 2026-08-09): a card carrying a
    `management` rule takes `partial_frac` off at `partial_r` and moves the
    stop to break-even. The resolution event then carries `managed: true`,
    `partial_ts`, and — when the unmanaged walk also resolves inside the
    same candle window — `r_unmanaged`, the internal counterfactual the
    versioned measurement compares against (else `unmanaged_open: true`
    and the readout recomputes it from the candle archive).

    Ruleset swing-2.2 (2026-08-10, BE-only arbitration): a card whose
    management declares `entry: close_beyond` walks `_walk22` instead —
    15m-close entry with a drift cap, touch stop/target, BE-only stop
    move, 48h time-scratch. The counterfactual stamps only resolutions
    the management SHAPED (a BE exit or a scratch): everything else is
    identical in both walks by construction.
    """
    mgmt = card.get("management")
    if mgmt and mgmt.get("entry") == "at_signal" \
            and card["direction"] != "flat":
        return _resolve_at_signal(card, candles, now_ts, mgmt)
    if mgmt and mgmt.get("entry") == "close_beyond" \
            and card["direction"] != "flat":
        events = _walk22(card, candles, now_ts, mgmt)
        last = events[-1] if events else None
        if last and last.get("event") == "resolved" \
                and (last.get("be_exit") or last.get("scratch")):
            last["managed"] = True
            plain_mgmt = {k: mgmt[k] for k
                          in ("entry", "interval", "drift_cap_px",
                              "drift_cap_atr_frac") if k in mgmt}
            plain = _walk22(card, candles, now_ts, plain_mgmt)
            if plain and plain[-1].get("event") == "resolved" \
                    and plain[-1].get("r") is not None:
                last["r_unmanaged"] = plain[-1]["r"]
            else:
                last["unmanaged_open"] = True
        return events
    events = _walk(card, candles, now_ts, mgmt)
    # Only a resolution the partial actually shaped needs the counterfactual;
    # without a partial the managed and unmanaged walks are identical.
    if events and events[-1].get("event") == "resolved" \
            and events[-1].get("partial_ts"):
        events[-1]["managed"] = True
        plain = _walk(card, candles, now_ts, None)
        if plain and plain[-1].get("event") == "resolved":
            events[-1]["r_unmanaged"] = plain[-1]["r"]
        else:
            events[-1]["unmanaged_open"] = True
    return events


_KIND_STATUS = {"stop": "invalidated", "target": "target_hit",
                "expiry": "expired", "scratch": "scratched", "be": "invalidated"}


def _resolve_at_signal(card: dict, candles: list, now_ts: int,
                       mgmt: dict) -> list:
    """intraday-2.1 cards: the entry IS the signal candle's close — the
    card is FILLED at emission (its entry_zone records that close), and
    the walk that resolves it is the SAME `intraday.replay.walk` the gate
    replayed (docs/INTRADAY-2.1-LAUNCH.md: "the replay and live must
    share one rule or the gate lies"). Unmanaged unless the hashed
    management says otherwise (be_r/scratch_h absent = disabled)."""
    from openinterests.intraday.replay import walk as intraday_walk
    cid = card["card_id"]
    created = int(parse_iso(card["created_at"]).timestamp())
    expiry = int(parse_iso(card["horizon_expiry"]).timestamp())
    zone = card["entry_zone"]
    entry = zone["max"] if card["direction"] == "long" else zone["min"]
    sign = 1.0 if card["direction"] == "long" else -1.0
    target = (min(card["targets"]) if card["direction"] == "long"
              else max(card["targets"]))
    events = [{"event": "filled", "card_id": cid,
               "ts": card["created_at"], "entry_ref": entry}]
    setup = {"direction": card["direction"], "ts": created,
             "entry": entry, "stop": card["invalidation"], "target": target}
    # The REAL expiry, never clamped to now (code-review 2026-08-09): the
    # walk marks "expiry" whenever its data edge reaches expiry_ts, so a
    # clamped horizon falsely expired every still-open card at the mark
    # ten minutes after its fill. Candles end at now anyway; while the
    # edge is short of the true expiry the walk correctly returns None.
    res = intraday_walk(setup, candles, expiry,
                        mgmt={"be_r": mgmt.get("be_r"),
                              "scratch_h": mgmt.get("scratch_h"),
                              "be_offset_r": mgmt.get("be_offset_r", 0.1),
                              "scratch_min_r": mgmt.get("scratch_min_r", 0.5)})
    if res is None:
        return events   # genuinely still open at the data's edge
    risk = abs(entry - card["invalidation"])
    exit_price = entry + sign * res["r_gross"] * risk
    ev = {"event": "resolved", "card_id": cid,
          "status": _KIND_STATUS[res["exit_kind"]],
          "ts": iso_from_epoch(res["exit_ts"]), "entry_ref": entry,
          "exit_price": round(exit_price, 2), "r": res["r_gross"],
          "mfe_r": res["mfe_r"], "mae_r": res["mae_r"]}
    if res["exit_kind"] == "be":
        ev["be_exit"] = True
    if res["exit_kind"] == "scratch":
        ev["scratch"] = True
    events.append(ev)
    return events


def _walk22(card: dict, candles: list, now_ts: int, mgmt: dict) -> list:
    """swing-2.2 walk (docs/RULESET.md v2.2; SWING-V2-RULES-REVIEW §§2-4,8).

    Entry: the FIRST 15m candle closing at/beyond the trigger fills the
    card AT that close (the daily close arms the plan upstream; the 15m
    layer decides execution). The arming close must sit within
    `drift_cap_px` of the trigger AND short of the target — beyond either,
    the card dies unfilled (`no_fill` + `drift_cap_exceeded`): chasing a
    runaway close is a different, unpriced trade (§8).

    Exits, same-candle priority stop > BE > scratch > target (§8):
    - stop: touch of the invalidation (a stop that waits for a close can
      blow far past — §4);
    - BE stop, once moved: touch of entry + `be_offset_r`×R;
    - scratch: no 15m close ≥ entry + `scratch_min_r`×R within
      `scratch_hours` of the fill → exit at that candle's close
      (status `scratched`);
    - target: touch (a resting limit fills on the touch).

    The stop moves to entry + `be_offset_r`×R at the CLOSE of the first
    candle closing at/beyond entry + `be_r`×R — the candle's own dip is
    not an exit (a stop that did not yet exist cannot fill; mirror of the
    fill-candle rule). The fill candle itself contributes nothing after
    the entry: the position opens AT its close, so its extremes pre-date
    the position. R is denominated on the ACTUAL entry (the arming close),
    not the trigger — the risk actually taken.
    """
    span = _SPAN_S[mgmt.get("interval", "15m")]
    created = parse_iso(card["created_at"]).timestamp()
    expiry = parse_iso(card["horizon_expiry"]).timestamp()
    cid = card["card_id"]
    zone = card["entry_zone"]
    inv = card["invalidation"]
    target = min(card["targets"]) if card["direction"] == "long" else max(card["targets"])
    sign = 1.0 if card["direction"] == "long" else -1.0
    trigger = zone["max"] if card["direction"] == "long" else zone["min"]
    drift_cap = mgmt.get("drift_cap_px")
    be_r, be_off = mgmt.get("be_r"), mgmt.get("be_offset_r", 0.0)
    scratch_h, scratch_min = mgmt.get("scratch_hours"), mgmt.get("scratch_min_r")

    usable = [c for c in candles
              if created <= c["t"] and c["t"] + span <= min(expiry, now_ts)]

    entry_px = risk = None

    def _r(exit_price: float) -> float:
        return round(sign * (exit_price - entry_px) / risk, 4)

    mfe = mae = None

    def _acc(fav=None, adv=None):
        nonlocal mfe, mae
        if fav is not None:
            r = _r(fav)
            mfe = r if mfe is None else max(mfe, r)
        if adv is not None:
            r = _r(adv)
            mae = r if mae is None else min(mae, r)

    be_px = be_ts = None
    reached_min = False
    filled_ts = None
    events: list = []

    def _resolved(status: str, end: float, exit_price: float,
                  extra: "dict | None" = None) -> dict:
        raw = _r(exit_price)
        ev = {"event": "resolved", "card_id": cid, "status": status,
              "ts": iso_from_epoch(end), "entry_ref": entry_px,
              "exit_price": exit_price, "r": raw,
              "mfe_r": raw if mfe is None else max(mfe, raw),
              "mae_r": raw if mae is None else min(mae, raw),
              **(extra or {})}
        if be_ts:
            ev["be_ts"] = iso_from_epoch(be_ts)
        return ev

    for c in usable:
        end = c["t"] + span
        if filled_ts is None:
            if sign * (c["c"] - trigger) < 0:
                continue
            runaway = (drift_cap is not None
                       and sign * (c["c"] - trigger) > drift_cap) \
                or sign * (c["c"] - target) >= 0
            if runaway:
                return [{"event": "resolved", "card_id": cid,
                         "status": "no_fill", "ts": iso_from_epoch(end),
                         "entry_ref": None, "exit_price": None, "r": None,
                         "drift_cap_exceeded": True}]
            entry_px, risk = c["c"], abs(c["c"] - inv)
            filled_ts = end
            events.append({"event": "filled", "card_id": cid,
                           "ts": iso_from_epoch(end), "entry_ref": entry_px})
            continue
        fav = c["h"] if sign > 0 else c["l"]
        adv = c["l"] if sign > 0 else c["h"]
        # The candle's own close counts for the scratch question before the
        # scratch decision fires: both live at the candle CLOSE, so a close
        # printing >= +0.5R exactly at the deadline is a printed close.
        # STRICTLY within the window though: after a data gap spanning the
        # deadline, a later close cannot retroactively satisfy "within 48h"
        # — the scratch the rule owed still fires (review 2026-08-09).
        close_r = sign * (c["c"] - entry_px) / risk
        if scratch_min is not None and close_r >= scratch_min \
                and (scratch_h is None or end <= filled_ts + scratch_h * 3600):
            reached_min = True
        if be_px is None and _touches(c, inv):
            events.append(_resolved("invalidated", end, inv))
            return events
        if be_px is not None and sign * (adv - be_px) <= 0:
            events.append(_resolved("invalidated", end, be_px,
                                    {"be_exit": True}))
            return events
        if scratch_h is not None and not reached_min \
                and end >= filled_ts + scratch_h * 3600:
            events.append(_resolved("scratched", end, c["c"],
                                    {"scratch": True}))
            return events
        if _touches(c, target):
            events.append(_resolved("target_hit", end, target))
            return events
        if be_r is not None and be_px is None and close_r >= be_r:
            be_px = entry_px + sign * be_off * risk
            be_ts = end
        _acc(fav=fav, adv=adv)

    if now_ts >= expiry:
        if filled_ts is None:
            events.append({"event": "resolved", "card_id": cid,
                           "status": "no_fill", "ts": card["horizon_expiry"],
                           "entry_ref": None, "exit_price": None, "r": None})
        else:
            last_close = usable[-1]["c"] if usable else entry_px
            events.append(_resolved("expired", parse_iso(
                card["horizon_expiry"]).timestamp(), last_close))
            events[-1]["ts"] = card["horizon_expiry"]
    return events


def _walk(card: dict, candles: list, now_ts: int,
          mgmt: "dict | None") -> list:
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

    # Management state (ruleset swing-2.0). risk is the ORIGINAL stop
    # distance — R stays defined by the initial risk after the stop moves.
    risk = abs(entry_ref - inv)
    frac = float(mgmt["partial_frac"]) if mgmt else 0.0
    part_r = float(mgmt["partial_r"]) if mgmt else 0.0
    partial_px = entry_ref + sign * part_r * risk if mgmt else None
    partial_ts = None
    secured = 0.0  # R already banked by the partial

    def _resolved(status: str, ts: str, exit_price: float) -> dict:
        # After the partial, the position is (1 - frac): the realized R is
        # the banked partial plus the remainder's excursion. mfe/mae stay
        # the RAW unmanaged excursions — the virtual policies feed on them.
        raw = _r(exit_price)
        r = round(secured + (1 - frac) * raw, 4) if partial_ts else raw
        ev = {"event": "resolved", "card_id": cid, "status": status, "ts": ts,
              "entry_ref": entry_ref, "exit_price": exit_price, "r": r,
              "mfe_r": raw if mfe is None else max(mfe, raw),
              "mae_r": raw if mae is None else min(mae, raw)}
        if partial_ts:
            ev["partial_ts"] = iso_from_epoch(partial_ts)
        return ev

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
                    # no adverse level was touched — resolve target_hit. The
                    # partial banks on the way through, but ONLY when
                    # partial_px actually lies on the path (a sub-0.5R target
                    # never reaches it — banking there would invent a fill at
                    # a price never traded).
                    if mgmt and sign * (target - partial_px) >= 0:
                        partial_ts, secured = filled_ts, frac * part_r
                    events.append(_resolved("target_hit", iso_from_epoch(filled_ts), target))
                    return events
                # No partial on the fill candle otherwise: its favorable side
                # may pre-date the fill, and moving the stop on unproven
                # ordering would corrupt every later candle's semantics.
                _acc(adv=c["l"] if sign > 0 else c["h"])
            continue
        hit_inv = _touches(c, inv)
        hit_tgt = _touches(c, target)
        end = c["t"] + span
        fav = c["h"] if sign > 0 else c["l"]
        adv = c["l"] if sign > 0 else c["h"]
        if partial_ts is None:
            if hit_inv:  # same-candle rule (SPEC §5.6): invalidated wins over target
                events.append(_resolved("invalidated", iso_from_epoch(end), inv))
                return events
            if hit_tgt:
                # Banked in passing only when partial_px is on the path to
                # the target (see the fill-candle rule above).
                if mgmt and sign * (target - partial_px) >= 0:
                    partial_ts, secured = end, frac * part_r
                events.append(_resolved("target_hit", iso_from_epoch(end), target))
                return events
            if mgmt and sign * (fav - partial_px) >= 0:
                # The stop moves to BE at this candle's CLOSE: an intra-candle
                # retreat to entry cannot be ordered against the partial and
                # does not fill a stop that did not yet exist — the mirror of
                # the fill-candle rule (its favorable side may pre-date the
                # fill). The partial candle typically leaves from entry, so
                # its low touching entry is the norm, not an exit.
                partial_ts, secured = end, frac * part_r
        else:
            # Stop lives at break-even now. inv is strictly beyond BE, so
            # the BE check subsumes it; BE beats target in the same candle
            # (conservative, same rule as invalidated-wins).
            if sign * (adv - entry_ref) <= 0:
                events.append(_resolved("invalidated", iso_from_epoch(end),
                                        entry_ref))
                return events
            if hit_tgt:
                events.append(_resolved("target_hit", iso_from_epoch(end), target))
                return events
        _acc(fav=fav, adv=adv)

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
                 fetcher=fetch_hl_candles, events_out: "list | None" = None,
                 card_filter=None) -> int:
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
        if st["status"] in ("no_fill", "invalidated", "target_hit",
                            "expired", "scratched"):
            continue
        card = st["card"]
        if card_filter is not None and not card_filter(card):
            # Scoped runs (the 2.1 scan) resolve only their own cards —
            # a 5m Binance cache must never resolve a 15m-HL swing card.
            continue
        if card["direction"] == "flat":
            candles: list = []
        else:
            start_ms = int(parse_iso(card["created_at"]).timestamp() * 1000)
            end_ms = int(min(parse_iso(card["horizon_expiry"]).timestamp(),
                             now_ts) * 1000)
            candles = fetcher(card["asset"], interval_for(card),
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
