"""Suite-wide guards.

NO TEST WRITES A PRODUCTION JOURNAL. The panel's token meter appends to
`data/metrics.jsonl`, and a test run put five kilobytes of fabricated
`product: "panel"` rows into it — invisible, because that file is
gitignored and lives only on the VPS in production. Two test modules
import `analysis/panel.py` by two different routes (importlib by path, and
`from analysis import panel`), so they hold two module objects: patching
one leaves the other writing for real. The redirect goes through the
environment instead, which every module object reads.

AND NO TEST REACHES THE NETWORK — voir `_the_network_is_sealed`. Même
raison, un cran plus loin : un garde posé fichier par fichier manque le
fichier jumeau.
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import sys
import urllib.request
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


def _declarations() -> dict:
    """LES DÉCLARATIONS FONT AUTORITÉ, ET ELLES VIVENT DANS LE GÉNÉRATEUR.

    Version, déclarations et modules historiques étaient repris de
    l'ANCIEN manifeste au moment de le régénérer : changer une déclaration
    dans le générateur et lancer `--write` réécrivait l'ancienne. Le
    manifeste était l'autorité de sa propre régénération, et une carte qui
    se recopie elle-même ne se corrige jamais.

    Le générateur est chargé PAR SON CHEMIN, comme les tests le font : il
    n'est pas un module importable, et un `import` dépendrait du répertoire
    de lancement.
    """
    import importlib.util
    chemin = REPO / "scripts" / "ci" / "historical_manifest.py"
    spec = importlib.util.spec_from_file_location("oi_declarations", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return {"version": module.VERSION,
            "always_full": list(module.ALWAYS_FULL),
            "discovery_roots": list(module.DISCOVERY_ROOTS),
            "historical": list(module.HISTORICAL),
            "dir_noise": list(module.DIR_NOISE)}


def _ecarts(fresh: dict, stored: dict) -> dict:
    """CE QUI A CHANGÉ, ENTRÉE PAR ENTRÉE.

    La version précédente ne rendait qu'une différence symétrique des
    NOMS : quand seule une empreinte bougeait — même ensemble de fichiers,
    contenu changé —, le message affichait des listes vides et ne disait
    rien de ce qui avait réellement bougé. C'est le cas le plus fréquent, et
    c'était celui qu'on ne voyait pas.
    """
    detail = {}
    for section in ("historical", "anchors", "closure", "files", "dirs"):
        avant, apres = stored.get(section, {}), fresh.get(section, {})
        ajoutes = sorted(set(apres) - set(avant))
        retires = sorted(set(avant) - set(apres))
        bouges = sorted(r for r in set(avant) & set(apres)
                        if avant[r] != apres[r])
        if ajoutes or retires or bouges:
            detail[section] = {"ajoutés": ajoutes, "retirés": retires,
                               "empreinte changée": bouges}
    # UNE LISTE DE NOMS, pas d'empreintes : ce qui a bougé est ce qui est
    # apparu ou disparu.
    avant = set(stored.get("mechanical_dirs", []))
    apres = set(fresh.get("mechanical_dirs", []))
    if avant != apres:
        detail["mechanical_dirs"] = {"ajoutés": sorted(apres - avant),
                                     "retirés": sorted(avant - apres)}
    return detail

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

#: LES ÉNUMÉRATIONS MÉCANIQUES — celles de l'import Python et de la collecte
#: pytest, attribuées à leur APPELANT (arbitrage A de Vincent, 2026-09-15,
#: plan « Réduire globalement le temps des tests »).
#:
#: Le chargeur d'import liste un répertoire pour y trouver un module qu'on lui
#: a NOMMÉ ; la collecte, pour y trouver les fichiers qu'on lui a DÉSIGNÉS. Un
#: fichier ajouté là n'est lu par la session historique que si un module de la
#: clôture l'importe par son nom — donc en changeant, donc en rendant `full` —
#: et la clôture ne contient aucun import dynamique (un test l'épingle). Ces
#: répertoires sont donc NOMMÉS dans la carte, pas empreints par leur
#: composition : ajouter un module de test ne périme plus la carte. Le
#: décideur juge ces additions lui-même, fail-closed (`test_scope.sh`).
#:
#: TOUT AUTRE APPELANT reste comparé par composition — `glob`, `pathlib`, un
#: test : `docs/machine/e2` en est le cas vivant. Un appelant qu'on ne sait
#: pas lire est un appelant quelconque.
#:
#: Le chargeur figé porte deux noms selon qu'on lit la pile ou la fonction :
#: `importlib._bootstrap_external` et `_frozen_importlib_external` (mesuré
#: sous Python 3.12).
IMPORT_MECANIQUE = ("importlib._bootstrap_external",
                    "_frozen_importlib_external")
_ENUMERE_PAR_LA_MECANIQUE: set = set()


def appelant_mecanique(nom) -> bool:
    """L'import ou la collecte — et rien d'autre, pas même un préfixe voisin."""
    return (isinstance(nom, str)
            and (nom in IMPORT_MECANIQUE
                 or nom == "_pytest" or nom.startswith("_pytest.")))


def normalise(raw) -> "str | None":
    """L'IDENTITÉ D'UN FICHIER, ET UNE SEULE.

    L'événement d'audit rend le chemin TEL QUE L'APPELANT L'A ÉCRIT :
    relatif ici, absolu là, parfois un descripteur. La liste blanche d'alors,
    elle, était comparée en absolu. Une même lecture échappait donc au
    contrôle selon la façon dont elle était écrite — deux identités pour un
    seul fichier, la classe de défaut que ce dépôt paie en boucle.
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


