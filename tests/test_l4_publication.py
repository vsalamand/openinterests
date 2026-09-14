"""PUBLIER EXACTEMENT LA DÉCISION ENREGISTRÉE.

Brief `docs/tranches/2026-09-14-l4b1-publier-exactement.md`.

Les deux reproductions du défaut de #467 — nonce substitué, fenêtre
élargie — sont ici des tests de NON-RÉGRESSION : elles jouent l'appel qui
mentait, et exigent que rien de ce que l'appelant raconte n'atteigne le
journal.

Le double de `fsync` est STRICT : il déclare `LÈVE`, `SUSPEND` ou `PASSE`.
Un double qui rendrait un succès muet là où la scène demande qu'il lève
serait la permissivité que ce dépôt a déjà payée deux fois.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from openinterests.research.machine import execution
from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import decision as D
from openinterests.research.machine.l4 import publication as P
from openinterests.research.machine.l4 import recording as REC
from openinterests.research.machine.l4 import registry as R
from tests.l4_fs_double import LEVE, FsyncDouble

SECOND = Path(__file__).resolve().parent / "l4_second_writer.py"
QUAND = "2026-09-14T12:00:00Z"

#: LA DÉFINITION DE RÉFÉRENCE, unique — aucun test ne la reçoit : les aides
#: en rendent une instance NEUVE.
REFERENCE = {"event": "approuvée", "intention_id": "canary-1",
             "nonce": "n-0001", "not_before": "2026-09-14T00:00:00Z",
             "not_after": "2026-09-14T23:59:59Z"}


def _journal(tmp_path) -> Path:
    chemin = tmp_path / "registres" / "decisions.jsonl"
    assert not R.inside_a_git_tree(chemin.parent)
    return chemin


def _publieur(tmp_path, quand=QUAND) -> P.Publisher:
    return P.Publisher(_journal(tmp_path), now=lambda: quand)


def _enregistrer(publieur, **change) -> dict:
    """Écrit une décision et rend SON IDENTITÉ — pas la décision.

    C'est ce que l'appelant de `publish` possède légitimement.
    """
    ligne = publieur.decide({**REFERENCE, **change})
    return {"intention_id": ligne["intention_id"], "sha": ligne["sha"]}


def _publiees(chemin) -> list:
    return [l for l in R.read(chemin)["lines"] if l.get("event") == "publiée"]


# ============================================================================
# LES DEUX REPRODUCTIONS DE #467 — NON-RÉGRESSION
# ============================================================================

def test_the_published_nonce_is_the_recorded_one_not_the_callers(tmp_path):
    """REPRODUCTION 1 — « nonce substitué ».

    Sur `l4a1-t1b-ii-publication`, la ligne `publiée` partait avec le nonce
    de l'appelant : deux identités pour un même acte. L'appel est rejoué
    tel quel ; le journal doit porter le nonce ENREGISTRÉ.
    """
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        publieur.publish({**identite, "nonce": "NONCE-INVENTE"})
        ecrite = _publiees(publieur.path)[-1]
        assert ecrite["nonce"] == REFERENCE["nonce"]
        assert "NONCE-INVENTE" not in publieur.path.read_text(encoding="utf-8")
    finally:
        publieur.close()


def test_the_window_judged_is_the_recorded_one_not_the_callers(tmp_path):
    """REPRODUCTION 2 — « fenêtre élargie ».

    L'appelant repousse `not_after` ; la décision enregistrée, elle, a
    expiré. Publier sur la fenêtre de l'appelant faisait passer un acte
    HORS de la fenêtre enregistrée.
    """
    publieur = _publieur(tmp_path, quand="2026-09-15T00:00:01Z")
    try:
        identite = _enregistrer(publieur)
        with pytest.raises(ExecutionRefusal, match="hors de SA fenêtre"):
            publieur.publish({**identite, "not_after": "2099-01-01T00:00:00Z"})
        assert _publiees(publieur.path) == []
    finally:
        publieur.close()


def test_anything_beyond_the_identity_is_ignored(tmp_path):
    """UNE IMPOSSIBILITÉ, PAS UNE RECOMMANDATION : la valeur de l'appelant
    n'est jamais LUE, donc elle ne peut pas être publiée."""
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        ligne = publieur.publish({**identite, "nonce": "X", "event": "Y",
                                  "not_before": "Z", "decision_sha256": "W"})
        assert ligne["nonce"] == REFERENCE["nonce"]
        assert ligne["decision_sha256"] == identite["sha"]
        for invente in ("X", "Y", "Z", "W"):
            assert f'"{invente}"' not in publieur.path.read_text(
                encoding="utf-8")
    finally:
        publieur.close()


