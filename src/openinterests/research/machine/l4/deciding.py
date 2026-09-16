"""ENREGISTRER ET PUBLIER LA DÉCISION D'UN APPUI ACCEPTÉ — une seule fois.

`MACHINE-V2.md` §2quinquies.8 point 3 (« Alors seulement : ligne de
décision durable, publication ») et §2quinquies.5.2 ; brief
`docs/tranches/2026-09-16-enregistrer-et-publier-la-decision.md`.

CE QUE L'APPELANT FOURNIT : UN VERDICT, ET RIEN D'AUTRE
--------------------------------------------------------
Le verdict vient de `approval_click.juger_appui`, qui a déjà vérifié les
six conditions. La ligne de décision se construit depuis la PROPOSITION
qu'il porte — relue du registre des intentions — et non depuis un champ que
l'appelant aurait pu substituer : c'est la leçon de #467, où un nonce
inventé et une fenêtre élargie avaient atteint le journal.

UNE DÉCISION PAR INTENTION, JAMAIS RÉÉCRITE
--------------------------------------------
Une intention qui porte déjà une décision n'en reçoit pas de seconde. Si sa
publication manque, c'est la PUBLICATION qui se reprend, pas la décision.

LA PROCÉDURE DE DURABILITÉ VIT AILLEURS, ET UNE SEULE FOIS
-----------------------------------------------------------
`Publisher.publish` porte les trois temps — `fsync` du fichier,
synchronisation du répertoire, `write_durably` de `publiée`. Ce module les
APPELLE, au chemin nominal comme à la reprise ; les recopier en ferait deux
procédures, qui divergeraient le jour où l'une changerait.

CE QU'IL NE FAIT PAS
--------------------
Il ne parle à personne : l'accusé du clic, l'édition du message et l'alerte
tirée du registre sont l'objet de la livraison suivante. Il ne lit aucune
horloge — le temps lui est FOURNI — et n'importe, de la machine gelée, que
les primitives d'écriture durable déjà réutilisées par les registres
(précision « primitives durables seules », révision R8).
"""
from __future__ import annotations

from ..execution import ExecutionRefusal
from . import registry
from .approval_click import DECISION_APPROUVEE, DECISION_REFUSEE
from .decision import DECISION, dans_la_fenetre, manquants
from .publication import Publisher, publication_concordante

#: LES DEUX VERDICTS QUI ÉCRIVENT, et l'événement que chacun écrit. Une
#: confirmation demandée et un refus des six conditions n'écrivent rien.
ECRIVENT = {DECISION_APPROUVEE: "approuvée", DECISION_REFUSEE: "refusée"}

#: Les événements de décision, tels que le registre les porte.
DECIDEES = tuple(ECRIVENT.values())


class Decideur:
    """L'étape qui transforme un appui accepté en décision durable.

    Elle POSSÈDE son publieur au lieu d'en hériter : la discipline de
    rupture et la procédure de publication restent là où elles sont
    écrites, et ce module ne peut pas les contourner sans qu'on le voie.
    """

    def __init__(self, decisions_path, *, now):
        self._publieur = Publisher(decisions_path, now=now)
        self._now = now

    @property
    def path(self):
        return self._publieur.path

    @property
    def broken(self):
        """La raison de la rupture du publieur, ou `None`."""
        return self._publieur.broken

    def close(self) -> None:
        self._publieur.close()

    def _etat(self) -> dict:
        """Le registre des décisions, RELU et intact.

        Ce qu'on ne sait pas lire n'autorise rien : on n'écrit pas une
        décision dans une chaîne qu'on ne sait pas suivre.
        """
        etat = registry.read(self.path)
        if etat["verdict"] != registry.INTACT:
            raise ExecutionRefusal(
                f"registre des décisions {etat['verdict']} : "
                f"{etat.get('why', 'illisible')} — aucune décision écrite")
        return etat

    @staticmethod
    def _decisions(etat: dict, intention_id) -> list:
        return [l for l in etat["lines"] if l.get("event") in DECIDEES
                and l.get("intention_id") == intention_id]

    def enregistrer(self, verdict) -> dict:
        """Écrit la décision d'un appui accepté, puis la publie.

        Rend `{"decision", "publication"}`. Tout refus précède l'écriture :
        le registre ne bouge pas d'un octet.
        """
        evenement = ECRIVENT.get(
            verdict.get("verdict") if isinstance(verdict, dict) else None)
        if evenement is None:
            raise ExecutionRefusal(
                f"verdict {verdict.get('verdict') if isinstance(verdict, dict) else verdict!r} "
                f"— seul un appui accepté devient une décision")
        proposition = verdict.get("proposition")
        if not isinstance(proposition, dict):
            raise ExecutionRefusal(
                "verdict sans la proposition relue — le nonce et la fenêtre "
                "ne s'inventent pas")
        #: LE NONCE ET LA FENÊTRE VIENNENT DE LA PROPOSITION, jamais du
        #: verdict à plat : un appelant ne peut pas les substituer.
        ligne = {"event": evenement}
        ligne.update({c: proposition[c] for c in DECISION if c in proposition})
        absents = manquants(ligne, DECISION)
        if absents:
            raise ExecutionRefusal(
                f"proposition sans {absents} — une décision qu'on ne sait "
                f"pas situer dans le temps ne s'enregistre pas")
        #: UNE CLÉ PRÉSENTE ET NULLE N'EST PAS UN CHAMP. `manquants` juge
        #: l'ABSENCE de la clé : sans ce refus, une proposition portant
        #: `nonce: None` écrivait une décision au nonce nul, qu'aucun bouton
        #: ne peut plus désigner — constaté, reproduit, puis fermé ici.
        nuls = [c for c in DECISION if ligne[c] is None]
        if nuls:
            raise ExecutionRefusal(
                f"proposition dont {nuls} vaut None — une clé nulle n'est pas "
                f"un champ, et une décision nulle ne désigne rien")
        etat = self._etat()
        deja = self._decisions(etat, ligne["intention_id"])
        if deja:
            raise ExecutionRefusal(
                f"{ligne['intention_id']} déjà {deja[0]['event']} — une "
                f"décision par intention, jamais réécrite")
        ecrite = self._publieur.decide(ligne)
        publiee = self._publieur.publish({"intention_id": ecrite["intention_id"],
                                          "sha": ecrite["sha"]})
        return {"decision": ecrite, "publication": publiee}

    def reprendre(self) -> dict:
        """Publie les décisions visibles qu'aucune ligne `publiée` n'atteste
        et qui sont ENCORE dans leur fenêtre.

        Rend un COMPTE RENDU, `{"publiées", "expirées"}` — pas seulement ce
        qui a été écrit. Une approbation de Vincent qui a expiré avant sa
        publication est un fait que personne ne doit découvrir par le
        silence : la reprise la NOMME, pour que son appelant l'affiche ou
        l'alerte. Elle ne l'ÉCRIT pas : la règle d'arrêt du lot n'autorise
        que `approuvée`, `refusée` et `publiée` — une ligne de plus ferait
        perdre le lot.

        Même procédure qu'au chemin nominal. Rien n'est jamais republié ni
        réécrit.
        """
        etat = self._etat()
        publiees, expirees = [], []
        for ligne in etat["lines"]:
            if ligne.get("event") not in DECIDEES:
                continue
            if publication_concordante(etat["lines"], ligne) is not None:
                continue
            if not dans_la_fenetre(ligne, self._now()):
                expirees.append(ligne)
                continue
            publiees.append(self._publieur.publish(
                {"intention_id": ligne["intention_id"], "sha": ligne["sha"]}))
        return {"publiées": publiees, "expirées": expirees}
