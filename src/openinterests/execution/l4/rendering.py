"""RENDRE EXACTEMENT UNE FICHE SCELLÉE — du texte, et rien d'autre.

`MACHINE-V2.md` §2quinquies.8 points 3 et 4 ; brief
`docs/tranches/2026-09-16-rendre-une-fiche-scellee.md`.

DES FONCTIONS PURES
--------------------
Des valeurs DÉJÀ LUES vers du texte. Aucune n'ouvre de fichier, ne lit
d'horloge, ne parle au réseau, n'écrit une ligne — et aucune ne produit de
clavier ni n'envoie quoi que ce soit : proposer le message dans un ordre
sûr et répondre aux clics sont les deux livraisons suivantes.

L'AFFICHAGE SE PREND DANS LA LISTE BLANCHE, POSITIVEMENT
---------------------------------------------------------
Les champs montrés sont ceux de `FIELDS` — la liste close de
§2quinquies.2 — plus le `strategy_id` que le registre ajoute à la ligne
`proposée`. Prendre DANS la liste plutôt que retirer ce qui n'en est pas
a deux effets : aucun champ inconnu ne peut apparaître à l'écran, et ce
module n'a besoin d'importer ni le registre ni un de ses écrivains.

Rien d'autre n'est montré : pas d'unité monétaire ajoutée, pas de paire,
pas de dénomination de contrat, pas d'horodatage de décision, pas
d'approbateur avant le clic. Aucune de ces données n'a de source durable
aujourd'hui. Et aucune valeur de secours : `fiche.get(champ, "")`
afficherait un vide qui a l'air d'une donnée.

EXACTEMENT, OU PAS DU TOUT
---------------------------
Les nombres sont rendus en décimal FIXE. Un arrondi, une notation
scientifique ou une adresse tronquée changent ce qu'un humain croit
approuver sans changer une ligne de registre — c'est la classe de défaut
que ce module existe pour rendre impossible. Une valeur non finie, une
expiration qui n'est pas un instant UTC, une empreinte qui ne se recalcule
pas, un état plus long qu'un message : refus AVANT le moindre effet.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from openinterests.notify.telegram import _MAX as LIMITE_MESSAGE
from openinterests.notify import momentum_texts as momentum
from openinterests.execution import testnet
from openinterests.simulation import telegram_text as papier
from openinterests.simulation.model import parse_utc
from ..execution import ExecutionRefusal
from .intention import FIELDS, PREPARED, canonical_hash

#: La seule forme d'instant admise : UTC, au format de la fiche.
FORMAT_UTC = "%Y-%m-%dT%H:%M:%SZ"

#: Le champ que le registre ajoute et que l'écran montre — le seul.
STRATEGIE = "strategy_id"

#: Les deux événements de décision, tels que le registre les écrit.
APPROUVEE, REFUSEE = "approuvée", "refusée"

#: Ce que l'état final dit, et ce qu'il ne dit pas. « Publiée » n'est pas
#: « exécutée » : le cycle de vie de l'ordre n'existe pas encore, et un mot
#: d'envoi affirmerait ce que personne n'a lu.
PUBLIEE = "DECISION PUBLISHED"
NON_ETABLIE = "DECISION NOT ESTABLISHED AS DURABLE"

#: L'état non actionnable d'une intention hors fenêtre. Court, en anglais,
#: et SANS écriture : constater une expiration n'est pas la prononcer.
EXPIREE = "Intention expired."

#: LA BORNE D'UNE RÉPONSE D'APPUI, telle que l'API Bot de Telegram la
#: documente : champ `text` de `answerCallbackQuery`, de 0 à 200 caractères.
#: Un fait d'API, pas une valeur choisie — tenu ICI, là où le texte se
#: compose, comme la borne d'un message.
LIMITE_ALERTE = 200

#: LE RÉSEAU D'UNE FICHE PAPER. Elle se vérifie EXACTEMENT comme les autres
#: (liste blanche, empreinte, instants), puis se montre dans la carte du
#: contrat UX du MVP 1 (`paper/telegram_text.py`) : aucun ordre derrière
#: elle, et aucun consommateur d'ordre réel ne l'accepte (`approved_order`).
PAPIER = "paper"
#: LA DÉMONSTRATION D'UN SPÉCIALISTE (contrat MVP 2 §8) se montre et se
#: décide exactement comme une fiche paper — même carte, même fenêtre de
#: confirmation — sous son propre réseau, que tout consommateur d'ordre
#: réel refuse nommément (`approved_order`).
DEMO = "demo"
PAPIERS = (PAPIER, DEMO)
#: A Momentum Breakout Testnet order (Vincent, 2026-10-02).
TESTNET = "testnet"


def _circuit() -> str:
    """THE CIRCUIT'S NETWORK (Mainnet readiness plan, M1): an order is one on the network the units declare."""
    from openinterests.execution import network
    return network.current()


