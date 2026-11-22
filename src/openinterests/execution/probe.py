"""LE RUNNER DE SONDE DE CLASSE C — il planifie et il publie. Rien de plus.

`MACHINE-V2.md` §2ter.5 (classe C, révision R7) et §2quater.6 point 4 ;
contrat de preuve L3 v1.2 + addenda 1.3 à 1.7 — l'ensemble à mesurer est
celui de l'addendum 1.7, transposé de §2ter.5 seul.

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
  4. et **chaque scénario non mesuré**, parce qu'aucune tentative n'a été lue.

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
import hashlib
import json
import subprocess
import time
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

from . import transcript
from .execution import ExecutionRefusal, client_id

#: L'arbre sur lequel la sonde tourne. Ce n'est pas un paramètre : le
#: commit publié est celui du code qui s'exécute, et personne ne le
#: choisit.
_TREE = Path(__file__).resolve().parents[3]

#: LES SEULS CHEMINS QU'UNE CAMPAGNE A LE DROIT DE LAISSER DIFFÉRENTS DE
#: HEAD : ce qu'elle ÉCRIT. Tout le reste — code, tests, documents
#: normatifs — doit être exactement celui du commit publié. La liste est
#: écrite, étroite, et son étroitesse est tenue par un test : l'élargir
#: rouvrirait le constat en entier.
WRITTEN = ("data/probe/",)

#: LES SCÉNARIOS, DANS L'ORDRE, TRANSPOSÉS DE §2ter.5 (R7). Deux
#: primitives portent tout — l'ordre qui REPOSE et l'ordre qui S'EXÉCUTE —
#: et chaque condition de PASS est atteignable par le seul fait de
#: l'exécuteur. Le plan R6 en portait dix, dont quatre attendaient le
#: marché.
SCENARIOS = ("repos-annule", "repos-accuse-perdu", "remplissage-clos",
             "concurrence", "flat")

#: LES NEUF FAITS DE §2ter.5 (R7), ET LE SCÉNARIO QUI PORTE CHACUN — une
#: table FERMÉE, en données. C'est elle que le rapport classe, fait par
#: fait (addendum 1.7 du contrat de preuve, §3 et §6) : *C1-exécutable*
#: peut être établi pendant que *C4-après-fill*, exercé sur le même ordre,
#: est négatif. Un fait hors de cette table n'est pas un fait de classe C ;
#: un fait de cette table absent d'un rapport est un fait non mesuré.
FACTS = {
    "repos-annule": ("C1-repos",),
    "repos-accuse-perdu": ("C1-repos-sans-accusé", "C3", "C4-repos"),
    "remplissage-clos": ("C1-exécutable", "C2", "C4-après-fill"),
    "concurrence": ("C4-concurrence",),
    "flat": ("sonde de mise à plat §2ter.2.6",),
}


def _named(facts) -> str:
    """« a », « a et b », « a, b et c » — la prose DÉRIVÉE de la table,
    jamais écrite à côté d'elle : deux rédactions du même fait divergent."""
    if len(facts) == 1:
        return facts[0]
    return ", ".join(facts[:-1]) + " et " + facts[-1]


#: Ce que chaque scénario doit établir : de la PROSE sans prédicat, qui
#: NOMME sa correspondance §2ter.5 au lieu de la recopier — le texte gelé
#: la porte déjà. Elle se dérive de `FACTS`, et c'est elle que la ligne
#: `plan` du transcript porte.
WHAT = {nom: _named(facts) for nom, facts in FACTS.items()}

#: LA CLASSE TERMINALE ATTENDUE, EN DONNÉE. La vérifier sur la prose de
#: `WHAT` revenait à écrire une expression régulière : un libellé neuf
#: passait. `concurrence` n'en déclare AUCUNE — §2ter.5 dit « quelle que
#: soit la réponse », et qu'elle soit TERMINALE se lit sans la nommer.
EXPECTS = {"repos-annule": "cancelled", "repos-accuse-perdu": "cancelled",
           "remplissage-clos": "executed", "concurrence": None,
           "flat": "flat"}

