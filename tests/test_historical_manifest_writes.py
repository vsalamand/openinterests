"""QUAND A-T-ON LE DROIT DE RÉÉCRIRE LA CARTE — et ce qu'un refus laisse.

`tests/test_historical_manifest.py` prouve ce que la carte DIT. Ce fichier
prouve l'autre question, qui est distincte : à quelles conditions le hook a
le droit de la remplacer, et ce qu'il laisse derrière lui quand il refuse.

LA PROPRIÉTÉ COMMUNE À TOUS LES REFUS : le manifeste précédent n'est pas
touché, octet pour octet. Une carte publiée sur un run invalide est pire
qu'une carte absente — elle ENREGISTRE la dérive au lieu de la signaler.

Trois défauts d'ordre ont été payés ici :

  - l'écriture rendait la main AVANT le contrôle de liste blanche, donc
    régénérer ne pouvait jamais révéler qu'une dépendance interdite avait
    été touchée — au moment précis où c'est le plus probable ;
  - les déclarations étaient reprises de l'ANCIEN manifeste : changer la
    liste blanche dans le générateur et régénérer réécrivait l'ancienne.
    Une carte qui se recopie elle-même ne se corrige jamais ;
  - le diagnostic d'écart ne montrait que les NOMS : une empreinte qui
    bouge sur le même ensemble de clés affichait des listes vides.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
MANIFEST = REPO / "tests" / "HISTORICAL-MANIFEST.json"

#: Le hook est chargé PAR SON CHEMIN : `conftest` n'est pas un module
#: importable comme un autre, et un `import` dépendrait du répertoire de
#: lancement.
_spec = importlib.util.spec_from_file_location(
    "oi_conftest_sous_ecriture", REPO / "tests" / "conftest.py")
HOOK = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(HOOK)


def _manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ============================================================================
# LA MATRICE ADVERSE — huit chemins, et ce que chacun laisse derrière lui
# ============================================================================
#
# Elle s'exécute sur le hook lui-même, pas sur huit sessions historiques de
# six minutes : le comportement à prouver est celui de `pytest_sessionfinish`,
# et le faire tourner directement le montre en une seconde plutôt qu'en
# quarante-huit minutes. Le chemin complet reste couvert par la régénération
# réelle, qui tourne à chaque livraison de cette carte.
#
# LA PROPRIÉTÉ COMMUNE À TOUS LES REFUS : le manifeste précédent n'est pas
# touché. Une carte publiée sur un run invalide est pire qu'une carte
# absente — elle enregistre la dérive au lieu de la signaler.

@pytest.fixture
def plateau(tmp_path, monkeypatch):
    """Un manifeste de travail, isolé, dont on surveille les octets.

    L'OBSERVATION EST FIGÉE, et il faut dire pourquoi. Ces tests tournent
    dans la suite NORMALE : `sys.modules` n'y contient aucun module du
    moteur, et rien n'a été ouvert. La vraie observation y rendrait une
    carte vide, et la matrice mesurerait cette absence au lieu de ce qu'elle
    vise — l'ORDRE des contrôles et la sémantique de l'écriture.

    Les observateurs rendent donc exactement ce que le manifeste committé
    porte. Ce qu'ils produisent, eux, est prouvé par leurs propres tests :
    la clôture voit les `__init__.py`, les fichiers portent leur empreinte,
    les répertoires portent leur composition.
    """
    copie = tmp_path / "HISTORICAL-MANIFEST.json"
    copie.write_bytes(MANIFEST.read_bytes())
    fige = json.loads(MANIFEST.read_text(encoding="utf-8"))
    monkeypatch.setattr(HOOK, "MANIFEST", copie)
    monkeypatch.setattr(HOOK, "ARMED", True)
    monkeypatch.setattr(HOOK, "WRITING", False)
    monkeypatch.setattr(HOOK, "_UNRESOLVED", set())
    monkeypatch.setattr(HOOK, "_TOUCHED", set())
    monkeypatch.setattr(HOOK, "observed_closure", lambda *a, **k:
                        dict(fige["closure"]))
    monkeypatch.setattr(HOOK, "observed_files", lambda *a, **k:
                        dict(fige["files"]))
    monkeypatch.setattr(HOOK, "observed_dirs", lambda *a, **k:
                        dict(fige["dirs"]))
    monkeypatch.setattr(HOOK, "observed_mechanical", lambda *a, **k:
                        list(fige["mechanical_dirs"]))
    return copie


def _finish(exitstatus=0):
    HOOK.pytest_sessionfinish(session=None, exitstatus=exitstatus)


def test_matrix_check_with_a_fresh_map_passes(plateau):
    """check + manifeste frais → PASS."""
    avant = _digest(plateau)
    _finish()
    assert _digest(plateau) == avant


@pytest.mark.parametrize("section", ["files", "closure", "dirs"])
def test_matrix_check_with_a_changed_digest_blocks_and_names_it(plateau,
                                                                section):
    """check + empreinte modifiée → BLOCK, et l'entrée est NOMMÉE.

    C'est le cas que l'ancien diagnostic ne montrait pas : même ensemble de
    clés, une empreinte qui bouge, et le message affichait des listes
    vides."""
    stored = json.loads(plateau.read_text(encoding="utf-8"))
    cible = list(stored[section])[0]
    stored[section][cible] = "0" * 64
    plateau.write_text(json.dumps(stored, indent=1, ensure_ascii=False),
                       encoding="utf-8")
    avant = _digest(plateau)
    with pytest.raises(pytest.UsageError) as leve:
        _finish()
    assert cible in str(leve.value), str(leve.value)[:300]
    assert "empreinte changée" in str(leve.value)
    assert _digest(plateau) == avant


def test_matrix_check_with_an_added_or_removed_entry_blocks_and_names_it(
        plateau):
    """check + ajout ou retrait → BLOCK, l'entrée est nommée."""
    stored = json.loads(plateau.read_text(encoding="utf-8"))
    retire = list(stored["files"])[0]
    del stored["files"][retire]
    stored["files"]["docs/UN-FICHIER-QUI-N-EXISTE-PAS.md"] = "0" * 64
    plateau.write_text(json.dumps(stored, indent=1, ensure_ascii=False),
                       encoding="utf-8")
    avant = _digest(plateau)
    with pytest.raises(pytest.UsageError) as leve:
        _finish()
    message = str(leve.value)
    assert retire in message and "ajoutés" in message and "retirés" in message
    assert _digest(plateau) == avant


