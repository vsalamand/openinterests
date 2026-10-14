"""THE SPOT COLLECTOR'S UNIT (swing product mandate, lot 5, §0bis.2; minimal scope decided by Vincent on
2026-10-14): Coinbase spot trades only, every 5 minutes off the capture and the 4h detection, public
reads, no key; and what it changes in the campaign's GO footprint, said exactly — the unit, its script
and the trades collector's modules and lists, no candle source."""
from pathlib import Path

from openinterests.research.momentum_breakout import campaign

DEPLOY = Path(__file__).resolve().parents[1] / "deploy"


def test_the_unit_runs_the_trades_alone_every_5_minutes_off_the_capture_and_the_4h_detection():
    timer = (DEPLOY / "openinterests-spot-trades.timer").read_text()
    assert "OnCalendar=*-*-* *:03/5:30 UTC" in timer
    unit = (DEPLOY / "openinterests-spot-trades.service").read_text()
    assert "ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/spot_trades.py" in unit
    assert "Type=oneshot" in unit and "MemoryMax=150M" in unit and "TimeoutStartSec=280" in unit
    settings = [l for l in unit.splitlines() if not l.startswith("#")]
    assert [l for l in settings if l.startswith("Environment")] == ["Environment=OI_SPOT_DIR=/var/lib/openinterests/spot"]
    assert not list(DEPLOY.glob("openinterests-spot-collect*"))          # the all-sources run has no unit


def test_the_unit_brings_its_script_and_the_trades_collector_into_the_footprint_and_nothing_else():
    assert sorted(n for n in campaign.modules_digest() if "spot" in n) == [
        "deploy/openinterests-spot-trades.service", "research/spot/__init__.py", "research/spot/binance_spot.json",
        "research/spot/coinbase_trades.json", "research/spot/coinbase_trades.py", "research/spot/coinbase_usd.json",
        "research/spot/lists.py", "research/spot/live.py", "research/spot/store.py", "scripts/machine/spot_trades.py"]
