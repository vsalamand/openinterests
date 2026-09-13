"""LA PUBLICATION — la seule preuve de durabilité, et l'écrivain brisé.

`MACHINE-V2.md` §2quinquies.5.2 ; brief
`docs/tranches/2026-09-13-l4a1-t1b-ii-publication.md`.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from openinterests.research.machine import execution
from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import publication as P
from openinterests.research.machine.l4 import registry as R
from tests.l4_fs_double import LEVE, PASSE, SUSPEND, FsyncDouble

PROCESSUS = Path(__file__).resolve().parent / "l4_publisher_process.py"
QUAND = "2026-09-13T08:00:00Z"
DECISION = {"event": "approuvée", "intention_id": "canary-1",
            "nonce": "n-0001", "not_before": "2026-09-13T00:00:00Z",
            "not_after": "2026-09-13T23:59:59Z"}


def _journal(tmp_path) -> Path:
    chemin = tmp_path / "registres" / "decisions.jsonl"
    assert not R.inside_a_git_tree(chemin.parent)
    return chemin


def _publieur(tmp_path, quand=QUAND):
    return P.Publisher(_journal(tmp_path), now=lambda: quand)


def _decide(publieur, **change):
    decision = {**DECISION, **change}
    ligne = publieur.decide(decision)
    return {**decision, "sha": ligne["sha"]}


def _publiees(chemin) -> list:
    return [l for l in R.read(chemin)["lines"] if l.get("event") == "publiée"]


# ============================================================================
# LE CHEMIN NOMINAL
# ============================================================================

def test_a_published_decision_carries_the_decision_nonce(tmp_path):
    """LE NONCE EST CELUI DE LA DÉCISION. En régénérer un ferait deux
    identités d'un même acte, et aucun lecteur ne saurait les rapprocher."""
    publieur = _publieur(tmp_path)
    try:
        decision = _decide(publieur)
        rendu = publieur.publish(decision)
        assert rendu["resultat"] == P.PUBLIEE
        assert rendu["line"]["nonce"] == DECISION["nonce"]
        assert rendu["line"]["decision_sha256"] == decision["sha"]
        #: DEUX SURFACES, DEUX PREUVES. La valeur rendue et la ligne
        #: ÉCRITE sont deux faits : n'en vérifier qu'un laisserait une
        #: ligne divergente passer pour conforme.
        assert R.read(publieur.path)["verdict"] == R.INTACT
        ecrite = _publiees(publieur.path)[-1]
        assert ecrite["intention_id"] == decision["intention_id"]
        assert ecrite["nonce"] == DECISION["nonce"]
        assert ecrite["decision_sha256"] == decision["sha"]
    finally:
        publieur.close()


def test_a_decision_alone_is_not_durable_for_a_reader(tmp_path):
    """La décision est VISIBLE sans être publiée : c'est tout le problème
    que la ligne `publiée` existe pour fermer."""
    publieur = _publieur(tmp_path)
    try:
        _decide(publieur)
        assert R.read(publieur.path)["verdict"] == R.INTACT
        assert _publiees(publieur.path) == []
    finally:
        publieur.close()


# ============================================================================
# LES SYNCHRONISATIONS PRÉALABLES — CELLES QUI PORTENT LA GARANTIE
# ============================================================================

@pytest.mark.parametrize("comportement", [LEVE, SUSPEND])
def test_a_failing_preliminary_fsync_publishes_nothing(tmp_path, monkeypatch,
                                                       comportement):
    """LEVANT ET SUSPENDU SONT DEUX BRANCHES.

    Le premier rend la main, le second non : un code qui ne tiendrait que
    le premier laisserait le second écrire. Dans les deux cas, `approuvée`
    est visible et **aucune `publiée`** ne l'est.
    """
    publieur = _publieur(tmp_path)
    decision = _decide(publieur)
    monkeypatch.setattr(execution.os, "fsync", FsyncDouble(comportement))
    rendu = publieur.publish(decision)
    monkeypatch.undo()
    assert rendu["resultat"] == P.ABSENTE
    assert "aucune `publiée`" in rendu["why"]
    assert _publiees(publieur.path) == []
    assert publieur.broken


