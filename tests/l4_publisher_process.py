"""LE PUBLIEUR, DANS SON PROPRE PROCESSUS — pour le `fsync` suspendu.

Un double dans un seul processus ne montre pas ce que l'AUTRE voit.

`write_durably` écrit, vide le tampon de Python, PUIS `fsync`e : après le
`flush`, les octets sont dans le cache du système et donc **visibles** à
un autre processus, alors que rien n'est encore durable. C'est exactement
le cas de §2quinquies.5.2, et c'est le TROISIÈME `fsync` de `publish` —
*(a)*, puis le répertoire, puis celui-ci — qu'on suspend.

  argv : <journal> <intention_id> <nonce>
  sortie : la ligne `pret` dès que la suspension commence, puis le
           résultat de `publish` en JSON quand elle se lève.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import execution                # noqa: E402
from openinterests.research.machine.l4 import publication           # noqa: E402

QUAND = "2026-09-13T08:00:00Z"


def main(argv) -> int:
    journal, intention, nonce = argv
    publieur = publication.Publisher(journal, now=lambda: QUAND)
    decision = {"event": "approuvée", "intention_id": intention,
                "nonce": nonce, "not_before": "2026-09-13T00:00:00Z",
                "not_after": "2026-09-13T23:59:59Z"}
    ligne = publieur.decide(decision)

    vrai, compteur = execution.os.fsync, {"n": 0}

    def suspendu(fd):
        compteur["n"] += 1
        if compteur["n"] == 3:          # celui de la ligne `publiée`
            print("pret", flush=True)   # … elle est écrite et visible
            time.sleep(3)
        return vrai(fd)

    execution.os.fsync = suspendu
    try:
        print(json.dumps(publieur.publish({**decision, "sha": ligne["sha"]})),
              flush=True)
    finally:
        execution.os.fsync = vrai
    return 0


if __name__ == "__main__":          # pragma: no cover - point d'entrée
    raise SystemExit(main(sys.argv[1:]))
