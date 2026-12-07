"""A MARKET'S IMAGE IS HYPERLIQUID'S, BY HYPERLIQUID'S OWN NAME FOR IT (Vincent, 2026-11-27: « beaucoup d'images
d'assets manquent, notamment sur la page Markets »). Hyperliquid names a thousand-unit market's icon after its token
(its app, `config` bundle: `e.startsWith("k") && !e.startsWith("km:") ? e.slice(1) : e`): `kPEPE` is drawn from
`PEPE.svg`, `kPEPE.svg` answers its app's HTML page. Every image a page draws by the market's name and refused — the
server's rows, Markets' and the pane's scripts — is asked again by Hyperliquid's in the pages' shared script
(`ui.LOGO_JS`); the pinned pages untouched."""
from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from openinterests.app import ui
from tests.test_asset_page import browser  # noqa: F401 — the fixture

CASES = [("kPEPE", "PEPE"), ("kBONK", "BONK"), ("BTC", "BTC"), ("xyz:NVDA", "xyz:NVDA"), ("km:US500", "km:US500"),
         ("KAITO", "KAITO")]


def test_the_shared_script_names_it_as_hyperliquid_does():
    node = shutil.which("node")
    if node is None:
        pytest.skip("no node")
    fn = re.search(r"function oiLogoName\(c\)\{.*?\}\n", ui.LOGO_JS, re.S).group(0)
    coins = [c for c, _ in CASES]
    out = subprocess.run([node, "-e", fn + f"console.log(JSON.stringify({json.dumps(coins)}.map(oiLogoName)))"],
                         capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [n for _, n in CASES]
    assert ui.LOGO_JS in ui.assets()[ui.SCRIPT_FILE]


#: AN ICON HYPERLIQUID DOES NOT SERVE FOR A BUILDER'S MARKET, THE SAME TICKER'S ON ANOTHER DEX (Vincent, 2026-11-27 « ok
#: go »: about twelve of the 46 Markets icons still empty after #1556 — `io:NVDA` drawn from `xyz:NVDA.svg`): the names
#: asked in turn after the market's own refused — Hyperliquid's name for it, the builder `xyz`'s, then its own dex's
NAMES = [("io:NVDA", ["xyz:NVDA", "NVDA"]), ("xyz:NVDA", ["NVDA"]), ("flx:kPEPE", ["xyz:kPEPE", "PEPE"]),
         ("kPEPE", ["PEPE"]), ("BTC", []), ("km:US500", ["xyz:US500", "US500"])]


def test_a_builder_s_market_asks_the_same_ticker_on_another_dex_in_turn():
    node = shutil.which("node")
    if node is None:
        pytest.skip("no node")
    fns = "".join(re.search(rf"function {f}\(c\)\{{.*?\}}\n(?=\S)", ui.LOGO_JS, re.S).group(0)
                  for f in ("oiLogoName", "oiLogoNames"))
    coins = [c for c, _ in NAMES]
    out = subprocess.run([node, "-e", fns + f"console.log(JSON.stringify({json.dumps(coins)}.map(oiLogoNames)))"],
                         capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [n for _, n in NAMES]