#: L'INSTRUMENT DE LA SONDE, ET IL EST UNIQUE. Une seule monnaie rend la
#: borne de §5.1 vérifiable d'une lecture : « position nulle sur le coin du
#: plan ». Deux instruments demanderaient deux bornes par scénario et
#: doubleraient la surface sans rien mesurer de plus.
COIN = "ETH"

#: LA TABLE DES INTENTIONS, GELÉE. Ce que la ligne `plan` de §3.2 exige,
#: par intention : rôle, sens, RÈGLE de quantité, RÈGLE de prix,
#: `reduce_only`, et la règle d'accusé.
#:
#: DES RÈGLES, PAS DES NOMBRES. Une quantité ou un prix écrits ici seraient
#: des faits de marché inventés hors ligne ; ce sont les seules valeurs que
#: cette unité ne peut pas connaître. La règle se résout à l'exécution, sur
#: ce que l'exchange sert, et le plan dit LAQUELLE — c'est ce qui le rend
#: relisible sans être un mensonge.
#:
#: `delivery` EST UNE CHAÎNE FERMÉE, jamais un booléen (§3.4) : `kept`
#: l'accusé est rendu à L1, `discarded` il est jeté AU PORT — l'accusé
#: perdu de *C1-repos-sans-accusé*, *C4-repos* et *C4-concurrence*, produit
#: sans mentir au transcript.
#:
#: LA CLÔTURE EST DÉCLARÉE PARTOUT OÙ UNE POSITION PEUT EXISTER. Toujours
#: émise sur le chemin de remplissage ; CONDITIONNELLE sur les chemins de
#: repos et de concurrence — un ordre qui repose PEUT s'exécuter avant son
#: annulation, un `Ioc` traversant s'exécute par construction —, émise
#: seulement si une position existe. Déclarée, elle garde ses fills
#: attribuables par `oid` (§5.6) ; non déclarée, elle serait une sortie
#: hors plan que le lecteur de reprise tient pour incohérente. Une identité
#: déclarée sans `call place` est « jamais engagée » (addendum 1.5) : elle
#: ne bloque rien. La sonde de mise à plat n'en porte pas : sa sortie est
#: celle que L2 minte, et c'est ce qu'elle mesure.
INTENTIONS = {
    "repos-annule": (("open", 1, False, "kept", "Alo"),
                     ("close", -1, True, "kept", None)),
    "repos-accuse-perdu": (("open", 1, False, "discarded", "Alo"),
                           ("close", -1, True, "kept", None)),
    "remplissage-clos": (("open", 1, False, "kept", "Ioc"),
                         ("close", -1, True, "kept", None)),
    "concurrence": (("open", 1, False, "discarded", "Ioc"),
                    ("close", -1, True, "kept", None)),
    "flat": (("open", 1, False, "discarded", "Alo"),),
}

#: Les règles, nommées une fois. Un ordre `resting` est ce que les deux
#: chemins de repos et la sonde de mise à plat exigent et que le transport
#: gelé n'envoie pas : le port du pilote le construit, avec le signataire
#: partagé.
QUANTITY_RULE = "minimum_notional"
PRICE_RULE_OPEN = "mark_px_times_factor"
PRICE_RULE_CLOSE = "reduce_only_market"

#: LE NOTIONNEL MINIMAL, en dollars. Classe A : la quantité est le plus
#: petit multiple du pas `szDecimals` dont le notionnel au `markPx` LU
#: atteint ce seuil. Ce n'est pas un fait de marché — c'est une contrainte
#: documentée de l'exchange, et la quantité, elle, se dérive.
MIN_NOTIONAL_USD = 10.0

#: LE FACTEUR DE LA RÈGLE PASSIVE, par sens. Il éloigne le prix limite du
#: prix de marque du côté qui ne traverse pas.
#:
#: IL NE GARANTIT RIEN. Aucune règle de dérivation ne prouve qu'un ordre ne
#: traverse pas le carnet : elle produit un prix conforme aux contraintes
#: documentées, et ce que l'exchange en fait se lit dans sa réponse, pas
#: dans le calcul.
PASSIVE_FACTOR = {1: 0.5, -1: 1.5}

