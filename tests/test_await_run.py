"""L'ATTENTE D'UN RUN CI — bornée, relue, et qui refuse de conclure à côté.

POURQUOI CE FICHIER EXISTE
---------------------------
Le 2026-09-07, six attentes de suite ont tourné une heure chacune SANS RIEN
DIRE, alors que les runs étaient terminés depuis longtemps. La boucle faisait
`set -- $R` puis testait `$2` — et zsh NE DÉCOUPE PAS en mots une expansion
non quotée, contrairement à bash : `$2` était toujours vide, la condition
toujours fausse, la boucle allait au bout de ses 120 itérations. Le guetteur
avait l'apparence complète d'un guetteur qui tourne.

C'est la classe de défaut de ce dépôt — *un contrôle qui n'a pas tourné n'est
pas un contrôle* — arrivée dans l'outil qui sert à attendre les contrôles.

CE QUE CES TESTS TIENNENT
--------------------------
Les quatre scènes qu'une attente doit distinguer, plus la seule qui compte
après coup : **aucun guetteur ne survit**. Un `gh` FACTICE joue chaque scène,
donc rien n'est appelé pour de vrai — ni GitHub, ni réseau, ni jeton.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
AWAIT = REPO / "scripts/ci/await_run.sh"
VRAI = "a" * 40
AUTRE = "b" * 40


def _faux_gh(directory: Path, *, list_sha=VRAI, view_sha=None,
             conclusion="success", watch_rc=0, watch_sleep=0) -> Path:
    """Un `gh` qui joue une scène, et rien d'autre.

    Il est posé EN TÊTE DE PATH : le script ne peut donc atteindre aucun
    GitHub réel, et l'absence d'appel réseau n'est pas une intention mais
    une conséquence.

    Deux SHA, et c'est nécessaire : `list_sha` est celui sur lequel la
    recherche répond, `view_sha` est celui que la relecture rend. Les
    séparer permet de jouer LE cas qui compte — un run trouvé pour le bon
    SHA, mais qui en porte un autre parce qu'il a été relancé entre-temps.
    """
    view_sha = list_sha if view_sha is None else view_sha
    binaire = directory / "bin"
    binaire.mkdir(parents=True, exist_ok=True)
    script = binaire / "gh"
    script.write_text(
        "#!/usr/bin/env bash\n"
        f'SCENE_LIST="{list_sha}"\n'
        f'SCENE_VIEW="{view_sha}"\n'
        f'SCENE_CONCLUSION="{conclusion}"\n'
        f'SCENE_SLEEP="{watch_sleep}"\n'
        f'SCENE_RC="{watch_rc}"\n'
        'sujet="$1"; action="$2"\n'
        'case "$sujet $action" in\n'
        '  "run list")\n'
        '     if printf "%s\\n" "$@" | grep -q "$SCENE_LIST"; then\n'
        '       echo 4242\n'
        '     fi ;;\n'
        '  "run view")\n'
        '     printf \'{"headSha":"%s","status":"completed","conclusion":"%s"}\\n\''
        ' "$SCENE_VIEW" "$SCENE_CONCLUSION" ;;\n'
        '  "run watch") sleep "$SCENE_SLEEP"; exit "$SCENE_RC" ;;\n'
        '  *) echo "" ;;\n'
        'esac\n', encoding="utf-8")
    script.chmod(0o755)
    return binaire


def _lancer(tmp_path, *, timeout=60, sha=VRAI, **scene):
    binaire = _faux_gh(tmp_path, **scene)
    env = {**os.environ, "PATH": f"{binaire}:{os.environ['PATH']}"}
    return subprocess.run(
        ["bash", str(AWAIT), "--sha", sha, "--timeout-seconds", str(timeout)],
        capture_output=True, text=True, env=env, timeout=180)


#: L'identifiant que le `gh` factice rend à `run list`. Toutes les scènes
#: attendent donc CE run, et aucun autre.
RUN = "4242"


def _guetteurs_restants(run: str = RUN) -> int:
    """Les guetteurs DE CETTE SCÈNE encore vivants.

    LE MOTIF PORTE L'IDENTIFIANT DU RUN, et c'est nécessaire.
    `pgrep -f "gh run watch"` compte toute la machine : un `gh run watch`
    légitime lancé à côté — attendre la CI d'une livraison, ce que le
    contrat prescrit désormais — faisait tomber les cinq scènes d'un coup,
    sans qu'aucune ne concerne ce qu'elle mesure.

    Un guetteur d'un autre run n'est pas le sujet de ce test : ce qu'il
    doit prouver est qu'AUCUN guetteur qu'il a lui-même fait naître ne
    survit à un succès, à un échec ni à une interruption.
    """
    done = subprocess.run(["pgrep", "-f", f"gh run watch {run}"],
                          capture_output=True, text=True)
    return len([l for l in done.stdout.splitlines() if l.strip()])


def test_a_run_that_succeeded_exits_zero(tmp_path):
    """La scène nominale, et elle doit RENDRE quelque chose de lisible :
    le run exact, le SHA exact, la conclusion."""
    done = _lancer(tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "run=4242" in done.stdout
    assert f"sha={VRAI}" in done.stdout
    assert "conclusion=success" in done.stdout
    assert _guetteurs_restants() == 0


def test_a_run_that_failed_exits_non_zero(tmp_path):
    """Un run rouge ne rend pas zéro. Sans ce test, une attente qui rend
    toujours zéro passerait la scène précédente sans rien prouver."""
    done = _lancer(tmp_path, conclusion="failure", watch_rc=1)
    assert done.returncode != 0
    assert _guetteurs_restants() == 0


def test_a_run_carrying_another_sha_is_refused(tmp_path):
    """LE REFUS QUI COMPTE. Le code de `gh run watch` dit ce qui s'est
    passé ; il ne dit pas SUR QUOI. Un run relancé sur un autre commit
    rendrait un vert qui n'atteste pas la livraison qu'on croit juger."""
    done = _lancer(tmp_path, view_sha=AUTRE)
    assert done.returncode == 4, done.stdout + done.stderr
    assert "REFUS" in done.stderr
    assert _guetteurs_restants() == 0


def test_a_run_with_no_run_yet_says_so_rather_than_waiting(tmp_path):
    """« Pas encore créé » est un fait, pas une raison d'attendre en
    silence : c'est ce qui distingue « je n'ai pas trouvé » de « rien ne
    s'est passé »."""
    done = _lancer(tmp_path, sha="c" * 40)
    assert done.returncode == 2
    assert "pas encore créé" in done.stderr
    assert _guetteurs_restants() == 0


