#!/usr/bin/env python3
"""LA COMMANDE OPÉRATEUR — le seul chemin qui écrit `unblock`.

Elle vit HORS du pilote, et c'est tout ce qui sépare un coupe-circuit d'une
variable. Un pilote capable de lever le sien n'en a pas : il a un drapeau
qu'il remet à zéro le jour où il se trompe. Ici, le désarmement est un acte
d'opérateur, il laisse une ligne dans le journal, et le pilote ne fait que
la RELIRE.

    python scripts/machine/probe_unblock.py \
        --journal data/probe/journal.jsonl \
        --candidate probe:testnet:M1-C1-V2 \
        --run testnet-1757000000 \
        --why "campagne L3 autorisée par Vincent, fenêtre du <date>"

Elle ne prend aucune clé, ne lit aucun `.env`, ne touche aucun réseau : elle
ajoute une ligne à un fichier.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.machine.execution import (      # noqa: E402
    ExecutionRefusal, Journal)


def unblock(*, journal_path, candidate, run, why) -> dict:
    """Écrit le désarmement, en nommant la campagne qu'il autorise.

    IL NOMME LE `run`, et c'est ce qui l'empêche de se recycler. Un
    désarmement anonyme traînant dans un journal autoriserait la campagne
    suivante, et celle d'après — exactement le droit acquis que la fenêtre
    d'autorisation existe pour interdire.
    """
    if not str(candidate).strip() or not str(run).strip():
        raise ExecutionRefusal(
            "un désarmement nomme le candidat ET le run : sans eux, il "
            "vaudrait pour n'importe quelle campagne")
    if not str(why).strip():
        raise ExecutionRefusal(
            "un désarmement sans motif écrit ne se relit pas : la ligne "
            "dirait qu'on a ouvert, jamais pourquoi")
    return Journal(Path(journal_path)).append({
        "event": "unblock", "candidate": str(candidate), "run": str(run),
        "why": str(why)})


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--journal", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--run", required=True)
    parser.add_argument("--why", required=True)
    args = parser.parse_args(argv)
    try:
        ligne = unblock(journal_path=args.journal, candidate=args.candidate,
                        run=args.run, why=args.why)
    except ExecutionRefusal as exc:
        print(f"REFUS : {exc}", file=sys.stderr)
        return 2
    print(f"unblock écrit pour {ligne['candidate']} / {ligne['run']}")
    return 0


if __name__ == "__main__":          # pragma: no cover - point d'entrée
    raise SystemExit(main())
