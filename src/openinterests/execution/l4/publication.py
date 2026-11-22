"""PUBLIER EXACTEMENT LA DÉCISION ENREGISTRÉE — et rien de ce que
l'appelant raconte.

`MACHINE-V2.md` §2quinquies.5.2 ; brief
`docs/tranches/2026-09-14-l4b1-publier-exactement.md`.

CE QUE L'APPELANT FOURNIT : L'IDENTITÉ, ET RIEN D'AUTRE
--------------------------------------------------------
`intention_id` et `sha`. Le nonce et la fenêtre sont RELUS sur la décision
durable. C'est une impossibilité, pas une recommandation : la valeur de
l'appelant n'est jamais lue, donc elle ne peut pas être publiée.

Sans cela — et c'est prouvé, sur la branche `l4a1-t1b-ii-publication`
conservée à `e46a7dcc2b33771d75d457a5e82db1305a2ff2a6` — le rattachement
retrouvait la bonne décision sur `(sha, intention_id)`, puis écrivait le
nonce de l'appelant et jugeait SA fenêtre. Deux reproductions :

  nonce substitué  → la ligne `publiée` part avec un nonce inventé alors
                     que la décision durable en porte un autre : DEUX
                     IDENTITÉS POUR UN MÊME ACTE ;
  fenêtre élargie  → la publication passe HORS de la fenêtre enregistrée,
                     parce que la fenêtre contrôlée n'est pas celle qui a
                     été écrite.

CE QUI VAUT DURABILITÉ
-----------------------
« Après `flush`, une ligne est lisible par un autre processus avant d'être
durable ; le verrou ne publie rien. » Une seule ligne vaut durabilité :
`publiée`. La procédure est en trois temps, la même au nominal et à la
reprise : *(a)* `fsync` du fichier par son PROPRE descripteur, *(b)*
`fsync` du répertoire, *(c)* `write_durably` de `publiée`.

ET UNE EXCEPTION PENDANT (c) NE PROUVE RIEN
--------------------------------------------
Voir `publiée` implique que *(a)* et *(b)* ont rendu la main. Que `publiée`
soit ELLE-MÊME durable est SANS EFFET sur la sûreté : une publication
complète après les synchronisations préalables reste VALABLE même si son
propre `fsync` échoue. Resserrer cette garantie détruirait une décision
que le disque a reçue.

Donc, si *(c)* lève : l'écrivain se brise et garde son verrou — la
discipline de `Recorder` — mais on N'AFFIRME NI L'ABSENCE NI
L'INVALIDITÉ. On dit qu'on ne sait pas. Le constat explicite — lequel des
trois états — est l'objet de l'unité suivante ; l'affirmer ici la rendrait
impossible à écrire sans changer un comportement déjà livré.

Ce module ne consomme rien : la machine d'état et l'unicité sont T2.
"""
from __future__ import annotations

import os

from ..execution import ExecutionRefusal, sync_directory
from . import registry
from .decision import DECISION, dans_la_fenetre, manquants
from .recording import Recorder

#: CE QUE L'APPELANT FOURNIT, ET RIEN DE PLUS. Tout le reste est relu.
IDENTITE = ("intention_id", "sha")

#: L'événement qu'une publication écrit. Une ligne déjà `publiée` n'est
#: jamais prise pour la décision qu'elle atteste.
PUBLIEE = "publiée"


#: LES TROIS ÉTATS D'UNE PUBLICATION, CONSTATÉS — jamais déduits.
#:
#: Une exception dit qu'un APPEL a échoué, pas ce que le fichier contient.
#: La ligne peut être complète, absente, ou le journal indéterminé :
#: choisir l'un des trois sans relire, c'est inventer.
#:
#: Ils ne sont pas rendus dans un champ `resultat` qu'un appelant pourrait
#: ignorer : `PUBLIEE` est un RETOUR, les deux autres sont des levées. Un
#: appelant distrait ne peut pas prendre une absence pour un succès.
PUBLIEE_CONSTATEE, ABSENTE, INDETERMINEE = "publiée", "absente", "indéterminée"
RESULTATS = (PUBLIEE_CONSTATEE, ABSENTE, INDETERMINEE)


