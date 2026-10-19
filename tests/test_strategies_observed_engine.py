"""LOT 3 OF THE SWING PRODUCT MANDATE (« État observé »): the document engine judges the observed versions in
the SAME pass as the active ones, on the same reads, and their records go under a distinct folder,
`<root>/observed-records/`, that no module of the order path reads: an observed version produces no
recommendation, so no intention, no card, no Markets row and no order."""
from __future__ import annotations

import ast
import json
from pathlib import Path

from openinterests.research import observed as obs
from openinterests.research import recommendations as recs
from openinterests.research.momentum_breakout import campaign
from openinterests.research.strategies import document as doc
from openinterests.research.strategies import editor as ed
from openinterests.research.strategies import engine, momentum, store
from tests.test_strategies_engine import T, copy_of_momentum, root, run  # noqa: F401 — the engine's scene
from tests.test_strategies_preview import NOW, contexts, oi_at, read
from tests.profile_scene import allocated_at as _allocated_at

H4 = engine.H4
PACKAGE = Path(campaign.__file__).resolve().parents[2]


def observed_copy(root, ident="watched"):
    """Momentum v6's rules under another id, saved and put under observation — never activated."""
    ed.Editor(root).create(ident, ident.capitalize())
    store.edit(root, ident, rules=doc.rules(momentum.version(6)), now=T)
    v = store.save(root, ident, now=T)
    store.observe(root, ident, now=T)
    return v


def test_an_observed_version_is_judged_in_the_same_pass_its_record_apart(root):
    copy_of_momentum(root)
    v = observed_copy(root)
    out = run(root)
    #: the same pass: the active copy issues its AVAX recommendation, the observed one its AVAX plan, apart
    assert (out["issued"], [s["id"] for s in out["strategies"]]) == (1, ["copy"])
    assert [r["strategy"]["id"] for r in recs.read(root)] == ["copy"]
    assert engine.closes(root)[-1]["strategies"] == [{"id": "copy", "version": 1, "sha256": doc.fingerprint(engine.store.load(root, "copy", 1))}]
    assert "observed" not in engine.closes(root)[-1]
    assert set(out["observed"]) == {"watched"} and out["observed"]["watched"]["sha256"] == doc.fingerprint(v)
    assert obs.write(root, out["observed"]) == 1
    got = obs.read(root, "watched")
    assert [(r["kind"], r["instrument"], r["direction"]) for r in got] == [("plan", "AVAX", "long")]
    mine = recs.read(root)[0]
    assert (got[0]["entry"], got[0]["stop"], got[0]["target"]) == (mine["entry"], mine["stop"], mine["target"])
    assert got[0]["verdicts"] == mine["verdicts"] and got[0]["version"] == 1
    #: one record per signal: the same structure at the next pass writes nothing new
    assert obs.write(root, run(root, NOW + H4)["observed"]) == 0


def test_an_observed_version_alone_issues_no_recommendation_no_card_no_markets_row(root, tmp_path):
    observed_copy(root)
    out = run(root)
    obs.write(root, out["observed"])
    assert out["issued"] == 0 and out["strategies"] == []
    assert recs.read(root) == [] and recs.open_ones(root, NOW) == []
    #: THE CIRCUIT'S FOLDER CONTAINS NONE OF ITS RECORDS: its pass record, and the rules read again at the close
    #: (`engine.recheck`, lot 1) — of no recommendation; the next pass's close, for Markets' Next scan (lot 7b)
    assert sorted(p.name for p in (root / recs.DIR).iterdir()) == ["closes.jsonl", "next-pass.json", "now.json"]
    assert json.loads((root / recs.DIR / "now.json").read_text())["recs"] == {}
    assert "watched" not in (root / recs.DIR / "closes.jsonl").read_text()
    assert [r["instrument"] for r in obs.read(root, "watched")] == ["AVAX"]
    #: NO CARD, NO INTENTION: the notifier finds nothing to list or propose
    from openinterests.research import recommendations_telegram as rt
    from openinterests.research.momentum_breakout import pages
    from tests.l4_telegram_double import TelegramDouble
    approval = tmp_path / "approval"
    approval.mkdir()
    double = TelegramDouble(jeton="j", chat=1)
    got = rt.Notifier(root=root, approval_dir=approval, transport=double, jeton="j", chat=1, now_ms=NOW + 60_000,
                      testnet_info=lambda body: {}).run()
    assert (got["lists"], got["proposed"]) == ([], []) and not (approval / "intentions.jsonl").exists()
    #: NO MARKETS ROW: Markets lists the recommendations' plans, and there are none
    assert pages.rec_fiches(root, approval, NOW + 60_000) == []


def test_a_rejection_before_the_observation_is_missed_never_recorded_late(tmp_path):
    from tests.test_strategies_swing_failure import B, at, composed, scene, sweep
    _allocated_at(tmp_path, "500", "2026-10-02T10:00:00.000Z")
    cs, d = scene(), composed([sweep()])

    def observe_at(i):
        p = tmp_path / "strategies" / "activations.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a") as f:
            f.write(json.dumps({"strategy": "sfp", "version": 1, "event": "observe", "sha256": "x",
                                "at": engine.rec.iso(cs[i]["t"])}) + "\n")

    def judge():
        return engine.judge(d, {"X": at(cs, B + 23)}, root=tmp_path, sizes={"X": 2}, daily_full=lambda c: [],
                            close_ms=cs[B + 23]["t"] + H4, issued_at="pass", observed=True)
    observe_at(B + 22)                                                    # after the rejection's close
    plans, why = judge()
    assert plans == [] and why["X"].endswith("before the strategy's observation")
    observe_at(B + 19)                                                    # a new observation before it
    assert [r["instrument"] for r in judge()[0]] == ["X"]


def test_the_engine_script_writes_the_observed_records_of_its_pass(root):
    import importlib.util
    spec = importlib.util.spec_from_file_location("se", PACKAGE.parents[1] / "scripts" / "machine" / "strategies_engine.py")
    se = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(se)
    observed_copy(root)
    assert se.main([], {"OI_MOMENTUM_DIR": str(root)}, clock=lambda: NOW / 1000, read=read, contexts=contexts,
                   oi_at=oi_at, pacer=object()) == 0
    assert recs.read(root) == [] and [r["instrument"] for r in obs.read(root, "watched")] == ["AVAX"]


def test_no_module_of_the_order_path_reads_the_observed_folder():
    """THE GUARD: the order path's whole import closure — what the Testnet GO's digest covers — neither imports
    the observed records' module nor names their folder."""
    closure = campaign.order_path_closure()
    assert "research/strategies/engine.py" in closure and "research/recommendations_telegram.py" in closure
    assert "research/observed.py" not in closure
    naming = []
    for m in closure:
        tree = ast.parse((PACKAGE / m).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and obs.DIR in node.value.split("/"):
                naming.append(m)
            if isinstance(node, ast.ImportFrom) and node.module and "observed" in node.module.split("."):
                naming.append(m)
            if isinstance(node, ast.ImportFrom) and any(a.name == "observed" for a in node.names):
                naming.append(m)
    assert naming == []