def est_papier(proposee) -> bool:
    """Une fiche sans ordre derrière elle : paper, ou démonstration."""
    return isinstance(proposee, dict) and proposee.get("network") in PAPIERS


_papier = est_papier


def carte_momentum(proposee) -> bool:
    """A Momentum Breakout card: a paper plan, or a Testnet order (Vincent,
    2026-10-02: the MVP executes on Testnet)."""
    return isinstance(proposee, dict) and momentum.is_momentum(proposee) \
        and proposee.get("network") in (*PAPIERS, TESTNET)


def carte_recommandation(proposee) -> bool:
    """A recommendation of an active strategy, on Momentum's validated path (Vincent, 2026-10-10:
    « tous les parcours de Momentum sont standardisés pour toutes les stratégies »)."""
    from openinterests.notify import recommendations as rt
    return rt.is_recommendation(proposee) and isinstance(proposee, dict) \
        and proposee.get("network") in (*PAPIERS, TESTNET, "mainnet")


def est_testnet(proposee) -> bool:
    """AN ORDER ON THE CIRCUIT'S NETWORK: a Momentum plan's (Testnet only), or a recommendation's (execution mandate
    lot 3; Mainnet readiness plan, M1 — the network the units declare, Testnet or Mainnet)."""
    if not isinstance(proposee, dict) or proposee.get("network") in PAPIERS:
        return False
    return (carte_momentum(proposee) or carte_recommandation(proposee)) and proposee.get("network") == _circuit()


def recommandation_seule(proposee) -> bool:
    """A Momentum rules-v3 card through which no order can be sent (a paper
    fiche, while Testnet orders are off): shown, never decided — no button."""
    return (carte_momentum(proposee) and not est_testnet(proposee)
            and " · pivot " in str(proposee.get("objective", ""))) \
        or (carte_recommandation(proposee) and proposee.get("network") in PAPIERS)


def ux_papier(proposee) -> bool:
    """The paper flow's screens — HTML, the 60-second confirmation, no
    blocking alert — for a paper fiche and for a Momentum card, Testnet
    order included; the canary keeps its own."""
    return est_papier(proposee) or carte_momentum(proposee) or carte_recommandation(proposee)


def carte_a_la_demande(proposee) -> bool:
    """A proposal whose card is opened from a list, never pushed: its
    proposal message is the list, and its screens live on the card
    (`cards.py`). Momentum Breakout (Vincent, 2026-09-30), and every strategy's recommendation
    (Vincent, 2026-10-10)."""
    return carte_momentum(proposee) or carte_recommandation(proposee)


def _valeur(champ: str, brute) -> str:
    """La valeur du champ, NUE : ni unité, ni arrondi, ni troncature.

    Une chaîne est déjà du texte exact et se montre telle quelle. Un
    booléen, une liste, un objet : refus — les rendre demanderait un
    vocabulaire que la fiche ne porte pas.

    UN NOMBRE S'ÉCRIT EN ENTIER, jamais en notation scientifique :
    `format(..., "f")` sur un `Decimal` ne produit pas d'exposant, si bien
    qu'une taille de 1e-07 s'écrit `0.0000001`. L'approbateur lit la valeur
    qu'il approuve, pas sa forme abrégée.
    """
    if isinstance(brute, bool) or not isinstance(brute, (int, float,
                                                         Decimal, str)):
        raise ExecutionRefusal(
            f"{champ} n'est pas une valeur affichable "
            f"({type(brute).__name__}) — rien n'est affiché")
    if isinstance(brute, str):
        return brute
    nombre = Decimal(str(brute))
    if not nombre.is_finite():
        raise ExecutionRefusal(
            f"{champ} n'est pas fini ({brute!r}) — une valeur qu'on ne sait "
            f"pas écrire exactement ne s'affiche pas")
    return format(nombre, "f")


