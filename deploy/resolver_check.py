#!/usr/bin/env python3
"""One-shot resolver diagnostic, run on the VPS by the report workflow.

Validates the real Hyperliquid candleSnapshot call, candle parsing, actual
transitions, and dedup idempotence (a second run_resolver pass must append 0
events). Read-write on data/cards.jsonl: the events it appends are the same
legitimate ones tomorrow's daily run would append. No card module is modified.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.cards import journal, resolver
from openinterests.cards.schema import parse_iso

JOURNAL = Path("data/cards.jsonl")


def main() -> int:
    now = int(time.time())
    events = journal.load_events(JOURNAL)
    state = journal.cards_state(events)
    open_cards = [s for s in state.values() if s["status"] in ("open", "filled")]
    print(f"journal: {len(events)} event(s), {len(state)} card(s), "
          f"{len(open_cards)} open/filled")

    for st in open_cards:
        c = st["card"]
        interval = resolver.INTERVAL[c["timeframe"]]
        start = int(parse_iso(c["created_at"]).timestamp() * 1000)
        end = int(min(parse_iso(c["horizon_expiry"]).timestamp(), now) * 1000)
        label = (f"{c['card_id'][:8]} {c['direction']} "
                 f"zone {c['entry_zone']['min']:,.0f} inv {c['invalidation']:,.0f}")
        try:
            candles = resolver.fetch_hl_candles(c["asset"], interval, start, end)
        except Exception as e:  # noqa: BLE001 — diagnostic, keep going
            print(f"card {label}: API FAIL {type(e).__name__}: {e}")
            continue
        if candles:
            print(f"card {label}: API OK, {len(candles)} x {interval} candle(s), "
                  f"first open {resolver.iso_from_epoch(candles[0]['t'])}, "
                  f"last open {resolver.iso_from_epoch(candles[-1]['t'])}, "
                  f"last close px {candles[-1]['c']:,.0f}")
        else:
            print(f"card {label}: API OK, 0 candles in window (normal just "
                  "after emission)")

    try:
        n1 = resolver.run_resolver(JOURNAL, now_ts=now)
        n2 = resolver.run_resolver(JOURNAL, now_ts=now)
    except Exception as e:  # noqa: BLE001
        print(f"run_resolver FAIL {type(e).__name__}: {e}")
        return 1
    verdict = "OK" if n2 == 0 else "FAIL"
    print(f"run_resolver: pass1 appended {n1} event(s), pass2 appended {n2} "
          f"— idempotence {verdict}")
    for ev in journal.load_events(JOURNAL)[len(events):]:
        print(f"  new event: {ev['event']} card {ev['card_id'][:8]} "
              + (f"status {ev.get('status')} r {ev.get('r')}"
                 if ev["event"] == "resolved"
                 else f"entry_ref {ev.get('entry_ref')}"))
    return 0 if verdict == "OK" else 1


if __name__ == "__main__":
    raise SystemExit(main())
