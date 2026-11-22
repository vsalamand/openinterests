"""PROPOSER L'ENTRÉE DU CANARY, L'ENVOYER APPROUVÉE, ET LA PROTÉGER.

`MACHINE-V2.md` §2quater.2 point 2, §2quinquies.2 et .4, critères C4 et
C5 ; brief `docs/tranches/2026-09-17-envoyer-l-entree-approuvee-et-la-proteger.md`.

UNE FIN, UNE CAUSE, UNE SEULE ORIGINE
--------------------------------------
Chaque fin — accord, refus, expiration, attente, marque, fiche, annonce,
garde, budget, envoi, protection — produit SA cause à l'instant de sa
transition. `_fin`
l'écrit au journal d'acceptation et la rend au résultat SANS la
recalculer : le point d'écriture ne recompose jamais une cause, sans quoi
le journal peut mentir là où il est seul à être relu (§2quater.2.7).

DES LECTEURS TOTAUX, LIVRÉS AVANT
-----------------------------------
`taux_stop`, `lire_marque` et `fiche_du_canary` rendent `(valeur, cause)`
sur TOUTE réponse admissible : l'orchestration n'a donc jamais à inventer
une cause qu'elle ne connaît pas. Le taux du stop n'a qu'une source,
`plan["stop"]["pct"]` ; le prix passe par l'arrondi unique de la couche.

L'ENVOI ET SA GARANTIE NE SE SÉPARENT PAS
-------------------------------------------
Ce qui consomme l'accord envoie l'IOC au prix de la fiche, lit le prix
exécuté par `oid` et pose le stop au taux du plan : un seul appel, une
seule livraison. Une seconde ouverture ne suit qu'un rejet positif sans
`oid` ou un non-envoi prouvé — jamais un inconnu (§2quater.2.2).

UN SEUL ÉCRIVAIN
-----------------
`EcrivainCanary` réunit les écrivains livrés — proposer, expirer,
consommer et envoyer — sous un verrou (§2quinquies.5.1).

LA FRONTIÈRE EST LE DERNIER FILET
-----------------------------------
Elle ne nomme que ce qu'aucune transition n'a nommé : une exception
IMPRÉVUE est notée avec son type, puis propagée inchangée.

QUI APPELLE `entrer`, ET QUAND
-------------------------------
PERSONNE ENCORE : aucun chemin de production n'appelle ce module. Le
déroulé d'un run — `derouler`, livraison « Dérouler un run du canary et en
rendre compte » — sera le premier appelant, et la commande opérateur son
point d'entrée. Tant que ces livraisons ne sont pas fusionnées, ce module
n'est exercé que par ses scènes.

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il ne sort pas, ne met pas à plat et ne rend compte de rien : ce sont les
livraisons suivantes. Aucun message n'est envoyé ici — l'annonce est un
crochet.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from ..execution import Journal, client_id, read_quantity
from ..probe_port import _read_mark
from . import registry
from .approved_order import ApprovedOrderRunner
from .canary_run import DECISIONS, INTENTIONS
from .consumable import juger
from .expiry import Expirer
from .intention import BUY, SELL, representable_price, sealed
from .proposal import Proposer, _nonce
from .recording import HaltingWriter
from .rendering import FORMAT_UTC

#: Les fins par fiche, puis les fins du run. Une fin inconnue n'existe pas.
ACCORD, REFUS, EXPIRATION, ATTENTE = (
    "accord", "refus", "expiration", "attente")
MARQUE, FICHE, ANNONCE, GARDE, BUDGET, IMPREVU = (
    "marque", "fiche", "annonce", "garde", "budget", "imprévue")
ENVOI, PROTEGEE, PROTECTION, OUVERTURES = (
    "envoi", "protégée", "protection", "ouvertures")

#: §2quater.2.2 : une seconde ouverture ne suit qu'un rejet positif SANS
#: `oid`, ou un non-envoi prouvé. Jamais un inconnu.
ISSUES_POURSUIVABLES = (("closed rejected", None), ("non_envoyée", None))

#: L'écart du stop se lit dans le plan (`taux_stop`) ; aucune constante.


class EcrivainCanary(ApprovedOrderRunner, Proposer, Expirer):
    """L'unique écrivain d'`intentions.jsonl` d'un run : proposer, expirer,
    consommer l'accord et envoyer — UNE instance, UN verrou
    (§2quinquies.5.1).

    Les registres jugent leurs fenêtres sur des instants UTC TEXTUELS : le
    run compte en secondes, l'écrivain reçoit donc l'instant formaté.
    """

    def __init__(self, run, *, nonces=_nonce):
        HaltingWriter.__init__(self, run.repertoire / INTENTIONS)
        self._strategy_id, self._nonces = run.plan["strategy_id"], nonces
        self._decisions = run.repertoire / DECISIONS
        self._journal = Path(run.journal_path)
        self._transport = run._transport
        self._now = lambda: _utc(run._now())


def _utc(instant) -> str:
    return datetime.fromtimestamp(instant, tz=timezone.utc).strftime(FORMAT_UTC)


def _fin(run, evenement, fin, cause, **rendu) -> dict:
    """La cause, écrite et rendue TELLE QUELLE. Ce point n'en fabrique
    aucune : il transporte celle que la transition a produite."""
    run._noter(evenement, fin=fin, cause=cause, **rendu)
    return {"fin": fin, "cause": cause, **rendu}


def taux_stop(plan) -> tuple:
    """`(taux, cause)` — le taux du stop, LU DU PLAN et de nulle part
    ailleurs, ou sa cause nommée."""
    try:
        taux = Decimal(str(plan["stop"]["pct"]))
    except Exception as exc:                            # noqa: BLE001
        return None, f"taux de stop illisible — {type(exc).__name__}: {exc}"
    if not taux.is_finite() or not Decimal(0) < taux < Decimal(1):
        return None, f"taux de stop {taux} hors de ]0, 1["
    return taux, ""


def lire_marque(transport, coin) -> tuple:
    """`(lecture, cause)` — `markPx`, `szDecimals` et `funding` d'une seule
    réponse. TOTAL : une panne, une absence ou une structure inattendue
    rendent une cause nommée, jamais une exception."""
    try:
        reponse = transport._info({"type": "metaAndAssetCtxs"})
    except Exception as exc:                            # noqa: BLE001
        return None, f"metaAndAssetCtxs : {type(exc).__name__}: {exc}"
    try:
        lu = _read_mark(reponse, coin)
        if lu is None:
            return None, f"aucune marque lisible pour {coin}"
        #: LE FUNDING SE LIT AU MÊME RANG QUE LA MARQUE, par la position
        #: qui appartient à l'instrument dans la réponse — jamais par un
        #: rang calculé sur une liste filtrée et appliqué à une liste qui
        #: ne l'est pas : ce serait le funding du voisin, rendu sans cause.
        paires = zip(reponse[0]["universe"], reponse[1])
        contexte = next(ctx for ligne, ctx in paires
                        if isinstance(ligne, dict) and ligne.get("name") == coin)
        return {**lu, "funding": contexte.get("funding")}, ""
    except Exception as exc:                            # noqa: BLE001
        return None, (f"réponse metaAndAssetCtxs mal formée — "
                      f"{type(exc).__name__}: {exc}")


def fiche_du_canary(plan, lecture, *, sequence, instant) -> tuple:
    """`(fiche, cause)` — la fiche scellée d'une ouverture, dérivée du plan
    et d'une marque lue. TOTALE, comme les autres lecteurs."""
    taux, cause = taux_stop(plan)
    if taux is None:
        return None, cause
    quantite = float(plan["quantity"])
    prix = representable_price(lecture["mark_px"], side=BUY,
                               sz_decimals=plan["sz_decimals"])
    stop = representable_price(prix, side=SELL, sz_decimals=plan["sz_decimals"],
                               ecart=taux)
    if prix is None or stop is None:
        return None, f"marque {lecture!r} : aucun prix représentable"
    taker = plan["taker_fee"]["value"]
    frais = 2 * taker * quantite * prix
    notionnel = quantite * prix
    return sealed({
        "account": plan["account"], "network": plan["network"],
        "intention_id": f"{plan['strategy_id']}-{sequence}",
        "cloid": client_id(plan["strategy_id"], plan["instrument"], sequence,
                           "open"),
        "coin": plan["instrument"], "side": BUY, "order_type": "limit IOC",
        "limit_px": prix, "quantity": quantite,
        "not_before": _utc(instant),
        "not_after": _utc(instant + 60 * plan["window_minutes"]),
        "notional_estimate": f"{notionnel} (remplissage complet, estimation)",
        "exposure_after": f"{notionnel} (estimation ; aucune autre position)",
        "risk_to_stop": f"{(prix - stop) * quantite + frais} (estimation au "
                        f"prix limite ; au déclenchement, prix non garanti)",
        "fees": f"{frais} (2 × taker {taker}, lu le "
                f"{plan['taker_fee']['read_at']})",
        "funding": f"{lecture.get('funding')} par heure, lu le {_utc(instant)}",
        "funded_capital": plan["b_canary"],
        "unbounded_residual": "LONG à L = 1 : borné par le notionnel, hors "
                              "résiduel exchange",
        "stop_rule": f"{taux} du prix exécuté, position relue",
        "objective": "AUCUN OBJECTIF FIXE", "expected_return": "NON DÉFINI",
        "reason": f"étape du plan : ouverture {sequence}", "hash": ""}), ""