def test_a_timeout_really_stops_the_watcher(tmp_path):
    """LA SCÈNE QUI A COÛTÉ UNE HEURE. Le délai maximal doit TUER le
    guetteur, pas seulement rendre la main : un guetteur survivant continue
    de tourner, personne ne le regarde, et il donne l'illusion qu'on
    attend."""
    done = _lancer(tmp_path, timeout=1, watch_sleep=120)
    assert done.returncode == 3, done.stdout + done.stderr
    assert "délai" in done.stderr and "guetteur arrêté" in done.stderr
    assert _guetteurs_restants() == 0


def test_the_script_holds_no_unbounded_loop_and_no_word_splitting():
    """LE DÉFAUT NOMMÉ, INTERDIT DANS LE FICHIER LUI-MÊME.

    `set -- $R` est la forme exacte qui a échoué, et `while true` est la
    boucle qu'aucune attente ne doit contenir. Les interdire par un test
    plutôt que par une intention est ce qui les empêche de revenir.
    """
    # LES COMMENTAIRES SONT EXCLUS, et c'est nécessaire : ce fichier
    # NOMME la forme fautive pour expliquer pourquoi elle est interdite.
    # Un test qui refuserait aussi l'explication forcerait à taire ce
    # qu'on a appris.
    code = "\n".join(l for l in AWAIT.read_text(encoding="utf-8").splitlines()
                      if not l.lstrip().startswith("#"))
    assert "set -- $" not in code
    assert "while true" not in code
    source = AWAIT.read_text(encoding="utf-8")
    assert "gh run watch" in source and "--exit-status" in source
    # La boucle d'attente EST bornée : elle porte une échéance.
    assert "DEADLINE" in source and "kill \"$WATCHER\"" in source
    # Et le nettoyage est armé pour les trois sorties.
    assert "trap cleanup EXIT INT TERM" in source
