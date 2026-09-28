"""DRAFT FAMILIES (mandate MVP 2 T3 §3.3, §3.5, §5, §6.6, §6.7, §10).

The note and its oracle scenes are hashed before any code; conformance
compares the draft's verdicts to them; a non-conforming draft is never
replayed nor previewed; three failures end the version; every run goes
through the sandbox (here its local stand-in: the unit is replaced by a
plain interpreter, the parent's logic is the real one); the product never
imports a draft, never lists it among its families, never activates it."""
from __future__ import annotations

import json
import sys

import pytest

from openinterests.research.paper import derive as dv
from openinterests.specialists import drafts, families, replay, sandbox, store
from tests.draft_scene import (NOTE, SOURCE, T, VALUES, H, candles, funding,
                               local_sandbox, scenes)

__all__ = ["local_sandbox"]


def _draft(tmp_path, origin="idea"):
    racine = tmp_path / "agents"
    drafts.create(racine, agent_id="funding-btc", name="Funding persistence · BTC",
                  origin=origin, now=1)
    return racine


def _ecrit(racine, source=SOURCE, values=VALUES, sc=None):
    n = drafts.write_note(racine, "funding-btc", note=NOTE, values=values,
                          scenes=sc or scenes(), now=2)["version"]
    drafts.write_family(racine, "funding-btc", n, source, now=3)
    return n


def test_the_code_waits_for_its_note_and_scenes(tmp_path):
    racine = _draft(tmp_path)
    with pytest.raises(drafts.DraftRefused, match="come before the code"):
        drafts.write_family(racine, "funding-btc", 1, SOURCE, now=3)
    with pytest.raises(drafts.DraftRefused, match="lacks: place_in_catalogue"):
        drafts.write_note(racine, "funding-btc", note={**NOTE, "place_in_catalogue": ""},
                          values=VALUES, scenes=scenes(), now=2)
    with pytest.raises(drafts.DraftRefused, match="one card, one silence"):
        drafts.write_note(racine, "funding-btc", note=NOTE, values=VALUES,
                          scenes=scenes()[:1], now=2)


def test_conformance_against_the_oracle_scenes(tmp_path, local_sandbox):
    racine = _draft(tmp_path)
    n = _ecrit(racine)
    essai = drafts.check_conformance(racine, "funding-btc", n, now=4, runner=local_sandbox)
    assert essai["ok"], essai
    assert [s["name"] for s in essai["scenes"]] == [s["name"] for s in scenes()]
    carte = essai["scenes"][0]["verdict"]
    assert carte["plan"]["stop"] == "101.50" and carte["plan"]["target"] == "97.00"
    #: THE CARD'S TEXTS COME BACK AS DATA, written by the draft.
    assert carte["card"]["facts"][0] == "longs paid 0.00002 per hour for 8 hours"
    assert essai["declaration"]["rule"][0].startswith("If funding stayed")
    #: A PASSED VERSION IS NOT RE-RUN.
    assert drafts.check_conformance(racine, "funding-btc", n, now=5,
                                    runner=local_sandbox)["attempt"] == 1


def test_a_wrong_draft_fails_with_its_differences_and_three_failures_end_it(tmp_path, local_sandbox):
    racine = _draft(tmp_path)
    faux = SOURCE.replace('cible = close - p["target_r"]', 'cible = close - 3 * p["target_r"]')
    n = _ecrit(racine, source=faux)
    for k in (1, 2, 3):
        essai = drafts.check_conformance(racine, "funding-btc", n, now=4 + k,
                                         runner=local_sandbox)
        assert not essai["ok"] and essai["attempt"] == k
    assert essai["scenes"][0]["differences"] == ["target 91.00 instead of 97.00"]
    with pytest.raises(drafts.DraftRefused, match="failed 3 times"):
        drafts.check_conformance(racine, "funding-btc", n, now=9, runner=local_sandbox)
    #: NEVER REPLAYED NOR PREVIEWED.
    with pytest.raises(drafts.DraftRefused, match="has not passed conformance"):
        drafts.run_replay(racine, "funding-btc", [n], inputs={}, now=10, runner=local_sandbox)
    with pytest.raises(drafts.DraftRefused, match="has not passed conformance"):
        drafts.preview(racine, "funding-btc", n, inputs={}, T=T, runner=local_sandbox)


