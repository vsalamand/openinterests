"""DECIDING ON THE WEB — Approve, Confirm and Reject on the plan's page (Vincent, 2026-10-04).

« Je veux Approve, Confirm et Reject directement sur le web. Telegram demeure
une autre interface sur la même décision. Garde les deux appuis explicites,
l'état partagé, l'absence de double ordre et les verrous de campagne. Le
Mainnet reste hors de ce mandat. »

- ONE DECISION, TWO INTERFACES. A web press IS a press of the approval
  service's own responder (`Repondeur.repondre`), under the service's lock,
  on the plan's Telegram card — opened silently first if it was not. The same
  two presses (Approve, then Confirm), the same registries, the same
  refusals; the Telegram card follows every web press, and a press begun on
  one interface can be finished on the other.
- NO DOUBLE ORDER. The decision is written once (`decisions.jsonl`); the
  trader alone consumes it and sends one order per approved intention; the
  campaign's GO and breaker stay its locks. Nothing here sends an order.
- ONLY VINCENT'S PHONE. `/web`, from the approver's own Telegram chat, sends a
  one-time link (10 minutes); opening it pairs the phone: a random session
  token in an HttpOnly, SameSite=Strict cookie, kept hashed on the VPS for 30
  days. Every press also carries a header a foreign page cannot add without a
  preflight this API never answers.
- MAINNET IS OUT. A proposal that is not a Testnet order (a recommendation)
  is never approvable here; its page says why no order can be sent.

The HTTP side (`serve`) listens on 127.0.0.1 only; the dashboard's own
server forwards `/api/` to it (`scripts/machine/dashboard_server.py`).
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import secrets
import threading
import time
import uuid
from contextlib import contextmanager
from decimal import Decimal
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

log = logging.getLogger(__name__)
D = Decimal

COOKIE = "oi_session"
HEADER = "X-OI-Decide"
SESSION_DAYS = 30
CODE_S = 600
SESSIONS = "web-sessions.json"
GESTURES = {"approve": "a", "confirm": "c", "reject": "r"}
#: THE TESTNET PRICE MAY NOT STRAY FROM MAINNET'S BY MORE (the trader's own bound).
DIVERGENCE = D("0.01")


def press_lock():
    """THE ONE LOCK of the approval service's presses, Telegram's and the
    web's: the web's thread lives here, outside L4, and every entry into the
    responder takes this lock — L4 never runs twice at once."""
    return threading.RLock()


# -- the paired phones ------------------------------------------------------------------

class Sessions:
    """One-time pairing codes (in memory) and the sessions they open (on
    disk, hashed). A token is never written, logged or returned twice."""

    def __init__(self, path, *, clock=time.time):
        self.path, self.clock = Path(path), clock
        self._codes, self._lock, self._failures = {}, threading.Lock(), []

    def _load(self) -> dict:
        try:
            return json.loads(self.path.read_text())
        except (OSError, ValueError):
            return {}

    def _save(self, doc) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(doc))
        os.chmod(tmp, 0o600)
        os.replace(tmp, self.path)

    @staticmethod
    def _hash(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def issue_code(self) -> str:
        code = secrets.token_urlsafe(9)
        with self._lock:
            now = self.clock()
            self._codes = {c: t for c, t in self._codes.items() if t > now}
            self._codes[code] = now + CODE_S
        return code

    def pair(self, code) -> "str | None":
        """The new session's token for a valid code, used once; None else —
        and after ten failures in a minute, None for every code."""
        with self._lock:
            now = self.clock()
            self._failures = [t for t in self._failures if now - t < 60]
            if len(self._failures) >= 10:
                return None
            if not isinstance(code, str) or self._codes.pop(code, 0) <= now:
                self._failures.append(now)
                return None
            token = secrets.token_urlsafe(32)
            doc = {h: s for h, s in self._load().items() if s["expires"] > now}
            doc[self._hash(token)] = {"created": int(now), "expires": int(now + SESSION_DAYS * 86400)}
            self._save(doc)
            return token

    def valid(self, token) -> bool:
        if not isinstance(token, str) or not token:
            return False
        s = self._load().get(self._hash(token))
        return bool(s) and s["expires"] > self.clock()


# -- the desk: the plan's decision, read and pressed ---------------------------------------

class _Muted:
    """The transport, as a web press sees it: the press's own answer is kept
    for the page instead of a Telegram toast; a card opened for it arrives
    without a notification; every edit reaches the Telegram card."""

    def __init__(self, inner):
        self.inner, self.answers = inner, []

    def answer_callback_query(self, jeton, appui_id, texte, *, alert=False):
        self.answers.append(texte)
        return {"ok": True}

    def send_message(self, *a, **k):
        return self.inner.send_message(*a, **dict(k, silent=True))

    def send_photo(self, *a, **k):
        return self.inner.send_photo(*a, **dict(k, silent=True))

    def __getattr__(self, name):
        return getattr(self.inner, name)


class Desk:
    """The web's view of a plan's decision and its three presses, over the
    approval service (`service`): its responder, registries, prices."""

    def __init__(self, service, sessions: Sessions):
        self.service, self.sessions = service, sessions

    # -- reading ------------------------------------------------------------------------

    def _plan(self, plan_id):
        from . import record
        try:
            return record.Store(self.service._momentum).load(plan_id)
        except (OSError, ValueError, KeyError):
            return None

    def _proposal(self, f):
        from ..machine.l4 import registry
        approval = f.get("approval") or {}
        ident = approval.get("intention_id")
        lines = registry.read(self.service.repondeur._intentions).get("lines", ())
        return next((l for l in lines if l.get("event") == "proposée"
                     and l.get("intention_id") == ident), None)

    def _decided(self, ident):
        from ..machine.l4 import registry
        path = Path(self.service.repondeur._intentions).with_name("decisions.jsonl")
        for l in reversed(registry.read(path).get("lines", ())):
            if l.get("intention_id") == ident and l.get("event") in ("approuvée", "refusée"):
                return l
        return None

    def testnet_refusal(self, f, proposition) -> "str | None":
        """Why Testnet would refuse this order now — the trader's own reasons
        that can be read without a key: the campaign, a trade already active,
        the contract on Testnet, its price against the plan's levels and
        against Mainnet's (Vincent, 2026-10-04: « affiche clairement pourquoi
        Testnet refuse l'exécution »)."""
        from . import testnet as tn
        s = self.service
        busy = s._testnet_busy(proposition)
        if busy:
            return busy
        try:
            got = s._prix_testnet(f["instrument"])
        except Exception:                                   # noqa: BLE001
            return "Testnet could not be read"
        if got is None:
            return f"{f['instrument']} is not listed on Testnet"
        mainnet = s._prix(f["instrument"])
        return tn.why_no_trade(plan=f, mark=got[0], positions=[], open_orders=[],
                               undetermined=False, in_flight=[], listed=True,
                               mainnet=None if mainnet is None else mainnet[0],
                               divergence=DIVERGENCE)

    def _recommendation_reason(self, f, proposition) -> str:
        """Why a recommendation sends no order NOW: a contract absent from Testnet
        first (lasting), then the trader's state, then the reason it was proposed
        with (CRV, 2026-10-05: sealed « the campaign is not open », still shown
        once the campaign had reopened)."""
        s = self.service
        try:
            listed = s._prix_testnet(f["instrument"]) is not None
        except Exception:                                   # noqa: BLE001
            listed = True
        if not listed:
            return f"{f['instrument']} is not listed on Testnet"
        return s._testnet_busy(proposition) or tg.no_order_reason(proposition)

    def _testnet_price_refusal(self, f) -> "str | None":
        """Testnet's own price against the plan's levels, said plainly."""
        from . import testnet as tn
        s = self.service
        try:
            got = s._prix_testnet(f["instrument"])
        except Exception:                                   # noqa: BLE001
            return None
        if got is None:
            return None
        mainnet = s._prix(f["instrument"])
        return tn.why_no_trade(plan=f, mark=got[0], positions=[], open_orders=[],
                               undetermined=False, in_flight=[], listed=True,
                               mainnet=None if mainnet is None else mainnet[0],
                               divergence=DIVERGENCE)

    def state(self, plan_id) -> dict:
        """What the plan's page shows in its decision panel, read now."""
        from . import testnet as tn
        from . import telegram as tg
        from ..machine.l4.rendering import refus_d_entree
        s = self.service
        f = self._plan(plan_id)
        if f is None or not f.get("entry_window"):
            return {"panel": "none"}
        out = {"plan_id": plan_id, "coin": f["instrument"],
               "number": (f.get("approval") or {}).get("number")}
        if f["execution"]["state"] == "declared":
            return {**out, "panel": "filled", "say": "Filled — the position is followed below."}
        proposition = self._proposal(f)
        if proposition is None:
            return {**out, "panel": "not_proposed", "say": "Not proposed yet."}
        ident = proposition["intention_id"]
        done = self._decided(ident)
        if done is not None:
            return {**out, "panel": "approved" if done["event"] == "approuvée" else "rejected",
                    "at": done.get("at") or done.get("decided_at")}
        if f["status"] == "closed" or f["entry_window"]["state"] in tg.CLOSED_WHY:
            return {**out, "panel": "closed", "say": tg.approval_refusal(f, None) or "Closed."}
        if not tn.is_testnet(proposition):
            #: THE REASON NOW, not the one written when it was proposed (BRENTOIL,
            #: proposed while the campaign was closed, 2026-10-04).
            if ":" in f["instrument"]:
                now = ("builder-deployed markets (« xyz: ») are not executed on Testnet yet; "
                       "the plan stays a recommendation")
            else:
                now = self._recommendation_reason(f, proposition)
            return {**out, "panel": "recommendation",
                    "say": f"Recommendation only — no order can be sent: {now}.",
                    "testnet": self._testnet_price_refusal(f)}
        prix = s.repondeur._prix_de(proposition)
        fenetre = s._fenetre(proposition)
        testnet = self.testnet_refusal(f, proposition)
        refusal = (f"Testnet refuses this order now: {testnet}." if testnet
                   else refus_d_entree(proposition, prix=prix, fenetre=fenetre))
        pending = (proposition["nonce"], s._approbateur) in s.repondeur._premiers
        preview = None
        if prix is not None:
            n = tg.numbers(f, price=prix)
            preview = {"price": tg.price_text(n["price"], tg.plan_decimals(f)),
                       "lines": tg.trade_lines(f, n, network=None)}
        return {**out, "panel": "confirming" if pending else "to_decide",
                "refusal": refusal,
                "preview": preview, "until": f["signal_expires_at"]}

    # -- pressing -----------------------------------------------------------------------

    @contextmanager
    def _muted(self):
        r = self.service.repondeur
        muted = _Muted(r._transport)
        saved = (r._transport, r._emetteur._transport)
        r._transport = r._emetteur._transport = muted
        try:
            yield muted
        finally:
            r._transport, r._emetteur._transport = saved

    def _card(self, proposition, muted) -> "int | None":
        """The plan's Telegram card, opened now — without a notification — if
        it was not: every web press lands on it, so Telegram shows it too."""
        from ..machine.l4 import registry
        from ..machine.l4.cards import cartes_ouvertes
        s = self.service
        ident = proposition["intention_id"]
        card = cartes_ouvertes(registry.read(s._cartes.path)).get(ident)
        if card is not None:
            return card
        s.repondeur.repondre(self._appui(proposition, "o", proposition["message_id"]))
        return cartes_ouvertes(registry.read(s._cartes.path)).get(ident)

    def _appui(self, proposition, geste, message_id) -> dict:
        s = self.service
        return {"id": f"web-{uuid.uuid4().hex}", "from": {"id": s._approbateur},
                "message": {"chat": {"id": s._chat}, "message_id": message_id},
                "data": f"{geste}:{proposition['nonce']}"}

    def press(self, plan_id, gesture) -> dict:
        """One press, as on the Telegram card; the page's new state with it."""
        from . import testnet as tn
        if gesture not in GESTURES:
            return {"ok": False, "say": "Unknown action."}
        f = self._plan(plan_id)
        proposition = self._proposal(f) if f else None
        if proposition is None:
            return {"ok": False, "say": "This plan has nothing to decide."}
        if not tn.is_testnet(proposition):
            #: MAINNET IS OUT OF THIS MANDATE, and a recommendation sends nothing.
            return {"ok": False, "say": "Recommendation only: no order can be sent from here."}
        with self.service._verrou, self._muted() as muted:
            card = self._card(proposition, muted)
            if card is None:
                return {"ok": False, "say": "The Telegram card could not be opened; nothing "
                                            "was decided.", "state": self.state(plan_id)}
            verdict = self.service.repondeur.repondre(
                self._appui(proposition, GESTURES[gesture], card))
        say = muted.answers[-1] if muted.answers else verdict.get("reponse", "")
        log.info("web %s on %s: %s", gesture, plan_id, verdict.get("verdict"))
        from ..machine.l4.approval_click import REFUSE
        return {"ok": verdict.get("verdict") != REFUSE, "verdict": verdict.get("verdict"),
                "say": say, "state": self.state(plan_id)}


