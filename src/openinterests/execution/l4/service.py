"""LE SERVICE D'APPROBATION — reprendre, lire les appuis, répondre, s'arrêter.

`MACHINE-V2.md` §2quinquies.8 point 2 : le récepteur « ne connaît que
`decisions.jsonl`, la lecture d'`intentions.jsonl` et le jeton du bot. Il
n'importe ni L1, ni L2, ni le runner, ni le SDK, ni `wiring` » — précision
« primitives durables seules » (révision R8). Autorisation du premier
contact Telegram réel : Vincent, 2026-09-18.

CE QUE CE MODULE ASSEMBLE, ET N'ÉCRIT PAS LUI-MÊME
---------------------------------------------------
Le décideur (l'écrivain unique de `decisions.jsonl`, verrou tenu toute la
vie du service), l'émetteur en réarmement seul (il ne propose rien : la
proposition est l'affaire du runner ou de la commande opérateur, qui sont
les écrivains d'`intentions.jsonl`), et le répondeur, qui porte les six
conditions. Rien de leur procédure n'est recopié : ce module lit des
mises à jour et les remet, une à une, au répondeur.

L'ORDRE AU DÉMARRAGE
--------------------
D'abord la reprise (§2quinquies.8 point 3, même procédure qu'au nominal :
publier ce qui manque dans sa fenêtre, rattraper les écrans, réarmer les
propositions vivantes), puis seulement la lecture des appuis. Un appui lu
avant la reprise verrait un clavier que la reprise va reposer.

LES APPUIS REDÉLIVRÉS NE DÉCIDENT RIEN DE PLUS
-----------------------------------------------
Telegram redélivre les mises à jour qu'aucun `offset` n'a confirmées —
donc, après un redémarrage, les derniers appuis reviennent. C'est SÛR par
construction : un « Confirm » redélivré ne trouve plus de premier appui en
mémoire (« Press Approve first »), un « Reject » redélivré trouve une
intention déjà décidée (« no longer open »). Aucune ligne. Le service ne
tient donc aucun `offset` durable : les registres sont la seule mémoire.

UNE PANNE SE NOMME, UNE RUPTURE ARRÊTE
---------------------------------------
Une panne du service Telegram (lecture ou réponse) se journalise et la
boucle continue : l'appui suivant relit les registres. Un écrivain brisé —
une écriture de décision levée, dont on ne sait pas ce que le fichier
contient — ARRÊTE le service, définitivement et visiblement : l'unité
systemd le redémarre un nombre borné de fois, puis reste en échec.
Continuer derrière un écrivain brisé empilerait des lignes sur une fin
déchirée.

LE JETON N'APPARAÎT NULLE PART
------------------------------
Il n'est ni journalisé, ni porté par une exception : `TelegramError` n'en
contient jamais (module d'envoi), et la configuration ne le rend que par
son nom. Le test « aucun jeton dans les journaux » en fait une scène.
"""
from __future__ import annotations

from decimal import Decimal as D

import contextlib
import json
import logging
import re
import signal
import time
from contextvars import ContextVar
from datetime import datetime, timezone

from openinterests.notify.telegram import TelegramError
from ..execution import ExecutionRefusal
from . import registry
from .deciding import Decideur
from .emission import Emetteur
from .cards import CARTES, CarteWriter
from .motif import MOTIFS, MotifWriter
from .rendering import FORMAT_UTC, est_testnet
from .reponse import Repondeur


def _said() -> str:
    """« Testnet » or « Mainnet »: the circuit's network, as the pages and the messages say it (Mainnet readiness
    plan, M1)."""
    from openinterests.execution import network
    return network.label(network.current())


def _shown() -> "str | None":
    """« Testnet » on Testnet, None on Mainnet: Mainnet is never named (Vincent, 2026-10-19)."""
    from openinterests.execution import network
    return network.shown()


def _where() -> str:
    """Where an order goes, in a sentence: « Testnet », or « Hyperliquid » on Mainnet."""
    from openinterests.execution import network
    return network.where()


def _pre() -> str:
    """« Testnet » before a noun on Testnet, nothing on Mainnet."""
    from openinterests.execution import network
    return network.prefix()

INTENTIONS, DECISIONS = "intentions.jsonl", "decisions.jsonl"

#: LES VARIABLES D'ENVIRONNEMENT, par leur NOM seulement. Le jeton et le
#: chat sont ceux du bot dédié (A1, ratifié 2026-09-10), déjà présents sous
#: ces noms dans l'environnement de production ; l'identité admise est
#: l'identifiant Telegram de l'unique approbateur (§2quinquies.8 point 3
#: *(i)*) ; le répertoire est celui des deux registres, HORS de tout arbre
#: git (le registre le refuse lui-même).
JETON, CHAT, APPROBATEUR, REPERTOIRE = (
    "OI_TG_TOKEN_AGENT", "OI_TG_CHAT_AGENT", "OI_TG_APPROVER_ID",
    "OI_APPROVAL_DIR")

#: Le délai après une panne de lecture, avant de relire. Court : un appui
#: attend derrière ; borné : une boucle sans pause sur un service mort
#: remplirait le journal en quelques secondes.
PAUSE_PANNE_S = 5.0
#: LE SEUL TEXTE QUE LA BRANCHE DE LIAISON PREND (repérage, story 7.4, AD-11) : `/start ` puis un jeton de 43 caractères
#: base64url, rien d'autre — « /start » seul, ou suivi d'autre chose, reste un message ordinaire, filtré
DEMARRER = re.compile(r"/start [A-Za-z0-9_-]{43}")
#: LA PASSE « SINCE » DE LA QUESTION DE LA SEMAINE (AD-102) regardée toutes les dix minutes au plus : une nuit en
#: retard ou en échec est vue à la passe suivante (revue adverse de #1792, c7225082)
SINCE_EVERY_MS = 10 * 60_000

log = logging.getLogger("openinterests.approval")


class ArretService(Exception):
    """Le service DOIT s'arrêter : un écrivain est brisé. Hors de la
    hiérarchie des pannes nommées, pour qu'aucun `except TelegramError`
    ne l'avale."""


def maintenant_utc() -> str:
    """L'instant courant, dans la seule forme que les registres comparent."""
    return datetime.now(timezone.utc).strftime(FORMAT_UTC)


def _entier(texte, nom) -> int:
    try:
        valeur = int(texte)
    except (TypeError, ValueError):
        raise ExecutionRefusal(f"{nom} n'est pas un entier") from None
    return valeur


#: LE DOSSIER DES SCANS de Momentum Breakout Swing, lu par /scan seulement.
MOMENTUM = "OI_MOMENTUM_DIR"
MOMENTUM_DEFAUT = "/var/lib/openinterests/momentum-breakout"