class PublicationAbsente(Exception):
    """AUCUNE LIGNE `publiée` AU JOURNAL — et on l'a RELU pour le dire.

    Ce n'est pas un refus : un refus dit « rien n'a été TENTÉ ». Ici
    l'écriture a été tentée, elle a échoué, et la relecture établit qu'elle
    n'a rien laissé.
    """


class PublicationIndeterminee(Exception):
    """L'ÉTAT N'A PAS PU ÊTRE ÉTABLI — et ce n'est pas un refus.

    Le journal n'est pas intact : la ligne peut être complète et VALABLE,
    ou absente. Ranger ce cas parmi les refus ferait conclure à l'absence,
    et détruirait une décision que le disque a reçue.
    """


def publication_concordante(lignes, decision):
    """LA ligne `publiée` qui atteste CETTE décision-là, ou `None`.

    Les trois faits ENSEMBLE : même intention, même nonce, même empreinte
    de la ligne de décision. Une `publiée` d'empreinte discordante
    n'atteste rien (§2quinquies.5.2).

    Écrite ICI, une seule fois : le constat de panne, le jugement d'accord
    consommable et la reprise du récepteur posent la même question, et
    trois copies divergeraient le jour où l'une changerait.
    """
    return next((l for l in reversed(lignes)
                 if l.get("event") == PUBLIEE
                 and l.get("intention_id") == decision.get("intention_id")
                 and l.get("nonce") == decision.get("nonce")
                 and l.get("decision_sha256") == decision.get("sha")), None)


