"""LA REPRISE D'UNE TENTATIVE ROMPUE — §6.2 et §6.3, exercés sur doublure.

Contrat de preuve L3 v1.2 consolidé, §6.1 à §6.3 ; brief de tranche
`docs/history/tranches/2026-09-09-recuperation-tentative-rompue.md`.

L'INCERTITUDE QUE CETTE UNITÉ RÉDUIT
--------------------------------------
**Une tentative tuée en vol laisse-t-elle un état sur lequel on puisse
conclure ?** `Recorder.reopen` refuse d'écrire sur une chaîne qui ne se
relit pas — c'est §6.2, et c'est correct — mais rien ne prenait le relais.
Sans reprise, une campagne interrompue ne rend jamais `FLAT_PROVEN`, donc
ne conclut jamais.

CE QUI EST PROUVÉ, ET CE QUI NE L'EST PAS
-------------------------------------------
**H** — l'orchestration : les lignes écrites, les appels émis, l'ancrage,
les transitions. **Jamais T** — ce que l'exchange répond. Aucune clé,
aucun réseau, aucune signature réelle.

LES ASSERTIONS PORTENT SUR LE DISQUE
--------------------------------------
Ce que la reprise a écrit se relit du fichier, jamais de l'objet qu'elle
rend : une preuve tenue en mémoire disparaît au redémarrage suivant, et
plus personne ne peut la refaire.

CE QUI N'EST PAS TESTÉ ICI
----------------------------
`FLAT_PROVEN` et les quatre conditions de §6.4 : c'est le lecteur, et il
est la tranche suivante du découpage. Un test qui l'appellerait ici
testerait du code absent. Ce que cette tranche exige à sa place est plus
fort qu'un silence : **la reprise ne conclut jamais elle-même**, et un
test le tient.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from crash_harness import SimulatedCrash, crash_after                # noqa: E402
from exchange_double import ExchangeDouble                           # noqa: E402
from openinterests.research.machine import probe as R                # noqa: E402
from openinterests.research.machine import probe_port as PO          # noqa: E402
from openinterests.research.machine import recovery as REC           # noqa: E402
from openinterests.research.machine import transcript as T           # noqa: E402
from openinterests.research.machine.execution import (               # noqa: E402
    ExecutionRefusal, Executor, Journal)
from openinterests.research.machine.safety import Safety             # noqa: E402
from openinterests.research.machine.wiring import Wiring             # noqa: E402

COMPTE = "0x00000000000000000000000000000000000000c3"
CAND = "M1-C1-V2"


# ============================================================================
# LE MONTAGE — une tentative réelle, puis une panne réelle
# ============================================================================

def _plan():
    sonde = object.__new__(R.Probe)
    sonde.candidate, sonde.network = CAND, "testnet"
    return R.Probe._build_the_plan(sonde)


def _label():
    sonde = object.__new__(R.Probe)
    sonde.candidate, sonde.network = CAND, "testnet"
    return R.Probe.label.fget(sonde)


def _transport(double):
    return Wiring(network="testnet", account_address=COMPTE,
                  signer=double, http=double).transport


def _attempt(tmp_path, double, plan, *, journal=None):
    """La tentative d'origine : témoin, port, exécuteur, garde.

    Le journal est DÉSARMÉ comme un opérateur le ferait — le coupe-circuit
    est armé par défaut, et aucun code ne se l'accorde.
    """
    journal = journal or (tmp_path / "journal.jsonl")
    Journal(journal).append({"event": "unblock", "candidate": _label()})
    directory = tmp_path / "attempt-1"
    temoin = T.Recorder(directory=directory, code_sha256="a" * 40,
                        plan_sha256="b" * 64, policy_sha256="c" * 64,
                        network="testnet", account=COMPTE, run="testnet-1",
                        attempt="1", journal=journal)
    port = PO.ProbePort(transport=_transport(double), recorder=temoin,
                        plan=plan)
    executeur = Executor(Journal(journal), port, candidate=_label())
    return directory, journal, temoin, port, executeur, Safety(executeur)


def _broken_attempt(tmp_path):
    """UNE TENTATIVE RÉELLEMENT ROMPUE, jamais un fichier fabriqué.

    L'ordre part, son `call place` est écrit, et le processus meurt AVANT
    que la réponse ne soit écrite : le transcript garde une question sans
    réponse concluante — la forme exacte de §6.1, « l'ordre est peut-être
    parti et personne ne peut le dire ».

    Le budget se cherche : on compte les écritures durables d'une tentative
    complète, puis on tue à la dernière. C'est le motif du harnais — « pour
    tout n » — et non un nombre magique qui deviendrait faux le jour où une
    écriture s'ajoute.
    """
    plan = _plan()
    intention = plan[0]["intentions"][0]
    for budget in range(2, 40):
        double = ExchangeDouble()
        racine = tmp_path / f"essai-{budget}"
        directory, journal, temoin, _p, executeur, _g = _attempt(
            racine, double, plan)
        try:
            with crash_after(budget, racine):
                executeur.open_position(coin=intention["coin"],
                                        side=intention["side"], qty=0.01,
                                        boundary=0)
        except (SimulatedCrash, ExecutionRefusal, OSError):
            pass
        if not temoin.path.is_file():
            continue
        if REC.broken_measures(directory)["broken"] and double.resting:
            # Une question sans réponse, ET un ordre resté au carnet : la
            # tentative est rompue ET quelque chose survit à l'arrêt.
            return double, plan, directory, journal
    raise AssertionError(
        "aucun budget de panne ne laisse une tentative rompue — le harnais "
        "ne vise plus l'instant qu'il annonce viser")


@pytest.fixture
def rompue(tmp_path):
    return _broken_attempt(tmp_path)


def _lines(path):
    return [json.loads(l) for l
            in Path(path).read_text(encoding="utf-8").splitlines() if l]


def _recovery_lines(directory):
    return _lines(Path(directory) / REC.RECOVERY_TRANSCRIPT)


# ============================================================================
# §6.2 — LES TROIS MESURES, ET LE TRANSCRIPT BRISÉ QUI RESTE IMMUABLE
# ============================================================================

def test_the_three_measures_are_read_from_the_broken_file(rompue):
    """§6.2 — empreinte terminale de la dernière ligne LISIBLE, nombre de
    lignes lisibles, taille en octets du FICHIER ENTIER. La troisième n'est
    pas la deuxième : une ligne tronquée en fin de fichier occupe des
    octets qu'aucune ligne lisible ne compte."""
    _double, _plan, directory, _journal = rompue
    chemin = directory / "transcript.jsonl"
    lues = T.read(chemin)["lines"]

    mesures = REC.broken_measures(directory)

    assert mesures["broken"] is True
    assert mesures["lines"] == len(lues)
    assert mesures["sha"] == T.digest_of(lues[-1])
    assert mesures["bytes"] == chemin.stat().st_size


