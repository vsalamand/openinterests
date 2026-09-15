"""EXPIRER UNE INTENTION DONT LA FENÊTRE EST CLOSE — constater, jamais créer.

`MACHINE-V2.md` §2quinquies.4, table des fins locales ; brief
`docs/tranches/2026-09-15-expirer-une-intention.md`.

« Une ligne `expirée` (raison `fenêtre`) CONSTATE le fait, ne le crée pas. »
L'écrivain n'expire donc qu'une intention VIVANTE — proposée, ni consommée,
ni terminée — dont le `not_after` est dépassé à l'instant FOURNI, et la
ligne porte cet instant et ce `not_after` : tout lecteur du seul registre
refait la comparaison (`lifecycle.fin_locale`).

Une intention approuvée mais non consommée est vivante : elle expire aussi.
Une intention consommée n'expire jamais — une expiration posée sur elle
serait un défaut de fichier.

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il ne lit aucune horloge, n'écrit ni `proposée`, ni `consommée`, ni
`issue`, et n'expire pas au redémarrage : cette raison référence le journal
d'exécution, et relève de la livraison qui le lit.
"""
from __future__ import annotations

from ..execution import ExecutionRefusal
from . import registry
from .lifecycle import EXPIREE, FENETRE, VIVANTE, fin_locale
from .recording import HaltingWriter


class Expirer(HaltingWriter):
    """L'écrivain d'`intentions.jsonl` qui constate les expirations."""

    def expire_fenetre(self, intention_id: str, maintenant) -> dict:
        """Constate l'expiration de fenêtre ; rend la ligne écrite.

        Tout refus précède l'écriture : le registre ne bouge pas d'un octet.
        """
        self._refuse_si_brise()
        fin = fin_locale(registry.read(self.path), intention_id)
        if fin["fin"] != VIVANTE:
            raise ExecutionRefusal(
                f"{intention_id} {fin['fin']} ({fin['raison']}) — seule une "
                f"intention vivante expire")
        not_after = fin["proposition"].get("not_after")
        try:
            close = maintenant > not_after
        except TypeError:
            close = False
        if not close:
            raise ExecutionRefusal(
                f"{intention_id} dans sa fenêtre à {maintenant!r} (not_after "
                f"{not_after!r}) — une expiration se constate, elle ne se crée "
                f"pas")
        try:
            return self._writer.append({
                "event": EXPIREE, "intention_id": intention_id,
                "raison": FENETRE, "constatee_a": maintenant,
                "not_after": not_after})
        except Exception as exc:                # noqa: BLE001
            self._brise = f"écriture de l'expiration levée ({exc})"
            raise