def attendre_la_decision(run, ecrivain, fiche, *, cadence_s, pause) -> tuple:
    """`(fin, cause)` — la fin de CETTE fiche, nommée par la transition qui
    la produit.

    L'ATTENTE EST BORNÉE PAR CONSTRUCTION : une fenêtre, en cadences, plus
    deux relectures. Une horloge qui n'avance pas ne fait pas attendre
    indéfiniment — elle finit l'attente.
    """
    tours = int(60 * run.plan["window_minutes"] // cadence_s) + 2
    for _ in range(tours):
        maintenant = run._now()
        verdict = juger(registry.read(ecrivain.path),
                        registry.read(run.repertoire / DECISIONS),
                        fiche["intention_id"], _utc(maintenant))
        if verdict["consommable"]:
            return ACCORD, f"accord consommable à {_utc(maintenant)}"
        if "refusée" in verdict["raison"]:
            return REFUS, verdict["raison"]
        #: L'EXPIRATION PRODUIT SA PROPRE CAUSE, ICI : le verdict du tour
        #: parle d'une fiche encore vivante, il ne dit rien de la fenêtre.
        if _utc(maintenant) > fiche["not_after"]:
            ecrivain.expire_fenetre(fiche["intention_id"], _utc(maintenant))
            return EXPIRATION, (f"fenêtre close à {_utc(maintenant)} "
                                f"(not_after {fiche['not_after']})")
        pause(cadence_s)
    return ATTENTE, (f"attente au-delà de {tours} cadences sans décision "
                     f"ni expiration")


def frontiere(run, etape):
    """LE DERNIER FILET, ÉCRIT UNE SEULE FOIS : ce qu'aucune transition n'a
    nommé est noté avec son type, puis propagé INCHANGÉ."""
    try:
        return etape()
    except Exception as exc:                            # noqa: BLE001
        _fin(run, "fin_de_proposition", IMPREVU,
             f"{type(exc).__name__}: {exc}", accord=False)
        raise


def proposer(run, ecrivain, *, annoncer=None, emetteur=None,
             pause=time.sleep, cadence_s=60.0, debut=1) -> dict:
    """De la fiche `debut` au premier accord, ou à la fin nommée — sous la
    frontière, qui ne nomme que l'imprévu.

    DEUX FAÇONS DE MONTRER UNE FICHE, JAMAIS LES DEUX. `annoncer` reçoit la
    ligne `proposée` déjà écrite (la politique scriptée). `emetteur` est
    l'émetteur Telegram construit SUR CET ÉCRIVAIN : il envoie sans
    clavier, écrit `proposée` avec le `message_id` rendu, puis arme —
    l'ordre sûr de `emission`, que la condition *(iv)* du récepteur exige.
    Un émetteur construit sur un autre écrivain prendrait un second verrou
    sur `intentions.jsonl`, et ne démarrerait pas.
    """
    return frontiere(run, lambda: _proposer(
        run, ecrivain, annoncer=annoncer, emetteur=emetteur, pause=pause,
        cadence_s=cadence_s, debut=debut))


def _proposer(run, ecrivain, *, annoncer, emetteur, pause, cadence_s,
              debut) -> dict:
    plan = run.plan
    if plan["approver"].startswith("telegram:") and annoncer is None \
            and emetteur is None:
        return _fin(run, "fin_de_proposition", GARDE,
                    "approbateur humain sans annonce : personne ne verrait "
                    "la fiche", accord=False)
    if annoncer is not None and emetteur is not None:
        return _fin(run, "fin_de_proposition", GARDE,
                    "annonce et émetteur à la fois : deux écrans pour une "
                    "fiche", accord=False)
    for sequence in range(debut, plan["proposals_max"] + 1):
        lecture, cause = lire_marque(run._transport, plan["instrument"])
        if lecture is None:
            return _fin(run, "fin_de_proposition", MARQUE, cause,
                        accord=False)
        fiche, cause = fiche_du_canary(plan, lecture, sequence=sequence,
                                       instant=run._now())
        if fiche is None:
            return _fin(run, "fin_de_proposition", FICHE, cause, accord=False)
        if emetteur is not None:
            try:
                proposee = emetteur.proposer(
                    fiche, boundary=sequence, strategy_id=plan["strategy_id"])
            except Exception as exc:                    # noqa: BLE001
                #: L'ENVOI OU L'ÉCRITURE A LEVÉ : l'émetteur a marqué le
                #: message au mieux, et rien de durable ne réclame la fiche.
                return _fin(run, "fin_de_proposition", ANNONCE,
                            f"émission impossible — {type(exc).__name__}: "
                            f"{exc}", accord=False,
                            intention_id=fiche["intention_id"])
        else:
            proposee = ecrivain.propose(fiche, boundary=sequence)
        #: LE MESSAGE QUI AFFICHE LA FICHE est noté quand il existe : le
        #: rapport saura quel écran l'approbateur a vu. Sans émetteur, la
        #: ligne est celle d'avant, inchangée.
        montre = ({"message_id": proposee["message_id"]}
                  if "message_id" in proposee else {})
        run._noter("proposition", intention_id=fiche["intention_id"],
                   hash=fiche["hash"], limit_px=fiche["limit_px"], **montre)
        if annoncer is not None:
            try:
                annoncer(proposee)
            except Exception as exc:                    # noqa: BLE001
                return _fin(run, "fin_de_proposition", ANNONCE,
                            f"annonce impossible — {type(exc).__name__}: "
                            f"{exc}", accord=False,
                            intention_id=fiche["intention_id"])
        fin, cause = attendre_la_decision(run, ecrivain, fiche,
                                          cadence_s=cadence_s, pause=pause)
        if fin == ATTENTE:
            return _fin(run, "fin_de_proposition", fin, cause, accord=False,
                        intention_id=fiche["intention_id"])
        rendu = _fin(run, "fin_de_fiche", fin, cause,
                     intention_id=fiche["intention_id"])
        if fin == ACCORD:
            return {**rendu, "accord": True, "fiche": fiche,
                    "sequence": sequence}
    return _fin(run, "fin_de_proposition", BUDGET,
                f"{plan['proposals_max'] - debut + 1} fiches proposées, "
                f"aucun accord", accord=False)


def prix_execute(transport, oid) -> tuple:
    """`(prix, cause)` — le prix moyen pondéré des fills de cet `oid`, lus
    bruts. TOTAL comme les autres lecteurs : une panne n'est pas « aucun
    fill », et chaque absence porte sa cause.

    SANS `oid`, AUCUN PRIX : le filtre `f.get("oid") == oid` retiendrait
    tout fill sans cette clé, et le stop se poserait sur un prix qui n'a
    jamais été prouvé être celui de CET ordre.
    """
    if oid is None:
        return None, "aucun oid accusé : aucun fill ne peut lui être attribué"
    try:
        fills = transport._info({"type": "userFills",
                                 "user": transport.account_address})
        lignes = [(float(f["px"]), float(f["sz"])) for f in fills
                  if f.get("oid") == oid]
    except Exception as exc:                            # noqa: BLE001
        return None, f"userFills : {type(exc).__name__}: {exc}"
    total = sum(sz for _, sz in lignes)
    if not lignes or read_quantity(total) is None:
        return None, f"aucun fill exploitable pour l'oid {oid}"
    return sum(px * sz for px, sz in lignes) / total, ""


def _oid_accuse(journal_path, cloid) -> "int | None":
    for ligne in Journal(journal_path).read():
        if ligne.get("event") == "ack" and ligne.get("cloid") == cloid:
            return ligne.get("oid")
    return None


def proteger(run, fiche, sequence, *, cadence_s, pause) -> dict:
    """Le stop au prix exécuté moins le taux du plan, reposé une fois.

    L'OUVERTURE ET SA GARANTIE NE SE SÉPARENT PAS : ce qui envoie pose le
    stop, dans la même livraison et le même appel.
    """
    oid = _oid_accuse(run.journal_path, fiche["cloid"])
    #: UNE LECTURE RATÉE SE REFAIT UNE FOIS, à la cadence suivante, comme
    #: la pose du stop : un raté réseau ne condamne pas la protection.
    for lecture in (1, 2):
        prix, cause = prix_execute(run._transport, oid)
        if prix is not None:
            break
        run._noter("prix_execute_illisible", essai=lecture, oid=oid,
                   cause=cause)
        pause(cadence_s)
    else:
        return _fin(run, "fin_de_proposition", PROTECTION, cause,
                    entree=True, protege=False)
    taux, cause = taux_stop(run.plan)
    stop = None if taux is None else representable_price(
        prix, side=SELL, sz_decimals=run.plan["sz_decimals"], ecart=taux)
    if stop is None:
        return _fin(run, "fin_de_proposition", PROTECTION,
                    cause or f"prix exécuté {prix} : aucun stop "
                             f"représentable", entree=True, protege=False)
    for essai in (1, 2):
        rendu = run.safety.executor.protect(
            coin=fiche["coin"], boundary=sequence * 10 + essai,
            trigger_px=stop)
        run._noter("stop", essai=essai, trigger_px=stop,
                   outcome=rendu["outcome"], prix_execute=prix)
        if rendu["outcome"] == "accepted":
            return _fin(run, "fin_de_fiche", PROTEGEE,
                        f"stop accepté à {stop} sur le prix exécuté {prix}",
                        intention_id=fiche["intention_id"], entree=True,
                        protege=True, stop=stop, prix_execute=prix)
        pause(cadence_s)
    return _fin(run, "fin_de_proposition", PROTECTION,
                f"stop rejeté deux fois à {stop} (F5)", entree=True,
                protege=False)


def entrer(run, ecrivain, *, annoncer=None, emetteur=None,
           pause=time.sleep, cadence_s=60.0) -> dict:
    """De la première proposition au stop accepté, ou à la fin nommée —
    sous la MÊME frontière, qui ne nomme que l'imprévu."""
    return frontiere(run, lambda: _entrer(
        run, ecrivain, annoncer=annoncer, emetteur=emetteur, pause=pause,
        cadence_s=cadence_s))


def _entrer(run, ecrivain, *, annoncer, emetteur, pause, cadence_s) -> dict:
    consommees, sequence = 0, 1
    while consommees < run.plan["openings_max"]:
        accord = _proposer(run, ecrivain, annoncer=annoncer,
                           emetteur=emetteur, pause=pause,
                           cadence_s=cadence_s, debut=sequence)
        if not accord.get("accord"):
            return {**accord, "entree": False}
        fiche, sequence = accord["fiche"], accord["sequence"]
        issue = ecrivain.envoyer(fiche["intention_id"], boundary=sequence)
        consommees += 1
        oid = _oid_accuse(run.journal_path, fiche["cloid"])
        #: L'ISSUE EST UN CHAMP, pas seulement un mot dans la cause : le
        #: compte rendu la lit, il ne la déchiffre pas.
        _fin(run, "fin_de_fiche", ENVOI,
             f"issue {issue['issue']} (nature {issue['nature']}, oid {oid})",
             intention_id=fiche["intention_id"], issue=issue["issue"])
        if issue["issue"] == "ack":
            return proteger(run, fiche, sequence, cadence_s=cadence_s,
                            pause=pause)
        #: JAMAIS DE SECONDE OUVERTURE APRÈS UN INCONNU (§2quater.2.2) :
        #: seuls un rejet positif sans `oid` et un non-envoi prouvé se
        #: poursuivent.
        if (issue["issue"], oid) not in ISSUES_POURSUIVABLES:
            return _fin(run, "fin_de_proposition", ENVOI,
                        f"issue {issue['issue']} — jamais de seconde "
                        f"ouverture après un inconnu", entree=False)
        sequence += 1
    return _fin(run, "fin_de_proposition", OUVERTURES,
                f"{consommees} ouvertures consommées, aucune exécutée",
                entree=False)
