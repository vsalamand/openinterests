"""WHAT WAS KNOWABLE AT T (mandate MVP 2 T3 §4, §10): one availability
filter before every decision — replay, preview, pilot, scenario, examples.

A spy family records, at each decision, the latest candle and the latest
funding rate it could see. The boundary scene puts rows published after T
into the inputs — the candle closing after T, a rate keyed T whose margin
has not elapsed, a rate keyed T + 1 h — and every path decides at T without
them, and identically."""
from __future__ import annotations

import types
from decimal import Decimal as D

import pytest

from openinterests.research.paper import derive as dv
from openinterests.specialists import availability as A
from openinterests.specialists import families, preview, replay, scenario
from openinterests.specialists import value_pullback as VP
from openinterests.specialists.admin import Admin
from openinterests.specialists.family import example_candles, example_funding

H = 3600
T = 1_790_035_200 + 12 * H          # a decision hour
DEBUT = T - 30 * H


def espion(series=None):
    """A family that decides on the newest funding rate it can see: a card
    above 0.0001, silent below; and records what each decision saw."""
    vus = []

    def evaluate(candles, volumes, decision_ts, values, funding=None):
        vus.append({"T": decision_ts, "candle": max(candles), "funding":
                    max(funding) if funding else None,
                    "in": decision_ts in candles or (funding is not None and decision_ts in funding)})
        dernier = funding[max(funding)]
        why = "high" if dernier > D("0.0001") else "low"
        return {"status": "silent", "why": why, "text": why, "facts": {"rate": str(dernier)}}

    m = types.SimpleNamespace(
        FAMILY="spy", VERSION=1, DECISION_H=1, MISSING="missing_data",
        SERIES=series or {"candles": H, "funding": 2 * H},
        SILENCES={"high": "high", "low": "low"}, check=lambda v: [],
        evaluate=evaluate)
    return m, vus


def entrees():
    """Candles and funding from DEBUT through T + 1 h — two rows past T."""
    bougies = {t: (D(100), D(101), D(99), D(100)) for t in range(DEBUT, T + H, H)}
    volumes = {t: D(1) for t in bougies}
    taux = {h: "0.00001" for h in range(DEBUT, T + 2 * H, H)}
    #: THE ROWS AFTER T WOULD FLIP THE VERDICT if a decision at T saw them.
    taux[T] = taux[T + H] = "0.001"
    return bougies, volumes, taux


def test_the_boundary_scene_a_decision_at_T_never_sees_a_row_published_after_T(monkeypatch):
    bougies, volumes, taux = entrees()
    assert T in bougies and T in taux and T + H in taux
    m, vus = espion()
    direct = A.decide(m, T, bougies, volumes, {}, taux)
    assert direct["why"] == "low"
    assert vus[-1] == {"T": T, "candle": T - H, "funding": T - H, "in": False}
    #: THE REPLAY at T, on the same full inputs.
    vus.clear()
    lignes = [[t, *map(str, bougies[t]), "1"] for t in sorted(bougies)]
    replay.run_version(m, {}, {"closed": lignes, "funding": sorted(taux.items())})
    au_t = [v for v in vus if v["T"] == T]
    assert au_t == [{"T": T, "candle": T - H, "funding": T - H, "in": False}]
    assert all(v["candle"] < v["T"] and (v["funding"] or 0) <= v["T"] - H for v in vus)
    #: THE PREVIEW's census at T.
    vus.clear()
    rendu = preview.census(m, bougies, volumes, {}, T + 59 * 60, funding=taux)
    assert rendu["now"]["t"] == T and rendu["now"]["verdict"] == direct
    assert all(v["candle"] < v["T"] and v["funding"] <= v["T"] - H for v in vus)
    #: THE PILOT's derivation, deciding at T on everything it has recorded.
    vus.clear()
    monkeypatch.setitem(families.FAMILIES, "spy", m)
    st = dv.State()
    st.driver = {"kind": "agent", "status": "active", "family": "spy", "family_version": 1,
                 "params": {}, "strategy": "spy", "display": "Spy"}
    dv.apply(st, {"event": "candles", "closed": lignes, "current_open": None,
                  "t_read": T + 2 * H, "source": "test"})
    dv.apply(st, {"event": "funding", "rates": sorted(taux.items()), "t_read": T + 2 * H,
                  "source": "test"})
    dv._tick_agent(st, T, T + 60)
    assert vus == [{"T": T, "candle": T - H, "funding": T - H, "in": False}]
    assert st.ticks[-1] == {"t": T, "status": "ok", "side": None, "why": "low"}
    #: ADDED ROWS CHANGE THE VERDICT OF THE NEXT HOUR, never of T.
    assert A.decide(m, T + H, bougies, volumes, {}, taux)["why"] == "high"


