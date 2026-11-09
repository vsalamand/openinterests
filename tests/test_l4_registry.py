"""LE JOURNAL SÉCURISÉ — chaîne, verrou, et ce que le lecteur NE dit pas.

`MACHINE-V2.md` §2quinquies.5.1 ; brief
`docs/history/tranches/2026-09-12-l4a1-t1b-i-journal-chaine-verrou.md`.

Le verrou se prouve avec **deux processus réels** (`l4_second_writer.py`).
Un double prouverait notre idée du verrou, pas le verrou.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import registry as R
from tests.l4_verrou import lancer_borne

SECOND = Path(__file__).resolve().parent / "l4_second_writer.py"


def _hors_arbre(tmp_path) -> Path:
    """Un chemin de registre hors de tout arbre git.

    `tmp_path` de pytest est déjà hors du dépôt ; on le vérifie plutôt que
    de le supposer, parce que toute cette suite en dépend.
    """
    chemin = tmp_path / "registres" / "intentions.jsonl"
    assert not R.inside_a_git_tree(chemin.parent)
    return chemin


def _second_process(chemin) -> subprocess.CompletedProcess:
    """Le second écrivain, dans un autre processus — attente BORNÉE par
    `l4_verrou`, qui tue ce qui attend et fait échouer la scène."""
    return lancer_borne([sys.executable, str(SECOND), str(chemin)])


# ============================================================================
# LE VERROU — deux processus réels
# ============================================================================

def test_a_second_writer_does_not_start_even_after_several_appends(tmp_path):
    """APRÈS PLUSIEURS AJOUTS, pas seulement à la construction.

    Un verrou pris puis rendu au premier `append` laisserait le second
    démarrer plus tard : le fichier serait alors écrit par deux chaînes
    entrelacées, qu'aucun lecteur ne peut trancher.
    """
    chemin = _hors_arbre(tmp_path)
    premier = R.Writer(chemin)
    try:
        for n in range(3):
            premier.append({"event": "proposée", "n": n})
        refuse = _second_process(chemin)
        assert refuse.returncode == 3, (refuse.returncode, refuse.stderr)
        assert "seconde instance" in refuse.stderr
    finally:
        premier.close()


def test_the_lock_is_released_only_when_the_writer_closes(tmp_path):
    """Le verrou meurt avec le descripteur, pas avant. Tombe si on le
    referme après la prise — il serait rendu à l'instant même."""
    chemin = _hors_arbre(tmp_path)
    premier = R.Writer(chemin)
    premier.append({"event": "proposée"})
    assert _second_process(chemin).returncode == 3
    premier.close()
    assert _second_process(chemin).returncode == 0


def test_a_second_writer_is_refused_through_an_alias_to_the_same_file(
        tmp_path):
    """DEUX CHEMINS, UN SEUL INODE. Un lien, un détour par `..`, un chemin
    relatif : juger sur le texte du chemin laisserait deux écrivains se
    croire seuls."""
    chemin = _hors_arbre(tmp_path)
    premier = R.Writer(chemin)
    try:
        premier.append({"event": "proposée"})
        alias = chemin.parent / ".." / chemin.parent.name / chemin.name
        assert _second_process(alias).returncode == 3
        lien = tmp_path / "alias.jsonl"
        lien.symlink_to(chemin)
        assert _second_process(lien).returncode == 3
    finally:
        premier.close()


def test_a_concurrent_reader_in_another_process_is_never_blocked(tmp_path):
    """UN AUTRE PROCESSUS, pendant que le verrou est tenu.

    Lire dans le processus qui écrit ne prouverait rien : c'est lui qui a
    le verrou. Le lecteur n'en prend aucun et n'ouvre qu'en lecture — un
    second processus doit donc lire immédiatement, sans attendre.
    """
    chemin = _hors_arbre(tmp_path)
    ecrivain = R.Writer(chemin)
    try:
        ecrivain.append({"event": "proposée"})
        lecture = lancer_borne(
            [sys.executable, "-c",
             "import sys;sys.path.insert(0, sys.argv[1]);"
             "from openinterests.research.machine.l4 import registry;"
             "e = registry.read(sys.argv[2]);"
             "print(e['verdict'], len(e['lines']))",
             str(Path(__file__).resolve().parents[1] / "src"), str(chemin)])
        assert lecture.returncode == 0, lecture.stderr
        assert lecture.stdout.split() == [R.INTACT, "1"]
        # … et l'écrivain tient toujours : la lecture n'a rien pris.
        assert _second_process(chemin).returncode == 3
    finally:
        ecrivain.close()


