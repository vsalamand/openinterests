"""ETAPE A (ROADMAP-V5.2 partie 11) — archive the Hyperliquid substrate.

Why this runs before anything else: candleSnapshot serves a SLIDING window
(~5,000 bars ending now, older windows return zero rows — measured
2026-08-31, docs/history/v5/hl-census-2026-08-31.json). Every day of delay destroys
~1,060 4h bars across the universe, permanently. fundingHistory paginates
back to 2023-05 and is NOT sliding, but is archived in the same pass so the
whole substrate lives in one place under one discipline.

Discipline (V5.2 partie 5): append-only JSONL.GZ, dedupe on (coin, t),
never rewrite an existing bar. Delisted perps are archived like the living
— they are the survivorship-bias correction and they may be purged upstream
one day (hypothesis E-8): this archive is the insurance.

Usage:
  python3 scripts/archive_hl.py candles      # 4h + 1d + 1h, all perps
  python3 scripts/archive_hl.py funding      # backfill to 2023-05, resumable
  python3 scripts/archive_hl.py snapshot     # meta + assetCtxs + predictedFundings (forward)
  python3 scripts/archive_hl.py verify       # integrity report, exits non-zero on FAIL
"""
from __future__ import annotations

import gzip
import json
import sys
import time
import urllib.request
from pathlib import Path

API = "https://api.hyperliquid.xyz/info"
OUT = Path(__file__).resolve().parent.parent / "data" / "hl"
FUNDING_START_MS = 1682899200000          # 2023-05-01 UTC — measured depth floor
INTERVALS = ("4h", "1d", "1h")
GRID_S = {"4h": 4 * 3600, "1d": 86400, "1h": 3600}


def post(payload: dict, tries: int = 8, timeout: int = 30):
    """429-aware: the info API rate-limits sustained pagination; a 429 gets
    a long backoff instead of burning the retry budget (learned 2026-08-31:
    the first funding backfill died at coin 29/233 on 429s)."""
    body = json.dumps(payload).encode()
    for i in range(tries):
        try:
            req = urllib.request.Request(
                API, data=body, headers={"Content-Type": "application/json"})
            return json.load(urllib.request.urlopen(req, timeout=timeout))
        except urllib.error.HTTPError as e:
            if i == tries - 1:
                raise
            time.sleep(30.0 if e.code == 429 else 2.0 * (i + 1))
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2.0 * (i + 1))


def rows(path: Path):
    if not path.exists():
        return
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for ln in fh:
            if ln.strip():
                yield json.loads(ln)


def append(path: Path, new_rows: list) -> int:
    """Append rows not already present (keyed on (coin, t)). Never rewrites."""
    seen = {(r["coin"], r["t"]) for r in rows(path)}
    fresh = [r for r in new_rows if (r["coin"], r["t"]) not in seen]
    if fresh:
        with gzip.open(path, "at", encoding="utf-8") as fh:
            for r in sorted(fresh, key=lambda r: (r["coin"], r["t"])):
                fh.write(json.dumps(r, sort_keys=True) + "\n")
    return len(fresh)


def universe() -> list:
    """Every perp the venue names, delisted included — 233 at freeze time."""
    return [{"coin": u["name"], "delisted": bool(u.get("isDelisted")),
             "szDecimals": u.get("szDecimals"), "maxLeverage": u.get("maxLeverage")}
            for u in post({"type": "meta"})["universe"]]


def archive_candles() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    uni = universe()
    now = int(time.time() * 1000)
    for iv in INTERVALS:
        path = OUT / f"candles_{iv}.jsonl.gz"
        total = 0
        for i, u in enumerate(uni):
            d = post({"type": "candleSnapshot",
                      "req": {"coin": u["coin"], "interval": iv,
                              "startTime": 0, "endTime": now}}) or []
            batch = [{"coin": u["coin"], "t": int(c["t"]) // 1000,
                      "o": c["o"], "h": c["h"], "l": c["l"], "c": c["c"],
                      "v": c["v"], "n": c.get("n")} for c in d]
            total += append(path, batch)
            if (i + 1) % 25 == 0:
                print(f"  {iv}: {i+1}/{len(uni)} coins, +{total} bars", flush=True)
            time.sleep(0.12)
        print(f"{iv}: DONE, +{total} new bars -> {path.name}", flush=True)


