"""GELER LE PLAN DU CANARY, ET LIER LE FEU VERT À SON EMPREINTE.

`MACHINE-V2.md` §2quater.2 points 2, 4 et 5, §2quater.4 ; brief
`docs/tranches/2026-09-17-geler-le-plan-du-canary.md`.

LE PLAN SE DÉRIVE, IL NE SE CHOISIT PAS
----------------------------------------
La quantité est le plus petit multiple du pas `szDecimals` dont le
notionnel au prix de marque lu atteint 10 $ ; `B_canary` en découle par la
formule de §2quater.2.5, arrondi au dollar supérieur. Chaque entrée est une
lecture DATÉE, avec sa source. Au-dessus du plafond normatif de 50 $, le
canary est INEXÉCUTABLE : aucun plan n'existe, donc rien ne peut être
autorisé ni déposé.

LE FEU VERT NOMME L'EMPREINTE, ET RIEN D'AUTRE NE L'OUVRE
-----------------------------------------------------------
Le GO de Vincent est un fichier à champs fermés. Son empreinte de plan doit
être celle du plan qui s'exécute, son empreinte des modules celle du code
qui s'exécute, son montant sous le plafond, sa fenêtre ouverte. Un run qui
suit un run NON OUVERT ne dépose rien et déclare le solde attendu (N3).

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il ne lit aucun réseau, aucune clé, aucune horloge : lectures et instant
lui sont FOURNIS. Il ne dépose rien, ne désarme rien, n'envoie rien.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from decimal import ROUND_CEILING, Decimal
from pathlib import Path

from ..execution import ExecutionRefusal, read_quantity
from .rendering import FORMAT_UTC

#: LE PLAFOND NORMATIF de §2quater.4, en dollars. Le changer est une
#: révision hashée de la spécification, jamais une retouche.
PLAFOND_USD = 50
#: Le notionnel minimal documenté (§2ter.5, classe A).
NOTIONNEL_MIN_USD = Decimal(10)
#: Le coût pessimiste de clôture de §2quater.2.5 : 10 points de base.
COUT_CLOTURE = Decimal("0.001")

#: LES PARAMÈTRES GELÉS PAR LA SPÉCIFICATION, et ratifiés le 2026-09-10.
SENS, LEVIER, MARGE = "buy", 1, "cross"
FENETRE_MINUTES = 10                   # A4 : durée W d'une fiche
PROPOSITIONS_MAX = 3                   # A4 : propositions par run
OUVERTURES_MAX = 2                     # N5 : intentions consommées
STOP = {"pct": "0.02", "base": "prix exécuté",
        "taille": "position relue"}    # A3
ALLER_RETOUR_MAX_H = 24                # §2quater.2.6
SEQUENCE = ("armer", "go", "porte_rejouee", "depot_lu", "declaration",
            "proposition", "decision", "consommation", "envoi",
            "protection", "sortie", "mise_a_plat", "lectures_finales",
            "comptabilite", "rapport")
KILLS = ("hors_plan", "aller_retour_non_clos", "protection_non_etablie",
         "inconnu_persistant", "coupe_circuit_arme")

RESEAUX = ("testnet", "mainnet")
LECTURE = ("value", "read_at", "source")
GO = ("run", "plan_sha256", "modules_sha256", "deposit_amount",
      "not_before", "not_after")
SUITE = ("previous_run", "expected_balance")

_ICI = Path(__file__).resolve().parent
#: LES MODULES QUI DÉCIDENT D'UN RUN : la couche L4 entière, et ce qu'elle
#: emprunte à L1–L3. Un module qui changerait sous un GO inchangé
#: exécuterait un code que personne n'a autorisé.
MODULES_L1_L3 = ("execution.py", "hl_transport.py", "safety.py",
                 "prelive.py", "wiring.py", "withdrawal_policy.py")


def modules_digest() -> dict:
    """L'empreinte de chaque module qui décide, lue MAINTENANT."""
    chemins = sorted(_ICI.glob("*.py")) + [_ICI.parent / n
                                           for n in MODULES_L1_L3]
    return {str(c.relative_to(_ICI.parent)): hashlib.sha256(
        c.read_bytes()).hexdigest() for c in chemins}


def _instant(texte) -> "float | None":
    try:
        lu = datetime.strptime(texte, FORMAT_UTC)
    except (TypeError, ValueError):
        return None
    if lu.strftime(FORMAT_UTC) != texte:
        return None
    return lu.replace(tzinfo=timezone.utc).timestamp()


def _lecture(nom, lecture) -> Decimal:
    """Une lecture datée et sourcée ; sa valeur, ou un refus."""
    if not isinstance(lecture, dict) or set(lecture) != set(LECTURE):
        raise ExecutionRefusal(
            f"{nom} n'est pas une lecture {LECTURE} : {lecture!r}")
    valeur = read_quantity(lecture["value"])
    if valeur is None or _instant(lecture["read_at"]) is None \
            or not isinstance(lecture["source"], str) \
            or not lecture["source"]:
        raise ExecutionRefusal(
            f"{nom} illisible — valeur, date UTC et source obligatoires : "
            f"{lecture!r}")
    return Decimal(str(lecture["value"]))


def quantite_minimale(prix_marque: Decimal, sz_decimals: int) -> Decimal:
    """Le plus petit multiple du pas dont le notionnel atteint 10 $."""
    pas = Decimal(1).scaleb(-sz_decimals)
    return (NOTIONNEL_MIN_USD / prix_marque / pas).to_integral_value(
        rounding=ROUND_CEILING) * pas


def capital_minimal(notionnel: Decimal, taker: Decimal) -> int:
    """`B_canary` de §2quater.2.5, arrondi au dollar supérieur."""
    return int((notionnel * (1 + 2 * taker + COUT_CLOTURE) + notionnel)
               .to_integral_value(rounding=ROUND_CEILING))


