"""LE SECOND PROCESSUS, pour de vrai.

Un double de verrou prouverait notre idée du verrou, pas le verrou. Ce
fichier est donc un point d'entrée exécutable : les tests le lancent par
`subprocess`, et son code de sortie est le fait.

  0 — l'écrivain a démarré (le verrou était libre)
  3 — il a été refusé (un écrivain tient déjà le fichier)
  4 — il a été refusé pour une autre raison, nommée sur stderr
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine.execution import (            # noqa: E402
    ExecutionRefusal)
from openinterests.research.machine.l4 import registry            # noqa: E402


def main(argv) -> int:
    try:
        ecrivain = registry.Writer(argv[0])
    except ExecutionRefusal as exc:
        raison = str(exc)
        print(raison, file=sys.stderr)
        return 3 if "seconde instance" in raison else 4
    ecrivain.close()
    return 0


if __name__ == "__main__":          # pragma: no cover - point d'entrée
    raise SystemExit(main(sys.argv[1:]))