def _instant(champ: str, brute) -> str:
    """Un instant UTC vérifié, rendu tel que la fiche le porte.

    Le format est vérifié dans les DEUX SENS : `strptime` seul accepterait
    `2026-9-12T8:10:00Z`, dont la lecture humaine dépend de conventions
    locales. Une échéance qu'on ne sait pas lire n'est pas une échéance.
    """
    lu = None
    if isinstance(brute, str):
        try:
            lu = datetime.strptime(brute, FORMAT_UTC)
        except ValueError:
            lu = None
    if lu is None or lu.strftime(FORMAT_UTC) != brute:
        raise ExecutionRefusal(
            f"{champ} n'est pas un instant UTC {FORMAT_UTC} ({brute!r}) — un "
            f"consentement sans échéance vérifiable n'en est pas un")
    return brute


def _borne(texte: str) -> str:
    """Le texte rendu, ou un refus AVANT tout effet.

    La limite vit dans le module d'envoi ; elle est lue, jamais recopiée.
    Une fiche trop longue se réduit à la source : elle ne se découpe pas en
    deux messages, dont le second pourrait manquer.
    """
    if len(texte) > LIMITE_MESSAGE:
        raise ExecutionRefusal(
            f"rendu de {len(texte)} caractères pour une limite de "
            f"{LIMITE_MESSAGE} — rien n'est affiché, la fiche se réduit")
    return texte


def _verifiee(proposee) -> dict:
    """La fiche d'une proposition, vérifiée puis rendue champ par champ.

    Tout se vérifie AVANT qu'une seule ligne ne soit composée : un texte
    partiellement formé n'est pas un brouillon, c'est une fiche qu'on ne
    sait pas montrer entièrement.
    """
    if not isinstance(proposee, dict):
        raise ExecutionRefusal(
            f"proposition illisible ({type(proposee).__name__}) — rien n'est "
            f"affiché")
    fiche = {c: v for c, v in proposee.items() if c in FIELDS or c in PREPARED}
    absents = [c for c in FIELDS if fiche.get(c) in (None, "")]
    if absents:
        raise ExecutionRefusal(
            f"proposition sans {absents} — une intention qu'on ne sait pas "
            f"montrer entièrement ne s'affiche pas")
    if canonical_hash(fiche) != fiche["hash"]:
        raise ExecutionRefusal(
            f"l'empreinte de {fiche['intention_id']} ne se recalcule pas — la "
            f"fiche a changé depuis qu'elle a été scellée")
    if proposee.get(STRATEGIE) in (None, ""):
        raise ExecutionRefusal(
            "proposition sans strategy_id — on ne sait pas de quelle "
            "stratégie cette intention vient")
    montre = {c: _valeur(c, fiche[c]) for c in FIELDS}
    montre[STRATEGIE] = _valeur(STRATEGIE, proposee[STRATEGIE])
    for champ in ("not_before", "not_after"):
        montre[champ] = _instant(champ, fiche[champ])
    return montre


def _vue(proposee) -> dict:
    """What a Momentum Breakout text needs, read from the VERIFIED proposal,
    or a refusal: a card whose fields cannot be read is not shown."""
    try:
        return momentum.view(proposee)
    except (KeyError, ValueError, ArithmeticError) as exc:
        raise ExecutionRefusal(
            f"proposition Momentum Breakout illisible ({exc}) — rien n'est "
            f"affiché") from None


def _entete(montre: dict, maintenant=None) -> str:
    """Les deux lignes qui ne bougent jamais de place.

    RÉSEAU ET ADRESSE PUBLIQUE COMPLÈTE EN PREMIÈRE LIGNE, EXPIRATION
    ABSOLUE EN DEUXIÈME : ce sont les deux faits qu'un approbateur doit
    voir avant de lire quoi que ce soit d'autre, et les seuls dont la
    position est garantie par une scène.
    """
    horloge = ""
    if maintenant is not None:
        horloge = f"now     {_instant('maintenant', maintenant)}\n"
    return (f"{montre['network']} {montre['account']}\n"
            f"expires {montre['not_after']}\n"
            f"{horloge}")


