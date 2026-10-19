"""LOT 4b AND PROOF 11 OF THE ACTIVATION MANDATE (§2.1b): Momentum without privilege —
archiving it without affecting the system, demonstrated (Vincent, 2026-10-09: « une garantie à
démontrer par l'essai local prévu au mandat, pas un fait déjà acquis »). The automated half
of the trial: seeded once, never recreated; not in service; its detection issues nothing;
another strategy still recommends; the Builder still creates and saves a structure plan;
Momentum's former plans still render."""
from __future__ import annotations

import json

import pytest

from openinterests.research import activations
from openinterests.research.strategies import document as doc
from openinterests.research.strategies import editor as ed
from openinterests.research.strategies import engine, momentum, pages, store
from tests.momentum_register import in_service
from tests.profile_scene import allocated_at as _allocated_at

T = "2026-10-09T15:00:00.000Z"


def archive_momentum(root):
    store.deactivate(root, momentum.ID, now=T)
    store.archive(root, momentum.ID, now=T)


def test_seeded_once_an_archived_momentum_is_never_written_back(tmp_path):
    assert store.seed(tmp_path) == [1, 2, 3, 4, 6]
    in_service(tmp_path)                                              # its v6, as production's register begins
    archive_momentum(tmp_path)
    before = sorted(p.name for p in (tmp_path / "strategies" / momentum.ID).iterdir())
    assert store.seed(tmp_path) == []                                 # the editor restarts
    assert sorted(p.name for p in (tmp_path / "strategies" / momentum.ID).iterdir()) == before
    assert store.archived(tmp_path, momentum.ID) and momentum.ID not in store.running(tmp_path)
    assert "Momentum Breakout Swing" not in pages.render(tmp_path)["strategies/index.html"].split('<div class="sgroup">Archived</div>')[0]


def test_removed_never_recreated(tmp_path):
    import shutil
    store.seed(tmp_path)
    shutil.rmtree(tmp_path / "strategies" / momentum.ID)
    assert store.seed(tmp_path) == [] and not (tmp_path / "strategies" / momentum.ID).exists()


def test_no_strategy_is_built_from_momentum_s_template(tmp_path):
    store.seed(tmp_path)
    e = ed.Editor(tmp_path)
    e.create("other", "Other")
    with pytest.raises(ed.Refused, match="carries its own template"):
        e.edit("other", {"op": "result", "kind": "plan:4h-structure-long"})


def test_archived_momentum_the_builder_and_another_strategy_still_work(tmp_path):
    from tests.test_strategies_preview import NOW, contexts, oi_at, read
    store.seed(tmp_path)
    in_service(tmp_path)                                              # its v6, as production's register begins
    _allocated_at(tmp_path, "500", "2026-10-02T10:00:00.000Z")
    archive_momentum(tmp_path)
    store.seed(tmp_path)                                               # a restart
    #: the Builder creates and saves a new strategy with a structure plan
    e = ed.Editor(tmp_path)
    e.create("pullback", "Pullback")
    rules = doc.rules(momentum.version(6))                            # Momentum's rules as data, its own copy
    store.edit(tmp_path, "pullback", rules=rules, now=T)
    v = store.save(tmp_path, "pullback", now=T)
    store.activate(tmp_path, "pullback", now=T)
    #: it still recommends, with its own identity; Momentum issues nothing
    out = engine.pass_close(tmp_path, now_ms=NOW, read=read, contexts=contexts, oi_at=oi_at)
    assert out["issued"] == 1 and engine.recommendations(tmp_path)[0]["strategy"]["sha256"] == doc.fingerprint(v)
    assert activations.running(tmp_path) == {"pullback": 1}
    assert 'href="strategies/pullback/edit/"' in pages.render(tmp_path)["strategies/index.html"]


def test_archived_momentum_s_detection_issues_nothing_and_its_former_plans_render(tmp_path):
    from openinterests.research.momentum_breakout import detect, record
    from openinterests.research.momentum_breakout import pages as mpages
    from tests.test_momentum_detect import T0, World, ready
    ready(tmp_path)
    store.seed(tmp_path)
    first = detect.run_detection(root=tmp_path, post=World().post, clock=lambda: T0 / 1000,
                                 sleep=lambda s: None, wait_s=0, reference_plans=True)
    assert first["plans_issued"] == 1                                   # a plan issued while active
    archive_momentum(tmp_path)
    store.seed(tmp_path)
    again = detect.run_detection(root=tmp_path, post=World().post, clock=lambda: T0 / 1000 + 4 * 3600,
                                 sleep=lambda s: None, wait_s=0, reference_plans=True)
    assert again["plans_issued"] == 0 and again["inactive"] is True
    plan = record.Store(tmp_path).load(first["plans"][0])               # readable, followed by its own store
    assert plan["status"] == "active"
    site = tmp_path / "site"
    mpages.write(tmp_path, site, rendered_ms=T0 + 5 * 3600 * 1000)       # the Screener and the plans' pages
    assert any(plan["instrument"] in f.read_text() for f in site.rglob("*.html"))
