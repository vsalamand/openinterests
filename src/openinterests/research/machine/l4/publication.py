"""LA PUBLICATION D'UNE DÉCISION — et l'arrêt de l'écrivain en panne.

`MACHINE-V2.md` §2quinquies.5.2 ; brief
`docs/tranches/2026-09-13-l4a1-t1b-ii-publication.md`, qui porte le détail
des chemins et des preuves.

LE FAIT QUI GOUVERNE TOUT : « après `flush`, une ligne est lisible par un
autre processus avant d'être durable ; le verrou ne publie rien ». Se fier
à la LISIBILITÉ enverrait un ordre réel sur une approbation que le disque
n'a jamais reçue, et un redémarrage l'effacerait APRÈS l'ordre. Une seule
ligne vaut durabilité : `publiée`.

Ce module ne consomme rien : la machine d'état, l'unicité et l'ancrage L1
sont T2.
"""
from __future__ import annotations

import os

from ..execution import ExecutionRefusal, sync_directory
from . import registry

#: LES TROIS ÉTATS D'UNE PUBLICATION, CONSTATÉS — jamais déduits.
PUBLIEE, ABSENTE, INDETERMINEE = "publiée", "absente", "indéterminée"
RESULTATS = (PUBLIEE, ABSENTE, INDETERMINEE)

#: Les champs qu'une décision doit porter pour être DÉCIDÉE.
DECISION = ("intention_id", "nonce", "not_before", "not_after")

#: … et ceux qu'elle doit porter pour être PUBLIÉE. `sha` s'ajoute : il
#: naît de l'écriture de la décision, donc après `decide`, et `publish` le
#: lit. Le garde de `decide` ne le couvrait pas, et la publication mourait
#: un champ plus loin sur le `KeyError` que ce garde existe pour éviter.
PUBLIABLE = DECISION + ("sha",)


def _manquants(decision, champs) -> list:
    """Les champs absents, nommés. Un contrat, un seul contrôle."""
    if not isinstance(decision, dict):
        return list(champs)
    return [c for c in champs if c not in decision]


def _dans_la_fenetre(decision, maintenant) -> bool:
    """La fenêtre est celle de LA DÉCISION, et le temps est INJECTÉ."""
    return decision["not_before"] <= maintenant <= decision["not_after"]