def construire(*, run, network, account, instrument, sz_decimals, mark,
               taker_fee, approver) -> dict:
    """Le plan fermé du run ; INEXÉCUTABLE au-dessus du plafond."""
    if network not in RESEAUX:
        raise ExecutionRefusal(
            f"réseau {network!r} : il se déclare explicitement, {RESEAUX}")
    for nom, valeur in (("run", run), ("account", account),
                        ("instrument", instrument)):
        if not isinstance(valeur, str) or not valeur:
            raise ExecutionRefusal(f"{nom} vide — le plan ne se devine pas")
    if isinstance(sz_decimals, bool) or not isinstance(sz_decimals, int) \
            or not 0 <= sz_decimals <= 6:
        raise ExecutionRefusal(f"szDecimals {sz_decimals!r} hors de 0..6")
    origine = approver.partition(":")[0] if isinstance(approver, str) else ""
    if origine not in ("telegram", "policy") or approver.endswith(":"):
        raise ExecutionRefusal(
            f"approbateur {approver!r} : telegram:<id> ou policy:<hash>")
    if network == "mainnet" and origine == "policy":
        raise ExecutionRefusal(
            "une politique scriptée n'approuve jamais sur mainnet "
            "(§2quinquies.7) — refus structurel")
    prix = _lecture("prix de marque", mark)
    taker = _lecture("frais taker", taker_fee)
    quantite = quantite_minimale(prix, sz_decimals)
    notionnel = quantite * prix
    capital = capital_minimal(notionnel, taker)
    if capital > PLAFOND_USD:
        raise ExecutionRefusal(
            f"INEXÉCUTABLE sous plafond : B_canary {capital} $ > "
            f"{PLAFOND_USD} $ (notionnel {notionnel} au prix {prix}) — rien "
            f"n'est déposé, décision Vincent hors pipeline")
    return {
        "schema": "canary-plan/1", "run": run, "network": network,
        "account": account, "strategy_id": f"canary-{run}",
        "instrument": instrument, "sz_decimals": sz_decimals,
        "mark": dict(mark), "taker_fee": dict(taker_fee),
        "side": SENS, "leverage": LEVIER, "margin": MARGE,
        "quantity": str(quantite), "e_max": str(notionnel),
        "b_canary": capital, "cap_usd": PLAFOND_USD,
        "window_minutes": FENETRE_MINUTES,
        "proposals_max": PROPOSITIONS_MAX, "openings_max": OUVERTURES_MAX,
        "stop": dict(STOP), "round_trip_max_h": ALLER_RETOUR_MAX_H,
        "approver": approver, "sequence": list(SEQUENCE),
        "kills": list(KILLS), "exploratory": True}


def empreinte(plan) -> str:
    """Le sha256 canonique du plan : c'est lui que le GO nomme."""
    return hashlib.sha256(json.dumps(
        plan, sort_keys=True, ensure_ascii=False,
        separators=(",", ":")).encode("utf-8")).hexdigest()


def lire_go(chemin, *, plan, maintenant) -> dict:
    """Le GO, confronté au plan, au code et à l'instant — ou un refus.

    Rend `{"go", "solde_attendu"}` : le solde que la lecture du dépôt (C3)
    devra retrouver avant tout ordre.
    """
    chemin = Path(chemin)
    try:
        go = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ExecutionRefusal(f"GO absent ou illisible en {chemin} ({exc})")
    suite = isinstance(go, dict) and "previous_run" in go
    attendus = set(GO) | (set(SUITE) if suite else set())
    if not isinstance(go, dict) or set(go) != attendus:
        raise ExecutionRefusal(
            f"le GO nomme {sorted(go) if isinstance(go, dict) else go!r} au "
            f"lieu de {sorted(attendus)} — un champ de trop est une autorité "
            f"que personne n'a relue")
    if go["run"] != plan["run"]:
        raise ExecutionRefusal("le GO nomme un autre run — il ne se recycle pas")
    if go["plan_sha256"] != empreinte(plan):
        raise ExecutionRefusal(
            "empreinte du GO ≠ empreinte du plan — aucun envoi (C2)")
    if go["modules_sha256"] != modules_digest():
        raise ExecutionRefusal(
            "le GO autorise un autre code que celui qui s'exécute")
    depot = go["deposit_amount"]
    if isinstance(depot, bool) or not isinstance(depot, (int, float)) \
            or not 0 <= depot <= PLAFOND_USD:
        raise ExecutionRefusal(
            f"montant {depot!r} hors de 0..{PLAFOND_USD} $ — le plafond ne "
            f"s'augmente jamais")
    if suite:
        solde = go["expected_balance"]
        if depot != 0 or not isinstance(go["previous_run"], str) \
                or go["previous_run"] in ("", plan["run"]) \
                or read_quantity(solde) is None:
            raise ExecutionRefusal(
                "run de suite : dépôt nul, run précédent nommé et distinct, "
                "solde attendu lisible (N3)")
    else:
        solde = depot
    if solde < plan["b_canary"]:
        raise ExecutionRefusal(
            f"solde {solde} $ sous B_canary {plan['b_canary']} $ — le run "
            f"ne couvre pas son propre aller-retour")
    debut, fin = _instant(go["not_before"]), _instant(go["not_after"])
    if debut is None or fin is None or not debut < fin:
        raise ExecutionRefusal("fenêtre du GO illisible ou vide")
    if not debut <= maintenant <= fin:
        raise ExecutionRefusal("le GO est hors de sa fenêtre — aucun envoi")
    return {"go": go, "solde_attendu": solde}
