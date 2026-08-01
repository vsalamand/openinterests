#!/usr/bin/env python3
"""Event-driven regeneration (2026-08-01, reader go).

The system's decisive event is the 00:00 UTC daily candle close — yet the
06:30 cron used to leave a 6h latency on it. This runs minutes after the
close, checks each asset's STANDING swing triggers against the just-closed
day, and fires the full daily pipeline immediately — but only for assets
whose trigger actually broke. Quiet nights: a few candle fetches, no LLM
spend, no Telegram message, exit 0.

The 06:30 run stays the daily anchor: on event nights it finds today's
read already cached and sends the Swing Check against the overnight brief
(latest_prior_read include_today) instead of re-generating.

Same seams philosophy as daily_brief: `check()` is pure given a getter;
`main()` wires the real ones. Never raises out — a data hiccup at 00:10
must not page anyone; the 06:30 run remains the safety net.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests import levels_tracker
from openinterests.data.adapters import binance
from openinterests.data.http import get_json as _default_getter

REPO = Path(__file__).resolve().parent.parent
BRIEFS = REPO / "briefs"
DAY = 86400


def check(*, now_ts: int, briefs_dir=BRIEFS, assets=("BTC", "ETH"),
          getter=_default_getter) -> list:
    """Assets whose standing swing triggers broke on a completed daily close.

    Per asset: no standing swing read, no triggers, or closes still inside
    the triggers -> not broken. Any per-asset failure -> treated as not
    broken (the 06:30 run will catch it)."""
    date = datetime.fromtimestamp(now_ts, timezone.utc).strftime("%Y-%m-%d")
    broken: list = []
    for asset in assets:
        try:
            prior = levels_tracker.latest_prior_read(briefs_dir, date, asset=asset)
            if prior is None or "swing" not in (
                    (prior.get("meta") or {}).get("cadence") or ""):
                continue
            if not levels_tracker.triggers_of(prior):
                continue
            candles = binance.fetch_candles(
                "4h", now_ts - 4 * DAY, now_ts,
                symbol=f"{asset}USDT", getter=getter)
            rec = levels_tracker.evaluate(prior, candles, now_ts, rule="daily")
            if rec is not None and rec.get("outcome") != "range":
                print(f"{asset}: trigger broke on the daily close "
                      f"({rec['outcome']}) -> immediate full brief")
                broken.append(asset)
            else:
                print(f"{asset}: standing bias intact, nothing to do")
        except Exception as e:  # noqa: BLE001 — 06:30 is the safety net
            print(f"{asset}: event check failed ({type(e).__name__}); skipping")
    return broken


def main(argv=None, *, runner=None, now_ts=None, env=None, checker=None) -> int:
    env = dict(os.environ) if env is None else env
    import time as _time
    now_ts = now_ts or int(_time.time())
    assets = [a.strip().upper()
              for a in (env.get("OI_ASSETS") or "BTC,ETH").split(",") if a.strip()]
    broken = (checker or check)(now_ts=now_ts, assets=assets)
    if not broken:
        print("event check: no trigger break, no run")
        return 0
    # Fire the normal pipeline for the broken assets only: the check-in
    # fall-through generates the full brief, cards emit, metrics log — the
    # exact same path the 06:30 run would have taken six hours later.
    env["OI_ASSETS"] = ",".join(broken)
    if runner is None:
        import daily_brief
        os.environ["OI_ASSETS"] = env["OI_ASSETS"]
        return daily_brief.main()
    return runner(env)


if __name__ == "__main__":
    raise SystemExit(main())