class Publisher:
    """L'écrivain de `decisions.jsonl`, et la seule voie qui y écrit.

    L'ÉCRIVAIN EST DÉTENU, SANS VOIE PUBLIQUE D'ÉCRITURE DIRECTE. Aucun
    attribut ne l'expose : un appelant qui pourrait `append` lui-même
    écrirait une décision sans jamais la publier, et un lecteur la
    prendrait pour durable sur sa seule visibilité.
    """

    def __init__(self, path, *, now):
        self._writer = registry.Writer(path)
        self._now = now
        #: LA RUPTURE N'EXISTE QU'ICI, et elle gouverne TOUTES les
        #: écritures — décision comprise, pas seulement la publication.
        self._brise = None

    @property
    def broken(self):
        """La raison de la rupture, ou `None`."""
        return self._brise

    @property
    def path(self):
        return self._writer.path

    def _refuse_si_brise(self) -> None:
        if self._brise is not None:
            raise ExecutionRefusal(
                f"écrivain brisé ({self._brise}) — il n'écrit plus, et il "
                f"garde son verrou jusqu'à l'arrêt du processus")

    def _fsync_du_fichier(self) -> None:
        """*(a)* — LE FICHIER, PAR SON PROPRE DESCRIPTEUR.

        Emprunter celui de l'écrivain ferait dépendre la publication d'un
        attribut privé d'un autre objet : la synchronisation disparaîtrait
        en silence le jour où il changerait de nom. Fermer CELUI-CI ne rend
        rien — `flock` est attaché à une ouverture, pas à un fichier.
        """
        fd = os.open(self.path, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def decide(self, decision: dict) -> dict:
        """Écrit la décision. Elle n'est PAS encore durable pour un lecteur."""
        self._refuse_si_brise()
        manquants = _manquants(decision, DECISION)
        if manquants:
            raise ExecutionRefusal(
                f"décision sans {manquants} — une décision qu'on ne sait pas "
                f"situer dans le temps ne se publie pas")
        try:
            return self._writer.append(decision)
        except Exception as exc:            # noqa: BLE001
            #: MÊME RESSOURCE, MÊME DISCIPLINE : une panne ici peut laisser
            #: une fin déchirée, donc l'écrivain s'arrête et l'erreur
            #: remonte sans que rien ne continue derrière elle.
            self._brise = f"écriture de la décision levée ({exc})"
            raise

    def publish(self, decision: dict) -> dict:
        """LA PROCÉDURE EN TROIS TEMPS, la même au nominal et à la reprise.

        *(a)* `fsync` du fichier par son propre descripteur, *(b)* du
        répertoire, *(c)* `write_durably` de `publiée`. Voir `publiée`
        implique que *(a)* et *(b)* ont rendu la main ; que `publiée` soit
        elle-même durable est SANS EFFET sur la sûreté — c'est la garantie
        choisie, et la resserrer détruirait une décision que le disque a
        reçue.
        """
        self._refuse_si_brise()
        manquants = _manquants(decision, PUBLIABLE)
        if manquants:
            raise ExecutionRefusal(
                f"décision sans {manquants} — refus AVANT toute "
                f"synchronisation, jamais un `KeyError` plus loin")
        #: ET LA DÉCISION DOIT ÊTRE AU JOURNAL, INTACTE. Publier une
        #: décision que le journal ne porte pas — ou qu'il porte sous une
        #: autre empreinte — lierait la ligne `publiée` à un acte que
        #: personne ne peut relire. Le contrôle précède *(a)* : on ne
        #: synchronise pas pour une décision qui n'existe pas.
        etat = registry.read(self.path)
        if etat["verdict"] != registry.INTACT:
            raise ExecutionRefusal(
                f"journal {etat['verdict']} avant publication : "
                f"{etat['why']} — aucune synchronisation")
        if not any(l.get("sha") == decision["sha"]
                   and l.get("intention_id") == decision["intention_id"]
                   for l in etat["lines"]):
            raise ExecutionRefusal(
                f"décision {decision['intention_id']} absente du journal "
                f"sous l'empreinte {decision['sha'][:12]}… — rien à publier")
        maintenant = self._now()
        if not _dans_la_fenetre(decision, maintenant):
            raise ExecutionRefusal(
                f"décision {decision['intention_id']} hors de sa fenêtre à "
                f"{maintenant} — aucune ligne n'est écrite, elle expire")
        try:                                    # (a) puis (b)
            self._fsync_du_fichier()
            sync_directory(self.path.parent)
        except OSError as exc:
            self._brise = f"synchronisation préalable en échec ({exc})"
            return {"resultat": ABSENTE, "line": None,
                    "why": f"{self._brise} — aucune `publiée` n'a été tentée"}
        try:                                    # (c)
            #: LA CONSTRUCTION EST DANS LA CAPTURE : hors d'elle, une levée
            #: ne passait pas par la relecture et l'écrivain se croyait
            #: sain. Le NONCE est celui de la décision — en régénérer un
            #: ferait deux identités d'un même acte.
            ligne = {"event": "publiée",
                     "intention_id": decision["intention_id"],
                     "nonce": decision["nonce"],
                     "decision_sha256": decision["sha"]}
            return {"resultat": PUBLIEE, "line": self._writer.append(ligne),
                    "why": ""}
        except Exception as exc:                # noqa: BLE001
            #: ON NE DÉDUIT RIEN DE L'EXCEPTION. Elle dit qu'un appel a
            #: échoué, pas ce que le fichier contient : la ligne peut être
            #: complète, absente, ou le journal indéterminé. On RELIT.
            self._brise = f"publication levée ({exc})"
            return self._constate(decision, exc)

    def _constate(self, decision: dict, exc) -> dict:
        """L'état EXACT de la publication, relu sur le journal."""
        etat = registry.read(self.path)
        if etat["verdict"] == registry.INDETERMINE:
            return {"resultat": INDETERMINEE, "line": None,
                    "why": f"{etat['why']} — publication non établie ({exc})"}
        for ligne in reversed(etat["lines"]):
            if (ligne.get("event") == "publiée"
                    and ligne.get("intention_id") == decision["intention_id"]
                    and ligne.get("nonce") == decision["nonce"]
                    and ligne.get("decision_sha256") == decision["sha"]):
                return {"resultat": PUBLIEE, "line": ligne,
                        "why": f"ligne complète malgré {exc}"}
        return {"resultat": ABSENTE, "line": None,
                "why": f"aucune ligne `publiée` au journal ({exc})"}

    def close(self) -> None:
        """Rend le verrou — SAUF si l'écrivain est brisé : le rendre
        laisserait un autre prendre la suite d'un fichier dont la
        durabilité ne répond plus."""
        if self._brise is None:
            self._writer.close()
