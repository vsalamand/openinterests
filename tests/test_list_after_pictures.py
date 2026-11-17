"""THE LIST LEAVES AFTER ITS CARDS' PICTURES (Vincent, 2026-10-16): a card opened right after its list waited up to
~45 s for the pictures, drawn in parallel on the 1-vCPU VPS. A new list now waits until each of its recommendations
has its picture, or the pictures' run that saw it has ended — drawn, failed or skipped alike: a failed picture never
holds a list —, and never longer than the pictures unit's own timeout. One rule for every strategy, a close's pass and
« Scan now » alike; that run's end starts the notifier at once. The card's own fallback (`chart.draw_now`, 60 s) stays."""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest

from openinterests.research import recommendations_telegram as rt
from openinterests.research.momentum_breakout import chart
from tests.test_recommendations_telegram import CHAT, ETH, JETON, NOW_S, SOL, URL, Scene

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"


class Unit:
    """The pictures' unit as the notifier sees it: a run going or not, the runs asked."""

    def __init__(self, active=False):
        self.going, self.asked = active, 0

    def active(self):
        return self.going

    def start(self):
        self.asked += 1


def _run(sc, *, wait=rt.PICTURES_WAIT_S, unit=None):
    return rt.Notifier(root=sc.root, approval_dir=sc.approval, transport=sc.double, jeton=JETON, chat=CHAT,
                       now_ms=sc.t * 1000, url=URL, pictures_wait_s=wait, pictures=unit).run()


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
    """The recommendations' notifier is the one in production (timeframe mandate §5, lot 6: Momentum's retired)."""
    spec = importlib.util.spec_from_file_location("rn_pictures",
                                                  ROOT / "scripts" / "machine" / "recommendations_notify.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    sc = Scene(tmp_path, SOL)
    #: production's notifier names the operator's account (none configured: nothing notified, tests/test_fresh_environment.py)
    from tests.conftest import SCENE_ACCOUNT
    (sc.root / "operator.json").write_text(json.dumps({"address": SCENE_ACCOUNT}))
    environ = {"OI_MOMENTUM_DIR": str(sc.root), "OI_APPROVAL_DIR": str(sc.approval), "OI_TG_TOKEN_AGENT": JETON,
               "OI_TG_CHAT_AGENT": str(CHAT)}
    unit = Unit()
    assert script.main(environ, transport=sc.double, clock=lambda: sc.t, pictures=unit) == 0
    assert not sc.double.envoyes                            # held: no picture, no run yet
    _drawn(sc, SOL["id"])
    sc.t += 60
    assert script.main(environ, transport=sc.double, clock=lambda: sc.t, pictures=unit) == 0
    assert len(sc.double.envoyes) == 1


# -- the review of #991 ----------------------------------------------------------------------------------------------

ISSUED_MS = rt._ms(SOL["issued_at"])
NOW_MS = NOW_S * 1000


def _ended(sc, *, ended_ms, seen=()):
    """A pictures' run recorded as ended at `ended_ms`, having seen `seen`."""
    folder = sc.root / chart.CHARTS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    (folder / chart.RUN).write_text(json.dumps({"at_ms": ISSUED_MS - 60_000, "ended_ms": ended_ms,
                                                "seen": list(seen)}))


def test_a_run_that_absorbed_the_request_is_followed_by_one_run_asked_by_the_notifier(tmp_path):
    """The engine's request merged into a run already going, which never saw the new recommendations: once no run is
    going, the notifier asks ONE run — never again for that run's end; the run asked settles the list."""
    sc, unit = Scene(tmp_path, SOL), Unit(active=True)
    _ended(sc, ended_ms=ISSUED_MS - 1000)                   # a run ended before the pass: nothing to ask
    unit.going = False
    assert _run(sc, unit=unit)["lists"] == [] and unit.asked == 0
    unit.going = True
    _ended(sc, ended_ms=ISSUED_MS + 30_000)                  # it ended after the pass, without them
    sc.t += 60
    assert _run(sc, unit=unit)["lists"] == [] and unit.asked == 0    # a run going: it is not asked
    unit.going = False
    for _ in range(3):                                      # none going: asked once, never in a loop
        sc.t += 60
        assert _run(sc, unit=unit)["lists"] == []
    assert unit.asked == 1
    chart.refresh_pictures(sc.root, now_ms=sc.t * 1000, render=None, clock=lambda: sc.t + 20)
    sc.t += 30
    assert len(_run(sc, unit=unit)["lists"]) == 1 and unit.asked == 1


@pytest.mark.parametrize("content", ["null", '"x"', '{"close@1": {"since": 1', "[1, 2]", '{"k": {"since": "z"}}'])
def test_an_unreadable_held_file_is_none_held_said_and_written_again(tmp_path, caplog, content):
    sc = Scene(tmp_path, SOL)
    held = sc.root / "recommendations" / rt.HELD
    held.parent.mkdir(parents=True, exist_ok=True)
    held.write_text(content)
    with caplog.at_level("WARNING"):
        assert _run(sc)["lists"] == []                      # never a lost pass: the list is held anew
    doc = json.loads(held.read_text())
    assert isinstance(doc, dict) and list(doc) and all(isinstance(v, dict) for v in doc.values())
    if content != '{"k": {"since": "z"}}':
        assert str(held) in caplog.text


def test_the_pictures_unit_is_asked_without_waiting_and_unknown_is_not_going():
    calls = []

    class R:
        def __init__(self, out):
            self.stdout = out

    def run(argv, **kw):
        calls.append((argv, kw))
        if argv[1] == "is-active" and len(calls) > 2:
            raise OSError("no systemctl")
        return R({1: "activating\n", 2: "inactive\n"}.get(len(calls), ""))
    unit = chart.PicturesUnit(run=run)
    assert unit.active() is True and unit.active() is False and unit.active() is False
    unit.start()
    assert calls[-1] == (["systemctl", "start", "--no-block", chart.PICTURES_UNIT],
                         {"check": True, "timeout": 10, "capture_output": True})


def test_an_unreadable_held_file_with_no_list_waiting_is_written_again_empty(tmp_path):
    sc = Scene(tmp_path)
    held = sc.root / "recommendations" / rt.HELD
    held.parent.mkdir(parents=True, exist_ok=True)
    held.write_text('{"close@1": ')
    _run(sc)
    assert json.loads(held.read_text()) == {}


def test_the_run_is_recorded_when_reading_the_recommendations_fails(tmp_path, monkeypatch):
    sc = Scene(tmp_path, SOL)

    def broken(root, now_ms):
        raise OSError("disk")
    monkeypatch.setattr(chart, "_fiches", broken)
    with pytest.raises(OSError):
        chart.refresh_pictures(sc.root, now_ms=sc.t * 1000, render=None, clock=lambda: sc.t)
    assert chart.last_run(sc.root) == {"at_ms": sc.t * 1000, "ended_ms": sc.t * 1000, "seen": []}


def test_a_crashing_pictures_pass_still_records_what_it_saw_and_the_list_leaves(tmp_path, monkeypatch):
    sc = Scene(tmp_path, SOL)

    def crash(*a, **k):
        raise RuntimeError("crash")
    monkeypatch.setattr(chart, "card_candles", crash)
    with pytest.raises(RuntimeError):
        chart.refresh_pictures(sc.root, now_ms=sc.t * 1000, render=None)
    assert chart.last_run(sc.root)["seen"] == [SOL["id"]]
    assert len(_run(sc)["lists"]) == 1


def test_a_list_whose_validity_would_end_during_the_wait_leaves_now(tmp_path):
    soon = dict(SOL, valid_until_ms=NOW_MS + (rt.PICTURES_WAIT_S - 10) * 1000)
    sc = Scene(tmp_path, soon)
    assert len(_run(sc)["lists"]) == 1                      # no picture, no run: sent rather than never



def _lines(text):
    return [x for x in text.splitlines() if x and not x.startswith("#")]


def test_the_pictures_run_s_end_starts_the_notifier_at_once_whatever_its_outcome():
    """`ExecStopPost` runs after the run's end — drawn, failed or stopped at its timeout —: the list then leaves
    without waiting for the notifier's next minute; the leading « - »: starting it never fails the pictures' unit.
    The notifier started is the recommendations' (timeframe mandate §5, lot 6: Momentum's notifier retired)."""
    unit = _lines((DEPLOY / "openinterests-momentum-charts.service").read_text())
    assert "ExecStopPost=-/bin/systemctl start --no-block openinterests-recommendations-notify.service" in unit
    assert not [x for x in unit if "openinterests-momentum-notify" in x]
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
