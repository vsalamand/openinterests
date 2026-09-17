"""PROPOSER, ATTENDRE LA DÉCISION, ENVOYER, PROTÉGER — l'entrée du canary.

`MACHINE-V2.md` §2quater.2 point 2, §2quinquies.2 et .4, critères C4 à
C6 ; brief `docs/tranches/2026-09-17-proposer-et-proteger-l-entree.md`.

UN SEUL ÉCRIVAIN D'INTENTIONS
------------------------------
`EcrivainCanary` réunit les écrivains existants — proposer, consommer et
envoyer, constater une issue, expirer — sous UN verrou : un run n'a qu'un
écrivain d'`intentions.jsonl` (§2quinquies.5.1). Rien n'est recopié : les
méthodes sont celles des classes livrées.

L'ATTENTE EST UN ÉTAT, PAS UNE INTERVENTION
--------------------------------------------
Chaque fiche est proposée à partir d'une marque lue et datée, puis le runner
relit les registres à la cadence : consommable → envoi ; refusée → fiche
suivante ; fenêtre close → expiration constatée, fiche suivante. Trois
propositions au plus, deux ouvertures consommées au plus, et une seconde
ouverture seulement après un rejet positif sans `oid` ou un non-envoi
prouvé — jamais après un inconnu (§2quater.2.2).

LA PROTECTION SUIT L'ACCUSÉ
----------------------------
Le stop se pose au prix exécuté lu par `oid`, moins 2 %, rendu représentable
par l'arrondi unique de la couche, et dimensionné par le noyau sur la
position journalisée. Un rejet se repose une fois ; un second arrête.

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il ne sort pas, ne met pas à plat, ne rend pas compte : c'est la livraison
suivante. Aucun message n'est envoyé ici — l'annonce est un crochet.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from ..execution import ExecutionRefusal, Journal, client_id, read_quantity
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

ECART_STOP = Decimal("0.02")
ISSUES_POURSUIVABLES = (("closed rejected", None), ("non_envoyée", None))


class EcrivainCanary(ApprovedOrderRunner, Proposer, Expirer):
    """L'unique écrivain d'`intentions.jsonl` d'un run.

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


def fiche_du_canary(plan, lecture, *, sequence, instant) -> dict:
    """La fiche scellée d'une ouverture, dérivée du plan et d'une marque lue."""
    quantite = float(plan["quantity"])
    prix = representable_price(lecture["mark_px"], side=BUY,
                               sz_decimals=plan["sz_decimals"])
    stop = representable_price(prix, side=SELL, sz_decimals=plan["sz_decimals"],
                               ecart=ECART_STOP)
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
        "stop_rule": f"{plan['stop']['pct']} du prix exécuté, position relue",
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


def prix_execute(transport, oid) -> tuple:
    """`(prix, cause)` : le prix moyen pondéré des fills de cet `oid`, lus
    bruts, ou `None` et la cause NOMMÉE — une panne n'est pas « aucun fill »."""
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


def _arret(run, raison, **rendu) -> dict:
    """TOUTE SORTIE NON NOMINALE DE L'ENTRÉE EST NOTÉE, avec sa cause : un
    dictionnaire de retour se perd, une ligne durable se relit."""
    run._noter("entree_arretee", raison=raison, **rendu)
    return {**rendu, "raison": raison}


def _oid_accuse(journal_path, cloid) -> "int | None":
    for ligne in Journal(journal_path).read():
        if ligne.get("event") == "ack" and ligne.get("cloid") == cloid:
            return ligne.get("oid")
    return None


def entrer(run, ecrivain, *, annoncer=None, pause=time.sleep,
           cadence_s=60.0) -> dict:
    """De la première proposition au stop accepté, ou à l'arrêt nommé."""
    plan = run.plan
    if plan["approver"].startswith("telegram:") and annoncer is None:
        raise ExecutionRefusal("approbateur humain sans annonce : personne "
                               "ne verrait la fiche")
    consommees = 0
    for sequence in range(1, plan["proposals_max"] + 1):
        if consommees >= plan["openings_max"]:
            break
        lecture, cause = lire_marque(run._transport, plan["instrument"])
        if lecture is None:
            return _arret(run, f"aucune marque lisible — {cause}",
                          entree=False)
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
                               f"décision ni expiration", entree=False)
        if not verdict["consommable"]:
            run._noter("sans_accord", intention_id=fiche["intention_id"],
                       raison=verdict["raison"])
            continue
        issue = ecrivain.envoyer(fiche["intention_id"], boundary=sequence)
        consommees += 1
        run._noter("issue", intention_id=fiche["intention_id"],
                   issue=issue["issue"], nature=issue["nature"])
        if issue["issue"] == "ack":
            return proteger(run, fiche, sequence, cadence_s=cadence_s,
                            pause=pause)
        oid = _oid_accuse(run.journal_path, fiche["cloid"])
        if (issue["issue"], oid) not in ISSUES_POURSUIVABLES:
            return _arret(run, f"issue {issue['issue']} — jamais de seconde "
                               f"ouverture après un inconnu", entree=False)
    return _arret(run, "aucune ouverture exécutée", entree=False)


def proteger(run, fiche, sequence, *, cadence_s, pause) -> dict:
    """Le stop au prix exécuté moins 2 %, reposé une fois sur rejet."""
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
        return _arret(run, f"protection non établie : {cause}",
                      entree=True, protege=False)
    stop = representable_price(prix, side=SELL,
                               sz_decimals=run.plan["sz_decimals"],
                               ecart=ECART_STOP)
    for essai in (1, 2):
        rendu = run.safety.executor.protect(
            coin=fiche["coin"], boundary=sequence * 10 + essai,
            trigger_px=stop)
        run._noter("stop", essai=essai, trigger_px=stop,
                   outcome=rendu["outcome"], prix_execute=prix)
        if rendu["outcome"] == "accepted":
            return {"entree": True, "protege": True, "stop": stop,
                    "prix_execute": prix}
        pause(cadence_s)
    return _arret(run, "protection non établie : stop rejeté deux fois (F5)",
                  entree=True, protege=False)