def test_a_truncated_tail_is_a_fact_and_the_bytes_still_count(rompue):
    """Une ligne tronquée en fin de fichier est un FAIT, pas une erreur à
    corriger. Elle ne compte pas comme ligne lisible, et ses octets
    comptent quand même — sinon les trois mesures ne diraient pas qu'il y a
    eu écriture interrompue.

    La troncature s'ajoute au fichier réellement produit : le harnais
    modèle la mort du processus, pas la perte d'alimentation, et le dit."""
    _double, _plan, directory, _journal = rompue
    chemin = directory / "transcript.jsonl"
    avant = REC.broken_measures(directory)
    with open(chemin, "a", encoding="utf-8") as fh:
        fh.write('{"seq": 99, "kind": "cal')          # coupé net

    apres = REC.broken_measures(directory)

    assert apres["lines"] == avant["lines"], \
        "une ligne illisible a été comptée comme lisible"
    assert apres["sha"] == avant["sha"]
    assert apres["bytes"] > avant["bytes"], \
        "les octets de la ligne tronquée ont disparu de la mesure"


def test_the_broken_transcript_is_never_reopened_for_writing(rompue):
    """§6.2 — jamais rouvert en écriture, ni complété, ni réparé. La
    récupération écrit dans un FICHIER DISTINCT du même répertoire."""
    double, plan, directory, journal = rompue
    chemin = directory / "transcript.jsonl"
    avant = chemin.read_bytes()

    REC.recover(directory=directory, journal_path=journal,
                transport=_transport(double), plan=plan, candidate=_label())

    assert chemin.read_bytes() == avant, "le transcript brisé a été modifié"
    assert (directory / REC.RECOVERY_TRANSCRIPT).is_file()


# ============================================================================
# §6.3 — LE GENESIS DE RÉCUPÉRATION
# ============================================================================

