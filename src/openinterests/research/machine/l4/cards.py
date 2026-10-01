"""A CARD OPENED ON DEMAND — the proposal's buttons live on their own message.

Vincent, 2026-09-30 (Momentum Breakout): a scan sends ONE list; the card of
a plan is sent only when its button on that list is pressed. The proposal
line names the LIST as its message; the card is a second message, sent by
the approval service — the only reader of the presses — and recorded here,
in the service's own file, so that the six conditions of `approval_click`
accept Approve, Confirm and Reject on that card and on no other message.

ONE CARD PER INTENTION. A second press on the same button opens nothing:
the card already open stays the plan's only card.

An opening is judged exactly as a first « Approve » press would be — the
identity, the chat, a live proposal under this nonce not yet decided, the
list message it names, its window — and writes nothing but the card line.
"""
from __future__ import annotations

from ..execution import ExecutionRefusal
from . import registry
from .approval_click import APPROUVER, REFUSE, juger_appui
from .recording import HaltingWriter

CARTES = "cartes.jsonl"
CARTE = "carte ouverte"
#: The gesture of the list's buttons, a prefix of `callback_data`.
OUVRIR = "o"
OUVERTE, DEJA_OUVERTE = "carte ouverte", "carte déjà ouverte"


def est_une_ouverture(appui) -> bool:
    return (isinstance(appui, dict)
            and str(appui.get("data", "")).partition(":")[0] == OUVRIR)


def cartes_ouvertes(etat) -> dict:
    """`{intention_id: message_id}` of every card recorded; a registry not
    intact names no card, so no press on a card can be accepted."""
    if not isinstance(etat, dict) or etat.get("verdict") != registry.INTACT:
        return {}
    out = {}
    for ligne in etat["lines"]:
        if ligne.get("event") == CARTE:
            out.setdefault(ligne.get("intention_id"), ligne.get("message_id"))
    return out


def juger_ouverture(appui, *, admis, intentions, decisions, cartes, maintenant) -> dict:
    """The verdict of a press on a list button; never a write."""
    appui = appui if isinstance(appui, dict) else {}
    geste, _, nonce = str(appui.get("data", "")).partition(":")
    if geste != OUVRIR or not nonce:
        return {"verdict": REFUSE, "condition": "intention",
                "reponse": "This intention is no longer open.", "proposition": None}
    #: JUDGED AS A FIRST « APPROVE » ON THE LIST — the message the proposal
    #: names — with no card: the open card, if any, is answered below.
    verdict = juger_appui({**appui, "data": f"{APPROUVER}:{nonce}"}, admis=admis,
                          intentions=intentions, decisions=decisions,
                          maintenant=maintenant, premiers_appuis=frozenset())
    if verdict["verdict"] == REFUSE:
        return verdict
    ident = verdict["intention_id"]
    if ident in cartes:
        return {**verdict, "verdict": DEJA_OUVERTE, "message_id": cartes[ident]}
    return {**verdict, "verdict": OUVERTE}


class CarteWriter(HaltingWriter):
    """The writer of `cartes.jsonl`: one line per card, never a second one."""

    def enregistrer(self, intention_id: str, nonce: str, message_id: int,
                    instant: "str | None" = None) -> dict:
        """`instant`: when the card was opened (UTC text) — the first moment
        Vincent is known to have seen the plan, for the delay record."""
        self._refuse_si_brise()
        if intention_id in cartes_ouvertes(registry.read(self.path)):
            raise ExecutionRefusal(f"{intention_id} already has its card")
        ligne = {"event": CARTE, "intention_id": intention_id, "nonce": nonce,
                 "message_id": message_id}
        if instant is not None:
            ligne["at"] = instant
        try:
            return self._writer.append(ligne)
        except Exception as exc:                        # noqa: BLE001
            self._brise = f"écriture de la carte levée ({exc})"
            raise
