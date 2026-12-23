"""THE OI LEVELS, PULLED BY MAINNET FROM THE COLLECTING MACHINE (study 102-oi-levels, slice 1). One run every five
minutes by its timer, on Mainnet: one small file fetched over HTTPS, none of Hyperliquid's weight.

    OI_MOMENTUM_DIR=/var/lib/openinterests-mainnet/momentum-breakout python3 scripts/machine/oi_levels_pull.py

It fetches the bundle the collector publishes (`market.positions`: `latest.json.gz`, the summary and every market's
document) from the Testnet machine's public path (`OI_LEVELS_SOURCE`, `SOURCE` by default). Nothing is kept unless it
is whole, understood, and carries no account's address (`oi_levels.public`): then
`<OI_MOMENTUM_DIR>/oi-levels/<coin>.json` and `summary.json` are replaced, a market no longer published removed.
`pull.json` says the last run: its instant, `ok`, and why not. The source unreachable or refused, nothing is replaced:
the documents age, and every consumer reads them « stale », then « not read » (`oi_levels.state`). Exit 0 whatever the
source answers (a five-minute alert for a machine away would be noise); 1 on a defect of its own.

THE HOURS (epic positioning): Mainnet's own history, the one every feature reads for a change or for what is unusual on a
market. The first pull of an hour, HOUR_LATE_MS after it at most, adds the hour closed to `oi-levels/hours/<day>.jsonl.gz`:
one line, `{t_ms, markets: {coin: {as_of_ms, mark_ms, mark, sides, groups, levels, oi_usd, share}}}`, dated as the collector dates its own
(`t_ms` the closed hour's start). Never pruned, in the state's backup. An hour not seen closing stays missing: the
collecting machine keeps its own 180 days."""
from __future__ import annotations

import gzip
import json
import os
import re
import sys
import time
import urllib.request
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

SOURCE = "https://testnet.openinterests.trade/public/oi-levels/"
FOLDER = "oi-levels"
TIMEOUT_S = 30
#: THE MOST THE FILE MAY WEIGH, COMPRESSED (every market's document: a few hundred KB), AND ONCE DECOMPRESSED (about
#: 3 MB measured; parsed, well under the unit's MemoryMax of 150 MB; the bound read before it is reached: adversarial
#: review of #1808, ten megabytes of zeros asked ten gigabytes); THE MOST MARKETS IT MAY NAME (about 230 listed on 2026-12-21), each by a coin's own characters
MAX_BYTES = 10_000_000
MAX_UNZIPPED = 15_000_000
MAX_MARKETS = 1_000
#: THE HOURS: what a market keeps of one; how long after the hour a pull still says how it closed
H = 3_600_000
HOUR_KEYS = ("as_of_ms", "mark_ms", "mark", "sides", "groups", "levels")
HOUR_LATE_MS = 15 * 60_000
MAX_SIZES = 16
COIN = re.compile(r"[A-Za-z0-9@_.:-]{1,40}")


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "openinterests-oi-levels-pull"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
        data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("larger than the bound")
    return data


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _doc_ok(doc) -> bool:
    return (isinstance(doc, dict) and isinstance(doc.get("coin"), str) and isinstance(doc.get("as_of_ms"), int)
            and isinstance(doc.get("coverage"), dict) and _num(doc.get("mark")) and doc["mark"] > 0
            and (doc.get("mark_ms") is None or type(doc["mark_ms"]) is int)
            and all(doc["coverage"].get(k) is None or _num(doc["coverage"][k]) for k in ("oi_usd", "share", "accounts"))
            and all(isinstance(doc.get(k), list) for k in ("entries", "long_liq", "short_liq"))
            and _rows_ok(doc.get("rows")))


def _num(x) -> bool:
    return type(x) in (int, float) and -1e300 < x < 1e300        # False for nan; an integer of any size compares