# ============================================================================
# CE QUI EST REFUSÉ AVANT TOUTE SYNCHRONISATION
# ============================================================================

#: CE QUE L'APPELANT DOIT FOURNIR, ÉCRIT EN TOUTES LETTRES.
#:
#: Le dériver de `P.IDENTITE` reviendrait à comparer la constante à
#: elle-même : une mutation qui la rétrécit ferait DISPARAÎTRE le cas
#: correspondant, et le test resterait vert sur une liste amputée. Mesuré
#: au contrôle ciblé : « publish accepte une identité sans `sha` »
#: survivait pour cette raison exacte.
REQUIS_DE_L_APPELANT = ("intention_id", "sha")


def test_the_caller_supplies_exactly_the_identity():
    assert set(P.IDENTITE) == set(REQUIS_DE_L_APPELANT)


@pytest.mark.parametrize("absent", REQUIS_DE_L_APPELANT)
def test_an_incomplete_identity_is_refused(tmp_path, absent):
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        tronquee = {k: v for k, v in identite.items() if k != absent}
        with pytest.raises(ExecutionRefusal, match="identité sans"):
            publieur.publish(tronquee)
        assert _publiees(publieur.path) == []
    finally:
        publieur.close()


@pytest.mark.parametrize("absent", D.DECISION)
def test_a_recorded_decision_missing_a_field_is_refused_before_any_sync(
        tmp_path, monkeypatch, absent):
    """LA LIGNE RELUE DOIT SATISFAIRE LE CONTRAT, et le refus tombe AVANT
    le premier `fsync` — le double lèverait s'il était atteint."""
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        vraie = publieur._enregistree(identite)
        monkeypatch.setattr(
            P.Publisher, "_enregistree",
            lambda self, i: {k: v for k, v in vraie.items() if k != absent})
        double = FsyncDouble(LEVE)
        monkeypatch.setattr(execution.os, "fsync", double)
        with pytest.raises(ExecutionRefusal, match="n'a pas"):
            publieur.publish(identite)
        assert double.appels == 0, "une synchronisation a eu lieu malgré tout"
        monkeypatch.undo()
        assert _publiees(publieur.path) == []
    finally:
        publieur.close()


def test_a_decision_absent_from_the_journal_is_not_published(tmp_path):
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        with pytest.raises(ExecutionRefusal, match="absente du journal"):
            publieur.publish({**identite, "sha": "f" * 64})
        assert _publiees(publieur.path) == []
    finally:
        publieur.close()


def test_a_journal_that_is_not_intact_is_not_published(tmp_path):
    """Publier sur un journal déchiré lierait la ligne `publiée` à un acte
    que personne ne peut relire."""
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        with publieur.path.open("a", encoding="utf-8") as flux:
            flux.write('{"event": "approuv')
        with pytest.raises(ExecutionRefusal, match="avant publication"):
            publieur.publish(identite)
        assert _publiees(publieur.path) == []
    finally:
        publieur._writer.close()


def test_an_identity_pairing_another_intention_with_this_hash_is_refused(
        tmp_path, monkeypatch):
    """LE HASH LIE LES VALEURS DE LA LIGNE, PAS CELLES DE L'APPEL.

    L'appelant fournit `intention_id` ET `sha` SÉPARÉMENT ; rien ne les
    lie sauf la comparaison de `_enregistree`. Sans elle — rejoué le
    2026-09-14 — une décision A enregistrée sous H se publie sur
    `{"intention_id": "B", "sha": H}` : **A part sous l'identité que
    l'appelant a choisie**.

    Le refus tombe AVANT toute synchronisation, et le journal ne bouge pas
    d'un octet.
    """
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        avant = publieur.path.read_bytes()
        double = FsyncDouble(LEVE)
        monkeypatch.setattr(execution.os, "fsync", double)
        with pytest.raises(ExecutionRefusal, match="absente du journal"):
            publieur.publish({"intention_id": "UNE-AUTRE-INTENTION",
                              "sha": identite["sha"]})
        monkeypatch.undo()
        assert double.appels == 0, "une synchronisation a eu lieu malgré tout"
        assert publieur.path.read_bytes() == avant, "le journal a bougé"
        assert _publiees(publieur.path) == []
    finally:
        publieur.close()


def test_a_published_line_is_never_taken_for_a_decision(tmp_path):
    """Une ligne `publiée` atteste un acte, elle n'en est pas un."""
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        publiee = publieur.publish(identite)
        relue = publieur._enregistree(identite)
        assert relue["event"] == "approuvée"
        assert relue["sha"] != publiee["sha"]
    finally:
        publieur.close()


