"""PROPOSER L'ENTRÉE DU CANARY ET OBTENIR SON ACCORD — sans aucun envoi.

`MACHINE-V2.md` §2quater.2 point 2, §2quinquies.2 et .4, critères C4 et
C5 ; brief `docs/tranches/2026-09-17-proposer-et-proteger-l-entree.md`.

UN SEUL ÉCRIVAIN D'INTENTIONS
------------------------------
`EcrivainCanary` réunit les écrivains existants — proposer, expirer — sous
UN verrou : un run n'a qu'un écrivain d'`intentions.jsonl`
(§2quinquies.5.1). Rien n'est recopié : les méthodes sont celles des
classes livrées. La livraison suivante y ajoute l'envoi, sur la même
instance.

L'ATTENTE EST UN ÉTAT, PAS UNE INTERVENTION
--------------------------------------------
Chaque fiche est proposée à partir d'une marque lue et datée, puis le runner
relit les registres à la cadence : consommable → accord rendu ; refusée →
fiche suivante ; fenêtre close → expiration constatée, fiche suivante.
Trois propositions au plus. L'attente est bornée.

UN SEUL TAUX DE STOP
---------------------
Le taux du stop n'a qu'une source, `plan["stop"]["pct"]`, lue par
`taux_stop` : la fiche l'annonce et en estime le risque ; la protection de
la livraison suivante le soumet par la même lecture.

LA FRONTIÈRE
-------------
Toute exception levée par une étape — garde, taux, fiche, marque,
écrivain, annonce — est notée avec son type et sa cause au journal
d'acceptation AVANT de se propager, inchangée. Toute sortie rendue sans
accord l'est aussi.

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

from ..execution import ExecutionRefusal, client_id
from ..probe_port import _read_mark
from . import registry
from .canary_run import DECISIONS, INTENTIONS
from .consumable import juger
from .expiry import Expirer
from .intention import BUY, SELL, representable_price, sealed
from .proposal import Proposer, _nonce
from .recording import HaltingWriter
from .rendering import FORMAT_UTC


class EcrivainCanary(Proposer, Expirer):
    """L'unique écrivain d'`intentions.jsonl` d'un run."""

    def __init__(self, run, *, nonces=_nonce):
        HaltingWriter.__init__(self, run.repertoire / INTENTIONS)
        self._strategy_id, self._nonces = run.plan["strategy_id"], nonces
        self._journal = Path(run.journal_path)


def _utc(instant) -> str:
    return datetime.fromtimestamp(instant, tz=timezone.utc).strftime(FORMAT_UTC)


def taux_stop(plan) -> Decimal:
    """LE TAUX DU STOP N'A QU'UNE SOURCE : `plan["stop"]["pct"]`. La fiche
    l'annonce et la protection le soumet par cette seule lecture ; aucune
    constante ne peut diverger du plan approuvé."""
    try:
        taux = Decimal(str(plan["stop"]["pct"]))
    except (KeyError, TypeError, ArithmeticError) as exc:
        raise ExecutionRefusal(f"taux de stop illisible : {exc!r}") from exc
    if not taux.is_finite() or not Decimal(0) < taux < Decimal(1):
        raise ExecutionRefusal(f"taux de stop {taux} hors de ]0, 1[")
    return taux


def fiche_du_canary(plan, lecture, *, sequence, instant) -> dict:
    """La fiche scellée d'une ouverture, dérivée du plan et d'une marque lue."""
    quantite = float(plan["quantity"])
    taux = taux_stop(plan)
    prix = representable_price(lecture["mark_px"], side=BUY,
                               sz_decimals=plan["sz_decimals"])
    stop = representable_price(prix, side=SELL, sz_decimals=plan["sz_decimals"],
                               ecart=taux)
    if prix is None or stop is None:
        raise ExecutionRefusal(f"marque {lecture!r} : aucun prix représentable")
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
        "reason": f"étape du plan : ouverture {sequence}", "hash": ""})


