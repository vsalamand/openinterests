"""THE PAGES' ENFORCED SCRIPT POLICY — trading plan, lot L6; beta Mainnet mandate rev. 3 §5 (« une politique de contenu
stricte »), risk A1; on every page since framing 91, lot 6 (« la politique de scripts appliquée sur toutes les pages »).
The browser runs our files ('self') and only the inline scripts WE wrote — never one an injection would add.

Each inline script is allowed by its SHA-256, but only when it is ours: one of the page scripts written in the code
(allowed whether or not the page carries it), or one of the scripts that carry the render's data, recognised by their
whole shape with their data a JSON document — a call of our own function with data, never code. Any other inline script,
an event handler other than the logo's, a `javascript:` address: refused by the browser.

ONE LIST, TWO SENDERS. The list is made from the code by `app.page_scripts` and written to
`scripts/machine/page_scripts.json` (`PYTHONPATH=src python3 -m openinterests.app.page_scripts --write`; compared with
the code by tests/test_pages_policy.py). The pages that sign (the asset's page, Settings) carry the desk's policy
(`strict`, with the signer's frame); every other page the dashboard's (`scripts/machine/dashboard_server.py`, which
imports nothing of ours), both read from that file. This module imports nothing of ours either: no page module joins
a service's reach through it."""
from __future__ import annotations

import base64
import functools
import hashlib
import json
import re
from pathlib import Path

#: THE LOGO'S ONE HANDLER, ON EVERY PAGE THAT DRAWS A MARKET (`ui.logo`, the columns' rows): allowed by its hash alone
HANDLER = "this.style.visibility='hidden'"
#: WHERE THE PAGES READ (the policy reported until now; L5: the browser reads Hyperliquid itself). Binance USDⓈ-M's
#: klines for the CVD Perps pane (framing 88, lot 5, mock-ups v9b §2: CORS open; a refusal, « Not available »)
CONNECT = ("'self' https://api.hyperliquid.xyz wss://api.hyperliquid.xyz https://api.hyperliquid-testnet.xyz "
           "wss://api.hyperliquid-testnet.xyz https://data-api.binance.vision https://api.exchange.coinbase.com "
           "https://fapi.binance.com")
#: WHAT THE PAGES SHOW: our files, the inline SVG and placeholders, Hyperliquid's coin logos
IMG = "'self' data: https://app.hyperliquid.xyz"
_SCRIPT = re.compile(r"<script[^>]*>(.*?)</script>", re.S | re.I)
#: THE LIST, IN THE RELEASE'S TREE
SERVED = Path(__file__).resolve().parents[3] / "scripts" / "machine" / "page_scripts.json"


def _sha(body: str) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(body.encode()).digest()).decode() + "'"


@functools.lru_cache(maxsize=1)
def _served() -> dict:
    return json.loads(SERVED.read_text(encoding="utf-8"))


def _static() -> frozenset:
    """Every inline script the code writes whole: their hashes."""
    return frozenset(_served()["hashes"])


#: WHAT A SHAPE'S DATA MAY BE: any JSON document (a seed, a chart's data), or a JSON string that is a path of our own
#: site — one « / », then never a second nor a backslash, printable ASCII only: never a scheme, never `//host`, never
#: `/\host` nor a tab a browser drops (adversarial review of c57d13c4, finding 1: a redirect to another site matched)
JSON, PATH = "json", "path"
_PATH = re.compile(r"/(?![/\\])[!-\[\]-~]*")


def _data_ours(kind: str, middle: bytes) -> bool:
    try:
        got = json.loads(middle)
    except ValueError:
        return False
    return kind == JSON or kind == PATH and isinstance(got, str) and _PATH.fullmatch(got) is not None


def ours(body: str) -> bool:
    """A script carrying the render's data: exactly our words around it — the head known by its SHA-256 and length, the
    tail by itself —, the data between them its shape's kind (`JSON`, `PATH`)."""
    raw = body.encode()
    for s in _served()["shapes"]:
        n, tail = s["head_length"], s["tail"].encode()
        if len(raw) > n + len(tail) and raw.endswith(tail) and hashlib.sha256(raw[:n]).hexdigest() == s["head_sha256"]:
            return _data_ours(s["data"], raw[n:len(raw) - len(tail)])
    return False


def scripts(page: str) -> str:
    """A page's script policy: our files, our inline scripts by hash, our reads, our images."""
    hashes = set(_static())
    hashes |= {_sha(body) for body in _SCRIPT.findall(page) if ours(body)}
    return f"script-src 'self' 'unsafe-hashes' {' '.join(sorted(hashes))}; connect-src {CONNECT}; img-src {IMG}"


def strict(page: str, signer: "str | None") -> str:
    """The policy of a page that signs: its script policy and the signer's frame."""
    frames = "'self'" + (f" {signer}" if signer else "")
    return f"{scripts(page)}; frame-src {frames}"
