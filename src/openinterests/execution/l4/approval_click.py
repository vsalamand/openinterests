"""JUGER UN APPUI TELEGRAM — les six conditions, dans l'ordre, sans rien écrire.

`MACHINE-V2.md` §2quinquies.8 (frontière de confiance : le récepteur
Telegram), point 3 ; brief `docs/tranches/2026-09-15-juger-un-appui.md`.

CE QUE CE MODULE FAIT
----------------------
Il dit si un appui peut devenir une décision, à partir d'états DÉJÀ LUS par
`registry.read`, d'une identité admise FOURNIE et d'un instant FOURNI. Il
n'ouvre aucun fichier, ne lit aucune horloge, n'écrit aucune ligne, ne
parle pas à Telegram. Un appui refusé rend la première condition fautive et
la réponse à montrer : « Tout échec → réponse explicative, aucune ligne. »

LE PREMIER APPUI « APPROUVER » N'EST PAS UNE DÉCISION
------------------------------------------------------
Il demande la confirmation (condition *(vi)*). L'appelant le garde EN
MÉMOIRE seulement : aucune écriture hors `approuvée`, `refusée`, `publiée`.
Perdu au redémarrage, il faut appuyer de nouveau — sens sûr.

CE QU'IL N'IMPORTE PAS
-----------------------
Précision « primitives durables seules » (révision R8) : aucun module
d'ordre, de transport, de runner, de SDK, de sûreté ni de câblage. Il lit
les registres L4 et rien d'autre.
"""
from __future__ import annotations

from . import registry
from .decision import dans_la_fenetre
from .lifecycle import VIVANTE, fin_locale

#: LES TROIS GESTES, préfixes de `callback_data` — définis ICI, une fois.
APPROUVER, CONFIRMER, REFUSER = "a", "c", "r"
GESTES = (APPROUVER, CONFIRMER, REFUSER)

#: LES RÉPONSES COURTES SONT EN ANGLAIS, ET DÉFINIES ICI SEULEMENT
#: (arbitrage Vincent, 2026-09-16 : interface entièrement en anglais). Les
#: traduire ailleurs en ferait deux textes pour un même refus. Aucune ne dit
#: qu'un ordre a été envoyé : le cycle de vie de l'ordre n'existe pas encore.
#: LES VERDICTS.
CONFIRMATION_DEMANDEE, DECISION_APPROUVEE, DECISION_REFUSEE, REFUSE = (
    "confirmation_demandee", "approuvée", "refusée", "refusé")

#: LES CONDITIONS, dans l'ordre de §2quinquies.8 point 3.
CONDITIONS = ("identite", "chat", "intention", "message", "fenetre",
              "confirmation")


def callback_data(geste: str, nonce: str) -> str:
    return f"{geste}:{nonce}"


def _entier(valeur) -> bool:
    return isinstance(valeur, int) and not isinstance(valeur, bool)


def _refus(condition: str, reponse: str) -> dict:
    return {"verdict": REFUSE, "condition": condition, "reponse": reponse,
            "intention_id": None, "nonce": None, "proposition": None}


def juger_appui(appui, *, admis, intentions, decisions, maintenant,
                premiers_appuis, cartes=None) -> dict:
    """Le verdict d'un appui ; jamais d'écriture.

    `admis` = `{"from_id", "chat_id"}`, FOURNI, jamais inventé ;
    `premiers_appuis` = ensemble en mémoire de `(nonce, from_id)` ;
    `cartes` = `{intention_id: message_id}` des cartes ouvertes à la
    demande (`cards.py`), lu par l'appelant.
    """
    appui = appui if isinstance(appui, dict) else {}
    message = appui.get("message") if isinstance(appui.get("message"), dict) else {}
    chat = message.get("chat") if isinstance(message.get("chat"), dict) else {}
    auteur = appui.get("from") if isinstance(appui.get("from"), dict) else {}

    #: (i) · L'UNIQUE IDENTITÉ ADMISE.
    if not (_entier(admis.get("from_id")) and _entier(auteur.get("id"))
            and auteur["id"] == admis["from_id"]):
        return _refus("identite", "Not authorized.")
    #: (ii) · LE CHAT PRIVÉ ATTENDU.
    if not (_entier(admis.get("chat_id")) and _entier(chat.get("id"))
            and chat["id"] == admis["chat_id"]):
        return _refus("chat", "Not authorized in this chat.")

    #: (iii) · UNE INTENTION VIVANTE, PROPOSÉE, NON DÉCIDÉE, SOUS CE NONCE.
    for nom, etat in (("intentions", intentions), ("decisions", decisions)):
        if not isinstance(etat, dict) or etat.get("verdict") != registry.INTACT:
            return _refus("intention", f"Nothing decided: {nom} registry unreadable.")
    geste, _, nonce = str(appui.get("data", "")).partition(":")
    if geste not in GESTES or not nonce:
        return _refus("intention", "This intention is no longer open.")
    propositions = [l for l in intentions["lines"]
                    if l.get("event") == "proposée" and l.get("nonce") == nonce]
    if len(propositions) != 1:
        return _refus("intention", "This intention is no longer open.")
    proposition = propositions[0]
    ident = proposition.get("intention_id")
    #: UN APPUI RÉPÉTÉ NOMME L'ÉTAT DURABLE (Vincent, 2026-09-23) : « plus
    #: ouverte » laissait croire à une perte, là où la décision est écrite.
    deja = [l.get("event") for l in decisions["lines"]
            if l.get("intention_id") == ident
            and l.get("event") in ("approuvée", "refusée")]
    if deja:
        return _refus("intention", "Already approved." if deja[-1] == "approuvée"
                      else "Already rejected.")
    if fin_locale(intentions, ident)["fin"] != VIVANTE:
        return _refus("intention", "This intention is no longer open.")

    #: (iv) · LE MESSAGE ENREGISTRÉ À LA PROPOSITION — ou, pour une carte
    #: ouverte à la demande, LA CARTE ENREGISTRÉE, et elle seule : la liste
    #: qui la porte ne décide rien (Vincent, 2026-09-30).
    attendu = (cartes or {}).get(ident, proposition.get("message_id"))
    if not (_entier(attendu) and message.get("message_id") == attendu):
        return _refus("message", "This message no longer matches the intention.")
    #: (v) · LA FENÊTRE DE LA PROPOSITION, bornes incluses.
    if not dans_la_fenetre(proposition, maintenant):
        return _refus("fenetre", "Intention expired.")

    accorde = {"condition": None, "intention_id": ident, "nonce": nonce,
               "proposition": proposition}
    if geste == REFUSER:
        return {**accorde, "verdict": DECISION_REFUSEE, "reponse": "Rejection recorded."}
    if geste == APPROUVER:
        return {**accorde, "verdict": CONFIRMATION_DEMANDEE,
                "reponse": "Confirm to approve."}
    #: (vi) · LA CONFIRMATION SUR LE MÊME NONCE, PAR LE MÊME APPUYEUR.
    #: LE REFUS PORTE SA PROPOSITION : l'appelant, qui sait si la fenêtre de
    #: confirmation vient de se fermer, remet alors la fiche et son bouton.
    if (nonce, auteur["id"]) not in premiers_appuis:
        return {**accorde, "verdict": REFUSE, "condition": "confirmation",
                "reponse": "Press Approve first."}
    return {**accorde, "verdict": DECISION_APPROUVEE, "reponse": "Approval recorded."}
