"""A MARKET'S IMAGE IS HYPERLIQUID'S, BY HYPERLIQUID'S OWN NAME FOR IT (Vincent, 2026-11-27: « beaucoup d'images
d'assets manquent, notamment sur la page Markets »). Hyperliquid names a thousand-unit market's icon after its token
(its app, `config` bundle: `e.startsWith("k") && !e.startsWith("km:") ? e.slice(1) : e`): `kPEPE` is drawn from
`PEPE.svg`, `kPEPE.svg` answers its app's HTML page. Every surface that draws a market — the server's rows, Markets'
script, the left pane, the lists the browser draws — asks that one name."""
from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from openinterests.app import columns, ui

BASE = "https://app.hyperliquid.xyz/coins/"


@pytest.mark.parametrize("coin, name", [("kPEPE", "PEPE"), ("kBONK", "BONK"), ("BTC", "BTC"), ("xyz:NVDA", "xyz:NVDA"),
                                        ("km:US500", "km:US500"), ("KAITO", "KAITO")])
def test_the_server_s_logo_asks_hyperliquid_s_name(coin, name):
    assert f'src="{BASE}{name}.svg"' in ui.logo(coin)
    assert ui.logo_url(coin) == f"{BASE}{name}.svg"


def test_the_browser_draws_the_same_name_in_every_script():
    """Markets' rows (`columns.SCRIPT`'s `lg` and `row`), the asset's pane (`PANE_SCRIPT`): no address written apart."""
    for script in (columns.SCRIPT, columns.PANE_SCRIPT):
        assert script.count('"https://app.hyperliquid.xyz/coins/"') == 1, "one place builds the address"
    node = shutil.which("node")
    if node is None:
        pytest.skip("no node")
    fn = re.search(r"function logoUrl\(c\)\{.*?\}\n", columns.SCRIPT, re.S).group(0)
    coins = ["kPEPE", "kBONK", "BTC", "xyz:NVDA", "km:US500", "KAITO"]
    out = subprocess.run([node, "-e", fn + f"console.log(JSON.stringify({json.dumps(coins)}.map(logoUrl)))"],
                         capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [ui.logo_url(c) for c in coins]
