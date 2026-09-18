"""`deploy/update.sh` — la mise à jour du VPS n'écrase rien.

Le VPS se mettait à jour par effet de bord des runners du produit v4 :
`git reset --hard origin/main` AVANT le drapeau de décommission, qui
remettait chaque jour les archives suivies `data/hl/*.gz` à leur version
du 31 août (constat du 2026-09-18, décision Vincent : runners retirés).
Le remplaçant avance par fast-forward seulement. Ces tests tombent si le
script se remet à écraser : un fichier suivi modifié localement doit faire
REFUSER, un arbre divergé doit faire REFUSER, et un fichier non suivi doit
sortir intact de chaque scénario, réussi ou refusé.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "deploy" / "update.sh"


def _git(cwd: Path, *args: str) -> str:
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    r = subprocess.run(["git", "-c", "init.defaultBranch=main", *args],
                       cwd=cwd, capture_output=True, text=True, env=env)
    assert r.returncode == 0, f"git {' '.join(args)}: {r.stderr}"
    return r.stdout.strip()


def _commit(work: Path, path: str, text: str, msg: str) -> str:
    (work / path).parent.mkdir(parents=True, exist_ok=True)
    (work / path).write_text(text, encoding="utf-8")
    _git(work, "add", "-A")
    _git(work, "commit", "-q", "-m", msg)
    return _git(work, "rev-parse", "HEAD")


@pytest.fixture
def box(tmp_path: Path):
    """Un origin nu, un clone « VPS » avec données runtime suivies, non
    suivies et ignorées, et un commit de plus sur origin à récupérer."""
    origin = tmp_path / "origin.git"
    _git(tmp_path, "init", "-q", "--bare", str(origin))
    seed = tmp_path / "seed"
    _git(tmp_path, "clone", "-q", str(origin), str(seed))
    _commit(seed, ".gitignore", "data/*.jsonl\n", "ignore")
    _commit(seed, "deploy/thing.py", "v1\n", "code v1")
    base = _commit(seed, "data/hl/archive.gz", "archive du 31 aout\n",
                   "archive suivie")
    _git(seed, "push", "-q", "origin", "main")
    vps = tmp_path / "vps"
    _git(tmp_path, "clone", "-q", str(origin), str(vps))
    (vps / "data" / "journal.jsonl").write_text("ligne 1\n", encoding="utf-8")
    (vps / "data" / "runtime.txt").write_text("non suivi\n", encoding="utf-8")
    new = _commit(seed, "deploy/thing.py", "v2\n", "code v2")
    _git(seed, "push", "-q", "origin", "main")
    return {"vps": vps, "seed": seed, "base": base, "new": new,
            "lock": tmp_path / "tree.lock"}


def _run(box: dict) -> subprocess.CompletedProcess:
    env = dict(os.environ, OI_HOME=str(box["vps"]),
               OI_TREE_LOCK=str(box["lock"]), TREE_LOCK_WAIT_S="5")
    return subprocess.run(["bash", str(SCRIPT), "main"], capture_output=True,
                          text=True, env=env, timeout=60)


def _runtime_intact(vps: Path) -> None:
    assert (vps / "data" / "journal.jsonl").read_text() == "ligne 1\n"
    assert (vps / "data" / "runtime.txt").read_text() == "non suivi\n"


def test_a_fast_forward_updates_the_code_and_leaves_runtime_files_alone(box):
    r = _run(box)
    assert r.returncode == 0, r.stdout + r.stderr
    assert _git(box["vps"], "rev-parse", "HEAD") == box["new"]
    assert (box["vps"] / "deploy" / "thing.py").read_text() == "v2\n"
    assert f"{box['base']} -> {box['new']}" in r.stdout
    _runtime_intact(box["vps"])
    assert (box["vps"] / "data" / "hl" / "archive.gz").read_text() \
        == "archive du 31 aout\n"


def test_a_locally_modified_tracked_file_makes_the_update_refuse(box):
    archive = box["vps"] / "data" / "hl" / "archive.gz"
    archive.write_text("archive du 31 aout\n+ bougies du jour\n",
                       encoding="utf-8")
    r = _run(box)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "refus" in r.stdout and "data/hl/archive.gz" in r.stdout
    assert _git(box["vps"], "rev-parse", "HEAD") == box["base"]
    assert archive.read_text() == "archive du 31 aout\n+ bougies du jour\n"
    _runtime_intact(box["vps"])


def test_a_diverged_tree_makes_the_update_refuse_without_writing(box):
    local = _commit(box["vps"], "deploy/local.py", "x\n", "commit local")
    r = _run(box)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "divergé" in r.stdout
    assert _git(box["vps"], "rev-parse", "HEAD") == local
    assert (box["vps"] / "deploy" / "thing.py").read_text() == "v1\n"
    _runtime_intact(box["vps"])


def test_an_up_to_date_tree_says_so_and_exits_zero(box):
    assert _run(box).returncode == 0
    r = _run(box)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "déjà à jour" in r.stdout
    _runtime_intact(box["vps"])



def test_the_default_tree_lock_is_the_one_run_qa_holds():
    """Le verrou partagé est une constante tenue deux fois (ici et dans
    run-qa.sh) : ce test tombe si l'une des deux bouge sans l'autre."""
    upd = SCRIPT.read_text(encoding="utf-8")
    qa = (REPO / "deploy" / "run-qa.sh").read_text(encoding="utf-8")
    assert '${OI_TREE_LOCK:-/tmp/oi-tree.lock}' in upd
    assert "/tmp/oi-tree.lock" in qa


def test_the_collector_installer_returns_before_installing_anything():
    """Décision Vincent 2026-09-18 : la chaîne de flux est retirée. Les deux
    appelants sourcent hlflow-install.sh ; sa garde de retour doit précéder
    la première commande qui installe (pip, systemctl, crontab). Le reste du
    fichier est conservé et reste épinglé par ses propres tests."""
    inst = (REPO / "deploy" / "hlflow-install.sh").read_text(encoding="utf-8")
    guard = inst.index("return 0 2>/dev/null || exit 0")
    for cmd in ("pip install", "systemctl --user enable", "| crontab -"):
        assert inst.index(cmd) > guard, f"{cmd!r} précède la garde de retour"
    # Exécuté (pas sourcé), le fichier rend 0 sans rien lancer.
    r = subprocess.run(["bash", str(REPO / "deploy" / "hlflow-install.sh")],
                       capture_output=True, text=True, timeout=30,
                       cwd=REPO, env={**os.environ, "HOME": "/nonexistent"})
    assert r.returncode == 0 and r.stdout == "" and r.stderr == ""
