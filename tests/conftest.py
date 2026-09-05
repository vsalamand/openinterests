"""Suite-wide guards.

NO TEST WRITES A PRODUCTION JOURNAL. The panel's token meter appends to
`data/metrics.jsonl`, and a test run put five kilobytes of fabricated
`product: "panel"` rows into it — invisible, because that file is
gitignored and lives only on the VPS in production. Two test modules
import `analysis/panel.py` by two different routes (importlib by path, and
`from analysis import panel`), so they hold two module objects: patching
one leaves the other writing for real. The redirect goes through the
environment instead, which every module object reads.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
MANIFEST = REPO / "tests" / "HISTORICAL-MANIFEST.json"

#: LE HOOK D'AUDIT NE S'ARME QUE POUR L'INVOCATION HISTORIQUE DÉDIÉE.
#:
#: Il est gouverné par une VARIABLE D'ENVIRONNEMENT, pas par une inspection
#: des marqueurs sélectionnés : une décision qui dépendrait de l'ordre de
#: collecte ou de ce que pytest a retenu changerait de sens selon la façon
#: dont on lance la suite. Ici, l'invocation historique le pose, et la suite
#: normale ne le voit jamais — elle ne paie donc rien pour lui.
ARMED = os.environ.get("OI_HISTORICAL_AUDIT") == "1"

#: Ce que le hook a vu ouvrir. Une liste, remplie par un hook d'audit
#: Python : on n'instrumente pas le code testé, on OBSERVE le processus.
_OPENED: list = []


def _watch(event, arguments):
    if event == "open":
        _OPENED.append(str(arguments[0]))


if ARMED:                                    # pragma: no cover - process-wide
    sys.addaudithook(_watch)


def pytest_sessionfinish(session, exitstatus):
    """LE MANIFESTE EST VÉRIFIÉ DANS LE PROCESSUS QUI A FAIT LE TRAVAIL.

    Vérifier ailleurs reviendrait à croire sur parole que la validation
    historique lit ce qu'elle déclare lire. Ici, on regarde ce que le
    processus a réellement ouvert, et on le confronte à la carte sur
    laquelle la décision de périmètre s'appuie.

    Deux propriétés, et un échec de session si l'une tombe :
      - chaque fichier du manifeste porte encore son empreinte ;
      - aucun fichier de la LISTE BLANCHE n'a été lu. S'il l'était, le
        modifier permettrait d'économiser précisément le contrôle qui en
        dépend — l'économie se paierait en preuve.
    """
    if not ARMED or exitstatus != 0:
        return
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for section in ("historical", "closure"):
        for relative, digest in manifest[section].items():
            path = REPO / relative
            found = hashlib.sha256(path.read_bytes()).hexdigest()
            if found != digest:
                raise pytest.UsageError(
                    f"manifeste périmé : {relative} a changé depuis sa "
                    "dernière régénération — la décision de périmètre "
                    "s'appuierait sur une carte fausse")
    blanche = {str(REPO / relative) for relative in manifest["whitelist"]}
    touchee = sorted(blanche.intersection(_OPENED))
    if touchee:
        raise pytest.UsageError(
            "la validation historique a LU un fichier de la liste blanche : "
            f"{touchee} — le modifier permettrait d'économiser le contrôle "
            "qui en dépend")


@pytest.fixture(autouse=True)
def _journals_are_scratch(tmp_path, monkeypatch):
    monkeypatch.setenv("OI_METRICS_PATH", str(tmp_path / "metrics.jsonl"))
