"""LA PUBLICATION D'UNE DÉCISION — et l'arrêt de l'écrivain en panne.

`MACHINE-V2.md` §2quinquies.5.2. Lot L4a-1, morceau T1b-ii ; brief
`docs/tranches/2026-09-13-l4a1-t1b-ii-publication.md`.

LE FAIT QUI GOUVERNE TOUT
---------------------------
« Après `flush`, une ligne est lisible par un autre processus avant d'être
durable ; le verrou ne publie rien. » Un consommateur qui se fierait à la
LISIBILITÉ enverrait un ordre réel sur une approbation que le disque n'a
jamais reçue — et un redémarrage la ferait disparaître APRÈS l'ordre.

Une seule ligne vaut durabilité : `publiée`. Rien d'autre.

CE QUE CE MODULE NE FAIT PAS
------------------------------
Il ne consomme rien. Une décision publiée n'autorise aucun ordre : la
machine d'état, l'unicité et l'ancrage L1 sont T2.
"""
from __future__ import annotations

import os

from ..execution import ExecutionRefusal, sync_directory
from . import registry

#: LES TROIS ÉTATS D'UNE PUBLICATION, CONSTATÉS — jamais déduits.
PUBLIEE, ABSENTE, INDETERMINEE = "publiée", "absente", "indéterminée"
RESULTATS = (PUBLIEE, ABSENTE, INDETERMINEE)

#: Les champs qu'une décision doit porter pour être publiable.
DECISION = ("intention_id", "nonce", "not_before", "not_after")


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

        §2quinquies.5.2 le dit ainsi, et ce n'est pas une formule : aller
        chercher le descripteur de l'écrivain ferait dépendre la
        publication d'un attribut privé d'un autre objet, et le jour où il
        changerait de nom, la synchronisation disparaîtrait en silence.

        Fermer CE descripteur ne rend rien : le verrou vit sur celui de
        l'écrivain, et `flock` est attaché à une ouverture, pas à un
        fichier.
        """
        fd = os.open(self.path, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def decide(self, decision: dict) -> dict:
        """Écrit la décision. Elle n'est PAS encore durable pour un lecteur."""
        self._refuse_si_brise()
        manquants = [c for c in DECISION if c not in decision]
        if manquants:
            raise ExecutionRefusal(
                f"décision sans {manquants} — une décision qu'on ne sait pas "
                f"situer dans le temps ne se publie pas")
        return self._writer.append(decision)

    def publish(self, decision: dict) -> dict:
        """LA PROCÉDURE EN TROIS TEMPS, la même au nominal et à la reprise.

        *(a)* `fsync` du fichier par son PROPRE descripteur ; *(b)*
        synchronisation du répertoire ; *(c)* `write_durably` de `publiée`.

        Voir `publiée` implique que *(a)* et *(b)* ont rendu la main. Que
        `publiée` soit elle-même durable est SANS EFFET sur la sûreté :
        c'est la garantie choisie, et la resserrer détruirait une décision
        que le disque a reçue.

        Les deux synchronisations ne se confondent pas : celles qui
        PRÉCÈDENT portent la garantie ; celle de *(c)* n'en porte aucune.
        """
        self._refuse_si_brise()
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
        ligne = {"event": "publiée", "intention_id": decision["intention_id"],
                 #: LE NONCE EST CELUI DE LA DÉCISION. En régénérer un
                 #: ferait deux identités d'un même acte.
                 "nonce": decision["nonce"], "decision_sha256": decision["sha"]}
        try:                                    # (c)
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

    def resume(self, decisions) -> list:
        """LA REPRISE PASSE PAR LA MÊME PROCÉDURE, jamais par une autre.

        Une décision relue sans `publiée` n'est JAMAIS republiée sur simple
        relecture : elle repasse par `publish`, donc par *(a)–(c)*, et
        seulement si elle est encore dans sa fenêtre. Sinon, aucune ligne.
        """
        etat = registry.read(self.path)
        if etat["verdict"] == registry.INDETERMINE:
            raise ExecutionRefusal(
                f"journal indéterminé à la reprise : {etat['why']} — aucune "
                f"réparation, aucune republication")
        publiees = {(l.get("intention_id"), l.get("nonce"))
                    for l in etat["lines"] if l.get("event") == "publiée"}
        rendus = []
        for decision in decisions:
            if (decision["intention_id"], decision["nonce"]) in publiees:
                continue
            if not _dans_la_fenetre(decision, self._now()):
                rendus.append({"resultat": ABSENTE, "line": None,
                               "why": "hors fenêtre à la reprise — expirée"})
                continue
            rendus.append(self.publish(decision))
        return rendus

    def close(self) -> None:
        """Rend le verrou — SAUF si l'écrivain est brisé.

        Un écrivain brisé garde son verrou jusqu'à l'arrêt du processus :
        le rendre laisserait un autre prendre la suite d'un fichier dont la
        durabilité ne répond plus.
        """
        if self._brise is None:
            self._writer.close()