def test_a_failing_directory_sync_publishes_nothing(tmp_path, monkeypatch):
    """LA GARANTIE PORTE SUR *(a)* ET *(b)*. `fsync` sur un descripteur de
    fichier ne dit rien de l'entrée qui référence un fichier neuf."""
    publieur = _publieur(tmp_path)
    decision = _decide(publieur)

    def casse(_directory):
        raise OSError("le répertoire ne se synchronise pas")

    monkeypatch.setattr(P, "sync_directory", casse)
    rendu = publieur.publish(decision)
    monkeypatch.undo()
    assert rendu["resultat"] == P.ABSENTE
    assert _publiees(publieur.path) == []


# ============================================================================
# LA LEVÉE DE (c) — ON RELIT, ON NE DÉDUIT PAS
# ============================================================================

def test_after_a_raise_the_state_is_read_not_inferred(tmp_path, monkeypatch):
    """LA LIGNE VAUT, ET C'EST LA RELECTURE QUI LE DIT.

    L'exception dit qu'un appel a échoué, pas ce que le fichier contient.
    Ici la ligne est écrite et complète : la publication est `publiée`,
    malgré la levée. Tombe si l'on conclut depuis l'exception.
    """
    publieur = _publieur(tmp_path)
    decision = _decide(publieur)
    vrai, compte = execution.os.fsync, {"n": 0}

    def leve_apres_ecriture(fd):
        compte["n"] += 1
        if compte["n"] == 3:            # celui de la ligne `publiée`
            vrai(fd)                    # … elle est bel et bien écrite
            raise OSError("fsync a levé après coup")
        return vrai(fd)

    monkeypatch.setattr(execution.os, "fsync", leve_apres_ecriture)
    rendu = publieur.publish(decision)
    monkeypatch.undo()
    assert rendu["resultat"] == P.PUBLIEE
    assert "ligne complète malgré" in rendu["why"]
    assert len(_publiees(publieur.path)) == 1
    assert publieur.broken


def test_a_raise_with_no_line_written_is_absent(tmp_path, monkeypatch):
    """Deuxième état : rien n'a été écrit. On le CONSTATE."""
    publieur = _publieur(tmp_path)
    decision = _decide(publieur)

    def casse(*_a, **_k):
        raise OSError("disque plein")

    monkeypatch.setattr(R, "write_durably", casse)
    rendu = publieur.publish(decision)
    monkeypatch.undo()
    assert rendu["resultat"] == P.ABSENTE
    assert _publiees(publieur.path) == []


def test_a_raise_on_a_torn_journal_is_undetermined_and_not_repaired(
        tmp_path, monkeypatch):
    """Troisième état : le journal ne se lit plus. INDÉTERMINÉ, et
    **aucune réparation** — le fichier n'est pas raccourci d'un octet."""
    publieur = _publieur(tmp_path)
    decision = _decide(publieur)

    FRAGMENT = '{"event": "publ'
    dechire = {}

    def casse_et_dechire(*_a, **_k):
        #: LES OCTETS ATTENDUS SONT MÉMORISÉS AVANT LA LEVÉE. Les relire
        #: après `publish` les comparerait à eux-mêmes : l'assertion serait
        #: vraie quoi qu'il arrive, et une réparation silencieuse passerait.
        dechire["octets"] = (publieur.path.read_text(encoding="utf-8")
                             + FRAGMENT)
        publieur.path.write_text(dechire["octets"], encoding="utf-8")
        raise OSError("coupure")

    monkeypatch.setattr(R, "write_durably", casse_et_dechire)
    rendu = publieur.publish(decision)
    monkeypatch.undo()
    assert rendu["resultat"] == P.INDETERMINEE
    assert "publication non établie" in rendu["why"]
    apres = publieur.path.read_text(encoding="utf-8")
    assert apres == dechire["octets"], "le journal a été réparé ou tronqué"
    assert apres.endswith(FRAGMENT), "le fragment déchiré a disparu"


# ============================================================================
# L'ÉCRIVAIN BRISÉ — DEUX CONSÉQUENCES, DEUX TESTS
# ============================================================================

def test_a_broken_writer_refuses_every_write_including_decisions(tmp_path,
                                                                 monkeypatch):
    """TEST SÉPARÉ DE LA PUBLICATION QUI VAUT.

    Le test précédent passerait encore si l'écrivain continuait — et c'est
    précisément ce qu'on refuse. Après rupture, TOUTES les écritures sont
    refusées, la décision comprise.
    """
    publieur = _publieur(tmp_path)
    decision = _decide(publieur)
    monkeypatch.setattr(execution.os, "fsync", FsyncDouble(LEVE))
    publieur.publish(decision)
    monkeypatch.undo()
    assert publieur.broken
    with pytest.raises(ExecutionRefusal, match="écrivain brisé"):
        publieur.publish(decision)
    with pytest.raises(ExecutionRefusal, match="écrivain brisé"):
        publieur.decide({**DECISION, "intention_id": "canary-2"})


