"""THE PAPER PILOT FOLDS ITS JOURNAL AS IT READS IT (2026-11-17). On a copy of the Testnet VPS's data the minute's run
held the journal's 160,000 lines parsed (135 MiB) through the whole render, at its 200 MB ceiling. The pilot now folds
the journal line by line and keeps none: its state, its snapshot and every page rendered from them are the ones the
read-then-fold gave, to the byte."""
from __future__ import annotations

import json
import tracemalloc

import pytest

from openinterests.research.machine.l4 import registry
from openinterests.research.paper import dashboard
from openinterests.research.paper.model import driver_path
from openinterests.research.paper.pilot import Pilot
from openinterests.simulation import derive as dv
from tests.paper_scene import ADRESSE, CHAT, JETON, Scene, closes_target
from tests.test_paper_journeys import approve

URL, URL2 = "http://192.168.1.6:8787", "http://10.0.0.9:8787"


def _read_then_fold(journal):
    """THE FORMER WAY, as the pilot did it before: the lines read whole, the address before the first `display` line,
    each line applied."""
    lignes = registry.read(journal)["lines"]
    st = dv.State(driver_path().read_bytes())
    st.dashboard_url = dv.initial_url(lignes)
    for ligne in lignes:
        dv.apply(st, ligne)
    return st


def _opened(scene):
    pilot = Pilot(paper_dir=scene.paper, approval_dir=scene.approval, market=None, transport=None,
                  jeton=JETON, chat=CHAT, address=ADRESSE, clock=lambda: scene.t)
    pilot._open()
    pilot._writer.close()
    return pilot._state


@pytest.mark.parametrize("urls", [(), (URL,), (URL, URL2)])
def test_the_pilot_s_fold_gives_the_snapshot_and_the_pages_of_the_read(tmp_path, urls):
    scene = Scene(tmp_path, closes_target())
    if urls:
        scene.pilot._dashboard_url = urls[0]
    scene.run()
    scene.t += 180
    approve(scene)
    scene.at(scene.t + 60)
    for url in urls[1:]:
        scene.pilot._dashboard_url = url
    for _ in range(10):
        scene.at(scene.t + 3600)
    journal = scene.paper / "paper.jsonl"
    lignes = registry.read(journal)["lines"]
    assert [l["dashboard_url"] for l in lignes if l["event"] == "display"] == list(urls)
    assert {"candles", "funding", "fees", "mid", "tick", "proposed", "sent", "decided", "checkpoint"} <= {
        l["event"] for l in lignes}
    avant, apres = dv.snapshot(_read_then_fold(journal)), dv.snapshot(_opened(scene))
    assert apres == avant
    assert dv.canonical(apres) == dv.canonical(avant)
    ctx = dashboard.context(rendered=scene.t, driver_sha="d" * 64)
    assert dashboard.render(apres, ctx) == dashboard.render(avant, ctx)
    scene.close()


def test_the_pilot_s_open_keeps_none_of_its_journal(tmp_path):
    """The minute's journal today: a `run` and a `checkpoint` line a minute. Before, `_open` held them all parsed —
    about three times the file — until the run ended."""
    paper = tmp_path / "paper"
    paper.mkdir()
    (tmp_path / "approval").mkdir()
    prev, rows = registry.GENESIS, []
    for seq in range(20_000):
        t = 1_790_000_000 + 60 * (seq // 2)
        corps = ({"event": "run", "t": t} if seq % 2 == 0 else
                 {"event": "checkpoint", "derivation": "x", "signals": 0, "snapshot_sha": "e" * 64})
        line = {**corps, "seq": seq, "prev_sha256": prev}
        line["sha"] = registry._sha(line)
        prev = line["sha"]
        rows.append(json.dumps(line, sort_keys=True, ensure_ascii=False) + "\n")
    journal = paper / "paper.jsonl"
    journal.write_text("".join(rows))
    size = journal.stat().st_size
    registry._VERIFIED.clear()
    registry._TIPS.clear()
    pilot = Pilot(paper_dir=paper, approval_dir=tmp_path / "approval", market=None, transport=None,
                  jeton=JETON, chat=CHAT, address=ADRESSE, clock=lambda: 1_790_700_000)
    tracemalloc.start()
    try:
        before, _ = tracemalloc.get_traced_memory()
        pilot._open()
        held, _ = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
        pilot._writer.close()
    assert pilot._state.now == 1_790_000_000 + 60 * 9_999
    assert held - before < 0.05 * size, f"{(held - before) / 1e6:.1f} MB held after the open, journal {size / 1e6:.1f} MB"
