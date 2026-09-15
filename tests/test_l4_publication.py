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

class _EcritureQuiLeveApres:
    """Double STRICT : il ÉCRIT, puis il lève.

    C'est l'un des deux cas que l'exception seule ne distingue pas — et
    c'est tout l'objet du constat. Un double qui lèverait sans écrire ne
    prouverait que l'autre moitié.
    """

    def __init__(self, vrai):
        self.vrai = vrai

    def __call__(self, *a, **k):
        self.vrai(*a, **k)
        raise OSError("fsync de la ligne publiée a levé")


def test_a_complete_line_despite_the_raise_is_returned(tmp_path,
                                                       monkeypatch):
    """LA GARANTIE DE B1, DÉSORMAIS ÉTABLIE AU LIEU D'ÊTRE SUPPOSÉE.

    Voir `publiée` implique que *(a)* et *(b)* ont rendu la main. Que
    `publiée` soit elle-même durable est SANS EFFET sur la sûreté : nier
    cette publication détruirait une décision que le disque a reçue.

    B1 levait en disant « on ne sait pas ». Le constat RELIT, trouve la
    ligne, et la rend.
    """
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        monkeypatch.setattr(R, "write_durably",
                            _EcritureQuiLeveApres(R.write_durably))
        ligne = publieur.publish(identite)
        monkeypatch.undo()
        assert ligne["event"] == "publiée"
        assert ligne["nonce"] == REFERENCE["nonce"]
        assert len(_publiees(publieur.path)) == 1
        assert publieur.broken, "l'écrivain doit être brisé malgré le succès"
    finally:
        publieur._writer.close()


def test_the_state_is_read_from_the_journal_not_inferred(tmp_path,
                                                         monkeypatch):
    """LA MÊME EXCEPTION, DEUX ÉTATS DIFFÉRENTS.

    Si l'état était déduit de l'exception, ces deux scènes rendraient la
    même chose — or l'une a écrit et l'autre non. C'est ce qui prouve que
    le constat LIT au lieu de conclure.
    """
    ecrit = _publieur(tmp_path / "a")
    try:
        identite = _enregistrer(ecrit)
        monkeypatch.setattr(R, "write_durably",
                            _EcritureQuiLeveApres(R.write_durably))
        ligne = ecrit.publish(identite)
        monkeypatch.undo()
        assert ligne["event"] == "publiée"
    finally:
        ecrit._writer.close()

    rien = _publieur(tmp_path / "b")
    try:
        identite = _enregistrer(rien)
        monkeypatch.setattr(R, "write_durably",
                            lambda *a, **k: (_ for _ in ()).throw(
                                OSError("fsync de la ligne publiée a levé")))
        with pytest.raises(P.PublicationAbsente):
            rien.publish(identite)
        monkeypatch.undo()
    finally:
        rien._writer.close()


def test_a_raise_with_nothing_written_is_absent(tmp_path, monkeypatch):
    """L'ABSENCE EST ÉTABLIE, PAS SUPPOSÉE — le journal est intact et on
    l'a relu. Ce n'est pas un refus : un refus dirait « rien n'a été
    TENTÉ »."""
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        monkeypatch.setattr(R, "write_durably",
                            lambda *a, **k: (_ for _ in ()).throw(
                                OSError("disque plein")))
        with pytest.raises(P.PublicationAbsente) as leve:
            publieur.publish(identite)
        monkeypatch.undo()
        assert "ÉTABLIE, pas supposée" in str(leve.value)
        assert not isinstance(leve.value, ExecutionRefusal)
        assert _publiees(publieur.path) == []
    finally:
        publieur._writer.close()


def test_a_torn_journal_is_undetermined_and_not_repaired(tmp_path,
                                                         monkeypatch):
    """ON NE SAIT PAS, ET ON LE DIT. Le journal déchiré n'est pas réparé :
    le réparer effacerait la trace, et la publication resterait tout aussi
    indéterminée."""
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)

        def _dechire(*a, **k):
            with publieur.path.open("a", encoding="utf-8") as flux:
                flux.write('{"event": "publi')
            raise OSError("panne pendant l'écriture")

        monkeypatch.setattr(R, "write_durably", _dechire)
        with pytest.raises(P.PublicationIndeterminee) as leve:
            publieur.publish(identite)
        monkeypatch.undo()
        assert "NON ÉTABLIE" in str(leve.value)
        assert R.read(publieur.path)["verdict"] == R.INDETERMINE
    finally:
        publieur._writer.close()


def test_the_torn_bytes_are_left_untouched(tmp_path, monkeypatch):
    """EXACTEMENT TELS QUELS. Les octets sont mémorisés AVANT la levée —
    les relire après le constat les comparerait à eux-mêmes."""
    publieur = _publieur(tmp_path)
    memoire = {}
    try:
        identite = _enregistrer(publieur)

        def _dechire(*a, **k):
            with publieur.path.open("a", encoding="utf-8") as flux:
                flux.write('{"event": "publi')
            memoire["apres_dechirure"] = publieur.path.read_bytes()
            raise OSError("panne pendant l'écriture")

        monkeypatch.setattr(R, "write_durably", _dechire)
        with pytest.raises(P.PublicationIndeterminee):
            publieur.publish(identite)
        monkeypatch.undo()
        assert publieur.path.read_bytes() == memoire["apres_dechirure"], \
            "le constat a modifié le journal déchiré"
    finally:
        publieur._writer.close()


