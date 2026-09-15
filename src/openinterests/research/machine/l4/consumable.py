"""JUGER UN ACCORD CONSOMMABLE — hors écriture, hors horloge.

`MACHINE-V2.md` §2quinquies.4–5 ; brief
`docs/tranches/2026-09-15-l4c1-accord-consommable.md`.

CE QUE CE MODULE FAIT
----------------------
Il dit si une intention peut être consommée, à partir d'états DÉJÀ LUS
par `registry.read` et d'un instant FOURNI. Il n'ouvre aucun fichier, ne
prend aucun verrou, n'écrit aucune ligne : c'est une fonction de valeurs
vers un verdict, comme `decision.py` l'est pour la décision seule.

CE QU'IL NE FAIT PAS
--------------------
Il ne consomme rien. Qu'une intention soit consommable n'autorise aucun
ordre tant que la ligne `consommée` n'est pas durable. L'unité suivante
appellera ce jugement SOUS SON VERROU : un jugement rendu hors verrou peut
être périmé à l'instant où on l'écrit.

POURQUOI LA PREMIÈRE RAISON SEULEMENT
--------------------------------------
Chaque contrôle lit ce que le précédent a retenu : la décision n'a de sens
que pour une proposition trouvée, la publication que pour une décision
trouvée. « Toutes les raisons » n'existe pas au-delà de la première.
"""
from __future__ import annotations

from . import registry
from .decision import DECISION, dans_la_fenetre, manquants
from .intention import FIELDS, canonical_hash, validate
from .proposal import METADONNEES

PROPOSEE, APPROUVEE, REFUSEE, PUBLIEE = (
    "proposée", "approuvée", "refusée", "publiée")

#: LES FINS TERMINALES (§2quinquies.4, table des fins locales). `issue` n'y
#: figure pas : elle suit toujours une `consommée`, qui suffit déjà.
TERMINALES = ("consommée", "expirée", "invalidée")

#: Ce que le registre ajoute à chaque ligne, et les métadonnées que la
#: proposition y porte hors de la fiche (`proposal.METADONNEES`, importées).
#: La liste blanche de la fiche s'applique à tout le reste — et à rien de
#: moins.
_AJOUTS_DU_REGISTRE = ("event",) + registry.CHAIN + METADONNEES


def _refus(raison: str) -> dict:
    return {"consommable": False, "raison": raison, "proposition": None,
            "decision": None, "publication": None}


def _fiche(ligne: dict) -> dict:
    """La fiche que porte une ligne `proposée` : la ligne privée de ce que
    le registre y ajoute, et de RIEN d'autre. Un champ de trop doit rester
    visible pour que la liste blanche le refuse."""
    return {k: v for k, v in ligne.items() if k not in _AJOUTS_DU_REGISTRE}


def _portant(lignes, intention_id, *evenements) -> list:
    return [l for l in lignes if l.get("event") in evenements
            and l.get("intention_id") == intention_id]


def juger(intentions: dict, decisions: dict, intention_id: str,
          maintenant) -> dict:
    """L'intention est-elle consommable à l'instant FOURNI ?

    Rend `{"consommable", "raison", "proposition", "decision",
    "publication"}`. Un refus nomme sa première raison ; un accord rend les
    trois lignes retenues, prêtes à être consommées.
    """
    #: 1 · CE QU'ON NE SAIT PAS LIRE N'AUTORISE RIEN (§2quinquies.1.3).
    for nom, etat in (("intentions", intentions), ("décisions", decisions)):
        verdict = etat.get("verdict") if isinstance(etat, dict) else None
        if verdict != registry.INTACT:
            return _refus(f"registre des {nom} {verdict} — "
                          f"{(etat or {}).get('why', 'illisible')}")

    #: 2 · UNE ET UNE SEULE PROPOSITION, et elle se recalcule. Une
    #: proposition dupliquée ne dit pas laquelle la décision a lue.
    propositions = _portant(intentions["lines"], intention_id, PROPOSEE)
    if not propositions:
        return _refus(f"{intention_id} jamais proposée")
    if len(propositions) > 1:
        return _refus(f"{intention_id} proposée {len(propositions)} fois — "
                      f"on ne sait pas laquelle la décision a lue")
    fiche = _fiche(propositions[0])
    refus_de_forme = validate(fiche)
    if refus_de_forme:
        return _refus(f"fiche non conforme : {'; '.join(refus_de_forme)}")
    if canonical_hash(fiche) != fiche["hash"]:
        return _refus(f"le hash de {intention_id} ne se recalcule pas — la "
                      f"fiche a changé depuis qu'elle a été scellée")

    #: 3 · UNE CONSOMMATION PAR INTENTION, JAMAIS REJOUÉE (§2quinquies.1.4).
    fins = _portant(intentions["lines"], intention_id, *TERMINALES)
    if fins:
        return _refus(f"{intention_id} déjà terminale ({fins[0]['event']}) — "
                      f"une consommation par intention, jamais rejouée")

    #: 4 · UNE ET UNE SEULE DÉCISION, APPROUVÉE ET COMPLÈTE. La décision est
    #: binaire (§2quinquies.1.2) : deux décisions pour une intention ne
    #: disent pas laquelle vaut.
    candidates = _portant(decisions["lines"], intention_id,
                          APPROUVEE, REFUSEE)
    if not candidates:
        return _refus(f"aucune décision pour {intention_id}")
    if len(candidates) > 1:
        return _refus(f"décisions multiples pour {intention_id} "
                      f"({len(candidates)}) — une décision est binaire")
    decision = candidates[0]
    if decision["event"] != APPROUVEE:
        return _refus(f"{intention_id} refusée — un refus n'autorise rien")
    absents = manquants(decision, DECISION)
    if absents:
        return _refus(f"décision incomplète pour {intention_id} : {absents}")

    #: 5 · LA PUBLICATION CONCORDE AVEC CETTE DÉCISION-LÀ. Une `publiée`
    #: d'empreinte discordante n'autorise rien (§2quinquies.5.2).
    publication = next(
        (l for l in reversed(decisions["lines"])
         if l.get("event") == PUBLIEE
         and l.get("intention_id") == intention_id
         and l.get("nonce") == decision["nonce"]
         and l.get("decision_sha256") == decision.get("sha")), None)
    if publication is None:
        return _refus(f"aucune publication concordante pour {intention_id} "
                      f"— la décision n'est pas établie durable")

    #: 6 · LA FENÊTRE APPROUVÉE EST CELLE DE LA FICHE (§2quinquies.3), et
    #: elle est ouverte à l'instant fourni, bornes incluses.
    if (fiche["not_before"], fiche["not_after"]) != (
            decision["not_before"], decision["not_after"]):
        return _refus(f"la fenêtre de la décision n'est pas celle de la fiche "
                      f"de {intention_id} — l'approbation ne lie pas cet accord")
    if not dans_la_fenetre(decision, maintenant):
        return _refus(f"{intention_id} hors de sa fenêtre à {maintenant}")

    return {"consommable": True, "raison": "", "proposition": propositions[0],
            "decision": decision, "publication": publication}