def configuration(environ) -> dict:
    """La configuration du service, lue par NOMS, jamais rendue par valeur.

    Un refus nomme la variable absente, jamais ce qu'elle contient. Sans
    identité d'approbateur explicite, le chat privé la fournit : dans un
    chat privé, Telegram donne au chat l'identifiant de son unique
    interlocuteur. Un chat de groupe (identifiant négatif) n'admet aucune
    identité par défaut — il faudrait la désigner.
    """
    jeton = environ.get(JETON, "")
    if not isinstance(jeton, str) or not jeton:
        raise ExecutionRefusal(f"{JETON} absent — aucun jeton, aucun service")
    chat = _entier(environ.get(CHAT), CHAT)
    if environ.get(APPROBATEUR):
        approbateur = _entier(environ.get(APPROBATEUR), APPROBATEUR)
    elif chat > 0:
        approbateur = chat
    else:
        raise ExecutionRefusal(
            f"{APPROBATEUR} absent et {CHAT} n'est pas un chat privé — "
            f"l'identité admise ne se devine pas")
    repertoire = environ.get(REPERTOIRE, "")
    if not repertoire:
        raise ExecutionRefusal(f"{REPERTOIRE} absent — aucun registre à tenir")
    return {"jeton": jeton, "chat": chat, "approbateur": approbateur,
            "repertoire": repertoire,
            "momentum": environ.get(MOMENTUM) or MOMENTUM_DEFAUT,
            #: DECIDING ON THE WEB (Vincent, 2026-10-04): the API's local port,
            #: and the dashboard's address for the pairing link.
            "web_port": (_entier(environ["OI_WEB_PORT"], "OI_WEB_PORT")
                         if environ.get("OI_WEB_PORT") else None),
            "dashboard_url": environ.get("OI_DASHBOARD_URL")
            or environ.get("OI_PAPER_DASHBOARD_URL") or None}


def testnet_reader():
    """`body → json` against the circuit's network's public `info`, no key (Mainnet readiness plan, M1: the one
    reader, `network.reader`)."""
    from openinterests.execution import network
    return network.reader()


#: THE DISPLAY REFRESHED EVERY 15 s (Vincent, 2026-11-21: « retiens un rafraîchissement toutes les 15 secondes plutôt que
#: toutes les 3 secondes, sans requêtes qui s'accumulent. L'app n'a pas besoin d'un affichage en temps réel. »): the pages
#: ask every DISPLAY_EVERY_MS (`ui`, `asset_page`), one at a time; a gesture's reads never use the display's cache
DISPLAY_EVERY_MS = 15_000
#: A Testnet price read serves again this long (the web's panel and the card's refusals read it together): one cycle of
#: the display
TESTNET_FRESH_MS = DISPLAY_EVERY_MS
#: AN ACCOUNT'S STATE READ FOR A PAGE (its position, its orders: a body naming its `user`) serves again only this long —
#: the decision of 2026-11-21 is the markets' display; a position just filled is shown with its page's next read, never
#: a « filled » panel without its position for a whole cycle
ACCOUNT_FRESH_MS = 5_000
#: A DISPLAY READ SHOWN AT ONCE UP TO THIS AGE (Vincent, 2026-11-17, « ok continue »: about one asset page in five waited
#: on a Hyperliquid read past TESTNET_FRESH_MS): older than TESTNET_FRESH_MS, it is served as it is — dated when read —
#: and read again in the background (`warm_job`), the page's own refresh showing the new one; older than this, the page
#: waits for a fresh read. A press never uses it, at any age.
DISPLAY_STALE_MS = 60_000
#: THE VIEW AFTER A GESTURE (`display_kept`): the display's last market read served AT ANY AGE, dated when read — none
#: made for it (Fable's decision of 2026-11-24; journey of 38d64a11: 655 ms of priming before « Closed »); the account's
#: own figures never from it
_KEPT_ANY_AGE: ContextVar = ContextVar("openinterests_display_kept", default=False)
#: THE PAGES KEEP THE DISPLAY'S PRICES WARM WHILE THE TRADER BROWSES (Vincent, 2026-11-03: « c'est trop long encore
#: 1 s »): at most one background read of Testnet's markets every WARM_MS, asked by the pages (`warm_display`) every
#: DISPLAY_EVERY_MS — a second short of it: a page's ask timed a little early, against a read dated at its start, still
#: refreshes (at exactly 15 s, one ask in two would find the read 14.99 s old, the display refreshed every 30 s)
WARM_MS = DISPLAY_EVERY_MS - 1_000
#: THE WARM READS BOUNDED (security review of 98d60ec6: `/api/warm` answers anyone): so many at once at most, and the
#: display's cache never past so many entries — the oldest read dropped first
WARM_JOBS, SEEN_MAX = 8, 512
_DISPLAY: "ContextVar[bool]" = ContextVar("openinterests_display", default=False)
_PRESS: "ContextVar[dict | None]" = ContextVar("openinterests_press", default=None)
#: A WEB CONFIRM'S FIGURES, its request's own (plan A2, lot L3): set for one press in that request's thread — never seen
#: by a Telegram press nor by another account's request
_WEB_QUOTE: "ContextVar[tuple | None]" = ContextVar("openinterests_web_quote", default=None)
#: THE PAGE A READ IS MADE FOR (plan A3, lot 4a): set by the desk for its request, by a warm job for its read — counted
#: under it in its network's page window (`candles.page_read`); a press's reads never (their own scope)
_PAGE: "ContextVar[str | None]" = ContextVar("openinterests_page", default=None)


