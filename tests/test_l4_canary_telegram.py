"""LE CANARY APPROUVÉ PAR TELEGRAM — la commande construit l'émetteur.

GO Vincent du 2026-09-21 (premier canary testnet approuvé par Telegram) :
la seule dépendance de code restante était que `scripts/machine/canary.py`
ne construisait pas l'émetteur Telegram depuis l'environnement. Ces scènes
passent par la VRAIE commande, chargée par son chemin, sur la doublure à
carnet et comptes et sur la doublure Telegram stricte ; le récepteur est
simulé par l'écriture durable qu'il ferait sur un clic. Aucun réseau.
"""
from __future__ import annotations

import json

from openinterests.research.machine.l4 import canary_account as A
from openinterests.research.machine.l4 import canary_entry as E
from openinterests.research.machine.l4 import canary_plan as CP
from openinterests.research.machine.l4 import canary_run as RUN
from openinterests.research.machine.l4 import registry as R
from openinterests.research.machine.l4 import service as S
from openinterests.research.machine.l4.publication import Publisher
from tests.l4_telegram_double import TelegramDouble
from tests.test_l4_canary_exit import Comptes
from tests.test_l4_canary_fins import Horloge
from tests.test_l4_canary_rehearsal import COMMANDE, Cablage
from tests.test_l4_canary_run import COMPTE, LU, OPERATEUR, qualifie  # noqa: F401

JETON, CHAT = "jeton-de-scene", 1001


def _env(repertoire, chat=CHAT):
    return {S.JETON: JETON, S.CHAT: str(chat), S.REPERTOIRE: str(repertoire)}


def _plan(tmp_path, run, environ, approver="telegram"):
    sortie = tmp_path / f"{run}-plan.json"
    code = COMMANDE.main([
        "plan", "--run", run, "--network", "testnet", "--account", COMPTE,
        "--instrument", "ETH", "--sz-decimals", "4", "--mark", "2000.0",
        "--mark-read-at", LU, "--taker", "0.00045", "--taker-read-at", LU,
        "--approver", approver, "--out", str(sortie)], environ=environ)
    return code, sortie


def _go(tmp_path, run, plan):
    go = tmp_path / f"{run}-GO.json"
    go.write_text(json.dumps({
        "run": run, "plan_sha256": CP.empreinte(plan),
        "modules_sha256": CP.modules_digest(), "deposit_amount": 21,
        "not_before": LU, "not_after": "2026-09-17T12:00:00Z"}))
    return go


class Recepteur:
    """Le service, simulé : au premier temps d'attente, il approuve la fiche
    vivante comme un clic Approve puis Confirm l'écrirait."""

    def __init__(self, repertoire, horloge):
        self.repertoire, self.horloge = repertoire, horloge
        self.decidees = []

    def __call__(self, secondes):
        self.horloge.attendre(secondes)
        proposees = [l for l in R.read(self.repertoire / RUN.INTENTIONS)[
            "lines"] if l["event"] == "proposée"
            and l["intention_id"] not in self.decidees]
        for proposee in proposees:
            publieur = Publisher(self.repertoire / RUN.DECISIONS,
                                 now=lambda: E._utc(self.horloge()))
            try:
                ligne = publieur.decide({
                    "event": "approuvée",
                    "intention_id": proposee["intention_id"],
                    "nonce": proposee["nonce"],
                    "not_before": proposee["not_before"],
                    "not_after": proposee["not_after"]})
                publieur.publish({"intention_id": proposee["intention_id"],
                                  "sha": ligne["sha"]})
            finally:
                publieur.close()
            self.decidees.append(proposee["intention_id"])


def _derouler(tmp_path, run, *, environ, repertoire=None, politique=None,
              double=None, carnet=None):
    repertoire = repertoire or tmp_path / run
    code, sortie = _plan(tmp_path, run, environ)
    assert code == 0
    plan = json.loads(sortie.read_text())
    communs = ["--plan", str(sortie), "--go", str(_go(tmp_path, run, plan)),
               "--repertoire", str(repertoire)]
    horloge = Horloge()
    carnet = carnet or Comptes()
    double = double or TelegramDouble(jeton=JETON, chat=CHAT)
    appel = dict(cablage=Cablage(carnet), now=horloge,
                 pause=Recepteur(repertoire, horloge), environ=environ,
                 transport=double)
    assert COMMANDE.main(["preparer", *communs], **appel) == 0
    OPERATEUR.unblock(journal_path=repertoire / RUN.JOURNAL,
                      candidate=plan["strategy_id"], run=run, why="GO")
    extra = ["--politique", str(politique)] if politique else []
    code = COMMANDE.main(["derouler", *communs, "--ecart-s", "5", *extra],
                         **appel)
    return code, repertoire, double, carnet


def test_the_plan_names_the_telegram_approver_by_a_digest_of_its_identity(
        tmp_path):
    """`--approver telegram` se résout depuis l'environnement du service :
    l'identité admise n'est ni tapée, ni publiée — seule son empreinte
    entre au plan."""
    code, sortie = _plan(tmp_path, "t0", _env(tmp_path / "t0"))
    assert code == 0
    approver = json.loads(sortie.read_text())["approver"]
    assert approver == COMMANDE.approbateur_telegram(CHAT)
    assert approver.startswith("telegram:") and str(CHAT) not in approver


