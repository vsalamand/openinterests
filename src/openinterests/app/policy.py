"""THE STRICT CONTENT POLICY OF THE PAGES THAT SIGN — trading plan, lot L6; beta Mainnet mandate rev. 3 §5 (« une
politique de contenu stricte »), risk A1. The asset's page and Settings carry the signer's frame: on them the browser
runs our files ('self') and only the inline scripts WE wrote — never one an injection would add.

Each inline script is allowed by its SHA-256, computed at render, but only when it is ours: one of the page scripts
written in the code (`_STATIC`, allowed whether or not the page carries it), or one of the two scripts that carry the render's data, recognised by their
whole shape with their data a JSON document — a call of our own function with data, never code. Any other inline
script, an event handler other than the logo's, a `javascript:` address: refused by the browser. Every other page keeps
the policy in report only (`scripts/machine/dashboard_server.py`, `FRAMING`)."""
from __future__ import annotations

import base64
import functools
import hashlib
import json
import re

#: THE LOGO'S ONE HANDLER, ON EVERY PAGE THAT DRAWS A MARKET (`ui.logo`, the columns' rows): allowed by its hash alone
HANDLER = "this.style.visibility='hidden'"
#: WHERE THE PAGES READ (the policy reported until now; L5: the browser reads Hyperliquid itself). Binance USDⓈ-M's
#: klines for the CVD Perps pane (framing 88, lot 5, mock-ups v9b §2: CORS open; a refusal, « Not available »)
CONNECT = ("'self' https://api.hyperliquid.xyz wss://api.hyperliquid.xyz https://api.hyperliquid-testnet.xyz "
           "wss://api.hyperliquid-testnet.xyz https://data-api.binance.vision https://api.exchange.coinbase.com "
           "https://fapi.binance.com")
_SCRIPT = re.compile(r"<script[^>]*>(.*?)</script>", re.S | re.I)
#: THE TWO SCRIPTS THAT CARRY THE RENDER'S DATA, by what precedes and follows it (`ui.seed_script`, `chart.web_script`)
_CHART = ('oiTimeframes(document.getElementById("oichart"),document.getElementById("oitf"),', ");")


def _sha(body: str) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(body.encode()).digest()).decode() + "'"


@functools.lru_cache(maxsize=1)
def _static() -> frozenset:
    from openinterests.app import asset_page, ui
    from openinterests.app import columns, idea_list, markets_filters
    return frozenset(_sha(s) for s in (asset_page.SCRIPT, markets_filters.SCRIPT, columns.SCRIPT,
                                       columns.PANE_SCRIPT, idea_list.SCRIPT, HANDLER, ui.VISITOR_BODY))


def ours(body: str) -> bool:
    """A script carrying the render's data: exactly our words around it, the data a JSON document."""
    from openinterests.app import ui
    for head, tail in (("window.oiNow=", ";" + ui.SEED_GUARD), _CHART):
        if body.startswith(head) and body.endswith(tail) and len(body) > len(head) + len(tail):
            try:
                json.loads(body[len(head):-len(tail)])
            except ValueError:
                return False
            return True
    return False


def strict(page: str, signer: "str | None") -> str:
    """The page's enforced policy: our files, our inline scripts by hash, our reads, the signer's frame."""
    hashes = set(_static())
    hashes |= {_sha(body) for body in _SCRIPT.findall(page) if ours(body)}
    frames = "'self'" + (f" {signer}" if signer else "")
    return (f"script-src 'self' 'unsafe-hashes' {' '.join(sorted(hashes))}; connect-src {CONNECT}; "
            f"frame-src {frames}")