def test_the_recovery_genesis_carries_the_six_fields_on_disk(rompue):
    """§6.3 — les champs du genesis ordinaire PLUS les six. L'assertion
    porte sur le fichier : un objet en mémoire ne prouve rien qu'un lecteur
    puisse refaire."""
    double, plan, directory, journal = rompue
    ancre = Path(journal).stat().st_size          # AVANT la reprise

    REC.recover(directory=directory, journal_path=journal,
                transport=_transport(double), plan=plan, candidate=_label())

    genesis = _recovery_lines(directory)[0]
    assert genesis["kind"] == "genesis" and genesis["seq"] == 0
    brise = T.read(directory / "transcript.jsonl")["lines"]
    assert genesis["recovers"] == "1"
    assert genesis["broken_transcript_sha"] == T.digest_of(brise[-1])
    assert genesis["broken_transcript_lines"] == len(brise)
    assert genesis["broken_transcript_bytes"] == \
        (directory / "transcript.jsonl").stat().st_size
    assert genesis["journal_len_at_open"] == ancre
    assert genesis["journal_sha_at_open"]
    # Les champs ordinaires viennent du genesis BRISÉ, jamais d'un
    # appelant : un appelant pourrait faire passer cette récupération pour
    # celle d'une autre tentative.
    assert genesis["plan_sha256"] == brise[0]["plan_sha256"]
    assert genesis["run"] == brise[0]["run"]


def test_the_incarnation_is_new_and_drawn_never_inherited(rompue):
    """§6.3 — « processus neuf avec une identité d'incarnation aléatoire
    neuve ». Hériter de l'incarnation ferait passer deux processus pour un
    seul, et une horloge d'avant la panne pour une mesure d'après."""
    double, plan, directory, journal = rompue
    anciennes = {l["incarnation"] for l in _lines(directory /
                                                 "transcript.jsonl")}

    REC.recover(directory=directory, journal_path=journal,
                transport=_transport(double), plan=plan, candidate=_label())

    neuves = {l["incarnation"] for l in _recovery_lines(directory)}
    assert neuves and not (neuves & anciennes)


def test_the_journal_prefix_is_read_before_any_call(rompue):
    """§6.3 — « lues AVANT tout appel ». Le test l'exige en faisant bouger
    le journal PENDANT la récupération : si l'ancrage était pris après les
    appels, il porterait l'état d'après la mise à plat, et §6.4 lirait le
    journal que la récupération a elle-même écrit."""
    double, plan, directory, journal = rompue
    avant = Path(journal).stat().st_size

    REC.recover(directory=directory, journal_path=journal,
                transport=_transport(double), plan=plan, candidate=_label())

    genesis = _recovery_lines(directory)[0]
    assert Path(journal).stat().st_size > avant, \
        "la mise à plat n'a rien écrit au journal — le test ne prouve rien"
    assert genesis["journal_len_at_open"] == avant, \
        "l'ancrage porte le journal d'APRÈS les appels"
    assert genesis["journal_len_at_open"] == genesis["journal_len"], \
        "les deux ancrages de la même ligne viennent de deux lectures"


def test_the_closed_schema_is_restored_after_the_recovery_genesis(rompue):
    """La table du genesis est ÉTENDUE le temps d'une ligne, et reprend sa
    forme EXACTE ensuite. Une extension qui resterait ouverte laisserait un
    genesis ordinaire admettre six champs qu'aucun contrat ne lui donne."""
    double, plan, directory, journal = rompue
    avant = tuple(T.OWN["genesis"])

    REC.recover(directory=directory, journal_path=journal,
                transport=_transport(double), plan=plan, candidate=_label())

    assert tuple(T.OWN["genesis"]) == avant
    for champ in REC.RECOVERS:
        assert champ not in T.OWN["genesis"]


# ============================================================================
# LES CINQ BRANCHES NON NOMINALES — aucune n'ouvre quoi que ce soit
# ============================================================================

def test_nothing_to_recover_is_not_run(tmp_path):
    """Branche 1 — répertoire absent ou sans transcript. `NOT_RUN` dit que
    la reprise n'a pas eu lieu, ce qui n'est pas un verdict sur la
    tentative. Le transport vaut `None` : s'il était touché, l'appel
    lèverait, et c'est l'oracle le plus dur qu'on puisse poser ici."""
    rendu = REC.recover(directory=tmp_path / "vide",
                        journal_path=tmp_path / "j.jsonl",
                        transport=None, plan=_plan(), candidate=_label())
    assert rendu["state"] == REC.NOT_RUN
    assert rendu["recovered"] is False