def test_outside_its_window_nothing_is_written(tmp_path):
    publieur = _publieur(tmp_path, quand="2020-01-01T00:00:00Z")
    try:
        identite = _enregistrer(publieur)
        with pytest.raises(ExecutionRefusal, match="hors de SA fenêtre"):
            publieur.publish(identite)
        assert _publiees(publieur.path) == []
    finally:
        publieur.close()


# ============================================================================
# LA PROCÉDURE EN TROIS TEMPS
# ============================================================================

def test_a_conforming_publication_writes_exactly_one_line(tmp_path):
    """LE CONTRÔLE. Sans lui, un refus posé trop large passerait toutes les
    scènes ci-dessus."""
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        ligne = publieur.publish(identite)
        assert ligne["event"] == "publiée"
        assert len(_publiees(publieur.path)) == 1
        assert R.read(publieur.path)["verdict"] == R.INTACT
        assert publieur.broken is None
    finally:
        publieur.close()


def test_a_decision_alone_is_not_durable_for_a_reader(tmp_path):
    """La décision est VISIBLE sans être publiée : c'est tout le problème
    que la ligne `publiée` existe pour fermer."""
    publieur = _publieur(tmp_path)
    try:
        _enregistrer(publieur)
        assert _publiees(publieur.path) == []
    finally:
        publieur.close()


def test_the_preliminary_file_sync_opens_its_own_descriptor(tmp_path,
                                                            monkeypatch):
    """*(a)* SEULEMENT — ET LA PHASE EST DITE.

    La règle du descripteur propre porte sur la SYNCHRONISATION PRÉALABLE.
    *(c)* passe par l'écrivain et `write_durably`, « la seule primitive
    d'écriture durable du module », qui ouvre le sien : lui appliquer cette
    règle l'étendrait à une phase qu'elle ne vise pas.

    Une version précédente promettait « la publication » et ne regardait
    que le PREMIER `fsync` — plus large que ce qu'elle vérifiait. Et elle
    comparait des NUMÉROS de descripteur, qui sont recyclés dès qu'un
    descripteur est fermé : une égalité de numéro ne dit rien.

    Ce qui est vérifié ici est la CONSÉQUENCE, que rien ne contourne :
    *(a)* n'emprunte pas le descripteur de l'écrivain, donc le refermer
    laisse l'écrivain intact — et l'écrivain peut encore écrire. Emprunter
    puis fermer le briserait.
    """
    publieur = _publieur(tmp_path)
    try:
        _enregistrer(publieur)
        vus, vrai = [], execution.os.fsync
        monkeypatch.setattr(execution.os, "fsync",
                            lambda fd: (vus.append(fd), vrai(fd))[1])
        publieur._fsync_du_fichier()
        monkeypatch.undo()

        assert len(vus) == 1, "(a) ne synchronise qu'une chose : le fichier"
        assert vus[0] != publieur._writer._fd, \
            "(a) a emprunté le descripteur de l'écrivain"
        #: LA CONSÉQUENCE, ET C'EST ELLE QUI TIENT : `_fsync_du_fichier`
        #: REFERME ce qu'il a ouvert. Si c'était celui de l'écrivain,
        #: l'écrivain serait mort ici.
        publieur.decide({**REFERENCE, "intention_id": "canary-2"})
        assert publieur.broken is None
    finally:
        publieur.close()


def test_closing_that_descriptor_does_not_release_the_lock(tmp_path):
    """`flock` est attaché à une OUVERTURE, pas à un fichier : fermer le
    descripteur de la publication ne rend rien."""
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        publieur.publish(identite)
        second = subprocess.run(
            [sys.executable, str(SECOND), str(publieur.path)],
            capture_output=True, text=True, timeout=30)
        assert second.returncode == 3, second.stderr
    finally:
        publieur.close()


def test_a_failing_preliminary_sync_publishes_nothing(tmp_path, monkeypatch):
    """ICI, DIRE L'ABSENCE EST SÛR : aucune `publiée` n'a été tentée."""
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        monkeypatch.setattr(execution.os, "fsync", FsyncDouble(LEVE))
        with pytest.raises(ExecutionRefusal,
                           match="aucune `publiée` n'a été tentée"):
            publieur.publish(identite)
        monkeypatch.undo()
        assert _publiees(publieur.path) == []
        assert publieur.broken
    finally:
        publieur._writer.close()


