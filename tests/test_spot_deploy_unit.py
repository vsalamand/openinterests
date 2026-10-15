"""THE SPOT COLLECTOR'S UNIT (swing product mandate, lot 5, §0bis.2; minimal scope decided by Vincent on
2026-10-14): Coinbase spot trades only, every 5 minutes off the capture and the 4h detection, public
reads, no key; outside the campaign's GO footprint since 2026-10-15 (the digest covers the order path only),
no candle source."""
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


def test_the_collector_stays_out_of_the_footprint_only_the_engine_s_spot_reads_are_in():
    """REVERSED ON 2026-10-15 (Vincent, « l'exploitation minimale »): the GO's digest covers the order path only;
    the collector decides no order — its unit, its script, its collector and its store leave the footprint.
    What stays is what the strategies' engine reads (the lists and the live reads) and the data beside them.
    Since the aggregated spot CVD (#975, 2026-10-15), the live reads import the spot store's READER
    (`spot.store.read`, Coinbase's 4h measures): that module joins the import closure; the collector's unit and
    script stay out."""
    assert sorted(n for n in campaign.modules_digest() if "spot" in n) == [
        "research/spot/__init__.py", "research/spot/binance_spot.json", "research/spot/coinbase_trades.json",
        "research/spot/coinbase_usd.json", "research/spot/lists.py", "research/spot/live.py",
        "research/spot/store.py"]
    assert not [n for n in campaign.modules_digest() if "spot-trades" in n or "spot_trades" in n or "spot_collect" in n]
