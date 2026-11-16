"""A LISTED FILE OF THE ORDER PATH THAT IS ABSENT REFUSES THE FINGERPRINT (beta Mainnet mandate, rev. 3, §10.3 step 1).

The order path's fingerprint is computed from three hand-kept lists — its entry points (`ORDER_PATH`), its units
(`ORDER_UNITS`) and the modules that only render a page (`RENDERERS`) — and from the scripts the order units run. It
used to skip a listed file that was not there: a module of the order path moved to another folder left the
fingerprint without a sound, and with it every module only that entry point reached. Before any file moves (§10.3,
steps 2 to 5), an absent listed file is a refusal naming it, and the trader opens nothing on it."""
from __future__ import annotations

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.momentum_breakout import campaign
from tests.test_go_digest_order_path import _digest, _repo_copy


@pytest.fixture(autouse=True)
def _fresh_closures():
    campaign._CLOSURES.clear()
    campaign._WRITERS.clear()
    yield
    campaign._CLOSURES.clear()
    campaign._WRITERS.clear()


@pytest.mark.parametrize("listed", ["ORDER_PATH", "RENDERERS"])
def test_a_listed_module_that_is_absent_refuses_the_fingerprint(monkeypatch, listed):
    monkeypatch.setattr(campaign, listed, (*getattr(campaign, listed), "research/moved_away.py"))
    with pytest.raises(campaign.MissingOrderPathFile, match="research/moved_away.py"):
        campaign.modules_digest()


def test_the_refusal_is_an_execution_refusal():
    """The GO's reading and the trader already close a campaign on an `ExecutionRefusal`."""
    assert issubclass(campaign.MissingOrderPathFile, ExecutionRefusal)


def test_an_order_path_module_moved_to_another_folder_refuses_the_fingerprint(tmp_path):
    repo = _repo_copy(tmp_path)
    base = repo / "src" / "openinterests"
    (base / "research" / "momentum_breakout" / "notify.py").rename(base / "research" / "notify.py")
    with pytest.raises(campaign.MissingOrderPathFile, match="research/momentum_breakout/notify.py"):
        _digest(repo)


def test_a_script_an_order_unit_runs_that_is_absent_refuses_the_fingerprint(tmp_path):
    repo = _repo_copy(tmp_path)
    (repo / "scripts" / "machine" / "momentum_follow.py").unlink()
    with pytest.raises(campaign.MissingOrderPathFile, match="scripts/machine/momentum_follow.py"):
        _digest(repo)


def test_an_order_unit_that_is_absent_refuses_the_fingerprint(tmp_path):
    repo = _repo_copy(tmp_path)
    (repo / "deploy" / "openinterests-momentum-follow.service").unlink()
    with pytest.raises(campaign.MissingOrderPathFile, match="openinterests-momentum-follow.service"):
        _digest(repo)


@pytest.mark.parametrize("gone", ["src/openinterests/research/momentum_breakout/notify.py",
                                  "src/openinterests/research/machine/execution.py",
                                  "scripts/machine/momentum_follow.py"], ids=lambda p: p.rsplit("/", 1)[-1])
def test_a_pinned_file_gone_after_the_fingerprint_was_computed_refuses_it(tmp_path, gone):
    """The running trader recomputes the fingerprint from cached lists: a file gone since is the same refusal."""
    repo = _repo_copy(tmp_path)
    base = repo / "src" / "openinterests"
    assert campaign.closure_digest(base, repo)
    (repo / gone).unlink()
    with pytest.raises(campaign.MissingOrderPathFile, match=gone.removeprefix("src/openinterests/")):
        campaign.closure_digest(base, repo)


def test_every_listed_file_is_there_today():
    base, repo = campaign._PACKAGE, campaign._REPO
    assert [m for m in (*campaign.ORDER_PATH, *campaign.RENDERERS) if not (base / m).is_file()] == []
    assert [u for u in campaign.ORDER_UNITS if not (repo / "deploy" / u).is_file()] == []
    assert campaign.modules_digest()
