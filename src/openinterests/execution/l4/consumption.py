"""CONSOMMER UN ACCORD UNE SEULE FOIS — rattaché au journal d'exécution.

`MACHINE-V2.md` §2quinquies.4–5 ; brief
`docs/tranches/2026-09-15-l4c2-consommer-une-fois.md`.

UNE CONSOMMATION PAR INTENTION, MÊME À DEUX
--------------------------------------------
Le consommateur est l'écrivain UNIQUE d'`intentions.jsonl` : il prend le
verrou exclusif à sa construction et le garde toute sa vie, et une seconde
instance ne démarre pas (§2quinquies.5.1). Sous ce verrou, il relit les
deux registres et appelle `juger` — qui refuse toute intention portant
déjà une fin terminale — puis écrit `consommée`. Lire puis écrire sous le
même verrou est ce qui rend la seconde consommation impossible : un
jugement rendu hors verrou pourrait être périmé à l'instant de l'écriture.
Et après un redémarrage, la ligne `consommée` est relue : jamais rejouée.

RATTACHÉE AU JOURNAL D'EXÉCUTION
---------------------------------
La ligne `consommée` porte l'ANCRAGE du journal L1 à cet instant — nombre
de lignes et empreinte du préfixe (§2quinquies.4). C'est ce qui permettra
d'établir un non-envoi : le journal devra prolonger ce préfixe, et aucun
`target` ne devra porter le `cloid` de l'intention (§2quinquies.5.4).

Avant d'ancrer, le journal L1 est LU, jamais réparé : absent, déchiré ou
illisible, il ne s'ancre pas — on ne rattache pas un accord à un état
qu'on ne sait pas lire. Et la position du coin doit être nulle, aucun
ordre non clos ne doit vivre sur ce coin, aucun `target` ne doit déjà
porter le `cloid` de la fiche : c'est l'état local de référence du runner.

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il n'appelle pas l'exchange, n'envoie aucun ordre, n'écrit ni `issue`, ni
`expirée`, ni `invalidée`, ni `proposée`. Consommer n'est pas envoyer :
l'envoi, le dernier contrôle de fenêtre et l'issue relèvent du runner.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from ..execution import (RECONCILED, UNDETERMINED, ExecutionRefusal, Journal, _EPS,
                         exposure, rebuild)
from . import registry
from .consumable import juger
from .recording import HaltingWriter

CONSOMMEE = "consommée"


class Consumer(HaltingWriter):
    """L'écrivain d'`intentions.jsonl` qui consomme, et rien d'autre.

    Il hérite de `HaltingWriter` : un consommateur brisé ne consomme plus
    et ne rend pas son verrou.
    """

    def __init__(self, intentions_path, *, decisions_path, journal_path, now):
        super().__init__(intentions_path)
        self._decisions = decisions_path
        self._journal = Path(journal_path)
        self._now = now

    def _ancrage_l1(self, coin, cloid) -> dict:
        """L'ancrage du journal L1, après l'avoir LU — jamais réparé.

        `_EPS` est importé et non recopié : c'est LA définition du zéro que
        L1 applique à une exposition, et en tenir une seconde ferait
        diverger « plat » entre les deux couches.
        """
        if not self._journal.is_file():
            raise ExecutionRefusal(
                f"journal d'exécution absent en {self._journal} — on ne "
                f"rattache pas un accord à un état qu'on ne sait pas lire")
        brut = self._journal.read_bytes()
        if brut and not brut.endswith(b"\n"):
            raise ExecutionRefusal(
                "journal d'exécution à fin tronquée — le reprendre avant "
                "toute consommation ; on n'ancre pas une écriture inachevée")
        try:
            lignes = Journal(self._journal).read()
            ordres, livre = rebuild(lignes), exposure(lignes)
        except ExecutionRefusal as exc:
            raise ExecutionRefusal(
                f"journal d'exécution illisible ({exc}) — aucune "
                f"consommation") from exc
        #: UN `target` QUI PORTE DÉJÀ CE `cloid` EST UN INCIDENT
        #: (§2quinquies.2) : un ordre serait parti sans consommation.
        if any(o["cloid"] == cloid for o in ordres.values()):
            raise ExecutionRefusal(
                f"un `target` porte déjà le cloid {cloid} — incident : un "
                f"ordre existe sans consommation, escalade")
        position = livre.get(coin, 0.0)
        if position is UNDETERMINED:
            raise ExecutionRefusal(
                f"exposition de {coin} indéterminée — aucune consommation "
                f"ne résout un inconnu (§2quinquies.1.5)")
        if abs(position) > _EPS:
            raise ExecutionRefusal(
                f"position non nulle sur {coin} ({position}) — la "
                f"consommation exige une position nulle")
        #: UN ORDRE RAPPROCHÉ NE VIT PLUS (Momentum Testnet, Vincent
        #: 2026-10-02 : un nouveau trade est possible une fois la sortie et
        #: les ordres confirmés) ; un ordre en vol, lui, bloque toujours.
        if any(o["coin"] == coin and o["closed"] is None
               and o["phase"] != RECONCILED for o in ordres.values()):
            raise ExecutionRefusal(
                f"ordre non clos sur {coin} — la consommation exige qu'aucun "
                f"ordre ne vive sur ce coin")
        return {"lignes": brut.count(b"\n"),
                "empreinte": hashlib.sha256(brut).hexdigest()}

    def consume(self, intention_id: str) -> dict:
        """Consomme l'intention, une seule fois, et rend la ligne durable.

        Tout refus précède l'écriture : le registre ne bouge pas d'un octet.
        """
        self._refuse_si_brise()
        verdict = juger(registry.read(self.path),
                        registry.read(self._decisions), intention_id,
                        self._now())
        if not verdict["consommable"]:
            raise ExecutionRefusal(f"{verdict['raison']} — aucune consommation")
        fiche = verdict["proposition"]
        ancrage = self._ancrage_l1(fiche["coin"], fiche["cloid"])
        try:
            return self._writer.append({
                "event": CONSOMMEE, "intention_id": intention_id,
                "hash": fiche["hash"], "cloid": fiche["cloid"],
                "nonce": verdict["decision"]["nonce"],
                "decision_sha256": verdict["decision"]["sha"],
                "publication_sha256": verdict["publication"]["sha"],
                "ancrage_l1": ancrage})
        except Exception as exc:                # noqa: BLE001
            #: ON NE DÉDUIT RIEN DE L'EXCEPTION : la ligne peut être écrite
            #: ou non. Le consommateur s'arrête ; relue, une `consommée`
            #: présente interdira toute seconde consommation, et une absente
            #: n'aura rien autorisé.
            self._brise = f"écriture de la consommation levée ({exc})"
            raise
