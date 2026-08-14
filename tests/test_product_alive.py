"""THE CHECK THAT WAS MISSING, AND IT COST TWO DAYS OF PRODUCT.

Found 2026-08-14: the last real brief dated from the 12th. The cron
fired every morning, the run started, the generation was paid for, and
the integrity gate rejected the brief on a provenance check that could
not pass — cron.log said so, in writing, every single morning.

Every check in this project watched a MECHANISM: does a workflow call
its runner, is a journal gitignored, is a unit active. None watched the
only thing the reader cares about — did a brief come OUT.
"""
import importlib.util
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

_s = importlib.util.spec_from_file_location(
    "health_check", REPO / "deploy" / "health_check.py")
hc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(hc)

#: 2026-08-14 12:00 UTC — a Friday, the day the outage was found.
NOW = int(datetime(2026, 8, 14, 12, tzinfo=timezone.utc).timestamp())


def _repo(tmp_path, names=()):
    """A briefs/ directory holding exactly these filenames. THE DATE
    LIVES IN THE NAME — writing the files in any order, at any mtime,
    must not change a single verdict below."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "briefs").mkdir(exist_ok=True)
    for name in names:
        (tmp_path / "briefs" / name).write_text("x", encoding="utf-8")
    return tmp_path


def test_a_product_that_stopped_shipping_is_RED(tmp_path):
    """The real defect, in one assertion: two days with no brief while
    everything else was green."""
    r = _repo(tmp_path, ["2026-08-12-BTC.md"])
    ok, why = hc.product_is_alive(NOW, repo=r)
    assert ok is False
    assert "stopped shipping" in why and "2026-08-12-BTC.md" in why


def test_a_fresh_brief_is_green(tmp_path):
    r = _repo(tmp_path, ["2026-08-14-BTC.md"])
    ok, why = hc.product_is_alive(NOW, repo=r)
    assert ok is True and "5h old" in why


def test_the_weekend_does_not_cry_wolf(tmp_path):
    """36h and not 24: an alarm that screams every Saturday is an alarm
    that gets turned off."""
    r = _repo(tmp_path, ["2026-08-13-BTC.md"])
    assert hc.product_is_alive(NOW, repo=r)[0] is True


def test_a_panel_file_is_not_a_product(tmp_path):
    """A panel is a {date}-*.md like a brief. Counting it as product
    would mute the alarm exactly when the brief is missing but the
    review still runs — which is what happened on the 13th."""
    r = _repo(tmp_path, ["2026-08-12-BTC.md", "2026-08-14-panel-BTC.md"])
    assert hc.product_is_alive(NOW, repo=r)[0] is False


def test_no_brief_at_all_is_red(tmp_path):
    ok, why = hc.product_is_alive(NOW, repo=_repo(tmp_path))
    assert ok is False and "EVER" in why


def test_the_mtime_cannot_paint_a_dead_product_green(tmp_path):
    """A re-clone, a checkout, a backup restore all refresh mtimes. The
    first version read st_mtime, so any of them bought a dead product
    another 36h of green — on the very check that exists to close that
    class. Every file here is written NOW; only the names are old."""
    import os
    r = _repo(tmp_path, ["2026-08-10-BTC.md", "2026-08-11-ETH.md"])
    for f in (r / "briefs").glob("*.md"):
        os.utime(f, (NOW, NOW))          # freshly touched, as after a clone
    ok, why = hc.product_is_alive(NOW, repo=r)
    assert ok is False, why


def test_check_ins_alone_do_not_count_as_the_product(tmp_path):
    """A check-in day writes {date}-{ASSET}-checkin.md. Counting it as
    the product keeps the surface green through a week in which every
    FULL brief died at the gate — the same green-by-absence, one level
    down."""
    r = _repo(tmp_path, ["2026-08-01-BTC.md",            # full, 13 days old
                         "2026-08-13-BTC-checkin.md",
                         "2026-08-14-BTC-checkin.md"])
    ok, why = hc.product_is_alive(NOW, repo=r)
    assert ok is False
    assert "FULL brief" in why and "2026-08-01-BTC.md" in why


def test_a_check_in_day_with_a_recent_full_brief_is_green(tmp_path):
    """The nominal week: a full brief Monday/Thursday, check-ins
    between. Nothing to shout about."""
    r = _repo(tmp_path, ["2026-08-13-BTC.md", "2026-08-14-BTC-checkin.md"])
    assert hc.product_is_alive(NOW, repo=r)[0] is True
