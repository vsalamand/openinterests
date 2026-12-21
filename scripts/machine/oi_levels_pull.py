"""THE OI LEVELS, PULLED BY MAINNET FROM THE COLLECTING MACHINE (study 102-oi-levels, slice 1). One run every five
minutes by its timer, on Mainnet: one small file fetched over HTTPS, none of Hyperliquid's weight.

    OI_MOMENTUM_DIR=/var/lib/openinterests-mainnet/momentum-breakout python3 scripts/machine/oi_levels_pull.py

It fetches the bundle the collector publishes (`market.positions`: `latest.json.gz`, the summary and every market's
document) from the Testnet machine's public path (`OI_LEVELS_SOURCE`, `SOURCE` by default). Nothing is kept unless it
is whole, understood, and carries no account's address (`oi_levels.public`): then
`<OI_MOMENTUM_DIR>/oi-levels/<coin>.json` and `summary.json` are replaced, a market no longer published removed.
`pull.json` says the last run: its instant, `ok`, and why not. The source unreachable or refused, nothing is replaced:
the documents age, and every consumer reads them « stale », then « not read » (`oi_levels.state`). Exit 0 whatever the
source answers (a five-minute alert for a machine away would be noise); 1 on a defect of its own."""
from __future__ import annotations

import gzip
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

SOURCE = "https://testnet.openinterests.trade/public/oi-levels/"
FOLDER = "oi-levels"
TIMEOUT_S = 30
#: THE MOST THE FILE MAY WEIGH, COMPRESSED (every market's document: a few hundred KB)
MAX_BYTES = 10_000_000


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
            and isinstance(doc.get("coverage"), dict)
            and all(isinstance(doc.get(k), list) for k in ("entries", "long_liq", "short_liq")))


def bundle(data: bytes) -> dict:
    """THE BUNDLE, UNDERSTOOD AND PUBLIC — else ValueError: `{as_of_ms, collector, markets, docs}`."""
    from openinterests.market import oi_levels
    doc = json.loads(gzip.decompress(data))
    if not isinstance(doc, dict) or not isinstance(doc.get("as_of_ms"), int) or not isinstance(doc.get("docs"), dict) \
            or not isinstance(doc.get("markets"), list):
        raise ValueError("not a bundle")
    oi_levels.public(doc)
    if not all(_doc_ok(d) and d["coin"] == c for c, d in doc["docs"].items()):
        raise ValueError("a market's document not understood")
    return doc


def pull(root: Path, *, source: str = SOURCE, get=fetch, now_ms: "int | None" = None) -> dict:
    from openinterests.market.oi_levels import safe
    out = root / FOLDER
    said = {"at": int(time.time() * 1000) if now_ms is None else now_ms, "ok": False, "why": None, "source": source}
    try:
        doc = bundle(get(source + "latest.json.gz"))
    except Exception as exc:                            # noqa: BLE001 — unreachable, refused or not understood
        said["why"] = f"not taken ({type(exc).__name__}: {str(exc)[:120]})"
        _write(out / "pull.json", json.dumps(said).encode())
        return said
    names = {"summary.json", "pull.json"}
    for coin, d in doc["docs"].items():
        names.add(f"{safe(coin)}.json")
        _write(out / f"{safe(coin)}.json", json.dumps(d, separators=(",", ":")).encode())
    _write(out / "summary.json", json.dumps({k: doc[k] for k in ("as_of_ms", "collector", "markets")},
                                            separators=(",", ":")).encode())
    for p in out.glob("*.json"):
        if p.name not in names:
            p.unlink()                                  # a market no longer published
    said.update({"ok": True, "as_of_ms": doc["as_of_ms"], "markets": len(doc["docs"])})
    _write(out / "pull.json", json.dumps(said).encode())
    return said


def main(argv=None, environ=None) -> int:
    environ = os.environ if environ is None else environ
    root = Path(environ.get("OI_MOMENTUM_DIR", "/var/lib/openinterests/momentum-breakout"))
    print(json.dumps(pull(root, source=environ.get("OI_LEVELS_SOURCE", SOURCE))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
