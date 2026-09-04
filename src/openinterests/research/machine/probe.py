"""LE RUNNER DE SONDE DE CLASSE C — il planifie et il publie. Rien de plus.

`MACHINE-V2.md` §2ter.5 (classe C) et §2quater.6 point 4 ; contrat de preuve
L3 v1.2 + addendum 1.3, tranche **L3-1** (§9.1).

CE QUI A ÉTÉ RETIRÉ, ET POURQUOI CE N'EST PAS REMPLACÉ
--------------------------------------------------------
La version précédente acceptait des MESURES fournies par l'appelant et les
validait champ par champ, scénario par scénario. La revue a nommé la
frontière de confiance, et elle avait raison : un validateur de
dictionnaires, si minutieux soit-il, valide ce que l'appelant a bien voulu
écrire. Il vérifie une RÉDACTION ; il ne mesure rien.

La moitié « preuve » est donc retirée, et **pas remplacée ici**. Ce module
publie ce qu'il sait vraiment :

  1. la SÉQUENCE — celle de la spec, et « aucune sonde hors classe C » ;
  2. les IDENTITÉS — un ordre distinct par scénario, `cloid` déterministe,
     jamais partagé entre deux réseaux ;
  3. la PUBLICATION — commit, run, réseau, compte public, date ;
  4. et **dix scénarios non mesurés**, parce qu'aucune tentative n'a été lue.

La lecture d'un répertoire de tentative — la seule source qui puisse porter
une preuve, parce qu'elle est écrite par un enregistreur placé sur les
verbes du transport et non par un appelant — est la tranche L3-2.

IL N'Y A PLUS DE PORTE D'ENTRÉE DU TOUT
----------------------------------------
Aucun constructeur, aucune méthode publique n'accepte de mesure, de preuve,
de conclusion ni de scénario. Un test d'introspection le tient. Et le module
ne porte aucun transport : un objet qui peut appeler l'exchange finit par
l'appeler.
"""
from __future__ import annotations

import datetime
import subprocess
import time
from pathlib import Path

from .execution import ExecutionRefusal, client_id

#: L'arbre sur lequel la sonde tourne. Ce n'est pas un paramètre : le
#: commit publié est celui du code qui s'exécute, et personne ne le
#: choisit.
_TREE = Path(__file__).resolve().parents[4]

#: LES SEULS CHEMINS QU'UNE CAMPAGNE A LE DROIT DE LAISSER DIFFÉRENTS DE
#: HEAD : ce qu'elle ÉCRIT. Tout le reste — code, tests, documents
#: normatifs — doit être exactement celui du commit publié. La liste est
#: écrite, étroite, et son étroitesse est tenue par un test : l'élargir
#: rouvrirait le constat en entier.
WRITTEN = ("data/probe/",)

#: Les scénarios, dans l'ordre où ils doivent tourner. C2 se lit sur les
#: ordres de C1 ; C4 exige un accusé perdu comme C1d ; la sonde de mise à
#: plat vient après tout le reste, parce qu'elle les rejoue en situation.
SCENARIOS = ("C1a", "C1b", "C1c", "C1d", "C2", "C3",
             "C4a", "C4b", "C4c", "flat")

