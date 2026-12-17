"""ONE RUN OF THE COINBASE TRADES COLLECTOR (Vincent, 2026-10-14): trades only — the entry point imports
no candle source; refused without its store or next to a key; exit 0 when only some markets fail,
1 on a global failure."""
from __future__ import annotations

import ast
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "machine" / "spot_trades.py"
_SPEC = importlib.util.spec_from_file_location("spot_trades_script", SCRIPT)
script = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(script)


def _collect(polled, failed):
    def collect(root, *, now_ms, hourly=frozenset()):
        return {"polled": polled, "written": 4, "requests": polled, "failed": [f"P{i} (HTTPError 429)"
                                                                               for i in range(failed)]}
    return collect


def test_the_entry_point_runs_the_trades_alone():
    names = {n.module for n in ast.walk(ast.parse(SCRIPT.read_text())) if isinstance(n, ast.ImportFrom)}
    imported = {a.name for n in ast.walk(ast.parse(SCRIPT.read_text())) if isinstance(n, ast.ImportFrom)
                for a in n.names}
    assert "openinterests.market.spot" in names and imported & {"binance", "coinbase"} == set()
    assert "coinbase_trades" in imported


def test_refused_without_its_store_or_next_to_a_key(tmp_path):
    assert script.main({}, collect=_collect(1, 0)) == 2
    assert script.main({"OI_SPOT_DIR": str(tmp_path), "HL_SECRET": "x"}, collect=_collect(1, 0)) == 2


def test_some_markets_failing_exit_0_every_market_failing_exits_1(tmp_path, capsys):
    env = {"OI_SPOT_DIR": str(tmp_path)}
    assert script.main(env, collect=_collect(3, 0)) == 0
    assert script.main(env, collect=_collect(3, 2)) == 0
    assert "P0 (HTTPError 429); P1 (HTTPError 429)" in capsys.readouterr().err
    assert script.main(env, collect=_collect(3, 3)) == 1
    assert script.main(env, collect=_collect(0, 0)) == 0              # nothing due this run


def test_a_store_that_cannot_be_written_is_a_global_failure(tmp_path):
    def broken(root, *, now_ms, hourly=frozenset()):
        raise PermissionError("read-only")
    assert script.main({"OI_SPOT_DIR": str(tmp_path)}, collect=broken) == 1


def test_the_products_spotting_watches_are_passed_to_the_collector(tmp_path):
    """epic-spotting-notifications, AD-4: the watched products made due after each 1h close."""
    import json
    import time
    (tmp_path / "coinbase" / "trades").mkdir(parents=True)
    (tmp_path / "coinbase" / "trades" / "watched.json").write_text(
        json.dumps({"products": ["SOL-USD"], "t_ms": int(time.time() * 1000)}))
    seen = []

    def collect(root, *, now_ms, hourly=frozenset()):
        seen.append(hourly)
        return {"polled": 1, "written": 1, "requests": 1, "failed": []}
    assert script.main({"OI_SPOT_DIR": str(tmp_path)}, collect=collect) == 0
    assert seen == [frozenset({"SOL-USD"})]
