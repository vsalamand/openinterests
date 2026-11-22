"""DÉROULER UN RUN DU CANARY ET EN RENDRE COMPTE.

`MACHINE-V2.md` §2quater.2 points 2, 6 et 7 ; briefs
`docs/tranches/2026-09-18-lire-les-constats-du-journal.md` (les lecteurs)
et `docs/tranches/2026-09-18-derouler-un-run-sous-garde.md` (le déroulé).

UNE SÉQUENCE, TOUJOURS TERMINÉE
--------------------------------
Ouvrir, entrer, sortir, mettre à plat — même à inventaire vide —, lire deux
fois, compter, puis juger et publier. Un run arrêté avant son premier ordre
se met à plat et publie aussi son rapport : une preuve absente se publie,
elle ne disparaît pas.

LES CONSTATS SE LISENT, ILS NE SE DÉCLARENT PAS
------------------------------------------------
C4 et C5 viennent du journal d'exécution (intention avant accusé, accusé
avec `oid`) ; C6, C7 et C8 des issues notées au journal d'acceptation ;
C9 et C10 des lectures finales et des comptes ; C11 de la forme du journal
(armé en tête, un désarmement d'opérateur à son nom, armé en fin) ; C12 des
ordres journalisés (instrument, taille, nombre d'ouvertures). Un chemin non
parcouru est dit « non exercé ». L'exécution se juge sur les issues et les
lectures ; indéterminée, elle rend C9 inconnu.

AUCUN ÉCHEC SILENCIEUX
----------------------
Un constat qui n'est pas établi porte la cause notée au journal ; une
entrée qui lève est notée, puis la séquence terminale suit quand même et
le run se juge NON TERMINÉ.

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il ne désarme rien, n'approuve rien, ne publie aucun message et n'écrit ni
`PILOTAGE.md` ni la PR — C14 le dit dans sa preuve.
"""
from __future__ import annotations

import hashlib
import time
from datetime import datetime, timezone

from ..execution import ExecutionRefusal, Journal
from . import registry
from .canary_entry import EcrivainCanary, entrer
from .canary_exit import comptabilite, deux_lectures, mettre_a_plat, sortir
from .canary_report import (CONTREDIT, ETABLI, INCONNU, NON_ETABLI, constat,
                            execution_etablie, juger, publier, rapport)
from .canary_run import (ACCEPTATION, DECISIONS, INTENTIONS, segment,
                         valeur_du_compte)
from .rendering import FORMAT_UTC

RAPPORT = "CANARY-REPORT.json"


def _non_exerce(preuve):
    return constat(NON_ETABLI, preuve, exerce=False)


def _notes(run, evenement) -> list:
    return [l for l in registry.read(run.repertoire / ACCEPTATION)["lines"]
            if l.get("event") == evenement]


def constats_du_journal(run) -> dict:
    """C4, C5, C11 et C12, lus sur le SEGMENT du run dans le journal
    d'exécution (le journal peut prolonger celui d'une campagne antérieure
    du même compte)."""
    lignes = segment(Journal(run.journal_path).read(),
                     run.plan["strategy_id"])
    cibles = [l for l in lignes if l.get("event") == "target"]
    vus, avant = set(), True
    for ligne in lignes:
        if ligne.get("event") == "target":
            vus.add(ligne["cloid"])
        elif ligne.get("event") == "ack" and ligne["cloid"] not in vus:
            avant = False
    faits = {}
    faits["C4"] = (_non_exerce("aucune intention envoyée") if not cibles
                   else constat(ETABLI if avant else CONTREDIT,
                                f"{len(cibles)} intentions, chacune avant "
                                f"son accusé" if avant
                                else "un accusé précède son intention"))
    accuses = [l for l in lignes if l.get("event") == "ack"]
    faits["C5"] = (constat(ETABLI, f"{len(accuses)} associations cloid ↔ oid")
                   if accuses else _non_exerce("aucun accusé avec oid"))
    deblocages = [l for l in lignes if l.get("event") == "unblock"]
    bascules = [l["event"] for l in lignes
                if l.get("event") in ("block", "unblock")]
    forme = (lignes and lignes[0].get("event") == "block"
             and bascules[-1] == "block" and len(deblocages) == 1
             and deblocages[0].get("run") == run.plan["run"])
    faits["C11"] = constat(ETABLI if forme else CONTREDIT,
                           "armé en tête, un désarmement d'opérateur, réarmé"
                           if forme else f"forme du journal : "
                           f"{[l.get('event') for l in lignes]}")
    ouvertures = [c for c in cibles if c.get("intent") == "open"]
    hors_plan = [c["cloid"] for c in cibles
                 if c.get("coin") != run.plan["instrument"]
                 or c.get("qty", 0) > float(run.plan["quantity"]) + 1e-12]
    if hors_plan or len(ouvertures) > run.plan["openings_max"]:
        faits["C12"] = constat(CONTREDIT, f"hors plan : {hors_plan}, "
                                          f"{len(ouvertures)} ouvertures")
    else:
        #: C12 EST REQUIS MÊME SANS EXÉCUTION (§2quater.2.7, table des
        #: verdicts) : sa preuve est « compteur du transport = ordres du
        #: plan ». Zéro ordre journalisé SATISFAIT ce compte — le dire
        #: « non exercé » rendrait NON TERMINÉ tout run NON OUVERT, que la
        #: spec gelée prévoit explicitement.
        faits["C12"] = constat(ETABLI, f"{len(cibles)} ordres journalisés, "
                                       f"aucun hors plan, "
                                       f"{len(ouvertures)} ouvertures sur "
                                       f"{run.plan['openings_max']}")
    return faits