def est_un_descripteur(cible) -> bool:
    """UN DESCRIPTEUR N'EST PAS UN CHEMIN, et ce n'est pas non plus une
    lecture qu'on aurait manquée.

    `open()` accepte un entier : rouvrir un descripteur déjà ouvert. Pour
    l'obtenir, il a bien fallu ouvrir le fichier PAR SON NOM plus tôt dans
    ce processus — et ce nom-là, le hook l'a vu. Ranger l'entier dans les
    irrésolus faisait donc échouer la session sur une lecture déjà
    observée, ce qui est arrivé en intégration continue avec `['11']` là où
    la machine locale ne le produisait pas.

    Les booléens sont des entiers en Python, et `True` n'est pas un
    descripteur plausible : on les laisse aux irrésolus.
    """
    return isinstance(cible, int) and not isinstance(cible, bool)


def source_plutot_que_cache(resolved: str) -> str:
    """UN `.pyc` N'EST PAS LA DÉPENDANCE — SA SOURCE L'EST.

    Quand le cache d'octets est chaud, Python ouvre le `.pyc` et JAMAIS le
    `.py` : la source devient invisible au hook. L'observation dépendait
    donc de l'état du cache — carte locale et carte d'intégration continue
    divergeaient sur un fichier que l'une avait compilé et l'autre non.
    Mesuré : `scripts/e2_diagnostics.py`, absent de la carte écrite ici,
    observé là-bas sur un arbre neuf.

    Traduire le cache vers sa source rend l'observation indépendante des
    conditions du run, ce qu'une carte de dépendances doit être.
    """
    if "__pycache__" not in resolved:
        return resolved
    try:
        import importlib.util
        source = importlib.util.source_from_cache(resolved)
    except (ValueError, NotImplementedError):
        return resolved
    return source if os.path.isfile(source) else resolved