#: LE FACTEUR TRAVERSANT — l'exact inverse du passif, et il ne garantit
#: RIEN. Un `Ioc` sans contrepartie à 2 % du prix de marque revient
#: annulé : c'est une réponse de l'exchange, pas une panne, et aucune
#: règle de dérivation ne la remplace.
CROSSING_FACTOR = {1: 1.02, -1: 0.98}

#: QUEL FACTEUR POUR QUEL `tif`, À UN SEUL ENDROIT.
#:
#: Le port n'a pas à savoir lequel des deux s'applique : il lit la table.
#: Une condition écrite dans le port dupliquerait ce fait, et le jour où un
#: `tif` s'ajoute, l'un des deux endroits l'ignorerait. La table RENVOIE
#: aux deux dictionnaires ; elle n'en recopie aucune valeur.
FACTOR_BY_TIF = {"Alo": PASSIVE_FACTOR, "Gtc": PASSIVE_FACTOR,
                 "Ioc": CROSSING_FACTOR}

#: LES DEUX `tif` ADMIS POUR UNE INTENTION `resting`. `Ioc` est exclu : un
#: ordre immédiat-ou-annulé ne repose jamais. Avec `Alo`, un ordre qui
#: aurait matché peut être annulé ou rejeté ; avec `Gtc`, il peut matcher.
#: Ni l'un ni l'autre n'établit quoi que ce soit avant la réponse.
RESTING_TIF = ("Alo", "Gtc")

#: LES RÔLES, DÉRIVÉS DE LA TABLE — jamais recopiés à côté d'elle. Deux
#: listes du même fait divergent le jour où l'une bouge.
ROLES = {nom: tuple(role for role, _s, _r, _d, _t in intentions)
         for nom, intentions in INTENTIONS.items()}

#: PLUS AUCUN EMPRUNT D'IDENTITÉ : la latence est publiée par le chemin
#: qui la produit. La table reste, vide — un emprunt futur y passerait.
BORROWS = {}

#: LES DEUX SEULS TYPES QUI DÉSIGNENT UN RÉPERTOIRE DE TENTATIVE. C'est une
#: liste blanche, et c'est le point : refuser nommément les dictionnaires
#: laisserait entrer la liste, l'objet, le namedtuple — et la conclusion
#: fournie rentrerait par le nom auquel personne n'avait pensé. Le gate QA a
#: déjà reproché une liste noire à ce fichier ; il n'y en a plus.
PATHS = (str, Path)

#: Ce qu'on peut dire d'une tentative, et rien de plus. « Valide » ne dit
#: pas « probante » : il dit que les chaînes se relisent.
#:
#: ET « PAS DEMANDÉ » N'EST PAS « RIEN ÉCRIT ». Les deux se ressemblent —
#: aucun transcript à publier — et ce sont deux faits opposés : dans l'un le
#: témoin n'était pas branché, dans l'autre il l'était, il a tourné, et il
#: n'a rien produit. Les confondre rendrait un enregistreur MUET
#: indistinguable d'un enregistreur ABSENT, et un enregistreur muet est
#: précisément la panne que ce lot existe pour rendre visible. C'est le
#: défaut du 13 août — six pannes vertes parce que rien ne parlait.
ATTEMPT_NONE = "non demandée"     # personne n'a désigné de répertoire
ATTEMPT_EMPTY = "sans transcript"  # répertoire présent, témoin muet
ATTEMPT_VALID = "valide"
ATTEMPT_BROKEN = "rompue"

#: Le seul état qu'un scénario puisse avoir tant qu'aucune tentative n'a été
#: lue. Il n'y a pas d'« à peu près mesuré », et il n'y a pas non plus, dans
#: ce module, de chemin qui mène ailleurs.
NOT_MEASURED = "non mesuré"


