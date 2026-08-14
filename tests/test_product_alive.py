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
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

_s = importlib.util.spec_from_file_location(
    "health_check", REPO / "deploy" / "health_check.py")
hc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(hc)

NOW = 1_786_700_000


def _repo(tmp_path, briefs=()):
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "briefs").mkdir(exist_ok=True)
    for name, age_h in briefs:
        f = tmp_path / "briefs" / name
        f.write_text("x", encoding="utf-8")
        os.utime(f, (NOW - age_h * 3600, NOW - age_h * 3600))
    return tmp_path


def test_a_product_that_stopped_shipping_is_RED(tmp_path):
    """The real defect, in one assertion: 48h with no brief while
    everything else was green."""
    r = _repo(tmp_path, briefs=[("2026-08-12-BTC.md", 48)])
    ok, why = hc.product_is_alive(NOW, repo=r)
    assert ok is False
    assert "48h old" in why and "stopped shipping" in why


def test_a_fresh_brief_is_green(tmp_path):
    r = _repo(tmp_path, briefs=[("2026-08-14-BTC.md", 3)])
    ok, why = hc.product_is_alive(NOW, repo=r)
    assert ok is True and "3h old" in why


def test_the_weekend_does_not_cry_wolf(tmp_path):
    """36h and not 24: the weekend carries no full brief, and an alarm
    that screams every Saturday is an alarm that gets turned off."""
    r = _repo(tmp_path, briefs=[("2026-08-13-BTC.md", 30)])
    assert hc.product_is_alive(NOW, repo=r)[0] is True


def test_a_panel_file_is_not_a_product(tmp_path):
    """A panel is a {date}-*.md like a brief. Counting it as product
    would mute the alarm exactly when the brief is missing but the
    review still runs — which is what happened on the 13th."""
    r = _repo(tmp_path, briefs=[("2026-08-12-BTC.md", 48),
                                ("2026-08-14-panel-BTC.md", 1)])
    assert hc.product_is_alive(NOW, repo=r)[0] is False


def test_no_brief_at_all_is_red(tmp_path):
    r = _repo(tmp_path)
    ok, why = hc.product_is_alive(NOW, repo=r)
    assert ok is False and "EVER" in why
