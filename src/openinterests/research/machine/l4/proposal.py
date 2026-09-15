"""PROPOSER ET IDENTIFIER UNE INTENTION — une seule vivante par clé.

`MACHINE-V2.md` §2quinquies.4 ; brief
`docs/tranches/2026-09-15-proposer-une-intention.md`.

L'ÉCRIVAIN DE `proposée` ET D'`invalidée`
------------------------------------------
Écrivain d'`intentions.jsonl` (§2quinquies.5.1) : il prend le verrou
exclusif à sa construction. Sous ce verrou, il relit le registre, puis
écrit `invalidée` pour l'intention encore vivante de la même clé
`(strategy_id, coin)` — AVANT la nouvelle proposition — et enfin
`proposée`. Une intention `consommée` sans `issue` est EN VOL : rien ne
l'efface, rien ne la remplace, et la proposition est refusée.

IDENTIFIER
----------
Le `cloid` de la fiche doit être celui que l'exécuteur enverra :
`client_id(strategy_id, coin, boundary, "open")`, importé, jamais recopié.
La ligne porte aussi le `nonce` que portera le bouton et, quand l'appelant
le fournit, le `message_id` du message qui affiche la fiche
(§2quinquies.8.3). Ces métadonnées vivent HORS de la fiche et de son
hash : la fiche est une liste blanche exacte (§2quinquies.2).

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il n'envoie aucun message, ne lit aucune horloge, n'écrit ni `consommée`,
ni `expirée`, ni `issue`.
"""
from __future__ import annotations

import secrets

from ..execution import ExecutionRefusal, client_id
from . import registry
from .intention import canonical_hash, validate
from .recording import HaltingWriter

PROPOSEE, INVALIDEE = "proposée", "invalidée"
CONSOMMEE, EXPIREE, ISSUE = "consommée", "expirée", "issue"

#: LES MÉTADONNÉES DE PROPOSITION, portées par la ligne `proposée` hors de
#: la fiche. Définies ICI, une fois : `consumable` les retire nommément
#: avant de valider la fiche, et rien d'autre.
METADONNEES = ("strategy_id", "nonce", "message_id")


def _nonce() -> str:
    return secrets.token_urlsafe(16)


class Proposer(HaltingWriter):
    """L'écrivain d'`intentions.jsonl` qui propose, et invalide ce qu'il
    remplace — rien d'autre."""

    def __init__(self, intentions_path, *, strategy_id, nonces=_nonce):
        if not isinstance(strategy_id, str) or not strategy_id:
            raise ExecutionRefusal(
                "strategy_id vide — la clé d'unicité n'existe pas")
        super().__init__(intentions_path)
        self._strategy_id = strategy_id
        self._nonces = nonces

    def _vivantes(self, lignes, coin) -> list:
        """Les intentions encore vivantes de la clé, après avoir refusé ce
        qui ne se remplace pas : l'intention en vol, l'incohérence."""
        evenements = {}
        for ligne in lignes:
            evenements.setdefault(ligne.get("intention_id"), set()).add(
                ligne.get("event"))
        vivantes = []
        for ligne in lignes:
            if ligne.get("event") != PROPOSEE or ligne.get("coin") != coin:
                continue
            ident = ligne.get("intention_id")
            if "strategy_id" not in ligne:
                raise ExecutionRefusal(
                    f"proposition {ident} sans strategy_id sur {coin} — sa "
                    f"clé est inconnue, rien ne la remplace")
            if ligne["strategy_id"] != self._strategy_id:
                continue
            fins = evenements[ident]
            if CONSOMMEE in fins:
                if {EXPIREE, INVALIDEE} & fins:
                    raise ExecutionRefusal(
                        f"{ident} consommée porte aussi une fin locale — "
                        f"registre incohérent, escalade")
                if ISSUE not in fins:
                    raise ExecutionRefusal(
                        f"{ident} consommée sans issue sur {coin} — en vol : "
                        f"rien ne l'efface, rien ne la remplace")
                continue
            if EXPIREE in fins or INVALIDEE in fins:
                continue
            vivantes.append(ident)
        if len(vivantes) > 1:
            raise ExecutionRefusal(
                f"{len(vivantes)} intentions vivantes sur ({self._strategy_id}, "
                f"{coin}) — registre incohérent, escalade")
        return vivantes

    def propose(self, fiche, *, boundary, message_id=None) -> dict:
        """Propose la fiche SCELLÉE ; rend la ligne `proposée` écrite.

        Tout refus précède toute écriture : le registre ne bouge pas d'un
        octet.
        """
        self._refuse_si_brise()
        refus = validate(fiche)
        if refus:
            raise ExecutionRefusal(f"fiche non conforme : {'; '.join(refus)}")
        if canonical_hash(fiche) != fiche["hash"]:
            raise ExecutionRefusal(
                "fiche non scellée ou altérée — son hash ne se recalcule pas")
        if isinstance(boundary, bool) or not isinstance(boundary, int):
            raise ExecutionRefusal(
                f"frontière {boundary!r} non entière — le cloid ne se dérive pas")
        attendu = client_id(self._strategy_id, fiche["coin"], boundary, "open")
        if fiche["cloid"] != attendu:
            raise ExecutionRefusal(
                f"cloid {fiche['cloid']} non dérivé par client_id ({attendu}) "
                f"— l'ordre partirait sous un autre identifiant")
        if message_id is not None and (isinstance(message_id, bool) or not isinstance(message_id, int) or message_id <= 0):
            raise ExecutionRefusal(
                f"message_id {message_id!r} n'est pas un identifiant de message")
        etat = registry.read(self.path)
        if etat["verdict"] != registry.INTACT:
            raise ExecutionRefusal(
                f"registre des intentions {etat['verdict']} : {etat['why']} — "
                f"on n'ajoute pas à une chaîne qu'on ne sait pas lire")
        lignes = etat["lines"]
        propositions = [l for l in lignes if l.get("event") == PROPOSEE]
        nonce = self._nonces()
        if any(l.get("intention_id") == fiche["intention_id"] for l in lignes):
            raise ExecutionRefusal(
                f"identifiant {fiche['intention_id']} déjà utilisé")
        if any(l.get("cloid") == fiche["cloid"] for l in propositions):
            raise ExecutionRefusal(f"cloid {fiche['cloid']} déjà proposé")
        if not isinstance(nonce, str) or not nonce or any(l.get("nonce") == nonce for l in propositions):
            raise ExecutionRefusal("nonce vide ou déjà utilisé")
        vivantes = self._vivantes(lignes, fiche["coin"])
        ligne = {**fiche, "event": PROPOSEE,
                 "strategy_id": self._strategy_id, "nonce": nonce}
        if message_id is not None:
            ligne["message_id"] = message_id
        try:
            for ancienne in vivantes:
                self._writer.append({
                    "event": INVALIDEE, "intention_id": ancienne,
                    "raison": "nouvelle proposition",
                    "remplacee_par": fiche["intention_id"]})
            return self._writer.append(ligne)
        except Exception as exc:                # noqa: BLE001
            #: ON NE DÉDUIT RIEN DE L'EXCEPTION : `invalidée` peut être écrite
            #: sans la nouvelle `proposée`. Rien n'est alors proposé, rien ne
            #: peut être consommé — et l'écrivain s'arrête.
            self._brise = f"écriture de la proposition levée ({exc})"
            raise
