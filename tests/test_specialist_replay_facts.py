"""EVERY TRADE OF A REPLAY IS EXPLAINED FROM ITS RECORD AND RE-CHECKED FROM
THE DATA (mandate MVP 2 T3 §3.4, §5, §10).

The pass keeps its inputs once, under their hash; each trade record carries
the family's facts at the decision, the plan's levels, the exit and its
cause, the fee and funding amounts; `explain` recomputes the trade from the
candles, the plan and the declared costs — not from the engine — and must
reproduce the recorded net result to the cent. `preview_at(T)` at a trade's
decision instant gives the same card as the record: the temporal control."""
from __future__ import annotations

import json

import pytest

from openinterests.specialists import preview, replay, scenario, store
from openinterests.specialists import range_reclaim as RR
from tests.test_specialist_replay import MAINTENANT, Marche, _agent, _bougies

DEFAUTS = {p.name: p.default for p in RR.PARAMS}


def _scenario_inputs():
    scen = scenario.load(RR.SCENARIO, network=scenario.DEMO)
    return {"closed": scen["candles"], "funding": scen["funding"]}, scen


def test_a_pass_keeps_its_inputs_and_each_trade_its_facts(tmp_path):
    racine = _agent(tmp_path)
    passe = replay.run_pass(racine, "range-btc", [1], market=Marche(_bougies()), now=MAINTENANT)
    entrees = replay.load_inputs(racine, "range-btc", passe["inputs_sha256"])
    assert passe["candles_sha256"] == replay._sha(entrees["closed"])
    (trade,) = passe["blocks"][0]["list"]
    assert trade["facts"]["level"] and trade["facts"]["sweep"]
    assert set(trade["plan"]) == set(replay.PLAN_LEVELS)
    assert all(trade[k] is not None for k in replay.SIM_FACTS)
    explique = replay.explain(trade, entrees)
    assert explique["matches"] and explique["net"] == trade["net"]
    assert explique["lines"][-1].startswith("net: ")
    #: A SECOND PASS ON THE SAME DATA KEEPS NO SECOND COPY.
    replay.run_pass(racine, "range-btc", [1], market=Marche(_bougies()), now=MAINTENANT + 1)
    assert len(list((racine / "range-btc" / "inputs").iterdir())) == 1


def test_altered_inputs_are_refused(tmp_path):
    racine = _agent(tmp_path)
    passe = replay.run_pass(racine, "range-btc", [1], market=Marche(_bougies()), now=MAINTENANT)
    chemin = racine / "range-btc" / "inputs" / f"{passe['inputs_sha256']}.json"
    lu = json.loads(chemin.read_text())
    lu["closed"][0][4] = "1"
    chemin.chmod(0o644)
    chemin.write_text(json.dumps(lu))
    with pytest.raises(store.StoreRefusal, match="altered"):
        replay.load_inputs(racine, "range-btc", passe["inputs_sha256"])


def test_on_real_data_every_closed_trade_reproduces_its_net_to_the_cent():
    entrees, scen = _scenario_inputs()
    bloc = replay.run_version(RR, DEFAUTS, entrees)
    clos = [t for t in bloc["list"] if t["status"] == "closed" and t["net"] is not None]
    assert clos, "the scenario holds at least one closed trade"
    for trade in clos:
        explique = replay.explain(trade, entrees)
        assert explique["matches"], (trade, explique["lines"])
        #: REAL FUNDING, one line per hour held.
        assert explique["funding_hours"]
        assert explique["candles"][0][0] == trade["signal_ts"]


def test_an_altered_record_no_longer_matches():
    entrees, _scen = _scenario_inputs()
    trade = next(t for t in replay.run_version(RR, DEFAUTS, entrees)["list"]
                 if t["status"] == "closed")
    faux = {**trade, "net": str(float(trade["net"]) + 0.01)}
    assert not replay.explain(faux, entrees)["matches"]


def test_the_temporal_control_preview_at_T_equals_the_replay_record_at_T():
    entrees, _scen = _scenario_inputs()
    for trade in replay.run_version(RR, DEFAUTS, entrees)["list"]:
        carte = preview.preview_at(RR, DEFAUTS, entrees, trade["signal_ts"])
        assert carte["status"] == "setup" and carte["side"] == trade["side"]
        assert {k: carte["plan"][k] for k in replay.PLAN_LEVELS} == trade["plan"]
        assert carte["facts"] == trade["facts"]


def test_preview_at_with_funding_withheld():
    entrees, scen = _scenario_inputs()
    #: RANGE RECLAIM DOES NOT READ FUNDING: withholding it changes nothing.
    avec = preview.preview_at(RR, DEFAUTS, entrees, scen["signal_ts"])
    sans = preview.preview_at(RR, DEFAUTS, entrees, scen["signal_ts"], withhold=("funding",))
    assert avec == sans and avec["status"] == "setup"
    #: A FAMILY THAT READS IT answers with its named silence.
    import types
    lit = types.SimpleNamespace(**{k: getattr(RR, k) for k in dir(RR) if not k.startswith("__")})
    lit.SERIES = {"candles": 3600, "funding": 7200}
    retenu = preview.preview_at(lit, DEFAUTS, entrees, scen["signal_ts"], withhold=("funding",))
    assert retenu["status"] == "silent"
    assert retenu["text"] == "a series needed by the rule is missing: funding"
