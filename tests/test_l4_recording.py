"""ENREGISTRER UNE DÉCISION — et l'écrivain qui s'arrête.

Brief `docs/tranches/2026-09-14-l4a2a-ecrivain-defaillant.md`.

Un seul double, et il est STRICT : un `write_durably` qui LÈVE. Il ne rend
jamais une valeur plausible — c'est la permissivité que ce dépôt a déjà
payée deux fois.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import decision as D
from openinterests.research.machine.l4 import recording as REC
from openinterests.research.machine.l4 import registry as R

SECOND = Path(__file__).resolve().parent / "l4_second_writer.py"

#: LA DÉFINITION DE RÉFÉRENCE, unique — mais aucun test ne la reçoit : les
#: aides en rendent une instance NEUVE. Une constante partagée a déjà
#: laissé un test ne tomber que s'il passait en premier.
REFERENCE = {"event": "approuvée", "intention_id": "canary-1",
             "nonce": "n-0001", "not_before": "2026-09-14T00:00:00Z",
             "not_after": "2026-09-14T23:59:59Z"}


def _decision(**change) -> dict:
    return {**REFERENCE, **change}


def _journal(tmp_path) -> Path:
    chemin = tmp_path / "registres" / "decisions.jsonl"
    assert not R.inside_a_git_tree(chemin.parent)
    return chemin


def _ecrivain(tmp_path) -> REC.Recorder:
    return REC.Recorder(_journal(tmp_path))


def _brise(ecrivain, monkeypatch) -> None:
    """Casse l'écrivain PAR LA SEULE VOIE QU'IL EXPOSE.

    Poser `_brise` à la main prouverait que l'attribut existe, pas que
    l'écriture le règle. La panne est donc réelle : `write_durably` lève.
    """
    monkeypatch.setattr(R, "write_durably",
                        lambda *a, **k: (_ for _ in ()).throw(
                            OSError("disque plein")))
    with pytest.raises(OSError, match="disque plein"):
        ecrivain.decide(_decision())
    monkeypatch.undo()
    assert ecrivain.broken, "l'écrivain se croit sain après une panne"


# ============================================================================
# LE CHEMIN NOMINAL — ET CE QU'IL NE PROUVE PAS
# ============================================================================

def test_a_decision_is_written_and_readable(tmp_path):
    ecrivain = _ecrivain(tmp_path)
    try:
        ligne = ecrivain.decide(_decision())
        assert ligne["intention_id"] == "canary-1"
        etat = R.read(ecrivain.path)
        assert etat["verdict"] == R.INTACT
        assert [l["intention_id"] for l in etat["lines"]] == ["canary-1"]
    finally:
        ecrivain.close()


def test_a_decision_alone_is_not_durable_for_a_reader(tmp_path):
    """LISIBLE N'EST PAS DURABLE, et c'est tout le problème que la ligne
    `publiée` existera pour fermer. Aucune ligne de publication n'est
    écrite ici : ce module n'en écrit pas."""
    ecrivain = _ecrivain(tmp_path)
    try:
        ecrivain.decide(_decision())
        publiees = [l for l in R.read(ecrivain.path)["lines"]
                    if l.get("event") == "publiée"]
        assert publiees == []
        assert not hasattr(ecrivain, "publish")
    finally:
        ecrivain.close()


# ============================================================================
# LES CHAMPS OBLIGATOIRES — UN REFUS NOMMÉ, AVANT TOUTE ÉCRITURE
# ============================================================================

@pytest.mark.parametrize("absent", D.DECISION)
def test_a_decision_missing_a_field_is_refused_before_any_write(tmp_path,
                                                                absent):
    """CHAQUE CHAMP, SÉPARÉMENT, et le journal ne bouge pas d'un octet.

    Sans ce refus, la décision est d'abord ÉCRITE, puis la suite explose
    plus loin — et la ligne reste, orpheline.
    """
    ecrivain = _ecrivain(tmp_path)
    try:
        avant = (ecrivain.path.read_text(encoding="utf-8")
                 if ecrivain.path.exists() else "")
        tronquee = {k: v for k, v in _decision().items() if k != absent}
        with pytest.raises(ExecutionRefusal, match="décision sans"):
            ecrivain.decide(tronquee)
        apres = (ecrivain.path.read_text(encoding="utf-8")
                 if ecrivain.path.exists() else "")
        assert apres == avant, "le journal a bougé malgré le refus"
        assert R.read(ecrivain.path)["lines"] == ()
    finally:
        ecrivain.close()


@pytest.mark.parametrize("absent", D.DECISION)
def test_the_refusal_names_the_missing_field(tmp_path, absent):
    """Un message générique ferait corriger au hasard."""
    ecrivain = _ecrivain(tmp_path)
    try:
        tronquee = {k: v for k, v in _decision().items() if k != absent}
        with pytest.raises(ExecutionRefusal) as leve:
            ecrivain.decide(tronquee)
        assert absent in str(leve.value)
    finally:
        ecrivain.close()


