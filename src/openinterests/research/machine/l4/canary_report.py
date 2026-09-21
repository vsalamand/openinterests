"""JUGER UN RUN DU CANARY — quatorze critères, quatre classes, un verdict.

`MACHINE-V2.md` §2quater.2.7 (R6, N1, N7–N9) ; brief
`docs/tranches/2026-09-17-juger-un-run-du-canary.md`.

D'ABORD LES CLASSES, ENSUITE LE VERDICT
----------------------------------------
Chaque critère C1–C14 reçoit exactement une classe — établi, contredit,
inconnu, non établi — donnée par le chemin effectivement exercé. « Non
exercé » est une sous-classe de « non établi ». Le verdict se lit ensuite,
par priorité : un inconnu → NON TERMINÉ ; une contradiction → FAIL ; un
requis non établi → NON TERMINÉ ; une exécution → PASS ; sinon NON OUVERT.
Le verdict ne réécrit jamais une classe, et chaque constat reste visible à
côté de lui : jamais « PASS avec réserve ».

C13 NE SE DÉCLARE PAS, IL SE DÉRIVE
------------------------------------
« Aucun état inconnu résiduel » est l'absence d'inconnu parmi les autres
critères. Un appelant qui le fournirait tiendrait le même fait à deux
endroits : il est refusé.

AUCUNE EXÉCUTION NE SE PROUVE PAR VACUITÉ
------------------------------------------
Chaque intention consommée est non envoyée prouvée, rejetée sans `oid`, ou
accusée et réconciliée à zéro fill ; les deux lectures finales sont
exploitables, plates, sans fill d'`oid` inconnu daté dans la fenêtre du
run (révision R9). Sinon on ne sait pas.

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il ne lit ni réseau, ni journal, ni horloge : il juge des constats FOURNIS
et publie le rapport. Rassembler les constats est le travail du runner.
"""
from __future__ import annotations

import hashlib
import json
from types import MappingProxyType

from ..execution import ExecutionRefusal, read_quantity, write_durably

ETABLI, CONTREDIT, INCONNU, NON_ETABLI = (
    "établi", "contredit", "inconnu", "non établi")
CLASSES = (ETABLI, CONTREDIT, INCONNU, NON_ETABLI)
PASS, FAIL, NON_TERMINE, NON_OUVERT = (
    "PASS", "FAIL", "NON TERMINÉ", "NON OUVERT")

#: LES QUATORZE CRITÈRES et leur niveau de preuve, recopiés du tableau de
#: §2quater.2.7 : un H ou un T n'est jamais lu comme un M.
CRITERES = MappingProxyType({
    "C1": ("compte dédié, clé d'agent seule, retrait refusé", "T puis M"),
    "C2": ("réseau déclaré, hash du GO = hash du plan", "H + M"),
    "C3": ("dépôt lu = solde attendu avant le premier ordre", "M"),
    "C4": ("intention durable avant l'appel réseau", "H + M"),
    "C5": ("association cloid ↔ oid durable à l'accusé", "M"),
    "C6": ("protection reduce-only acceptée dans la cadence", "M"),
    "C7": ("fermeture reduce-only sur la position relue", "M"),
    "C8": ("mise à plat terminale §2ter.2.6", "M"),
    "C9": ("état final prouvé par deux lectures", "M"),
    "C10": ("comptabilité rapprochée à accountValue", "M"),
    "C11": ("coupe-circuit armé, désarmé par le GO, réarmé", "H + M"),
    "C12": ("aucun ordre hors plan au transport", "M"),
    "C13": ("aucun état inconnu résiduel", "M"),
    "C14": ("rapport hashé publié, métriques 6 et 7", "—"),
})
#: Requis sans exécution (N7), plus C4, C5, C10 s'ils ont été exercés.
REQUIS_SANS_EXECUTION = ("C1", "C2", "C3", "C9", "C11", "C12", "C13",
                         "C14")
REQUIS_SI_EXERCES = ("C4", "C5", "C10")
DERIVE = "C13"

INTENTIONS = ("proposees", "decidees", "consommees",
              "non_envoyees_prouvees", "rejetees")
METRIQUE_7 = ("capital_depose", "frais", "funding", "pnl_net", "perte_max",
              "duree_exposition_s", "couts_transfert")

#: Les trois fins d'une intention consommée qui prouvent « aucune
#: exécution » (§2quater.2.7 (a)).
NON_ENVOYEE, REJETEE, ACCUSEE = "non_envoyée", "closed rejected", "ack"


def constat(classe, preuve, *, exerce=True) -> dict:
    """Un constat : sa classe, sa preuve, et s'il a été exercé."""
    if classe not in CLASSES:
        raise ExecutionRefusal(f"classe {classe!r} hors de {CLASSES}")
    if not isinstance(preuve, str) or not preuve:
        raise ExecutionRefusal("un constat sans preuve nommée n'en est pas un")
    if exerce is not True and (exerce is not False or classe != NON_ETABLI):
        raise ExecutionRefusal(
            "« non exercé » est une sous-classe de « non établi », et rien "
            "d'autre")
    return {"classe": classe, "preuve": preuve, "exerce": exerce}


