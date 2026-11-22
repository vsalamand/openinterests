"""RÉPONDRE AUX APPUIS ET AFFICHER LA DÉCISION PUBLIÉE — rien de plus.

`MACHINE-V2.md` §2quinquies.8 point 3 ; brief
`docs/tranches/2026-09-16-repondre-aux-clics.md`.

L'ORDRE EST CELUI DE LA SPÉCIFICATION
--------------------------------------
« Alors seulement : ligne de décision durable, publication,
`answerCallbackQuery`, édition du message. Tout échec → réponse
explicative, aucune ligne. » Aucun écran n'annonce une décision que le
disque n'a pas encore rendue durable.

UNE FICHE PAPER RÉPOND D'ABORD, ET N'ANNONCE RIEN
--------------------------------------------------
Révision du 2026-09-23 (Vincent, revue du parcours Telegram) : sur le seul
réseau `paper`, la réponse à l'appui part AVANT l'écriture, et dit « reçu,
en cours ». Elle ne prononce aucune décision — la règle ci-dessus tient
donc entière — et supprime les secondes de silence qu'un approbateur
lisait comme une panne. Si l'écriture échoue, le message porte le refus
en toutes lettres, boutons gardés. Le canary garde l'ordre d'origine et
son alerte bloquante : là, un ordre peut partir.

CHAQUE APPUI RELIT LES REGISTRES
---------------------------------
Aucune mémoire de processus ne remplace une lecture — à une exception
près, voulue : le premier appui « Approve » reste EN MÉMOIRE. Perdu au
redémarrage, il faut réappuyer, ce qui ne peut rien décider seul.

TOUT CE QUI PEUT REFUSER SE COMPOSE AVANT L'ÉCRITURE
-----------------------------------------------------
L'écran de confirmation et l'alerte sont composés avant tout effet. L'écran
final, lui, porte l'empreinte de la décision ÉCRITE : il vient après, et il
n'a ni champ facultatif ni longueur approchant la borne.

UN AFFICHAGE EN RETARD N'EST PAS UNE DÉCISION MANQUÉE
------------------------------------------------------
Si la réponse ou l'édition échoue APRÈS la publication, la décision reste
durable. Le répondeur le DIT — il ne lève pas, ce qui ferait croire à un
échec de décision — et la reprise rattrape l'affichage.

CE QU'IL NE FAIT PAS
---------------------
Il n'ouvre aucune connexion, ne lit aucune horloge, n'écrit qu'à travers
`Decideur`, et n'affiche jamais un mot d'ordre envoyé ou exécuté.
"""
from __future__ import annotations

import logging
import time

from openinterests.notify.telegram import TelegramError
from openinterests.simulation import telegram_text as papier
from openinterests.simulation.model import CONFIRM_S, label, parse_utc, signal_number
from ..execution import ExecutionRefusal
from . import registry
from .approval_click import (CONFIRMATION_DEMANDEE, CONFIRMER,
                             DECISION_APPROUVEE, REFUSE, REFUSER,
                             callback_data, juger_appui)
from .cards import (DEJA_OUVERTE, cartes_ouvertes, est_une_ouverture,
                    juger_ouverture)
from .deciding import DECIDEES
from .emission import VOID, _identifiant
from .lifecycle import PROPOSEE, VIVANTE, fin_locale
from .motif import est_un_motif, juger_motif
from .publication import publication_concordante
from .rendering import (carte_a_la_demande, est_testnet, refus_d_entree, texte_alerte,
                        ux_papier,
                        texte_confirmation, texte_final, texte_initial)

log = logging.getLogger("openinterests.approval")

#: CE QU'UNE REPRISE NOMME AU LIEU DE LEVER : une panne du service — dont
#: `TelegramError` est la définition unique, tenue par le module d'envoi —
#: ou une proposition qu'on ne sait plus montrer. Tout le reste est une
#: erreur de programmation, et remonte (constat du gate QA, #495).
RATTRAPABLES = (TelegramError, ExecutionRefusal)