def test_a_settled_attempt_refuses_to_be_recovered(tmp_path):
    """Branche 2 — la chaîne se relit ET se conclut : ce n'est pas une
    rupture. Fabriquer une rupture pour pouvoir la récupérer donnerait un
    second témoin sur une chaîne saine."""
    double, plan = ExchangeDouble(), _plan()
    directory, journal, _t, port, _e, _g = _attempt(tmp_path, double, plan)
    port.snapshot()                       # une lecture, conclue

    verdict = REC.recover(directory=directory, journal_path=journal,
                          transport=_transport(double), plan=plan,
                          candidate=_label())

    assert verdict["state"] == REC.NOT_RUN
    assert not (directory / REC.RECOVERY_TRANSCRIPT).exists(), \
        "une récupération s'est ouverte sur une tentative saine"
    assert double.cancels == [], "des appels sont partis quand même"


def test_a_second_recovery_on_the_same_directory_is_refused(rompue):
    """Branche 3 — un second transcript de récupération ferait deux
    origines pour un même fait. §6.3 en décrit UN par tentative."""
    double, plan, directory, journal = rompue
    REC.recover(directory=directory, journal_path=journal,
                transport=_transport(double), plan=plan, candidate=_label())
    empreinte = (directory / REC.RECOVERY_TRANSCRIPT).read_bytes()
    appels = len(double.bodies)

    second = REC.recover(directory=directory, journal_path=journal,
                         transport=_transport(double), plan=plan,
                         candidate=_label())

    assert second["state"] == REC.NOT_RUN and second["recovered"] is False
    assert (directory / REC.RECOVERY_TRANSCRIPT).read_bytes() == empreinte
    assert len(double.bodies) == appels, \
        "la seconde récupération a émis des appels"


def test_an_unreadable_journal_stops_before_any_call(rompue):
    """Branche 4 — sans ancrage, §6.4 ne pourra JAMAIS tenir plus tard. Une
    récupération qui appellerait quand même serait une exposition sans
    ancre. La doublure est l'oracle : son compteur d'appels ne bouge pas."""
    double, plan, directory, journal = rompue
    with open(journal, "a", encoding="utf-8") as fh:
        fh.write('{"event": "neutra')     # arrêt brutal pendant l'écriture
    appels = len(double.bodies)

    verdict = REC.recover(directory=directory, journal_path=journal,
                          transport=_transport(double), plan=plan,
                          candidate=_label())

    assert verdict["state"] == REC.NOT_RUN
    assert len(double.bodies) == appels, "un appel est parti sans ancrage"
    assert not (directory / REC.RECOVERY_TRANSCRIPT).exists()


def test_no_call_leaves_when_the_process_dies_at_the_opening(rompue):
    """Branche 5, sous la mort du processus. Le harnais tue à la première
    écriture durable : rien n'est ouvert, donc rien ne part."""
    double, plan, directory, journal = rompue
    appels = len(double.bodies)

    with crash_after(0, directory):
        try:
            verdict = REC.recover(directory=directory, journal_path=journal,
                                  transport=_transport(double), plan=plan,
                                  candidate=_label())
        except (SimulatedCrash, ExecutionRefusal):
            verdict = {"state": REC.NOT_RUN, "recovered": False}

    assert verdict["recovered"] is False
    assert len(double.bodies) == appels, \
        "un appel est parti sans que le témoin ait pu ouvrir"


def test_no_call_leaves_when_the_recovery_genesis_cannot_be_written(
        rompue, monkeypatch):
    """Branche 5, sous L'ÉCRITURE IMPOSSIBLE — et c'est le chemin que §6.2
    décrit vraiment.

    Le harnais de panne tue le processus : le flux sort par une exception,
    et la branche « la ligne n'a pas atteint le disque » n'est jamais
    exercée. Ici l'écriture ÉCHOUE et le processus survit — `_write` rend
    `None`, et c'est sur ce `None` que l'ouverture doit refuser. Sans ce
    test, un code qui poursuivrait sur un genesis non écrit passerait au
    vert : la mutation qui retire le garde a survécu jusqu'à ce qu'il
    existe.
    """
    double, plan, directory, journal = rompue
    appels = len(double.bodies)
    vraie = T.write_durably

    def refuse(path, text, *, append=False):
        if Path(path).name == REC.RECOVERY_TRANSCRIPT:
            raise OSError("disque plein")
        return vraie(path, text, append=append)

    monkeypatch.setattr(T, "write_durably", refuse)

    rendu = REC.recover(directory=directory, journal_path=journal,
                        transport=_transport(double), plan=plan,
                        candidate=_label())

    assert rendu["state"] == REC.NOT_RUN and rendu["recovered"] is False
    assert len(double.bodies) == appels, \
        "un appel est parti alors que le témoin n'a pas pu s'ouvrir"
    assert not (directory / REC.RECOVERY_TRANSCRIPT).exists()


