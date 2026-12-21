"""WHAT MAINNET RECEIVES OF THE OI LEVELS (study 102-oi-levels, slice 1): one file, the collector's public bundle, pulled
over HTTPS by `scripts/machine/oi_levels_pull.py`. Aggregates only: a file carrying an account's address is refused
whole and nothing is replaced; a source away leaves the documents to age, never an error."""
from __future__ import annotations

import gzip
import importlib.util
import json
from pathlib import Path

from openinterests.market import oi_levels as L

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("oi_levels_pull", ROOT / "scripts" / "machine" / "oi_levels_pull.py")
pull = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pull)
NOW = 1_800_000_000_000
SRC = "https://collector.example/public/oi-levels/"


def doc(coin="BTC", at=NOW):
    return L.aggregate(coin, [(1.0, 100.0, 80.0, at), (-1.0, 101.0, 120.0, at)], mark=100.0, oi=10.0, now_ms=at)


def bundle(docs):
    lines = [L.summary_line(d) for d in docs.values()]
    return gzip.compress(json.dumps({"as_of_ms": NOW, "collector": {"accounts": 2}, "markets": lines,
                                     "docs": docs}).encode())


def serve(files):
    def get(url):
        if url not in files:
            raise OSError("404")
        return files[url]
    return get


def test_the_one_file_is_written_per_market_with_its_summary(tmp_path):
    files = {SRC + "latest.json.gz": bundle({"BTC": doc(), "xyz:GOLD": doc("xyz:GOLD")})}
    said = pull.pull(tmp_path, source=SRC, get=serve(files), now_ms=NOW)
    out = tmp_path / "oi-levels"
    assert said["ok"] and said["markets"] == 2 and said["why"] is None
    assert json.loads((out / "BTC.json").read_text()) == doc()
    assert json.loads((out / "xyz_GOLD.json").read_text())["coin"] == "xyz:GOLD"
    summary = json.loads((out / "summary.json").read_text())
    assert [m["coin"] for m in summary["markets"]] == ["BTC", "xyz:GOLD"] and "docs" not in summary
    assert L.nearest(summary["markets"][0], "long_liq", NOW) not in (L.STALE, L.NOT_READ)


def test_a_file_carrying_an_address_is_refused_whole_and_nothing_replaced(tmp_path):
    pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle({"BTC": doc()})}), now_ms=NOW)
    before = (tmp_path / "oi-levels" / "BTC.json").read_bytes()
    leaked = doc(at=NOW + 300_000)
    leaked["coverage"]["largest"] = "0x" + "ab" * 20
    said = pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle({"BTC": leaked})}),
                     now_ms=NOW + 300_000)
    assert not said["ok"] and "address" in said["why"]
    assert (tmp_path / "oi-levels" / "BTC.json").read_bytes() == before


def test_a_source_away_replaces_nothing_and_the_documents_age_to_not_read(tmp_path):
    pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle({"BTC": doc()})}), now_ms=NOW)
    said = pull.pull(tmp_path, source=SRC, get=serve({}), now_ms=NOW + 2 * L.NOT_READ_MS)
    assert not said["ok"] and "OSError" in said["why"]
    line = json.loads((tmp_path / "oi-levels" / "summary.json").read_text())["markets"][0]
    assert L.nearest(line, "long_liq", NOW + 2 * L.NOT_READ_MS) == L.NOT_READ
    assert json.loads((tmp_path / "oi-levels" / "pull.json").read_text())["ok"] is False
    assert pull.main([], {"OI_MOMENTUM_DIR": str(tmp_path), "OI_LEVELS_SOURCE": "http://127.0.0.1:9/"}) == 0


def test_a_market_no_longer_published_is_removed(tmp_path):
    pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle({"BTC": doc(), "ETH": doc("ETH")})}),
              now_ms=NOW)
    pull.pull(tmp_path, source=SRC, get=serve({SRC + "latest.json.gz": bundle({"BTC": doc()})}), now_ms=NOW)
    assert not (tmp_path / "oi-levels" / "ETH.json").exists() and (tmp_path / "oi-levels" / "BTC.json").exists()


def test_the_pull_reads_no_hyperliquid_and_its_unit_runs_on_mainnet_only_as_narrow_as_the_flow():
    text = (ROOT / "scripts" / "machine" / "oi_levels_pull.py").read_text()
    assert "api.hyperliquid" not in text and "hl_info" not in text
    import sys
    sys.path.insert(0, str(ROOT / "deploy" / "mainnet"))
    import units as U
    assert "openinterests-oi-levels-pull.timer" in U.RENDERED and "openinterests-positions.service" in U.LEFT_OUT
    rendered = U.render("openinterests-oi-levels-pull.service",
                        (ROOT / "deploy" / "openinterests-oi-levels-pull.service").read_text())
    assert f"ReadWritePaths={U.ENGINE_WRITES}" in rendered.splitlines()
    assert "Environment=OI_NETWORK=mainnet" in rendered.splitlines()
    env = (ROOT / "deploy" / "mainnet-env.sh").read_text()
    assert "oi-levels-pull.timer)" in env and "oi-levels-pull.*)" in env


def test_the_closed_testnet_site_serves_the_public_aggregates_only():
    closed = (ROOT / "deploy" / "gate" / "testnet-closed.caddy").read_text()
    assert "handle_path /public/oi-levels/* {\n\t\troot * /var/lib/openinterests/positions/public/oi-levels" in closed
    assert "browse" not in closed and pull.SOURCE == "https://testnet.openinterests.trade/public/oi-levels/"
