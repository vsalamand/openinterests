"""LE SERVICE D'APPROBATION — reprise, appuis lus, décisions durables, arrêt.

L'attelage est le vrai parcours : un émetteur propose sur une doublure
stricte, puis le SERVICE lit des appuis scriptés sur ce message-là, et
la décision qu'il écrit est jugée par `consumable.juger` — le lecteur du
runner canary — sur les registres réels d'un répertoire temporaire.
Aucun réseau, aucun jeton réel.
"""
from __future__ import annotations

import logging
import threading

import pytest

from openinterests.notify.telegram import TelegramError
from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import approval_click as AC
from openinterests.research.machine.l4 import consumable
from openinterests.research.machine.l4 import registry as R
from openinterests.research.machine.l4 import service as S
from openinterests.research.machine.l4.emission import Emetteur
from openinterests.research.machine.l4.proposal import Proposer
from tests.l4_telegram_double import PanneTelegram, TelegramDouble
from tests.test_l4_emission import (CHAT, FRONTIERE, JETON, NB, STRATEGIE,
                                    _fiche)

VINCENT, INCONNU = 1001, 9009
ENV = {S.JETON: JETON, S.CHAT: str(CHAT), S.APPROBATEUR: str(VINCENT)}


class DoubleAvecLecture(TelegramDouble):
    """La doublure stricte, plus la lecture des appuis : des LOTS scriptés,
    rendus dans l'ordre ; un lot qui est une exception est une panne de
    lecture ; les lots épuisés appellent `fin` — la scène décide alors de
    l'arrêt. Aucun autre verbe n'est admis."""

    def __init__(self, *, lots=(), fin=None, **kw):
        super().__init__(**kw)
        self.lots, self.fin, self.offsets = list(lots), fin, []

    def lire_appuis(self, jeton, *, offset=None, attente_s=25):
        self._verifie("lire_appuis", jeton)
        self.offsets.append(offset)
        if not self.lots:
            if self.fin is not None:
                self.fin()
            return []
        lot = self.lots.pop(0)
        if isinstance(lot, Exception):
            raise lot
        return lot


class Scene:
    def __init__(self, tmp_path, *, lots=(), pannes=None):
        self.repertoire = tmp_path / "approval"
        self.double = DoubleAvecLecture(jeton=JETON, chat=CHAT, lots=lots,
                                        pannes=pannes)
        self.n = 0
        self.service = None

    def config(self, environ=ENV):
        return S.configuration({**environ, S.REPERTOIRE: str(self.repertoire)})

    def proposer(self, **change):
        """La proposition, par l'ÉCRIVAIN d'intentions — jamais le service."""
        proposeur = Proposer(self.repertoire / S.INTENTIONS,
                             strategy_id=STRATEGIE)
        try:
            return Emetteur(self.double, proposeur, jeton=JETON,
                            chat=CHAT).proposer(
                _fiche(**change), boundary=FRONTIERE, strategy_id=STRATEGIE)
        finally:
            proposeur.close()

    def demarrer(self, environ=ENV, **kw):
        if self.service is not None:
            self.service.fermer()
        self.service = S.Service(self.config(environ), transport=self.double,
                                 now=lambda: NB, **kw)
        return self.service

    def appui(self, geste, proposee, *, from_id=VINCENT, chat=CHAT,
              message_id=None):
        self.n += 1
        return {"update_id": self.n, "callback_query": {
            "id": f"q-{self.n}", "from": {"id": from_id},
            "data": AC.callback_data(geste, proposee["nonce"]),
            "message": {"message_id": message_id or proposee["message_id"],
                        "chat": {"id": chat}}}}

    def registres(self):
        return (R.read(self.repertoire / S.INTENTIONS),
                R.read(self.repertoire / S.DECISIONS))

    def decisions(self):
        return [l["event"] for l in self.registres()[1]["lines"]]

    def le_runner_juge(self, proposee):
        intentions, decisions = self.registres()
        return consumable.juger(intentions, decisions,
                                proposee["intention_id"], NB)