def test_both_preliminary_syncs_happen_before_the_line(tmp_path,
                                                       monkeypatch):
    """LES DEUX, ET DISTINGUÉES — *(a)* le FICHIER, *(b)* le RÉPERTOIRE.

    Aucune scène ne les distinguait : le double qui lève lève sur l'une ou
    sur l'autre, donc retirer l'une laissait le test vert. Mesuré au
    contrôle ciblé — les deux mutations « la synchronisation … disparaît »
    survivaient toutes les deux.

    Ici on compte ce qui est synchronisé : le fichier ET son répertoire,
    tous deux AVANT que la ligne `publiée` n'existe.
    """
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        synchronises, vrai = [], execution.os.fsync

        def _espion(fd):
            import os as _os
            try:
                synchronises.append(_os.fstat(fd).st_ino)
            except OSError:                       # pragma: no cover
                pass
            return vrai(fd)

        monkeypatch.setattr(execution.os, "fsync", _espion)
        avant_la_ligne = len(_publiees(publieur.path))
        publieur.publish(identite)
        monkeypatch.undo()

        assert avant_la_ligne == 0
        inode_fichier = publieur.path.stat().st_ino
        inode_repertoire = publieur.path.parent.stat().st_ino
        assert inode_fichier in synchronises, \
            "(a) : le fichier n'a pas été synchronisé"
        assert inode_repertoire in synchronises, \
            "(b) : le répertoire n'a pas été synchronisé"
        assert synchronises.index(inode_fichier) \
            < synchronises.index(inode_repertoire), \
            "(a) doit précéder (b)"
        assert len(_publiees(publieur.path)) == 1
    finally:
        publieur.close()


# ============================================================================
# UNE PANNE DE (c) NE PROUVE RIEN — ET N'INVALIDE RIEN
# ============================================================================

def test_a_raise_in_the_final_write_claims_neither_absence_nor_invalidity(
        tmp_path, monkeypatch):
    """LA SÛRETÉ QUE CETTE UNITÉ TIENT, et qui n'est pas reportée.

    Voir `publiée` implique que *(a)* et *(b)* ont rendu la main. Que
    `publiée` soit ELLE-MÊME durable est SANS EFFET sur la sûreté :
    resserrer la garantie détruirait une décision que le disque a reçue.

    L'erreur ne doit donc ni dire l'absence, ni dire l'invalidité — et ce
    n'est PAS un refus : un refus dirait « rien n'a été fait ».
    """
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        monkeypatch.setattr(R, "write_durably",
                            lambda *a, **k: (_ for _ in ()).throw(
                                OSError("disque plein")))
        with pytest.raises(P.PublicationIndeterminee) as leve:
            publieur.publish(identite)
        monkeypatch.undo()
        dit = str(leve.value)
        assert "VALABLE" in dit
        assert "Ni l'absence ni l'invalidité ne sont établies" in dit
        assert not isinstance(leve.value, ExecutionRefusal), \
            "un refus dirait « rien n'a été fait » — ce n'est pas le cas"
    finally:
        publieur._writer.close()


def test_that_writer_is_broken_and_keeps_its_lock(tmp_path, monkeypatch):
    """La discipline de `Recorder` s'applique à la publication : l'écrivain
    se brise, et `close()` reste sans effet."""
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        monkeypatch.setattr(R, "write_durably",
                            lambda *a, **k: (_ for _ in ()).throw(
                                OSError("disque plein")))
        with pytest.raises(P.PublicationIndeterminee):
            publieur.publish(identite)
        monkeypatch.undo()
        assert publieur.broken and "publication levée" in publieur.broken
        with pytest.raises(ExecutionRefusal, match="écrivain brisé"):
            publieur.publish(identite)
        publieur.close()                     # … sans effet : il est brisé
        second = subprocess.run(
            [sys.executable, str(SECOND), str(publieur.path)],
            capture_output=True, text=True, timeout=30)
        assert second.returncode == 3, second.stderr
    finally:
        publieur._writer.close()


# ============================================================================
# CE QUI N'EST NI RECOPIÉ NI REDÉFINI
# ============================================================================

def test_the_contract_and_the_break_are_inherited():
    """UNE SEULE DÉFINITION DE CHAQUE. Le contrat vient de `decision.py`,
    la discipline de rupture de `Recorder` — par héritage, pas par copie."""
    assert P.DECISION is D.DECISION
    assert P.manquants is D.manquants
    assert P.dans_la_fenetre is D.dans_la_fenetre
    assert issubclass(P.Publisher, REC.Recorder)
    assert "_refuse_si_brise" not in P.Publisher.__dict__
    assert "close" not in P.Publisher.__dict__
    assert "decide" not in P.Publisher.__dict__


def test_the_l1_primitives_are_imported_never_recopied():
    """`sync_directory` porte une raison que personne ne doit réécrire."""
    assert P.sync_directory is execution.sync_directory
    assert R.write_durably is execution.write_durably
