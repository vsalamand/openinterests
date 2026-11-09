"""LE LECTEUR DE POSITION NULLE PROUVÉE — §6.4, et il ne lit que des octets.

Contrat de preuve L3 v1.2 consolidé **§6.4** et **§5.6**, borné par
l'**addendum 1.5** (`a7849983…`) qui définit l'identité engagée. Unité C,
deuxième morceau ; brief
`docs/history/tranches/2026-09-09-lecteur-position-nulle-prouvee.md`.

`recovery.recover` rend `ARMED` en toutes circonstances : §6.1 met toute
rupture en `ARMED`, et une reprise qui conclurait elle-même relirait les
lignes qu'elle vient d'écrire. Seul ce lecteur peut en sortir.

IL EST PUR, ET FERMÉ PAR DÉFAUT. Aucun appel, aucune écriture, aucune
mémoire entre deux appels : deux lectures des mêmes octets s'accordent,
donc un tiers peut refaire le verdict sans rejouer la campagne. `ARMED` est
le départ ; il faut TOUTES les conditions pour en sortir, et chaque refus
NOMME ce qui manque. `UNKNOWN` n'est jamais `FLAT`.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from . import recovery, transcript
from .execution import (TERMINAL_STATUS, ExecutionRefusal, Journal,
                        classify_status, fill_window_start, historical_fill,
                        read_oid)

#: §6.1 — repris de `recovery`, jamais redéclarés : deux tables d'états
#: divergeraient.
ARMED, FLAT_PROVEN = recovery.ARMED, recovery.FLAT_PROVEN
BLOCK_TERMINAL = recovery.BLOCK_TERMINAL

#: §6.3 *(3)* — les cinq catégories de clôture. Une catégorie absente rend
#: le transcript incomplet, et §6.4 ne conclut pas dessus.
CLOSING = ("orderStatus", "clearinghouseState", "openOrders", "userFills",
           "userFillsByTime")


def engaged_identities(directory) -> set:
    """Les identités ENGAGÉES de la tentative rompue (addendum 1.5, §1).

    Deux conditions CUMULATIVES sur la chaîne valide du transcript brisé :
    une ligne `plan` déclare le `cloid`, ET une ligne `call place` le porte.
    Sans `call place`, l'identité est « jamais engagée » — aucune exposition
    créée, et en exiger la preuve de mort rendrait toute tentative
    interrompue non probante à jamais.

    ET LA SORTIE QUE L2 MINTE (addendum 1.8 §2) : un `call place` de sortie
    hors plan est engagé sans ligne `plan` — le plan ne peut pas la
    déclarer, son identité porte l'instant du blocage."""
    return _engaged(_broken_lines(directory))[0]


def _broken_lines(directory) -> list:
    """Les lignes du transcript brisé qui chaînent : une troncature laisse
    un préfixe lisible, et ce préfixe EST la chaîne valide."""
    chemin = Path(directory) / "transcript.jsonl"
    if not chemin.is_file():
        return []
    lignes = transcript.read(chemin)["lines"]
    return lignes if transcript._chain_holds(lignes) else []


def _engaged(lignes) -> tuple:
    """Les identités engagées, et la raison d'incohérence s'il y en a une.

    Une OUVERTURE sans ligne `plan` ANTÉRIEURE la déclarant rend le
    transcript incohérent (addendum 1.5, §2) : le pilote écrit son `plan`
    avant d'ouvrir, donc une telle trace est corrompue ou falsifiée. Une
    SORTIE hors plan n'est pas ce cas : c'est celle que L2 minte à la mise à
    plat, que le port laisse partir (contrat 1.2 §6.2) et que le plan ne
    peut pas déclarer — engagée, son sort se lit comme celui de toute
    autre (addendum 1.8 §2)."""
    declarees, engagees = set(), set()
    for ligne in lignes:
        if ligne.get("kind") == "plan":
            declarees |= {i.get("cloid")
                          for i in ligne.get("intentions") or []}
        elif ligne.get("kind") == "call" and ligne.get("verb") == "place":
            cloid = (ligne.get("arguments") or {}).get("cloid")
            if cloid not in declarees and not recovery.is_an_exit(ligne):
                return set(), (
                    f"transcript incohérent : `call place` sur {cloid} sans "
                    f"ligne `plan` antérieure qui le déclare")
            engagees.add(cloid)
    return engagees, None


