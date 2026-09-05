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
import pathlib
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "src"
MANIFEST = REPO / "tests" / "HISTORICAL-MANIFEST.json"

#: LES FICHIERS QUI ANCRENT LE CONTRÔLE LUI-MÊME. Un manifeste qui décrit
#: tout sauf l'outil qui le produit et celui qui l'observe laisse un angle
#: mort exactement là où il compte : on pourrait affaiblir le hook sans
#: qu'aucune empreinte ne bouge.
ANCHORS = ("tests/conftest.py", "scripts/ci/historical_manifest.py")

#: LE HOOK D'AUDIT NE S'ARME QUE POUR L'INVOCATION HISTORIQUE DÉDIÉE.
#:
#: Gouverné par une VARIABLE D'ENVIRONNEMENT, pas par une inspection des
#: marqueurs sélectionnés : une décision qui dépendrait de l'ordre de
#: collecte ou de ce que pytest a retenu changerait de sens selon la façon
#: dont on lance la suite.
ARMED = os.environ.get("OI_HISTORICAL_AUDIT") == "1"
WRITING = os.environ.get("OI_HISTORICAL_MANIFEST_WRITE") == "1"

#: Ce que le processus a réellement touché. TROIS événements, pas un :
#: `open` seul manque tout ce qui passe par un parcours de répertoire, et
#: une dépendance découverte par `listdir` est une dépendance quand même.
_TOUCHED: set = set()

#: Les chemins qu'on n'a PAS SU résoudre. Ils ne deviennent jamais
#: silencieusement « aucune lecture » : leur présence fait échouer la
#: session, parce qu'une observation qu'on ne sait pas interpréter n'est
#: pas une observation vide.
_UNRESOLVED: set = set()

_WATCHED = ("open", "os.listdir", "os.scandir")


def normalise(raw) -> "str | None":
    """L'IDENTITÉ D'UN FICHIER, ET UNE SEULE.

    L'événement d'audit rend le chemin TEL QUE L'APPELANT L'A ÉCRIT :
    relatif ici, absolu là, parfois un descripteur. La liste blanche, elle,
    était comparée en absolu. Une même lecture échappait donc au contrôle
    selon la façon dont elle était écrite — deux identités pour un seul
    fichier, la classe de défaut que ce dépôt paie en boucle.
    """
    if isinstance(raw, bytes):
        try:
            raw = raw.decode("utf-8")
        except UnicodeDecodeError:
            return None
    if not isinstance(raw, str) or not raw:
        return None
    try:
        return os.path.realpath(os.path.join(os.getcwd(), raw))
    except (OSError, ValueError):
        return None


def _watch(event, arguments):                # pragma: no cover - process-wide
    if event not in _WATCHED:
        return
    resolved = normalise(arguments[0])
    if resolved is None:
        _UNRESOLVED.add(repr(arguments[0])[:200])
    else:
        _TOUCHED.add(resolved)


if ARMED:                                    # pragma: no cover - process-wide
    sys.addaudithook(_watch)


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _under(root: Path, resolved: str) -> "str | None":
    """Le chemin relatif au dépôt, ou `None` s'il est ailleurs."""
    try:
        return str(Path(resolved).relative_to(root))
    except ValueError:
        return None


def observed_closure(modules=None) -> dict:
    """LA FERMETURE RÉELLEMENT CHARGÉE, lue dans `sys.modules`.

    Elle était calculée depuis l'AST : un import dynamique — `importlib`,
    un import dans une fonction, un module chargé par une dépendance — n'y
    apparaissait pas, et la carte affirmait une clôture plus petite que la
    vraie. Modifier un module invisible ne périmait alors rien.
    """
    found = {}
    for module in list((sys.modules if modules is None else modules).values()):
        origin = getattr(module, "__file__", None)
        if not origin:
            continue
        resolved = normalise(origin)
        if resolved is None:
            continue
        relative = _under(SRC, resolved)
        if relative is None:
            continue
        path = SRC / relative
        if path.is_file():
            found[str(path.relative_to(REPO))] = _digest(path)
    return dict(sorted(found.items()))


#: Ce qu'on ne compte jamais comme une dépendance : la mécanique de git,
#: les caches, et la carte elle-même (le hook la lit pour se comparer).
_BRUIT = (".git", "__pycache__", ".pytest_cache")


def _est_du_bruit(relative: str) -> bool:
    parts = pathlib.PurePosixPath(relative).parts
    return (not parts or parts[0] in _BRUIT or any(p in _BRUIT for p in parts)
            or relative == "tests/HISTORICAL-MANIFEST.json")


