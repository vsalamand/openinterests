"""LIRE LE PLAN, LA MARQUE ET LA FICHE DU CANARY — des lecteurs TOTAUX.

`MACHINE-V2.md` §2quater.2 point 2, §2quinquies.2 et .4 ; brief
`docs/tranches/2026-09-17-lire-le-plan-la-marque-et-la-fiche.md`.

UNE VALEUR, OU UNE CAUSE NOMMÉE — JAMAIS UNE EXCEPTION
--------------------------------------------------------
`taux_stop`, `lire_marque` et `fiche_du_canary` rendent `(valeur, cause)`
sur TOUTE réponse admissible : une panne réseau, un champ manquant, une
structure inattendue deviennent une cause nommée par le lecteur lui-même.
Une exception technique brute remontée à l'appelant lui ferait inventer
une cause qu'il ne connaît pas — et le journal, seul relu ensuite,
porterait cette invention (§2quater.2.7).

UN SEUL TAUX DE STOP, UN SEUL ARRONDI
---------------------------------------
Le taux du stop n'a qu'une source, `plan["stop"]["pct"]`, lue par
`taux_stop` : la fiche l'annonce et en estime le risque, et la protection
le soumettra par la même lecture. Le prix passe par l'arrondi unique de la
couche, `representable_price`, avec l'écart qu'on lui donne.

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il ne propose rien, n'attend aucune décision, n'écrit aucun journal et
n'envoie rien : les fins, leur journal et l'orchestration sont la
livraison « Proposer l'entrée du canary et obtenir son accord ».
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from ..execution import client_id
from ..probe_port import _read_mark
from .intention import BUY, SELL, representable_price, sealed
from .rendering import FORMAT_UTC

def _utc(instant) -> str:
    return datetime.fromtimestamp(instant, tz=timezone.utc).strftime(FORMAT_UTC)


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
