"""THE REPLAY (mandate MVP 2 T2 §4, Result 2.6–2.9), on the synthetic week of
`test_specialist_range_reclaim`, extended after the setup.

v1 (`min_ratio` 1.5) sees one setup at 08:00 and follows it to yesterday's
high; v2 (`min_ratio` 3) is silent. Derived by hand: the long enters at the
setup close with the engine's 0.04 % slippage, sized for $10 at its stop,
and exits AT the target, a limit fill; fees 0.045 % per side, funding zero.
"""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research.paper.market import Unavailable
from openinterests.specialists import range_reclaim as RR
from openinterests.specialists import replay, store
from openinterests.specialists.admin import Admin
from tests.test_specialist_range_reclaim import DECISION, DEFAUTS, H, scene

MAINTENANT = DECISION + 12 * H


def _bougies(ouvert=False):
    b, _v = scene()
    for k in range(12):
        t = DECISION + k * H
        c = 100000 + 250 * k if not ouvert else 99600
        b[t] = tuple(D(str(x)) for x in (c - 100, c + 150, c - 150, c))
    return [[t, str(o), str(hh), str(l), str(c), "10"] for t, (o, hh, l, c) in sorted(b.items())]


class Marche:
    """The existing reader's shape; funding comes in pages of three hours."""

    def __init__(self, bougies, trou=None, panne=False):
        self.bougies, self.trou, self.panne = bougies, trou, panne
        self.lectures = {"candles": 0, "funding": 0}

    def candles(self, now, lookback):
        self.lectures["candles"] += 1
        if self.panne:
            raise Unavailable("candleSnapshot: timeout")
        return {"closed": self.bougies, "current_open": None, "t_read": now, "source": "x"}

    def funding(self, depuis):
        self.lectures["funding"] += 1
        heures = [t + H for t, *_ in self.bougies if t + H >= depuis and t + H != self.trou][:3]
        return {"rates": [[h, "0"] for h in heures], "t_read": 0, "source": "x"}


def _agent(tmp_path):
    racine = tmp_path / "agents"
    store.create(racine, agent_id="range-btc", name="Range Reclaim · BTC", family=RR.FAMILY,
                 universe=["BTC"], params=DEFAUTS, now=1)
    store.save(racine, "range-btc", universe=["BTC"], params={**DEFAUTS, "min_ratio": "3"}, now=2)
    return racine


def test_one_pass_two_versions_derived_by_hand(tmp_path):
    racine = _agent(tmp_path)
    marche = Marche(_bougies())
    passe = replay.run_pass(racine, "range-btc", [1, 2], market=marche, now=MAINTENANT)
    v1, v2 = passe["blocks"]
    assert (v1["version"], v1["trades"], v1["open"], v1["incomplete"]) == (1, 1, 0, 0)
    (t,) = v1["list"]
    assert (t["signal_ts"], t["side"], t["exit_kind"]) == (DECISION, 1, "take profit")
    b, v = scene()
    plan = RR.evaluate(b, v, DECISION, DEFAUTS)["plan"]
    fill = (D("99500") * D("1.0004")).quantize(D("0.01"))
    stop = D(plan["stop"]).quantize(D("0.01"))
    taille = (D(10) / (fill - stop)).quantize(D("0.00001"), rounding="ROUND_DOWN")
    net = taille * (D(102000) - fill) - D("0.00045") * taille * (fill + D(102000))
    assert D(t["r"]) == (net / 10).quantize(D("0.0001"))
    assert v1["net_r"] == str(D(t["r"]).quantize(D("0.01")))
    assert (v2["version"], v2["trades"], v2["list"]) == (2, 0, [])
    #: ONE READ for both versions: the same candles and funding, hashed once
    assert marche.lectures["candles"] == 1
    assert passe["candles_sha256"] and passe["funding_sha256"]
    assert {k for k in passe} >= {"window", "assumptions", "engine", "code_revision",
                                  "family_version", "blocks"}


