#!/usr/bin/env python3
"""L'EMPREINTE DE CE QUE LA CARTE HISTORIQUE OBSERVE — avant, et après.

Les deux suites vont désormais tourner EN MÊME TEMPS dans le même job. La
carte `tests/HISTORICAL-MANIFEST.json` décide du périmètre à payer ; si un
processus écrit dans ce qu'elle observe pendant que l'autre le lit, la
carte cesse de décrire l'arbre qu'elle prétend décrire — et la décision de
périmètre du run suivant serait prise sur une carte fausse, sans que rien
ne le dise.

Ce script rend UNE empreinte de l'ensemble observé : le contenu de chaque
fichier épinglé, et la COMPOSITION de chaque répertoire énuméré. Le job la
prend avant les deux processus et après ; tout écart bloque.

LA COMPOSITION AUTANT QUE LE CONTENU. Un fichier neuf déposé dans un
répertoire observé ne change aucune empreinte de contenu, et change
pourtant ce que la validation historique voit. Le bruit connu
(`__pycache__`, `.pytest_cache`, `.git`) est écarté par la carte elle-même,
jamais par une liste séparée qui divergerait.

AUCUN PARAMÈTRE : un contrôle qu'on peut rediriger est un contrôle qu'on
peut contourner sans que le diff le montre.

Sorties : `0` avec l'empreinte sur stdout · `2` ignorance (carte absente,
illisible, ou décrivant un chemin qui n'existe pas), stdout vide. Rendre
une empreinte sur une carte qu'on n'a pas su lire ferait passer une
ignorance pour une mesure.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

CARTE = "tests/HISTORICAL-MANIFEST.json"

#: Les sections de la carte qui épinglent des FICHIERS par leur contenu.
FICHIERS = ("historical", "anchors", "closure", "files")


def empreinte(carte: dict) -> str:
    """L'empreinte de l'ensemble observé, contenu et composition."""
    condense = hashlib.sha256()
    for section in FICHIERS:
        for relatif in sorted(carte[section]):
            chemin = Path(relatif)
            if not chemin.is_file():
                raise LookupError(f"{relatif} est épinglé et absent")
            digeste = hashlib.sha256(chemin.read_bytes()).hexdigest()
            condense.update(f"{relatif}:{digeste}".encode("utf-8"))
    bruit = set(carte["dir_noise"])
    for relatif in sorted(carte["dirs"]):
        if not os.path.isdir(relatif):
            raise LookupError(f"{relatif} est énuméré et absent")
        noms = sorted(n for n in os.listdir(relatif) if n not in bruit)
        digeste = hashlib.sha256("\n".join(noms).encode("utf-8")).hexdigest()
        condense.update(f"{relatif}/:{digeste}".encode("utf-8"))
    return condense.hexdigest()


def main() -> int:
    try:
        carte = json.loads(Path(CARTE).read_text(encoding="utf-8"))
        rendu = empreinte(carte)
    except (OSError, ValueError, KeyError, LookupError) as e:
        print(f"observed_state: je n'ai pas pu regarder — {type(e).__name__}: "
              f"{e}", file=sys.stderr)
        return 2
    print(rendu)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