# ============================================================================
# LA CHAÎNE
# ============================================================================

def test_two_appends_keep_both_lines_and_chain_them(tmp_path):
    """`append=True` AJOUTE. Une écriture qui remplacerait laisserait un
    journal d'une seule ligne, et l'historique serait perdu sans bruit."""
    chemin = _hors_arbre(tmp_path)
    ecrivain = R.Writer(chemin)
    try:
        une = ecrivain.append({"event": "proposée"})
        deux = ecrivain.append({"event": "consommée"})
    finally:
        ecrivain.close()
    etat = R.read(chemin)
    assert etat["verdict"] == R.INTACT
    assert [l["event"] for l in etat["lines"]] == ["proposée", "consommée"]
    assert (une["seq"], deux["seq"]) == (0, 1)
    assert deux["prev_sha256"] == une["sha"]
    assert une["prev_sha256"] == R.GENESIS


def _deux_lignes(tmp_path):
    """Un journal de deux lignes, écrivain refermé."""
    chemin = _hors_arbre(tmp_path)
    ecrivain = R.Writer(chemin)
    try:
        ecrivain.append({"event": "proposée"})
        ecrivain.append({"event": "consommée"})
    finally:
        ecrivain.close()
    return chemin, [json.loads(l) for l in chemin.read_text().splitlines()]


def _reecrit(chemin, lignes) -> str:
    texte = "\n".join(json.dumps(l, sort_keys=True) for l in lignes) + "\n"
    chemin.write_text(texte, encoding="utf-8")
    return texte


def test_a_false_digest_is_undetermined_and_never_repaired(tmp_path):
    """L'empreinte seule : le corps est intact, le `sha` ne correspond pas."""
    chemin, lignes = _deux_lignes(tmp_path)
    lignes[1]["sha"] = "f" * 64
    avant = _reecrit(chemin, lignes)
    etat = R.read(chemin)
    assert etat["verdict"] == R.INDETERMINE
    assert "empreinte fausse" in etat["why"]
    assert chemin.read_text(encoding="utf-8") == avant, "le fichier a bougé"


@pytest.mark.parametrize("casse,valeur", [("prev_sha256", "f" * 64),
                                          ("seq", 7)])
def test_a_link_that_does_not_attach_is_caught_by_the_link_check(
        tmp_path, casse, valeur):
    """LE MAILLON SEUL, SANS REFUS DE SECOURS.

    Abîmer `prev_sha256` ou `seq` invalide aussi l'empreinte : le contrôle
    d'empreinte rattrapait alors la cassure, et retirer le contrôle de
    rattachement ne changeait aucun verdict — une mutation y a survécu.
    On RECALCULE donc `sha` sur la ligne abîmée : chaque ligne est
    cohérente en elle-même, et seul le rattachement peut refuser.
    """
    chemin, lignes = _deux_lignes(tmp_path)
    lignes[1][casse] = valeur
    lignes[1]["sha"] = R._sha(lignes[1])
    avant = _reecrit(chemin, lignes)
    etat = R.read(chemin)
    assert etat["verdict"] == R.INDETERMINE
    assert "ne se rattache pas" in etat["why"], etat["why"]
    assert chemin.read_text(encoding="utf-8") == avant, "le fichier a bougé"


