"""SORTIR, METTRE À PLAT, LIRE L'ÉTAT FINAL, RAPPROCHER LES COMPTES.

`MACHINE-V2.md` §2quater.2 points 2 et 7, critères C7 à C10, §2ter.2.6 ;
brief `docs/tranches/2026-09-17-sortir-et-mettre-a-plat.md`.

LA MISE À PLAT TERMINALE, COMPLÈTE
-----------------------------------
`Safety.flatten` (L2, gelé) neutralise les seuls ordres capables de créer
une exposition : un stop reduce-only vivant reste « en vol », et la
déclaration « plat » lui est refusée à raison. Le canary exige que le stop
soit RÉELLEMENT annulé (C8). Il le fait ici, dans le protocole et à la
seule condition que la position relue soit nulle sur tous les coins :
annuler un stop sur une position ouverte augmenterait le risque
(§2quinquies.6). Puis la mise à plat est rejouée, et c'est elle qui juge.

DEUX LECTURES, PAS UNE
-----------------------
L'état final se prouve par deux lectures séparées d'un écart fourni — la
latence mesurée par la sonde de classe C : exploitables, sans position,
sans ordre ouvert, sans fill d'`oid` inconnu du journal daté dans la
fenêtre du run (révision R9 ; un fill antérieur est compté à part), sans
intention en vol (C9).

LES COMPTES SE RAPPROCHENT, ILS NE SE SUPPOSENT PAS
----------------------------------------------------
P&L net = Σ `closedPnl` − Σ `fee` + Σ funding reçu, lus bruts par `oid` ;
rapproché à la variation d'`accountValue` à un cent près. Au-delà, l'écart
est inexpliqué : contradiction (C10). Une lecture qui manque rend inconnu.

UNE CAUSE, DEUX ENDROITS, LE MÊME TEXTE
-----------------------------------------
Toute lecture ou annulation ratée garde sa cause : une panne n'est jamais
un vide. Et la cause écrite au journal d'acceptation est CELLE du constat
rendu, jamais une seconde formulation — le journal est seul relu ensuite,
il ne doit pas raconter autre chose que le verdict.

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il ne juge pas le run et n'écrit pas le rapport : c'est la livraison 4b.
"""
from __future__ import annotations

from ..execution import (ExecutionRefusal, Journal, TransportUnavailable,
                         fill_window_start, historical_fill, is_a_stop,
                         read_quantity)
from .canary_report import CONTREDIT, ETABLI, INCONNU, constat, zero_reel
from .canary_run import TOLERANCE_USD, segment, valeur_du_compte

_EPS = 1e-12
FRONTIERE_SORTIE = 900


def sortir(run, sequence) -> dict:
    """La sortie reduce-only, dimensionnée par une lecture fraîche."""
    try:
        rendu = run.safety.executor.close_position(
            coin=run.plan["instrument"], boundary=FRONTIERE_SORTIE + sequence)
    except (ExecutionRefusal, TransportUnavailable) as exc:
        #: UNE ISSUE INCONNUE N'EST PAS UN REFUS : elle garde son nom.
        rendu = {"outcome": getattr(exc, "outcome", None) or "refused",
                 "why": str(exc)}
    run._noter("sortie", outcome=rendu["outcome"], cloid=rendu.get("cloid"),
               why=rendu.get("why"))
    return rendu


def mettre_a_plat(run, why) -> dict:
    """§2ter.2.6 en terminal, même à inventaire vide, stops compris."""
    safety, executor = run.safety, run.safety.executor
    rapport = safety.flatten(why)
    ordres = executor.orders()
    stops = [c for c in rapport["outstanding"] if is_a_stop(ordres[c])]
    annules, echecs = [], []
    if stops and rapport["undetermined_coins"]:
        echecs.append("stops gardés : coin indéterminé "
                      f"{rapport['undetermined_coins']}")
    elif stops:
        try:
            positions = executor.reading()["positions"]
        except (ExecutionRefusal, TransportUnavailable) as exc:
            positions = None
            echecs.append(f"stops gardés : position illisible — {exc}")
        if positions is not None and not all(abs(p["net"]) <= _EPS
                                             for p in positions):
            echecs.append("stops gardés : position ouverte")
        elif positions is not None:
            for cloid in stops:
                try:
                    executor.cancel_order(cloid)
                    annules.append(cloid)
                except (ExecutionRefusal, TransportUnavailable) as exc:
                    echecs.append(f"annulation de {cloid} refusée — {exc}")
            rapport = safety.flatten(f"{why} — stops annulés, relecture")
    run._noter("mise_a_plat", flat=rapport["flat"], state=rapport["state"],
               stops_annules=annules, echecs=echecs,
               outstanding=rapport["outstanding"])
    return {"rapport": rapport, "stops_annules": annules, "echecs": echecs}


