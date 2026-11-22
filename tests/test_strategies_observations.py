"""ANOTHER ACCOUNT'S STRATEGY NEVER TOUCHES THE ORDER PATH (plan A6, lot 8; Fable's blocking finding 2).

The activation register (`strategies/activations.jsonl`) is what the trader reads — `running`, `not_in_service`,
`undeclared` — and it holds the operator's strategies alone. Another account's strategy, Active, is observed apart, in
`strategies/observations.jsonl`, which the ideas' judge and the pages read (`store.observed`) and the order path never
does. A line of another account forced into the register, or a simple strategy in service there, stops the orders; a
line of the observations torn is skipped and said, the judge and the trader going on."""
from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from openinterests.account import request as R
from openinterests.ideas import activations, trade_ideas as ideas
from openinterests.account import files as af
from openinterests.ideas.strategies import library
from openinterests.ideas.strategies import momentum, starting, store
from tests.momentum_register import in_service

A, B = "0x" + "a1" * 20, "0x" + "b7" * 20
NOW = "2026-11-18T00:00:00.000Z"
SIMPLE = {"direction": "short", "unit": "4h", "context": [{"reading": "Short covering", "window": "24h"}],
          "setup": [{"metric": "price_change", "window": "7d", "op": "below", "value": "0"}], "n": "55",
          "entry_pct": "0.5", "r": "3", "candles": "4"}


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    store.seed(tmp_path)
    in_service(tmp_path)
    (tmp_path / af.OPERATOR).write_text(json.dumps({"address": A}))
    with af.serving(A):
        store.create(tmp_path, ident="op-simple", name="Op simple", rules=starting.simple_rules(SIMPLE), now=NOW)
        store.save(tmp_path, "op-simple", now=NOW)
        store.observe(tmp_path, "op-simple", now=NOW)
    with af.serving(B):
        store.create(tmp_path, ident="b-simple", name="B simple", rules=starting.simple_rules(SIMPLE), now=NOW)
        store.save(tmp_path, "b-simple", now=NOW)
    return tmp_path


def _register(root) -> bytes:
    return (Path(root) / activations.PATH).read_bytes()


def test_every_act_of_another_account_leaves_the_register_byte_for_byte(root):
    before = _register(root)
    from openinterests.ideas import trade_ideas as ideas
    (root / ideas.DIR).mkdir(parents=True, exist_ok=True)
    (root / ideas.DIR / ideas.PRODUCED).write_text("[]")         # the ledger begun before this account's acts
    with af.serving(B):
        store.observe(root, "b-simple", now=NOW)
        assert "b-simple" in store.observed(root) and store.observation(root, "b-simple")["version"] == 1
        #: IN SERVICE IS NO HISTORY (Delete said without ambiguity, 2026-11-21): only an idea produced, or a trade
        assert library.history(root, "b-simple") == {"ideas": 0, "trades": 0, "produced": False}
        store.unobserve(root, "b-simple", now=NOW)
        assert "b-simple" not in store.observed(root)
        store.observe(root, "b-simple", now=NOW)
        store.archive(root, "b-simple", now=NOW)                    # out of service with it
        assert "b-simple" not in store.observed(root)
        store.restore(root, "b-simple")
    assert _register(root) == before
    assert "b-simple" not in activations.observed(root) and "b-simple" not in activations.running(root)
    assert "op-simple" in store.observed(root)                      # the operator's, in the register as today
    with af.serving(A):
        with pytest.raises(store.StoreRefusal):                     # never written there, whoever asks
            store._append(root, {"strategy": "b-simple", "version": 1, "event": "observe", "at": NOW})
    assert _register(root) == before


def test_a_line_forced_into_the_register_for_another_account_or_a_simple_strategy_stops_the_orders(root):
    assert activations.undeclared(root) == []
    p = Path(root) / activations.PATH
    p.write_text(p.read_text() + json.dumps({"strategy": "b-simple", "version": 1, "event": "activate"}) + "\n")
    assert ("b-simple", "another account's") in activations.undeclared(root)
    p.write_text(p.read_text() + json.dumps({"strategy": "op-simple", "version": 1, "event": "activate"}) + "\n")
    assert ("op-simple", "simple") in activations.undeclared(root)


def test_the_order_path_never_reads_the_observations(root, monkeypatch):
    with af.serving(B):
        store.observe(root, "b-simple", now=NOW)
    read = []
    for name in ("read_text", "read_bytes", "open"):
        real = getattr(Path, name)
        monkeypatch.setattr(Path, name, lambda self, *a, _real=real, **kw: (read.append(self.name), _real(self, *a, **kw))[1])
    activations.running(root)
    activations.not_in_service(root, {"id": momentum.ID, "version": 6})
    activations.undeclared(root)
    assert read and store.OBSERVATIONS not in read


