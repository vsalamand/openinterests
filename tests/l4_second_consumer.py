"""UN CONSOMMATEUR DANS UN AUTRE PROCESSUS, pour de vrai.

Un double de verrou prouverait notre idée du verrou, pas le verrou. Les
tests lancent ce fichier par `subprocess`, et son code de sortie est le
fait :

  0 — il a consommé
  3 — refusé à la construction : un consommateur tient déjà le registre
  5 — refusé à la consommation : l'intention est déjà terminale
  4 — refusé pour une autre raison, nommée sur stderr

Arguments : intentions, décisions, journal, identifiant, instant, et en
option un fichier-signal attendu avant de démarrer — pour lancer deux
consommateurs AU MÊME MOMENT plutôt que l'un après l'autre.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine.execution import (            # noqa: E402
    ExecutionRefusal)
from openinterests.research.machine.l4 import consumption          # noqa: E402


def main(argv) -> int:
    intentions, decisions, journal, intention_id, maintenant = argv[:5]
    if len(argv) > 5:
        signal, fin = Path(argv[5]), time.monotonic() + 30
        while not signal.exists() and time.monotonic() < fin:
            time.sleep(0.002)
    try:
        consommateur = consumption.Consumer(
            intentions, decisions_path=decisions, journal_path=journal,
            now=lambda: maintenant)
    except ExecutionRefusal as exc:
        print(exc, file=sys.stderr)
        return 3 if "seconde instance" in str(exc) else 4
    try:
        consommateur.consume(intention_id)
    except ExecutionRefusal as exc:
        print(exc, file=sys.stderr)
        return 5 if "déjà terminale" in str(exc) else 4
    finally:
        consommateur.close()
    return 0


if __name__ == "__main__":          # pragma: no cover - point d'entrée
    raise SystemExit(main(sys.argv[1:]))