def test_an_extra_field_is_not_a_refusal(tmp_path):
    """« Obligatoire » n'est pas « fermé » : la liste blanche exacte de
    §2quinquies.2 vise la fiche d'intention, et elle seule."""
    ecrivain = _ecrivain(tmp_path)
    try:
        ligne = ecrivain.decide(_decision(telegram_message_id=4242))
        assert ligne["telegram_message_id"] == 4242
    finally:
        ecrivain.close()


# ============================================================================
# L'ÉCRIVAIN BRISÉ — TROIS CONSÉQUENCES, TROIS TESTS
# ============================================================================

def test_a_failed_write_breaks_the_writer_and_propagates(tmp_path,
                                                         monkeypatch):
    """L'ERREUR REMONTE INCHANGÉE — rien ne continue derrière elle — ET
    l'écrivain s'arrête. La traduire ferait perdre ce qui a échoué."""
    ecrivain = _ecrivain(tmp_path)
    try:
        _brise(ecrivain, monkeypatch)
        assert "écriture de la décision" in ecrivain.broken
        assert "disque plein" in ecrivain.broken
    finally:
        ecrivain._writer.close()


def test_a_broken_writer_refuses_every_write(tmp_path, monkeypatch):
    """TEST SÉPARÉ DE LA RUPTURE ELLE-MÊME. Le test précédent passerait
    encore si l'écrivain continuait d'écrire — et c'est précisément ce
    qu'on refuse."""
    ecrivain = _ecrivain(tmp_path)
    try:
        _brise(ecrivain, monkeypatch)
        with pytest.raises(ExecutionRefusal, match="écrivain brisé"):
            ecrivain.decide(_decision(intention_id="canary-2"))
        assert [l["intention_id"] for l in R.read(ecrivain.path)["lines"]] \
            == []
    finally:
        ecrivain._writer.close()


def test_a_broken_writer_keeps_its_lock_even_when_closed(tmp_path,
                                                         monkeypatch):
    """LA CONSÉQUENCE QUI COMPTE, PROUVÉE PAR UN AUTRE PROCESSUS.

    Rendre le verrou laisserait un second écrivain prendre la suite d'un
    fichier dont la durabilité ne répond plus. `close()` est donc sans
    effet sur un écrivain brisé, et un second processus ÉCHOUE à prendre
    le verrou — code 3.
    """
    ecrivain = _ecrivain(tmp_path)
    try:
        _brise(ecrivain, monkeypatch)
        ecrivain.close()                  # … sans effet : il est brisé
        second = subprocess.run(
            [sys.executable, str(SECOND), str(ecrivain.path)],
            capture_output=True, text=True, timeout=30)
        assert second.returncode == 3, second.stderr
    finally:
        ecrivain._writer.close()


def test_a_sound_writer_does_release_its_lock(tmp_path):
    """LE CONTRE-TEST, SANS LEQUEL LE PRÉCÉDENT NE PROUVE RIEN : un
    écrivain qui ne rendrait JAMAIS son verrou passerait aussi."""
    ecrivain = _ecrivain(tmp_path)
    ecrivain.decide(_decision())
    assert ecrivain.broken is None
    ecrivain.close()
    second = subprocess.run(
        [sys.executable, str(SECOND), str(ecrivain.path)],
        capture_output=True, text=True, timeout=30)
    assert second.returncode == 0, second.stderr


# ============================================================================
# CE QUI N'EST NI RECOPIÉ NI EXPOSÉ
# ============================================================================

def test_the_contract_is_imported_never_recopied():
    """UNE SEULE DÉFINITION. Deux exemplaires du contrat divergeraient le
    jour où l'un changerait, et rien ne le dirait."""
    assert REC.DECISION is D.DECISION
    assert REC.manquants is D.manquants


def test_the_writer_has_no_public_direct_write_path(tmp_path):
    """UN APPELANT QUI POURRAIT `append` LUI-MÊME écrirait une décision
    sans passer par la discipline de rupture."""
    ecrivain = _ecrivain(tmp_path)
    try:
        publics = [n for n in dir(ecrivain) if not n.startswith("_")]
        assert "append" not in publics
        assert not [n for n in publics
                    if isinstance(getattr(ecrivain, n, None), R.Writer)]
        assert set(publics) == {"decide", "close", "broken", "path"}
    finally:
        ecrivain.close()


def test_no_clock_is_ever_read():
    """LE TEMPS N'ENTRE PAS DANS L'ENREGISTREMENT. Un module qui lirait
    l'heure ne se testerait qu'en attendant."""
    source = Path(REC.__file__).read_text(encoding="utf-8")
    for horloge in ("datetime", "time.time", "time.monotonic", "now("):
        assert horloge not in source, f"{horloge} : ce module lirait l'heure"