# ============================================================================
# LA CONFIGURATION — par noms, jamais par valeurs
# ============================================================================

def test_the_configuration_names_what_is_missing_never_what_it_holds():
    for absent in (S.JETON, S.CHAT):
        environ = {k: v for k, v in ENV.items() if k != absent}
        environ[S.REPERTOIRE] = "/x"
        with pytest.raises(ExecutionRefusal) as info:
            S.configuration(environ)
        assert absent in str(info.value) and JETON not in str(info.value)
    with pytest.raises(ExecutionRefusal, match=S.REPERTOIRE):
        S.configuration(ENV)


def test_a_private_chat_gives_the_approver_identity_a_group_does_not():
    prive = {S.JETON: JETON, S.CHAT: "1001", S.REPERTOIRE: "/x"}
    assert S.configuration(prive)["approbateur"] == 1001
    groupe = {**prive, S.CHAT: "-100200"}
    with pytest.raises(ExecutionRefusal, match=S.APPROBATEUR):
        S.configuration(groupe)
    assert S.configuration({**groupe, S.APPROBATEUR: "1001"})["approbateur"] == 1001


# ============================================================================
# LE PARCOURS — premier démarrage, proposition, deux appuis, lecture runner
# ============================================================================

def test_a_first_start_has_nothing_to_resume_and_creates_no_intentions(tmp_path):
    scene = Scene(tmp_path)
    service = scene.demarrer()
    compte = service.reprendre()
    assert compte == {"publiées": [], "expirées": [], "affichées": [],
                      "réarmées": [], "échecs": []}
    assert not (scene.repertoire / S.INTENTIONS).exists()
    assert scene.registres()[1]["verdict"] == R.INTACT
    service.fermer()


def test_approve_then_confirm_becomes_a_decision_the_runner_recognises(tmp_path):
    scene = Scene(tmp_path)
    proposee = scene.proposer()
    scene.double.lots = [[scene.appui(AC.APPROUVER, proposee)],
                         [scene.appui(AC.CONFIRMER, proposee)]]
    service = scene.demarrer()
    assert service.reprendre()["réarmées"] == [proposee["intention_id"]]
    assert scene.le_runner_juge(proposee)["consommable"] is False
    assert service.tour() == 1
    assert scene.decisions() == []
    assert service.tour() == 1
    assert scene.decisions() == ["approuvée", "publiée"]
    verdict = scene.le_runner_juge(proposee)
    assert verdict["consommable"] is True
    assert verdict["decision"]["nonce"] == proposee["nonce"]
    #: L'OFFSET SUIT LES MISES À JOUR LUES : la suivante ne les relit pas.
    assert scene.double.offsets == [None, 2]
    assert service.offset == 3
    assert scene.double.envoyes[proposee["message_id"]]["reply_markup"] is None
    assert "DECISION PUBLISHED" in scene.double.envoyes[proposee["message_id"]]["text"]
    service.fermer()


def test_a_click_from_another_identity_answers_and_writes_nothing(tmp_path):
    scene = Scene(tmp_path)
    proposee = scene.proposer()
    scene.double.lots = [[scene.appui(AC.REFUSER, proposee, from_id=INCONNU),
                          {"update_id": 99, "message": {"text": "hello"}}]]
    service = scene.demarrer()
    service.reprendre()
    assert service.tour() == 2
    assert scene.decisions() == []
    assert scene.double.appels.count("answer_callback_query") == 1
    assert service.offset == 100
    service.fermer()


# ============================================================================
# LE REDÉMARRAGE — la reprise réarme, un appui redélivré ne décide rien
# ============================================================================