def lire_marque(transport, coin) -> tuple:
    """`(lecture, cause)` : `markPx`, `szDecimals` et `funding` d'une seule
    réponse, ou `None` et la cause NOMMÉE — une panne n'est pas un marché
    sans marque."""
    try:
        reponse = transport._info({"type": "metaAndAssetCtxs"})
    except Exception as exc:                            # noqa: BLE001
        return None, f"metaAndAssetCtxs : {type(exc).__name__}: {exc}"
    lu = _read_mark(reponse, coin)
    if lu is None:
        return None, f"aucune marque lisible pour {coin}"
    noms = [l.get("name") for l in reponse[0]["universe"]]
    return {**lu, "funding": reponse[1][noms.index(coin)].get("funding")}, ""


def _arret(run, raison, **rendu) -> dict:
    """TOUTE SORTIE RENDUE SANS ACCORD EST NOTÉE, avec sa cause : un
    dictionnaire de retour se perd, une ligne durable se relit."""
    run._noter("entree_arretee", raison=raison, **rendu)
    return {**rendu, "raison": raison}


def frontiere(run, etape):
    """Exécuter `etape` ; toute exception qui en sort est NOTÉE avec son
    type et sa cause, puis propagée inchangée. Une sortie levée n'est pas
    moins une sortie qu'une sortie rendue."""
    try:
        return etape()
    except Exception as exc:                            # noqa: BLE001
        run._noter("entree_arretee",
                   raison=f"{type(exc).__name__} levée — {exc}")
        raise


def proposer(run, ecrivain, *, annoncer=None, pause=time.sleep,
             cadence_s=60.0, debut=1) -> dict:
    """De la fiche `debut` au premier accord consommable, ou à l'arrêt
    nommé — sous la frontière."""
    return frontiere(run, lambda: _proposer(
        run, ecrivain, annoncer=annoncer, pause=pause, cadence_s=cadence_s,
        debut=debut))


def _proposer(run, ecrivain, *, annoncer, pause, cadence_s, debut) -> dict:
    plan = run.plan
    if plan["approver"].startswith("telegram:") and annoncer is None:
        raise ExecutionRefusal("approbateur humain sans annonce : personne "
                               "ne verrait la fiche")
    for sequence in range(debut, plan["proposals_max"] + 1):
        lecture, cause = lire_marque(run._transport, plan["instrument"])
        if lecture is None:
            return _arret(run, f"aucune marque lisible — {cause}",
                          accord=False)
        fiche = fiche_du_canary(plan, lecture, sequence=sequence,
                                instant=run._now())
        proposee = ecrivain.propose(fiche, boundary=sequence)
        run._noter("proposition", intention_id=fiche["intention_id"],
                   hash=fiche["hash"], limit_px=fiche["limit_px"])
        if annoncer is not None:
            annoncer(proposee)
        #: L'ATTENTE EST BORNÉE PAR CONSTRUCTION : une fenêtre, en cadences,
        #: plus deux relectures. Une horloge qui n'avance pas ne fait pas
        #: attendre indéfiniment — elle arrête le run.
        tours = int(60 * plan["window_minutes"] // cadence_s) + 2
        for _ in range(tours):
            maintenant = run._now()
            verdict = juger(registry.read(ecrivain.path),
                            registry.read(run.repertoire / DECISIONS),
                            fiche["intention_id"], _utc(maintenant))
            if verdict["consommable"]:
                break
            if "refusée" in verdict["raison"]:
                break
            if _utc(maintenant) > fiche["not_after"]:
                ecrivain.expire_fenetre(fiche["intention_id"], _utc(maintenant))
                break
            pause(cadence_s)
        else:
            return _arret(run, f"attente au-delà de {tours} cadences sans "
                               f"décision ni expiration", accord=False)
        if verdict["consommable"]:
            run._noter("accord", intention_id=fiche["intention_id"])
            return {"accord": True, "fiche": fiche, "sequence": sequence}
        run._noter("sans_accord", intention_id=fiche["intention_id"],
                   raison=verdict["raison"])
    return _arret(run, "aucun accord sur les fiches proposées", accord=False)