def archive_funding() -> None:
    """Resumable: restarts from each coin's last archived hour."""
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "funding.jsonl.gz"
    last = {}
    for r in rows(path):
        last[r["coin"]] = max(last.get(r["coin"], 0), r["t"])
    uni = universe()
    now = int(time.time() * 1000)
    for i, u in enumerate(uni):
        frm = max(FUNDING_START_MS, (last.get(u["coin"], 0) + 1) * 1000)
        batch = []
        while frm < now:
            d = post({"type": "fundingHistory", "coin": u["coin"],
                      "startTime": int(frm), "endTime": now}) or []
            d = [r for r in d if int(r["time"]) >= frm]
            if not d:
                break
            batch += [{"coin": u["coin"], "t": int(r["time"]) // 1000,
                       "rate": r["fundingRate"], "premium": r.get("premium")}
                      for r in d]
            frm = int(d[-1]["time"]) + 1
            if len(d) < 400:          # short page = end of history
                break
            time.sleep(0.35)          # pace: the 0.12s cadence earned 429s
        n = append(path, batch)
        if n or (i + 1) % 25 == 0:
            print(f"  funding {i+1}/{len(uni)} {u['coin']}: +{n}", flush=True)
        time.sleep(0.12)
    print("funding: DONE", flush=True)


def snapshot() -> None:
    """One forward snapshot: meta + assetCtxs + predictedFundings + markPx.
    The hourly VPS cron replays exactly this function (V5.2 partie 5)."""
    OUT.mkdir(parents=True, exist_ok=True)
    ts = int(time.time())
    snap = {"ts": ts, "meta_and_ctxs": post({"type": "metaAndAssetCtxs"}),
            "predicted_fundings": post({"type": "predictedFundings"})}
    day = time.strftime("%Y-%m-%d", time.gmtime(ts))
    path = OUT / f"forward_{day}.jsonl.gz"
    with gzip.open(path, "at", encoding="utf-8") as fh:
        fh.write(json.dumps(snap, sort_keys=True) + "\n")
    print(f"snapshot: 1 row -> {path.name}", flush=True)


def verify() -> int:
    """Integrity report. Non-zero exit on any FAIL (V5.2 étape A criterion)."""
    fails = []
    report = {}
    for iv in INTERVALS:
        per, gaps = {}, {}
        for r in rows(OUT / f"candles_{iv}.jsonl.gz"):
            per.setdefault(r["coin"], []).append(r["t"])
        for coin, ts in per.items():
            ts.sort()
            gaps[coin] = sum(1 for a, b in zip(ts, ts[1:]) if b - a != GRID_S[iv])
            if len(ts) != len(set(ts)):
                fails.append(f"{iv}/{coin}: duplicate bars")
        report[iv] = {"coins": len(per), "bars": sum(len(v) for v in per.values()),
                      "coins_1000plus": sum(1 for v in per.values() if len(v) >= 1000),
                      "coins_with_gaps": {c: g for c, g in gaps.items() if g}}
    fr = {}
    for r in rows(OUT / "funding.jsonl.gz"):
        fr.setdefault(r["coin"], []).append(r["t"])
    fgap = {c: sum(1 for a, b in zip(sorted(t), sorted(t)[1:]) if b - a != 3600)
            for c, t in fr.items()}
    report["funding"] = {"coins": len(fr), "rows": sum(len(v) for v in fr.values()),
                        "coins_with_gaps": sum(1 for g in fgap.values() if g),
                        "gap_hours_total": sum(fgap.values())}
    # Etape A acceptance (V5.2 partie 11): >=800k 4h bars, >=200 coins at >=1000 bars
    if report["4h"]["bars"] < 800_000:
        fails.append(f"4h bars {report['4h']['bars']} < 800000")
    if report["4h"]["coins_1000plus"] < 200:
        fails.append(f"coins with >=1000 4h bars: {report['4h']['coins_1000plus']} < 200")
    print(json.dumps(report, indent=1, sort_keys=True))
    for f in fails:
        print("FAIL:", f)
    return 1 if fails else 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "candles"
    if cmd == "candles":
        archive_candles()
    elif cmd == "funding":
        archive_funding()
    elif cmd == "snapshot":
        snapshot()
    elif cmd == "verify":
        sys.exit(verify())
    else:
        sys.exit(f"unknown command {cmd}")
