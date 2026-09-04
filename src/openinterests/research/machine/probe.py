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

from .execution import (ExecutionRefusal, STATUS_CANCELLED, STATUS_EXECUTED,
                        STATUS_ABSENT, STATUS_UNCLASSIFIED, TERMINAL_STATUS,
                        classify_status, client_id, read_oid)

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

#: Les preuves qu'un scénario doit RÉFÉRENCER, en plus de le précéder.
#: C2 se lit sur les `oid` de C1a et C1c : sans eux, ses fills ne se
#: rattachent à rien.
REFERENCES = {"C2": ("C1a", "C1c")}


def _num(value):
    """Un nombre fini, ou `None`. Un booléen n'est pas un nombre."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if value == value and abs(value) != float("inf") \
        else None


def _text(value):
    return value if isinstance(value, str) and value.strip() else None


def _rows(value, oids):
    """Des lignes d'exécution rapprochées par `oid`, et rien d'autre."""
    if not isinstance(value, list) or not value:
        return False
    return all(isinstance(row, dict) and read_oid(row.get("oid")) in oids
               for row in value)


def _flat_case(case, ) -> bool:
    """Un sous-cas de la sonde de mise à plat : bloqué, `oid` terminaux,
    position nulle, aucun ordre ouvert. Il en manque un, il n'a pas fini
    plat."""
    if not isinstance(case, dict) or case.get("block") is not True:
        return False
    oids = case.get("terminal_oids")
    if not isinstance(oids, list) or not oids \
            or any(read_oid(o) is None for o in oids):
        return False
    position = _num(case.get("position"))
    return position == 0.0 and case.get("open_orders") == []


def _c1(evidence, step, wanted) -> bool:
    """C1a–c : même identité, même `oid` de l'accusé à `orderStatus`, et le
    statut attendu."""
    if not isinstance(evidence, dict) \
            or evidence.get("cloid") != step["cloid"]:
        return False
    ack, seen = read_oid(evidence.get("ack_oid")), \
        read_oid(evidence.get("status_oid"))
    return (ack is not None and ack == seen
            and classify_status(evidence.get("status")) == wanted)


def _validate(name, evidence, step, seen) -> bool:
    """LE SCHÉMA DU SCÉNARIO, et il n'y en a pas deux pareils.

    Une preuve générique — « accepté, voici un `oid` » — ne mesure ni les
    fills de C2, ni la latence de C3, ni les annulations de C4, ni les deux
    sous-cas de la mise à plat. Servie aux dix, elle fabriquerait une
    campagne entière sans rien établir.
    """
    if name == "C1a":
        return _c1(evidence, step, STATUS_EXECUTED)
    if name == "C1b":
        return _c1(evidence, step, STATUS_CANCELLED) \
            and evidence.get("fills") == []
    if name == "C1c":
        if not _c1(evidence, step, STATUS_CANCELLED):
            return False
        got, total = _num(evidence.get("filled_qty")), \
            _num(evidence.get("total_qty"))
        return got is not None and total is not None and 0 < got < total
    if name == "C1d":
        if not isinstance(evidence, dict) \
                or evidence.get("cloid") != step["cloid"] \
                or evidence.get("ack") != "lost":
            return False
        attempts = _num(evidence.get("attempts"))
        return (read_oid(evidence.get("status_oid")) is not None
                and classify_status(evidence.get("status"))
                not in (STATUS_ABSENT, STATUS_UNCLASSIFIED)
                and attempts is not None and attempts >= 1)
    if name == "C2":
        if not isinstance(evidence, dict):
            return False
        wanted = [read_oid(seen["C1a"].get("status_oid")),
                  read_oid(seen["C1c"].get("status_oid"))]
        oids = evidence.get("oids")
        if not isinstance(oids, list) \
                or sorted(read_oid(o) for o in oids
                          if read_oid(o) is not None) != sorted(wanted):
            return False
        return (_rows(evidence.get("user_fills"), set(wanted))
                and _rows(evidence.get("user_fills_by_time"), set(wanted))
                and evidence.get("partial") is True
                and evidence.get("total") is True
                and evidence.get("reduce_only") is True)
    if name == "C3":
        if not isinstance(evidence, dict):
            return False
        ack, first = _num(evidence.get("ack_at")), \
            _num(evidence.get("first_seen_at"))
        latency = _num(evidence.get("latency_s"))
        if ack is None or first is None or latency is None:
            return False
        # La latence DÉCOULE de ses horodatages ; un nombre qui ne s'y
        # rattache pas n'est pas une mesure.
        return first >= ack and latency >= 0 and abs(latency - (first - ack)) \
            <= 1e-9
    if name == "C4a":
        # DEUX FAITS INDÉPENDANTS, et c'est tout le sujet : l'`oid` que
        # l'accusé a rendu, et celui que `orderStatus` rend ENSUITE. C'est
        # leur rapprochement qui établit qu'on parle du même ordre après un
        # accusé perdu. La version précédente comparait un `oid` à
        # LUI-MÊME, avec un défaut à 1 : une tautologie, et un C4a sans
        # aucun `oid` venant de l'exchange passait du seul fait que
        # l'annulation disait `success`.
        return (_c1(evidence, step, STATUS_CANCELLED)
                and evidence.get("cancel") == "success"
                and evidence.get("fills") == [])
    if name == "C4b":
        if not isinstance(evidence, dict) \
                or evidence.get("cloid") != step["cloid"]:
            return False
        oid = read_oid(evidence.get("status_oid"))
        return (oid is not None and _text(evidence.get("cancel_error"))
                and classify_status(evidence.get("status")) == STATUS_EXECUTED
                and _rows(evidence.get("fills"), {oid}))
    if name == "C4c":
        if not isinstance(evidence, dict) \
                or evidence.get("cloid") != step["cloid"]:
            return False
        return (evidence.get("concurrent") is True
                and classify_status(evidence.get("status")) in TERMINAL_STATUS
                and isinstance(evidence.get("fills"), list)
                and _num(evidence.get("position")) is not None
                and evidence.get("concluded_before") is False
                and evidence.get("residual_unknown") == [])
    if name == "flat":
        return (isinstance(evidence, dict)
                and _flat_case(evidence.get("lost_ack"))
                and _flat_case(evidence.get("restart")))
    return False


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

        scenarios, seen = [], {}
        for index, step in enumerate(self.plan()):
            name = step["scenario"]
            measure = measures.get(name)
            # LE RUNNER IMPOSE LA SÉQUENCE, il ne se contente pas de
            # l'afficher : un scénario ne se mesure que si TOUS ceux qui le
            # précèdent le sont déjà. Une mesure arrivée hors d'ordre ne se
            # rattache à rien — et l'ordre est celui dont les lectures ont
            # besoin, pas une préférence.
            ready = all(prior in seen for prior in SCENARIOS[:index])
            usable = ready and _validate(name, measure, step, seen)
            if usable:
                seen[name] = measure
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


def _head(root=None) -> str:
    """Le commit sur lequel la sonde tourne — ou un REFUS.

    Sans lui, une mesure ne se rattache à aucun code. La version précédente
    rendait « inconnu » en silence quand `git` échouait : le rapport publiait
    alors une traçabilité qui RESSEMBLE à une traçabilité, et personne ne
    l'apprenait avant de relire le fichier ligne à ligne. Un des cinq champs
    obligatoires de §2ter.5 ne se substitue pas.
    """
    done = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=str(root or Path(__file__).resolve().parents[4]),
        capture_output=True, text=True)
    head = done.stdout.strip()
    if done.returncode != 0 or not _is_a_sha(head):
        raise ExecutionRefusal(
            f"impossible de lire un commit exploitable ({head!r} ; "
            f"{done.stderr.strip() or 'aucune erreur rendue'}) — une mesure "
            "sans commit ne se rattache à aucun code, et un « commit » qui "
            "n'a pas la forme d'un SHA n'en rattache pas davantage ; le "
            "passer explicitement est la seule autre façon de le rendre vrai")
    return head


def _is_a_sha(value) -> bool:
    """Quarante caractères hexadécimaux, et rien d'autre."""
    return (isinstance(value, str) and len(value) == 40
            and all(c in "0123456789abcdef" for c in value.lower()))
