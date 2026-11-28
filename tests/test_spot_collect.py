"""ONE RUN OF THE SPOT COLLECTOR (swing product mandate, lot 5): refused without its store or next to
a key; the Coinbase trades first, then the candle sources, each failure named and the others run; the
weight limit read from one symbol's exchangeInfo, never the full one."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from openinterests.market.spot import binance

_SPEC = importlib.util.spec_from_file_location(
    "spot_collect_script", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "spot_collect.py")
script = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(script)


def _sources(ran, fail=()):
    def source(name):
        def run(now):
            ran.append((name, now))
            if name in fail:
                raise OSError("down")
            return {"written": 3, "requests": 2, "failed": []}
        return run
    return {n: source(n) for n in ("coinbase trades", "binance spot", "coinbase candles")}


def test_the_run_is_refused_without_its_store_or_next_to_a_key(tmp_path, capsys):
    ran = []
    assert script.main({}, sources=_sources(ran)) == 2
    assert script.main({"OI_SPOT_DIR": str(tmp_path), "OI_TG_KEY": "x"}, sources=_sources(ran)) == 2
    assert ran == [] and "refused" in capsys.readouterr().err


def test_the_trades_run_first_and_a_failure_is_named_while_the_others_run(tmp_path, capsys):
    ran = []
    env = {"OI_SPOT_DIR": str(tmp_path)}
    assert script.main(env, clock=lambda: 1_791_878_400.5, sources=_sources(ran)) == 0
    assert ran == [("coinbase trades", 1_791_878_400_500), ("binance spot", 1_791_878_400_500),
                   ("coinbase candles", 1_791_878_400_500)]
    ran.clear()
    assert script.main(env, clock=lambda: 0, sources=_sources(ran, fail={"binance spot"})) == 1
    assert [n for n, _ in ran] == ["coinbase trades", "binance spot", "coinbase candles"]
    assert "binance spot failed: binance spot unavailable (OSError)" in capsys.readouterr().err


def test_the_weight_limit_is_read_from_one_symbol_never_the_full_exchange_info():
    assert binance.INFO == "https://data-api.binance.vision/api/v3/exchangeInfo?symbol=BTCUSDT"