def test_a_tail_without_a_newline_is_torn_even_when_it_is_valid(tmp_path):
    """LA FIN SANS SAUT DE LIGNE, SEULE.

    Une fin coupée au milieu du JSON est aussi vue par le décodeur : le
    garde du saut de ligne pouvait disparaître sans que le verdict change,
    et une mutation y a survécu. Ici la dernière ligne est un JSON VALIDE
    et correctement chaîné — seule l'absence de `\n` la distingue. Sans le
    garde, elle passerait pour une ligne écrite.
    """
    chemin, lignes = _deux_lignes(tmp_path)
    complete = _reecrit(chemin, lignes)
    troisieme = {"event": "issue", "seq": 2,
                 "prev_sha256": lignes[1]["sha"]}
    troisieme["sha"] = R._sha(troisieme)
    abime = complete + json.dumps(troisieme, sort_keys=True)   # sans "\n"
    chemin.write_text(abime, encoding="utf-8")
    etat = R.read(chemin)
    assert etat["verdict"] == R.INDETERMINE
    assert "fin tronquée" in etat["why"], etat["why"]
    assert len(etat["lines"]) == 2, "la ligne sans saut a été retenue"
    assert chemin.read_text(encoding="utf-8") == abime


def test_an_incomplete_json_tail_is_undetermined_by_its_own_reason(tmp_path):
    """ET LE CAS JSON INCOMPLET RESTE, avec SA raison : le décodeur le
    voit, pas le garde du saut de ligne. Deux faits, deux messages."""
    chemin, _lignes = _deux_lignes(tmp_path)
    abime = chemin.read_text(encoding="utf-8") + '{"event": "consom' + "\n"
    chemin.write_text(abime, encoding="utf-8")
    etat = R.read(chemin)
    assert etat["verdict"] == R.INDETERMINE
    assert "illisible" in etat["why"], etat["why"]
    assert chemin.read_text(encoding="utf-8") == abime


def test_an_absent_file_is_not_an_empty_one(tmp_path):
    """« Je n'ai pas pu lire » n'est pas « il n'y a rien »."""
    absent = R.read(tmp_path / "jamais.jsonl")
    vide = tmp_path / "vide.jsonl"
    vide.write_text("", encoding="utf-8")
    assert absent["verdict"] == R.ABSENT
    assert R.read(vide)["verdict"] == R.INTACT
    assert R.read(vide)["lines"] == ()


def test_appending_to_a_journal_that_is_not_intact_is_refused(tmp_path):
    """On n'ajoute pas à une chaîne qu'on ne sait pas lire : la ligne
    suivante prétendrait se rattacher à quelque chose."""
    chemin = _hors_arbre(tmp_path)
    ecrivain = R.Writer(chemin)
    try:
        ecrivain.append({"event": "proposée"})
        chemin.write_text(chemin.read_text() + "pas du json\n",
                          encoding="utf-8")
        with pytest.raises(ExecutionRefusal, match="non intact"):
            ecrivain.append({"event": "consommée"})
    finally:
        ecrivain.close()


def test_a_write_error_propagates_and_advances_nothing(tmp_path,
                                                       monkeypatch):
    """L'ERREUR REMONTE, ET RIEN NE CONTINUE DERRIÈRE. Aucune reprise,
    aucune seconde tentative : un appelant qui veut réessayer le décide
    lui-même, en le sachant."""
    chemin = _hors_arbre(tmp_path)
    ecrivain = R.Writer(chemin)
    try:
        ecrivain.append({"event": "proposée"})

        def casse(*_a, **_k):
            raise OSError("disque plein")

        monkeypatch.setattr(R, "write_durably", casse)
        with pytest.raises(OSError, match="disque plein"):
            ecrivain.append({"event": "consommée"})
        monkeypatch.undo()
        etat = R.read(chemin)
        assert etat["verdict"] == R.INTACT
        assert len(etat["lines"]) == 1, "une ligne a été avancée quand même"
    finally:
        ecrivain.close()


def test_a_closed_writer_refuses_to_append_and_writes_nothing(tmp_path):
    """UN ÉCRIVAIN FERMÉ N'ÉCRIT PLUS.

    Mesuré avant le garde : le premier écrivain, refermé, ajoutait encore
    pendant qu'un second tenait le verrou — trois lignes au fichier, deux
    écrivains, une chaîne entrelacée. Le verrou ne protège que ce qui le
    consulte.
    """
    chemin = _hors_arbre(tmp_path)
    premier = R.Writer(chemin)
    premier.append({"event": "proposée"})
    premier.close()
    second = R.Writer(chemin)                 # le verrou était libre
    try:
        second.append({"event": "consommée"})
        avant = chemin.read_text(encoding="utf-8")
        with pytest.raises(ExecutionRefusal, match="écrivain fermé"):
            premier.append({"event": "jamais"})
        assert chemin.read_text(encoding="utf-8") == avant, "il a écrit"
        assert len(R.read(chemin)["lines"]) == 2
    finally:
        second.close()


