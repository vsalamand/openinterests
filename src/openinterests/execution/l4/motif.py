"""LE MOTIF D'UN REFUS PAPER — optionnel, enregistré, et sans autre effet.

Contrat MVP 1 paper, §4 : après un refus, Vincent peut donner un motif
(`Market context`, `Risk`, `Signal quality`, `Existing exposure`,
`Unavailable`, `Other`). Le motif ne change jamais la stratégie ni son
issue simulée ; il est seulement enregistré, pour être lu.

UN FICHIER À PART, UN ÉCRIVAIN UNIQUE
-------------------------------------
Le motif n'est PAS une décision : il ne va pas dans `decisions.jsonl`, dont
les événements restent `approuvée`, `refusée`, `publiée`. Il va dans
`motifs.jsonl`, dont le service d'approbation — seul lecteur des appuis —
est l'unique écrivain, sous le verrou exclusif du registre. Le pilote paper
le lit ; il ne l'écrit jamais.

LES CONDITIONS, DANS L'ORDRE
----------------------------
Identité admise, chat attendu, registres lisibles, donnée `m:<nonce>:<k>`
bien formée, proposition PAPER unique sous ce nonce, décision `refusée`
présente, aucun motif déjà enregistré. Toute autre situation : une réponse
courte, aucune ligne.
"""
from __future__ import annotations

from openinterests.simulation.model import REASONS
from ..execution import ExecutionRefusal
from . import registry
from .recording import HaltingWriter

MOTIF = "m"
MOTIFS = "motifs.jsonl"
PAPIER = "paper"


def _entier(valeur) -> bool:
    return isinstance(valeur, int) and not isinstance(valeur, bool)


def _refus(reponse: str) -> dict:
    return {"accepte": False, "reponse": reponse, "proposition": None,
            "motif": None, "nonce": None}


def est_un_motif(appui) -> bool:
    return isinstance(appui, dict) and str(appui.get("data", "")).startswith(MOTIF + ":")


def juger_motif(appui, *, admis, intentions, decisions, motifs) -> dict:
    """Le verdict d'un appui de motif ; jamais d'écriture."""
    message = appui.get("message") if isinstance(appui.get("message"), dict) else {}
    chat = message.get("chat") if isinstance(message.get("chat"), dict) else {}
    auteur = appui.get("from") if isinstance(appui.get("from"), dict) else {}
    if not (_entier(admis.get("from_id")) and _entier(auteur.get("id"))
            and auteur["id"] == admis["from_id"]):
        return _refus("Not authorized.")
    if not (_entier(admis.get("chat_id")) and _entier(chat.get("id"))
            and chat["id"] == admis["chat_id"]):
        return _refus("Not authorized in this chat.")
    for etat in (intentions, decisions):
        if not isinstance(etat, dict) or etat.get("verdict") != registry.INTACT:
            return _refus("Nothing recorded: registry unreadable.")
    if motifs.get("verdict") not in (registry.INTACT, registry.ABSENT):
        return _refus("Nothing recorded: reasons registry unreadable.")
    parties = str(appui.get("data", "")).split(":")
    if len(parties) != 3:
        return _refus("Unknown reason.")
    _, nonce, rang = parties
    if not nonce or not rang.isdigit() or int(rang) >= len(REASONS):
        return _refus("Unknown reason.")
    propositions = [l for l in intentions["lines"]
                    if l.get("event") == "proposée" and l.get("nonce") == nonce]
    if len(propositions) != 1 or propositions[0].get("network") not in (PAPIER, "demo"):
        return _refus("Unknown signal.")
    proposition = propositions[0]
    ident = proposition.get("intention_id")
    if not any(l.get("event") == "refusée" and l.get("intention_id") == ident
               for l in decisions["lines"]):
        return _refus("Only a rejected signal takes a reason.")
    if any(l.get("intention_id") == ident for l in motifs["lines"]):
        return _refus("Reason already recorded.")
    return {"accepte": True, "reponse": "Reason recorded.",
            "proposition": proposition, "motif": REASONS[int(rang)],
            "nonce": nonce}


class MotifWriter(HaltingWriter):
    """L'écrivain de `motifs.jsonl` : une ligne par refus, jamais réécrite."""

    def enregistrer(self, verdict: dict) -> dict:
        self._refuse_si_brise()
        if not verdict.get("accepte"):
            raise ExecutionRefusal("un motif refusé ne s'enregistre pas")
        try:
            return self._writer.append({
                "event": "motif",
                "intention_id": verdict["proposition"]["intention_id"],
                "nonce": verdict["nonce"], "motif": verdict["motif"]})
        except Exception as exc:                        # noqa: BLE001
            self._brise = f"écriture du motif levée ({exc})"
            raise