def test_a_line_naming_the_operator_s_or_none_is_never_judged(root):
    """Codex adversarial review of 47fd7087: an observation line naming the operator's strategy, or a strategy or a
    version that does not exist, is never read as observed — never Vincent's strategy taken off its register state,
    never the judge stopped on a version it cannot load."""
    p = Path(root) / store.ROOT_NAME / store.OBSERVATIONS
    p.write_text("".join(json.dumps({"strategy": s, "event": "observe", "version": v}) + "\n" for s, v in (
        (momentum.ID, 6), ("op-simple", 1), ("gone", 1), ("b-simple", 9))))
    assert "b-simple" not in store.observed(root) and "gone" not in store.observed(root)
    assert momentum.ID not in store.observed(root) and store.observed(root)["op-simple"] == 1
    assert {d["id"] for d in ideas.active(root)} == {"op-simple"}
    p.write_bytes(b"\xff\xfe not text\n")
    assert {d["id"] for d in ideas.active(root)} == {"op-simple"}


def test_a_line_the_register_holds_for_another_account_stays_removable(root):
    """A register line from before, naming a strategy now another account's (a hand-edited identity — no code wrote
    another owner before lot 1): its owner can still take it out; a removal never puts anything in service."""
    from openinterests.ideas.strategies import editor as ed
    p = Path(root) / activations.PATH
    p.write_text(p.read_text() + json.dumps({"strategy": "b-simple", "version": 1, "event": "observe"}) + "\n")
    with af.serving(B):
        ed.Editor(root).create("b-comp", "B composed")
        store.save(root, "b-comp", now=NOW)
    p.write_text(p.read_text() + json.dumps({"strategy": "b-comp", "version": 1, "event": "activate"}) + "\n")
    with af.serving(B):
        store.unobserve(root, "b-simple", now=NOW)
        store.deactivate(root, "b-comp", now=NOW)
    assert "b-simple" not in store.observed(root) and "b-comp" not in activations.running(root)
    assert activations.undeclared(root) == []


def test_an_account_s_unreadable_version_never_stops_the_judges_nor_reaches_the_engine(root):
    """Codex adversarial review of 07ba8e90: one account's version unreadable is skipped by the ideas' judge, never the
    pass; the engine whose plans go to the order circuit reads the register's observations alone."""
    from openinterests.ideas.strategies import editor as ed, engine
    with af.serving(B):
        store.observe(root, "b-simple", now=NOW)
        ed.Editor(root).create("b-comp", "B composed")
        store.save(root, "b-comp", now=NOW)
    q = Path(root) / store.ROOT_NAME / store.OBSERVATIONS
    q.write_text(q.read_text() + json.dumps({"strategy": "b-comp", "version": 1, "event": "observe"}) + "\n")
    assert "b-comp" in store.observed(root)
    assert "b-comp" not in {d["id"] for d in engine.observed_documents(root)}
    (Path(root) / store.ROOT_NAME / "b-simple" / "v1.json").write_text("{torn")
    assert {d["id"] for d in ideas.active(root)} == {"op-simple"}
    engine.observed_documents(root)


def test_an_account_s_active_strategy_gives_ideas_and_they_leave_with_its_archive(root, monkeypatch):
    """Plan A6, lot 4: another account's active strategy is judged for everybody (`summaries`, every page's ideas);
    archived, its ideas leave with it — an ended one too: out of Ideas' « Ended », its card « Idea not found »."""
    from openinterests.app import pages
    from openinterests.ideas.strategies import ideas_page
    from tests.test_ideas_judge import C, _doc, _reading, _spot_bid
    with af.serving(B):
        store.observe(root, "b-simple", now=NOW)
    assert "b-simple" in {s["id"] for s in ideas.summaries(root)}
    idea, why = ideas.judge(dict(_doc(0), id="b-simple"), _reading(coin="X"), _spot_bid(), sz=2)
    assert why == ""
    t = idea["judged_at_ms"]
    idea["end"] = {"reason": ideas.TARGET, "at_ms": t + 60_000}
    ideas.save(root, {"ideas": {idea["id"]: idea}, "judged": {}, "how": {}}, now_ms=t)
    monkeypatch.setattr(ideas_page, "_listing", lambda root, now_ms: None)
    with af.common():
        assert pages.requested(root, idea["id"], "X")[0] == pages.ENDED
        assert [i["id"] for i in ideas_page.read(root, t + 120_000)["ended"]] == [idea["id"]]
    with af.serving(B):
        store.archive(root, "b-simple", now=NOW)
    with af.common():
        assert pages.requested(root, idea["id"], "X")[0] == pages.UNKNOWN
        assert ideas_page.read(root, t + 120_000)["ended"] == []


def test_a_torn_observation_line_is_skipped_and_said_the_judge_and_the_trader_go_on(root, caplog):
    with af.serving(B):
        store.observe(root, "b-simple", now=NOW)
    p = Path(root) / store.ROOT_NAME / store.OBSERVATIONS
    p.write_text('{"strategy": "torn", "ev\n' + p.read_text())
    with caplog.at_level(logging.ERROR):
        got = {d["id"] for d in ideas.active(root)}
    assert got == {"op-simple", "b-simple"} and "unreadable" in caplog.text
    assert activations.running(root) == {momentum.ID: 6}
    assert activations.not_in_service(root, {"id": momentum.ID, "version": 6}) is None