class Service:
    """Le récepteur assemblé sur un transport FOURNI.

    `transport` porte les quatre verbes déclarés et `lire_appuis` ;
    `now` rend un instant UTC textuel ; `pause` est la pause après panne.
    """

    #: WHERE A DISPLAY'S BACKGROUND REFRESH RUNS (`_display_entry`): the web adapter's threads, set when it serves
    #: (`web_decide.serve`; no thread in L4, §2quater.6) — None, no display read is served past TESTNET_FRESH_MS
    spawn = None
    #: ONE WARM READ IN FLIGHT PER ANSWER, NEVER PAST WARM_JOBS (security review, 2026-11-17): its check and its mark
    #: taken together under the web adapter's lock, set when it serves — without the web, no request to race (no-op)
    warm_lock = contextlib.nullcontext()

    def __init__(self, config, *, transport, now=maintenant_utc,
                 pause=None, testnet_info=None, draw=None, mainnet_info=None):
        from pathlib import Path
        self._jeton, self._chat = config["jeton"], config["chat"]
        #: THE MISSING PICTURES DRAWN AT A CARD'S OPENING (`chart.draw_now` in production), or None — in a
        #: worker (`chart.CardDrawer`), never on the presses' path
        self.draw, self._dessinateur = draw, None
        #: LA LECTURE PUBLIQUE DE HYPERLIQUID TESTNET (aucune clé) : le prix
        #: d'une carte d'ordre Testnet, lu à l'appui.
        #: THE READER, AND WHAT A PRESS SHARES (Vincent's phone, 2026-11-03: Review order made 24 Testnet reads, the
        #: same again and again): within one press (`press_reads`), each answer read once, afresh; never across presses
        self._reader = testnet_info or testnet_reader()
        #: MAINNET'S PUBLIC INFO, an idea's own prices (framing 61 §5.3), read at Confirm; None: the real one, then
        self._mainnet_info = mainnet_info
        self._testnet_info = self._read_testnet
        self._testnet_seen, self._capture_seen, self._display = {}, (None, None), False
        self._approbateur = config["approbateur"]
        self._momentum = config.get("momentum", MOMENTUM_DEFAUT)
        self._transport, self._pause = transport, pause
        self._now = now
        repertoire = Path(config["repertoire"])
        self._approval_dir = repertoire
        self._decideur = Decideur(repertoire / DECISIONS, now=now)
        #: L'ÉCRIVAIN UNIQUE DES MOTIFS DE REFUS PAPER (contrat MVP 1) : un
        #: fichier à part, jamais `decisions.jsonl`.
        self._motifs = MotifWriter(repertoire / MOTIFS)
        #: L'ÉCRIVAIN UNIQUE DES CARTES OUVERTES À LA DEMANDE (Momentum
        #: Breakout, `cards.py`) : un fichier à part, le sien.
        self._cartes = CarteWriter(repertoire / CARTES)
        #: RÉARMEMENT SEUL : le service ne propose jamais, donc aucun
        #: écrivain d'`intentions.jsonl` — le runner en est l'unique.
        emetteur = Emetteur(transport, None, jeton=self._jeton,
                            chat=self._chat)
        self.repondeur = Repondeur(
            transport, self._decideur, emetteur, jeton=self._jeton,
            chat=self._chat,
            admis={"from_id": config["approbateur"], "chat_id": self._chat},
            intentions_path=repertoire / INTENTIONS, now=now,
            motifs=self._motifs, cartes=self._cartes, prix=self._prix,
            fenetre=self._fenetre, prix_testnet=self._prix_testnet, photo=self._photo, coter=self.coter,
            differer=self._differer)
        self._arret = False
        self.offset = None
        #: ONE PRESS AT A TIME, from Telegram or the web: the responder keeps
        #: its first presses in memory, and both interfaces press the same card.
        from openinterests.app import web_decide
        #: THE LOCK AND THE WEB'S THREAD LIVE IN THE WEB ADAPTER, never in L4
        #: (§2quater.6): every entry into the responder takes this lock, so L4
        #: never runs twice at once.
        self._verrou = web_decide.press_lock()
        self._web_port = config.get("web_port")
        self._dashboard_url = config.get("dashboard_url")
        self.web = web_decide.Desk(self, web_decide.Sessions(repertoire / web_decide.SESSIONS))

    def _photo(self, proposition):
        """The card's picture (its 4h chart, drawn by the cards' pictures run
        with only what was known then), or None — a recommendation's, of any
        strategy, by its id; a former Momentum plan's by its plan's (Vincent,
        2026-10-15: every card had lost its chart since 2026-10-11)."""
        from openinterests.market import chart
        from openinterests.execution.plan_intention import plan_id_of
        from openinterests.notify import recommendations as rt
        try:
            plan_id = rt.rec_id_of(proposition) if rt.is_recommendation(proposition) else plan_id_of(proposition)
            path = chart.picture_path(self._momentum, plan_id) if plan_id else None
        except Exception:                               # noqa: BLE001
            return None
        return path if path is not None and path.is_file() else None

    def _differer(self, then) -> bool:
        """A CARD OPENED BEFORE ITS PICTURE (Vincent, 2026-10-15): the missing pictures are drawn by the
        pictures' own run (`chart.draw_now`, bounded by `chart.DRAW_WAIT_S`) in a worker, off the presses'
        path; the card follows, sent under the presses' lock. False when nothing draws here: the card
        leaves at once, as text."""
        if self.draw is None:
            return False
        if self._dessinateur is None:
            from openinterests.market import chart
            self._dessinateur = chart.CardDrawer(self.draw, self._verrou)
        self._dessinateur.defer(then)
        return True

    def attendre_les_cartes(self) -> None:
        """Every card waiting for its drawing, sent or given up."""
        if self._dessinateur is not None:
            self._dessinateur.join()

    def _prix(self, coin):
        """The Momentum reference follow's latest mark for this coin, from its
        heartbeat file — a local read, no market call — or None."""
        from openinterests.orders import record as mb_record
        from openinterests.simulation.model import parse_utc
        return mb_record.current_mark(self._momentum, coin,
                                      now_ms=parse_utc(self._now()) * 1000)

    def _prix_testnet(self, coin):
        """The Testnet mark of this coin, read now from Hyperliquid Testnet's
        public info — `(mark, at_ms)` — or None. A builder-deployed market
        (« xyz:BRENTOIL ») is read on its own dex."""
        from openinterests.simulation.model import parse_utc
        dex = coin.split(":", 1)[0] if ":" in coin else None
        now_ms = parse_utc(self._now()) * 1000
        #: ONE READ FOR A FEW SECONDS, FOR THE PAGE'S DISPLAY ONLY (Vincent, 2026-10-11: the web's trade button
        #: lagged — two full reads of Testnet's markets per page, 0.9 s on the VPS): while the web panel reads
        #: its state (`display_reads`), a price read within TESTNET_FRESH_MS serves again, dated when read. A
        #: PRESS — Approve, Confirm — always reads Testnet afresh: a stop reached a second ago refuses it.
        body = {"type": "metaAndAssetCtxs", **({"dex": dex} if dex else {})}
        if self._display:
            #: THE ANSWER AND ITS TIME FROM ONE ENTRY (2026-11-17): a background refresh landing between two lookups
            #: would date an old price as new
            at, (meta, ctxs) = self._display_entry(body)
        else:
            meta, ctxs = self._testnet_info(body)
            at = now_ms
        for asset, ctx in zip(meta["universe"], ctxs):
            if asset["name"] == coin and ctx.get("markPx") is not None:
                return ctx["markPx"], at
        return None

    def _testnet_plans(self) -> frozenset:
        """The plans approved as a Testnet order, from the approval registry:
        they add no Mainnet risk (Vincent, 2026-10-02)."""
        from openinterests.execution import plan_intention as mb_intention
        from openinterests.execution import testnet as mb_testnet
        from . import registry as reg
        etat = reg.read(self.repondeur._intentions)
        return frozenset(mb_intention.plan_id_of(l) for l in etat.get("lines", ())
                         if l.get("event") == "proposée" and mb_testnet.is_testnet(l))

    def _testnet_busy(self, proposition) -> "str | None":
        """Why a Testnet order cannot be sent now on this contract, from the
        trader's state (one active trade per contract and account), or None."""
        from openinterests.execution import trader as mb_trader
        from openinterests.simulation.model import parse_utc
        state = mb_trader.read_state(self._momentum, parse_utc(self._now()) * 1000)
        if state is None:
            return "the trader is not running"
        if not state.get("open"):
            return f"orders are not authorized ({state.get('why') or 'no authorization'})"
        return state.get("busy", {}).get(proposition.get("coin"))

    def _fenetre(self, proposition):
        """The Momentum plan's fiche (rules v3: its entry, Target and state),
        read at the press — a local file — or None."""
        from openinterests.execution import plan_intention as mb_intention
        from openinterests.orders import record as mb_record
        from openinterests.notify import recommendations as rt
        rec_id = rt.rec_id_of(proposition) if rt.is_recommendation(proposition) else None
        if rec_id is not None:
            return self._recommendation(rec_id, proposition)
        plan_id = mb_intention.plan_id_of(proposition)
        if plan_id is None:
            return None
        from openinterests.account import risk as mb_risk
        store = mb_record.Store(self._momentum)
        try:
            fiche = store.load(plan_id)
        except (OSError, ValueError):
            return None
        if fiche.get("entry_window") is None:
            return fiche
        #: WHAT APPROVING IT WOULD LEAVE AT RISK ON MAINNET, every plan read at
        #: the press — an alert, never a refusal; in memory, never written.
        out = {**fiche, "exposure_at_press": mb_risk.exposure(
            store.all(), fiche, self._testnet_plans())}
        if est_testnet(proposition):
            out["testnet_busy"] = self._testnet_busy(proposition) or self._not_in_service(out)
        return self._with_budget(out)

    def _not_in_service(self, plan) -> "str | None":
        """THE TRADER'S OWN RULE, SHOWN BEFORE CONFIRM (Vincent, 2026-10-15): no order unless the register has the
        plan's version in service — the card and the page refuse Approve for the reason the trader would give."""
        from openinterests.ideas import recommendations as recs
        from openinterests.execution import trader as mb_trader
        #: AND A CONFIGURATION INVALIDATED SINCE THE RECOMMENDATION (timeframe mandate §3.5): the trader's own refusal;
        #: A MANUAL TRADE admissible while it is not cancelled (manual trade process mandate §1.1), the trader's rule
        return mb_trader.admissible(self._momentum, plan) or recs.setup_refusal(plan)

    def _with_budget(self, plan):
        """A card states the risk its order would take, from the profile read now (Vincent, 2026-10-12)."""
        from openinterests.account import profile
        return profile.attach(self._momentum, plan)

    def _display_read(self, body):
        """A Testnet read for the page's display (`_display_entry`); a press never uses the display's cache."""
        return self._display_entry(body)[1]

    @contextlib.contextmanager
    def display_kept(self):
        """Within: a market read for the display is the last one kept, at any age (`_KEPT_ANY_AGE`) — a body naming an
        account, never; none kept, read as ever."""
        token = _KEPT_ANY_AGE.set(True)
        try:
            yield
        finally:
            _KEPT_ANY_AGE.reset(token)

    def _display_entry(self, body) -> tuple:
        """A Testnet read for the page's display, `(at_ms, answer)`: served again for TESTNET_FRESH_MS, then — dated when
        read — up to DISPLAY_STALE_MS while one background read refreshes it (Vincent, 2026-11-17); older, read now.
        WITHIN A PRESS, THE PRESS'S OWN READ at any age (`_read_testnet`: afresh once, shared while it lasts)."""
        from openinterests.simulation.model import parse_utc
        if _PRESS.get() is not None:
            return parse_utc(self._now()) * 1000, self._read_testnet(body)
        key, now_ms = json.dumps(body, sort_keys=True), parse_utc(self._now()) * 1000
        got = self._testnet_seen.get(key) if self._display else None
        fresh = ACCOUNT_FRESH_MS if isinstance(body, dict) and body.get("user") else TESTNET_FRESH_MS
        if got is not None and now_ms - got[0] > fresh and not (_KEPT_ANY_AGE.get() and not (
                isinstance(body, dict) and body.get("user"))):
            if now_ms - got[0] > DISPLAY_STALE_MS or self.spawn is None:
                got = None
            else:
                job = self.warm_job(body=body)
                if job is not None:
                    self.spawn(job)
        if got is None:
            from openinterests.market import candles as cd  # A PAGE'S READ, COUNTED (plan A3, lot 4a)
            cd.page_read(self._momentum, body, "display")
            try:
                got = (now_ms, self._reader(body))
            except OSError as exc:
                #: NOT READ, THE MINUTE AT THE ENTRIES' LINE (`orders.budget.Yielded`, O1): what was last read is shown,
                #: dated when read — the page's own rules age it (a price older than 15 s withdrawn)
                kept = self._testnet_seen.get(key)
                if not getattr(exc, "keep_shown", False) or kept is None:
                    raise
                return kept
            self._testnet_seen[key] = got
        return got

    def display_mids(self, dex: "str | None" = None) -> "tuple[dict, int] | None":
        """THE ORDER NETWORK'S PRICES A PAGE SHOWS AT ONCE (Vincent, 2026-11-15: « Le prix initial doit être récent,
        horodaté, issu du bon réseau et conserver sa définition actuelle. Aucun repli silencieux vers Mainnet. »): from
        the display's cache of this network's markets only — never a read made for it —, each market's `midPx`, the
        book's mid (`allMids`' definition, the price the page's stream then shows), and the time of the read:
        `({coin: mid}, at_ms)`; None when no read is younger than TESTNET_FRESH_MS. A market without a mid is absent."""
        return self._display_field(dex, "midPx")

    def display_prev_day(self, dex: "str | None" = None) -> "dict | None":
        """THE ORDER NETWORK'S PREVIOUS DAY PRICES, FROM THE READ ITS MIDS COME FROM (`display_mids`; audit of 2026-11-21:
        Testnet's mark beside Mainnet's 24h change): `{coin: prevDayPx}`, the base of the change a page writes beside
        that network's price; None as `display_mids`. A market without one is absent."""
        got = self._display_field(dex, "prevDayPx")
        return None if got is None else got[0]

    def _display_field(self, dex, field: str) -> "tuple[dict, int] | None":
        from openinterests.simulation.model import parse_utc
        body = {"type": "metaAndAssetCtxs", **({"dex": dex} if dex else {})}
        got = self._testnet_seen.get(json.dumps(body, sort_keys=True))
        if got is None or parse_utc(self._now()) * 1000 - got[0] > TESTNET_FRESH_MS:
            return None
        try:
            meta, ctxs = got[1]
            out = {a["name"]: str(c[field]) for a, c in zip(meta["universe"], ctxs) if c.get(field) is not None}
        except (TypeError, KeyError, ValueError, AttributeError):
            return None
        return out, int(got[0])

    def quote_inputs(self, coin, plan, read, *, exclude=None, free=None):
        """WHAT A QUOTE IS COMPUTED FROM, read with `read` (a press's fresh reads, or a display's): the book's price on
        the order's side, the contract's size decimals and maximum leverage, the free margin less what the prepared
        authorisations hold — `(book, szd, top, free)`, or why not. Raises on a read that fails. `free` given: a beta
        account's own, read by its signed trading (trading plan, lot L2) — no trader's account, no authorisation."""
        from openinterests.execution import margin as mb_margin, trader as mb_trader
        from openinterests.orders import quotes
        from openinterests.orders import sizing
        meta, _ctx = read({"type": "metaAndAssetCtxs"})
        asset = next(a for a in meta["universe"] if a["name"] == coin)
        szd, top = int(asset["szDecimals"]), int(asset.get("maxLeverage") or 0)
        levels = read({"type": "l2Book", "coin": coin})["levels"]
        book = D(str(levels[0][0]["px"] if sizing.is_short(plan) else levels[1][0]["px"]))
        if free is not None:
            return book, szd, top, free
        #: THE QUOTE'S ISOLATED LEVERAGE (Vincent, 2026-10-13): on the account's free margin, read as the
        #: trader reads it before the order (`trader._free_margin`)
        account = json.loads(mb_trader.paths(self._momentum)["state"].read_text())["account"]
        #: ON THE ORDER'S DEX (swing trader experience mandate, lot 1b), as the trader reads it (`margin.state_query`)
        free = D(str(read(mb_margin.state_query(account, coin))["withdrawable"]))
        #: THE AUTHORISATIONS NOTHING HOLDS YET (M3): their margin taken from the free margin; unread, no figures
        engaged = quotes.engaged_margin(self._approval_dir, root=self._momentum, exclude=exclude)
        if engaged is None:
            return "the authorisations prepared could not be read"
        return book, szd, top, free - engaged

    def coter(self, proposition, phase: str) -> dict:
        """SHOWN = SENT (Vincent, 2026-10-12): a Testnet order's figures by the trader's own rule.
        `phase`: « peek » (the page before Approve: computed, not recorded), « show » (Approve: recorded as
        shown), « confirm » (Confirm: the quote shown is recorded CONFIRMED while it can be sent as it is;
        else a new one is shown and Confirm is asked again). Returns {ok, quote, why}."""
        from openinterests.orders import quotes
        from openinterests.orders import record as mb_record
        from openinterests.execution import trader as mb_trader
        from openinterests.orders import sizing
        from openinterests.simulation.model import parse_utc
        ident, coin = proposition["intention_id"], proposition.get("coin")
        now_ms = parse_utc(self._now()) * 1000
        try:
            plan = mb_trader.plan_of(self._momentum, mb_record.Store(self._momentum), proposition, now_ms,
                                     at_send=True)
            read = self._display_read if phase == "peek" else self._testnet_info
            got = self.quote_inputs(coin, plan, read, exclude=proposition["intention_id"])
            if isinstance(got, str):
                return {"ok": False, "quote": None, "why": got}
            book, szd, top, free = got
        except mb_trader.BaseUnread as exc:                 # the reference amount, said as the trader says it
            return {"ok": False, "quote": None, "why": str(exc)}
        except Exception as exc:                            # noqa: BLE001 — no figures, no Confirm
            return {"ok": False, "quote": None, "why": f"the order's figures could not be read ({type(exc).__name__})"}
        if phase == "confirm":
            #: AN IDEA DEAD BEFORE CONFIRM (framing 61 §5.3): refused, nothing confirmed, said — its prices read once
            from openinterests.market import candles as cd
            from openinterests.ideas import idea_dead
            from openinterests.execution import network
            dead = idea_dead.why(self._momentum, plan, coin, clock=lambda: parse_utc(self._now()) * 1000,
                                 mainnet=self._mainnet_info or (lambda body, timeout: network.reader(
                                     network.MAINNET, timeout=timeout)(body)),
                                 count=lambda w: cd.pacer_for(self._momentum, "confirm").count(w))
            if dead:
                return {"ok": False, "quote": None,
                        "why": dead if dead == idea_dead.UNREAD else f"Not placed — {dead}"}
            shown = quotes.last(self._approval_dir, ident, quotes.SHOWN)
            web = self.web_quote
            if shown is not None and web is not None and web[0] == ident and web[1] != shown.get("id"):
                #: THE PAGE SHOWED OTHER FIGURES than the latest shown (a requote on Telegram since): shown first
                return {"ok": False, "quote": shown, "why": "the figures changed"}
            if shown is not None:
                kept = {k: v for k, v in shown.items() if k not in ("intention_id", "event", "via", "at_ms")}
                #: the confirmed line keeps the shown one's id: the trader sends the figures that were shown
                #: THE SHOWN QUOTE IS JUDGED ON ITS OWN VOLATILITY (R6 §2.2, framing 61 §5.1, S5; Codex adversarial
                #: review): « lue à la cotation et gelée avec elle » — never one read between Approve and Confirm
                moved = quotes.sendable(kept, quotes.frozen(plan, kept), book=book, sz_decimals=szd, free=free,
                                        max_leverage=top, sealed_qty=proposition.get("quantity"))
                if not moved:
                    return {"ok": True, "quote": quotes.record(self._approval_dir, ident, kept, quotes.CONFIRMED,
                                                               via="press", now_ms=now_ms), "why": ""}
        #: WITHIN THE SEALED FICHE'S QUANTITY (sealed on the allocated capital when proposed, 2026-10-13)
        q, why = quotes.quote(plan, book=book, sz_decimals=szd, limit_px=proposition["limit_px"], free=free,
                              max_leverage=top, sealed_qty=proposition.get("quantity"),
                              prepared=proposition.get("tif"))
        if q is None:
            return {"ok": False, "quote": None, "why": why}
        if phase == "peek":
            return {"ok": True, "quote": q, "why": ""}
        line = quotes.record(self._approval_dir, ident, q, quotes.SHOWN, via="press", now_ms=now_ms)
        #: CONFIRM AGAIN: the figures shown could not be sent as they are; the new ones are shown
        return {"ok": phase == "show", "quote": line, "why": "" if phase == "show" else "the price moved"}

    @property
    def web_quote(self) -> "tuple | None":
        """A WEB CONFIRM's figures, as the page showed them: `(intention, at_ms)` during its press, or None."""
        return _WEB_QUOTE.get()

    @web_quote.setter
    def web_quote(self, value) -> None:
        _WEB_QUOTE.set(value)

    #: THE DISPLAY'S SCOPE IS THE REQUEST'S OWN (2026-11-03): one page's display read never serves another thread's press
    #: — a context variable, each thread its own, no thread here (§2quater.6)
    @property
    def _display(self) -> bool:
        return _DISPLAY.get()

    @_display.setter
    def _display(self, on: bool) -> None:
        _DISPLAY.set(on)

    def warm_job(self, dex: "str | None" = None, *, body: "dict | None" = None):
        """THE DISPLAY'S PRICES KEPT WARM (Vincent, 2026-11-03): the read to run in the background when the cache of
        Testnet's markets — or of `body`, another display read — is older than WARM_MS and none is under way, else
        None; its caller runs it (the web desk, which holds the threads). A press never uses this cache."""
        from openinterests.simulation.model import parse_utc
        body = body or {"type": "metaAndAssetCtxs", **({"dex": dex} if dex else {})}
        key, now_ms = json.dumps(body, sort_keys=True), parse_utc(self._now()) * 1000
        got = self._testnet_seen.get(key)
        warming = self.__dict__.setdefault("_warming", set())
        #: A FAILED READ PACED AS A SUCCESS (Codex on b25c1164: anyone's warm asked a failing Testnet again at once)
        failed = self.__dict__.setdefault("_warm_failed", {})
        with self.warm_lock:
            if (got is not None and now_ms - got[0] <= WARM_MS) or now_ms - failed.get(key, -WARM_MS - 1) <= WARM_MS \
                    or key in warming or len(warming) >= WARM_JOBS:
                return None
            warming.add(key)

        def job():
            #: ITS OWN READ, AFRESH (2026-11-17): started from a page's display scope, never served by the display's cache
            #: it refreshes, nor by a press's reads
            from openinterests.orders import budget
            scope = (_DISPLAY.set(False), _PRESS.set(None))
            try:
                #: KEPT WARM SHORT OF THE PAGES' SHARE (`budget.warming`, VIEW_ROOM), whoever started it — a page's warm
                #: route or a stale display's refresh (Codex adversarial review of 43af1586): what a page waits for is
                #: never refused for what only keeps it warm (Testnet, 2026-11-20: a signed ticket left blurred)
                #: A PAGE'S READ, WHATEVER STARTED IT (Codex adversarial review of c9176d4f: a stale display refreshed from
                #: `/api/state`, outside the pages' routes, read uncapped) — never an entry's room
                with self.page_reads("warm"), budget.background(), budget.low(False), budget.warming():
                    self._testnet_seen[key] = (parse_utc(self._now()) * 1000, self._testnet_info(body))
                    while len(self._testnet_seen) > SEEN_MAX:
                        del self._testnet_seen[min(self._testnet_seen, key=lambda k: self._testnet_seen[k][0])]
            except Exception as exc:                        # noqa: BLE001 — the next page reads it itself
                failed[key] = parse_utc(self._now()) * 1000
                while len(failed) > SEEN_MAX:
                    del failed[min(failed, key=failed.get)]
                if not getattr(exc, "keep_shown", False):     # yielded to the exits (O1): no failure
                    log.warning("warming Testnet's prices failed", exc_info=True)
            finally:
                warming.discard(key)
                _PRESS.reset(scope[1])
                _DISPLAY.reset(scope[0])
        return job

    def _read_testnet(self, body):
        """Testnet's public info; within a press, each body read once and shared while the press lasts."""
        shared = _PRESS.get()
        if shared is None:
            #: A PAGE READS EACH ANSWER ONCE (manual trade mandate §0septies.5, 2026-11-03: six reads in a row for a
            #: position's page, three the same twice): while a page reads its state (`display_reads`), every answer
            #: serves again for TESTNET_FRESH_MS — a press never, it has its own scope
            if self._display:
                return self._display_read(body)
            if _PAGE.get():
                from openinterests.market import candles as cd
                cd.page_read(self._momentum, body, _PAGE.get())
            return self._reader(body)
        key = json.dumps(body, sort_keys=True)
        if key not in shared:
            shared[key] = self._reader(body)
        return shared[key]

    def page_reads(self, source: str):
        """THE READS MADE WHILE IT HOLDS ARE A PAGE'S, counted under `source` (plan A3, lot 4a) — a press's excepted."""
        import contextlib

        @contextlib.contextmanager
        def scope():
            token = _PAGE.set(source)
            try:
                yield
            finally:
                _PAGE.reset(token)
        return scope()

    def press_reads(self):
        """ONE PRESS'S READS: each Testnet answer read afresh once, then shared until the press ends."""
        import contextlib

        @contextlib.contextmanager
        def scope():
            token = _PRESS.set({})
            try:
                yield
            finally:
                _PRESS.reset(token)
        return scope()

    def display_reads(self):
        """The web panel's state read: Testnet's answers may serve again for TESTNET_FRESH_MS, then up to DISPLAY_STALE_MS
        while read again in the background (`_display_entry`) — never a press's."""
        import contextlib

        @contextlib.contextmanager
        def scope():
            #: A SCOPE INSIDE ANOTHER GIVES BACK THE ONE BEFORE IT (2026-11-03): ended, an inner page read turned the
            #: outer one's reads uncached — the same answers read twice
            before = self._display
            self._display = True
            try:
                #: AND EACH REGISTRY READ ONCE WHILE IT IS UNCHANGED (2026-11-04), EACH TRADER'S JOURNAL TOO (2026-11-17)
                from openinterests.app import market_page as market
                with registry.shared_reads(), market.shared_lines():
                    yield
            finally:
                self._display = before
        return scope()

    def _capture_now(self, now_ms: int):
        """The capture's last row, re-read only when today's file changed (every five minutes): its 2.4 MB were
        decompressed twice per page (0.3 s on the VPS)."""
        return self._capture_snapshot(now_ms)[1]

    def _capture_snapshot(self, now_ms: int) -> tuple:
        """`(its file's key, the capture)` AS ONE SNAPSHOT (Codex adversarial review of 796a0372: the pages of several
        accounts in parallel — a table computed from one capture was kept under the next one's key): the kept pair read
        once and given whole, never its key read again apart. No lock in this layer (`test_l4_approved_order`): two
        requests refreshing together read the same file twice at worst, never pair a key with another capture."""
        from pathlib import Path as _Path
        from openinterests.market import capture
        #: TODAY'S FILE, ELSE YESTERDAY'S — the one `capture.latest` reads (2026-11-04: without today's, every page read
        #: yesterday's again)
        key = None
        for day_ms in (now_ms, now_ms - 86_400_000):
            day = _Path(self._momentum) / f"{capture.PREFIX}{capture._day(day_ms)}{capture.SUFFIX}"
            try:
                st = day.stat()
            except OSError:
                continue
            key = (str(day), st.st_mtime_ns, st.st_size)
            break
        seen = self._capture_seen
        if key is None or seen[0] != key:
            seen = self._capture_seen = (key, capture.latest(self._momentum, now_ms=now_ms))
        return seen

    def _recommendation(self, rec_id: str, proposition=None):
        """A recommendation's record, read at the press — a local file — in the plan shape the Testnet
        circuit reads (`recommendations.as_plan`), with the last Mainnet price the capture wrote (no
        market call), and, for a Testnet order, why its contract is busy; or None."""
        import json as _json
        from pathlib import Path as _Path
        from openinterests.market import capture
        from openinterests.simulation.model import parse_utc
        from openinterests.ideas import recommendations as _recs
        path = _recs.path_of(self._momentum, rec_id)       # a wait (M3) is read where it is kept
        try:
            r = _json.loads(path.read_text())
        except (OSError, ValueError):
            return None
        price = None
        try:
            c = self._capture_now(parse_utc(self._now()) * 1000)
            v = (c or {}).get("ctx", {}).get(r["instrument"])
            if v:
                price = (v[1], c["t_ms"])
        except Exception:                                   # noqa: BLE001 — a price never blocks a card
            price = None
        from openinterests.ideas import recommendations as recs
        now_ms = parse_utc(self._now()) * 1000
        out = {**recs.as_plan(r, now_ms, recs.events_of(self._momentum, rec_id),
                              attempt=(proposition or {}).get("intention_id")),
               #: THE PRICE SET ON ITS PAGE (M3, lot P4): its Telegram screens read the page's price, as its sheet does
               "entry": {"at": r["issued_at"]}, "recommendation": recs.priced(r, recs.events_of(self._momentum, rec_id)),
               "price": price}
        if est_testnet(proposition or {}):
            out["testnet_busy"] = self._testnet_busy(proposition) or self._not_in_service(out)
        return self._with_budget(out)

    def fermer(self) -> None:
        self._decideur.close()
        self._motifs.close()
        self._cartes.close()

    def _brise(self):
        return self._decideur.broken or self._motifs.broken or self._cartes.broken

    def demander_l_arret(self, *_a) -> None:
        """Le signal d'arrêt : la boucle finit sa lecture en cours, puis
        s'arrête entre deux appuis — jamais au milieu d'une écriture."""
        self._arret = True

    # -- la reprise ---------------------------------------------------

    def reprendre(self) -> dict:
        """La reprise du répondeur — sauf avant la première proposition.

        ABSENT N'EST PAS ILLISIBLE : au premier démarrage, aucun écrivain
        n'a encore créé `intentions.jsonl`, et il n'y a rien à reprendre.
        Le service n'est pas l'écrivain de ce registre et ne le crée pas.
        Un registre présent mais non intact, lui, fait lever la reprise :
        rien n'est rattrapé sur une chaîne qu'on ne sait pas suivre.
        """
        if registry.read(self.repondeur._intentions)["verdict"] == registry.ABSENT:
            log.info("reprise : aucune intention encore proposée, rien à "
                     "reprendre")
            return {"publiées": [], "expirées": [], "affichées": [],
                    "réarmées": [], "échecs": []}
        compte = self.repondeur.reprendre()
        log.info("reprise : %d publiées, %d expirées non publiées, "
                 "%d écrans finaux, %d réarmées, %d échecs",
                 len(compte["publiées"]), len(compte["expirées"]),
                 len(compte["affichées"]), len(compte["réarmées"]),
                 len(compte["échecs"]))
        for echec in compte["échecs"]:
            log.warning("reprise, %s : %s", echec["intention_id"],
                        echec["raison"])
        return compte

    # -- un appui --------------------------------------------------------

    def traiter(self, mise_a_jour) -> "dict | None":
        """Une mise à jour : un appui va au répondeur, le reste est ignoré.

        Rend le verdict du répondeur, ou `None` si rien n'était un appui.
        """
        if isinstance(mise_a_jour, dict) and isinstance(mise_a_jour.get("message"), dict):
            return self._commande(mise_a_jour["message"])
        appui = (mise_a_jour.get("callback_query")
                 if isinstance(mise_a_jour, dict) else None)
        if not isinstance(appui, dict):
            return None
        if isinstance(appui.get("data"), str) and appui["data"].startswith("q:"):
            #: THE WEEK'S QUESTION (pre-order review S5, design 2.6.0, AD-102): its own branch, before the `no_trader`
            #: cut (Mainnet runs with no trader), never the responder: it writes the person's `decisions.json` only
            return self._question(appui)
        from openinterests.account import request
        if request.no_trader():
            #: SANS NÉGOCIANT (bascule Testnet, lot B) : l'appui sur une carte du négociant arrêté n'écrit rien
            log.info("appui %s : aucun négociant, rien d'écrit", appui.get("id"))
            self._repondre_au_mieux(appui.get("id"), "Not recorded.")
            return None
        depart = time.monotonic()
        try:
            with self._verrou:
                verdict = self.repondeur.repondre(appui)
        except TelegramError as exc:
            #: LA PANNE DU SERVICE : rien n'a été écrit sans que le
            #: répondeur l'ait dit ; l'appui suivant relira les registres.
            log.warning("appui %s : panne Telegram — %s", appui.get("id"), exc)
            return None
        except ExecutionRefusal as exc:
            if self._brise() is not None:
                raise ArretService(
                    f"écrivain brisé : {self._brise()}") from exc
            log.error("appui %s : refus — %s", appui.get("id"), exc)
            self._repondre_au_mieux(appui.get("id"), "Not recorded.")
            return None
        except Exception as exc:                        # noqa: BLE001
            #: L'ÉCRIVAIN REMONTE L'ERREUR D'ÉCRITURE INCHANGÉE (un
            #: `OSError`, pas un refus) après s'être brisé : c'est la
            #: rupture. Tout autre imprévu remonte tel quel — le filet ne
            #: nomme que ce qu'il sait.
            if self._brise() is not None:
                raise ArretService(
                    f"écrivain brisé : {self._brise()}") from exc
            raise
        if verdict.get("affichage"):
            log.warning("appui %s : %s", appui.get("id"), verdict["affichage"])
        #: LE TEMPS TENU, PAS SUPPOSÉ. « Plusieurs secondes sans retour »
        #: (revue Vincent, 2026-09-23) ne se corrige pas sans la mesure :
        #: chaque appui dit combien de millisecondes il a coûté au service.
        log.info("appui %s : %s%s en %d ms", appui.get("id"),
                 verdict["verdict"],
                 f" ({verdict['condition']})" if verdict.get("condition")
                 else "", (time.monotonic() - depart) * 1000)
        return verdict

    def _commande(self, message) -> "dict | None":
        """/scan, de la personne admise dans le chat admis : la dernière passe
        datée du moteur des stratégies ; /web : le lien qui permet à son
        téléphone de décider sur le tableau de bord ; `/start <jeton>` d'un
        chat privé : ce chat lié au compte du jeton, et sa réponse de liaison
        à ce chat seul. Tout autre message est ignoré."""
        texte = message.get("text")
        auteur = (message.get("from") or {}).get("id")
        chat = (message.get("chat") or {}).get("id")
        if isinstance(texte, str) and DEMARRER.fullmatch(texte):
            #: LIER UN CHAT (repérage, story 7.4, AD-11) : AVANT le filtre de l'approbateur et du chat admis, une seule
            #: branche, qui n'appelle que `bind` — jamais un verbe d'approbation ; tout autre message garde ce filtre
            lie = self._lier(message, texte.split(" ", 1)[1])
            if lie is None:
                return None
            from openinterests.spotting import texts as spot_texts
            compte, ident = lie
            try:
                #: `tg.linked` (COPY.md §1), la réponse de la commande, au chat lié seul
                self._transport.send_message(self._jeton, ident, spot_texts.linked(compte), html=True)
            except TelegramError as exc:
                log.warning("/start : message de liaison impossible — %s", exc)
            log.info("/start : chat lié au compte %s", spot_texts.short(compte))
            return {"verdict": "linked"}
        if (auteur != self._approbateur or chat != self._chat or not isinstance(texte, str)
                or not texte.strip()):
            return None
        verbe = texte.split()[0].split("@")[0]
        if verbe == "/web":
            return self._lien_web()
        if verbe != "/scan":
            return None
        #: LA DERNIÈRE PASSE DU MOTEUR QUI A JUGÉ UNE STRATÉGIE EN SERVICE (mandat unité de temps §5, lot 6) : les
        #: scans de la détection Momentum sont retirés
        from openinterests.ideas import recommendations as recs
        from openinterests.notify import momentum_texts as mb_telegram
        from openinterests.simulation.model import parse_utc
        dernier = recs.last_pass(self._momentum)
        try:
            self._transport.send_message(self._jeton, self._chat,
                                         mb_telegram.pass_reply(dernier, parse_utc(self._now()) * 1000), html=True)
        except TelegramError as exc:
            log.warning("/scan : réponse impossible — %s", exc)
            return None
        log.info("/scan : %s", dernier["close"] if dernier else "aucune passe")
        return {"verdict": "scan"}

    def _lier(self, message, jeton_lien) -> "tuple | None":
        """`/start <jeton>` D'UN CHAT PRIVÉ (AD-11) : le compte dont le lien est en attente lié à ce chat
        (`spotting.link.bind`, écrit DANS ce compte) ; `(compte, chat)`, ou None : un jeton inconnu, déjà servi ou
        expiré, un chat qui n'est pas privé — rien de lié. Une panne ne s'arrête jamais au service."""
        from openinterests.spotting import link
        chat = message.get("chat") or {}
        ident = chat.get("id")
        if chat.get("type") != "private" or type(ident) is not int:
            return None
        try:
            compte = link.bind(self._momentum, jeton_lien, ident, self._now_ms(),
                               username=(message.get("from") or {}).get("username"))
        except Exception:                               # noqa: BLE001 — un lien raté ne s'arrête jamais au service
            log.exception("/start : liaison non faite")
            return None
        if compte is None:
            log.info("/start : aucun lien en attente pour ce jeton")
            return None
        return compte, ident

    def noter_le_bot(self) -> "str | None":
        """AU DÉMARRAGE (AD-11) : le nom du bot, lu par `getMe`, écrit dans `<racine>/spotting/bot.json` pour le lien de
        la page Notifications ; sans réponse, rien d'écrit (la page n'offre alors aucun lien), le service démarre."""
        from openinterests.spotting import link
        try:
            nom = (self._transport.get_me(self._jeton) or {}).get("username")
            return nom if link.note_bot(self._momentum, nom) else None
        except Exception as exc:                        # noqa: BLE001 — jamais un départ empêché
            log.warning("getMe : nom du bot non lu — %s", type(exc).__name__)
            return None

    def _lien_web(self) -> dict:
        """THE PAIRING LINK, sent to the approver's own chat only: one use,
        ten minutes; opening it on the phone lets it decide on the dashboard."""
        from openinterests.simulation.telegram_text import _b, esc
        if not self._dashboard_url:
            texte = esc("The dashboard's address is not configured: no link can be made.")
        else:
            lien = f"{self._dashboard_url.rstrip('/')}/pair.html#{self.web.sessions.issue_code()}"
            texte = (_b("Decide on the dashboard") + "\n"
                     + esc("Open this link on your phone, within 10 minutes, once: it lets "
                           f"that phone Approve, Confirm and Reject {_pre()}orders there.")
                     + f'\n\n<a href="{esc(lien)}">Sign in on this phone ›</a>')
        try:
            self._transport.send_message(self._jeton, self._chat, texte, html=True)
        except TelegramError as exc:
            log.warning("/web : réponse impossible — %s", exc)
            return None
        log.info("/web : lien d'appairage envoyé")
        return {"verdict": "web"}

    def _now_ms(self) -> int:
        """The service's clock (`FORMAT_UTC`, the registers' form) in milliseconds."""
        return int(datetime.strptime(self._now(), FORMAT_UTC).replace(tzinfo=timezone.utc).timestamp() * 1000)

    def _person_dir(self):
        """`<momentum>/<network>/coach/<person>/` of `deploy/person.json`'s person, or None without one (AD-102)."""
        from pathlib import Path
        from openinterests.coach import person
        from openinterests.execution import network
        name = person.read().get("person")
        return Path(self._momentum) / network.current() / person.COACH / name if name else None

    def _question(self, appui) -> dict:
        """A PRESS ON THE WEEK'S QUESTION (AD-102), under the presses' lock, every error caught: logged, « Not
        recorded. » answered at best. Its identity checked by `coach.question.press` itself."""
        from openinterests.coach import question
        appui_id = appui.get("id")
        try:
            with self._verrou:
                verdict = question.press(
                    appui, person_dir=self._person_dir(), approver=self._approbateur, chat=self._chat,
                    now_ms=self._now_ms(),
                    edit=lambda mid, texte, clavier: self._transport.edit_message_text(
                        self._jeton, self._chat, mid, texte, html=True, reply_markup=clavier),
                    answer=lambda texte: self._transport.answer_callback_query(self._jeton, appui_id, texte),
                    remove=lambda mid: self._transport.edit_message_reply_markup(self._jeton, self._chat, mid))
        except Exception:                               # noqa: BLE001 — a question's press never stops the service
            log.exception("appui %s : question non traitée", appui_id)
            try:
                self._repondre_au_mieux(appui_id, "Not recorded.")
            except Exception:                           # noqa: BLE001 — at best (adversarial review of 83c0e558)
                log.warning("appui %s : réponse impossible", appui_id)
            return {"verdict": "question failed"}
        (log.warning if verdict.get("edit") else log.info)(
            "appui %s : question, %s%s", appui_id, verdict.get("verdict"),
            f" (edit {verdict['edit']})" if verdict.get("edit") else "")
        return verdict

    def _since(self) -> None:
        """« from » becomes « since » (AD-102) once the night applied the answer, looked at every `SINCE_EVERY_MS`
        (a night late or failed: the next pass sees it), after the presses a read returned, caught whole: never the
        unit stopped."""
        from openinterests.coach import question
        try:
            now_ms = self._now_ms()
            last = getattr(self, "_since_at", None)
            if last is not None and 0 <= now_ms - last < SINCE_EVERY_MS:
                return
            self._since_at = now_ms
            folder = self._person_dir()
            if folder is None:
                return
            #: THE PRESSES' LOCK TO READ AND TO MARK ONLY, never across Telegram's calls (the web's pages wait on it)
            question.since_edits(
                folder, now_ms=now_ms, log=log.warning, lock=self._verrou,
                edit=lambda mid, texte, clavier: self._transport.edit_message_text(
                    self._jeton, self._chat, mid, texte, html=True, reply_markup=clavier))
        except Exception:                               # noqa: BLE001
            log.exception("question : passe « since » non faite")

    def _repondre_au_mieux(self, appui_id, texte) -> None:
        if not isinstance(appui_id, str) or not appui_id:
            return
        try:
            self._transport.answer_callback_query(self._jeton, appui_id, texte)
        except TelegramError as exc:
            log.warning("appui %s : réponse impossible — %s", appui_id, exc)

    # -- la boucle -------------------------------------------------------

    def tour(self) -> int:
        """Une lecture en long polling, et les appuis qu'elle rend, traités
        dans l'ordre, puis la passe « since » (jamais avant les appuis lus).
        Rend le nombre de mises à jour lues."""
        try:
            lues = self._transport.lire_appuis(self._jeton, offset=self.offset)
        except TelegramError as exc:
            log.warning("lecture des appuis : panne Telegram — %s", exc)
            if self._pause is not None:
                self._pause(PAUSE_PANNE_S)
            return 0
        for mise_a_jour in lues:
            identifiant = (mise_a_jour.get("update_id")
                           if isinstance(mise_a_jour, dict) else None)
            if isinstance(identifiant, int) and not isinstance(identifiant, bool):
                self.offset = identifiant + 1
            self.traiter(mise_a_jour)
            if self._arret:
                break
        if not self._arret:
            self._since()
        return len(lues)

    def demarrer(self) -> dict:
        """LE DÉMARRAGE (plan A2, lot L2) : aucun départ sur des fichiers personnels laissés à la racine nue, puis la
        reprise SOUS LE COMPTE CONFIGURÉ — avant tout tour Telegram, elle réécrit les cartes ouvertes avec le plan et le
        risque de leur compte."""
        from openinterests.account import request
        from openinterests.account import files as account_files
        account_files.refuse_bare_layout(self._momentum)
        if request.no_trader():
            #: SANS NÉGOCIANT (bascule Testnet, lot B ; revue adverse Codex de 1be88f76) : ses cartes ne sont ni
            #: republiées ni réarmées — un appui n'y écrirait qu'une approbation que personne n'exécute
            log.info("reprise : aucun négociant, aucune carte reprise")
            return {"publiées": [], "expirées": [], "affichées": [], "réarmées": [], "échecs": []}
        with account_files.account(account_files.configured(self._momentum)):
            return self.reprendre()

    def executer(self, *, signaux=(signal.SIGTERM, signal.SIGINT)) -> int:
        """Reprendre, puis boucler jusqu'au signal d'arrêt.

        Rend 0 sur un arrêt demandé, 1 sur une rupture — et l'unité systemd
        lit ce code : un service qui meurt sur une rupture ne se relance
        pas en silence.
        """
        for s in signaux:
            signal.signal(s, self.demander_l_arret)
        from openinterests.account import files as account_files
        try:
            self.demarrer()
            log.info("service prêt — lecture des appuis")
            self.noter_le_bot()
            if self._web_port:
                from openinterests.app import web_decide
                web_decide.serve(self.web, self._web_port)
            if getattr(self.web, "trading", None):
                #: SIGNED TRADING SERVED: ITS JOURNAL RECONCILED EVERY HOUR, page closed, read only (lot L8)
                from openinterests.orders import journal
                journal.hourly(self._momentum, self.web.trading.net)
            while not self._arret:
                #: UNE PRESSION TELEGRAM N'A PAS DE REQUÊTE : le compte configuré, celui du négociant (lot L2)
                with account_files.account(account_files.configured(self._momentum)):
                    self.tour()
        except (ArretService, ExecutionRefusal, account_files.BareLayout) as exc:
            #: UNE RUPTURE, OU UNE REPRISE IMPOSSIBLE : le service meurt en
            #: le disant, et l'unité systemd le laisse en échec.
            log.critical("arrêt : %s", exc)
            return 1
        except Exception as exc:                        # noqa: BLE001
            log.critical("imprévu : %s: %s", type(exc).__name__, exc)
            raise
        finally:
            self.fermer()
        log.info("arrêt demandé — service arrêté proprement")
        return 0