def test_matrix_write_publishes_the_current_declarations(plateau,
                                                         monkeypatch):
    """write + déclarations modifiées + session valide → écrit les
    déclarations ACTUELLES.

    Reproduction du défaut : le générateur déclarait cinq entrées, `--write`
    en réécrivait quatre — l'ancien manifeste était l'autorité de sa propre
    régénération."""
    monkeypatch.setattr(HOOK, "WRITING", True)
    actuelles = HOOK._declarations()
    toujours = actuelles["always_full"] + ["README.md"]
    racines = actuelles["discovery_roots"] + ["docs"]
    monkeypatch.setattr(
        HOOK, "_declarations",
        lambda: {**actuelles, "always_full": toujours,
                 "discovery_roots": racines})
    _finish()
    ecrite = json.loads(plateau.read_text(encoding="utf-8"))
    assert ecrite["always_full"] == toujours, ecrite["always_full"]
    assert ecrite["discovery_roots"] == racines, ecrite["discovery_roots"]


def test_matrix_write_publishes_even_when_an_always_full_path_was_touched(
        plateau, monkeypatch):
    """write + chemin toujours complet touché → PUBLIÉ.

    Le refus « liste blanche touchée » gardait la disjonction entre ce qui
    ÉCONOMISE et ce que la session lit. Depuis le complément (mandat
    2026-09-13), ce qui économise est défini comme ce que la carte ne tient
    pas : la disjonction vaut par construction. Les chemins toujours
    complets, eux, NE s'économisent jamais — `tests/conftest.py`, qui en
    fait partie, est lu à chaque session. Refuser sur eux rendrait la carte
    impossible à écrire."""
    monkeypatch.setattr(HOOK, "WRITING", True)
    toujours = _manifest()["always_full"]
    assert "tests/conftest.py" in toujours
    monkeypatch.setattr(HOOK, "_TOUCHED",
                        {HOOK.normalise(str(REPO / r)) for r in toujours})
    _finish()
    assert json.loads(plateau.read_text(encoding="utf-8"))["always_full"] \
        == toujours


def test_matrix_write_refuses_on_an_unresolved_path(plateau, monkeypatch):
    """write + chemin irrésolu → BLOCK, aucun octet modifié."""
    monkeypatch.setattr(HOOK, "WRITING", True)
    monkeypatch.setattr(HOOK, "_UNRESOLVED", {"<un objet illisible>"})
    avant = _digest(plateau)
    with pytest.raises(pytest.UsageError):
        _finish()
    assert _digest(plateau) == avant


def test_matrix_write_refuses_when_the_historical_run_is_red(plateau,
                                                             monkeypatch):
    """write + validation historique rouge → aucun octet modifié. On ne
    publie pas une carte tirée d'un run qui a échoué."""
    monkeypatch.setattr(HOOK, "WRITING", True)
    avant = _digest(plateau)
    _finish(exitstatus=1)
    assert _digest(plateau) == avant


def test_matrix_write_bootstraps_only_after_validation(tmp_path, monkeypatch):
    """write + manifeste absent → amorçage, puis publication SEULEMENT
    après validation. Un manifeste absent ne dispense d'aucun contrôle."""
    absent = tmp_path / "HISTORICAL-MANIFEST.json"
    monkeypatch.setattr(HOOK, "MANIFEST", absent)
    monkeypatch.setattr(HOOK, "ARMED", True)
    monkeypatch.setattr(HOOK, "WRITING", True)
    monkeypatch.setattr(HOOK, "_TOUCHED", set())
    monkeypatch.setattr(HOOK, "_UNRESOLVED", {"<un objet illisible>"})
    with pytest.raises(pytest.UsageError):
        _finish()
    assert not absent.exists(), (
        "une carte a été publiée alors que la validation refusait")
    monkeypatch.setattr(HOOK, "_UNRESOLVED", set())
    _finish()
    assert absent.exists()
    assert set(json.loads(absent.read_text(encoding="utf-8"))) == {
        "version", "always_full", "discovery_roots", "historical", "anchors",
        "closure", "dir_noise", "files", "dirs", "mechanical_dirs"}


def test_matrix_check_with_a_changed_mechanical_list_blocks_and_names_it(
        plateau):
    """check + liste mécanique divergente → BLOCK, et la section est NOMMÉE :
    une liste de noms n'a pas d'empreinte, ce qui bouge est ce qui apparaît
    ou disparaît."""
    stored = json.loads(plateau.read_text(encoding="utf-8"))
    stored["mechanical_dirs"] = stored["mechanical_dirs"][1:]
    plateau.write_text(json.dumps(stored, indent=1, ensure_ascii=False),
                       encoding="utf-8")
    with pytest.raises(pytest.UsageError) as refus:
        _finish()
    assert "mechanical_dirs" in str(refus.value)