def test_after_a_restart_a_redelivered_confirm_decides_nothing(tmp_path):
    scene = Scene(tmp_path)
    proposee = scene.proposer()
    scene.double.lots = [[scene.appui(AC.APPROUVER, proposee)]]
    service = scene.demarrer()
    service.reprendre()
    service.tour()
    assert "Place order" in str(scene.double.envoyes[proposee["message_id"]]["reply_markup"])
    #: REDÉMARRAGE : un service neuf sur les mêmes registres.
    service = scene.demarrer()
    compte = service.reprendre()
    assert compte["réarmées"] == [proposee["intention_id"]]
    assert compte["échecs"] == []
    #: L'écran initial et le clavier du premier écran sont reposés.
    assert "Review order" in str(scene.double.envoyes[proposee["message_id"]]["reply_markup"])
    scene.double.lots = [[scene.appui(AC.CONFIRMER, proposee)]]
    service.tour()
    assert scene.decisions() == []
    #: Puis le vrai parcours reprend, de zéro.
    scene.double.lots = [[scene.appui(AC.APPROUVER, proposee)],
                         [scene.appui(AC.CONFIRMER, proposee)]]
    service.tour(), service.tour()
    assert scene.decisions() == ["approuvée", "publiée"]
    service.fermer()


def test_a_rejection_is_durable_and_the_runner_reads_it_as_refused(tmp_path):
    scene = Scene(tmp_path)
    proposee = scene.proposer()
    scene.double.lots = [[scene.appui(AC.REFUSER, proposee)],
                         [scene.appui(AC.REFUSER, proposee)]]
    service = scene.demarrer()
    service.reprendre()
    service.tour(), service.tour()
    assert scene.decisions() == ["refusée", "publiée"]
    verdict = scene.le_runner_juge(proposee)
    assert verdict["consommable"] is False and "refusée" in verdict["raison"]
    #: Redémarrage : rien à publier, l'écran final est rattrapé, rien réarmé.
    service = scene.demarrer()
    compte = service.reprendre()
    assert (compte["publiées"], compte["réarmées"]) == ([], [])
    assert compte["affichées"] == [proposee["intention_id"]]
    service.fermer()


def test_a_second_service_on_the_same_registers_does_not_start(tmp_path):
    """Le second service est construit dans un fil borné : un verrou qui
    ATTENDRAIT son tour au lieu de refuser figerait le test à jamais, et
    une campagne de mutations ne sait pas conclure sur un délai."""
    scene = Scene(tmp_path)
    scene.demarrer()
    issue = []

    def second():
        try:
            S.Service(scene.config(), transport=scene.double, now=lambda: NB)
            issue.append("démarré")
        except ExecutionRefusal as exc:
            issue.append(str(exc))

    fil = threading.Thread(target=second, daemon=True)
    fil.start()
    fil.join(timeout=10)
    assert not fil.is_alive(), "le second service attend le verrou"
    assert len(issue) == 1 and "un écrivain tient déjà" in issue[0], issue
    scene.service.fermer()


# ============================================================================
# LES PANNES SE NOMMENT, UNE RUPTURE ARRÊTE
# ============================================================================

def test_a_read_failure_pauses_and_the_loop_continues(tmp_path, caplog):
    scene = Scene(tmp_path)
    proposee = scene.proposer()
    scene.double.lots = [PanneTelegram("lire_appuis : réseau mort"),
                         [scene.appui(AC.REFUSER, proposee)]]
    pauses = []
    service = scene.demarrer(pause=pauses.append)
    service.reprendre()
    with caplog.at_level(logging.WARNING, logger="openinterests.approval"):
        assert service.tour() == 0
        assert service.tour() == 1
    assert pauses == [S.PAUSE_PANNE_S]
    assert "réseau mort" in caplog.text
    assert scene.decisions() == ["refusée", "publiée"]
    service.fermer()


def test_an_answer_failure_after_publication_is_a_late_display(tmp_path, caplog):
    scene = Scene(tmp_path)
    proposee = scene.proposer()
    scene.double.lots = [[scene.appui(AC.REFUSER, proposee)]]
    scene.double._pannes["answer_callback_query"] = "service down"
    service = scene.demarrer()
    service.reprendre()
    with caplog.at_level(logging.WARNING, logger="openinterests.approval"):
        service.tour()
    assert scene.decisions() == ["refusée", "publiée"]
    assert "affichage en retard" in caplog.text
    service.fermer()


