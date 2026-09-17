"""PROPOSER L'ENTRÉE DU CANARY ET OBTENIR SON ACCORD — sans aucun envoi.

`MACHINE-V2.md` §2quater.2 point 2, §2quinquies.2 et .4, critères C4 et
C5 ; brief `docs/tranches/2026-09-17-proposer-l-entree-et-obtenir-l-accord.md`.

UNE FIN, UNE CAUSE, UNE SEULE ORIGINE
--------------------------------------
Chaque fin — accord, refus, expiration, attente, marque, fiche, annonce,
garde, budget — produit SA cause à l'instant de sa transition. `_fin`
l'écrit au journal d'acceptation et la rend au résultat SANS la
recalculer : le point d'écriture ne recompose jamais une cause, sans quoi
le journal peut mentir là où il est seul à être relu (§2quater.2.7).

DES LECTEURS TOTAUX, LIVRÉS AVANT
-----------------------------------
`taux_stop`, `lire_marque` et `fiche_du_canary` rendent `(valeur, cause)`
sur TOUTE réponse admissible : l'orchestration n'a donc jamais à inventer
une cause qu'elle ne connaît pas. Le taux du stop n'a qu'une source,
`plan["stop"]["pct"]` ; le prix passe par l'arrondi unique de la couche.

UN SEUL ÉCRIVAIN
-----------------
`EcrivainCanary` réunit les écrivains livrés — proposer, expirer — sous un
verrou (§2quinquies.5.1). La livraison suivante y ajoutera l'envoi, sur la
même instance.

LA FRONTIÈRE EST LE DERNIER FILET
-----------------------------------
Elle ne nomme que ce qu'aucune transition n'a nommé : une exception
IMPRÉVUE est notée avec son type, puis propagée inchangée.

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il ne consomme pas l'accord, n'envoie rien à l'exchange et ne pose aucun
stop : c'est la livraison « Envoyer l'entrée approuvée et poser sa
protection ». Aucun message n'est envoyé ici — l'annonce est un crochet.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from ..execution import client_id
from ..probe_port import _read_mark
from . import registry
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


class EcrivainCanary(Proposer, Expirer):
    """L'unique écrivain d'`intentions.jsonl` d'un run."""

    def __init__(self, run, *, nonces=_nonce):
        HaltingWriter.__init__(self, run.repertoire / INTENTIONS)
        self._strategy_id, self._nonces = run.plan["strategy_id"], nonces
        self._journal = Path(run.journal_path)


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


def proposer(run, ecrivain, *, annoncer=None, pause=time.sleep,
             cadence_s=60.0, debut=1) -> dict:
    """De la fiche `debut` au premier accord, ou à la fin nommée — sous la
    frontière, qui ne nomme que l'imprévu."""
    try:
        return _proposer(run, ecrivain, annoncer=annoncer, pause=pause,
                         cadence_s=cadence_s, debut=debut)
    except Exception as exc:                            # noqa: BLE001
        _fin(run, "fin_de_proposition", IMPREVU,
             f"{type(exc).__name__}: {exc}", accord=False)
        raise


def _proposer(run, ecrivain, *, annoncer, pause, cadence_s, debut) -> dict:
    plan = run.plan
    if plan["approver"].startswith("telegram:") and annoncer is None:
        return _fin(run, "fin_de_proposition", GARDE,
                    "approbateur humain sans annonce : personne ne verrait "
                    "la fiche", accord=False)
    for sequence in range(debut, plan["proposals_max"] + 1):
        lecture, cause = lire_marque(run._transport, plan["instrument"])
        if lecture is None:
            return _fin(run, "fin_de_proposition", MARQUE, cause,
                        accord=False)
        fiche, cause = fiche_du_canary(plan, lecture, sequence=sequence,
                                       instant=run._now())
        if fiche is None:
            return _fin(run, "fin_de_proposition", FICHE, cause, accord=False)
        proposee = ecrivain.propose(fiche, boundary=sequence)
        run._noter("proposition", intention_id=fiche["intention_id"],
                   hash=fiche["hash"], limit_px=fiche["limit_px"])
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