#: Ce que chaque scénario doit établir, recopié de §2ter.5 et §2quater.2.3.
#: C'est le cahier des charges de la tentative, pas un résultat.
WHAT = {
    "C1a": "accepté `resting`, laissé se remplir → `orderStatus(cloid)` rend "
           "l'`oid` de l'accusé et `filled`",
    "C1b": "accepté `resting`, annulé sans fill → même `oid`, classe Annulé",
    "C1c": "accepté, partiellement rempli, puis annulé → même `oid`, classe "
           "Annulé, partiels retrouvés en C2",
    "C1d": "accusé PERDU (réponse jetée côté client) → `orderStatus(cloid)` "
           "finit par rendre un `oid`, jamais un `unknownOid` définitif",
    "C2": "fills par `oid` pour C1a et C1c, partiel comme total, reduce-only "
          "compris, dans `userFills` ET `userFillsByTime`",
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

#: LES IDENTITÉS DE CHAQUE SCÉNARIO, et elles ne sont pas toutes de même
#: nature (contrat §5.2, §5.3, §5.8) :
#:
#:   - C1a et C1c portent DEUX intentions — l'ouverture et sa clôture
#:     reduce-only. La clôture est « une intention supplémentaire à
#:     l'intérieur du scénario, jamais un nouveau scénario », et chacune a
#:     son propre `cloid`. Sans elles, l'ensemble P de C2 ne peut contenir
#:     aucun `oid` reduce-only ;
#:   - C2 est une LECTURE sur les `oid` de C1a et C1c : elle ne porte aucun
#:     ordre, et « un `oid` ne figure que dans un seul scénario » ;
#:   - C3 est une LATENCE mesurée « sur le `cloid` de C1d UNIQUEMENT » : il
#:     n'a pas d'identité propre, il EMPRUNTE celle de C1d.
ROLES = {"C1a": ("open", "close"), "C1b": ("open",),
         "C1c": ("open", "close"), "C1d": ("open",),
         "C2": (), "C3": (),
         "C4a": ("open",), "C4b": ("open",), "C4c": ("open",),
         "flat": ("open",)}

#: Les scénarios qui n'ont pas d'identité propre parce qu'ils se lisent sur
#: celle d'un autre.
BORROWS = {"C3": "C1d"}

#: Le seul état qu'un scénario puisse avoir tant qu'aucune tentative n'a été
#: lue. Il n'y a pas d'« à peu près mesuré », et il n'y a pas non plus, dans
#: ce module, de chemin qui mène ailleurs.
NOT_MEASURED = "non mesuré"


class Probe:
    """Le plan des sondes et le rapport de leur état.

    Le commit et l'horloge sont des PARAMÈTRES : un rapport qu'on ne peut
    pas reproduire ne vaut que pour l'exécution qui l'a produit. Ce sont les
    seuls — rien de ce qu'un appelant fournit ne peut devenir une preuve.
    """

    def __init__(self, *, candidate, network, account, run=None,
                 now=time.time):
        self.candidate = candidate
        self.network = network
        self.account = account
        self._now = now
        #: LE COMMIT N'EST PAS UN PARAMÈTRE. Il était repris tel quel : un
        #: `not-a-sha` se publiait, et un rapport pouvait annoncer un commit
        #: qui n'était pas celui du code publié. Il est LU sur l'arbre où la
        #: sonde tourne, et `_head()` refuse tout ce qui n'est pas un SHA
        #: exploitable — un rapport ne peut donc revendiquer ni un commit
        #: inexistant, ni un commit différent du code qu'il publie.
        self.commit = _head()
        self.run = run or f"{network}-{int(now())}"

    def plan(self) -> list:
        """La séquence, avec une identité par scénario.

        L'identité dérive du réseau : une mesure de testnet et une mesure de
        mainnet qui partageraient un `cloid` seraient impossibles à
        distinguer dans le registre. Elle dérive aussi du RÔLE : l'ouverture
        et la clôture reduce-only d'un même scénario sont deux ordres, donc
        deux identités.

        Et C3 n'en a pas : il emprunte celle de C1d, parce qu'il mesure la
        latence de ce chemin-là et d'aucun autre (§5.4, §5.8).
        """
        own = {name: {role: client_id(self.candidate,
                                      f"probe:{self.network}:{role}",
                                      index, name)
                      for role in ROLES[name]}
               for index, name in enumerate(SCENARIOS)}
        return [{"scenario": name, "what": WHAT[name],
                 "cloids": dict(own[BORROWS.get(name, name)])}
                for name in SCENARIOS]

    def report(self) -> dict:
        """Le rapport publié : les cinq champs, le plan, et dix scénarios
        non mesurés.

        Il ne prend rien. C'est la forme la plus courte de la garantie : ce
        qu'un appelant ne peut pas fournir, il ne peut pas le faire passer
        pour une mesure.
        """
        return {"commit": self.commit, "run": self.run,
                "network": self.network, "account": self.account,
                "date": datetime.datetime.fromtimestamp(
                    self._now(), datetime.timezone.utc)
                .strftime("%Y-%m-%dT%H:%M:%SZ"),
                "scenarios": [{**step, "status": NOT_MEASURED}
                              for step in self.plan()],
                "complete": False, "passed": False}


def _head(root=None) -> str:
    """Le commit sur lequel la sonde tourne — ou un REFUS.

    Sans lui, une mesure ne se rattache à aucun code. Une version antérieure
    rendait « inconnu » en silence quand `git` échouait : le rapport
    publiait alors une traçabilité qui RESSEMBLE à une traçabilité, et
    personne ne l'apprenait avant de relire le fichier ligne à ligne. Un des
    cinq champs obligatoires de §2ter.5 ne se substitue pas.

    ET LIRE HEAD NE SUFFIT PAS. `git rev-parse HEAD` ne dit rien de
    l'ARBRE : dans un dépôt où un fichier suivi est modifié sans être
    committé, HEAD ne bouge pas d'un caractère. Le SHA publié n'identifiait
    donc pas le code exécuté — il identifiait le code d'AVANT, et personne
    ne pouvait reconstituer celui qui avait tourné. Tout écart par rapport
    à HEAD est un refus, sauf les chemins que la campagne a le droit
    d'ÉCRIRE (`WRITTEN`), sans quoi la règle interdirait la production
    normale des transcripts.
    """
    tree = str(root or _TREE)
    done = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=tree, capture_output=True, text=True)
    head = done.stdout.strip()
    if done.returncode != 0 or not _is_a_sha(head):
        raise ExecutionRefusal(
            f"impossible de lire un commit exploitable ({head!r} ; "
            f"{done.stderr.strip() or 'aucune erreur rendue'}) — une mesure "
            "sans commit ne se rattache à aucun code, et un « commit » qui "
            "n'a pas la forme d'un SHA n'en rattache pas davantage")
    departures = _departures(tree)
    if departures:
        raise ExecutionRefusal(
            f"l'arbre s'écarte de {head} : {', '.join(departures[:10])}"
            f"{'…' if len(departures) > 10 else ''} — le SHA publié "
            "n'identifierait pas le code exécuté, et une mesure qu'on ne "
            "peut pas rattacher à un code exact ne se revérifie pas")
    return head