def test_scenes_changed_after_hashing_are_refused(tmp_path, local_sandbox):
    racine = _draft(tmp_path)
    n = _ecrit(racine)
    chemin = racine / "funding-btc" / "drafts" / f"note-v{n}.json"
    corps = json.loads(chemin.read_text())
    corps["scenes"][0]["expect"]["levels"]["target"] = "94.00"
    chemin.write_text(json.dumps(corps))
    with pytest.raises(drafts.DraftRefused, match="changed after they were hashed"):
        drafts.check_conformance(racine, "funding-btc", n, now=4, runner=local_sandbox)


def test_a_draft_that_breaks_is_a_named_refusal_not_a_crash(tmp_path, local_sandbox):
    racine = _draft(tmp_path)
    n = _ecrit(racine, source=SOURCE.replace("def evaluate(", "def evaluate_(", 1))
    essai = drafts.check_conformance(racine, "funding-btc", n, now=4, runner=local_sandbox)
    assert not essai["ok"]
    assert essai["declaration"]["refusals"] == ["missing: evaluate"]
    racine2 = tmp_path / "b"
    drafts.create(racine2, agent_id="funding-btc", name="x", origin="idea", now=1)
    n = _ecrit(racine2, source=SOURCE + "\nraise ValueError('boom')\n")
    essai = drafts.check_conformance(racine2, "funding-btc", n, now=4, runner=local_sandbox)
    assert not essai["ok"] and essai["error"] == "ValueError: boom"


def test_a_sandbox_limit_is_a_refusal(tmp_path):
    racine = _draft(tmp_path)
    n = _ecrit(racine)
    refuse = lambda files: sandbox.Result(False, reason="the run stopped (exit 1): timeout")
    with pytest.raises(drafts.DraftRefused, match="sandbox limit · the run stopped"):
        drafts.check_conformance(racine, "funding-btc", n, now=4, runner=refuse)


def test_every_draft_run_goes_through_the_sandbox(tmp_path, monkeypatch):
    racine = _draft(tmp_path)
    n = _ecrit(racine)
    vus = []

    def espion(files, **k):
        vus.append(sorted(files))
        return sandbox.Result(True, output={"ok": True, "declaration": {}, "scenes": []})
    monkeypatch.setattr(sandbox, "run", espion)
    drafts.check_conformance(racine, "funding-btc", n, now=4)
    (fichiers,) = vus
    assert "draft_family.py" in fichiers and "main.py" in fichiers
    assert "openinterests/specialists/availability.py" in fichiers
    #: NOTHING OF THE PRODUCT'S STATE IS COPIED: only code and the job.
    assert not any("families.py" in f or "store.py" in f or "pilot" in f for f in fichiers)
    assert "draft_family" not in sys.modules