def _watch(event, arguments):                # pragma: no cover - process-wide
    if event not in _WATCHED:
        return
    cible = arguments[0]
    if est_un_descripteur(cible):
        return
    resolved = normalise(cible)
    if resolved is not None:
        resolved = source_plutot_que_cache(resolved)
    if resolved is None:
        _UNRESOLVED.add(repr(cible)[:200])
        return
    if event != "open":
        # L'APPELANT, lu dans la trame qui a appelé l'énumération : celle
        # du hook est la trame 0.
        try:
            appelant = sys._getframe(1).f_globals.get("__name__")
        except (ValueError, AttributeError):
            appelant = None
        if appelant_mecanique(appelant):
            _ENUMERE_PAR_LA_MECANIQUE.add(resolved)
            return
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
    la validation historique ouvre **vingt** autres fichiers du dépôt — les
    rapports de `docs/machine/e2/`, les registres `PREREGISTRATIONS.jsonl`,
    `MACHINE-FACTS.jsonl`, `REGISTRY.jsonl`, les lectures de `docs/v5/`.
    Les modifier ne périmait rien.

    `pyproject.toml` N'EN FAIT PAS PARTIE, et c'est une limite, pas un
    oubli : pytest le lit AVANT que ce fichier soit importé, donc avant que
    le hook existe. Le citer parmi les fichiers observés serait décrire ce
    qu'on aimerait voir.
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


def observed_dirs(touched=None, bruit=()) -> dict:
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
            # LES CACHES NE SONT PAS UNE DÉPENDANCE. Un `__pycache__` créé
            # par un import changerait l'empreinte sans qu'aucune
            # dépendance n'ait bougé : la carte serait périmée selon que la
            # suite a tourné ou non, et le chemin rapide inatteignable.
            noms = "\n".join(sorted(n for n in os.listdir(path)
                                    if n not in set(bruit)))
        except OSError:
            continue
        found[relative] = hashlib.sha256(noms.encode("utf-8")).hexdigest()
    return dict(sorted(found.items()))


def observed_mechanical(enumeres=None, touched=None, bruit=()) -> list:
    """LES RÉPERTOIRES ÉNUMÉRÉS SEULEMENT PAR LA MÉCANIQUE — nommés, sans
    empreinte de composition. Un répertoire aussi énuméré par un autre
    appelant reste dans `dirs`, comparé : dans le doute, on empreint."""
    comparees = set(observed_dirs(touched, bruit))
    found = set()
    for resolved in (_ENUMERE_PAR_LA_MECANIQUE if enumeres is None
                     else enumeres):
        relative = _under(REPO, resolved)
        if relative is None or _est_du_bruit(relative) \
                or relative in comparees:
            continue
        if (REPO / relative).is_dir():
            found.add(relative)
    return sorted(found)


def observed_manifest(static: dict) -> dict:
    """Le manifeste tel que CETTE session le décrit : les déclarations
    statiques, plus tout ce qu'on a vu."""
    historical = {r: _digest(REPO / r) for r in static["historical"]}
    anchors = {r: _digest(REPO / r) for r in ANCHORS}
    closure = observed_closure()
    deja = set(historical) | set(anchors) | set(closure)
    return {"version": static["version"],
            "always_full": list(static["always_full"]),
            "discovery_roots": list(static["discovery_roots"]),
            "historical": historical,
            "anchors": anchors,
            "closure": closure,
            "dir_noise": list(static["dir_noise"]),
            "files": observed_files(deja=deja),
            "dirs": observed_dirs(bruit=static["dir_noise"]),
            "mechanical_dirs": observed_mechanical(
                bruit=static["dir_noise"])}