def _issues(run, comptes) -> list:
    """Chaque intention consommée : son issue, son `oid`, ses fills."""
    lignes = registry.read(run.repertoire / INTENTIONS)["lines"]
    oids = {l["cloid"]: l["oid"] for l in Journal(run.journal_path).read()
            if l.get("event") == "ack"}
    tailles = {}
    for f in comptes["fills"] or ():
        tailles[f["oid"]] = tailles.get(f["oid"], 0) + f["sz"]
    issues = []
    for consommee in (l for l in lignes if l.get("event") == "consommée"):
        fin = next((l for l in lignes if l.get("event") == "issue" and
                    l["intention_id"] == consommee["intention_id"]), {})
        oid = oids.get(consommee["cloid"])
        issues.append({"issue": fin.get("issue"), "oid": oid,
                       "fills": tailles.get(oid, 0) if comptes["fills"]
                       is not None else None})
    return issues


def _compter(run) -> dict:
    intentions = registry.read(run.repertoire / INTENTIONS)["lines"]
    decisions = registry.read(run.repertoire / DECISIONS)["lines"]
    issues = [l for l in intentions if l.get("event") == "issue"]
    return {"proposees": sum(l["event"] == "proposée" for l in intentions),
            "decidees": sum(l["event"] in ("approuvée", "refusée")
                            for l in decisions),
            "consommees": sum(l["event"] == "consommée" for l in intentions),
            "non_envoyees_prouvees": sum(l.get("issue") == "non_envoyée"
                                         for l in issues),
            "rejetees": sum(l.get("issue") == "closed rejected"
                            for l in issues)}


#: Ce qu'une étape terminale ratée rend INCONNU. Une panne n'efface pas un
#: critère : elle le rend inconnu, avec sa cause.
CRITERE_DE_L_ETAPE = {"ouvrir": "C1", "entrée": "C9", "sortir": "C7",
                      "mettre_a_plat": "C8",
                      "deux_lectures": "C9", "comptabilite": "C10"}

#: Ce qu'une étape ratée laisse à l'étape suivante : de quoi juger, jamais
#: de quoi croire que tout s'est bien passé.
VIDE = {
    "mettre_a_plat": {"rapport": {"flat": False, "state": "inconnu",
                                  "outstanding": []},
                      "stops_annules": [], "echecs": []},
    "deux_lectures": {"lectures": [], "constat": constat(
        INCONNU, "lectures finales non exécutées")},
    "comptabilite": {"constat": constat(INCONNU, "comptes non exécutés"),
                     "fills": None, "frais": None, "funding": None,
                     "pnl_net": None, "avant": None, "apres": None},
}


def _cause(nom, exc) -> str:
    """LA cause d'un incident, sous une seule forme : l'étape, le type,
    le message — que l'incident soit rattrapé ou re-levé."""
    return f"{nom} : {type(exc).__name__}: {exc}"


def etape(run, nom, faire, defaut=None, propager=()) -> tuple:
    """`(valeur, incident)` — UNE TRANSITION TERMINALE GARDÉE.

    Ce qui lève ici ne peut pas emporter la fin du run : l'incident est
    noté avec son étape et sa cause, la valeur de repli laisse de quoi
    juger, et la séquence continue jusqu'au rapport.

    `propager` nomme les refus qui NE SONT PAS des incidents : un GO
    refusé ne publie rien (§2quater.2.7), son refus remonte tel quel.

    LIMITE NOMMÉE : l'incident se note dans le journal d'acceptation. Une
    panne de CE journal ne peut donc pas y être notée — elle sort d'ici
    sans incident, et seul `run.fermer()` la couvre.
    """
    try:
        return faire(), None
    except propager:
        raise
    except Exception as exc:                            # noqa: BLE001
        incident = _cause(nom, exc)
        run._noter("incident_du_deroule", etape=nom, cause=incident)
        return defaut, incident


