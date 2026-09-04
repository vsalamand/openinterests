"""LE RUNNER DE SONDE DE CLASSE C — il planifie et il publie, il ne mesure pas.

`MACHINE-V2.md` §2ter.5 (classe C) et §2quater.6 point 4, lot **L3**.

CE QU'IL EST, ET CE QU'IL N'EST PAS
------------------------------------
Les faits de classe C sont, par définition, ceux que la documentation
n'établit pas et dont l'exécuteur DÉPEND. Aucune preuve hors ligne ne peut
y répondre : seul l'exchange le peut, et c'est une exécution externe,
soumise séparément pour autorisation.

Ce module tient donc les trois choses qui, elles, se prouvent sans réseau :

  1. la SÉQUENCE — celle de la spec, et « aucune sonde hors classe C » ;
  2. les IDENTITÉS — « chaque scénario est un ordre distinct, avec son
     propre `cloid` », déterministe, et jamais partagé entre deux réseaux ;
  3. la PUBLICATION — commit, run, réseau, compte public, date.

Et une quatrième, qui est la raison d'être des trois autres : **hors ligne,
aucun scénario ne vaut « pass »**. Un runner qui rendrait un résultat sans
réponse d'exchange fabriquerait la preuve qu'il est censé aller chercher.

IL NE PORTE AUCUN TRANSPORT
----------------------------
Délibérément : un objet qui peut appeler l'exchange finit par l'appeler.
Les mesures lui sont REMISES, elles ne sont jamais prises par lui.
"""
from __future__ import annotations

import datetime
import subprocess
import time
from pathlib import Path

from .execution import client_id, read_oid

#: Les scénarios, dans l'ordre où ils doivent tourner. C2 se lit sur les
#: ordres de C1 ; C4 exige un accusé perdu comme C1d ; la sonde de mise à
#: plat vient après tout le reste, parce qu'elle les rejoue en situation.
SCENARIOS = ("C1a", "C1b", "C1c", "C1d", "C2", "C3",
             "C4a", "C4b", "C4c", "flat")

#: Ce que chaque scénario doit établir, recopié de §2ter.5 et §2quater.2.3.
WHAT = {
    "C1a": "accepté `resting`, laissé se remplir → `orderStatus(cloid)` rend "
           "l'`oid` de l'accusé et `filled`",
    "C1b": "accepté `resting`, annulé sans fill → même `oid`, classe Annulé",
    "C1c": "accepté, partiellement rempli, puis annulé → même `oid`, classe "
           "Annulé, partiels retrouvés en C2",
    "C1d": "accusé PERDU (réponse jetée côté client) → `orderStatus(cloid)` "
           "finit par rendre un `oid`, jamais un `unknownOid` définitif",
    "C2": "fills par `oid` pour C1a et C1c, partiel comme total, reduce-only "
          "compris",
    "C3": "latence d'indexation entre l'accusé et la première réponse non "
          "`unknownOid` — décisionnelle pour l'OPÉRABILITÉ",
    "C4a": "annulation après accusé perdu, ordre encore `resting` : `success` "
           "puis classe Annulé, zéro fill",
    "C4b": "annulation après accusé perdu, ordre déjà rempli : erreur "
           "documentée, puis `filled` et fills par `oid`",
    "C4c": "concurrence provoquée : quelle que soit la réponse, "
           "`orderStatus` + fills + position concluent, et rien avant",
    "flat": "sonde de mise à plat : §2ter.2.6 après un accusé perdu provoqué, "
            "puis après un redémarrage avec position ouverte",
}

#: Les deux seuls états d'un scénario. Il n'y a pas d'« à peu près mesuré ».
NOT_MEASURED = "non mesuré"
PASSED = "pass"


class Probe:
    """Le plan des sondes et le rapport de leurs mesures.

    L'horloge et le commit sont des PARAMÈTRES : un rapport qu'on ne peut
    pas reproduire ne vaut que pour l'exécution qui l'a produit.
    """

    def __init__(self, *, candidate, network, account, commit=None, run=None,
                 now=time.time):
        self.candidate = candidate
        self.network = network
        self.account = account
        self._now = now
        self.commit = commit or _head()
        self.run = run or f"{network}-{int(now())}"

    def plan(self) -> list:
        """La séquence, avec une identité par scénario.

        L'identité dérive du réseau : une mesure de testnet et une mesure de
        mainnet qui partageraient un `cloid` seraient impossibles à
        distinguer dans le registre.
        """
        return [{"scenario": name,
                 "what": WHAT[name],
                 "cloid": client_id(self.candidate, f"probe:{self.network}",
                                    index, name)}
                for index, name in enumerate(SCENARIOS)]

    def report(self, measures=None) -> dict:
        """Le rapport publié : cinq champs, et un état par scénario.

        Une mesure n'est retenue que si elle porte ce qui la fonde — une
        issue acceptée et l'`oid` que l'exchange a rendu. Tout le reste vaut
        « non mesuré » : c'est le seul état honnête tant que l'exchange n'a
        rien dit.
        """
        measures = dict(measures or {})
        unknown = sorted(set(measures) - set(SCENARIOS))
        if unknown:
            raise ValueError(
                f"scénario hors classe C : {unknown} — « aucune sonde hors "
                f"classe C » (§2quater.6). Attendus : {list(SCENARIOS)}")

        scenarios = []
        for step in self.plan():
            measure = measures.get(step["scenario"])
            usable = _is_usable(measure)
            scenarios.append({**step,
                              "status": PASSED if usable else NOT_MEASURED,
                              "evidence": measure if usable else None})
        complete = all(s["status"] == PASSED for s in scenarios)
        return {"commit": self.commit, "run": self.run,
                "network": self.network, "account": self.account,
                "date": datetime.datetime.fromtimestamp(
                    self._now(), datetime.timezone.utc)
                .strftime("%Y-%m-%dT%H:%M:%SZ"),
                "scenarios": scenarios, "complete": complete,
                "passed": complete}


def _is_usable(measure) -> bool:
    """Une mesure exploitable : l'exchange a accepté, et il a rendu l'`oid`
    par lequel tout le reste se rapproche (§2ter.3)."""
    return (isinstance(measure, dict)
            and measure.get("outcome") == "accepted"
            and read_oid(measure.get("oid")) is not None)


def _head() -> str:
    """Le commit sur lequel la sonde tourne. Sans lui, une mesure ne se
    rattache à aucun code."""
    done = subprocess.run(["git", "rev-parse", "HEAD"],
                          cwd=Path(__file__).resolve().parents[4],
                          capture_output=True, text=True)
    return done.stdout.strip() or "inconnu"
