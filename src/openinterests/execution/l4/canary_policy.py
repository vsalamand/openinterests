"""LA POLITIQUE D'APPROBATION SCRIPTÉE — `policy:<hash>`, jamais sur mainnet.

`MACHINE-V2.md` §2quinquies.7 (« en `paper` et `testnet`, une politique
scriptée pré-enregistrée `policy:<hash>` est admise — approuve, refuse et
laisse expirer selon une règle déterministe ») et §2quater.6 (répétition
générale : un refus, une expiration, un clic tardif, une approbation) ;
brief `docs/tranches/2026-09-18-repeter-le-canary-hors-ligne.md`.

UNE RÈGLE, SON EMPREINTE, ET RIEN D'AUTRE
------------------------------------------
La politique est une liste fermée de gestes, un par fiche proposée, dans
l'ordre. Son empreinte est l'origine de l'approbateur que le plan porte :
une politique qui n'est pas celle du plan ne décide rien. Au-delà de la
liste, le geste est « laisser expirer ».

ELLE TIENT LE RÔLE DU RÉCEPTEUR, AVEC SES GARDES
-------------------------------------------------
Elle est le crochet d'annonce du run : `derouler` l'appelle à chaque fiche
proposée. Elle écrit par le vrai `Decideur`, après avoir vérifié la fenêtre
de la fiche à l'instant fourni — la condition *(v)* du récepteur. Un clic
tardif est tenté à la fiche suivante, quand la précédente a expiré : il
n'écrit rien, et c'est noté.

CHAQUE GESTE EST CONSIGNÉ DEUX FOIS, ET LES DEUX SE RELISENT
-------------------------------------------------------------
En mémoire, pour la scène qui la tient ; durablement, par le `noter` fourni
— le journal d'acceptation du run — pour que le rapport et sa relecture
sachent ce que la politique a fait, geste par geste, sans la croire.

CE QU'ELLE NE FAIT PAS
-----------------------
Elle ne parle à personne, ne lit aucun jeton, et refuse structurellement
le mainnet, où seul Vincent approuve.
"""
from __future__ import annotations

import hashlib
import json

from ..execution import ExecutionRefusal
from .decision import dans_la_fenetre
from .deciding import Decideur

APPROUVER, REFUSER, EXPIRER, TARD = (
    "approuver", "refuser", "laisser_expirer", "cliquer_tard")
GESTES = (APPROUVER, REFUSER, EXPIRER, TARD)
VERDICTS = {APPROUVER: "approuvée", REFUSER: "refusée"}


def politique(gestes) -> dict:
    """La politique fermée, validée."""
    if not isinstance(gestes, (list, tuple)) or not gestes \
            or any(g not in GESTES for g in gestes):
        raise ExecutionRefusal(f"gestes {gestes!r} : une liste non vide de "
                               f"{GESTES}")
    return {"schema": "canary-policy/1", "gestes": list(gestes)}


def origine(regle) -> str:
    """`policy:<sha256>` — ce que le plan doit porter comme approbateur."""
    return "policy:" + hashlib.sha256(json.dumps(
        regle, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class PolitiqueScriptee:
    """Le crochet d'annonce du runner, qui décide selon la règle."""

    def __init__(self, regle, *, plan, decisions_path, now, noter=None):
        if plan["network"] == "mainnet":
            raise ExecutionRefusal("une politique scriptée n'approuve jamais "
                                   "sur mainnet — refus structurel")
        if not isinstance(regle, dict):
            raise ExecutionRefusal(f"politique {type(regle).__name__} : un "
                                   f"objet canary-policy/1 attendu")
        if plan["approver"] != origine(politique(regle.get("gestes"))) \
                or regle != politique(regle["gestes"]):
            raise ExecutionRefusal("cette politique n'est pas l'approbateur "
                                   "du plan — elle ne décide rien")
        self._gestes, self._now, self._noter = list(regle["gestes"]), now, noter
        self._decideur = Decideur(decisions_path, now=now)
        self._tardive, self._rang = None, 0
        self.journal = []

    def fermer(self) -> None:
        self._decideur.close()

    def _decider(self, proposee, geste) -> str:
        if not dans_la_fenetre(proposee, self._now()):
            return "hors fenêtre — aucune ligne"
        self._decideur.enregistrer({"verdict": VERDICTS[geste],
                                    "proposition": proposee})
        return VERDICTS[geste]

    def _consigner(self, intention_id, geste, issue) -> None:
        self.journal.append((intention_id, geste, issue))
        if self._noter is not None:
            self._noter("politique", intention_id=intention_id, geste=geste,
                        issue=issue)

    def __call__(self, proposee) -> None:
        if self._tardive is not None:
            self._consigner(self._tardive["intention_id"], TARD,
                            self._decider(self._tardive, APPROUVER))
            self._tardive = None
        geste = (self._gestes[self._rang] if self._rang < len(self._gestes)
                 else EXPIRER)
        self._rang += 1
        if geste == TARD:
            self._tardive, issue = proposee, "reporté"
        elif geste == EXPIRER:
            issue = "aucune ligne"
        else:
            issue = self._decider(proposee, geste)
        self._consigner(proposee["intention_id"], geste, issue)