def observed_files(touched=None, deja=()) -> dict:
    """TOUS LES FICHIERS DU DÉPÔT RÉELLEMENT OUVERTS, avec leur empreinte.

    Deux versions se sont trompées ici, dans le même sens.

    La première ne portait qu'un PRÉFIXE — `data/hl/` — présenté comme une
    preuve. Un préfixe ne dit pas quels fichiers ont été lus, et il ne
    bouge pas quand leur contenu change.

    La seconde a corrigé ça mais a gardé le filtre `data/`, et c'était
    encore une carte qui décrit ce qu'on croyait au lieu de ce qui est :
    la validation historique ouvre **vingt-trois** autres fichiers du
    dépôt — les rapports de `docs/machine/e2/`, les registres
    `PREREGISTRATIONS.jsonl`, `MACHINE-FACTS.jsonl`, `REGISTRY.jsonl`, les
    lectures de `docs/v5/`, `pyproject.toml`. Les modifier ne périmait
    rien.
    """
    found = {}
    for resolved in sorted(_TOUCHED if touched is None else touched):
        relative = _under(REPO, resolved)
        if relative is None or _est_du_bruit(relative) or relative in deja:
            continue
        path = REPO / relative
        if path.is_file():
            found[relative] = _digest(path)
    return dict(sorted(found.items()))


def observed_dirs(touched=None) -> dict:
    """LES RÉPERTOIRES ÉNUMÉRÉS, et l'empreinte de LEUR COMPOSITION.

    `docs/machine/e2/` est parcouru par `glob("*INVALID*.json")`, et le
    résultat de ce parcours PARTICIPE au verdict : le test exige que les
    runs invalidés soient tous conservés et que leurs index se suivent
    sans trou. Ajouter ou retirer un fichier là change ce que la validation
    historique observe, sans qu'aucun contenu de fichier n'ait bougé.

    Une empreinte de contenu ne peut pas voir ça. C'est la COMPOSITION du
    répertoire qui est la dépendance, et c'est elle qu'on empreinte.
    """
    found = {}
    for resolved in sorted(_TOUCHED if touched is None else touched):
        relative = _under(REPO, resolved)
        if relative is None or _est_du_bruit(relative):
            continue
        path = REPO / relative
        if not path.is_dir():
            continue
        try:
            noms = "\n".join(sorted(os.listdir(path)))
        except OSError:
            continue
        found[relative] = hashlib.sha256(noms.encode("utf-8")).hexdigest()
    return dict(sorted(found.items()))


def observed_manifest(static: dict) -> dict:
    """Le manifeste tel que CETTE session le décrit : les déclarations
    statiques, plus tout ce qu'on a vu."""
    historical = {r: _digest(REPO / r) for r in static["historical"]}
    anchors = {r: _digest(REPO / r) for r in ANCHORS}
    closure = observed_closure()
    deja = set(historical) | set(anchors) | set(closure)
    return {"version": static["version"],
            "whitelist": list(static["whitelist"]),
            "historical": historical,
            "anchors": anchors,
            "closure": closure,
            "files": observed_files(deja=deja),
            "dirs": observed_dirs()}


def pytest_sessionfinish(session, exitstatus):
    """LE MANIFESTE EST OBSERVÉ ET VÉRIFIÉ DANS LE PROCESSUS QUI A TRAVAILLÉ.

    Le vérifier ailleurs reviendrait à croire sur parole que la validation
    historique lit ce qu'elle déclare lire. Ici on regarde ce que le
    processus a réellement chargé et ouvert, et on le confronte — octet
    pour octet — à la carte sur laquelle la décision de périmètre s'appuie.
    """
    if not ARMED or exitstatus != 0:
        return
    if _UNRESOLVED:
        raise pytest.UsageError(
            "des chemins observés n'ont pas pu être résolus : "
            f"{sorted(_UNRESOLVED)[:5]} — une observation qu'on ne sait pas "
            "interpréter n'est pas une observation vide")
    # LA CARTE EST CONSTRUITE AVANT DE LIRE LE MANIFESTE : le lire est
    # lui-même une ouverture, et une carte qui se contient elle-même ne
    # converge jamais.
    stored = json.loads(MANIFEST.read_text(encoding="utf-8"))
    fresh = observed_manifest(stored)
    if WRITING:
        MANIFEST.write_text(json.dumps(fresh, indent=1, ensure_ascii=False)
                            + "\n", encoding="utf-8")
        return
    if fresh != stored:
        ecarts = {clef: sorted(set(fresh.get(clef, {}))
                               ^ set(stored.get(clef, {})))
                  for clef in ("closure", "files", "dirs", "anchors",
                               "historical")}
        raise pytest.UsageError(
            "le manifeste ne décrit pas ce que cette session a observé — "
            f"écarts d'ensemble : {ecarts} (des empreintes peuvent aussi "
            "avoir bougé) ; régénérer avec "
            "`scripts/ci/historical_manifest.py --write` et relire")
    blanche = {normalise(str(REPO / r)) for r in stored["whitelist"]}
    touchee = sorted(blanche.intersection(_TOUCHED))
    if touchee:
        raise pytest.UsageError(
            "la validation historique a TOUCHÉ un fichier de la liste "
            f"blanche : {touchee} — le modifier permettrait d'économiser le "
            "contrôle qui en dépend")


@pytest.fixture(autouse=True)
def _journals_are_scratch(tmp_path, monkeypatch):
    monkeypatch.setenv("OI_METRICS_PATH", str(tmp_path / "metrics.jsonl"))
