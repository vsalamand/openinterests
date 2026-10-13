"""THE SPOT COLLECTOR'S UNIT (swing product mandate, lot 5, §0bis.2): one run every 5 minutes, off the
capture and the 4h detection, public reads, no key; and what it changes in the campaign's GO footprint,
said exactly — the unit, its script and the spot modules that script imports, nothing else."""
from pathlib import Path

from openinterests.research.momentum_breakout import campaign

DEPLOY = Path(__file__).resolve().parents[1] / "deploy"


def test_the_collector_runs_every_5_minutes_off_the_capture_and_the_4h_detection():
    timer = (DEPLOY / "openinterests-spot-collect.timer").read_text()
    assert "OnCalendar=*-*-* *:03/5:30 UTC" in timer
    unit = (DEPLOY / "openinterests-spot-collect.service").read_text()
    assert "ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/spot_collect.py" in unit
    assert "Environment=OI_SPOT_DIR=/var/lib/openinterests/spot" in unit
    assert "Type=oneshot" in unit and "MemoryMax=150M" in unit and "TimeoutStartSec=280" in unit
    settings = [l for l in unit.splitlines() if not l.startswith("#")]
    assert [l for l in settings if l.startswith("Environment")] == ["Environment=OI_SPOT_DIR=/var/lib/openinterests/spot"]


def test_the_unit_brings_its_script_and_the_spot_collectors_into_the_footprint_and_nothing_else():
    assert sorted(n for n in campaign.modules_digest() if "spot" in n) == [
        "deploy/openinterests-spot-collect.service", "research/spot/__init__.py", "research/spot/binance.py",
        "research/spot/binance_spot.json", "research/spot/coinbase.py", "research/spot/coinbase_trades.json",
        "research/spot/coinbase_trades.py", "research/spot/coinbase_usd.json", "research/spot/lists.py",
        "research/spot/store.py", "scripts/machine/spot_collect.py"]