def _rows_ok(rows) -> bool:
    """The 0.5 % rows, seven finite figures each, dollars in each; None from a collector that does not publish them yet."""
    def ok(r):
        return (isinstance(r, list) and len(r) == 7 and all(map(_num, r))
                and r[0] > 0 and r[2] + r[3] > 0)
    return rows is None or (isinstance(rows, dict)
                            and all(isinstance(got, list) and all(map(ok, got)) for got in rows.values()))


def _sides_ok(got) -> bool:
    """Who holds each side by account size (`oi_levels.sides`): a few rows of seven figures, none negative. Any other is
    left out of its document, whose levels are served all the same."""
    return isinstance(got, list) and len(got) <= MAX_SIZES and all(
        isinstance(r, list) and len(r) == 7 and all(_num(x) and x >= 0 for x in r) for r in got)


def _groups_ok(got) -> bool:
    """Who holds each side by what the account is (`oi_levels.groups`): six figures a group, and the share known. Any other
    is left out of its document, as `sides` is."""
    from openinterests.market.oi_levels import GROUPS
    return (isinstance(got, dict) and set(got) == {*GROUPS, "known"} and _num(got["known"]) and 0 <= got["known"] <= 1
            and all(isinstance(got[g], list) and len(got[g]) == 6 and all(_num(x) and x >= 0 for x in got[g]) for g in GROUPS))


def keep_hour(out: Path, docs: dict, published_ms, now_ms: int) -> None:
    """THE HOUR JUST CLOSED, KEPT ONCE. The day's file is rewritten whole and replaced: a run stopped leaves the old one;
    one that no longer reads, empty included, raises, untouched. A bundle published before the hour closed says nothing of
    it (a collector stopped stays served): a later pull may, else the hour is missing."""
    t = now_ms // H * H - H
    if now_ms - t - H > HOUR_LATE_MS or type(published_ms) is not int or published_ms < t + H or not docs:
        return
    for p in (out / "hours").glob(".*.tmp"):            # a run stopped mid-write
        p.unlink(missing_ok=True)
    path = out / "hours" / (time.strftime("%Y-%m-%d", time.gmtime(t / 1000)) + ".jsonl.gz")
    kept = b""
    if path.exists():
        with gzip.open(path) as f:                      # every member: an hour may be appended as the collector does
            kept = f.read(MAX_UNZIPPED + 1)
        if not kept:
            raise ValueError("an empty day")
    if any(json.loads(x)["t_ms"] == t for x in kept.splitlines()):
        return
    line = {"t_ms": t, "markets": {c: {**{k: d[k] for k in HOUR_KEYS if d.get(k) is not None},
                                       "oi_usd": d["coverage"].get("oi_usd"), "share": d["coverage"].get("share")}
                                   for c, d in docs.items()}}
    kept += json.dumps(line, separators=(",", ":")).encode() + b"\n"
    if len(kept) > MAX_UNZIPPED:
        raise ValueError("a day larger than the bound")
    _write(path, gzip.compress(kept, 6))


def _gunzip(data: bytes) -> bytes:
    """THE FILE DECOMPRESSED, MAX_UNZIPPED AT MOST — else ValueError, before that much is ever held."""
    d = zlib.decompressobj(16 + zlib.MAX_WBITS)
    out = d.decompress(data, MAX_UNZIPPED + 1)
    if len(out) > MAX_UNZIPPED or d.unconsumed_tail:
        raise ValueError("larger than the bound once decompressed")
    if not d.eof:
        raise ValueError("truncated")
    return out


def bundle(data: bytes, now_ms: int) -> dict:
    """THE BUNDLE, UNDERSTOOD AND PUBLIC — else ValueError: `{as_of_ms, collector, markets, docs}`, at most MAX_MARKETS
    markets each named by a coin's characters, none dated ahead of `now_ms` past `oi_levels.AHEAD_MS`."""
    from openinterests.market import oi_levels
    doc = json.loads(_gunzip(data))
    if not isinstance(doc, dict) or not isinstance(doc.get("as_of_ms"), int) or not isinstance(doc.get("docs"), dict) \
            or not isinstance(doc.get("markets"), list):
        raise ValueError("not a bundle")
    oi_levels.public(doc)
    if len(doc["docs"]) > MAX_MARKETS:
        raise ValueError("more markets than the bound")
    if not all(COIN.fullmatch(c) and _doc_ok(d) and d["coin"] == c for c, d in doc["docs"].items()):
        raise ValueError("a market's document not understood")
    if any(d["as_of_ms"] > now_ms + oi_levels.AHEAD_MS for d in [doc, *doc["docs"].values()]):
        raise ValueError("dated ahead of this clock")
    return doc