# ============================================================================
# LES LIENS SYMBOLIQUES, ET L'ARBRE GIT
# ============================================================================

def test_a_symlink_pointing_outside_the_tree_is_accepted(tmp_path):
    """Cas 1 — le lien ne change rien quand sa cible est hors de l'arbre."""
    cible = tmp_path / "reel"
    cible.mkdir()
    lien = tmp_path / "lien"
    lien.symlink_to(cible)
    ecrivain = R.Writer(lien / "intentions.jsonl")
    try:
        assert ecrivain.append({"event": "proposée"})["seq"] == 0
    finally:
        ecrivain.close()


def test_a_symlink_pointing_inside_a_git_tree_is_refused(tmp_path):
    """Cas 2 — CELUI QU'UN CONTRÔLE TEXTUEL MANQUE. Le lien est hors de
    l'arbre, sa cible est dedans : c'est le chemin PHYSIQUE qui décide."""
    faux_depot = tmp_path / "depot"
    (faux_depot / "sous").mkdir(parents=True)
    (faux_depot / ".git").mkdir()
    lien = tmp_path / "lien"
    lien.symlink_to(faux_depot / "sous")
    with pytest.raises(ExecutionRefusal, match="arbre git"):
        R.Writer(lien / "intentions.jsonl")


def test_a_worktree_marker_is_a_file_and_still_counts_as_a_tree(tmp_path):
    """Cas 3 — DANS UN WORKTREE, `.git` EST UN FICHIER. Tester `is_dir()`
    y répondrait « non », et le registre se ferait committer."""
    worktree = tmp_path / "worktree"
    worktree.mkdir()
    (worktree / ".git").write_text("gitdir: /ailleurs/.git/worktrees/w\n",
                                   encoding="utf-8")
    assert R.inside_a_git_tree(worktree)
    with pytest.raises(ExecutionRefusal, match="arbre git"):
        R.Writer(worktree / "intentions.jsonl")


# ============================================================================
# CE QUE LE LECTEUR NE PEUT PAS DIRE
# ============================================================================

def test_the_reader_can_only_speak_of_integrity(tmp_path):
    """LA FRONTIÈRE, TENUE PAR LA FORME DU RÉSULTAT — pas par une lecture
    du texte du module.

    Le lecteur rend trois clés et trois verdicts, tous d'intégrité. Aucun
    ne dit qu'une décision est approuvée, publiée ou consommable : la
    durabilité pour un lecteur est T1b-ii, et rien ici ne peut l'affirmer.
    """
    chemin = _hors_arbre(tmp_path)
    ecrivain = R.Writer(chemin)
    try:
        ecrivain.append({"event": "approuvée", "decision": "oui"})
    finally:
        ecrivain.close()
    etat = R.read(chemin)
    assert set(etat) == {"verdict", "lines", "why"}
    assert etat["verdict"] in R.VERDICTS
    assert set(R.VERDICTS) == {R.INTACT, R.INDETERMINE, R.ABSENT}
    # Le corps d'une ligne est rendu TEL QUEL : le lecteur le transporte,
    # il ne l'interprète pas. Un journal peut contenir le mot « approuvée »
    # sans que le lecteur en conclue quoi que ce soit.
    assert etat["lines"][0]["event"] == "approuvée"
    assert "approuvée" not in R.VERDICTS


def test_the_durable_write_is_the_one_from_l1():
    """UNE SEULE ÉCRITURE DURABLE DANS LE DÉPÔT. Vérifié par l'IDENTITÉ de
    la fonction, pas par une ressemblance de comportement."""
    from openinterests.research.machine import execution
    assert R.write_durably is execution.write_durably
