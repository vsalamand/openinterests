#!/usr/bin/env python3
"""End-to-end smoke on REAL data — the gap every green suite left open.

Every unit test in this repo drives fakes. Fixtures have the shapes I
thought to write; live state has the shapes the market actually produces —
a bid wall and an ask wall bucketed onto one price, a session value area
three hours old, a liquidation zone at +427%, a macro calendar with no
event inside the horizon. Each of those reached the reader through a fully
green suite, and each was found by a human or by the panel, hours later.

So: once a day, before the product goes out, run the pipeline against LIVE
state and assert the invariants that only real data can violate. No LLM
call, no Telegram, no cards — this costs nothing but the data fetch.

Two modes, both read-only:
  - with today's cached state (default when present): the exact bytes the
    brief was built on;
  - otherwise a fresh assemble, which is also the fetch-health check.

When the day's READ cache exists, the full publication gate runs on it too
(structure, provenance, reconciliation, integrity, artefacts, then the
lint), plus the renderers and a real chart screenshot. That is the whole
product path minus the generation.

Exit 0 = every invariant held. Exit 1 = at least one broke, named, with
the value that broke it. Run by cron at 05:30 UTC and by the report
workflow.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

fails: list = []
checked = 0


def check(ok: bool, label: str, detail: str = "") -> None:
    global checked
    checked += 1
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f" — {detail}" if detail
                                                    and not ok else ""))
    if not ok:
        fails.append(label)


def _load_state(asset: str, date: str) -> "tuple[dict, str]":
    cached = REPO / "briefs" / f"{date}-{asset}.state.json"
    if cached.exists():
        return json.loads(cached.read_text(encoding="utf-8")), str(cached)
    from openinterests.data.assemble import assemble_state
    return assemble_state(now_ts=int(time.time()), asset=asset,
                          trigger_profile="swing"), "live assemble"


def state_invariants(state: dict, asset: str) -> None:
    """The shapes only real data produces. Each one shipped to the reader."""
    st = state.get("structure") or {}
    spot = st.get("spot_usd")
    check(isinstance(spot, (int, float)) and spot > 0,
          f"{asset}: spot present", repr(spot))
    if not isinstance(spot, (int, float)) or not spot:
        return

    ob = state.get("orderbook") or {}
    bids = {w.get("price") for w in (ob.get("bid_walls") or [])}
    asks = {w.get("price") for w in (ob.get("ask_walls") or [])}
    check(not (bids & asks), f"{asset}: no price is both a bid and an ask wall",
          f"{sorted(bids & asks)}")

    vps = st.get("vp_session")
    if vps:
        val, vah = vps.get("val"), vps.get("vah")
        check(isinstance(val, (int, float)) and isinstance(vah, (int, float))
              and vah > val,
              f"{asset}: the session value area has width", f"{val}/{vah}")

    for side in ("long_zones", "short_zones"):
        for z in ((state.get("liquidations_hl") or {}).get(side) or []):
            px = z.get("px")
            check(isinstance(px, (int, float))
                  and abs(px - spot) / spot <= 0.15,
                  f"{asset}: liquidation zones stay inside ±15% of spot",
                  f"{side} {px} vs spot {spot}")

    macro = state.get("macro") or {}
    if macro.get("events"):
        check(macro.get("next_event_ts") is not None,
              f"{asset}: a populated calendar yields a structured next event")

    # The appendix renders the top three walls per side. A fourth one the
    # prose could cite would be unverifiable — the exact shape that made a
    # real number read as invented (panel 2026-08-06→07).
    for name in ("bid", "ask"):
        extra = (ob.get(f"{name}_walls") or [])[3:]
        check(not extra,
              f"{asset}: no {name} wall beyond the three the appendix shows",
              f"{[w.get('price') for w in extra]}")


def read_path_invariants(state: dict, asset: str, date: str) -> None:
    """The publication gate, on the day's real read. No generation."""
    cached = REPO / "briefs" / f"{date}-{asset}.read.json"
    if not cached.exists():
        print(f"SKIP  {asset}: no read cached for {date} — gate not exercised")
        return
    from openinterests.read import load_read
    from openinterests.validate import validate_read
    read = load_read(cached)
    gate = validate_read(read, state, profile="swing")
    check(not gate, f"{asset}: the day's read passes the publication gate",
          "; ".join(gate)[:300])

    from openinterests.renderers.long_form import render_long_form
    md = render_long_form(read, state)
    check(bool(md) and "### Trade plan" in md,
          f"{asset}: the brief renders from live state")

    import subprocess
    tmp_md = REPO / "data" / f".smoke-{asset}.md"
    tmp_state = REPO / "data" / f".smoke-{asset}.state.json"
    try:
        tmp_md.write_text(md, encoding="utf-8")
        tmp_state.write_text(json.dumps(state), encoding="utf-8")
        r = subprocess.run([sys.executable, str(REPO / "scripts" / "brief_lint.py"),
                            str(tmp_md), "--state", str(tmp_state)],
                           capture_output=True, text=True)
        check(r.returncode == 0, f"{asset}: the rendered brief passes the lint",
              r.stdout[-400:])
    finally:
        tmp_md.unlink(missing_ok=True)
        tmp_state.unlink(missing_ok=True)

    from openinterests.renderers.plan_chart import plan_chart_html, screenshot_html
    html = plan_chart_html(state, read)
    check(html is not None, f"{asset}: the plan chart builds from live state")
    if html:
        png = REPO / "data" / f".smoke-{asset}.png"
        try:
            check(screenshot_html(html, png),
                  f"{asset}: the chart screenshots on this host")
        finally:
            png.unlink(missing_ok=True)


def main(argv=None) -> int:
    import argparse
    from datetime import datetime, timezone
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--assets", default="BTC,ETH")
    ap.add_argument("--date", default=None)
    args = ap.parse_args(argv)
    date = args.date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for asset in [a.strip().upper() for a in args.assets.split(",") if a.strip()]:
        try:
            state, source = _load_state(asset, date)
        except Exception as e:  # noqa: BLE001 — a fetch failure IS a finding
            check(False, f"{asset}: state available", f"{type(e).__name__}: {e}")
            continue
        print(f"--- {asset} ({source}) ---")
        state_invariants(state, asset)
        read_path_invariants(state, asset, date)
    print(f"\nsmoke: {checked} check(s), {len(fails)} failure(s)")
    for f in fails:
        print(f"  - {f}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