def lecture_finale(run) -> dict:
    """Une lecture de l'état final, et ce qu'elle établit."""
    executor = run.safety.executor
    try:
        lu = executor.reading()
    except (ExecutionRefusal, TransportUnavailable) as exc:
        return {"exploitable": False, "t": run._now(),
                "cause": f"lecture refusée — {exc}"}
    connus = {o["oid"] for o in executor.orders().values()
              if o["oid"] is not None}
    fills = lu["fills"]
    exploitable = isinstance(fills, list)
    position = sum(abs(p["net"]) for p in lu["positions"])
    # §2quater.2.7 (b), révision R9 : la fenêtre du NOYAU, et elle seule.
    # Un fill d'`oid` inconnu antérieur est compté à part, jamais ignoré.
    debut = fill_window_start(executor.journal.read())
    inconnus = [f for f in fills if f["oid"] not in connus] \
        if exploitable else []
    anciens = sum(1 for f in inconnus
                  if historical_fill(f.get("time"), debut))
    return {"exploitable": exploitable, "t": run._now(),
            "position": 0 if position <= _EPS else position,
            "ordres_ouverts": len(lu["open"]),
            "fills_oid_inconnu": len(inconnus) - anciens
            if exploitable else None,
            "fills_historiques": anciens if exploitable else None,
            "en_vol": len(run.safety.outstanding()),
            "cause": "" if exploitable else "historique de fills inexploitable"}


def deux_lectures(run, *, ecart_s, pause) -> dict:
    """C9 : deux lectures séparées d'au moins `ecart_s`, et leur classe."""
    lectures = [lecture_finale(run)]
    pause(ecart_s)
    lectures.append(lecture_finale(run))
    if not all(l["exploitable"] for l in lectures) \
            or lectures[1]["t"] - lectures[0]["t"] < ecart_s:
        causes = [l["cause"] for l in lectures if l["cause"]]
        classe, preuve = INCONNU, ("lecture finale inexploitable : "
                                   f"{causes}" if causes else
                                   f"lectures trop proches (< {ecart_s} s)")
    elif any(l["position"] or l["ordres_ouverts"] or l["fills_oid_inconnu"]
             or l["en_vol"] for l in lectures):
        classe, preuve = CONTREDIT, f"état final non plat : {lectures}"
    else:
        classe, preuve = ETABLI, "deux lectures plates, sans ordre ni inconnu"
    run._noter("lectures_finales", lectures=lectures, ecart_s=ecart_s,
               classe=classe, cause=preuve)
    return {"lectures": lectures, "constat": constat(classe, preuve)}


def _brut(transport, corps, causes):
    """La réponse brute ; une panne ajoute sa cause NOMMÉE à `causes`."""
    try:
        return transport._info({**corps, "user": transport.account_address})
    except Exception as exc:                            # noqa: BLE001
        causes.append(f"{corps['type']} : {type(exc).__name__}: {exc}")
        return None


def comptabilite(run, *, solde_avant, debut_ms) -> dict:
    """C10 : les fills bruts de nos `oid`, le funding, et le rapprochement."""
    transport = run._transport
    #: LES `oid` DE CE RUN, ET D'AUCUN AUTRE : ceux que son SEGMENT accuse.
    #: Un journal qui prolonge celui d'une campagne antérieure en porte les
    #: ordres ; leurs fills ne sont pas les comptes de ce canary.
    oids = {l["oid"] for l in segment(Journal(run.journal_path).read(),
                                      run.plan["strategy_id"])
            if l.get("event") == "ack" and l.get("oid") is not None}
    causes = []
    fills, flux = _brut(transport, {"type": "userFills"}, causes), _brut(
        transport, {"type": "userFunding", "startTime": debut_ms}, causes)
    apres = valeur_du_compte(transport)
    if apres is None:
        causes.append("accountValue illisible")
    lignes = funding = None
    if fills is not None and flux is not None:
        try:
            lignes = [{"oid": f["oid"], "px": float(f["px"]),
                       "sz": float(f["sz"]), "fee": float(f["fee"]),
                       "closed_pnl": float(f["closedPnl"]), "time": f["time"]}
                      for f in fills if f["oid"] in oids]
            funding = sum(float(e["delta"]["usdc"]) for e in flux
                          if e["delta"]["coin"] == run.plan["instrument"])
        except (TypeError, KeyError, ValueError) as exc:
            lignes = funding = None
            causes.append(f"fills ou funding mal formés : {type(exc).__name__}")
    if read_quantity(solde_avant) is None and not zero_reel(solde_avant):
        causes.append(f"solde de référence illisible : {solde_avant!r}")
    if causes:
        comptes = {"constat": constat(INCONNU, f"comptes illisibles : {causes}"),
                   "fills": lignes, "frais": None, "funding": None,
                   "pnl_net": None, "avant": solde_avant, "apres": apres}
    else:
        frais = sum(l["fee"] for l in lignes)
        pnl = sum(l["closed_pnl"] for l in lignes) - frais + funding
        ecart = (apres - solde_avant) - pnl
        classe = ETABLI if round(abs(ecart), 9) <= TOLERANCE_USD else CONTREDIT
        comptes = {"constat": constat(classe, f"variation {apres - solde_avant}"
                                              f" ; P&L net {pnl} ; écart {ecart}"),
                   "fills": lignes, "frais": frais, "funding": funding,
                   "pnl_net": pnl, "avant": solde_avant, "apres": apres}
    run._noter("comptabilite", **{k: v for k, v in comptes.items()
                                   if k != "constat"},
               classe=comptes["constat"]["classe"],
               cause=comptes["constat"]["preuve"])
    return comptes