def rendre_compte(run, *, lectures, comptes, sortie, plat,
                  incidents=None) -> dict:
    """Juger le run sur ses constats et publier `CANARY-REPORT.json`."""
    incidents = dict(incidents or {})
    faits = {**constats_du_journal(run), **run.constats}
    issues = _issues(run, comptes)
    execution = execution_etablie(issues, lectures["lectures"])
    fins = _notes(run, "fin_de_fiche") + _notes(run, "fin_de_proposition")
    #: LES CAUSES DES FINS NON NOMINALES, telles qu'elles ont été écrites :
    #: un accusé n'en est pas une, un envoi qui n'accuse pas en est une.
    arrets = [n["cause"] for n in fins
              if n["fin"] in ("protection", "imprévue")
              or (n["fin"] == "envoi" and n.get("issue") != "ack")]
    entre = any(n.get("issue") == "ack" for n in fins)
    if not entre:
        faits.setdefault("C6", _non_exerce("aucune exécution à protéger"))
        faits.setdefault("C7", _non_exerce("aucune position à fermer"))
    else:
        faits["C6"] = (constat(ETABLI, "stop accepté après le fill")
                       if any(n["fin"] == "protégée" for n in fins)
                       else constat(CONTREDIT, f"protection non établie : "
                                               f"{arrets}"))
        faits["C7"] = (constat(ETABLI, "sortie reduce-only acceptée")
                       if sortie and sortie["outcome"] == "accepted"
                       else constat(NON_ETABLI, "sortie non établie : "
                                    + (sortie["outcome"] + (
                                        f" — {sortie['why']}"
                                        if sortie.get("why") else "")
                                       if sortie else "aucune sortie tentée")))
    faits["C8"] = (constat(ETABLI, f"mise à plat terminale, stops annulés "
                                   f"{plat['stops_annules']}")
                   if plat["rapport"]["flat"] else
                   constat(INCONNU, f"mise à plat non établie : "
                                    f"{plat['rapport']['state']} ; "
                                    f"{plat['echecs']}"))
    faits["C9"] = lectures["constat"]
    if execution is None:
        faits["C9"] = constat(INCONNU, f"exécution indéterminée : {issues}")
    faits["C10"] = comptes["constat"]
    #: CHAQUE INCIDENT REND SON CRITÈRE INCONNU, avec SA cause — et la
    #: PREMIÈRE cause d'un critère n'est pas écrasée par une panne plus
    #: tardive : c'est elle qui explique la suite.
    #: LA PREMIÈRE CAUSE TIENT : deux étapes peuvent viser le MÊME critère
    #: — l'entrée et les lectures finales rendent toutes deux C9 inconnu —
    #: et c'est la première qui explique la suite.
    touches = set()
    for nom, cause in incidents.items():
        critere = CRITERE_DE_L_ETAPE[nom]
        if critere not in touches:
            faits[critere] = constat(INCONNU, cause)
            touches.add(critere)
    chemin = run.repertoire / RAPPORT
    #: C14 SE POSE AVANT L'ACTE QU'IL DÉCRIT : la publication suit ce
    #: jugement immédiatement, et si elle lève aucun fichier n'existe —
    #: aucune ligne n'atteste la publication, le fichier seul l'atteste.
    faits["C14"] = constat(ETABLI, f"rapport écrit en {chemin} par la "
                                   f"publication qui suit ce jugement ; "
                                   f"si elle lève, aucun fichier ; "
                                   f"PILOTAGE.md et PR à la charge de "
                                   f"l'opérateur")
    jugement = juger(faits, execution=execution is not False)
    temps = sorted(f["time"] for f in comptes["fills"] or ())
    pnl = comptes["pnl_net"]
    document = rapport(
        run=run.plan["run"], network=run.plan["network"],
        plan_sha256=registry.read(run.repertoire / ACCEPTATION)["lines"][0][
            "plan_sha256"],
        journal_sha256=hashlib.sha256(
            (run.repertoire / ACCEPTATION).read_bytes()).hexdigest(),
        jugement=jugement, intentions=_compter(run),
        premier_fill=(datetime.fromtimestamp(temps[0] / 1000, tz=timezone.utc)
                      .strftime(FORMAT_UTC) if temps
                      else ("inconnu" if execution is not False else None)),
        metrique_7={
            "capital_depose": run.go["go"]["deposit_amount"] if run.go
            else None,
            "frais": comptes["frais"], "funding": comptes["funding"],
            "pnl_net": pnl, "perte_max": None if pnl is None
            else max(0.0, -pnl),
            "duree_exposition_s": (temps[-1] - temps[0]) / 1000
            if temps else None,
            "couts_transfert": None})
    publier(chemin, document)
    run._noter("rapport", sha256=document["sha256"],
               verdict=document["verdict"])
    return document