def test_a_broken_decision_writer_stops_the_service_with_a_failure(tmp_path, monkeypatch):
    from openinterests.research.machine.l4 import recording
    scene = Scene(tmp_path)
    proposee = scene.proposer()
    scene.double.lots = [[scene.appui(AC.REFUSER, proposee)]]
    service = scene.demarrer()
    #: LA SCÈNE FINIT TOUJOURS : lots épuisés, l'arrêt est demandé. Sans
    #: cela, un service qui survivrait à la rupture bouclerait ici sans
    #: fin au lieu de rendre 0 — et une mutation se lirait comme un délai.
    scene.double.fin = service.demander_l_arret

    def _casse(*_a, **_k):
        raise OSError("disque plein")
    monkeypatch.setattr(recording.registry.Writer, "append", _casse)
    assert service.executer(signaux=()) == 1
    assert scene.decisions() == []


def test_an_ordinary_refusal_answers_and_continues(tmp_path, caplog):
    """`Repondeur.repondre` lève sur un appui sans identifiant : ce n'est
    ni une panne ni une rupture — le service le dit, répond au mieux et
    continue."""
    scene = Scene(tmp_path)
    proposee = scene.proposer()
    sans_id = scene.appui(AC.REFUSER, proposee)
    sans_id["callback_query"]["id"] = ""
    scene.double.lots = [[sans_id, scene.appui(AC.REFUSER, proposee)]]
    service = scene.demarrer()
    service.reprendre()
    with caplog.at_level(logging.ERROR, logger="openinterests.approval"):
        assert service.tour() == 2
    assert "sans identifiant" in caplog.text
    assert scene.decisions() == ["refusée", "publiée"]
    service.fermer()


# ============================================================================
# EXÉCUTER — l'arrêt demandé, et jamais le jeton dans les journaux
# ============================================================================

def test_executer_resumes_loops_then_stops_cleanly_on_request(tmp_path, caplog):
    scene = Scene(tmp_path)
    proposee = scene.proposer()
    scene.double.lots = [[scene.appui(AC.APPROUVER, proposee)],
                         [scene.appui(AC.CONFIRMER, proposee)]]
    service = scene.demarrer()
    scene.double.fin = service.demander_l_arret
    with caplog.at_level(logging.INFO, logger="openinterests.approval"):
        assert service.executer(signaux=()) == 0
    assert scene.decisions() == ["approuvée", "publiée"]
    assert "service prêt" in caplog.text and "arrêté proprement" in caplog.text
    assert JETON not in caplog.text
    #: Le verrou est rendu : un service suivant démarre.
    scene.demarrer().fermer()


def test_the_token_never_reaches_the_logs_even_on_failures(tmp_path, caplog):
    scene = Scene(tmp_path)
    proposee = scene.proposer()
    scene.double.lots = [PanneTelegram("lire_appuis : jeton non déclaré"),
                         [scene.appui(AC.REFUSER, proposee, from_id=INCONNU)]]
    service = scene.demarrer(pause=lambda _s: None)
    with caplog.at_level(logging.DEBUG, logger="openinterests.approval"):
        service.reprendre()
        service.tour(), service.tour()
    assert caplog.text and JETON not in caplog.text
    service.fermer()


def test_an_unreadable_intentions_register_makes_the_start_fail_visibly(tmp_path):
    scene = Scene(tmp_path)
    scene.repertoire.mkdir()
    (scene.repertoire / S.INTENTIONS).write_text("{pas du json\n")
    service = scene.demarrer()
    scene.double.fin = service.demander_l_arret
    assert service.executer(signaux=()) == 1


def test_a_telegram_error_is_never_swallowed_as_a_stop(tmp_path):
    """`ArretService` vit HORS de la hiérarchie des pannes nommées."""
    assert not issubclass(S.ArretService, TelegramError)
