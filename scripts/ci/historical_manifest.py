"""LE MANIFESTE DE LA VALIDATION HISTORIQUE — ce qu'elle est, ce qu'elle lit.

La décision de périmètre ne peut économiser la validation historique que si
elle sait EXACTEMENT ce dont cette validation dépend. Ce fichier calcule
cette carte, et la carte est vérifiable : chaque entrée porte l'empreinte
du fichier au moment où elle a été écrite.

TROIS ENSEMBLES, ET LEUR DISJONCTION EST LA PROPRIÉTÉ
-------------------------------------------------------
  - `historical` : les modules de test marqués `historical` ;
  - `closure`    : la fermeture TRANSITIVE de leurs imports du projet — un
                   module importé indirectement compte autant que celui
                   qu'on nomme ;
  - `reads`      : les préfixes de chemins de données qu'ils lisent.

La liste blanche doit être disjointe des trois. Si un fichier autorisé
était lu par la validation historique, le modifier sauterait précisément le
contrôle qui en dépend — et l'économie se paierait en preuve.

POURQUOI UNE EMPREINTE ET PAS UNE DATE
----------------------------------------
Une carte périmée qui se croit à jour est pire que pas de carte. Les
empreintes rendent la péremption CONSTATABLE : un octet qui bouge sans que
le manifeste soit régénéré rend la décision `full`, fail-closed, au lieu de
laisser croire que la clôture est encore celle-là.

    python3 scripts/ci/historical_manifest.py --write   # régénère
    python3 scripts/ci/historical_manifest.py --check   # exit 1 si périmé
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
MANIFEST = REPO / "tests" / "HISTORICAL-MANIFEST.json"

#: Les modules de test qui rejouent l'archive réelle et le moteur. Écrits
#: ici, et marqués `historical` dans leur propre fichier : deux surfaces,
#: et un test vérifie qu'elles s'accordent.
HISTORICAL = ("tests/test_e2_adapter.py",)

#: LA DÉFINITION, ÉCRITE. Est « historique » un module qui rejoue
#: l'ARCHIVE COMMITTÉE (`data/hl/`) à travers le moteur de recherche, et
#: dont le coût est donc réellement payé en intégration continue.
#:
#: `tests/test_m1_adapter.py` lit une archive d'exploration qui n'est PAS
#: dans le dépôt (`data/binance/`) : ses deux contrôles de parité SAUTENT
#: partout où l'archive est absente, et le fichier entier coûte 4,4 s.
#: Le classer historique déplacerait 25 tests rapides pour isoler deux
#: tests qui ne tournent jamais ici. Il reste donc dans la suite normale,
#: et cette phrase est là pour que le choix ne diverge pas en silence.

#: LA LISTE BLANCHE — les fichiers dont la modification SEULE permet de ne
#: pas payer la validation historique.
#:
#: Elle ne contient que des fichiers qui EXISTENT, jamais un répertoire, et
#: jamais un fichier à venir : une liste fermée n'accorde pas aujourd'hui
#: une permission à un contenu que personne n'a lu. Tout le reste — code,
#: tests, workflows, scripts — rend `full`, y compris la livraison qui
#: écrit ces lignes.
WHITELIST = (
    "deploy/.qa",
    "docs/CI-LIMITS.md",
    "docs/PILOTAGE.md",
    ".claude/skills/ship/SKILL.md",
)


def _run_historical(write: bool) -> int:
    """LA SEULE FAÇON D'OBSERVER EST DE FAIRE TOURNER.

    La clôture était calculée depuis l'AST : un import dynamique n'y
    figurait pas, et la carte affirmait une clôture plus petite que la
    vraie. On ne peut pas lire dans un fichier ce qu'un processus chargera
    — il faut le charger. Le manifeste est donc produit PAR la session
    historique, à travers le hook d'audit de `tests/conftest.py`.

    Le prix est assumé : régénérer le manifeste coûte une validation
    historique complète. C'est ce que « observé » veut dire.
    """
    environment = {**os.environ, "OI_HISTORICAL_AUDIT": "1"}
    if write:
        environment["OI_HISTORICAL_MANIFEST_WRITE"] = "1"
    # LA COLLECTE EST CIBLÉE SUR LES MODULES DÉCLARÉS, et ce n'est pas un
    # détail : `pytest tests -m historical` COLLECTE toute la suite avant
    # de désélectionner, donc importe tout, donc `sys.modules` contient à
    # la fin 103 modules de production — la clôture du PROCESSUS, pas celle
    # de la validation historique. Mesuré : 103 contre 30.
    #
    # Cibler les modules déclarés est sûr parce qu'une autre preuve le
    # tient : un test compare NOMMÉMENT les tests désélectionnés par
    # `not historical` à l'ensemble déclaré. Un module marqué historique
    # ailleurs ferait tomber ce test, pas passer celui-ci en silence.
    done = subprocess.run(
        [sys.executable, "-m", "pytest", *HISTORICAL, "-q", "-m",
         "historical", "-p", "no:cacheprovider"],
        cwd=str(REPO), env=environment)
    return done.returncode


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build() -> dict:
    """Les seules parties DÉCLARÉES. Le reste — clôture, données, ancres —
    est OBSERVÉ par la session historique et écrit par le hook d'audit."""
    return {"version": 2,
            "whitelist": list(WHITELIST),
            "historical": list(HISTORICAL)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true",
                        help="fait tourner la validation historique et écrit "
                             "ce qu'elle a observé")
    parser.add_argument("--check", action="store_true",
                        help="fait tourner la validation historique et refuse "
                             "si ce qu'elle observe diffère du manifeste")
    args = parser.parse_args()
    if not (args.write or args.check):
        parser.error("--write ou --check")
    if args.write and not MANIFEST.exists():
        # Amorçage : le hook a besoin des parties déclarées pour écrire.
        MANIFEST.write_text(json.dumps(build(), indent=1, ensure_ascii=False)
                            + "\n", encoding="utf-8")
    return _run_historical(write=args.write)


if __name__ == "__main__":
    raise SystemExit(main())