def _entrer_sous_garde(run, garde, *, annoncer, emettre, pause,
                       cadence_s) -> dict:
    """L'entrée, écrivain compris : ce qui lève est un incident, pas une
    fin de run. L'écrivain est fermé s'il a été construit.

    `emettre` est une FABRIQUE `ecrivain -> émetteur` : l'émetteur Telegram
    ne peut se construire qu'après l'écrivain, sur lui, sans second verrou.
    """
    ecrivain = None

    def faire():
        nonlocal ecrivain
        ecrivain = EcrivainCanary(run)
        emetteur = emettre(ecrivain) if emettre is not None else None
        return entrer(run, ecrivain, annoncer=annoncer, emetteur=emetteur,
                      pause=pause, cadence_s=cadence_s)
    try:
        return garde("entrée", faire, {})
    finally:
        if ecrivain is not None:
            ecrivain.close()


def derouler(run, *, annoncer=None, emettre=None, pause=time.sleep,
             cadence_s=60.0, ecart_s=5.0) -> dict:
    """Le run entier, du constat du désarmement au rapport publié.

    LA SÉQUENCE TERMINALE EST GARDÉE DE BOUT EN BOUT : entrée, sortie,
    mise à plat, lectures, comptes — chacune une transition qui rend sa
    valeur et son incident. Aucune panne n'emporte la fin du run : le
    rapport est publié, dégradé s'il le faut, et `run.fermer()` couvre
    toute la séquence, publication comprise.
    """
    incidents = {}

    def garde(nom, faire, defaut=None, propager=()):
        valeur, incident = etape(run, nom, faire, defaut, propager=propager)
        if incident is not None:
            incidents[nom] = incident
        return valeur

    try:
        debut_ms = int(run._now() * 1000)
        #: LA RÉFÉRENCE DES COMPTES EST UNE LECTURE, pas le solde attendu
        #: du GO : un écart de dépôt appartient à C3, pas à C10. Lecture
        #: TOTALE, hors garde : `valeur_du_compte` ne lève jamais, il rend
        #: `None`, et ce sont les comptes qui nomment l'absence (« solde de
        #: référence illisible »), sur C10.
        solde_initial = valeur_du_compte(run._transport)
        #: L'OUVERTURE EST GARDÉE, SAUF SUR UN REFUS : un GO refusé ne
        #: publie rien, la spec gelée le dit, et son refus remonte ; une
        #: PANNE à l'ouverture, elle, est un incident comme les autres —
        #: le run publie son rapport dégradé plutôt que de fermer en
        #: silence sans preuve.
        ouvert = garde("ouvrir", run.ouvrir, {"ouvert": False},
                       propager=ExecutionRefusal)
        sortie, entree = None, {}
        if ouvert["ouvert"]:
            entree = _entrer_sous_garde(run, garde, annoncer=annoncer,
                                        emettre=emettre,
                                        pause=pause, cadence_s=cadence_s)
            if entree.get("protege"):
                sortie = garde("sortir", lambda: sortir(run, 1))
        plat = garde("mettre_a_plat",
                     lambda: mettre_a_plat(run, f"fin du canary "
                                                f"{run.plan['run']}"),
                     VIDE["mettre_a_plat"])
        lectures = garde("deux_lectures",
                         lambda: deux_lectures(run, ecart_s=ecart_s,
                                               pause=pause),
                         VIDE["deux_lectures"])
        comptes = garde("comptabilite",
                        lambda: comptabilite(run, solde_avant=solde_initial,
                                             debut_ms=debut_ms),
                        VIDE["comptabilite"])
        try:
            return rendre_compte(run, lectures=lectures, comptes=comptes,
                                 sortie=sortie, plat=plat,
                                 incidents=incidents)
        except Exception as exc:                        # noqa: BLE001
            #: LE RAPPORT EST LA DERNIÈRE PREUVE : si le jugement, la
            #: lecture des journaux ou la publication lèvent, l'incident
            #: est noté et l'exception remonte — rien ne prétend qu'un run
            #: s'est terminé sans rapport. SECONDE FAÇON D'ATTRAPER, et la
            #: seule : `etape` rattrape pour continuer, ici on note pour
            #: re-lever ; la cause a la même forme, par `_cause`.
            run._noter("incident_du_deroule", etape="rendre_compte",
                       cause=_cause("rendre_compte", exc))
            raise
    finally:
        run.fermer()