class _Prefix:
    """Le journal TEL QUE LA PANNE L'A LAISSÉ — pour que l'inventaire se
    calcule par la fonction L2 GELÉE sur le préfixe lié."""

    def __init__(self, path, lines):
        self.path, self._lines = Path(path), list(lines)

    def read(self) -> list:
        return list(self._lines)


def verdict(*, directory, journal_path, plan, probes_left=0,
            candidate="recovery") -> dict:
    """§6.4 — position nulle prouvée, ou ce qui manque pour l'établir."""
    def ouvert(pourquoi):
        return {"state": ARMED if probes_left > 0 else BLOCK_TERMINAL,
                "why": pourquoi}

    directory = Path(directory)
    chemin = directory / recovery.RECOVERY_TRANSCRIPT
    if not chemin.is_file():
        return ouvert(f"aucun transcript de récupération en {chemin}")
    etat = transcript.read(chemin)
    if not etat["chain"]:
        return ouvert("la chaîne du transcript de récupération ne se relit "
                      "pas — la reprise a rompu à son tour")
    lignes, genesis = etat["lines"], etat["lines"][0]

    brises = _broken_lines(directory)
    engagees, incoherent = _engaged(brises)
    if incoherent:
        return ouvert(incoherent)

    # (1) L'ANCRAGE — sans lui le verdict jugerait peut-être le journal
    # qu'a écrit la reprise elle-même.
    try:
        brut = Path(journal_path).read_bytes()
        prefixe = brut[:genesis.get("journal_len_at_open", 0)]
        if hashlib.sha256(prefixe).hexdigest() != genesis.get(
                "journal_sha_at_open"):
            return ouvert("ancrage incohérent : le préfixe du journal ne "
                          "retrouve pas `journal_sha_at_open`")
        au_gel = [json.loads(l) for l in prefixe.decode("utf-8").splitlines()
                  if l.strip()]
        entier = Journal(journal_path).read()
    except (OSError, ExecutionRefusal, UnicodeDecodeError, ValueError) as exc:
        return ouvert(f"journal illisible : {exc}")

    # (2) LE JOURNAL LIÉ — l'inventaire L2 reste l'autorité pour la
    # neutralisation, et l'addendum 1.5 ne le borne pas.
    if not any(l.get("event") == "block" for l in entier):
        return ouvert("aucune ligne `block` au journal lié")
    neutralises = {l.get("cloid") for l in entier
                   if l.get("event") == "neutralise"}
    manque = [c for c in recovery._inventory(
        _Prefix(journal_path, au_gel), plan, candidate)
        if c not in neutralises]
    if manque:
        return ouvert(f"aucune ligne `neutralise` pour {sorted(manque)}")

    # (3) LES LECTURES QUI PROUVENT SONT POSTÉRIEURES à la dernière
    # neutralisation : une lecture antérieure décrit l'exchange d'avant.
    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    borne = max((l["seq"] for l in lignes
                 if _verb_of(l, appels) == "cancel"), default=-1)
    for verbe in CLOSING:
        # LA DERNIÈRE LECTURE DÉCIDE, établissante ou non : se rabattre sur
        # une antérieure écarterait l'observation la plus récente parce
        # qu'elle déplaît, et prouverait sur une vue périmée.
        vues = [l for l in lignes
                if l.get("kind") in ("answer", "no_answer")
                and l["seq"] > borne and _verb_of(l, appels) == verbe]
        if not vues or not _establishes(vues[-1]):
            return ouvert(f"lecture de clôture absente ou non conclusive "
                          f"après la neutralisation : {verbe}")

    # (4) PAR IDENTITÉ ENGAGÉE — et uniquement pour celles-ci (addendum
    # 1.5). Un `unknownOid` sur une identité jamais engagée est attendu.
    # LES SORTIES QUE LA REPRISE A MINTÉES EN SONT (addendum 1.8 §2) : leur
    # `oid` relu attribue leurs fills et les soumet au contrôle des ordres
    # encore ouverts — sinon la reprise qui solde une position réelle
    # laissait un orphelin, et `FLAT_PROVEN` était inatteignable dès
    # qu'une position existait.
    # UN REJET POSITIF RELU DANS LA CHAÎNE ROMPUE RÈGLE L'IDENTITÉ (§2ter.4.2,
    # addendum 1.8 §2) : l'exchange a dit qu'il n'a rien pris, l'ordre n'a
    # jamais existé et `orderStatus` ne le retrouvera jamais. L'exiger
    # terminal ferait bloquer à jamais toute tentative où une entrée a été
    # rejetée avant la rupture — ce que le pilote R7 tolère et poursuit.
    reglees = _positively_rejected(brises)
    oids = set()
    for cloid in sorted((engagees | recovery.exit_identities(lignes))
                        - reglees):
        oid = _terminal_oid(lignes, appels, cloid, borne)
        if oid is None:
            return ouvert(f"aucun statut terminal portant un `oid` relu "
                          f"pour l'identité engagée {cloid}")
        oids.add(oid)

    manquant = _positions_flat(
        lignes, appels, borne,
        {i["coin"] for step in plan for i in step["intentions"]})
    if manquant is not None:
        return ouvert(manquant)

    ouverts = _answers(lignes, appels, "openOrders", borne)[-1]["body"]
    restants = sorted(o for o in (read_oid(r.get("oid")) for r in ouverts
                                  if isinstance(r, dict)) if o in oids)
    if restants:
        return ouvert(f"des ordres du plan sont encore ouverts : {restants}")

    # LES IDENTITÉS DURABLES ANTÉRIEURES À LA TENTATIVE (mandat Vincent du
    # 2026-09-21) : les accusés `cloid ↔ oid` du PRÉFIXE que la genèse
    # ancre. Un run qui prolonge le journal d'une campagne antérieure y
    # trouve les identités de ses fills : attribués, comptés, jamais
    # reclassés. Ce que personne n'a accusé reste orphelin.
    anterieurs = {oid for oid in (read_oid(l.get("oid")) for l in au_gel
                                  if l.get("event") == "ack")
                  if oid is not None}
    orphelin, historiques, attribues = _orphans(
        lignes, appels, borne, oids, anterieurs, fill_window_start(entier))
    if orphelin is not None:
        return ouvert(orphelin)
    return {"state": FLAT_PROVEN, "why": None,
            "historical_fills": historiques, "prior_fills": attribues}