def test_a_pass_is_never_rewritten_and_writes_no_journal(tmp_path):
    racine = _agent(tmp_path)
    avant = {p for p in tmp_path.rglob("*") if p.is_file()}
    un = replay.run_pass(racine, "range-btc", [1, 2], market=Marche(_bougies()), now=MAINTENANT)
    fichier = racine / "range-btc" / "passes" / f"{un['pass_id']}.json"
    octets = fichier.read_bytes()
    deux = replay.run_pass(racine, "range-btc", [1, 2], market=Marche(_bougies()), now=MAINTENANT)
    assert deux["pass_id"] != un["pass_id"] and fichier.read_bytes() == octets
    nouveaux = {p for p in tmp_path.rglob("*") if p.is_file()} - avant
    #: TWO PASSES, AND THEIR INPUTS KEPT ONCE (mandate T3 §3.4): no journal.
    assert sorted(p.parent.name for p in nouveaux) == ["inputs", "passes", "passes"]
    assert [p["pass_id"] for p in replay.passes(racine, "range-btc")] == [deux["pass_id"], un["pass_id"]]
    with pytest.raises(store.StoreRefusal, match="never rewritten"):
        store._write(fichier, {}, new=True)


def test_open_and_incomplete_trades_are_counted(tmp_path):
    racine = _agent(tmp_path)
    ouvert = replay.run_pass(racine, "range-btc", [1], market=Marche(_bougies(ouvert=True)),
                             now=MAINTENANT)["blocks"][0]
    assert (ouvert["trades"], ouvert["open"]) == (0, 1)
    troue = replay.run_pass(racine, "range-btc", [1], market=Marche(_bougies(), trou=DECISION + 3 * H),
                            now=MAINTENANT)["blocks"][0]
    assert (troue["trades"], troue["incomplete"]) == (0, 1)


def test_a_failed_read_is_a_failure_and_stores_no_pass(tmp_path):
    racine = _agent(tmp_path)
    with pytest.raises(replay.ReplayFailed, match="timeout"):
        replay.run_pass(racine, "range-btc", [1, 2], market=Marche([], panne=True), now=MAINTENANT)
    assert replay.passes(racine, "range-btc") == []


def test_the_admin_shows_two_blocks_without_ranking_and_binds_a_replay_dossier(tmp_path):
    racine = _agent(tmp_path)
    admin = Admin(agents_dir=racine, paper_dir=tmp_path / "paper", market=Marche(_bougies()),
                  clock=lambda: MAINTENANT)
    forme = {"t": [admin.token], "a": ["1"], "b": ["2"]}
    assert admin.post("/agent/range-btc/replay", {}, forme)[0] == 303
    admin.post("/agent/range-btc/replay", {}, forme)
    page = admin.get("/agent/range-btc", {})[1]
    bloc = page.split('id="replay"')[1]
    assert bloc.count("<h3>v1</h3>") >= 1 and bloc.count("<h3>v2</h3>") >= 1
    assert "Historical replay · product rules · simulated fills" in bloc
    assert "Data and assumptions" in bloc and "Earlier pass" in bloc
    assert not any(m in bloc.lower() for m in ("better", "best", "winner", "rank"))
    passe = replay.passes(racine, "range-btc")[0]["pass_id"]
    assert store.activation_refusal(racine, "range-btc", 2).startswith("range-btc v2 has no")
    admin.post("/agent/range-btc/bind", {"v": ["2"], "pass": [passe]}, {"t": [admin.token]})
    d = store.dossier(racine, "range-btc", 2)
    assert (d["kind"], d["fields"]["pass"]) == ("replay", passe)
    #: the replay dossier satisfies the condition; nothing is activated
    assert store.activation_refusal(racine, "range-btc", 2) is None
    assert store.followed(racine) is None
    #: a replay dossier naming a pass without this version is no dossier
    store.set_dossier(racine, "range-btc", 1, {"pass": "pass-0"}, now=5, kind="replay")
    assert store.dossier(racine, "range-btc", 1) is None
    avant = len(replay.passes(racine, "range-btc"))
    panne = Admin(agents_dir=racine, paper_dir=tmp_path / "p", market=Marche([], panne=True),
                  clock=lambda: MAINTENANT)
    statut, page = panne.post("/agent/range-btc/replay", {}, {"t": [panne.token], "a": ["1"],
                                                              "b": ["2"]})
    assert statut == 502 and "no pass was stored" in page
    assert len(replay.passes(racine, "range-btc")) == avant
