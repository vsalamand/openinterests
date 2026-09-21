"""LE REJEU HORS LIGNE DE LA PREMIÈRE CAMPAGNE TESTNET — révision R9.

La campagne `testnet-l3-20260921` (2026-09-21) s'est arrêtée à sa première
réconciliation : cinq fills ETH du 2026-09-12, d'`oid` inconnu du journal,
ont rendu ETH INDÉTERMINÉ, et `repos-accuse-perdu` a refusé d'ouvrir. Ces
cinq fills sont rejoués ici tels que l'exchange les a rendus, extraits du
transcript publié (fixture : son empreinte et ses numéros de ligne).

Deux preuves, et elles ne se confondent pas :
1. le VRAI transport, puis le noyau : sans leur date — comme la lecture
   composite les rendait à la ligne 15 — les cinq fills bloquent ETH, ce qui
   reproduit l'incident ; avec la date d'exchange, ils sont publiés
   historiques et ETH reste mesurable ;
2. une campagne complète sur la doublure, ensemencée des mêmes fills, passe
   la réconciliation de `repos-annule` et va au bout.

Aucun réseau : ni le transcript ni la doublure ne parlent à Hyperliquid.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from exchange_double import ExchangeDouble                        # noqa: E402
from openinterests.research.machine import execution as X        # noqa: E402
from openinterests.research.machine import hl_transport as HL    # noqa: E402
from openinterests.research.machine import probe as R             # noqa: E402
from test_probe_pilot import (SCENE_DE_COMPTE, _campagne, _plant,  # noqa: E402
                              _probe, _trace)

FIXTURE = json.loads(
    (Path(__file__).resolve().parent / "fixtures"
     / "testnet-l3-20260921-historical-fills.json").read_text(encoding="utf-8"))

#: Les `oid` des cinq fills, dans l'ordre où l'exchange les a rendus.
OIDS = [f["oid"] for f in FIXTURE["fills"]]


@pytest.fixture(autouse=True)
def _an_arbitrary_clean_tree(tmp_path_factory, monkeypatch):
    """La sonde refuse de publier un commit quand l'arbre s'écarte de HEAD :
    le rejeu tourne sur un arbre à lui, comme les tests du pilote."""
    monkeypatch.setattr(R, "_TREE", _plant(tmp_path_factory.mktemp("arbre")))


def _reconcile_through_the_real_transport(tmp_path, fills):
    """Le noyau, lisant `fills` par le transport gelé, sans ordre du run."""
    journal = X.Journal(tmp_path / "orders.jsonl")
    journal.append({"event": "unblock", "why": "rejeu (test)",
                    "candidate": "probe:testnet:sonde-L3"})
    transport = HL.HyperliquidTransport(
        "testnet", account_address=FIXTURE["account"], signer=None,
        http=lambda body: {"openOrders": [],
                           "clearinghouseState": {"assetPositions": []},
                           "userFills": fills}[body["type"]])
    executor = X.Executor(journal, transport,
                          candidate="probe:testnet:sonde-L3")
    return executor, executor.reconcile()


def test_the_fixture_is_the_published_answer():
    """Les cinq fills viennent de la ligne 21 du transcript publié, et la
    lecture composite de la ligne 15 les rendait sans date."""
    assert FIXTURE["source"]["sha256"] == (
        "b52eb0461714dc5b35003e2d5e3b0b27d3c2ef0d8b26c493ccf333da4904ed00")
    assert len(FIXTURE["fills"]) == 5
    assert sorted(f["oid"] for f in FIXTURE["snapshot_fills"]) == sorted(OIDS)
    assert all("time" not in f for f in FIXTURE["snapshot_fills"])
    assert all(f["time"] < FIXTURE["genesis_t_wall"] * 1000
               - X.FILL_WINDOW_DELTA_MS for f in FIXTURE["fills"])


def test_without_their_date_the_five_fills_reproduce_the_incident(tmp_path):
    """Le noyau d'avant R9 ne voyait pas la date : les cinq fills sont
    alors des inconnus sans date, jamais historiques — ETH se bloque, comme
    le 2026-09-21."""
    sans_date = [{k: v for k, v in f.items() if k != "time"}
                 for f in FIXTURE["fills"]]
    transport = HL.HyperliquidTransport(
        "testnet", account_address=FIXTURE["account"], signer=None,
        http=lambda body: {"openOrders": [],
                           "clearinghouseState": {"assetPositions": []},
                           "userFills": sans_date}[body["type"]])
    assert transport.snapshot()["outcome"] == "unknown"
    journal = X.Journal(tmp_path / "orders.jsonl")
    journal.append({"event": "unblock", "why": "rejeu (test)",
                    "candidate": "probe:testnet:sonde-L3"})
    executor = X.Executor(journal, _Snapshot(FIXTURE["snapshot_fills"]),
                          candidate="probe:testnet:sonde-L3")
    rep = executor.reconcile()
    assert rep["undetermined_coins"] == ["ETH"]
    assert rep["historical_fills"] == []


def test_with_their_exchange_date_the_five_fills_are_historical(tmp_path):
    """R9 : le transport porte la date, le noyau les publie historiques, et
    ETH reste mesurable — la réconciliation de `repos-annule` passe."""
    executor, rep = _reconcile_through_the_real_transport(
        tmp_path, FIXTURE["fills"])
    assert rep["undetermined_coins"] == []
    assert rep["historical_fills"] == OIDS
    assert executor.exposure().get("ETH", 0.0) == 0.0, (
        "ETH n'est plus mesurable : un fill historique l'a bloqué")


def test_the_replayed_campaign_goes_past_the_first_reconciliation(tmp_path):
    """La campagne entière, sur la doublure ensemencée des cinq fills :
    `repos-annule` est établi, `repos-accuse-perdu` ouvre, et aucun coin
    n'est rendu indéterminé par un fill qu'aucune intention ne porte."""
    sonde = _probe(candidate="sonde-L3")
    double = ExchangeDouble(script=_trace(sonde), **SCENE_DE_COMPTE)
    double.fills = [dict(f) for f in FIXTURE["fills"]]
    piece = _campagne(tmp_path, probe=sonde, double=double)
    rapport = piece["pilot"].run()
    lignes = [json.loads(l) for l in piece["journal"].read_text(
        encoding="utf-8").splitlines() if l]
    assert not [l for l in lignes if l["event"] == "undetermined"
                and "aucune intention" in (l.get("why") or "")]
    assert rapport["facts"]["C1-repos"] == "established"
    assert rapport["verdict"] == "RUN", rapport.get("why")


class _Snapshot:
    """Un transport qui ne sait que rendre une lecture — celle de la
    ligne 15 du transcript, sans date."""

    def __init__(self, fills):
        self._fills = fills

    def snapshot(self):
        return {"outcome": "accepted", "open": [], "positions": [],
                "fills": [dict(f) for f in self._fills]}