#: LES TYPES QUI ONT UNE FORME JSON, exactement — jamais par sous-classe.
#:
#: `isinstance` laisserait passer ce qui HÉRITE d'un type natif : un `Enum`
#: de chaînes, un `IntEnum`, un `bool` là où un entier est attendu. Ce qui
#: sort de la frontière serait alors une valeur dont le lecteur relit le
#: TYPE PARENT, sans savoir qu'il a perdu ce qui la distinguait.
_JSON_SCALARS = (str, int, float, bool, type(None))


def _publishable(value, where):
    """Une valeur projetée en JSON natif — ou un REFUS qui la nomme.

    ELLE REFUSE PLUTÔT QU'ELLE NE CONVERTIT, et c'est le point. Chaque
    forme sans JSON a une conversion « évidente » et fausse : `str(Path)`
    publie l'arborescence d'une machine, `list(set)` publie un ordre que
    personne ne tient, `NaN` traverse `json.dumps` en `NaN` que la plupart
    des lecteurs refusent. Convertir en silence, c'est publier une chose
    pour une autre — et l'apprendre chez le lecteur, qui n'a plus le
    contexte.

    Les deux formes qu'elle projette sont celles que le plan porte à
    dessein : `MappingProxyType`, qui rend le plan interne immuable, et le
    tuple, qui l'empêche de s'allonger. Aucune des deux n'a de forme JSON,
    et les garder DEDANS pendant qu'on les projette DEHORS est exactement
    ce que cette fonction sépare.
    """
    if isinstance(value, Mapping):
        projete = {}
        for key, sub in value.items():
            if type(key) is not str:
                raise ExecutionRefusal(
                    f"{where} : clé {key!r} de type "
                    f"{type(key).__name__} — un objet JSON n'a que des clés "
                    f"chaînes")
            projete[key] = _publishable(sub, f"{where}.{key}")
        return projete
    if isinstance(value, (list, tuple)):
        return [_publishable(sub, f"{where}[{index}]")
                for index, sub in enumerate(value)]
    if type(value) is float:
        if value != value or value in (float("inf"), float("-inf")):
            raise ExecutionRefusal(
                f"{where} : flottant non fini ({value!r}) — `json.dumps` le "
                f"laisse passer sous un nom que la norme ne connaît pas")
        return value
    if type(value) in _JSON_SCALARS:
        return value
    raise ExecutionRefusal(
        f"{where} : {type(value).__name__} sans forme JSON native — la "
        f"frontière de publication ne convertit pas, elle refuse")