def texte_initial(proposee, *, maintenant=None, prix=None, fenetre=None) -> str:
    """L'écran de demande d'approbation, en entier.

    `prix` : pour une carte Momentum ouverte à la demande, le dernier prix
    lu à l'ouverture, `(mark, at_ms)`, ou None — la carte dit alors qu'il
    n'est pas disponible. `fenetre` : la fiche du plan (règles v3), lue au
    même instant, ou None.

    LA QUANTITÉ DEMANDÉE EST NOMMÉE COMME TELLE, et les grandeurs estimées
    vivent dans leur propre bloc : un notionnel, un risque et des frais
    sont des ESTIMATIONS, pas la taille exacte que l'ordre demandera. Les
    aligner sans le dire ferait lire une exactitude qui n'existe pas.
    """
    m = _verifiee(proposee)
    if carte_recommandation(proposee):
        from openinterests.notify import recommendations as rt
        if not fenetre or "recommendation" not in fenetre:
            raise ExecutionRefusal("recommandation introuvable — aucune carte n'est affichée")
        if est_testnet(proposee):
            return _borne(rt.card(fenetre["recommendation"], momentum.number_of(proposee), price=prix,
                                  off=None, page_url=rt.page_of(proposee),
                                  testnet={"plan": fenetre, "busy": fenetre.get("testnet_busy")}))
        return _borne(rt.card(fenetre["recommendation"], momentum.number_of(proposee),
                              price=prix or fenetre.get("price"), off=momentum.no_order_reason(proposee),
                              page_url=rt.page_of(proposee), plan=fenetre))
    if carte_momentum(proposee):
        #: RULES v3: the card from the plan's fiche, the dashboard's source.
        if fenetre is not None and fenetre.get("entry_window") is not None:
            return _borne(momentum.plan_card(
                fenetre, momentum.number_of(proposee), page_url=_vue(proposee)["page_url"],
                price=prix, testnet={"proposee": proposee, "busy": fenetre.get("testnet_busy")}
                if est_testnet(proposee) else None,
                off=None if est_testnet(proposee) else momentum.no_order_reason(proposee)))
        vue = _vue(proposee)
        if fenetre is not None:
            #: the plan read with the profile: its 1R as a share of the allocated capital (2026-10-13)
            from openinterests.account.profile import share_text
            vue = {**vue, "share": share_text(fenetre, vue["risk_ref_usd"])}
        return _borne(momentum.card_view(vue, momentum.number_of(proposee), price=prix))
    if _papier(proposee):
        return _borne(papier.card(proposee))
    return _borne(
        _entete(m, maintenant) +
        "\n"
        "APPROVAL REQUIRED\n"
        "\n"
        "WHY NOW\n"
        f"  strategy         {m[STRATEGIE]}\n"
        f"  reason           {m['reason']}\n"
        "\n"
        "TRADE\n"
        f"  symbol           {m['coin']}\n"
        f"  side             {m['side']}\n"
        f"  order            {m['order_type']}\n"
        f"  limit price      {m['limit_px']}\n"
        f"  requested size   {m['quantity']}  (exact, not an estimate)\n"
        f"  opens            {m['not_before']}\n"
        "\n"
        "ESTIMATES (not exact)\n"
        f"  notional         {m['notional_estimate']}\n"
        f"  risk to stop     {m['risk_to_stop']}\n"
        f"  fees             {m['fees']}\n"
        f"  funding          {m['funding']}\n"
        f"  exposure after   {m['exposure_after']}\n"
        f"  expected return  {m['expected_return']}\n"
        "\n"
        "PROTECTION AND EXIT\n"
        f"  stop rule        {m['stop_rule']}\n"
        f"  objective        {m['objective']}\n"
        "\n"
        "DETAILS\n"
        f"  funded capital   {m['funded_capital']}\n"
        f"  unbounded resid. {m['unbounded_residual']}\n"
        f"  intention        {m['intention_id']}\n"
        f"  intention hash   {m['hash']}\n"
        f"  cloid            {m['cloid']}\n")


