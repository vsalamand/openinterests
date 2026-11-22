"""ENREGISTRER UNE DÉCISION — et arrêter l'écrivain qui a échoué.

`MACHINE-V2.md` §2quinquies.5.2 ; brief
`docs/tranches/2026-09-14-l4a2a-ecrivain-defaillant.md`.

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il ne publie rien. Une décision écrite ici est **lisible** par un autre
processus, elle n'est pas **durable** : « après `flush`, une ligne est
lisible par un autre processus avant d'être durable ; le verrou ne publie
rien ». Se fier à la lisibilité enverrait un ordre réel sur une
approbation que le disque n'a jamais reçue, et un redémarrage l'effacerait
APRÈS l'ordre. Une seule ligne vaudra durabilité — `publiée` — et elle est
l'objet de l'unité suivante.

Il ne lit aucune horloge, comme `decision.py` : le temps n'entre pas dans
l'enregistrement.

POURQUOI UN ÉCRIVAIN SE BRISE
------------------------------
Un `append` qui lève ne dit pas ce que le fichier contient : la ligne peut
être complète, absente, ou coupée en deux. Continuer d'écrire derrière lui
empile des lignes sur une fin déchirée. L'écrivain s'arrête donc au
PREMIER échec, définitivement, et **il ne rend pas son verrou** : le
rendre laisserait un autre processus prendre la suite d'un fichier dont la
durabilité ne répond plus. Un écrivain fermé qui continuait d'ajouter
pendant qu'un second tenait le verrou a déjà laissé trois lignes de deux
écrivains dans un même journal.
"""
from __future__ import annotations

from ..execution import ExecutionRefusal
from . import registry
from .decision import DECISION, manquants


class HaltingWriter:
    """L'ÉCRIVAIN QUI S'ARRÊTE AU PREMIER ÉCHEC, et garde son verrou.

    La discipline commune à tout écrivain de registre L4 — `Recorder` pour
    les décisions, `Consumer` pour les consommations. Elle vit ICI, une
    seule fois : la recopier dans chaque écrivain en ferait plusieurs, qui
    divergeraient le jour où l'une changerait.
    """

    def __init__(self, path):
        self._writer = registry.Writer(path)
        #: LA RUPTURE N'EXISTE QU'ICI, et elle gouverne TOUTES les
        #: écritures — y compris celles que l'unité suivante ajoutera.
        self._brise = None

    @property
    def broken(self):
        """La raison de la rupture, ou `None`. Une raison, pas un booléen :
        « il est cassé » n'aide personne à savoir quoi faire."""
        return self._brise

    @property
    def path(self):
        return self._writer.path

    def _refuse_si_brise(self) -> None:
        if self._brise is not None:
            raise ExecutionRefusal(
                f"écrivain brisé ({self._brise}) — il n'écrit plus, et il "
                f"garde son verrou jusqu'à l'arrêt du processus")

    def close(self) -> None:
        """Rend le verrou — SAUF si l'écrivain est brisé."""
        if self._brise is None:
            self._writer.close()


class Recorder(HaltingWriter):
    """Écrivain de `decisions.jsonl`, sans voie publique d'écriture directe.

    L'écrivain sous-jacent reste privé : l'exposer rendrait la discipline
    de rupture contournable sans que rien ne le montre.
    """

    def decide(self, decision: dict) -> dict:
        """Écrit la décision. Elle n'est PAS encore durable pour un lecteur.

        Le contrat des champs obligatoires est celui de `decision.py`,
        IMPORTÉ : le recopier ici en ferait deux, qui divergeraient le jour
        où l'un changerait.

        Le refus précède l'écriture. Découvrir un champ absent après coup
        laisserait au journal une ligne qu'il faudrait ensuite expliquer.
        """
        self._refuse_si_brise()
        absents = manquants(decision, DECISION)
        if absents:
            raise ExecutionRefusal(
                f"décision sans {absents} — une décision qu'on ne sait pas "
                f"situer dans le temps ne s'enregistre pas")
        try:
            return self._writer.append(decision)
        except Exception as exc:            # noqa: BLE001
            #: ON NE DÉDUIT RIEN DE L'EXCEPTION, et on ne la traduit pas :
            #: l'écrivain s'arrête, et l'erreur remonte INCHANGÉE pour que
            #: l'appelant voie ce qui a vraiment échoué.
            self._brise = f"écriture de la décision levée ({exc})"
            raise
