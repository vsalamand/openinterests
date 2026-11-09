"""LA RÉPÉTITION GÉNÉRALE HORS LIGNE — `docs/history/tranches/2026-09-18-repeter-le-canary-hors-ligne.md`.

Par la VRAIE commande opérateur, chargée par son chemin, sur la doublure à
carnet et comptes : un hash divergent, puis un run qui essuie un refus, une
expiration par clic tardif, et une approbation. Aucun réseau.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import canary_account as A
from openinterests.research.machine.l4 import canary_entry as E
from openinterests.research.machine.l4 import canary_plan as CP
from openinterests.research.machine.l4 import canary_policy as P
from openinterests.research.machine.l4 import canary_run as RUN
from openinterests.research.machine.l4 import registry as R
from openinterests.research.machine.wiring import _SignedTransport
from tests.test_l4_canary_exit import Comptes
from tests.test_l4_canary_fins import Horloge
from tests.test_l4_canary_run import COMPTE, LU, OPERATEUR, REFUS, qualifie  # noqa: F401

RACINE = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "canary_commande", RACINE / "scripts/machine/canary.py")
COMMANDE = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(COMMANDE)
PROTOCOLE = RACINE / "docs/history/machine/CANARY-TESTNET-PROTOCOLE.md"

GESTES = [P.REFUSER, P.TARD, P.APPROUVER]


class Cablage:
    def __init__(self, carnet):
        self.transport = _SignedTransport("testnet", account_address=COMPTE,
                                          signer=carnet, http=carnet)
        self.withdrawal = lambda: REFUS


def _fichiers(tmp_path, run, *, gestes=GESTES, hash_du_go=None,
              approver=None):
    regle = P.politique(gestes)
    (tmp_path / "politique.json").write_text(json.dumps(regle))
    plan_json = tmp_path / f"{run}-plan.json"
    assert COMMANDE.main([
        "plan", "--run", run, "--network", "testnet", "--account", COMPTE,
        "--instrument", "ETH", "--sz-decimals", "4", "--mark", "2000.0",
        "--mark-read-at", LU, "--taker", "0.00045", "--taker-read-at", LU,
        "--approver", approver or P.origine(regle),
        "--out", str(plan_json)]) == 0
    plan = json.loads(plan_json.read_text())
    go = tmp_path / f"{run}-GO.json"
    go.write_text(json.dumps({
        "run": run, "plan_sha256": hash_du_go or CP.empreinte(plan),
        "modules_sha256": CP.modules_digest(), "deposit_amount": 21,
        "not_before": LU, "not_after": "2026-09-17T12:00:00Z"}))
    return plan, ["--plan", str(plan_json), "--go", str(go),
                  "--repertoire", str(tmp_path / run)]


def _jouer(tmp_path, run, carnet, **kw):
    plan, communs = _fichiers(tmp_path, run, **kw)
    horloge = Horloge()
    appel = dict(cablage=Cablage(carnet), now=horloge,
                 pause=horloge.attendre)
    assert COMMANDE.main(["preparer", *communs], **appel) == 0
    OPERATEUR.unblock(journal_path=tmp_path / run / RUN.JOURNAL,
                      candidate=plan["strategy_id"], run=run, why="GO")
    code = COMMANDE.main(["derouler", *communs, "--politique",
                          str(tmp_path / "politique.json"), "--ecart-s", "5"],
                         **appel)
    return code, tmp_path / run


def _politique_notee(repertoire):
    return [(l["intention_id"], l["geste"], l["issue"]) for l in
            R.read(repertoire / RUN.ACCEPTATION)["lines"]
            if l["event"] == "politique"]


def test_the_general_rehearsal_offline(tmp_path, qualifie, capsys):
    """Un hash divergent, puis un refus, un clic tardif, une approbation."""
    carnet = Comptes()
    code, repertoire = _jouer(tmp_path, "r1", carnet, hash_du_go="0" * 64)
    assert code == 2 and "empreinte du GO" in capsys.readouterr().err
    assert not (repertoire / A.RAPPORT).exists() and carnet.orders == []
    #: LE REFUS EST DURABLE, ET AUCUN GESTE N'A ÉTÉ POSÉ : rien n'a été
    #: proposé à la politique, donc rien n'est noté d'elle.
    assert [l["event"] for l in R.read(repertoire / RUN.ACCEPTATION)[
        "lines"]] == ["plan", "go_refuse"]

    code, repertoire = _jouer(tmp_path, "r2", carnet)
    assert code == 0, capsys.readouterr()
    rapport = json.loads((repertoire / A.RAPPORT).read_text())
    assert rapport["verdict"] == "PASS", rapport["constats"]
    assert {k["classe"] for k in rapport["criteres"].values()} == {"établi"}
    assert rapport["intentions"] == {"proposees": 3, "decidees": 2,
                                     "consommees": 1,
                                     "non_envoyees_prouvees": 0,
                                     "rejetees": 0}
    intentions = [(l["event"], l["intention_id"]) for l in
                  R.read(repertoire / RUN.INTENTIONS)["lines"]]
    assert ("invalidée", "canary-r2-1") in intentions
    assert ("expirée", "canary-r2-2") in intentions
    decisions = [(l["event"], l.get("intention_id")) for l in
                 R.read(repertoire / RUN.DECISIONS)["lines"]]
    assert [d for d in decisions if d[0] != "publiée"] == [
        ("refusée", "canary-r2-1"), ("approuvée", "canary-r2-3")]
    assert _politique_notee(repertoire) == [
        ("canary-r2-1", P.REFUSER, "refusée"),
        ("canary-r2-2", P.TARD, "reporté"),
        ("canary-r2-2", P.TARD, "hors fenêtre — aucune ligne"),
        ("canary-r2-3", P.APPROUVER, "approuvée")]
    #: LES CAUSES DES FINS SONT CELLES DE LEURS TRANSITIONS, relues ici
    #: telles quelles : le refus, l'expiration, l'accord, l'envoi, le stop.
    fins = [(l["fin"], l["intention_id"]) for l in
            R.read(repertoire / RUN.ACCEPTATION)["lines"]
            if l["event"] == "fin_de_fiche"]
    assert fins == [("refus", "canary-r2-1"), ("expiration", "canary-r2-2"),
                    ("accord", "canary-r2-3"), ("envoi", "canary-r2-3"),
                    ("protégée", "canary-r2-3")]
    assert len(carnet.orders) == 2 and carnet.position == 0
    assert "verdict PASS" in capsys.readouterr().out


def test_the_policy_logs_each_gesture_and_the_late_click(tmp_path, qualifie):
    """Le journal en mémoire et le journal durable disent la MÊME chose."""
    plan, _ = _fichiers(tmp_path, "r1")
    horloge = Horloge()
    run = RUN.CanaryRun(plan=plan, go_path=tmp_path / "r1-GO.json",
                        repertoire=tmp_path / "r1",
                        transport=Cablage(Comptes()).transport,
                        withdrawal=lambda: REFUS, now=horloge)
    run.preparer()
    OPERATEUR.unblock(journal_path=run.journal_path, candidate="canary-r1",
                      run="r1", why="GO")
    politique = P.PolitiqueScriptee(
        P.politique(GESTES), plan=plan,
        decisions_path=run.repertoire / RUN.DECISIONS,
        now=lambda: E._utc(horloge()), noter=run._noter)
    try:
        A.derouler(run, annoncer=politique, pause=horloge.attendre, ecart_s=5)
    finally:
        politique.fermer()
    assert politique.journal == [
        ("canary-r1-1", P.REFUSER, "refusée"),
        ("canary-r1-2", P.TARD, "reporté"),
        ("canary-r1-2", P.TARD, "hors fenêtre — aucune ligne"),
        ("canary-r1-3", P.APPROUVER, "approuvée")]
    assert _politique_notee(run.repertoire) == politique.journal


def test_a_silent_policy_lets_every_fiche_expire(tmp_path, qualifie):
    carnet = Comptes()
    code, repertoire = _jouer(tmp_path, "r1", carnet,
                              gestes=[P.EXPIRER])
    rapport = json.loads((repertoire / A.RAPPORT).read_text())
    assert (code, rapport["verdict"]) == (0, "NON OUVERT")
    assert rapport["intentions"]["decidees"] == 0 and carnet.orders == []
    assert [issue for _, _, issue in _politique_notee(repertoire)] == [
        "aucune ligne"] * 3


def test_a_run_that_is_not_finished_exits_in_failure(tmp_path, capsys):
    """Sans refus qualifié, la politique gelée vide rend NON TERMINÉ."""
    code, repertoire = _jouer(tmp_path, "r1", Comptes())
    rapport = json.loads((repertoire / A.RAPPORT).read_text())
    assert (code, rapport["verdict"]) == (1, "NON TERMINÉ")
    assert "verdict NON TERMINÉ" in capsys.readouterr().out


# --- les refus de la politique

@pytest.mark.parametrize("gestes", [[], ["valider"], "approuver", None])
def test_a_malformed_policy_is_refused(gestes):
    with pytest.raises(ExecutionRefusal, match="liste non vide"):
        P.politique(gestes)


def test_a_policy_decides_only_for_its_own_plan(tmp_path):
    plan, _ = _fichiers(tmp_path, "r1")
    with pytest.raises(ExecutionRefusal, match="objet canary-policy/1"):
        P.PolitiqueScriptee([P.APPROUVER], plan=plan,
                            decisions_path=tmp_path / "d.jsonl",
                            now=lambda: LU)
    for regle in (P.politique([P.APPROUVER]),
                  {**P.politique(GESTES), "extra": 1}):
        with pytest.raises(ExecutionRefusal, match="n'est pas l'approbateur"):
            P.PolitiqueScriptee(regle, plan=plan,
                                decisions_path=tmp_path / "d.jsonl",
                                now=lambda: LU)
    assert not (tmp_path / "d.jsonl").exists()


def test_a_policy_never_approves_on_mainnet(tmp_path):
    plan = {"network": "mainnet", "approver": P.origine(P.politique(GESTES))}
    with pytest.raises(ExecutionRefusal, match="refus structurel"):
        P.PolitiqueScriptee(P.politique(GESTES), plan=plan,
                            decisions_path=tmp_path / "d.jsonl",
                            now=lambda: LU)
    assert not (tmp_path / "d.jsonl").exists()


def test_a_policy_outside_the_window_writes_nothing(tmp_path):
    regle = P.politique([P.APPROUVER])
    politique = P.PolitiqueScriptee(
        regle, plan={"network": "testnet", "approver": P.origine(regle)},
        decisions_path=tmp_path / "d.jsonl", now=lambda: "2026-09-18T00:00:00Z")
    try:
        politique({"intention_id": "x", "nonce": "n",
                   "not_before": LU, "not_after": "2026-09-17T10:10:00Z"})
    finally:
        politique.fermer()
    assert politique.journal == [("x", P.APPROUVER,
                                  "hors fenêtre — aucune ligne")]
    assert R.read(tmp_path / "d.jsonl")["lines"] == ()


def test_a_late_click_is_tried_once(tmp_path):
    regle = P.politique([P.TARD, P.EXPIRER, P.EXPIRER])
    politique = P.PolitiqueScriptee(
        regle, plan={"network": "testnet", "approver": P.origine(regle)},
        decisions_path=tmp_path / "d.jsonl", now=lambda: "2026-09-18T00:00:00Z")
    try:
        for rang in (1, 2, 3):
            politique({"intention_id": f"f{rang}", "nonce": f"n{rang}",
                       "not_before": LU, "not_after": "2026-09-17T10:10:00Z"})
    finally:
        politique.fermer()
    assert [e for e in politique.journal if e[1] == P.TARD] == [
        ("f1", P.TARD, "reporté"),
        ("f1", P.TARD, "hors fenêtre — aucune ligne")]
    assert R.read(tmp_path / "d.jsonl")["lines"] == ()


# --- les refus de la commande

def test_the_command_refuses_mainnet_and_an_unexecutable_plan(
        tmp_path, capsys):
    plan, communs = _fichiers(tmp_path, "r1")
    mainnet = tmp_path / "mainnet.json"
    mainnet.write_text(json.dumps({**plan, "network": "mainnet"}))
    assert COMMANDE.main(["preparer", "--plan", str(mainnet),
                          *communs[2:]]) == 2
    #: SANS SON DRAPEAU EXPLICITE, LE MAINNET EST REFUSÉ (gate de capital :
    #: le drapeau s'écrit à la main par l'opérateur du GO de capital).
    assert "--reseau-reel" in capsys.readouterr().err
    assert not (tmp_path / "r1" / RUN.JOURNAL).exists()
    lectures = ["--mark-read-at", LU, "--taker", "0.00045",
                "--taker-read-at", LU, "--out", str(tmp_path / "x.json")]
    assert COMMANDE.main([
        "plan", "--run", "r9", "--network", "mainnet", "--account", COMPTE,
        "--instrument", "ETH", "--sz-decimals", "4", "--mark", "2000",
        "--approver", plan["approver"], *lectures]) == 2
    assert "refus structurel" in capsys.readouterr().err
    assert COMMANDE.main([
        "plan", "--run", "r9", "--network", "testnet", "--account", COMPTE,
        "--instrument", "BTC", "--sz-decimals", "0", "--mark", "117000",
        "--approver", "policy:x", *lectures]) == 2
    assert "INEXÉCUTABLE" in capsys.readouterr().err
    assert not (tmp_path / "x.json").exists()


@pytest.mark.parametrize("fichier,contenu,attendu", [
    ("plan", None, "plan {} illisible — FileNotFoundError"),
    ("plan", "{", "plan {} illisible — JSONDecodeError"),
    ("plan", "[]", "plan {} : un objet JSON attendu"),
    ("politique", "{", "politique {} illisible — JSONDecodeError"),
    ("politique", "[]", "politique list : un objet canary-policy/1 attendu"),
])
def test_an_unreadable_operator_file_is_a_named_refusal(
        tmp_path, capsys, fichier, contenu, attendu):
    _, communs = _fichiers(tmp_path, "r1")
    chemin = tmp_path / f"casse-{fichier}.json"
    if contenu is not None:
        chemin.write_text(contenu)
    arguments = ["derouler", *communs, "--politique",
                 str(tmp_path / "politique.json"), "--ecart-s", "5"]
    arguments[arguments.index("--" + fichier) + 1] = str(chemin)
    assert COMMANDE.main(arguments, cablage=Cablage(Comptes()),
                         now=Horloge()) == 2
    assert attendu.format(chemin) in capsys.readouterr().err
    assert not (tmp_path / "r1" / A.RAPPORT).exists()


def test_preparing_prints_what_the_operator_must_disarm(tmp_path, capsys):
    _, communs = _fichiers(tmp_path, "r1")
    assert COMMANDE.main(["preparer", *communs],
                         cablage=Cablage(Comptes()), now=Horloge()) == 0
    assert "--candidate canary-r1 --run r1" in capsys.readouterr().out
    assert [l["event"] for l in R.read(tmp_path / "r1" / RUN.ACCEPTATION)[
        "lines"]] == ["plan"]


# --- le protocole testnet : proposé, pas autorisé

def test_the_testnet_protocol_is_proposed_not_authorised():
    texte = PROTOCOLE.read_text(encoding="utf-8")
    plat = " ".join(texte.split())
    assert "Rien de ce protocole n'est autorisé" in plat
    assert "## 7 · Ce que le GO de répétition n'autorise pas" in texte
    for commande in ("canary.py plan", "canary.py preparer",
                     "canary.py derouler", "probe_unblock.py"):
        assert commande in plat, commande
    #: LES OPTIONS DU PROTOCOLE SONT CELLES DE LA COMMANDE : une option
    #: inventée dans la prose ferait échouer l'opérateur au premier appel.
    options = {"--" + o for o in ("run", "network", "account", "instrument",
                                  "sz-decimals", "mark", "mark-read-at",
                                  "taker", "taker-read-at", "approver",
                                  "out", "plan", "go", "repertoire",
                                  "politique", "retrait", "ecart-s",
                                  "journal", "candidate", "why")}
    import re
    assert set(re.findall(r"--[a-z-]+", texte)) <= options