def refus_d_entree(proposee, *, prix=None, fenetre=None) -> "str | None":
    """Pourquoi « Approve » est refusé MAINTENANT sur une carte Momentum des
    règles v3 (plan clos pour de bon, prix absent, au stop, à la Target ou
    au-dessus de la zone d'entrée), ou None. `fenetre` : la fiche du plan.
    Une proposition v3 dont la fiche ne se lit pas est refusée ; toute
    autre proposition : None."""
    if not (carte_momentum(proposee) or carte_recommandation(proposee)):
        return None
    if recommandation_seule(proposee):
        return (f"Recommendation only: no order can be sent "
                f"({momentum.no_order_reason(proposee)}).")
    if fenetre is None:
        return ("Plan unreadable: Approve is refused." if " · pivot " in
                str(proposee.get("objective", "")) or est_testnet(proposee) else None)
    if fenetre.get("entry_window") is None:
        return "Plan unreadable: Approve is refused." if est_testnet(proposee) else None
    refus = momentum.approval_refusal(fenetre, prix, testnet=est_testnet(proposee))
    if refus is None and est_testnet(proposee) and fenetre.get("testnet_busy"):
        #: ONE ACTIVE TRADE PER CONTRACT AND ACCOUNT (Vincent, 2026-10-02).
        return f"Not executable now: {fenetre['testnet_busy']}."
    return refus


def texte_confirmation(proposee, *, confirmer_avant=None, prix=None, fenetre=None, cotation=None) -> str:
    """Le second écran, RECONSTRUIT depuis la proposition durable.

    Jamais depuis le message affiché : un jeton de bot détenu ailleurs
    permet d'éditer un message (limite de confiance A6-1), pas de réécrire
    le registre. Et il vérifie AUTANT que le premier écran — c'est lui qui
    porte le geste qui décide.

    `confirmer_avant` est l'instant EXACT où la fenêtre de confirmation
    paper se ferme, FOURNI par l'appelant : ce module ne lit pas d'horloge,
    et une échéance qu'un humain court se dit à la seconde.
    """
    m = _verifiee(proposee)
    from openinterests.notify import recommendations as rt
    if rt.is_manual(proposee):
        #: A MANUAL TRADE HAS NO CARD (arbitrage A, ratified 2026-11-02): its Confirm is on its page alone
        return ""
    if est_testnet(proposee) and fenetre is not None and fenetre.get("entry_window"):
        #: THE ORDER CONFIRM SENDS, at the Testnet price read now; a recommendation's names its
        #: strategy first (Vincent, 2026-10-10)
        head = f"<b>{papier.esc(fenetre['strategy']['name'])}</b>\n" if carte_recommandation(proposee) else ""
        if fenetre.get("direction") == "short" and "recommendation" in fenetre:
            from openinterests.notify import recommendations as rt
            return _borne(head + rt.short_confirmation(fenetre["recommendation"], momentum.number_of(proposee),
                                                       price=prix, until_ts=confirmer_avant, quote=cotation))
        return _borne(head + testnet.confirmation(fenetre, proposee, momentum.number_of(proposee),
                                                  price=prix, until_ts=confirmer_avant, quote=cotation))
    if carte_momentum(proposee):
        return _borne(momentum.confirmation_view(
            _vue(proposee), momentum.number_of(proposee), until_ts=confirmer_avant))
    if _papier(proposee):
        return _borne(papier.confirmation(proposee, until_ts=confirmer_avant))
    return _borne(
        _entete(m) +
        "\n"
        "CONFIRM THIS EXACT INTENTION\n"
        f"  symbol           {m['coin']}\n"
        f"  side             {m['side']}\n"
        f"  order            {m['order_type']}\n"
        f"  limit price      {m['limit_px']}\n"
        f"  requested size   {m['quantity']}  (exact, not an estimate)\n"
        f"  intention        {m['intention_id']}\n"
        f"  intention hash   {m['hash']}\n"
        "\n"
        "NOTHING HAS BEEN DECIDED YET.\n"
        "The first press decided nothing and wrote nothing.\n")