#: Les deux boutons du second écran. `Reject` y reste : sans lui, une
#: demande de confirmation deviendrait un entonnoir.
#: Son mot dit son effet (arbitrage H, validation groupée de Vincent du 2026-11-02, les mots de la page d'un asset) :
#: « Place order » envoie l'ordre, « Prepare trade » autorise une attente (`send_after`) sans rien envoyer encore.
BOUTONS_CONFIRMATION = (("Place order", CONFIRMER), ("Reject", REFUSER))
ATTENTE = "Prepare trade"


def _clavier_confirmation(nonce: str, proposition=None) -> dict:
    attente = bool((proposition or {}).get("send_after"))
    return {"inline_keyboard": [[{"text": ATTENTE if attente and geste == CONFIRMER else libelle,
                                  "callback_data": callback_data(geste, nonce)}
                                 for libelle, geste in BOUTONS_CONFIRMATION]]}


class Repondeur:
    """L'appui, du jugement à l'affichage — avec des pièces existantes.

    `transport` porte les quatre verbes déclarés ; `decideur` écrit et
    publie ; `emetteur` repose les claviers. Rien de leur procédure n'est
    recopié ici.
    """

    def __init__(self, transport, decideur, emetteur, *, jeton, chat, admis,
                 intentions_path, now, motifs=None, cartes=None, prix=None,
                 fenetre=None, prix_testnet=None, photo=None, coter=None, differer=None):
        if transport is None or decideur is None or emetteur is None:
            raise ExecutionRefusal(
                "répondeur sans transport, décideur ou émetteur — il n'ouvre "
                "aucune connexion et n'écrit pas lui-même")
        self._transport = transport
        #: LA PHOTO D'UNE CARTE (Momentum, Vincent 2026-10-04) : `photo(proposition)`
        #: rend le PNG du graphique 4h du plan, ou None — la carte part alors en texte.
        self._photo = photo
        #: A CARD WHOSE PICTURE IS NOT DRAWN YET (Vincent, 2026-10-15) : `differer(suite)` la remet à un
        #: dessin hors du chemin des appuis, puis `suite(raison)` l'envoie sous le verrou — ou rend False,
        #: et la carte part tout de suite. `_en_ouverture` : les cartes qui attendent leur dessin.
        self._differer = differer
        self._en_ouverture = set()
        self._decideur = decideur
        self._emetteur = emetteur
        self._jeton = jeton
        self._chat = chat
        self._admis = admis
        self._intentions = intentions_path
        self._now = now
        #: LE SEUL ÉTAT EN MÉMOIRE : les premiers appuis `(nonce, identité)`.
        self._premiers = set()
        #: … et, pour une fiche PAPER, l'instant du premier appui : le
        #: contrat MVP 1 demande de confirmer dans les 60 s. Passé ce délai,
        #: le premier appui est oublié — et la clé passe dans `_perimes`,
        #: pour que l'appui tardif lise la fenêtre fermée, et non un
        #: « Press Approve first. » qui ne dit pas ce qui s'est passé.
        self._premiers_papier = {}
        self._perimes = set()
        #: L'écrivain des motifs de refus paper, ou `None` : sans lui, un
        #: appui de motif reçoit une réponse et n'écrit rien.
        self._motifs = motifs
        #: L'écrivain des cartes ouvertes à la demande (`cards.py`), ou
        #: `None` : sans lui, un bouton de liste reçoit une réponse et
        #: n'ouvre rien.
        self._cartes = cartes
        #: LE DERNIER PRIX D'UN INSTRUMENT, lu dans un fichier local au moment
        #: d'ouvrir une carte (`coin → (mark, at_ms)` ou None), ou None.
        self._prix = prix
        #: A MOMENTUM TESTNET ORDER is decided on the Testnet price, read at
        #: the press (Vincent, 2026-10-02) — never the Mainnet follow's.
        self._prix_testnet = prix_testnet
        #: LA FICHE D'UN PLAN MOMENTUM (règles v3 : son entrée, sa Target, son
        #: état), lue au moment de l'appui (`proposition → dict` ou None).
        self._fenetre = fenetre
        #: SHOWN = SENT (2026-10-12): a Testnet order's figures, quoted at Approve and checked at Confirm
        #: (`Service.coter`), or None — then no Testnet order is confirmed here
        self._coter = coter

    def _lire(self) -> tuple:
        return (registry.read(self._intentions),
                registry.read(self._decideur.path))

    def _cartes_lues(self) -> dict:
        return ({} if self._cartes is None
                else cartes_ouvertes(registry.read(self._cartes.path)))

    def _prix_de(self, proposition):
        source = self._prix_testnet if est_testnet(proposition) else self._prix
        if source is None or not carte_a_la_demande(proposition):
            return None
        try:
            return source(proposition.get("coin"))
        except Exception:                               # noqa: BLE001
            return None                                 # a price never blocks a card

    def _fenetre_de(self, proposition):
        if self._fenetre is None or not carte_a_la_demande(proposition):
            return None
        try:
            return self._fenetre(proposition)
        except Exception as exc:                        # noqa: BLE001
            if getattr(exc, "unnamed_account", False):
                raise                                   # no account named: a bug, never « no window » (A2, L2)
            return None

    def _ecran_initial(self, proposition) -> str:
        return texte_initial(proposition, prix=self._prix_de(proposition),
                             fenetre=self._fenetre_de(proposition))

    @staticmethod
    def _message(proposition, cartes):
        """Le message où vivent les écrans d'une proposition : sa carte
        ouverte à la demande, sinon le message qu'elle nomme."""
        #: A WAIT'S PROPOSAL NAMES NO MESSAGE (M3, lot P4): its card is the only message it lives in
        return cartes.get(proposition["intention_id"], proposition.get("message_id"))

    def _afficher(self, message_id, texte, *, html=False) -> None:
        """L'écran final : texte, puis clavier retiré."""
        self._transport.edit_message_text(self._jeton, self._chat,
                                          message_id, texte, html=html)
        self._transport.edit_message_reply_markup(
            self._jeton, self._chat, message_id, reply_markup=None)

    def repondre(self, appui) -> dict:
        """Le verdict de l'appui, et l'effet qu'il autorise — rien d'autre."""
        appui_id = appui.get("id") if isinstance(appui, dict) else None
        if not isinstance(appui_id, str) or not appui_id:
            raise ExecutionRefusal(
                "appui sans identifiant — on ne sait pas à qui répondre")
        if est_un_motif(appui):
            return self._motif(appui, appui_id)
        if est_une_ouverture(appui):
            return self._ouvrir(appui, appui_id)
        self._oublier_les_premiers_appuis_papier_perimes()
        intentions, decisions = self._lire()
        cartes = self._cartes_lues()
        verdict = juger_appui(appui, admis=self._admis, intentions=intentions,
                              decisions=decisions, maintenant=self._now(),
                              premiers_appuis=frozenset(self._premiers),
                              cartes=cartes)

        #: REFUS : une réponse explicative, aucune ligne, aucune édition —
        #: sauf la fenêtre de confirmation paper fermée, qui REMET la fiche
        #: et son bouton : sans cela, l'appui suivant n'a plus rien à viser.
        if verdict["verdict"] == REFUSE:
            tardif = self._fenetre_fermee(appui, verdict)
            self._transport.answer_callback_query(
                self._jeton, appui_id,
                papier.WINDOW_CLOSED if tardif else verdict["reponse"])
            if tardif:
                self._rearmer(verdict["proposition"],
                              message_id=self._message(verdict["proposition"], cartes))
            return verdict

        proposition, nonce = verdict["proposition"], verdict["nonce"]
        message_id = self._message(proposition, cartes)
        auteur = appui["from"]["id"]
        papiere = ux_papier(proposition)

        #: RÈGLES v3 : « Approve » et « Confirm » sont refusés, À L'APPUI, quand
        #: l'entrée immédiate est close au pivot, que le prix courant manque, ou
        #: qu'il dépasse le prix maximal (Vincent, 2026-10-01). Aucune ligne ;
        #: la carte est remise avec son état et ses boutons.
        if verdict["verdict"] in (CONFIRMATION_DEMANDEE, DECISION_APPROUVEE):
            refus = refus_d_entree(proposition, prix=self._prix_de(proposition),
                                   fenetre=self._fenetre_de(proposition))
            if refus:
                self._premiers.discard((nonce, auteur))
                self._premiers_papier.pop((nonce, auteur), None)
                self._transport.answer_callback_query(self._jeton, appui_id, refus[:200])
                self._rearmer(proposition, message_id=message_id)
                return {**verdict, "verdict": REFUSE, "condition": "entree",
                        "reponse": refus}

        #: SHOWN = SENT (Vincent, 2026-10-12): a Testnet order's figures are quoted when Approve shows
        #: them; Confirm records them confirmed only while they can be sent as they are — else the new
        #: figures are shown and Confirm is asked again, nothing decided
        cotation = None
        if est_testnet(proposition) and verdict["verdict"] in (CONFIRMATION_DEMANDEE, DECISION_APPROUVEE):
            c = (self._coter(proposition, "show" if verdict["verdict"] == CONFIRMATION_DEMANDEE else "confirm")
                 if self._coter is not None else {"ok": False, "quote": None, "why": "no figures can be read here"})
            if c["quote"] is None:
                self._premiers.discard((nonce, auteur))
                self._transport.answer_callback_query(self._jeton, appui_id, c["why"][:200])
                self._rearmer(proposition, message_id=message_id)
                return {**verdict, "verdict": REFUSE, "condition": "cotation", "reponse": c["why"]}
            cotation = c["quote"]
            fenetre = self._fenetre_de(proposition)
            if fenetre is None:
                #: THE SCREEN WOULD LACK THE FIGURES CONFIRM SENDS (review 2026-10-12): no screen, no Confirm
                why = "the plan could not be read now — try again"
                self._premiers.discard((nonce, auteur))
                self._transport.answer_callback_query(self._jeton, appui_id, why)   # the card left as it is
                return {**verdict, "verdict": REFUSE, "condition": "cotation", "reponse": why}
            if not c["ok"]:
                dit = "New figures — confirm again."
                #: A NEW 60 s TO CONFIRM THE NEW FIGURES (review 2026-10-12)
                limite = parse_utc(self._now()) + CONFIRM_S if papiere else None
                if papiere:
                    self._premiers_papier[(nonce, auteur)] = self._now()
                #: THE ONE SENTENCE, ONLY WHEN THE FIGURES CHANGED (Vincent, 2026-10-12)
                nouvel = texte_confirmation(proposition, confirmer_avant=limite, prix=self._prix_de(proposition),
                                            fenetre=fenetre, cotation=cotation) + f"\n\n⚠️ {papier.esc(dit)}"
                self._transport.answer_callback_query(self._jeton, appui_id, dit)
                self._transport.edit_message_text(self._jeton, self._chat, message_id, nouvel, html=papiere)
                self._transport.edit_message_reply_markup(self._jeton, self._chat, message_id,
                                                          reply_markup=_clavier_confirmation(nonce, proposition))
                return {**verdict, "verdict": REFUSE, "condition": "cotation", "reponse": dit}

        #: PREMIER APPUI : aucune ligne. L'écran vient de la proposition
        #: RELUE, jamais du message affiché.
        if verdict["verdict"] == CONFIRMATION_DEMANDEE:
            limite = parse_utc(self._now()) + CONFIRM_S if papiere else None
            ecran = texte_confirmation(proposition, confirmer_avant=limite,
                                       prix=self._prix_de(proposition),
                                       fenetre=self._fenetre_de(proposition), cotation=cotation)
            self._premiers.add((nonce, auteur))
            if papiere:
                self._premiers_papier[(nonce, auteur)] = self._now()
            self._transport.answer_callback_query(
                self._jeton, appui_id,
                papier.received_approve(limite) if papiere
                else verdict["reponse"])
            self._transport.edit_message_text(self._jeton, self._chat,
                                              message_id, ecran, html=papiere)
            self._transport.edit_message_reply_markup(
                self._jeton, self._chat, message_id,
                reply_markup=_clavier_confirmation(nonce, proposition))
            return verdict

        #: DÉCISION. Sur une fiche paper, l'appui reçoit IMMÉDIATEMENT un
        #: état honnête — « reçu, en cours » — avant l'écriture (Vincent,
        #: 2026-09-23) : il n'annonce aucune décision, et un échec d'écriture
        #: le dit sur le message lui-même, boutons gardés. Le canary garde
        #: l'ordre de §2quinquies.8 et son alerte bloquante.
        alerte = (texte_alerte(proposition)
                  if verdict["verdict"] == DECISION_APPROUVEE and not papiere
                  else None)
        if papiere:
            self._transport.answer_callback_query(self._jeton, appui_id,
                                                  papier.RECEIVED)
        try:
            resultat = self._decideur.enregistrer(verdict)
        except Exception:
            if papiere:
                self._rearmer(proposition, papier.NOT_WRITTEN, message_id=message_id)
            raise
        self._premiers.discard((nonce, auteur))
        self._premiers_papier.pop((nonce, auteur), None)
        ecran = texte_final(proposition, resultat["decision"],
                            resultat["publication"], instant=self._now())
        retard = None
        try:
            if not papiere:
                self._transport.answer_callback_query(
                    self._jeton, appui_id, alerte or verdict["reponse"],
                    alert=alerte is not None)
            self._afficher(message_id, ecran, html=papiere)
        except TelegramError as exc:
            #: LA DÉCISION EST DURABLE ET PUBLIÉE : seul l'affichage manque.
            #: Seule une PANNE DU SERVICE porte ce nom — une erreur de
            #: programmation remonte, car aucune reprise ne la corrigerait
            #: (constat du gate QA, #495).
            retard = f"affichage en retard ({exc}) — la reprise le rattrape"
        return {**verdict, **resultat, "affichage": retard}

    def _oublier_les_premiers_appuis_papier_perimes(self) -> None:
        maintenant = parse_utc(self._now())
        for cle, instant in list(self._premiers_papier.items()):
            if maintenant - parse_utc(instant) > CONFIRM_S:
                self._premiers.discard(cle)
                del self._premiers_papier[cle]
                self._perimes.add(cle)

    def _fenetre_fermee(self, appui, verdict) -> bool:
        """Cet appui est-il la confirmation d'une fenêtre paper fermée ?

        La clé n'est retirée qu'ici : une deuxième confirmation tardive doit
        lire la même phrase que la première.
        """
        proposition = verdict.get("proposition")
        if (verdict.get("condition") != "confirmation"
                or not isinstance(proposition, dict)
                or not ux_papier(proposition)):
            return False
        return (verdict.get("nonce"),
                appui.get("from", {}).get("id")) in self._perimes

    def _rearmer(self, proposition, note="", *, message_id=None) -> None:
        """La fiche et son bouton « Approve », remis sur le même message.

        Un écran qui refuse sans rendre son bouton laisse l'approbateur
        devant une fiche morte : la fenêtre fermée et l'écriture manquée
        rendent toutes deux le geste possible, en le disant.
        """
        message_id = proposition["message_id"] if message_id is None else message_id
        self._transport.edit_message_text(
            self._jeton, self._chat, message_id,
            self._ecran_initial(proposition) + (f"\n\n{note}" if note else ""),
            html=ux_papier(proposition))
        self._emetteur.armer({**proposition, "message_id": message_id})

    def _ouvrir(self, appui, appui_id, *, apres_dessin=None) -> dict:
        """Un bouton de liste : la carte de ce plan, une seule fois.

        Jugée comme un premier « Approve » sur la liste, la carte part SANS
        clavier, s'enregistre, puis reçoit ses boutons : aucun bouton
        n'existe avant que la carte soit la sienne. Une carte déjà ouverte
        reste la seule — le second appui n'envoie rien.

        L'APPUI EST RÉPONDU D'ABORD (Vincent, 2026-10-07 : « plusieurs
        secondes avant qu'il se passe quelque chose ») : le prix Testnet
        seul coûtait 0,3 à 0,8 s, la photo s'y ajoutait, et la réponse
        venait en dernier.

        SANS SA PHOTO ENCORE (Vincent, 2026-10-15 : attendre un graphique ne
        retient jamais les autres appuis) : le dessin est remis à
        `differer`, hors du chemin des appuis ; sa suite rappelle cette
        méthode SOUS le verrou avec `apres_dessin=(intention, raison)` —
        rejugée sur les registres de maintenant (une décision prise
        entre-temps n'ouvre plus rien), puis la carte part, avec sa photo ou
        en texte, la raison dite.
        """
        #: WHERE THE TIME GOES (Vincent, 2026-10-27: « à nouveau plusieurs secondes » before the card): each step of
        #: an opening said in ms in one log line — the total alone (« carte ouverte en 1197 ms ») names no culprit
        marks = [("start", time.monotonic())]
        intentions, decisions = self._lire()
        verdict = juger_ouverture(appui, admis=self._admis, intentions=intentions,
                                  decisions=decisions, cartes=self._cartes_lues(),
                                  maintenant=self._now())
        if apres_dessin is not None:
            ident, raison = apres_dessin
            self._en_ouverture.discard(ident)
            if verdict["verdict"] in (REFUSE, DEJA_OUVERTE) or self._cartes is None:
                log.warning("card %s not sent after its drawing: %s", ident,
                            verdict.get("reponse") or verdict["verdict"])
                return verdict
            proposition = verdict["proposition"]
            reponse = f"Opening card {label(signal_number(ident))}…"
            image = self._photo(proposition) if self._photo else None
            if image is None:
                log.error("card %s (%s) leaves without its chart: %s", ident,
                          str(proposition.get("objective", ""))[:160],
                          raison or "the pictures' run drew none for it")
        else:
            if verdict["verdict"] == REFUSE or self._cartes is None:
                reponse = verdict["reponse"] if verdict["verdict"] == REFUSE else "Not opened."
                self._transport.answer_callback_query(self._jeton, appui_id, reponse)
                return {**verdict, "reponse": reponse}
            proposition = verdict["proposition"]
            numero = label(signal_number(proposition["intention_id"]))
            if verdict["verdict"] == DEJA_OUVERTE:
                reponse = f"Card {numero} is already open below."
                self._transport.answer_callback_query(self._jeton, appui_id, reponse)
                return {**verdict, "reponse": reponse}
            ident = proposition["intention_id"]
            if ident in self._en_ouverture:
                #: SON DESSIN EST EN COURS : la carte suivra, une seule
                reponse = f"Card {numero} is opening…"
                self._transport.answer_callback_query(self._jeton, appui_id, reponse)
                return {**verdict, "reponse": reponse}
            reponse = f"Opening card {numero}…"
            self._transport.answer_callback_query(self._jeton, appui_id, reponse)
            marks.append(("answered", time.monotonic()))
            image = self._photo(proposition) if self._photo else None
            if image is None and self._differer is not None:
                self._en_ouverture.add(ident)
                try:
                    differee = self._differer(
                        lambda raison: self._ouvrir(appui, None, apres_dessin=(ident, raison)))
                except Exception:
                    self._en_ouverture.discard(ident)
                    raise
                if differee:
                    return {**verdict, "reponse": reponse, "differee": True}
                self._en_ouverture.discard(ident)
        marks.append(("photo", time.monotonic()))
        texte = self._ecran_initial(proposition)
        marks.append(("sheet", time.monotonic()))
        rendu = None
        if image is not None:
            try:
                rendu = self._transport.send_photo(self._jeton, self._chat, image, texte,
                                                   reply_markup=None, html=True)
            except Exception:                           # noqa: BLE001
                #: UNE PHOTO QUI NE PART PAS laisse la carte en texte, jamais sans carte.
                rendu = None
        if rendu is None:
            rendu = self._transport.send_message(self._jeton, self._chat, texte,
                                                 reply_markup=None, html=True)
        message_id = _identifiant(rendu)
        marks.append(("sent", time.monotonic()))
        try:
            self._cartes.enregistrer(proposition["intention_id"], verdict["nonce"],
                                     message_id, instant=self._now())
        except Exception:                               # noqa: BLE001
            #: UN MESSAGE SANS LIGNE NE VAUT RIEN : il est marqué, sans bouton.
            try:
                self._transport.edit_message_text(self._jeton, self._chat,
                                                  message_id, VOID)
            except Exception:                           # noqa: BLE001
                pass
            raise
        marks.append(("registered", time.monotonic()))
        self._emetteur.armer({**proposition, "message_id": message_id})
        marks.append(("buttons", time.monotonic()))
        log.info("card %s opened%s: %s", proposition["intention_id"], " (photo)" if image is not None else "",
                 " · ".join(f"{name} {(t - marks[i][1]) * 1000:.0f} ms" for i, (name, t) in enumerate(marks[1:])))
        return {**verdict, "reponse": reponse, "message_id": message_id}

    def _motif(self, appui, appui_id) -> dict:
        """Le motif optionnel d'un refus paper : jugé, écrit par le seul
        écrivain des motifs, puis affiché sur le message qui le demandait."""
        motifs = (registry.read(self._motifs.path) if self._motifs is not None
                  else {"verdict": "indisponible"})
        intentions, decisions = self._lire()
        verdict = juger_motif(appui, admis=self._admis, intentions=intentions,
                              decisions=decisions, motifs=motifs)
        if not verdict["accepte"] or self._motifs is None:
            reponse = verdict["reponse"] if verdict["accepte"] is False else "Not recorded."
            self._transport.answer_callback_query(self._jeton, appui_id, reponse)
            return {"verdict": "motif refusé", "reponse": reponse,
                    "condition": None, "affichage": None}
        self._motifs.enregistrer(verdict)
        proposition = verdict["proposition"]
        texte = papier.rejected_with_reason(
            label(signal_number(proposition["intention_id"])), verdict["motif"],
            test=str(proposition.get("reason", "")).startswith(papier.TEST_PREFIX))
        retard = None
        try:
            self._transport.answer_callback_query(self._jeton, appui_id,
                                                  verdict["reponse"])
            self._afficher(appui["message"]["message_id"], texte, html=True)
        except TelegramError as panne:
            retard = f"affichage du motif en retard ({panne})"
        return {"verdict": "motif enregistré", "reponse": verdict["reponse"],
                "condition": None, "affichage": retard}

    def reprendre(self) -> dict:
        """Après un redémarrage : publier ce qui manque, puis rattraper les
        écrans. Aucun appui n'est rejoué.

        Une proposition vivante retrouve son écran INITIAL et son clavier :
        les premiers appuis en mémoire sont perdus, et un message resté sur
        l'écran de confirmation n'offrirait plus aucun bouton utilisable.

        CHAQUE ÉCHEC EST NOMMÉ dans `échecs`, avec l'intention et la raison.
        Sans cela, une reprise qui ne rattrape rien parce que le service est
        tombé rendait exactement ce que rend une reprise sans rien à faire —
        un agrégateur muet, constaté par le gate QA (#495).
        """
        compte = self._decideur.reprendre()
        intentions, decisions = self._lire()
        for nom, etat in (("intentions", intentions), ("decisions", decisions)):
            if etat.get("verdict") != registry.INTACT:
                raise ExecutionRefusal(
                    f"registre des {nom} {etat.get('verdict')} — rien n'est "
                    f"rattrapé sur une chaîne qu'on ne sait pas suivre")
        propositions = {l.get("intention_id"): l for l in intentions["lines"]
                        if l.get("event") == PROPOSEE}
        cartes = self._cartes_lues()
        affichees, rearmees, echecs, decidees = [], [], [], set()
        for ligne in decisions["lines"]:
            if ligne.get("event") not in DECIDEES:
                continue
            decidees.add(ligne.get("intention_id"))
            publication = publication_concordante(decisions["lines"], ligne)
            proposition = propositions.get(ligne.get("intention_id"))
            if publication is None or proposition is None:
                continue
            if carte_a_la_demande(proposition) and ligne["intention_id"] not in cartes:
                #: LA LISTE N'EST PAS UN ÉCRAN DE DÉCISION : son auteur la tient.
                continue
            try:
                self._afficher(self._message(proposition, cartes),
                               texte_final(proposition, ligne, publication),
                               html=ux_papier(proposition))
                affichees.append(ligne["intention_id"])
            except RATTRAPABLES as exc:
                echecs.append({"intention_id": ligne["intention_id"],
                               "raison": f"écran final non rattrapé ({exc})"})
        for ident, proposition in propositions.items():
            if ident in decidees or fin_locale(intentions, ident)["fin"] != VIVANTE:
                continue
            if carte_a_la_demande(proposition) and ident not in cartes:
                continue
            try:
                message_id = self._message(proposition, cartes)
                self._transport.edit_message_text(
                    self._jeton, self._chat, message_id,
                    self._ecran_initial(proposition), html=ux_papier(proposition))
                self._emetteur.armer({**proposition, "message_id": message_id})
                rearmees.append(ident)
            except RATTRAPABLES as exc:
                echecs.append({"intention_id": ident,
                               "raison": f"écran initial non rendu ({exc})"})
        return {**compte, "affichées": affichees, "réarmées": rearmees,
                "échecs": echecs}
