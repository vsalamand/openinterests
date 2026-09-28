"""THE MINIMAL FAMILY CONTRACT (mandate MVP 2 tranche 2 §3), for every family,
and the shared code that no longer assumes Value Pullback.

The conformance test goes through `FAMILIES`: every member the product
consumes, the two recorded fixtures, the card-validity parameter. The other
tests prove the decoupling on stand-in families: the creation form draws the
chosen family, the exit words come from the family, the preview only visits
the family's decision hours, and one ratio base serves the fiche, the card
and the outcome engine.
"""
from __future__ import annotations

import types
from decimal import Decimal as D

import pytest

from openinterests.research.paper import engine
from openinterests.research.paper import telegram_text as tt
from openinterests.specialists import families, preview, store
from openinterests.specialists import value_pullback as VP
from openinterests.specialists.admin import Admin
from openinterests.specialists.family import (CARD_VALIDITY, DOSSIER_LABELS,
                                              ENGINE_EXITS, FIXED, Param,
                                              example_candles, example_funding,
                                              exit_text)
from openinterests.specialists.availability import decide

MEMBRES = ("FAMILY", "VERSION", "NAME", "JOB", "PARAMS", "check", "evaluate",
           "SILENCES", "MISSING", "EXITS", "zone_exit_reason", "describe",
           "reading", "declaration", "DECISION_H", "EXIT_TEXTS", "rule_text",
           "EXAMPLES", "DOSSIER_KINDS", "SERIES")


@pytest.mark.parametrize("nom", sorted(families.FAMILIES))
def test_every_family_honours_the_contract(nom):
    m = families.get(nom)
    assert all(hasattr(m, x) for x in MEMBRES), [x for x in MEMBRES if not hasattr(m, x)]
    assert m.DECISION_H in (1, 4)
    #: THE SERIES IT READS, with their freshness (mandate T3 §4).
    assert "candles" in m.SERIES and set(m.SERIES) <= {"candles", "funding"}
    assert set(m.EXIT_TEXTS) == set(m.EXITS) == set(ENGINE_EXITS.values())
    assert all(set(t) == {"long", "short"} and all(t.values()) for t in m.EXIT_TEXTS.values())
    assert set(m.EXITS.values()) == {FIXED}
    assert CARD_VALIDITY in {p.name for p in m.PARAMS}
    assert m.DOSSIER_KINDS and set(m.DOSSIER_KINDS) <= set(DOSSIER_LABELS)
    defauts = {p.name: p.default for p in m.PARAMS}
    regle = m.rule_text(defauts)
    assert regle and all(isinstance(x, str) and x for x in regle)
    for cle, attendu in (("card", "setup"), ("silence", "silent")):
        ex = m.EXAMPLES[cle]
        assert ex["expect"]["status"] == attendu
        assert ex["decision_ts"] % (m.DECISION_H * 3600) == 0
        #: THE FIXTURES CARRY FUNDING ROWS, and conformance goes through the
        #: availability filter like every decision of the product.
        assert ex["funding"] and ex["funding"][-1][0] == ex["decision_ts"]
        verdict = decide(m, ex["decision_ts"], *example_candles(ex), defauts,
                         example_funding(ex))
        assert verdict["status"] == attendu, (cle, verdict.get("why"))
        if attendu == "setup":
            assert verdict["side"] == ex["expect"]["side"]
        else:
            assert verdict["why"] == ex["expect"]["why"]


def _autre_famille():
    """A stand-in second family: Value Pullback's code under another name,
    with one parameter of its own and its own exit words."""
    m = types.SimpleNamespace(**{k: getattr(VP, k) for k in dir(VP) if not k.startswith("__")})
    m.FAMILY, m.NAME, m.JOB = "stand-in", "Stand-in family", "A family for the tests."
    m.PARAMS = VP.PARAMS + (Param("sweep_bars", "int", "2", "1", "9", "candles",
                                  "Sweep length", "Only in the stand-in."),)
    m.EXIT_TEXTS = {**VP.EXIT_TEXTS, "rule_exit": {"long": "Back below the low",
                                                   "short": "Back above the high"}}
    m.ADMIN_NOTE = ""
    return m