def texte_etat(decision, publication) -> str:
    """Ce que le registre ÉTABLIT après la décision, et rien de plus.

    `publication` est la ligne rendue par la définition unique de « quelle
    `publiée` atteste CETTE décision », ou `None`. Ce module ne rejuge pas
    la concordance — il la reposerait en deuxième exemplaire, et deux
    définitions finiraient par diverger. Il refuse seulement ce qui n'est
    manifestement pas une publication.

    Sans publication, on n'affirme pas : une décision lisible n'est pas une
    décision durable. Et aucun mot ne suggère qu'un ordre a été envoyé.
    """
    if not isinstance(decision, dict) or decision.get("event") not in (
            APPROUVEE, REFUSEE):
        raise ExecutionRefusal(
            "ligne fournie qui n'est pas une décision — rien n'est affiché")
    if publication is not None and not (isinstance(publication, dict)
                                        and publication.get("event")
                                        == "publiée"):
        raise ExecutionRefusal(
            "ligne fournie comme publication qui n'en est pas une — l'état "
            "final ne s'affiche que sur une publication")
    verdict = "APPROVED" if decision["event"] == APPROUVEE else "REJECTED"
    etat = PUBLIEE if publication is not None else NON_ETABLIE
    return _borne(
        f"{verdict} — {etat}\n"
        f"  intention        {_valeur('intention_id', decision.get('intention_id', ''))}\n"
        f"  decision hash    {_valeur('sha', decision.get('sha', ''))}\n")


def texte_final(proposee, decision, publication, *, instant=None) -> str:
    """L'écran final d'une intention décidée : celui du canary
    (`texte_etat`), ou, pour une fiche paper, la carte suivie de la décision.

    Les mêmes refus que `texte_etat` précèdent le rendu paper : une ligne
    qui n'est pas une décision, ou une publication qui n'en est pas une,
    n'affiche rien.
    """
    etat = texte_etat(decision, publication)
    if not ux_papier(proposee):
        return etat
    _verifiee(proposee)
    quand = None if instant is None else parse_utc(_instant("instant", instant))
    if est_testnet(proposee) and publication is not None:
        head = ""
        if carte_recommandation(proposee):
            from openinterests.notify import recommendations as rt
            head = f"<b>{papier.esc(rt.strategy_name_of(proposee))}</b>\n"
        return _borne(head + testnet.decided(proposee, momentum.number_of(proposee),
                                             approved=decision["event"] == APPROUVEE))
    if momentum.is_momentum(proposee):
        return _borne(momentum.decided_view(
            _vue(proposee), momentum.number_of(proposee),
            approved=decision["event"] == APPROUVEE,
            durable=publication is not None, at_ts=quand))
    return _borne(papier.decided(
        proposee, approved=decision["event"] == APPROUVEE,
        durable=publication is not None, at_ts=quand))


def texte_alerte(proposee) -> str:
    """L'alerte à l'appui « Confirm », tirée de la proposition RELUE.

    Limite de confiance A6-1 : un jeton détenu ailleurs peut éditer
    l'écran, pas le registre. L'alerte est une seconde lecture d'origine
    différente — pas une preuve, une atténuation. Elle ne dit donc que des
    faits du registre, sans verdict : elle est composée AVANT l'écriture de
    la décision, et une réponse trop longue découverte après laisserait une
    décision durable sans réponse.
    """
    m = _verifiee(proposee)
    if _papier(proposee):
        raise ExecutionRefusal(
            "une fiche paper n'a pas d'alerte bloquante — elle montrerait "
            "les prix du signal comme s'ils étaient ceux de la position")
    texte = (f"{m['network']} · {m['side']} {m['quantity']} {m['coin']} "
             f"@ {m['limit_px']} · {m['intention_id']}")
    if len(texte) > LIMITE_ALERTE:
        raise ExecutionRefusal(
            f"alerte de {len(texte)} caractères pour une limite de "
            f"{LIMITE_ALERTE} — rien n'est écrit, la fiche se réduit")
    return texte


def borne_respectee(proposee, *, maintenant=None) -> int:
    """La longueur de L'ÉTAT LE PLUS LONG que cette fiche produira.

    C'EST L'ÉCRAN INITIAL, ET ÇA SE DÉMONTRE : la confirmation reprend le
    même en-tête, puis un SOUS-ENSEMBLE des champs — elle est donc
    strictement plus courte. Écrire `max(initial, confirmation)` mettrait
    dans le calcul un terme qui ne gagne jamais : aucune fiche ne pourrait
    faire tomber la garantie, et une scène qui la vise serait verte par
    construction. Une scène vérifie donc l'ORDRE lui-même, et les
    livraisons suivantes ajouteront leurs états ici, avec leur preuve.

    Le refus arrive AVANT tout effet : la livraison suivante appelle ceci
    avant qu'un seul message n'existe. La fiche se réduit alors à la
    source ; elle ne se découpe jamais en deux messages dont le second
    pourrait manquer.
    """
    return len(texte_initial(proposee, maintenant=maintenant))