def _verb_of(line, appels) -> "str | None":
    """Le verbe d'une ligne : le sien, ou celui de sa question."""
    if line.get("kind") == "call":
        return line.get("verb")
    if line.get("kind") in ("answer", "no_answer"):
        return (appels.get(line.get("call_seq")) or {}).get("verb")
    return None


def _establishes(ligne) -> bool:
    """Cette lecture ÉTABLIT-ELLE quelque chose ?

    Ce n'est PAS `transcript.conclusive` — le défaut qui a failli passer.
    `conclusive` juge si un ACCUSÉ autorise à rouvrir une exposition et
    exige l'enveloppe SDK `status: "ok"` ; une lecture normalisée par les
    lecteurs gelés ne la porte pas (`orderStatus` rend `{outcome, status,
    oid}`, `openOrders` une liste). L'y soumettre déclarerait TOUTE lecture
    de clôture non concluante, et rien ne pourrait jamais prouver.

    Vérifié : capture déclarée, corps conforme à son empreinte (§3.4 —
    sinon un corps réécrit après coup passerait), fait exploitable. Une
    liste vide EST une lecture : « aucun ordre ouvert » est un fait."""
    if ligne.get("capture") not in transcript.CAPTURES:
        return False
    corps = ligne.get("body")
    if ligne.get("body_sha256") != transcript.digest_of(corps):
        return False
    return (isinstance(corps, list)
            or (isinstance(corps, dict)
                and corps.get("outcome") == "accepted"))


def _answers(lignes, appels, verbe, borne) -> list:
    """Les réponses ÉTABLISSANTES à ce verbe, après la borne."""
    return [l for l in lignes
            if l.get("kind") == "answer" and l["seq"] > borne
            and _verb_of(l, appels) == verbe and _establishes(l)]


def _terminal_oid(lignes, appels, cloid, borne) -> "int | None":
    """Une `answer orderStatus` de classe terminale PORTANT un `oid`.
    `unknownOid` rend `oid` nul et se classe absent : « ordre absent »
    n'est pas « ordre qui n'a jamais existé »."""
    for ligne in _answers(lignes, appels, "orderStatus", borne):
        question = appels.get(ligne.get("call_seq")) or {}
        if (question.get("arguments") or {}).get("cloid") != cloid:
            continue
        corps = ligne.get("body")
        if not isinstance(corps, dict) or corps.get("outcome") != "accepted":
            continue
        oid = read_oid(corps.get("oid"))
        if oid is not None and classify_status(
                corps.get("status")) in TERMINAL_STATUS:
            return oid
    return None