# ============================================================================
# §6.3 — CE QUE LA NOUVELLE INCARNATION FAIT, ET ENREGISTRE
# ============================================================================

def test_the_inventory_comes_from_the_journal_by_the_frozen_l2_function(
        rompue):
    """§6.3 *(1)* — l'inventaire se reconstruit du journal, et de lui seul,
    par la fonction L2 gelée. Une seconde définition déclarerait vivant ou
    mort un ordre que L2 classe autrement."""
    double, plan, directory, journal = rompue
    attendu = Safety(Executor(Journal(journal), _transport(double),
                              candidate=_label())).inventory()
    assert attendu, "le montage ne laisse aucun ordre à inventorier"

    verdict = REC.recover(directory=directory, journal_path=journal,
                          transport=_transport(double), plan=plan,
                          candidate=_label())

    du_plan = {i["cloid"] for p in plan for i in p["intentions"]}
    assert verdict["inventory"] == [c for c in attendu if c in du_plan]


def test_the_flatten_is_l2_and_its_calls_land_in_the_recovery_transcript(
        rompue):
    """§6.3 *(2)* — la mise à plat non terminée est exécutée PAR L2, et le
    transcript de récupération enregistre chaque appel et chaque réponse.
    Une seconde mise à plat écrite ici ferait deux protocoles pour la seule
    garantie qui compte."""
    double, plan, directory, journal = rompue
    assert double.resting, "rien ne survit à l'arrêt — le test ne prouve rien"

    REC.recover(directory=directory, journal_path=journal,
                transport=_transport(double), plan=plan, candidate=_label())

    assert double.cancels, "L2 n'a annulé aucun ordre"
    assert not double.resting, "un ordre est resté au carnet"
    assert double.position == 0.0, \
        f"position résiduelle après la reprise : {double.position}"
    evenements = [l["event"] for l in _lines(journal)]
    assert "block" in evenements and "neutralise" in evenements
    verbes = [l.get("verb") for l in _recovery_lines(directory)
              if l.get("kind") == "call"]
    assert "cancel" in verbes, \
        "la neutralisation n'a laissé aucune trace dans la récupération"


def test_the_five_closing_reads_are_recorded(rompue):
    """§6.3 *(3)* — « dans TOUS les cas ». Les cinq lectures de clôture
    sont écrites, chacune sous le verbe que §3.2 lui déclare : sans elles,
    §6.4 n'a rien à lire."""
    double, plan, directory, journal = rompue

    REC.recover(directory=directory, journal_path=journal,
                transport=_transport(double), plan=plan, candidate=_label())

    lignes = _recovery_lines(directory)
    verbes = [l["verb"] for l in lignes if l.get("kind") == "call"]
    for verbe in ("orderStatus", "clearinghouseState", "openOrders",
                  "userFills", "userFillsByTime"):
        assert verbe in verbes, f"lecture de clôture absente : {verbe}"
    du_plan = {i["cloid"] for p in plan for i in p["intentions"]}
    interroges = {l["arguments"].get("cloid") for l in lignes
                  if l.get("kind") == "call" and l["verb"] == "orderStatus"}
    assert du_plan <= interroges, \
        "un `cloid` du plan n'a pas été interrogé à la clôture"




# ============================================================================
# CE QUE LA REPRISE NE FAIT PAS — et c'est une propriété, pas un manque
# ============================================================================

