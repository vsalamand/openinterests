"""THE PAGES' ENFORCED SCRIPT POLICY — trading plan, lot L6; beta Mainnet mandate rev. 3 §5 (« une politique de contenu
stricte »), risk A1; on every page since framing 91, lot 6 (« la politique de scripts appliquée sur toutes les pages »).
The browser runs our files ('self') and only the inline scripts WE wrote — never one an injection would add.

Each inline script is allowed by its SHA-256, but only when it is ours: one of the page scripts written in the code
(`_static`, allowed whether or not the page carries it), or one of the scripts that carry the render's data, recognised
by their whole shape with their data a JSON document (`SHAPES`) — a call of our own function with data, never code. Any
other inline script, an event handler other than the logo's, a `javascript:` address: refused by the browser.

Two senders, one list. The pages that sign (the asset's page, Settings) carry the desk's policy (`strict`, with the
signer's frame). Every other page carries the dashboard's (`scripts/machine/dashboard_server.py`), which imports
nothing of ours: it reads this list from `scripts/machine/page_scripts.json`, written by

    PYTHONPATH=src python3 -m openinterests.app.policy --write

and compared with the code by tests/test_pages_policy.py."""
from __future__ import annotations

import base64
import functools
import hashlib
import json
import re
import sys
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
#: THE CHART'S CALL WITH ITS DATA (`chart.web_script`), the library a file of the site
_CHART = ('oiTimeframes(document.getElementById("oichart"),document.getElementById("oitf"),', ");")
#: WHERE THE DASHBOARD READS THE LIST
SERVED = Path(__file__).resolve().parents[3] / "scripts" / "machine" / "page_scripts.json"


def _sha(body: str) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(body.encode()).digest()).decode() + "'"


def _bodies(wrapped: str) -> list:
    return _SCRIPT.findall(wrapped)


@functools.lru_cache(maxsize=1)
def _static() -> frozenset:
    """Every inline script the code writes whole, as a page carries it: their hashes."""
    from openinterests.app import asset_page, columns, dashboard, home_page, idea_list, markets_filters
    from openinterests.app import notifications_page, playbook, portfolio_page, profile_page, trades, ui, web
    from openinterests.execution import network
    bodies = [asset_page.SCRIPT, markets_filters.SCRIPT, columns.SCRIPT, columns.PANE_SCRIPT, idea_list.SCRIPT,
              HANDLER, ui.VISITOR_BODY, home_page.JS, dashboard.JS, web.ENTRY_JS]
    for wrapped in (ui.SEARCH_JS, home_page.HOLD, notifications_page.JS, playbook.FICHE_JS,
                    portfolio_page.JOURNAL_FILTER_JS, profile_page.SET_JS, trades.CHIPS_JS, trades.VIEWS_JS):
        bodies += _bodies(wrapped)
    #: THE DECISION PANEL'S SCRIPT, EVERY CASE OF IT (`web.panel_js`): each network's words, each page's panel
    for net in ("testnet", "mainnet"):
        for prepared in (False, True):
            for watch_only in (False, True):
                for chooser in (False, True):
                    bodies.append(web.panel_js(network.where(net), prepared=prepared, watch_only=watch_only,
                                               chooser=chooser))
    return frozenset(_sha(s) for s in bodies)


@functools.lru_cache(maxsize=1)
def shapes() -> tuple:
    """THE SCRIPTS THAT CARRY THE RENDER'S DATA: `(head, tail)`, our exact words before and after, the data between them
    a JSON document — the seed of the asset's page (`ui.seed_script`), the chart's call (`chart.web_script`, its library
    a file or inlined), a former address's redirect (`ui.redirect`)."""
    from openinterests.app import ui
    from openinterests.market import chart
    inlined = (chart.VENDOR.read_text(encoding="utf-8") + chart.DRAW_JS + chart.CVD_JS + chart.SWITCH_JS
               + chart._ind_js() + _CHART[0])
    return (("window.oiNow=", ";" + ui.SEED_GUARD), _CHART, (inlined, _CHART[1]),
            ("location.replace(", " + location.hash)"))


def ours(body: str) -> bool:
    """A script carrying the render's data: exactly our words around it, the data a JSON document."""
    for head, tail in shapes():
        if body.startswith(head) and body.endswith(tail) and len(body) > len(head) + len(tail):
            try:
                json.loads(body[len(head):-len(tail)])
            except ValueError:
                return False
            return True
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


def served() -> dict:
    """WHAT THE DASHBOARD READS (`scripts/machine/page_scripts.json`): the hashes, each shape by its head's SHA-256 and
    length in bytes and its tail (a head is up to the chart library itself), the reads and the images."""
    return {"connect": CONNECT, "img": IMG, "hashes": sorted(_static()),
            "shapes": [{"head_sha256": hashlib.sha256(head.encode()).hexdigest(), "head_length": len(head.encode()),
                        "tail": tail} for head, tail in shapes()]}


def served_text() -> str:
    return json.dumps(served(), indent=1, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit("usage: python3 -m openinterests.app.policy --write")
    SERVED.write_text(served_text())
    print(f"wrote {SERVED}")
