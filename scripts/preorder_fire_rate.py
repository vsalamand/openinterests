"""THE REVIEW'S FIRE RATE ON AN ACCOUNT'S KEPT ENTRIES (epic-pre-order-review, technical design 2.0.0, AD-46, AT-21; PRD
4.3 « The table read »: « Fire rate — per fact, share of entries fired, share shown — information, never a gate »).

Each entry the app journaled (`journal-<address>.json` of `epic-history-report/kept/`, in the private reviews clone) is
replayed as the order it was, at the last hour closed before it was sent: the market map built from public candles and
funding (Hyperliquid's `candleSnapshot`, `fundingHistory`, `meta`, cached under `~/.cache/openinterests/fire-rate/`),
the account's inputs from its kept fills before that instant, the horizon from its target, then every fact of the
packaged catalogue and the selection into three rows. Per fact: the entries it applied to, fired on, and was shown on.
No price after the entry is read for the facts, and no outcome, R or win is computed.

Not served; run on this Mac only. Usage:
    python3 scripts/preorder_fire_rate.py [--kept <folder>] [--address <0x…>] [--json <out.json>]"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
import time
import urllib.request
from collections import Counter
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from openinterests.execution import margin  # noqa: E402
from openinterests.market import horizon as hz  # noqa: E402
from openinterests.preorder import account as pa  # noqa: E402
from openinterests.preorder import catalogue as cm  # noqa: E402
from openinterests.preorder import facts as fx  # noqa: E402
from openinterests.preorder.select import select  # noqa: E402

KEPT = (Path.home() / ".cache" / "openinterests" / "reviews-repo" / "bmad" / "initiative-trading-agent" / "tickets"
        / "epic-history-report" / "kept")
CACHE = Path.home() / ".cache" / "openinterests" / "fire-rate"
URL = "https://api.hyperliquid.xyz/info"
H, H4, DAY = 3_600_000, 4 * 3_600_000, 86_400_000
#: WHAT A MAP READS BEFORE ITS CLOSE (`preorder.map`, `preorder.worker`): 721 hours, 340 four-hour candles, 800 days
SPAN = {"1h": 760 * H, "4h": 360 * H4, "1d": 820 * DAY}
STEP = {"1h": H, "4h": H4, "1d": DAY}


# -- the public reads, cached ------------------------------------------------------------------------------------------

def _post(body: dict):
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def _cached(name: str, fetch):
    path = CACHE / name
    if path.is_file():
        return json.loads(path.read_text())
    got = fetch()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(got))
    time.sleep(0.3)
    return got


def candles(coin: str, interval: str, start: int, end: int) -> list:
    """Closed and open candles of `interval` in [start, end], `{t, o, h, l, c, v}` in Decimal, oldest first."""
    rows, at = {}, start
    while at < end:
        key = f"{coin.replace(':', '_')}-{interval}-{at}-{end}.json"
        got = _cached(key, lambda a=at: _post({"type": "candleSnapshot", "req": {"coin": coin, "interval": interval,
                                                                                  "startTime": a, "endTime": end}}))
        if not got:
            break
        for k in got:
            rows[int(k["t"])] = k
        nxt = max(int(k["t"]) for k in got) + STEP[interval]
        if nxt <= at or len(got) < 4000:
            break
        at = nxt
    return [{"t": t, "o": D(k["o"]), "h": D(k["h"]), "l": D(k["l"]), "c": D(k["c"]), "v": D(k["v"])}
            for t, k in sorted(rows.items())]


def funding(coin: str, close_ms: int) -> dict:
    """The rates paid in the three hours to the close, `{paid: {hour_ms: rate}}` (`preorder.map.funding_in_force`)."""
    got = _cached(f"{coin.replace(':', '_')}-funding-{close_ms}.json",
                  lambda: _post({"type": "fundingHistory", "coin": coin, "startTime": close_ms - 3 * H,
                                 "endTime": close_ms}))
    return {"paid": {int(x["time"]) // H * H: x["fundingRate"] for x in got or ()}}


def max_leverage() -> dict:
    out = {}
    for dex in ("", "xyz"):
        got = _cached(f"meta-{dex or 'main'}.json", lambda d=dex: _post({"type": "meta", **({"dex": d} if d else {})}))
        out.update({u["name"]: int(u["maxLeverage"]) for u in got.get("universe") or ()})
    return out


# -- the entries -------------------------------------------------------------------------------------------------------

def entries(kept: Path, address: str) -> list:
    """Each journaled entry as the order it was: `{at, order}`, oldest first."""
    trades = json.loads((kept / f"journal-{address}.json").read_text())["trades"]
    out = []
    for t in trades.values():
        entry = t.get("limit") or t.get("avg_entry")
        if entry in (None, "") or not t.get("qty"):
            continue
        out.append({"at": int(t["at"]), "status": t.get("status"),
                    "order": {"coin": t["coin"], "side": "long" if t["long"] else "short",
                              "type": "limit" if t.get("limit") else "market", "entry": str(entry),
                              "stop": t.get("stop") or None, "target": t.get("target") or None, "size": str(t["qty"]),
                              "leverage": t.get("leverage")}})
    return sorted(out, key=lambda x: x["at"])


def position_at(fills: list, coin: str, at_ms: int, mark) -> "list | None":
    """The position on `coin` just before `at_ms` from the fills, as `assetPositions` gives it; its unrealized result at
    `mark` from the average of the fills that built it."""
    szi, cost = D(0), D(0)
    for x in fills:
        if x["coin"] != coin or int(x["time"]) >= at_ms:
            continue
        q = D(x["sz"]) if x["side"] == "B" else -D(x["sz"])
        start = D(str(x.get("startPosition") or 0))
        if start == 0 or (start > 0) != (start + q > 0) or start + q == 0:
            szi, cost = start + q, (start + q) * D(x["px"])
        elif abs(start + q) > abs(start):
            szi, cost = start + q, cost + q * D(x["px"])
        else:
            szi, cost = start + q, cost * (start + q) / start
    if szi == 0:
        return []
    avg = cost / szi
    return [{"position": {"coin": coin, "szi": str(szi), "entryPx": str(avg), "unrealizedPnl": str((D(mark) - avg) * szi)}}]


# -- the tally, pure -----------------------------------------------------------------------------------------------------

def tally(reviews: list, catalogue) -> dict:
    """`reviews`: `[(facts, selection)]`. Per fact id: applicable, read, fired, shown; the rows' shapes, the flag rows
    per entry (red or amber) and their median; « no new row » counts the tick, nothing shown (every flag already said)
    and the status rows alone."""
    per = {i: Counter() for i in catalogue.ids if i in fx.FACTS}
    shapes, flags_per = Counter(), []
    for facts, sel in reviews:
        shown = {r["id"] for r in sel["rows"]}
        for f in facts:
            c = per[f["id"]]
            c["applicable"] += f["applicable"]
            c["read"] += f["applicable"] and f["read"]
            c["fired"] += f["fired"]
            c["shown"] += f["id"] in shown and f["fired"]
        ids = [r["id"] for r in sel["rows"]]
        flags = sum(1 for r in sel["rows"] if r["colour"] in ("red", "amber"))
        flags_per.append(flags)
        shapes["no new row: ✓ Nothing flagged" if ids == [cm.NOTHING] else
               "no new row: nothing shown (already said)" if not ids else
               "no new row: status rows alone" if not flags else f"{flags} flag(s)"] += 1
        shapes["with « Not read »"] += cm.NOT_READ in ids
    no_new = sum(v for k, v in shapes.items() if k.startswith("no new row"))
    return {"entries": len(reviews), "facts": {i: dict(c) for i, c in per.items()}, "rows": dict(shapes),
            "no_new_row": no_new, "median_flags": statistics.median(flags_per) if flags_per else None}


def table(report: dict) -> str:
    n = report["entries"]

    def pct(k):
        return f"{k} ({k * 100 / n:.0f} %)" if n else "0"
    lines = [f"Entries: {n}", "", "| Fact | Applicable | Read | Fired | Shown |", "|---|---|---|---|---|"]
    for i, c in report["facts"].items():
        lines.append(f"| {i} | {c.get('applicable', 0)} | {c.get('read', 0)} | {pct(c.get('fired', 0))} | "
                     f"{pct(c.get('shown', 0))} |")
    lines += ["", "| Rows | Entries |", "|---|---|"] + [f"| {k} | {v} |" for k, v in sorted(report["rows"].items())]
    lines += ["", f"No new row: {report['no_new_row']} of {n}; median flag rows: {report['median_flags']}"]
    return "\n".join(lines)


# -- the replay ----------------------------------------------------------------------------------------------------------

def run(kept: Path, address: str) -> dict:
    from openinterests.preorder import map as pmap
    from openinterests.preorder import worker
    from openinterests.market import capture, interpretation
    cat = cm.load()
    es = entries(kept, address)
    fills = sorted(json.loads((kept / f"fills-{address}.json").read_text())["rows"], key=lambda x: int(x["time"]))
    fund = json.loads((kept / f"funding-{address}.json").read_text())["rows"]
    cats = json.loads((kept / f"candles-{address}.json").read_text()).get("categories") or {}
    tops = max_leverage()
    first, last = es[0]["at"] // H * H, es[-1]["at"] // H * H
    series = {}
    for coin in sorted({e["order"]["coin"] for e in es} | {"BTC"}):
        series[coin] = {u: candles(coin, u, first - SPAN[u], last + STEP[u]) for u in ("1h", "4h", "1d")}
    reviews, said, scratch = [], {}, Path(tempfile.mkdtemp(prefix="fire-rate-"))
    for e in es:
        o, close = dict(e["order"]), e["at"] // H * H
        coin = o["coin"]
        lev, top = o.pop("leverage", None), tops.get(coin)
        if lev is not None and top is not None:
            #: THE TICKET'S « Liq. price », as the page's caller gives it (AD-71)
            o["liquidation"] = str(margin.liquidation(D(o["entry"]), int(lev), int(top), short=o["side"] == "short"))
        s = series[coin]
        hours = [k for k in s["1h"] if k["t"] + H <= close]
        daily = [k for k in s["1d"] if k["t"] + DAY <= close]
        cls = interpretation.CLASS_OF.get(capture.category_of(coin, cats))
        m = pmap.build(coin, close, {
            "1h": hours, "4h": s["4h"], "1d": s["1d"],
            "events": worker.own_events(scratch, coin, close, hours, daily),
            "funding": funding(coin, close), "sessions": None if cls is None else cls in interpretation.SESSIONS,
            "btc": None if coin == "BTC" else {"4h": series["BTC"]["4h"], "1d": series["BTC"]["1d"]}})
        before = [x for x in fills if int(x["time"]) < e["at"]]
        acc = pa.assemble(coin, e["at"], fills=before, funding=[x for x in fund if int(x["time"]) < e["at"]],
                          positions=position_at(fills, coin, e["at"], o["entry"]),
                          record={"trades": [], "profiles": {}}, limits={}, fills_read_ms=e["at"])
        h = hz.read(o.get("target"), o["entry"], (m.get("atr") or {}).get("1d"), None)
        facts = fx.evaluate(o, m, acc, h, cat)
        #: THE FLAG ROWS ALREADY SHOWN TODAY ON THIS MARKET (PO-REQ-111), as S1.4's record will keep them
        today = said.setdefault((coin, e["at"] // DAY), [])
        sel = select(facts, cat, side=o["side"], said=today)
        today += [{"id": r["id"], "side": o["side"], "levels": r.get("levels") or []}
                  for r in sel["rows"] if r["colour"] in ("red", "amber")]
        reviews.append((facts, sel))
    report = tally(reviews, cat)
    report.update(address=address, catalogue=cat.version, first_ms=es[0]["at"], last_ms=es[-1]["at"],
                  statuses=dict(Counter(e["status"] for e in es)))
    return report


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--kept", type=Path, default=KEPT)
    p.add_argument("--address", default=None, help="the account whose kept journal is read (default: the only one)")
    p.add_argument("--json", type=Path, default=None)
    a = p.parse_args(argv)
    addresses = sorted(x.name[len("journal-"):-len(".json")] for x in a.kept.glob("journal-0x*.json"))
    if a.address:
        addresses = [a.address]
    for address in addresses:
        report = run(a.kept, address)
        print(f"## {address[:6]}…{address[-4:]}, catalogue {report['catalogue']}, entries by status "
              f"{report['statuses']}\n")
        print(table(report) + "\n")
        if a.json:
            a.json.write_text(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
