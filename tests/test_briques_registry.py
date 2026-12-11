"""Protection effective du patrimoine technique (REGLE-CONSERVATION-BRIQUES).

Fails the build when a registered brick is neither on main nor readable at
the legacy tag the registry names, or when the tag itself is missing from
this clone. Since 2026-09-21 (decision Vincent, operating-model reform) the
legacy product lives at that tag, not on main: a brick is conserved when
git can still serve it. Deliberately light: it protects traceability, it
certifies neither functional equivalence nor strategy validity.
"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REG = ROOT / "docs" / "BRIQUES.md"


def _paths():
    out = []
    for row in REG.read_text().splitlines():
        if not row.startswith("|") or row.startswith("|---"):
            continue
        for m in re.findall(r"`([\w./-]+\.(?:py|service|sh))`", row):
            out.append(m)
        for m in re.findall(r"`(src/[\w./-]+/|deploy/[\w./-]+/)`", row):
            out.append(m)
    return sorted(set(out))


def _legacy_tag() -> str:
    """Le tag que le registre nomme comme lieu de conservation du legacy."""
    m = re.search(r"tag `(legacy-v4-\d{4}-\d{2}-\d{2})`", REG.read_text())
    assert m, "docs/BRIQUES.md ne nomme aucun tag `legacy-v4-<date>`"
    return m.group(1)


def _git(*args) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, text=True,
                          cwd=ROOT)


def _served_at_tag(tag: str, path: str) -> bool:
    """git sert-il ce chemin (fichier ou répertoire) à ce tag ?"""
    return _git("cat-file", "-e", f"{tag}:{path.rstrip('/')}").returncode == 0


def test_registry_exists_and_names_bricks():
    assert REG.exists()
    assert len(_paths()) >= 10


def test_the_legacy_tag_is_verified_in_this_clone():
    tag = _legacy_tag()
    r = _git("rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}")
    assert r.returncode == 0, (
        f"le tag {tag} nommé par docs/BRIQUES.md n'existe pas dans ce clone — "
        "`git fetch --tags origin` ; un legacy que git ne sert plus n'est "
        "pas conservé")


def test_every_registered_brick_is_on_main_or_served_at_the_tag():
    tag = _legacy_tag()
    #: OR AT A CLEANUP TAG THE REGISTRY NAMES (2026-12-11: a brick born after the legacy tag, retired since, is served
    #: by its cleanup tag alone)
    cleanups = sorted(set(re.findall(r"tag `(code-before-cleanup-\d{4}-\d{2}-\d{2})`", REG.read_text())))
    missing = [p for p in _paths()
               if not (ROOT / p).exists() and not any(_served_at_tag(t, p) for t in (tag, *cleanups))]
    assert not missing, (
        f"briques enregistrees ABSENTES de main ET du tag {tag}: {missing} — "
        "une suppression exige que git serve encore le chemin au tag nommé "
        "par le registre, jamais un delete silencieux")


def test_the_archive_collector_stays_on_main():
    # La seule collecte encore active (l'archive HL) reste sur main, et un
    # collecteur ne se met jamais sous une garde de décommission produit.
    f = ROOT / "scripts" / "archive_hl.py"
    assert f.exists()
    assert ".decommissioned" not in f.read_text()


def test_a_row_retired_to_a_cleanup_tag_is_served_at_that_tag():
    # Une brique retirée vers un tag de nettoyage (2026-11-09) se lit à CE tag,
    # pas seulement à celui du legacy v4 : sa dernière version, pas une plus
    # ancienne. Le tag manquant est un échec, jamais un saut.
    rows = [row for row in REG.read_text().splitlines()
            if row.startswith("|") and "code-before-cleanup-" in row]
    assert rows, "docs/BRIQUES.md ne nomme aucune brique retirée vers un tag de nettoyage"
    missing = []
    for row in rows:
        tag = re.search(r"tag `(code-before-cleanup-\d{4}-\d{2}-\d{2})`", row).group(1)
        r = _git("rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}")
        assert r.returncode == 0, f"le tag {tag} nommé par docs/BRIQUES.md manque — `git fetch --tags origin`"
        paths = [p for p in re.findall(r"`([\w./-]+\.(?:py|service|sh))`", row)
                 if not (ROOT / p).exists()]
        # Une ligne peut mêler deux époques (un chemin v4 au tag legacy) ;
        # ce que le tag de nettoyage retire, il doit le servir.
        served = [p for p in paths if _served_at_tag(tag, p)]
        if paths and not served:
            missing.append((tag, paths))
    assert not missing, f"briques retirées que leur tag ne sert pas : {missing}"