class _DecisionPiegee(dict):
    """Une décision relue dont la lecture du `nonce` LÈVE.

    C'est la seule façon de faire lever la CONSTRUCTION de la ligne, sans
    toucher au produit : hors de la capture, cette levée ne passerait pas
    par le constat et l'écrivain se croirait sain.
    """

    def __getitem__(self, clef):
        if clef == "nonce":
            raise RuntimeError("nonce illisible")
        return super().__getitem__(clef)


def test_a_raise_while_building_the_line_goes_through_the_constat(
        tmp_path, monkeypatch):
    """LA CONSTRUCTION EST DANS LA CAPTURE."""
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        vraie = P.Publisher._enregistree
        monkeypatch.setattr(
            P.Publisher, "_enregistree",
            lambda self, i: _DecisionPiegee(vraie(self, i)))
        with pytest.raises(P.PublicationAbsente):
            publieur.publish(identite)
        monkeypatch.undo()
        assert publieur.broken and "publication levée" in publieur.broken
        assert _publiees(publieur.path) == []
    finally:
        publieur._writer.close()


def test_a_published_line_attesting_another_act_is_not_taken_for_ours(
        tmp_path, monkeypatch):
    """UNE LIGNE `publiée` QUI ATTESTE UN AUTRE ACTE N'EST PAS LA NÔTRE.

    Le journal est un artefact EXTERNE : il peut porter une ligne dont
    l'intention et l'empreinte coïncident, mais dont le nonce désigne un
    autre acte. Rendre celle-là ferait constater « publiée » pour une
    publication qui n'a pas eu lieu — exactement ce que le constat existe
    pour empêcher.

    Trouvé par le contrôle ciblé : sans la comparaison du nonce, la
    mutation survivait parce qu'aucune scène ne posait ce journal-là.
    """
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        enregistree = publieur._enregistree(identite)
        #: LA LIGNE D'UN AUTRE ACTE, écrite par la voie normale pour que le
        #: chaînage reste intact : seul le nonce diffère.
        publieur._writer.append({"event": "publiée",
                                 "intention_id": enregistree["intention_id"],
                                 "nonce": "NONCE-D-UN-AUTRE-ACTE",
                                 "decision_sha256": enregistree["sha"]})
        monkeypatch.setattr(R, "write_durably",
                            lambda *a, **k: (_ for _ in ()).throw(
                                OSError("disque plein")))
        with pytest.raises(P.PublicationAbsente):
            publieur.publish(identite)
        monkeypatch.undo()
        restantes = _publiees(publieur.path)
        assert len(restantes) == 1
        assert restantes[0]["nonce"] == "NONCE-D-UN-AUTRE-ACTE", \
            "la ligne de l'autre acte a été prise pour la nôtre"
    finally:
        publieur._writer.close()


def test_the_constat_never_republishes(tmp_path, monkeypatch):
    """LE CONSTAT DIT L'ÉTAT, IL N'AGIT PAS. Republier écrirait une
    seconde ligne pour un acte qui en a peut-être déjà une."""
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        monkeypatch.setattr(R, "write_durably",
                            _EcritureQuiLeveApres(R.write_durably))
        publieur.publish(identite)
        monkeypatch.undo()
        assert len(_publiees(publieur.path)) == 1, \
            "le constat a écrit une seconde ligne"
    finally:
        publieur._writer.close()


def test_the_nominal_path_never_reaches_the_constat(tmp_path, monkeypatch):
    """LE CONTRÔLE. Sans lui, un constat déclenché à tort passerait toutes
    les scènes ci-dessus.

    Ce n'est PAS « le journal n'est lu qu'une fois » : l'ajout le relit
    légitimement pour chaîner la ligne à la précédente. Ce qui ne doit pas
    arriver, c'est que le CONSTAT s'exécute alors que rien n'a échoué.
    """
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        vues = []
        monkeypatch.setattr(P.Publisher, "_constate",
                            lambda self, e, exc: vues.append(exc))
        ligne = publieur.publish(identite)
        monkeypatch.undo()
        assert vues == [], "le constat s'est exécuté sans panne"
        assert ligne["event"] == "publiée"
        assert publieur.broken is None
    finally:
        publieur.close()


def test_that_writer_is_broken_and_keeps_its_lock(tmp_path, monkeypatch):
    """La discipline de `Recorder` s'applique à la publication : l'écrivain
    se brise, et `close()` reste sans effet."""
    publieur = _publieur(tmp_path)
    try:
        identite = _enregistrer(publieur)
        monkeypatch.setattr(R, "write_durably",
                            lambda *a, **k: (_ for _ in ()).throw(
                                OSError("disque plein")))
        with pytest.raises(P.PublicationAbsente):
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