def pytest_sessionfinish(session, exitstatus):
    """LE MANIFESTE EST OBSERVÉ ET VÉRIFIÉ DANS LE PROCESSUS QUI A TRAVAILLÉ.

    Le vérifier ailleurs reviendrait à croire sur parole que la validation
    historique lit ce qu'elle déclare lire. Ici on regarde ce que le
    processus a réellement chargé et ouvert, et on le confronte — octet
    pour octet — à la carte sur laquelle la décision de périmètre s'appuie.
    """
    # RIEN NE S'ÉCRIT AVANT QUE TOUT SOIT VALIDÉ, et l'ordre EST la
    # propriété. Une version antérieure écrivait le manifeste puis RETOURNAIT
    # avant ses contrôles : régénérer ne pouvait donc jamais révéler une
    # dérive — au moment précis où elle est la plus probable, puisqu'on
    # régénère parce que quelque chose a bougé.
    #
    # LE REFUS « LISTE BLANCHE TOUCHÉE » A DISPARU AVEC LA LISTE (mandat
    # 2026-09-13). Il gardait la disjonction entre ce qui économise et ce
    # que la session lit ; ce qui économise est désormais DÉFINI comme le
    # complément de cette carte, et la disjonction ne peut plus être rompue.
    # Les chemins toujours complets, eux, sont lus — `tests/conftest.py` à
    # chaque session — et ne s'économisent jamais.
    if not ARMED:
        return
    if exitstatus != 0:
        # Session rouge : on ne publie pas une carte tirée d'un run qui a
        # échoué, et on ne touche pas à la précédente.
        return
    if _UNRESOLVED:
        raise pytest.UsageError(
            "des chemins observés n'ont pas pu être résolus : "
            f"{sorted(_UNRESOLVED)[:5]} — une observation qu'on ne sait pas "
            "interpréter n'est pas une observation vide")
    # LES DÉCLARATIONS VIENNENT DU GÉNÉRATEUR, jamais du manifeste qu'on
    # s'apprête à remplacer.
    fresh = observed_manifest(_declarations())
    if WRITING:
        MANIFEST.write_text(json.dumps(fresh, indent=1, ensure_ascii=False)
                            + "\n", encoding="utf-8")
        return
    stored = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if fresh != stored:
        raise pytest.UsageError(
            "le manifeste ne décrit pas ce que cette session a observé — "
            f"écarts : {_ecarts(fresh, stored)} ; régénérer avec "
            "`scripts/ci/historical_manifest.py --write` et relire")



@pytest.fixture(autouse=True)
def _the_network_is_sealed(monkeypatch):
    """AUCUN TEST DE CETTE SUITE NE SORT SUR LE RÉSEAU.

    Le scellement vivait dans `tests/test_intraday_scan.py`, par NOMS
    d'adaptateurs — et il manquait la porte suivante. `archive_instrument`
    importe `binance.fetch_candles` et `hyperliquid.fetch_candles` À
    L'INTÉRIEUR de son corps : aucun des trois noms scellés ne la
    couvrait. Chaque appel téléchargeait 45 jours de bougies 5 m pour les
    deux instruments de `ARCHIVE_ASSETS` — 12 960 lignes écrites par
    test, 47 fois. Et `tests/test_freshness.py`, qui reconstruit le même
    scan sans même les trois noms, payait la même chose.

    Ces tests étaient verts ICI parce que le réseau répond, et verts en
    CI parce que Binance y est géo-bloqué : la même vérité tenue pour
    deux raisons différentes sur deux surfaces. Un sceau par fichier
    reproduit exactement ce défaut — il faut penser à le recopier sur le
    jumeau. Celui-ci est posé une fois, pour toute la population.

    `urllib.request.urlopen` est la SORTIE UNIQUE du dépôt :
    `data/http.py` la résout à l'appel et tout adaptateur passe par lui
    (`hl_transport.py` et `notify/telegram.py` l'appellent directement,
    et de la même façon). La sceller ferme la CLASSE au lieu d'allonger
    une liste de noms : une porte ouverte demain est scellée sans qu'on
    y pense.

    FAIL-CLOSED, SANS ÉCHAPPATOIRE. Aucun `marker` d'exemption : un test
    qui a besoin de données doit injecter un seam, comme
    `archive_fetchers` et `oi_fetcher` existent déjà pour ça. L'erreur
    levée est une `OSError`, la forme exacte qu'un réseau mort produit —
    elle traverse `get_json`/`post_json` en `HttpError`, donc les
    chemins best-effort l'avalent comme ils avalent un blocage réel.
    """
    def _no_network(*_a, **_k):
        raise OSError("network sealed in tests — inject a fetcher seam")

    monkeypatch.setattr(urllib.request, "urlopen", _no_network)


@pytest.fixture(autouse=True)
def _journals_are_scratch(tmp_path, monkeypatch):
    monkeypatch.setenv("OI_METRICS_PATH", str(tmp_path / "metrics.jsonl"))
