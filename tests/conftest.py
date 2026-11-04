"""Suite-wide guards.

NO TEST WRITES A PRODUCTION JOURNAL. The panel's token meter appends to
`data/metrics.jsonl`, and a test run put five kilobytes of fabricated
`product: "panel"` rows into it — invisible, because that file is
gitignored and lives only on the VPS in production. The redirect goes
through the environment, which every module object reads.

AND NO TEST REACHES THE NETWORK — voir `_the_network_is_sealed`. Même
raison, un cran plus loin : un garde posé fichier par fichier manque le
fichier jumeau.

The historical-manifest audit hook that used to live here (observed
dependency map of the historical validation, compared byte for byte at
session end) was removed on 2026-09-21 with the delivery-machine reform:
the historical validation is now a separate CI lane, chosen by the paths a
change touches, and no longer needs a map of what it reads.
"""
from __future__ import annotations

import urllib.request

import pytest


@pytest.fixture(autouse=True)
def _the_network_is_sealed(monkeypatch):
    """AUCUN TEST DE CETTE SUITE NE SORT SUR LE RÉSEAU.

    `urllib.request.urlopen` est la SORTIE UNIQUE du dépôt :
    `data/http.py` la résout à l'appel et tout adaptateur passe par lui
    (`hl_transport.py` et `notify/telegram.py` l'appellent directement,
    et de la même façon). La sceller ferme la CLASSE au lieu d'allonger
    une liste de noms.

    FAIL-CLOSED, SANS ÉCHAPPATOIRE. Aucun `marker` d'exemption : un test
    qui a besoin de données doit injecter un seam. L'erreur levée est une
    `OSError`, la forme exacte qu'un réseau mort produit.
    """
    def _no_network(*_a, **_k):
        raise OSError("network sealed in tests — inject a fetcher seam")

    monkeypatch.setattr(urllib.request, "urlopen", _no_network)
    #: AND THE ONE READER'S KEPT CONNECTIONS (2026-11-04, `network._post_kept`): no HTTPS connection either
    import http.client
    monkeypatch.setattr(http.client.HTTPSConnection, "connect", _no_network)


@pytest.fixture(autouse=True)
def _journals_are_scratch(tmp_path, monkeypatch):
    monkeypatch.setenv("OI_METRICS_PATH", str(tmp_path / "metrics.jsonl"))


@pytest.fixture(autouse=True)
def _the_circuit_is_testnet(monkeypatch):
    """THE SCENES TRADE ON TESTNET (Mainnet readiness plan, M1): production declares `OI_NETWORK` in each unit, without
    a default (`tests/test_units_declare_the_network.py`, with the `deploy/` change); the scenes are Testnet's. A test of
    Mainnet or of an unset network sets or removes it itself."""
    monkeypatch.setenv("OI_NETWORK", "testnet")