def juger(constats: dict, *, execution: bool) -> dict:
    """Les quatorze classes, le verdict et la liste des constats."""
    if execution is not True and execution is not False:
        raise ExecutionRefusal(f"exécution {execution!r} : vrai ou faux")
    inconnus_cles = set(constats) - set(CRITERES)
    if inconnus_cles or DERIVE in constats:
        raise ExecutionRefusal(
            f"critères refusés {sorted(inconnus_cles | ({DERIVE} & set(constats)))}"
            f" — hors de C1–C14, ou C13 que seul le juge dérive")
    classes = {}
    for critere in CRITERES:
        if critere == DERIVE:
            continue
        fourni = constats.get(critere)
        if fourni is None:
            #: UNE PREUVE ABSENTE N'EST NI UNE CONTRADICTION NI UN INCONNU.
            classes[critere] = constat(NON_ETABLI, "aucun constat produit")
            continue
        if not isinstance(fourni, dict) or set(fourni) != {
                "classe", "preuve", "exerce"}:
            raise ExecutionRefusal(
                f"{critere} : constat mal formé {fourni!r} — il se construit "
                f"par `constat`")
        classes[critere] = constat(fourni["classe"], fourni["preuve"],
                                   exerce=fourni["exerce"])
    inconnus = [c for c, k in classes.items() if k["classe"] == INCONNU]
    classes[DERIVE] = (constat(INCONNU, f"inconnus : {inconnus}") if inconnus
                       else constat(ETABLI, "aucun critère inconnu"))
    requis = set(CRITERES) if execution else set(REQUIS_SANS_EXECUTION) | {
        c for c in REQUIS_SI_EXERCES if classes[c]["exerce"]}
    def portant(classe):
        return [c for c in CRITERES if classes[c]["classe"] == classe]
    if portant(INCONNU):
        verdict = NON_TERMINE
    elif portant(CONTREDIT):
        verdict = FAIL
    elif [c for c in portant(NON_ETABLI) if c in requis]:
        verdict = NON_TERMINE
    else:
        verdict = PASS if execution else NON_OUVERT
    criteres = {c: {**classes[c], "libelle": CRITERES[c][0],
                    "niveau": CRITERES[c][1], "requis": c in requis}
                for c in CRITERES}
    return {"verdict": verdict, "execution": execution,
            "criteres": criteres,
            "constats": [{"critere": c, **criteres[c]} for c in CRITERES
                         if criteres[c]["classe"] != ETABLI]}


def zero_reel(valeur) -> bool:
    """Un zéro NUMÉRIQUE, entier ou flottant — jamais `False`, qui vaut
    `0` pour Python et ne dit rien de ce qu'une lecture a rendu. C'est la
    seule comparaison à zéro de la preuve d'absence d'exécution."""
    return type(valeur) in (int, float) and valeur == 0


def execution_etablie(issues, lectures) -> "bool | None":
    """Une exécution a-t-elle eu lieu ? `None` quand on ne peut pas le dire.

    `issues` : une entrée par intention consommée — `issue`, `oid`,
    `fills` (quantité réconciliée par `oid`, `None` si non réconciliée).
    `lectures` : les deux lectures finales — `exploitable`, `position`,
    `fills_oid_inconnu`.
    """
    if any(read_quantity(i.get("fills")) is not None for i in issues):
        return True
    for i in issues:
        fin, oid, fills = i.get("issue"), i.get("oid"), i.get("fills")
        prouvee = (fin == NON_ENVOYEE and oid is None
                   or fin == REJETEE and oid is None
                   or fin == ACCUSEE and isinstance(oid, int)
                   and not isinstance(oid, bool)
                   and zero_reel(fills))
        if not prouvee:
            return None
    if len(lectures) != 2 or not all(
            l.get("exploitable") is True and zero_reel(l.get("position"))
            and zero_reel(l.get("fills_oid_inconnu")) for l in lectures):
        return None
    return False


def _ferme(nom, valeurs, champs, *, entier) -> dict:
    if not isinstance(valeurs, dict) or set(valeurs) != set(champs):
        raise ExecutionRefusal(f"{nom} : champs {champs} exactement")
    for champ, valeur in valeurs.items():
        admis = (isinstance(valeur, int) and valeur >= 0 if entier
                 else valeur is None or isinstance(valeur, (int, float)))
        if isinstance(valeur, bool) or not admis:
            raise ExecutionRefusal(
                f"{nom}.{champ} = {valeur!r} : "
                f"{'entier positif' if entier else 'nombre, ou null si non constaté'}")
    return dict(valeurs)


def empreinte(corps) -> str:
    return hashlib.sha256(json.dumps(
        corps, sort_keys=True, ensure_ascii=False,
        separators=(",", ":")).encode("utf-8")).hexdigest()


def rapport(*, run, network, plan_sha256, journal_sha256, jugement,
            intentions, premier_fill, metrique_7) -> dict:
    """`CANARY-REPORT.json` : le jugement, les comptes, et son empreinte.

    Le premier fill (métrique 6) est un instant, ou `None` sans exécution.
    Un coût non constaté vaut `None`, jamais zéro (métrique 7).
    """
    if (premier_fill is None) == jugement["execution"]:
        raise ExecutionRefusal(
            "le premier fill et l'exécution jugée se contredisent")
    corps = {"schema": "canary-report/1", "run": run, "network": network,
             "plan_sha256": plan_sha256, "journal_sha256": journal_sha256,
             "verdict": jugement["verdict"],
             "constats": jugement["constats"],
             "criteres": jugement["criteres"],
             "intentions": _ferme("intentions", intentions, INTENTIONS,
                                  entier=True),
             "metrique_6": {"premier_fill": premier_fill,
                            "reseau": network},
             "metrique_7": _ferme("metrique_7", metrique_7, METRIQUE_7,
                                  entier=False),
             "exploratory": True}
    return {**corps, "sha256": empreinte(corps)}


def publier(chemin, document) -> str:
    """Écrit le rapport durablement, après avoir vérifié son empreinte."""
    corps = {k: v for k, v in document.items() if k != "sha256"}
    if document.get("sha256") != empreinte(corps):
        raise ExecutionRefusal("rapport altéré : son empreinte ne se recalcule pas")
    write_durably(chemin, json.dumps(document, sort_keys=True,
                                     ensure_ascii=False, indent=1) + "\n")
    return document["sha256"]
