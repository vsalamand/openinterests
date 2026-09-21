"""LA COMMANDE OPÉRATEUR DE L'APPROBATION — proposer une répétition, lire
comme le runner, dire l'état, refuser sans configuration.

Le transport est une doublure stricte : aucun réseau, aucun jeton réel.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from openinterests.research.machine.l4 import approval_click as AC
from openinterests.research.machine.l4 import registry as R
from openinterests.research.machine.l4 import service as S
from openinterests.research.machine.l4.deciding import Decideur
from openinterests.research.machine.l4.rendering import texte_initial
from tests.l4_telegram_double import TelegramDouble

_spec = importlib.util.spec_from_file_location(
    "approval_cli", Path(__file__).resolve().parents[1] / "scripts" / "machine"
    / "approval.py")
COMMANDE = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(COMMANDE)

JETON, CHAT = "jeton-de-scene", 1001
MAINTENANT = "2026-09-21T15:00:00Z"


def _env(tmp_path):
    return {S.JETON: JETON, S.CHAT: str(CHAT),
            S.REPERTOIRE: str(tmp_path / "approval")}


def test_the_rehearsal_fiche_is_whole_honest_and_renders(capsys):
    from datetime import datetime, timezone
    fiche = COMMANDE.fiche_de_repetition(
        sequence=1, ouverture=datetime(2026, 9, 21, 15, 0, tzinfo=timezone.utc),
        minutes=15)
    assert fiche["intention_id"] == "telegram-rehearsal-20260921-1"
    assert (fiche["not_before"], fiche["not_after"]) == (
        "2026-09-21T15:00:00Z", "2026-09-21T15:15:00Z")
    assert fiche["quantity"] == 0.0 and fiche["network"] == "none — rehearsal"
    ecran = texte_initial({**fiche, "strategy_id": COMMANDE.REPETITION})
    assert ecran.startswith("none — rehearsal none — rehearsal\nexpires 2026-09-21T15:15:00Z\n")
    assert "no order will be sent" in ecran


def test_proposer_then_a_decision_then_lire_as_the_runner(tmp_path, capsys):
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    environ = _env(tmp_path)
    assert COMMANDE.main(["proposer", "--sequence", "1", "--minutes", "15"],
                         environ=environ, transport=double,
                         maintenant=lambda: MAINTENANT) == 0
    sortie = capsys.readouterr().out
    assert "proposée telegram-rehearsal-20260921-1 — message 1001" in sortie
    intentions = R.read(tmp_path / "approval" / S.INTENTIONS)["lines"]
    assert [l["event"] for l in intentions] == ["proposée"]
    assert intentions[0]["message_id"] == 1001
    assert "Approve trade" in str(double.envoyes[1001]["reply_markup"])

    assert COMMANDE.main(["lire", "--intention", "telegram-rehearsal-20260921-1"],
                         environ=environ, maintenant=lambda: MAINTENANT) == 1
    assert "non consommable — registre des décisions absent" in capsys.readouterr().out

    #: La décision, écrite par le décideur — ce que le service fait sur un
    #: appui accepté — puis relue par la commande comme le runner la lit.
    decideur = Decideur(tmp_path / "approval" / S.DECISIONS,
                        now=lambda: MAINTENANT)
    decideur.enregistrer({"verdict": AC.DECISION_APPROUVEE,
                          "proposition": intentions[0]})
    decideur.close()
    assert COMMANDE.main(["lire", "--intention", "telegram-rehearsal-20260921-1"],
                         environ=environ, maintenant=lambda: MAINTENANT) == 0
    assert "consommable — décision approuvée" in capsys.readouterr().out

    assert COMMANDE.main(["etat"], environ=environ) == 0
    sortie = capsys.readouterr().out
    assert "intentions.jsonl : intact — 1 lignes" in sortie
    assert "decisions.jsonl : intact — 2 lignes" in sortie
    assert "publiée:telegram-rehearsal-20260921-1" in sortie


def test_a_second_rehearsal_with_the_same_sequence_is_refused(tmp_path, capsys):
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    environ = _env(tmp_path)
    communs = dict(environ=environ, transport=double,
                   maintenant=lambda: MAINTENANT)
    assert COMMANDE.main(["proposer", "--sequence", "1"], **communs) == 0
    assert COMMANDE.main(["proposer", "--sequence", "1"], **communs) == 2
    assert "déjà utilisé" in capsys.readouterr().err
    #: Le message envoyé sans ligne durable est marqué sans valeur.
    assert double.envoyes[1002]["text"] == "void — never proposed"


def test_without_configuration_every_verb_refuses_and_names_the_variable(tmp_path, capsys):
    assert COMMANDE.main(["service"], environ={}, transport=object()) == 2
    assert S.JETON in capsys.readouterr().err
    assert COMMANDE.main(["proposer", "--sequence", "1"],
                         environ={S.JETON: JETON}, transport=object()) == 2
    assert S.CHAT in capsys.readouterr().err
    assert COMMANDE.main(["etat"], environ={}) == 2
    assert S.REPERTOIRE in capsys.readouterr().err
    #: Rien de la scène n'a pu créer un registre.
    assert not (tmp_path / "approval").exists()
