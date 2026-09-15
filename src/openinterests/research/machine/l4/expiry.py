"""EXPIRER UNE INTENTION NON CONSOMMÉE — constater, jamais créer.

`MACHINE-V2.md` §2quinquies.4, table des fins locales ; briefs
`docs/tranches/2026-09-15-expirer-une-intention.md` (fenêtre) et
`docs/tranches/2026-09-15-fins-journal-execution.md` (reprise).

« Une ligne `expirée` CONSTATE le fait, ne le crée pas. » L'écrivain
n'expire donc qu'une intention VIVANTE — proposée, ni consommée, ni
terminée — et chaque ligne porte de quoi la redériver
(`lifecycle.fin_locale`) :

- raison `fenêtre` : l'instant FOURNI dépasse `not_after` ; la ligne porte
  cet instant et ce `not_after` ;
- raison `restart` : l'intention n'était pas consommée au redémarrage, que
  sa fenêtre soit close ou non ; la ligne référence la dernière ligne
  `block` « reprise après arrêt » que `Safety.recover` écrit dans le journal
  d'exécution — son numéro et son horodatage.

Une intention approuvée mais non consommée est vivante : elle expire aussi.
Une intention consommée n'expire jamais.

LE JOURNAL D'EXÉCUTION EST LU, JAMAIS RÉPARÉ
--------------------------------------------
Il ne lit aucune horloge, n'écrit ni `proposée`, ni `consommée`, ni
`issue`, et ne touche pas le journal d'exécution : `quarantine_torn_tail`
le réécrirait.
"""
from __future__ import annotations

from pathlib import Path

from ..execution import ExecutionRefusal, Journal
from . import registry
from .lifecycle import EXPIREE, FENETRE, RESTART, VIVANTE, fin_locale
from .recording import HaltingWriter

#: La raison que `Safety.recover` écrit dans la ligne `block` du redémarrage.
REPRISE = "reprise après arrêt"


class Expirer(HaltingWriter):
    """L'écrivain d'`intentions.jsonl` qui constate les expirations."""

    def __init__(self, intentions_path, *, journal_path=None):
        super().__init__(intentions_path)
        self._journal = None if journal_path is None else Path(journal_path)

    def _vivante(self, intention_id: str) -> dict:
        fin = fin_locale(registry.read(self.path), intention_id)
        if fin["fin"] != VIVANTE:
            raise ExecutionRefusal(
                f"{intention_id} {fin['fin']} ({fin['raison']}) — seule une "
                f"intention vivante expire")
        return fin["proposition"]

    def _ecrire(self, ligne: dict) -> dict:
        try:
            return self._writer.append(ligne)
        except Exception as exc:                # noqa: BLE001
            self._brise = f"écriture de l'expiration levée ({exc})"
            raise

    def expire_fenetre(self, intention_id: str, maintenant) -> dict:
        """Constate l'expiration de fenêtre ; rend la ligne écrite.

        Tout refus précède l'écriture : le registre ne bouge pas d'un octet.
        """
        self._refuse_si_brise()
        not_after = self._vivante(intention_id).get("not_after")
        try:
            close = maintenant > not_after
        except TypeError:
            close = False
        if not close:
            raise ExecutionRefusal(
                f"{intention_id} dans sa fenêtre à {maintenant!r} (not_after "
                f"{not_after!r}) — une expiration se constate, elle ne se crée "
                f"pas")
        return self._ecrire({
                "event": EXPIREE, "intention_id": intention_id,
                "raison": FENETRE, "constatee_a": maintenant,
                "not_after": not_after})

    def expire_restart(self, intention_id: str) -> dict:
        """Constate l'expiration de reprise ; rend la ligne écrite.

        La preuve du redémarrage est la dernière ligne `block` « reprise
        après arrêt » du journal d'exécution, LU : absent, illisible ou sans
        reprise, rien ne prouve le redémarrage et rien n'est écrit.
        """
        self._refuse_si_brise()
        self._vivante(intention_id)
        if self._journal is None or not self._journal.is_file():
            raise ExecutionRefusal(
                f"journal d'exécution absent ({self._journal}) — aucune "
                f"reprise à référencer")
        try:
            lignes = Journal(self._journal).read()
        except ExecutionRefusal as exc:
            raise ExecutionRefusal(
                f"journal d'exécution illisible ({exc}) — aucune reprise à "
                f"référencer") from exc
        reprises = [(numero, ligne) for numero, ligne in enumerate(lignes, 1)
                    if ligne.get("event") == "block"
                    and ligne.get("why") == REPRISE]
        if not reprises:
            raise ExecutionRefusal(
                f"aucune ligne block « {REPRISE} » dans le journal "
                f"d'exécution — rien ne prouve le redémarrage")
        numero, bloc = reprises[-1]
        return self._ecrire({
            "event": EXPIREE, "intention_id": intention_id,
            "raison": RESTART, "block": {"ligne": numero, "t": bloc.get("t")}})