def _departures(tree) -> list:
    """Les chemins par lesquels l'arbre s'écarte de HEAD, hors sorties
    autorisées. Vide = le SHA identifie bien ce qui tourne."""
    # `-uall` : sans lui, git REPLIE un répertoire non suivi en une seule
    # ligne (`data/`), et un fichier greffé sous un chemin autorisé
    # deviendrait indiscernable d'un fichier greffé à côté.
    done = subprocess.run(["git", "status", "--porcelain", "-uall"],
                          cwd=str(tree), capture_output=True, text=True)
    if done.returncode != 0:
        raise ExecutionRefusal(
            "impossible de savoir si l'arbre correspond à sa tête "
            f"({done.stderr.strip() or 'aucune erreur rendue'}) — et « je "
            "n'ai pas pu regarder » n'est pas « rien n'a changé »")
    found = []
    for line in done.stdout.splitlines():
        rest = line[3:].strip()
        for path in (rest.split(" -> ") if " -> " in rest else [rest]):
            path = path.strip().strip('"')
            if path and not path.startswith(WRITTEN):
                found.append(path)
    return sorted(set(found))


def _is_a_sha(value) -> bool:
    """Quarante caractères hexadécimaux, et rien d'autre."""
    return (isinstance(value, str) and len(value) == 40
            and all(c in "0123456789abcdef" for c in value.lower()))