def publishable_plan(plan) -> list:
    """LA PROJECTION CANONIQUE DU PLAN. Il n'y en a qu'une, et tous la
    partagent : l'empreinte `plan_sha256`, le rapport, et toute ligne de
    transcript ou d'artefact qui publierait ce plan.

    Deux encodages du même fait divergent le jour où l'un bouge. C'est
    arrivé ici : le plan est devenu immuable, la conversion a été écrite
    pour l'empreinte, et le rapport ne l'a pas eue — il publiait des
    `mappingproxy` que `json.dumps` refuse. Le rapport ne tombait pas à sa
    construction ; il tombait à sa PUBLICATION, c'est-à-dire chez son
    lecteur.

    Ce qu'elle rend est neuf à chaque appel : le plan interne reste gelé,
    et ce que le lecteur modifie n'est jamais l'objet que l'empreinte
    atteste.
    """
    return _publishable(plan, "plan")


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
        #: LE PLAN EST GELÉ ICI, ET NULLE PART AILLEURS.
        self._plan = self._build_the_plan()
        self._plan_sha256 = hashlib.sha256(
            json.dumps(publishable_plan(self._plan),
                       sort_keys=True, ensure_ascii=False)
            .encode("utf-8")).hexdigest()

    @property
    def plan(self) -> tuple:
        """LE PLAN, CALCULÉ UNE FOIS ET IMMUABLE.

        Il est construit à l'ouverture de la sonde et rendu tel quel : le
        recalculer donnerait deux objets du même fait, et rien ne
        garantirait qu'ils coïncident — c'est le défaut que la revue de
        conception a nommé, et il se ferme en n'ayant plus qu'un objet.

        Les identités suivent la FORMULE DE L1, `client_id`, avec le réseau
        porté par l'étiquette. C'est la seule façon que les `cloid` du plan
        soient ceux que le journal écrit : un ordre dont le `cloid` n'est
        pas celui de L1 est invisible à l'inventaire, donc à la mise à plat,
        donc aux faits de §6.4.

        Et *C3* n'a pas d'identité propre : il se mesure sur le `cloid` du
        chemin de repos sans accusé, parce qu'il mesure la latence de ce
        chemin-là et d'aucun autre (addendum 1.7 §4.3).
        """
        return self._plan

    @property
    def plan_sha256(self) -> str:
        """L'empreinte du plan. C'est ELLE qui prouve que les consommateurs
        — préconditions, genesis, lignes `plan`, exécution, rapport —
        parlent du même objet, et non un commentaire qui l'affirme."""
        return self._plan_sha256

    @property
    def label(self) -> str:
        """L'ÉTIQUETTE, ET C'EST ELLE QUE L1 DOIT PORTER.

        `Executor` dérive lui-même ses `cloid` avec `client_id(candidat,
        coin, frontière, intention)`. Pour que les identités du plan soient
        CELLES QUE LE JOURNAL ÉCRIT — condition sans laquelle l'ordre est
        invisible à l'inventaire de la mise à plat —, le candidat de
        l'exécuteur doit être cette étiquette, et pas le nom du candidat.
        Le réseau y est porté : deux réseaux ne partagent aucun `cloid`.
        """
        return f"probe:{self.network}:{self.candidate}"

    def _build_the_plan(self) -> tuple:
        etiquette = self.label
        propres = {}
        for index, nom in enumerate(SCENARIOS):
            propres[nom] = tuple(
                MappingProxyType({
                    "cloid": client_id(etiquette, COIN, index, role),
                    "coin": COIN, "side": side, "role": role,
                    "quantity_rule": QUANTITY_RULE,
                    "price_rule": (PRICE_RULE_CLOSE if reduce_only
                                   else PRICE_RULE_OPEN),
                    "reduce_only": reduce_only, "delivery": delivery,
                    "tif": tif})
                for role, side, reduce_only, delivery, tif
                in INTENTIONS[nom])
        etapes = tuple(
            MappingProxyType({"scenario": nom, "what": WHAT[nom],
                              "intentions": propres[BORROWS.get(nom, nom)]})
            for nom in SCENARIOS)
        # LE `tif` EST FERMÉ PAR CE QUE LE PORT SAIT PRIXER. La liste
        # précédente n'admettait que les `tif` qui REPOSENT : elle fermait
        # le seul chemin capable de produire une exécution.
        for role, _s, reduce_only, _d, tif in sum(INTENTIONS.values(), ()):
            if not reduce_only and tif not in FACTOR_BY_TIF:
                raise ExecutionRefusal(
                    f"`tif` {tif!r} sans facteur de prix déclaré : le plan "
                    f"ne se construit pas sur un ordre que le port ne sait "
                    f"pas prixer")
        if not etapes:
            raise ExecutionRefusal(
                "plan vide : une campagne sans scénario rendrait un vert "
                "produit par absence totale d'activité")
        return etapes

    def report(self, attempt=None) -> dict:
        """Le rapport publié : les cinq champs, le plan, la tentative LUE,
        et cinq scénarios non mesurés.

        Il ne prend qu'un CHEMIN, et c'est toute la garantie. La version
        précédente acceptait des mesures fournies par l'appelant et les
        validait champ par champ : un validateur de dictionnaires valide ce
        que l'appelant a bien voulu écrire, il ne mesure rien. Ce qui le
        remplace n'est pas un validateur plus sévère, c'est une SOURCE
        différente — un répertoire écrit par l'enregistreur posé sur les
        verbes du transport (§4.4).

        Et lire n'est pas conclure : quel que soit ce que la tentative
        contient, aucun scénario ne vaut `pass` ici. Les prédicats de §5 se
        dérivent de bornes de position nulle et de lectures de clôture qui
        ne sont pas dans cette tranche, et §6.5 interdit de sauver quoi que
        ce soit d'une tentative dont on ne tient pas les bornes.
        """
        return {"attempt": _read_attempt(attempt),
                "commit": self.commit, "run": self.run,
                "network": self.network, "account": self.account,
                "date": datetime.datetime.fromtimestamp(
                    self._now(), datetime.timezone.utc)
                .strftime("%Y-%m-%dT%H:%M:%SZ"),
                "plan_sha256": self._plan_sha256,
                # LA MÊME PROJECTION QUE L'EMPREINTE, et c'est tout le
                # correctif : un `dict(step)` de surface laissait les
                # intentions en `mappingproxy`, donc le rapport ne pouvait
                # pas être publié — alors qu'il n'existe que pour ça.
                "scenarios": [{**step, "status": NOT_MEASURED}
                              for step in publishable_plan(self._plan)],
                "complete": False, "passed": False}