def test_the_recovery_never_concludes_on_its_own(rompue):
    """§6.1 — « toute rupture fait passer en `ARMED` », et seul le lecteur
    de §6.4 peut en sortir.

    Une reprise qui conclurait elle-même serait un témoin qui juge son
    propre témoignage : elle a écrit les lignes qu'elle relirait. Tant que
    §6.4 n'est pas livré, une tentative rompue reste `ARMED` — fermé par
    défaut, jamais vert par absence. Ce test tombe le jour où quelqu'un
    fait rendre un verdict favorable à l'écrivain.
    """
    double, plan, directory, journal = rompue

    rendu = REC.recover(directory=directory, journal_path=journal,
                        transport=_transport(double), plan=plan,
                        candidate=_label())

    assert rendu["state"] == REC.ARMED
    assert rendu["recovered"] is True
    assert rendu["state"] != REC.FLAT_PROVEN
    assert not hasattr(REC, "verdict"), \
        "le lecteur de §6.4 est entré dans cette tranche sans son brief"


def test_the_recovery_transcript_is_a_distinct_file_of_the_same_directory(
        rompue):
    """§6.3 — « fichier distinct, dans le MÊME répertoire de tentative ».
    Le répertoire est ce qui sera publié ; un fichier posé ailleurs
    voyagerait séparément, et la tentative rompue serait publiée sans ce
    qui la referme."""
    double, plan, directory, journal = rompue

    rendu = REC.recover(directory=directory, journal_path=journal,
                        transport=_transport(double), plan=plan,
                        candidate=_label())

    ecrit = Path(rendu["transcript"])
    assert ecrit.parent == Path(directory)
    assert ecrit.name != "transcript.jsonl" and ecrit.is_file()


def test_the_flatten_runs_even_when_the_inventory_is_empty(tmp_path):
    """LA MISE À PLAT EST INCONDITIONNELLE, et l'inventaire vide est
    précisément le cas qui l'exigeait.

    L'inventaire de §2ter.2.6 *(b)* liste les ORDRES potentiellement
    vivants, pas les POSITIONS : un ordre EXÉCUTÉ en sort — il est
    positivement terminal et réconcilié — tout en laissant une position
    ouverte. Une tentative rompue après un fill présentait donc un
    inventaire vide, et la reprise ne neutralisait rien : le lecteur de
    §6.4 relisait ensuite une position résiduelle qu'aucune sortie n'avait
    même tentée.

    Appeler L2 sur un inventaire vide ne coûte que des lectures ; ne pas
    l'appeler coûte l'exposition. Ce test tombe si le garde revient.
    """
    double, plan = ExchangeDouble(), _plan()
    journal = tmp_path / "journal.jsonl"
    Journal(journal).append({"event": "unblock", "candidate": _label()})
    directory = tmp_path / "attempt-1"
    temoin = T.Recorder(directory=directory, code_sha256="a" * 40,
                        plan_sha256="b" * 64, policy_sha256="c" * 64,
                        network="testnet", account=COMPTE, run="testnet-1",
                        attempt="1", journal=journal)
    temoin.call("openOrders", {})          # une question, aucune réponse
    assert REC.broken_measures(directory)["broken"]

    # L'INVENTAIRE EST VIDE PAR CONSTRUCTION : le journal ne porte aucun
    # ordre. C'est le cas d'un ordre déjà exécuté — positivement terminal,
    # donc hors inventaire — qui laisse pourtant une position ouverte.
    garde = Safety(Executor(Journal(journal), _transport(double),
                            candidate=_label()))
    assert garde.inventory() == [], "le montage laisse un ordre à inventorier"
    double.position = 1.0                  # la position que rien ne solde

    REC.recover(directory=directory, journal_path=journal,
                transport=_transport(double), plan=plan, candidate=_label())

    evenements = [l["event"] for l in _lines(journal)]
    assert "block" in evenements, \
        "aucune mise à plat sur inventaire vide : le coupe-circuit n'a même " \
        "pas été armé alors qu'une position était ouverte"
    # ET L'EFFET, pas seulement sa trace : la position est soldée, et la
    # sortie reduce-only a bien été ENREGISTRÉE. Sans ces deux-là, une
    # régression de `flatten()` qui ne fermerait plus rien resterait verte.
    assert double.position == 0.0, \
        f"position résiduelle après la reprise : {double.position}"
    # LA SORTIE DE L2 EST UN ORDRE AU MARCHÉ, dimensionné par la position
    # relue : la doublure l'enregistre donc dans `markets`, pas `orders`.
    sorties = [o for o in double.markets if o.get("reduce_only")]
    assert sorties, "aucune sortie reduce-only enregistrée"