def test_a_broken_writer_keeps_its_lock_even_when_closed(tmp_path,
                                                         monkeypatch):
    """Le rendre laisserait un autre écrivain prendre la suite d'un
    fichier dont la durabilité ne répond plus."""
    publieur = _publieur(tmp_path)
    decision = _decide(publieur)
    monkeypatch.setattr(execution.os, "fsync", FsyncDouble(LEVE))
    publieur.publish(decision)
    monkeypatch.undo()
    publieur.close()                      # … sans effet : il est brisé
    second = subprocess.run(
        [sys.executable, str(Path(__file__).resolve().parent
                             / "l4_second_writer.py"), str(publieur.path)],
        capture_output=True, text=True, timeout=30)
    assert second.returncode == 3, second.stderr


# ============================================================================
# LE `fsync` SUSPENDU, À DEUX PROCESSUS
# ============================================================================

def test_a_suspended_fsync_leaves_the_line_visible_to_another_process(
        tmp_path):
    """CE QU'UN DOUBLE DANS UN SEUL PROCESSUS NE MONTRE PAS.

    `write_durably` vide le tampon de Python AVANT de `fsync`er : pendant
    la suspension, la ligne est **visible** à un autre processus sans être
    durable. C'est le fait que la ligne `publiée` existe pour trancher.
    """
    chemin = _journal(tmp_path)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    publieur = subprocess.Popen(
        [sys.executable, str(PROCESSUS), str(chemin), "canary-1", "n-0001"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        assert publieur.stdout.readline().strip() == "pret"
        # … et pendant qu'il est suspendu, un AUTRE processus voit la ligne
        assert len(_publiees(chemin)) == 1
        reste, erreur = publieur.communicate(timeout=30)
        assert publieur.returncode == 0, erreur
        assert json.loads(reste.strip())["resultat"] == P.PUBLIEE
    finally:
        publieur.kill()


# ============================================================================
# LA FENÊTRE ET LA REPRISE
# ============================================================================

def test_outside_its_window_nothing_is_written(tmp_path):
    """LE TEMPS EST INJECTÉ, et hors fenêtre aucune ligne n'est écrite —
    le journal ne bouge pas d'un octet."""
    publieur = _publieur(tmp_path, quand="2026-09-14T00:00:01Z")
    try:
        decision = _decide(publieur)
        avant = publieur.path.read_text(encoding="utf-8")
        with pytest.raises(ExecutionRefusal, match="hors de sa fenêtre"):
            publieur.publish(decision)
        assert publieur.path.read_text(encoding="utf-8") == avant
        assert _publiees(publieur.path) == []
    finally:
        publieur.close()


def test_the_l1_primitives_are_imported_never_recopied():
    """Deux primitives, un seul endroit chacune. `sync_directory` porte une
    raison que personne ne doit réécrire."""
    assert P.sync_directory is execution.sync_directory
    assert R.write_durably is execution.write_durably


# ============================================================================
# LES CHAMPS OBLIGATOIRES — UN REFUS NOMMÉ, AVANT TOUTE ÉCRITURE
# ============================================================================

@pytest.mark.parametrize("absent", P.DECISION)
def test_a_decision_missing_a_field_is_refused_before_any_write(tmp_path,
                                                                absent):
    """CHAQUE CHAMP, SÉPARÉMENT.

    Sans ce refus, la décision est d'abord ÉCRITE au journal, puis la
    publication explose sur un `KeyError` nu — et la ligne reste, orpheline.
    Le refus est nommé, et il tombe AVANT la première écriture : le journal
    ne bouge pas d'un octet.
    """
    publieur = _publieur(tmp_path)
    try:
        avant = (publieur.path.read_text(encoding="utf-8")
                 if publieur.path.exists() else "")
        tronquee = {k: v for k, v in DECISION.items() if k != absent}
        with pytest.raises(ExecutionRefusal, match="décision sans"):
            publieur.decide(tronquee)
        apres = (publieur.path.read_text(encoding="utf-8")
                 if publieur.path.exists() else "")
        assert apres == avant, "le journal a bougé malgré le refus"
        assert R.read(publieur.path)["lines"] == ()
    finally:
        publieur.close()


@pytest.mark.parametrize("absent", P.DECISION)
def test_the_refusal_names_the_missing_field(tmp_path, absent):
    """Le refus NOMME le champ : un message générique ferait deviner
    lequel, et l'opérateur corrigerait au hasard."""
    publieur = _publieur(tmp_path)
    try:
        tronquee = {k: v for k, v in DECISION.items() if k != absent}
        with pytest.raises(ExecutionRefusal) as leve:
            publieur.decide(tronquee)
        assert absent in str(leve.value)
    finally:
        publieur.close()


# ============================================================================
# LE DESCRIPTEUR DU PUBLIEUR
# ============================================================================

def test_the_publisher_syncs_through_its_own_descriptor(tmp_path):
    """*(a)* PAR SON PROPRE DESCRIPTEUR, jamais celui de l'écrivain.

    Emprunter un attribut privé d'un autre objet ferait disparaître la
    synchronisation en silence le jour où il changerait de nom.
    """
    source = Path(P.__file__).read_text(encoding="utf-8")
    assert "self._writer._fd" not in source
    publieur = _publieur(tmp_path)
    try:
        _decide(publieur)
        publieur._fsync_du_fichier()          # il s'ouvre et se referme
    finally:
        publieur.close()


def test_closing_that_descriptor_does_not_release_the_lock(tmp_path):
    """`flock` est attaché à une OUVERTURE, pas à un fichier : refermer le
    descripteur du publieur ne rend pas le verrou de l'écrivain."""
    publieur = _publieur(tmp_path)
    try:
        _decide(publieur)
        for _ in range(3):
            publieur._fsync_du_fichier()      # ouvre puis referme, trois fois
        second = subprocess.run(
            [sys.executable, str(Path(__file__).resolve().parent
                                 / "l4_second_writer.py"), str(publieur.path)],
            capture_output=True, text=True, timeout=30)
        assert second.returncode == 3, second.stderr
    finally:
        publieur.close()


# ============================================================================
# LE CONTRAT CONSOLIDÉ — ce que `publish` exige, et ce qui brise l'écrivain
# ============================================================================

@pytest.mark.parametrize("absent", P.PUBLIABLE)
def test_publishing_without_a_mandatory_field_is_refused_before_any_sync(
        tmp_path, absent, monkeypatch):
    """LE DÉFAUT QUE LE GARDE DE `decide` NE COUVRAIT PAS.

    `sha` naît de l'écriture de la décision, donc APRÈS `decide` : il
    n'était nulle part exigé, et `publish` mourait sur un `KeyError` nu —
    exactement ce que ce garde existe pour éviter, un champ plus loin.

    Le refus tombe AVANT *(a)* : aucune synchronisation n'est tentée, et
    l'écrivain n'est pas brisé, parce que rien n'a échoué.
    """
    publieur = _publieur(tmp_path)
    try:
        decision = _decide(publieur)
        tronquee = {k: v for k, v in decision.items() if k != absent}
        appels = FsyncDouble(PASSE)
        monkeypatch.setattr(execution.os, "fsync", appels)
        avant = publieur.path.read_text(encoding="utf-8")
        with pytest.raises(ExecutionRefusal) as leve:
            publieur.publish(tronquee)
        monkeypatch.undo()
        assert absent in str(leve.value)
        assert appels.appels == 0, "une synchronisation a été tentée"
        assert publieur.path.read_text(encoding="utf-8") == avant
        assert _publiees(publieur.path) == []
        assert publieur.broken is None, "rien n'a échoué : rien n'est brisé"
    finally:
        publieur.close()


class _DecisionPiegee(dict):
    """Une décision qui lève au moment où la ligne se construit.

    Elle passe tous les contrôles — les champs sont là — puis casse APRÈS
    *(a)* et *(b)*. C'est le seul moyen d'exercer la construction elle-même.
    """

    def __init__(self, source, sur):
        super().__init__(source)
        self._sur = sur

    def __getitem__(self, cle):
        if cle == self._sur:
            raise RuntimeError(f"lecture de {cle!r} impossible")
        return super().__getitem__(cle)


def test_a_raise_while_building_the_line_goes_through_the_same_contract(
        tmp_path):
    """HORS DE LA CAPTURE, L'ÉCRIVAIN SE CROYAIT SAIN.

    La construction de la ligne était entre les deux `try` : une levée n'y
    passait pas par la relecture, `_brise` n'était jamais posé, et une
    publication venait pourtant d'échouer. Elle est maintenant DANS la
    capture, et suit le même contrat que l'écriture.
    """
    publieur = _publieur(tmp_path)
    try:
        decision = _decide(publieur)
        piegee = _DecisionPiegee(decision, "nonce")
        rendu = publieur.publish(piegee)
        assert rendu["resultat"] == P.ABSENTE
        assert publieur.broken, "l'écrivain se croit sain"
        assert "publication levée" in publieur.broken
        assert _publiees(publieur.path) == []
    finally:
        publieur._writer.close()


def test_a_failed_decision_write_breaks_the_writer_and_propagates(tmp_path,
                                                                  monkeypatch):
    """MÊME RESSOURCE, MÊME DISCIPLINE.

    `decide` écrit dans le même journal avec la même primitive : une panne
    y laisse le même risque de fin déchirée. L'erreur remonte — rien ne
    continue derrière elle — ET l'écrivain s'arrête.
    """
    publieur = _publieur(tmp_path)
    try:
        monkeypatch.setattr(R, "write_durably",
                            lambda *a, **k: (_ for _ in ()).throw(
                                OSError("disque plein")))
        with pytest.raises(OSError, match="disque plein"):
            publieur.decide(DECISION)
        monkeypatch.undo()
        assert publieur.broken, "l'écrivain se croit sain"
        assert "écriture de la décision" in publieur.broken
        with pytest.raises(ExecutionRefusal, match="écrivain brisé"):
            publieur.decide(DECISION)
    finally:
        publieur._writer.close()


def test_the_two_contracts_are_nested_not_duplicated(tmp_path):
    """UN SEUL CONTRÔLE, DEUX PORTÉES. `PUBLIABLE` contient `DECISION` :
    deux listes indépendantes divergeraient le jour où l'une changerait."""
    assert set(P.DECISION) < set(P.PUBLIABLE)
    assert set(P.PUBLIABLE) - set(P.DECISION) == {"sha"}


def test_a_decision_absent_from_the_journal_is_not_published(tmp_path,
                                                             monkeypatch):
    """PUBLIER CE QUE LE JOURNAL NE PORTE PAS lierait la ligne `publiée` à
    un acte que personne ne peut relire. Le refus précède *(a)* : on ne
    synchronise pas pour une décision qui n'existe pas."""
    publieur = _publieur(tmp_path)
    try:
        decision = _decide(publieur)
        inventee = {**decision, "sha": "f" * 64}
        appels = FsyncDouble(PASSE)
        monkeypatch.setattr(execution.os, "fsync", appels)
        with pytest.raises(ExecutionRefusal, match="absente du journal"):
            publieur.publish(inventee)
        monkeypatch.undo()
        assert appels.appels == 0, "une synchronisation a été tentée"
        assert _publiees(publieur.path) == []
        assert publieur.broken is None
    finally:
        publieur.close()


def test_a_journal_that_is_not_intact_is_not_published_either(tmp_path,
                                                              monkeypatch):
    """Et si le journal ne se lit plus, on ne publie pas non plus : la
    ligne se rattacherait à une chaîne qu'aucun lecteur ne peut suivre."""
    publieur = _publieur(tmp_path)
    try:
        decision = _decide(publieur)
        publieur.path.write_text(
            publieur.path.read_text(encoding="utf-8") + "pas du json\n",
            encoding="utf-8")
        appels = FsyncDouble(PASSE)
        monkeypatch.setattr(execution.os, "fsync", appels)
        with pytest.raises(ExecutionRefusal, match="avant publication"):
            publieur.publish(decision)
        monkeypatch.undo()
        assert appels.appels == 0
    finally:
        publieur._writer.close()


# ============================================================================
# CE QUE L'ÉCRIVAIN N'EXPOSE PAS
# ============================================================================

def test_the_writer_has_no_public_direct_write_path(tmp_path):
    """UN APPELANT QUI POURRAIT `append` LUI-MÊME écrirait une décision
    sans jamais la publier, et un lecteur la prendrait pour durable sur sa
    seule visibilité."""
    publieur = _publieur(tmp_path)
    try:
        publics = [n for n in dir(publieur) if not n.startswith("_")]
        assert "append" not in publics
        assert not [n for n in publics
                    if isinstance(getattr(publieur, n, None), R.Writer)]
        assert set(publics) >= {"decide", "publish", "close",
                                "broken", "path"}
    finally:
        publieur.close()
