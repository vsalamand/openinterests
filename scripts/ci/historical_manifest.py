"""LE MANIFESTE DE LA VALIDATION HISTORIQUE — ce qu'elle est, ce qu'elle lit.

La décision de périmètre ne peut économiser la validation historique que si
elle sait EXACTEMENT ce dont cette validation dépend. Ce fichier calcule
cette carte, et la carte est vérifiable : chaque entrée porte l'empreinte
du fichier au moment où elle a été écrite.

CINQ ENSEMBLES OBSERVÉS, ET CE QUI S'ÉCONOMISE EST LEUR COMPLÉMENT
------------------------------------------------------------------
  - `historical` : les modules de test marqués `historical` ;
  - `anchors`    : le hook d'audit et ce générateur — sans eux, on
                   affaiblit l'observation sans qu'une empreinte ne bouge ;
  - `closure`    : les modules de production RÉELLEMENT CHARGÉS, lus dans
                   `sys.modules` ; un AST ne voit ni les imports dynamiques
                   ni les `__init__.py` de paquet ;
  - `files`      : tous les fichiers du dépôt réellement ouverts, avec leur
                   empreinte. Un PRÉFIXE déclaré ne dit pas quels fichiers
                   ont été lus, et ne bouge pas quand leur contenu change ;
  - `dirs`       : les répertoires ÉNUMÉRÉS, empreints par leur COMPOSITION ;
  - `mechanical_dirs` : les répertoires énumérés SEULEMENT par l'import
                   Python ou la collecte pytest — NOMMÉS, sans empreinte
                   de composition ; leurs additions sont jugées par le
                   décideur (arbitrage A, 2026-09-15, format 4).

Ce qui s'économise est défini comme ce que les cinq ne tiennent pas (mandat
Vincent 2026-09-13) — sauf deux déclarations, écrites ici parce qu'aucune
observation ne peut les produire : les chemins TOUJOURS COMPLETS et les
RACINES DE DÉCOUVERTE.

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
#: La version du format. Elle vit ICI, avec les autres déclarations : le
#: manifeste ne dicte pas la sienne.
VERSION = 4

#: LES NOMS QU'UNE COMPOSITION DE RÉPERTOIRE IGNORE.
#:
#: `os.listdir` rend aussi les caches. Un `__pycache__` créé par un import
#: changerait l'empreinte de composition sans qu'aucune dépendance n'ait
#: bougé : la carte serait périmée selon que la suite a tourné ou non, et
#: le chemin rapide deviendrait inatteignable. Fail-closed pour du bruit
#: n'est pas de la prudence, c'est un garde qui ne discrimine plus rien.
#:
#: La liste vit ICI et voyage dans le manifeste : le hook qui l'écrit et le
#: décideur qui la relit lisent la même — deux surfaces, une vérité.
DIR_NOISE = ("__pycache__", ".pytest_cache", ".git")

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

#: LES CHEMINS TOUJOURS COMPLETS — ce que la carte ne peut pas observer, ce
#: qui la produit, et ce qui la prouve (mandat Vincent 2026-09-13, onze
#: chemins, épinglés en toutes lettres par un test).
#:
#: Des CHEMINS, pas des fichiers présents : `uv.lock` n'existe pas sur
#: `main`, et c'est son AJOUT qui changerait la résolution des dépendances
#: de la suite. Jamais un répertoire ni un motif : l'appartenance se compare
#: à la ligne exacte du diff.
ALWAYS_FULL = (
    "pyproject.toml",
    "uv.lock",
    ".github/workflows/tests.yml",
    "tests/conftest.py",
    "scripts/ci/historical_manifest.py",
    "scripts/ci/test_scope.sh",
    "tests/HISTORICAL-MANIFEST.json",
    "tests/test_test_scope.py",
    "tests/test_historical_manifest.py",
    "tests/test_historical_manifest_writes.py",
    "tests/test_ci_topology.py",
)

#: LES RACINES DE DÉCOUVERTE — les entrées de `sys.path` de la session
#: historique dont la COMPOSITION échappe à la carte.
#:
#: La racine du dépôt : `python -m` y place le répertoire courant, et le
#: hook range cette racine dans le bruit. `src` : `pythonpath`, énuméré
#: avant que le hook ne soit armé. Une entrée NEUVE sous l'une d'elles — un
#: `conftest.py`, un `pytest.ini`, un module homonyme d'une dépendance —
#: change ce que la session découvre sans qu'aucune empreinte ne bouge.
#: `tests` n'en est pas : il est énuméré par la collecte, donc NOMMÉ dans
#: `mechanical_dirs`, et ses additions sont jugées par le décideur.
DISCOVERY_ROOTS = (".", "src")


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
    # de la validation historique. Mesuré : 103 contre 13.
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
    """LES SEULES PARTIES DÉCLARÉES, et elles font AUTORITÉ.

    Le reste est OBSERVÉ par la session et écrit par le hook. Ces champs
    étaient repris de l'ANCIEN manifeste au moment de le régénérer : changer
    la liste d'alors ici et lancer `--write` réécrivait l'ancienne. Le
    manifeste était l'autorité de sa propre régénération — une carte qui se
    recopie elle-même ne se corrige jamais.
    """
    return {"version": VERSION,
            "always_full": list(ALWAYS_FULL),
            "discovery_roots": list(DISCOVERY_ROOTS),
            "historical": list(HISTORICAL),
            "dir_noise": list(DIR_NOISE)}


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