def _entrees(jours=6):
    """Hourly candles with a rise that stalls every day, and high funding."""
    closed, taux = [], []
    debut = T - jours * 24 * H
    for t in range(debut, T + 24 * H, H):
        k = (t - debut) // H
        base = 100 + (k % 24) * 0.2 if (k % 24) < 12 else 102.2 - (k % 24 - 12) * 0.3
        closed.append([t, f"{base:.2f}", f"{base + 0.5:.2f}", f"{base - 0.5:.2f}",
                       f"{base:.2f}", "10"])
        taux.append([t, "0.00002" if (k // 24) % 2 == 0 else "0.00001"])
    return {"closed": closed, "funding": taux}


def test_replay_two_versions_that_really_differ_and_explain_a_trade(tmp_path, local_sandbox):
    racine = _draft(tmp_path, origin="sheet")
    n1 = _ecrit(racine)
    v2 = {**VALUES, "persist_h": "24"}
    sc2 = scenes()
    sc2[0] = {**sc2[0], "funding": funding("0.00002", hours=24)}
    sc2[1] = {**sc2[1], "funding": funding("0.00001", hours=24)}
    sc2[2] = {**sc2[2], "funding": funding("0.00002", hours=24) + [[T, "0.0000001"]]}
    n2 = _ecrit(racine, values=v2, sc=sc2)
    for n in (n1, n2):
        assert drafts.check_conformance(racine, "funding-btc", n, now=4,
                                        runner=local_sandbox)["ok"]
    entrees = _entrees()
    passe = drafts.run_replay(racine, "funding-btc", [n1, n2], inputs=entrees, now=10,
                              runner=local_sandbox)
    assert passe["label"] == drafts.EXPLORATORY and passe["draft"]
    un, deux = passe["blocks"]
    assert un["params"]["persist_h"] == "8" and deux["params"]["persist_h"] == "24"
    assert [t["signal_ts"] for t in un["list"]] != [t["signal_ts"] for t in deux["list"]]
    assert un["list"], "v1 trades on the synthetic week"
    gardees = replay.load_inputs(racine, "funding-btc", passe["inputs_sha256"])
    for trade in un["list"]:
        assert trade["card"]["reading"].startswith("Reading:")
        assert replay.explain(trade, gardees)["matches"]
    #: TEMPORAL CONTROL: the draft's preview at a trade's instant is its record.
    trade = un["list"][0]
    carte = drafts.preview(racine, "funding-btc", n1, inputs=entrees, T=trade["signal_ts"],
                           runner=local_sandbox)
    assert carte["side"] == trade["side"]
    assert {k: carte["plan"][k] for k in replay.PLAN_LEVELS} == trade["plan"]
    #: WITHHELD FUNDING: the named silence.
    retenu = drafts.preview(racine, "funding-btc", n1, inputs=entrees, T=trade["signal_ts"],
                            withhold=("funding",), runner=local_sandbox)
    assert retenu["text"] == "a series needed by the rule is missing: funding"
    #: THE RECENT WINDOW, as the admin preview.
    rendu = drafts.preview(racine, "funding-btc", n1, inputs=entrees, now=T + 12 * H,
                           runner=local_sandbox)
    assert rendu["now"]["t"] == T + 12 * H
    saved = drafts.save(racine, "funding-btc", n1, now=11)
    assert saved["state"] == "Draft saved · not watching"


def test_a_draft_is_never_a_family_of_the_product(tmp_path, local_sandbox):
    racine = _draft(tmp_path)
    n = _ecrit(racine)
    drafts.check_conformance(racine, "funding-btc", n, now=4, runner=local_sandbox)
    drafts.save(racine, "funding-btc", n, now=5)
    assert "funding-persistence" not in families.FAMILIES
    chemin = str(racine / "funding-btc" / "drafts" / f"family-v{n}.py")
    for nom in ("funding-persistence", chemin):
        with pytest.raises(KeyError):
            families.get(nom)
    #: NO STORE VERSION: it cannot be activated, and the store lists no agent.
    with pytest.raises(store.StoreRefusal):
        store.activate(racine, "funding-btc", n, now=6)
    assert store.agents(racine) == []
    assert not any(str(racine) in p for p in sys.path)
    #: THE PILOT, told to follow it, refuses every hour and every demonstration.
    st = dv.State()
    st.driver = {"kind": "agent", "status": "active", "family": chemin, "family_version": 1,
                 "params": VALUES, "strategy": "funding-btc", "display": "Funding"}
    dv._tick_agent(st, T, T + 60)
    assert st.ticks[-1] == {"t": T, "status": "refused", "why": "not a family of the product"}
    st.driver["status"] = "demo"
    dv._demo(st, {"t": T, "t_signal": T})
    assert st.events[-1]["text"] == "demonstration refused · not a family of the product"
    assert not st.signals


def test_the_approval_service_reads_no_family_and_no_agent_store():
    """The approval service decides on intentions the pilot proposed; it
    imports neither the family registry nor the agent store nor a draft."""
    from pathlib import Path
    import openinterests.research.machine.l4 as l4
    for fichier in Path(l4.__file__).parent.glob("*.py"):
        texte = fichier.read_text()
        for interdit in ("specialists", "importlib", "drafts", "OI_AGENTS_DIR"):
            assert interdit not in texte, (fichier.name, interdit)