def test_the_creation_form_shows_the_chosen_familys_parameters(tmp_path, monkeypatch):
    monkeypatch.setitem(families.FAMILIES, "stand-in", _autre_famille())
    admin = Admin(agents_dir=tmp_path / "a", paper_dir=tmp_path / "p", market=None)
    vp = admin.get("/new", {"family": ["value-pullback"]})[1]
    autre = admin.get("/new", {"family": ["stand-in"]})[1]
    assert 'name="p_sweep_bars"' in autre and 'name="p_sweep_bars"' not in vp
    assert "A family for the tests." in autre and VP.JOB not in autre
    assert '<option value="stand-in" selected>' in autre
    assert 'name="family" value="stand-in"' in autre
    #: Value Pullback says it stays a draft family (mandate §11)
    assert "not activated" in vp and "not activated" not in autre


def test_the_exit_words_come_from_the_signals_family(monkeypatch):
    monkeypatch.setitem(families.FAMILIES, "stand-in", _autre_famille())
    sig = {"driver": {"family": "stand-in"}, "side": -1}
    assert tt.cause_of(sig, "exit rule") == "Back above the high"
    assert tt.cause_of({**sig, "side": 1}, "exit rule") == "Back below the low"
    assert exit_text(VP, "exit rule", 1) == "Back inside yesterday's value"
    assert tt.cause_of({"driver": {"family": "value-pullback"}, "side": 1},
                       "take profit") == "Take profit"


def test_the_preview_visits_only_the_familys_decision_hours(monkeypatch):
    ex = VP.EXAMPLES["card"]
    bougies, volumes = example_candles(ex)
    vus = []
    quatre = types.SimpleNamespace(DECISION_H=4, evaluate=lambda b, v, H, p: (
        vus.append(H) or {"status": "silent", "why": "x"}))
    now = ex["decision_ts"] + 1800
    preview.census(quatre, bougies, volumes, {}, now)
    assert vus and all(H % (4 * 3600) == 0 for H in vus)


def test_one_ratio_base_for_the_fiche_the_card_and_the_engine():
    from openinterests.research.paper import derive as dv
    ex = VP.EXAMPLES["card"]
    defauts = {p.name: p.default for p in VP.PARAMS}
    v = VP.evaluate(*example_candles(ex), ex["decision_ts"], defauts)
    sig = {"n": 1, "source": "live", "side": v["side"], "plan": v["plan"], "facts": v["facts"],
           "close_ref": v["plan"]["close_ref"], "expires": v["plan"]["expires"],
           "driver": {"strategy": "vp", "version": 1, "display": "VP", "family": VP.FAMILY}}
    fiche = dv._fiche_agent(sig, now_ts=ex["decision_ts"] + 70, fees=None)
    est = engine.entry(v["side"], v["plan"]["close_ref"], plan=v["plan"])
    base = (abs(est["target"] - est["fill"]) / abs(est["fill"] - est["stop"])).quantize(D("0.01"))
    assert tt.target_of(fiche)[1] == base.normalize()
    assert tt.ratio_of(fiche) == base
    assert est["fill"] == (D(v["plan"]["close_ref"]) * (1 + v["side"] * D("0.0004"))).quantize(D("0.01"))


def test_activation_takes_a_dossier_of_a_kind_the_family_accepts(tmp_path, monkeypatch):
    from tests.test_specialist_store import DOSSIER
    defauts = {p.name: p.default for p in VP.PARAMS}
    store.create(tmp_path, agent_id="vp-btc", name="VP", family="value-pullback",
                 universe=["BTC"], params=defauts, now=1)
    store.set_dossier(tmp_path, "vp-btc", 1, DOSSIER, now=2)
    assert store.dossier(tmp_path, "vp-btc", 1)["kind"] == "typed"
    assert store.activation_refusal(tmp_path, "vp-btc", 1) is None
    monkeypatch.setattr(VP, "DOSSIER_KINDS", ("replay",))
    assert "accepts ['replay'] dossiers" in store.activation_refusal(tmp_path, "vp-btc", 1)
    with pytest.raises(store.StoreRefusal, match="not a dossier kind"):
        store.set_dossier(tmp_path, "vp-btc", 1, {}, now=3, kind="guess")
