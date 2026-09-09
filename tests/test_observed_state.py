"""L'EMPREINTE DE L'ENSEMBLE OBSERVÉ — le garde de la simultanéité.

Les deux suites vont tourner en même temps dans le même job. La carte
`tests/HISTORICAL-MANIFEST.json` décide du périmètre à payer : si un
processus écrit dans ce qu'elle observe pendant que l'autre le lit, la
carte cesse de décrire l'arbre qu'elle prétend décrire, et la décision de
périmètre du run SUIVANT est prise sur une carte fausse — sans que rien ne
le dise. C'est la classe « rien n'était faux, tout était muet ».

Mesuré avant d'écrire une ligne : la suite normale laisse cet ensemble
octet pour octet identique. Ce contrôle existe pour que cette propriété
soit vérifiée à chaque run, pas supposée une fois.

CE QUE CES TESTS EXIGENT
------------------------
**La composition autant que le contenu.** Un fichier neuf déposé dans un
répertoire observé ne change aucune empreinte de contenu et change pourtant
ce que la validation historique voit.

**L'ignorance sort en 2, jamais en empreinte.** Rendre une empreinte sur
une carte qu'on n'a pas su lire ferait passer une ignorance pour une
mesure — et le job comparerait deux ignorances égales en concluant « rien
n'a bougé ».
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "ci" / "observed_state.py"

#: Le chemin de la carte, écrit ici comme il est écrit dans le script.
#: Deux copies qui divergent se voient.
CARTE = "tests/HISTORICAL-MANIFEST.json"


def _arbre(tmp_path, carte=None):
    """Un arbre minimal : un fichier épinglé, un répertoire énuméré."""
    (tmp_path / "tests").mkdir()
    (tmp_path / "observe").mkdir()
    (tmp_path / "observe" / "module.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "observe" / "__pycache__").mkdir()
    (tmp_path / "observe" / "__pycache__" / "bruit.pyc").write_bytes(b"\x00")
    contenu = carte if carte is not None else {
        "version": 2, "whitelist": [], "historical": {}, "anchors": {},
        "closure": {}, "files": {"observe/module.py": "peu importe"},
        "dirs": {"observe": "peu importe"},
        "dir_noise": ["__pycache__", ".pytest_cache", ".git"]}
    (tmp_path / CARTE).write_text(json.dumps(contenu), encoding="utf-8")
    return tmp_path


def _empreinte(arbre):
    return subprocess.run(["python3", str(SCRIPT)], cwd=str(arbre),
                          capture_output=True, text=True)


def test_an_untouched_tree_gives_the_same_fingerprint(tmp_path):
    arbre = _arbre(tmp_path)
    un, deux = _empreinte(arbre), _empreinte(arbre)
    assert un.returncode == 0, un.stderr
    assert un.stdout == deux.stdout != "", un.stdout


def test_bytecode_noise_does_not_move_the_fingerprint(tmp_path):
    """Les deux processus écrivent du bytecode dans les répertoires
    observés. Si ce bruit déplaçait l'empreinte, le garde crierait à chaque
    run — et un garde qui crie toujours est débranché."""
    arbre = _arbre(tmp_path)
    avant = _empreinte(arbre).stdout
    (arbre / "observe" / "__pycache__" / "encore.pyc").write_bytes(b"\x01")
    assert _empreinte(arbre).stdout == avant


def test_a_written_observed_file_changes_the_fingerprint(tmp_path):
    arbre = _arbre(tmp_path)
    avant = _empreinte(arbre).stdout
    (arbre / "observe" / "module.py").write_text("x = 2\n", encoding="utf-8")
    apres = _empreinte(arbre)
    assert apres.returncode == 0, apres.stderr
    assert apres.stdout != avant


def test_a_new_file_in_an_observed_directory_changes_it(tmp_path):
    arbre = _arbre(tmp_path)
    avant = _empreinte(arbre).stdout
    (arbre / "observe" / "neuf.py").write_text("y = 1\n", encoding="utf-8")
    assert _empreinte(arbre).stdout != avant


def test_an_unreadable_manifest_is_an_ignorance_not_a_pass(tmp_path):
    arbre = _arbre(tmp_path)
    (arbre / CARTE).write_text("{ ceci n'est pas du JSON", encoding="utf-8")
    rendu = _empreinte(arbre)
    assert rendu.returncode == 2, (rendu.returncode, rendu.stdout)
    assert rendu.stdout == "", repr(rendu.stdout)
    assert "regarder" in rendu.stderr


def test_a_pinned_file_that_vanished_is_an_ignorance(tmp_path):
    """Un chemin épinglé et absent n'est pas « une empreinte de moins » :
    c'est une carte qui ne décrit plus l'arbre."""
    arbre = _arbre(tmp_path)
    (arbre / "observe" / "module.py").unlink()
    rendu = _empreinte(arbre)
    assert rendu.returncode == 2, (rendu.returncode, rendu.stdout)
    assert rendu.stdout == ""


def test_the_script_takes_no_parameter():
    """Un contrôle redirigeable est un contrôle contournable sans que le
    diff le montre."""
    source = SCRIPT.read_text(encoding="utf-8")
    assert "argparse" not in source
    assert "sys.argv[1" not in source