def pull(root: Path, *, source: str = SOURCE, get=fetch, now_ms: "int | None" = None) -> dict:
    from openinterests.market.oi_levels import held, levels, load, safe
    out = root / FOLDER
    now_ms = int(time.time() * 1000) if now_ms is None else now_ms
    said = {"at": now_ms, "ok": False, "why": None, "source": source}
    try:
        for p in out.glob(".*.tmp"):                    # a run stopped mid-write (a swap): its partial files
            p.unlink(missing_ok=True)
        doc = bundle(get(source + "latest.json.gz"), now_ms)
    except Exception as exc:                            # noqa: BLE001 — unreachable, refused or not understood
        said["why"] = f"not taken ({type(exc).__name__}: {str(exc)[:120]})"
        _said(out, said)
        return said
    #: WRITTEN, ELSE SAID (adversarial review of #1808: a full disk raised every five minutes): the files left are each
    #: whole, older ones age to « not read » by their own `as_of_ms`
    try:
        names, shown = {"summary.json", "pull.json"}, {}
        for coin, d in doc["docs"].items():
            names.add(f"{safe(coin)}.json")
            #: THE LEVELS THE PAGE SHOWS, from the ones it showed (`oi_levels.levels`): one stays while the price is at it
            #: — ours alone, never any the file would carry
            d = {k: v for k, v in d.items() if k != "levels" and (k != "sides" or _sides_ok(v))
                 and (k != "groups" or _groups_ok(v))}
            said_levels = levels(d, load(root, coin))
            if said_levels is not None:
                d["levels"] = said_levels
            shown[coin] = d
            _write(out / f"{safe(coin)}.json", json.dumps(d, separators=(",", ":")).encode())
        #: THE SIDE EACH GROUP HOLDS, one file for every market's line (Markets' columns): `oi_levels.held` of the document kept, its
        #: hour and its share with it — a line without one is left out
        lines = [{**x, "as_of_ms": d["as_of_ms"], "share": d["coverage"].get("share"), "held": held(d)} for x in doc["markets"]
                 if isinstance(x, dict) and (d := shown.get(str(x.get("coin"))))]
        _write(out / "summary.json", json.dumps({"as_of_ms": doc["as_of_ms"], "collector": doc["collector"], "markets": lines},
                                                separators=(",", ":")).encode())
        for p in out.glob("*.json"):
            if p.name not in names:
                p.unlink()                              # a market no longer published
    except OSError as exc:
        said["why"] = f"not written ({type(exc).__name__}: {str(exc)[:120]})"
        _said(out, said)
        return said
    said.update({"ok": True, "as_of_ms": doc["as_of_ms"], "markets": len(doc["docs"])})
    try:
        keep_hour(out, shown, doc.get("published_ms"), now_ms)
    except (OSError, EOFError, ValueError, KeyError, TypeError, zlib.error) as exc:     # the documents are served all the same
        said["why"] = f"hour not kept ({type(exc).__name__}: {str(exc)[:120]})"
    _said(out, said)
    return said


def _said(out: Path, said: dict) -> None:
    """`pull.json`, the run said — a disk that refuses it never fails the run."""
    try:
        _write(out / "pull.json", json.dumps(said).encode())
    except OSError:
        pass


def main(argv=None, environ=None) -> int:
    environ = os.environ if environ is None else environ
    root = Path(environ.get("OI_MOMENTUM_DIR", "/var/lib/openinterests/momentum-breakout"))
    print(json.dumps(pull(root, source=environ.get("OI_LEVELS_SOURCE", SOURCE))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