def _positively_rejected(lignes) -> set:
    """Les `cloid` dont le `call place` a reçu, dans la même chaîne, une
    `answer` conforme à son empreinte et de classe `rejected` : un fait
    d'origine exchange, lu, jamais supposé. Un `oid` nul n'attribue rien,
    et rien n'est à attribuer — aucun fill ne naît d'un ordre refusé."""
    appels = {l["seq"]: l for l in lignes if l.get("kind") == "call"}
    out = set()
    for ligne in lignes:
        if ligne.get("kind") != "answer":
            continue
        question = appels.get(ligne.get("call_seq")) or {}
        corps = ligne.get("body")
        if (question.get("verb") == "place"
                and ligne.get("capture") in transcript.CAPTURES
                and ligne.get("body_sha256") == transcript.digest_of(corps)
                and isinstance(corps, dict)
                and corps.get("outcome") == "rejected"):
            out.add((question.get("arguments") or {}).get("cloid"))
    return out


def _positions_flat(lignes, appels, borne, coins) -> "str | None":
    """Position nulle sur chaque coin du plan, et ce qu'il faut sinon.

    La DERNIÈRE lecture décide : le contrat admet qu'une position relue non
    nulle ait été soldée, mais la sortie doit être ÉTABLIE entre les deux
    lectures — sinon elle n'a pas été soldée, elle a été perdue de vue."""
    vues = _answers(lignes, appels, "clearinghouseState", borne)
    dernier = vues[-1]["body"]
    if not isinstance(dernier, dict) or dernier.get("outcome") != "accepted":
        return "la lecture d'état de clôture n'établit rien"
    encore = [p for p in dernier.get("positions") or []
              if isinstance(p, dict) and p.get("coin") in coins]
    if encore:
        return f"position non nulle relue à la clôture : {encore}"
    premier = vues[0]["body"]
    avait = isinstance(premier, dict) and [
        p for p in premier.get("positions") or []
        if isinstance(p, dict) and p.get("coin") in coins]
    if avait and not any(
            _establishes(l) and _is_reduce_only(appels.get(l.get("call_seq")))
            for l in lignes
            if l.get("kind") == "answer"
            and vues[0]["seq"] < l["seq"] < vues[-1]["seq"]):
        return ("une position relue non nulle a disparu sans sortie "
                "reduce-only ÉTABLIE entre les deux lectures")
    return None


def _is_reduce_only(question) -> bool:
    """EFFET, PAS INVOCATION : chercher la seule ligne `call` laisserait
    passer une sortie reduce-only REJETÉE — le sort de la position resterait
    inconnu, et le lecteur conclurait sur une exposition peut-être vivante.
    Partout ailleurs ici, une conclusion exige une `answer` établissante.
    Le prédicat de sortie est celui de `recovery`, lu sur ce que le port
    écrit : une seconde lecture des mêmes arguments divergerait."""
    return recovery.is_an_exit(question)


def _orphans(lignes, appels, borne, oids, anterieurs, start) -> tuple:
    """§5.6, révision R9 — un fill dont l'`oid` n'est attribué à aucune
    identité interdit PASS à la campagne entière, sauf s'il est antérieur à
    la fenêtre du NOYAU (`start` = `T0 − Δ`, première ligne du journal) :
    historique, compté, jamais assimilé, jamais bloquant. Une date
    illisible n'est jamais historique. Un fill d'une identité durable
    antérieure à la tentative (`anterieurs`) est attribué et compté à part.
    Rend `(motif ou None, historiques, attribués aux antérieurs)`, comptés
    en fills DISTINCTS — `(oid, tid, time)` : les deux verbes et chaque
    relecture rendent les mêmes lignes, et les compter à chaque lecture
    publierait un nombre qui ne correspond à aucun fill.
    """
    historiques, attribues = set(), set()
    for verbe in ("userFills", "userFillsByTime"):
        for ligne in _answers(lignes, appels, verbe, borne):
            for fill in ligne.get("body") or []:
                fill = fill if isinstance(fill, dict) else {}
                if read_oid(fill.get("oid")) in oids:
                    continue
                cle = (fill.get("oid"), fill.get("tid"), fill.get("time"))
                if read_oid(fill.get("oid")) in anterieurs:
                    attribues.add(cle)
                    continue
                if historical_fill(fill.get("time"), start):
                    historiques.add(cle)
                    continue
                return (f"fill orphelin dans la fenêtre du run, ou sans date "
                        f"lisible : `oid` {fill.get('oid')} attribué à "
                        f"aucune identité (§5.6, révision R9)",
                        len(historiques), len(attribues))
    return None, len(historiques), len(attribues)