def test_a_telegram_run_proposes_through_the_bot_and_reaches_pass(
        tmp_path, qualifie, capsys):
    """La fiche part par le bot, avec son clavier ; la décision durable que
    le récepteur écrit est celle que le runner consomme ; l'ordre, le stop,
    la sortie et la mise à plat suivent : PASS."""
    code, repertoire, double, carnet = _derouler(
        tmp_path, "t1", environ=_env(tmp_path / "t1"))
    assert code == 0, capsys.readouterr()
    rapport = json.loads((repertoire / A.RAPPORT).read_text())
    assert rapport["verdict"] == "PASS", rapport["constats"]
    assert rapport["intentions"]["proposees"] == 1
    assert rapport["intentions"]["consommees"] == 1
    assert "send_message" in double.appels
    assert "edit_message_reply_markup" in double.appels, "fiche sans clavier"
    propositions = [l for l in R.read(repertoire / RUN.ACCEPTATION)["lines"]
                    if l["event"] == "proposition"]
    assert propositions and propositions[0].get("message_id") is not None
    assert len(carnet.orders) == 2 and carnet.position == 0


def test_a_run_directory_that_is_not_the_receivers_is_refused(
        tmp_path, qualifie, capsys):
    """Le récepteur écrit ses décisions dans SON répertoire : un run ailleurs
    ne les lirait jamais, et chaque fiche expirerait. Refus nommé, aucun
    message envoyé."""
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    code, repertoire, _d, carnet = _derouler(
        tmp_path, "t2", environ=_env(tmp_path / "ailleurs"), double=double)
    assert code == 2 and "répertoire du récepteur" in capsys.readouterr().err
    assert double.appels == [] and carnet.orders == []


def test_an_approver_that_is_not_the_services_is_refused(
        tmp_path, qualifie, capsys):
    """Le plan nomme un approbateur ; le service n'admet qu'une identité.
    S'ils divergent, personne ne peut approuver ce que le plan attend."""
    plan_env = _env(tmp_path / "t3", chat=2002)
    code, sortie = _plan(tmp_path, "t3", plan_env)
    assert code == 0
    plan = json.loads(sortie.read_text())
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    communs = ["--plan", str(sortie), "--go", str(_go(tmp_path, "t3", plan)),
               "--repertoire", str(tmp_path / "t3")]
    horloge = Horloge()
    appel = dict(cablage=Cablage(Comptes()), now=horloge,
                 pause=horloge.attendre, environ=_env(tmp_path / "t3"),
                 transport=double)
    assert COMMANDE.main(["preparer", *communs], **appel) == 0
    OPERATEUR.unblock(journal_path=tmp_path / "t3" / RUN.JOURNAL,
                      candidate=plan["strategy_id"], run="t3", why="GO")
    assert COMMANDE.main(["derouler", *communs, "--ecart-s", "5"],
                         **appel) == 2
    assert "approbateur" in capsys.readouterr().err and double.appels == []


def test_a_scripted_policy_beside_a_telegram_approver_is_refused(
        tmp_path, qualifie, capsys):
    """Deux écrans pour une fiche : le plan dit Telegram, la politique
    scriptée ne s'y ajoute pas."""
    politique = tmp_path / "politique.json"
    politique.write_text(json.dumps({"schema": "canary-policy/1",
                                     "gestes": ["approuver"]}))
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    code, _r, _d, carnet = _derouler(
        tmp_path, "t4", environ=_env(tmp_path / "t4"), politique=politique,
        double=double)
    assert code == 2 and "politique" in capsys.readouterr().err
    assert double.appels == [] and carnet.orders == []


def test_a_policy_approver_still_requires_its_policy(tmp_path, qualifie,
                                                     capsys):
    """Le chemin scripté ne change pas : un plan `policy:` sans
    `--politique` est refusé par son nom."""
    sortie = tmp_path / "t5-plan.json"
    assert COMMANDE.main([
        "plan", "--run", "t5", "--network", "testnet", "--account", COMPTE,
        "--instrument", "ETH", "--sz-decimals", "4", "--mark", "2000.0",
        "--mark-read-at", LU, "--taker", "0.00045", "--taker-read-at", LU,
        "--approver", "policy:" + "a" * 64, "--out", str(sortie)]) == 0
    plan = json.loads(sortie.read_text())
    communs = ["--plan", str(sortie), "--go", str(_go(tmp_path, "t5", plan)),
               "--repertoire", str(tmp_path / "t5")]
    horloge = Horloge()
    appel = dict(cablage=Cablage(Comptes()), now=horloge,
                 pause=horloge.attendre)
    assert COMMANDE.main(["preparer", *communs], **appel) == 0
    OPERATEUR.unblock(journal_path=tmp_path / "t5" / RUN.JOURNAL,
                      candidate=plan["strategy_id"], run="t5", why="GO")
    assert COMMANDE.main(["derouler", *communs, "--ecart-s", "5"],
                         **appel) == 2
    assert "--politique" in capsys.readouterr().err
