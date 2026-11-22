"""LA FIN D'UNE INTENTION, DÉRIVÉE DES SEULES LIGNES DU REGISTRE.

`MACHINE-V2.md` §2quinquies.4, table des fins locales ; brief
`docs/tranches/2026-09-15-expirer-une-intention.md`.

UNE SEULE DÉRIVATION
--------------------
Dire qu'une intention est vivante, en vol, terminée ou incohérente se fait
ICI, et nulle part ailleurs : la proposition (qui invalide la vivante) et
l'expiration (qui ne constate que sur une vivante) la lisent. Deux
dérivations écrites côte à côte divergeraient le jour où l'une changerait.

Pur : aucun fichier ouvert, aucune horloge lue. Il juge un état déjà lu par
`registry.read`.

RELUE ET DÉRIVABLE
------------------
Une `expirée` de raison `fenêtre` n'est admise que si tout lecteur du seul
registre refait la comparaison : l'instant de constat qu'elle porte dépasse
le `not_after` de la proposition. Sinon la ligne affirme un fait que le
fichier ne prouve pas : incohérente.
"""
from __future__ import annotations

from . import registry

PROPOSEE, INVALIDEE, EXPIREE = "proposée", "invalidée", "expirée"
CONSOMMEE, ISSUE = "consommée", "issue"
FENETRE, RESTART = "fenêtre", "restart"
LOCALE, NON_ENVOYEE, INDETERMINEE = "locale", "non_envoyée", "indéterminée"

#: LES QUATRE CONDITIONS de la preuve de non-envoi (§2quinquies.5.4), dans
#: leur ordre. Définies ICI, une fois : l'écrivain de l'issue les calcule,
#: la dérivation les relit.
CONDITIONS = ("journal_lisible", "aucune_fin_tronquee", "ancrage_prolonge",
              "aucun_target_du_cloid")

ILLISIBLE, INCONNUE, INCOHERENTE = "illisible", "inconnue", "incohérente"
VIVANTE, EN_VOL, TERMINEE = "vivante", "en_vol", "terminée"


def _fin(fin, raison="", proposition=None) -> dict:
    return {"fin": fin, "raison": raison, "proposition": proposition}


def _issue_derivable(issue) -> bool:
    """Une issue LOCALE se redérive de ses conditions : `non_envoyée` les
    tient toutes, `indéterminée` nomme une condition qui ne tient pas. Une
    issue d'exchange recopie L1 et relève du câblage : elle n'est pas jugée
    ici."""
    if issue.get("nature") != LOCALE:
        return True
    conditions = issue.get("conditions")
    if not isinstance(conditions, dict) or set(conditions) != set(CONDITIONS):
        return False
    if issue.get("issue") == NON_ENVOYEE:
        return all(conditions[c] is True for c in CONDITIONS)
    if issue.get("issue") == INDETERMINEE:
        return (issue.get("condition") in CONDITIONS
                and conditions[issue["condition"]] is not True)
    return False


def fin_locale(intentions, intention_id) -> dict:
    """La fin de l'intention : `{"fin", "raison", "proposition"}`."""
    if not isinstance(intentions, dict) or intentions.get("verdict") != registry.INTACT:
        return _fin(ILLISIBLE, "registre des intentions non intact")
    lignes = {}
    for ligne in intentions["lines"]:
        if ligne.get("intention_id") == intention_id:
            lignes.setdefault(ligne.get("event"), []).append(ligne)
    if PROPOSEE not in lignes:
        return _fin(INCONNUE, "jamais proposée")
    if any(len(l) > 1 for l in lignes.values()):
        return _fin(INCOHERENTE, "une transition écrite deux fois")
    proposition = lignes[PROPOSEE][0]
    locales = [e for e in (INVALIDEE, EXPIREE) if e in lignes]
    if CONSOMMEE in lignes:
        if locales:
            return _fin(INCOHERENTE, "fin locale posée sur une consommée")
        if ISSUE in lignes:
            if not _issue_derivable(lignes[ISSUE][0]):
                return _fin(INCOHERENTE, "issue locale non dérivable de ses conditions")
            return _fin(TERMINEE, ISSUE, proposition)
        return _fin(EN_VOL, "consommée sans issue", proposition)
    if ISSUE in lignes:
        return _fin(INCOHERENTE, "issue sans consommation")
    if len(locales) > 1:
        return _fin(INCOHERENTE, "expirée et invalidée à la fois")
    if EXPIREE in lignes and lignes[EXPIREE][0].get("raison") == FENETRE:
        expiree = lignes[EXPIREE][0]
        try:
            prouvee = (expiree.get("not_after") == proposition.get("not_after")
                       and expiree.get("constatee_a") > proposition.get("not_after"))
        except TypeError:
            prouvee = False
        if not prouvee:
            return _fin(INCOHERENTE, "expiration de fenêtre non dérivable du registre")
    if EXPIREE in lignes and lignes[EXPIREE][0].get("raison") == RESTART:
        bloc = lignes[EXPIREE][0].get("block")
        numero = bloc.get("ligne") if isinstance(bloc, dict) else None
        if isinstance(numero, bool) or not isinstance(numero, int) or numero < 1:
            return _fin(INCOHERENTE, "expiration de reprise sans ligne block référencée")
    if EXPIREE in lignes and lignes[EXPIREE][0].get("raison") not in (FENETRE, RESTART):
        return _fin(INCOHERENTE, "raison d'expiration inconnue")
    if locales:
        return _fin(TERMINEE, locales[0], proposition)
    return _fin(VIVANTE, "", proposition)