class Publisher(Recorder):
    """Écrivain de `decisions.jsonl` qui sait aussi PUBLIER.

    Il hérite de `Recorder` : la discipline de rupture — un écrivain brisé
    n'écrit plus et ne rend pas son verrou — ne se réécrit pas. La
    redéfinir en ferait deux, qui divergeraient.
    """

    def __init__(self, path, *, now):
        super().__init__(path)
        self._now = now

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

    def _enregistree(self, identite: dict) -> dict:
        """LA DÉCISION DURABLE, RELUE — la seule source du nonce et de la
        fenêtre.

        Le journal doit être INTACT : publier sur un journal déchiré
        lierait la ligne `publiée` à un acte que personne ne peut relire.

        Une ligne `publiée` n'est jamais prise pour une décision : elle
        atteste un acte, elle n'en est pas un.
        """
        etat = registry.read(self.path)
        if etat["verdict"] != registry.INTACT:
            raise ExecutionRefusal(
                f"journal {etat['verdict']} avant publication : "
                f"{etat['why']} — aucune synchronisation")
        for ligne in reversed(etat["lines"]):
            if (ligne.get("event") != PUBLIEE
                    and ligne.get("sha") == identite["sha"]
                    and ligne.get("intention_id") == identite["intention_id"]):
                return ligne
        raise ExecutionRefusal(
            f"décision {identite['intention_id']} absente du journal sous "
            f"l'empreinte {identite['sha'][:12]}… — rien à publier")

    def _constate(self, enregistree: dict, exc) -> dict:
        """L'ÉTAT EXACT DE LA PUBLICATION, RELU SUR LE JOURNAL.

        On ne déduit RIEN de l'exception : elle dit qu'un appel a échoué,
        pas ce que le fichier contient. Trois issues, et chacune est
        constatée.

        LE JOURNAL DÉCHIRÉ N'EST PAS RÉPARÉ. `registry.read` le CONSTATE ;
        le réparer ici effacerait la trace de ce qui s'est passé, et la
        publication resterait tout aussi indéterminée.

        ET ON NE REPUBLIE JAMAIS. Le constat dit l'état ; republier
        écrirait une seconde ligne pour un acte qui en a peut-être déjà
        une.
        """
        etat = registry.read(self.path)
        if etat["verdict"] == registry.INDETERMINE:
            raise PublicationIndeterminee(
                f"{etat['why']} — publication NON ÉTABLIE ({exc}). La ligne "
                f"peut être complète et valable, ou absente : le journal ne "
                f"permet pas de trancher. Ni republier ni réparer sans "
                f"décision") from exc
        #: LIGNE COMPLÈTE MALGRÉ LA PANNE : la publication est VALABLE.
        #: C'est la garantie que B1 tenait sans pouvoir l'établir — ici
        #: elle est RELUE, par la question posée une seule fois.
        attestee = publication_concordante(etat["lines"], enregistree)
        if attestee is not None:
            return attestee
        raise PublicationAbsente(
            f"aucune ligne `publiée` au journal pour "
            f"{enregistree['intention_id']} ({exc}) — le journal est intact, "
            f"donc l'absence est ÉTABLIE, pas supposée") from exc

    def publish(self, identite: dict) -> dict:
        """Publie la décision que le journal porte sous cette identité."""
        self._refuse_si_brise()
        absents = manquants(identite, IDENTITE)
        if absents:
            raise ExecutionRefusal(
                f"identité sans {absents} — l'appelant ne fournit que "
                f"{list(IDENTITE)}, et rien d'autre n'est lu chez lui")

        enregistree = self._enregistree(identite)
        #: LE CONTRAT EST CONTRÔLÉ SUR LA LIGNE RELUE, AVANT TOUT `fsync`.
        #: Une décision durable à qui il manque un champ ne se publie pas —
        #: et le découvrir après la synchronisation ferait mourir la
        #: publication un champ plus loin, sur un `KeyError` nu.
        absents = manquants(enregistree, DECISION)
        if absents:
            raise ExecutionRefusal(
                f"la décision enregistrée {identite['intention_id']} n'a pas "
                f"{absents} — refus AVANT toute synchronisation")

        maintenant = self._now()
        #: LA FENÊTRE DE LA LIGNE RELUE, jamais celle de l'appelant. C'est
        #: la seconde des deux reproductions de #467 : une fenêtre élargie
        #: par l'appelant faisait publier hors de la fenêtre ENREGISTRÉE.
        if not dans_la_fenetre(enregistree, maintenant):
            raise ExecutionRefusal(
                f"décision {identite['intention_id']} hors de SA fenêtre "
                f"enregistrée à {maintenant} — aucune ligne n'est écrite, "
                f"elle expire")

        try:                                    # (a) puis (b)
            self._fsync_du_fichier()
            sync_directory(self.path.parent)
        except OSError as exc:
            #: ICI, DIRE L'ABSENCE EST SÛR : aucune `publiée` n'a été
            #: tentée. C'est le seul endroit du module où on peut
            #: l'affirmer.
            self._brise = f"synchronisation préalable en échec ({exc})"
            raise ExecutionRefusal(
                f"{self._brise} — aucune `publiée` n'a été tentée")

        try:                                    # (c)
            #: LA CONSTRUCTION EST DANS LA CAPTURE : hors d'elle, une levée
            #: ne passait pas par la rupture et l'écrivain se croyait sain.
            #: LE NONCE EST CELUI DE LA LIGNE RELUE — première des deux
            #: reproductions de #467.
            ligne = {"event": PUBLIEE,
                     "intention_id": enregistree["intention_id"],
                     "nonce": enregistree["nonce"],
                     "decision_sha256": enregistree["sha"]}
            return self._writer.append(ligne)
        except Exception as exc:                # noqa: BLE001
            #: L'ÉCRIVAIN SE BRISE D'ABORD, quel que soit le constat : la
            #: discipline de `Recorder` ne dépend pas de ce qu'on va lire.
            self._brise = f"publication levée ({exc})"
            return self._constate(enregistree, exc)
