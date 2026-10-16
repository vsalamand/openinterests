"""THE LIST LEAVES AFTER ITS CARDS' PICTURES (Vincent, 2026-10-16): a card opened right after its list waited up to
~45 s for the pictures, drawn in parallel on the 1-vCPU VPS. A new list now waits until each of its recommendations
has its picture, or the pictures' run that saw it has ended — drawn, failed or skipped alike: a failed picture never
holds a list —, and never longer than the pictures unit's own timeout. One rule for every strategy, a close's pass and
« Scan now » alike; that run's end starts the notifier at once. The card's own fallback (`chart.draw_now`, 60 s) stays."""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

from openinterests.research import recommendations_telegram as rt
from openinterests.research.momentum_breakout import chart
from tests.test_recommendations_telegram import CHAT, ETH, JETON, SOL, URL, Scene

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"


def _run(sc, *, wait=rt.PICTURES_WAIT_S):
    return rt.Notifier(root=sc.root, approval_dir=sc.approval, transport=sc.double, jeton=JETON, chat=CHAT,
                       now_ms=sc.t * 1000, url=URL, pictures_wait_s=wait).run()


def _drawn(sc, rec_id):
    p = chart.picture_path(sc.root, rec_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"png")


def test_a_list_waits_for_its_pictures_run_and_a_failed_picture_never_holds_it(tmp_path):
    sc = Scene(tmp_path, SOL, ETH)
    assert _run(sc)["lists"] == [] and not sc.double.envoyes and not sc.proposals()
    _drawn(sc, SOL["id"])                                   # one picture drawn, the other not yet
    sc.t += 60
    assert _run(sc)["lists"] == [] and not sc.double.envoyes

    def broken(p, path):
        raise RuntimeError("no browser")
    #: the pictures' run ends — here without candles for either: each skipped, its card in text
    out = chart.refresh_pictures(sc.root, now_ms=sc.t * 1000, render=broken)
    assert set(out["skipped"]) == {ETH["id"], SOL["id"]}
    sc.t += 5
    assert len(_run(sc)["lists"]) == 1 and len(sc.double.envoyes) == 1
    assert {rt.rec_id_of(p) for p in sc.proposals()} == {SOL["id"], ETH["id"]}


def test_a_list_whose_pictures_are_drawn_leaves_at_once(tmp_path):
    sc = Scene(tmp_path, SOL, ETH)
    _drawn(sc, SOL["id"])
    _drawn(sc, ETH["id"])
    assert len(_run(sc)["lists"]) == 1


def test_a_list_never_waits_longer_than_the_pictures_unit_s_own_timeout(tmp_path):
    unit = (DEPLOY / "openinterests-momentum-charts.service").read_text()
    assert f"TimeoutStartSec={rt.PICTURES_WAIT_S}" in unit.splitlines()
    sc = Scene(tmp_path, SOL)
    first = sc.t
    assert _run(sc)["lists"] == []                          # no picture, no run: held from now
    sc.t = first + rt.PICTURES_WAIT_S - 1
    assert _run(sc)["lists"] == [] and not sc.double.envoyes
    sc.t = first + rt.PICTURES_WAIT_S
    assert len(_run(sc)["lists"]) == 1                      # the bound passed: it leaves without them


def test_a_failed_picture_is_a_run_s_end_too(tmp_path):
    """A picture that fails to draw: the run names it, the list leaves."""
    from tests.test_momentum_chart import CLOSE, H4, candles
    sc = Scene(tmp_path, SOL)
    chart.save_candles(sc.root, {"SOL": candles(CLOSE - H4, n=200, price=110)}, close_ms=CLOSE)

    def broken(p, path):
        raise RuntimeError("no browser")
    out = chart.refresh_pictures(sc.root, now_ms=sc.t * 1000, render=broken)
    assert list(out["failed"]) == [SOL["id"]] and not chart.picture_path(sc.root, SOL["id"]).exists()
    assert len(_run(sc)["lists"]) == 1


def test_the_notifier_in_production_waits_for_the_pictures(tmp_path):
    spec = importlib.util.spec_from_file_location("mn_pictures", ROOT / "scripts" / "machine" / "momentum_notify.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    sc = Scene(tmp_path, SOL)
    environ = {"OI_MOMENTUM_DIR": str(sc.root), "OI_APPROVAL_DIR": str(sc.approval), "OI_TG_TOKEN_AGENT": JETON,
               "OI_TG_CHAT_AGENT": str(CHAT)}
    assert script.main(environ, transport=sc.double, clock=lambda: sc.t) == 0
    assert not sc.double.envoyes                            # held: no picture, no run yet
    _drawn(sc, SOL["id"])
    sc.t += 60
    assert script.main(environ, transport=sc.double, clock=lambda: sc.t) == 0
    assert len(sc.double.envoyes) == 1


def _lines(text):
    return [x for x in text.splitlines() if x and not x.startswith("#")]


def test_the_pictures_run_s_end_starts_the_notifier_at_once_whatever_its_outcome():
    """`ExecStopPost` runs after the run's end — drawn, failed or stopped at its timeout —: the list then leaves
    without waiting for the notifier's next minute; the leading « - »: starting it never fails the pictures' unit."""
    unit = _lines((DEPLOY / "openinterests-momentum-charts.service").read_text())
    assert "ExecStopPost=-/bin/systemctl start --no-block openinterests-momentum-notify.service" in unit
    assert "TimeoutStartSec=300" in unit


def test_every_pass_draws_the_pictures_before_the_notifier_can_list():
    """The engine's pass and « Scan now » start the pictures' run once their recommendations are written."""
    for name in ("openinterests-strategies-engine.service", "openinterests-strategies-scan.service"):
        unit = _lines((DEPLOY / name).read_text())
        posts = [x for x in unit if x.startswith("ExecStartPost=")]
        assert any("openinterests-momentum-charts.service" in x for x in posts), name


def test_the_card_still_draws_its_own_picture_within_sixty_seconds():
    assert chart.DRAW_WAIT_S == 60 and chart.PICTURES_UNIT == "openinterests-momentum-charts.service"
    assert re.search(r"def draw_now\(\*, run=None, timeout_s: int = DRAW_WAIT_S\)", (
        ROOT / "src" / "openinterests" / "research" / "momentum_breakout" / "chart.py").read_text())