def _measures(path) -> dict:
    """Les trois mesures de §4.3 pour un transcript, plus ses incarnations.

    « Empreinte terminale de la dernière ligne LISIBLE, nombre de lignes
    lisibles, taille en octets du fichier ENTIER » — les trois ne comptent
    pas la même chose, et c'est voulu : une ligne tronquée en fin de fichier
    est un fait (§6.2), et l'écart entre les octets et les lignes est
    précisément ce qui le rend visible.
    """
    state = transcript.read(path)
    lines = state["lines"]
    incarnations = []
    for line in lines:
        who = line.get("incarnation")
        if who and who not in incarnations:
            incarnations.append(who)
    return {"name": Path(path).name, "lines": len(lines),
            "bytes": Path(path).stat().st_size,
            "sha256": transcript.digest_of(lines[-1]) if lines else "",
            "incarnations": incarnations, "chain": state["chain"]}


def _read_attempt(attempt) -> dict:
    """Ce qu'un répertoire de tentative dit de lui-même — LU, jamais fourni.

    Trois faits qui se ressemblent, et trois réponses différentes. Un
    répertoire ABSENT est un refus : « je ne peux pas lire » n'est pas « il
    n'y a rien ». Un répertoire PRÉSENT ET VIDE est une mesure : le témoin
    était branché et n'a rien écrit. Aucun répertoire DEMANDÉ est une
    troisième chose encore : personne n'a posé la question.

    Les confondre est la faute qui coûte. Un enregistreur muet remonterait
    le même état qu'un enregistreur jamais branché — vert par absence, et
    indistinguable en aval.
    """
    if attempt is None:
        return {"status": ATTEMPT_NONE, "transcripts": []}
    if not isinstance(attempt, PATHS):
        raise ExecutionRefusal(
            f"un répertoire de tentative se désigne par un chemin, pas par "
            f"un {type(attempt).__name__} : le rapport LIT une tentative, il "
            f"n'en reçoit pas la conclusion")
    directory = Path(attempt)
    if not directory.is_dir():
        raise ExecutionRefusal(
            f"répertoire de tentative introuvable : {directory}")
    found = [_measures(one) for one in sorted(directory.glob("*.jsonl"))]
    if not found:
        # Le répertoire EXISTE et ne porte aucun transcript : c'est une
        # mesure, pas une absence de question.
        return {"status": ATTEMPT_EMPTY, "transcripts": []}
    if all(one["lines"] == 0 for one in found):
        # LE CAS CONCRET DE L'INCIDENT. Distinguer au niveau du RÉPERTOIRE
        # ne suffisait pas : un fichier CRÉÉ et resté à zéro octet entrait
        # dans les mesures et se classait `rompue` — ce qui dit « la chaîne
        # ne se relit pas », pas « rien n'a été écrit ». Une troncature et
        # un silence total ne sont pas le même fait, et c'est le second qui
        # décrit un témoin branché qui n'a rien dit.
        return {"status": ATTEMPT_EMPTY, "transcripts": found}
    return {"status": (ATTEMPT_VALID if all(one["chain"] for one in found)
                       else ATTEMPT_BROKEN),
            "transcripts": found}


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