def test_a_rate_keyed_h_is_usable_from_h_plus_the_conservative_margin():
    assert A.FUNDING_MARGIN_S == H
    assert A.last_available(A.FUNDING, T) == T - H
    assert A.last_available(A.CANDLES, T) == T - H
    with pytest.raises(ValueError):
        A.last_available("open_interest", T)


def test_withheld_or_unreadable_funding_is_the_named_silence_and_the_family_is_not_asked():
    bougies, volumes, _taux = entrees()
    m, vus = espion()
    v = A.decide(m, T, bougies, volumes, {}, None)
    assert v == {"status": "silent", "why": "missing_data",
                 "text": "a series needed by the rule is missing: funding",
                 "facts": {"series": "funding"}}
    assert vus == []


def test_funding_older_than_the_declared_freshness_is_the_named_silence():
    bougies, volumes, _t = entrees()
    m, vus = espion()
    #: The newest usable rate is keyed T − 3 h: older than the 2 h accepted.
    vieux = {h: "0.00001" for h in range(DEBUT, T - 2 * H, H)}
    assert A.decide(m, T, bougies, volumes, {}, vieux)["text"].endswith("missing: funding")
    frais = {**vieux, T - 2 * H: "0.00001"}
    assert A.decide(m, T, bougies, volumes, {}, frais)["why"] == "low"


def test_the_candle_closing_at_T_is_required_by_its_freshness():
    bougies, volumes, taux = entrees()
    m, _vus = espion()
    del bougies[T - H]
    assert A.decide(m, T, bougies, volumes, {}, taux)["text"].endswith("missing: candles")


def test_wrong_parameters_have_no_verdict_even_when_a_series_is_missing():
    bougies, volumes, _t = entrees()
    m, _vus = espion()
    m.check = lambda v: ["min_ratio: missing"]
    with pytest.raises(ValueError, match="min_ratio"):
        A.decide(m, T, bougies, volumes, {}, None)


def test_a_family_that_does_not_declare_funding_is_unaffected_by_its_absence():
    ex = VP.EXAMPLES["card"]
    defauts = {p.name: p.default for p in VP.PARAMS}
    avec = A.decide(VP, ex["decision_ts"], *example_candles(ex), defauts, example_funding(ex))
    sans = A.decide(VP, ex["decision_ts"], *example_candles(ex), defauts, None)
    assert avec == sans and avec["status"] == "setup"


def test_a_view_hides_every_row_after_its_last_key():
    vue = A._Upto({1: "a", 2: "b", 3: "c"}, 2)
    assert 3 not in vue and 2 in vue and sorted(vue) == [1, 2] and len(vue) == 2
    with pytest.raises(KeyError):
        vue[3]
    assert dict(A._Upto({1: "0.5"}, 1, D)) == {1: D("0.5")}


def test_the_scenario_and_the_admin_examples_decide_through_the_filter(monkeypatch, tmp_path):
    appels = []
    vrai = A.decide

    def trace(module, T, *a, **k):
        appels.append(T)
        return vrai(module, T, *a, **k)
    monkeypatch.setattr(scenario, "decide", trace)
    import openinterests.specialists.admin as admin_mod
    monkeypatch.setattr(admin_mod, "decide", trace)
    from openinterests.specialists import range_reclaim as RR
    scen = scenario.load(RR.SCENARIO, network=scenario.DEMO)
    defauts = {p.name: p.default for p in RR.PARAMS}
    scenario.play(RR, defauts, scen)
    Admin(agents_dir=tmp_path / "a", paper_dir=tmp_path / "p", market=None).example_verdict(
        RR, {"family": RR.FAMILY, "display": "x"}, defauts, RR.EXAMPLES["silence"])
    assert appels == [scen["signal_ts"], RR.EXAMPLES["silence"]["decision_ts"]]


class _MarcheSansFunding:
    def candles(self, now, lookback):
        bougies, _v, _t = entrees()
        return {"closed": [[t, *map(str, c), "1"] for t, c in sorted(bougies.items())],
                "current_open": None, "t_read": now, "source": "test"}

    def funding(self, start):
        from openinterests.research.paper.market import Unavailable
        raise Unavailable("fundingHistory: URLError")


def test_the_admin_preview_says_the_named_silence_when_funding_cannot_be_read(tmp_path, monkeypatch):
    m, _vus = espion()
    monkeypatch.setitem(families.FAMILIES, "spy", m)
    admin = Admin(agents_dir=tmp_path / "a", paper_dir=tmp_path / "p",
                  market=_MarcheSansFunding(), clock=lambda: T + 600)
    rendu = admin.preview_block({"family": "spy"}, {})
    assert "Now: silent — a series needed by the rule is missing: funding." in rendu
    assert "unavailable" not in rendu.lower()
