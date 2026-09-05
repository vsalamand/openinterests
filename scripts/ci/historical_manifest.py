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
import ast
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
MANIFEST = REPO / "tests" / "HISTORICAL-MANIFEST.json"

#: Les modules de test qui rejouent l'archive réelle et le moteur. Écrits
#: ici, et marqués `historical` dans leur propre fichier : deux surfaces,
#: et un test vérifie qu'elles s'accordent.
HISTORICAL = ("tests/test_e2_adapter.py",)

#: Les préfixes de données que la validation historique lit.
READS = ("data/hl/",)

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


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _module_file(name: str) -> "Path | None":
    direct = SRC / (name.replace(".", "/") + ".py")
    if direct.exists():
        return direct
    package = SRC / name.replace(".", "/") / "__init__.py"
    return package if package.exists() else None


def _imports(path: Path) -> set:
    """Les imports du PROJET que ce fichier déclare, relatifs résolus."""
    found = set()
    tree = ast.parse(path.read_text(encoding="utf-8"))
    if path.is_relative_to(SRC):
        parts = path.relative_to(SRC).with_suffix("").parts
        package = ".".join(parts[:-1] if path.name == "__init__.py" else parts)
    else:
        package = ""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                root = ".".join(package.split(".")[:-node.level])
                base = f"{root}.{base}" if base else root
            found.add(base)
            found.update(f"{base}.{alias.name}" for alias in node.names)
    return {name for name in found if name.startswith("openinterests")}


def closure() -> list:
    """La fermeture transitive, calculée — jamais recopiée à la main."""
    seen, files = set(), set()
    todo = []
    for relative in HISTORICAL:
        todo.extend(_imports(REPO / relative))
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        path = _module_file(name)
        if path is None:
            continue
        files.add(str(path.relative_to(REPO)))
        todo.extend(_imports(path))
    return sorted(files)


def build() -> dict:
    return {"version": 1,
            "whitelist": list(WHITELIST),
            "reads": list(READS),
            "historical": {r: _digest(REPO / r) for r in HISTORICAL},
            "closure": {r: _digest(REPO / r) for r in closure()}}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    fresh = build()
    if args.write:
        MANIFEST.write_text(json.dumps(fresh, indent=1, ensure_ascii=False)
                            + "\n", encoding="utf-8")
        print(f"écrit : {MANIFEST.relative_to(REPO)}")
        return 0
    if args.check:
        try:
            stored = json.loads(MANIFEST.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"manifeste illisible : {exc}", file=sys.stderr)
            return 1
        if stored != fresh:
            print("le manifeste ne décrit plus l'arbre — régénérer avec "
                  "`--write` et relire la différence", file=sys.stderr)
            return 1
        print("manifeste à jour")
        return 0
    parser.error("--write ou --check")


if __name__ == "__main__":
    raise SystemExit(main())