# -- the HTTP side ----------------------------------------------------------------------

def _handler(desk: Desk):
    class API(BaseHTTPRequestHandler):
        server_version = "oi-web-decide"

        def log_message(self, fmt, *args):            # quiet: no request lines in the journal
            return

        def _token(self):
            jar = cookies.SimpleCookie(self.headers.get("Cookie", ""))
            return jar[COOKIE].value if COOKIE in jar else None

        def _send(self, code, body, *, set_cookie=None):
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            if set_cookie:
                self.send_header("Set-Cookie", set_cookie)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > 4096:
                return {}
            try:
                got = json.loads(self.rfile.read(n))
            except ValueError:
                return {}
            return got if isinstance(got, dict) else {}

        def do_GET(self):
            url = urlparse(self.path)
            if url.path != "/api/state":
                return self._send(404, {"say": "Not found."})
            plan = (parse_qs(url.query).get("plan") or [""])[0]
            signed = desk.sessions.valid(self._token())
            try:
                with desk.service._verrou:
                    state = desk.state(plan)
            except Exception as exc:                        # noqa: BLE001
                log.exception("web state %s", plan)
                return self._send(500, {"say": f"State unreadable ({type(exc).__name__})."})
            return self._send(200, {**state, "signed_in": signed})

        def do_POST(self):
            url = urlparse(self.path)
            if self.headers.get(HEADER) != "1":
                return self._send(403, {"say": "Refused."})
            body = self._body()
            if url.path == "/api/pair":
                token = desk.sessions.pair(body.get("code"))
                if token is None:
                    return self._send(403, {"say": "This link is no longer valid: send /web "
                                                   "to the bot for a new one."})
                cookie = (f"{COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/; "
                          f"Max-Age={SESSION_DAYS * 86400}")
                return self._send(200, {"say": "This phone can now decide on the dashboard."},
                                  set_cookie=cookie)
            if not url.path.startswith("/api/") or url.path[5:] not in GESTURES:
                return self._send(404, {"say": "Not found."})
            if not desk.sessions.valid(self._token()):
                return self._send(401, {"say": "Sign in first: send /web to the bot."})
            try:
                out = desk.press(str(body.get("plan") or ""), url.path[5:])
            except Exception as exc:                        # noqa: BLE001
                log.exception("web press %s", url.path)
                return self._send(500, {"say": f"Nothing decided: {type(exc).__name__}."})
            return self._send(200, out)
    return API


def serve(desk: Desk, port: int) -> ThreadingHTTPServer:
    """The API on 127.0.0.1:`port`, in a daemon thread."""
    server = ThreadingHTTPServer(("127.0.0.1", port), _handler(desk))
    threading.Thread(target=server.serve_forever, name="web-decide", daemon=True).start()
    log.info("web decisions on 127.0.0.1:%s", port)
    return server
