#!/usr/bin/env python3
"""THE DASHBOARD'S SERVER — its static pages, and `/api/` forwarded to the
approval service's web desk (Vincent, 2026-10-04: Approve, Confirm and
Reject on the plan's page).

    python3 scripts/machine/dashboard_server.py --directory SITE --port 8787 --api 8789

Listens on 127.0.0.1 only: the SSH tunnel brings it to Vincent's phone. It
holds no key and no secret: it forwards a request's session cookie and its
press header to the desk (127.0.0.1:API), and the desk's answer back —
nothing else. The desk unreachable, the page says so and Telegram still
decides.
"""
from __future__ import annotations

import argparse
import base64
import email.utils
import gzip
import hashlib
import ipaddress
import os
import re
import functools
import http.client
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

#: `Origin` and `Sec-Fetch-Site` too: the sign-in's POSTs come from our own pages only (plan A5, lot L1, §4.3); and the
#: account a page was drawn for, which the desk compares with the session's (lot L3)
FORWARDED = ("Cookie", "Content-Type", "X-OI-Decide", "Origin", "Sec-Fetch-Site", "X-OI-Account",
             #: WHAT CADDY SET, PASSED ON (the asset page's `profile=1`, honoured from this machine only: through this
             #: server every request would else look local — `web_decide.from_machine`); AND WHETHER THE CLIENT TAKES
             #: GZIP: the asset page answers its kept gzip itself, compressed once (Fable's decision of 2026-11-24)
             "X-Forwarded-For", "Accept-Encoding")
#: the desk's CORS answer too: a prepared action is read by the signer's origin alone (trading plan, lot L1), its own
#: agent registered by it with the session's cookie (security review 2026-11-18, I3); a page that signs, its policy
RETURNED = ("Content-Type", "Set-Cookie", "Cache-Control", "Access-Control-Allow-Origin", "Access-Control-Allow-Credentials",
            "Vary", "Content-Security-Policy", "Content-Encoding", "Retry-After")
#: THE CLIENT, PASSED ON TO THE DESK (its limits per client, `openinterests.account.limits`): the one address this server
#: names (`_client`) in place of the X-Forwarded-For relayed above, never what the request sent alone — the desk believes
#: it because its peer is this server; none for a request of this machine itself
CLIENT = "X-Forwarded-For"
#: THE PAGES TRAVEL COMPRESSED (Vincent, 2026-11-04: « le poids des pages »): Markets weighs 805 KB and an asset's page
#: 720 KB, almost all of it JSON text gzip divides by about ten — compressed when the browser accepts it, above 1 KB
COMPRESSED = (".html", ".js", ".css", ".json", ".svg")
COMPRESS_ABOVE = 1024
#: A STATIC PAGE COMPRESSED ONCE PER VERSION: `{path: ((mtime_ns, size), gzipped)}`, the last few
_GZIPPED: dict = {}
#: THE ACCOUNT MODE (plan A2, lot L3; `openinterests.account.request`, which this server, importing nothing of ours,
#: names again): « single », the default, serves every page as before; in « session » mode the minute's pages of the
#: account — rendered for the trader's — are served to the trader's account's session only, as the desk judges it
MODE_ENV, SESSION = "OI_ACCOUNT_MODE", "session"
#: THIS SERVER'S MODE, SAID ON EVERY REQUEST IT FORWARDS: the desk and the editor refuse one in another mode than theirs
MODE_HEADER = "X-OI-Account-Mode"
#: WHERE THE DESK SAYS WHETHER THE MINUTE'S ACCOUNT PAGES ARE THIS REQUEST'S: 204 they are, 401 or 403 they are not
PAGES_PATH = "/api/account/pages"
#: WHAT ANYONE IS SERVED IN « SESSION » MODE — DENY BY DEFAULT: judged on the file the server would send, its path
#: under the site once resolved (`_site_file`), never on the address as asked (security review of 93c136a0: `//`, `.`,
#: `..`, an escaped letter or slash, a letter's case reached Portfolio past a pattern). Public: the style, the script and
#: the search palette's markets, which carry no account. Every page the minute renders is the trader's account's — its
#: chip and menu on each, its positions, follows and trades on some (Codex adversarial review of 6a673f63) —; and every
#: other file (a scan, a chart…). EXCEPT THE COMMON PAGES (plan A3, lot 2): Markets, Search, Ideas and Library, rendered
#: once for nobody, their account's part asked by the page — the render's list (`pages.COMMON_FILES`), compared by a test
PUBLIC = re.compile(r"oi\.css|oi\.js|oi-wallet\.js|lwc\.js|markets/index\.html|search\.html|search\.json|watchlist/index\.html"
                    r"|watchlist/library/index\.html|home/index\.html")
#: ON EVERY RESPONSE, IN EVERY MODE (plan A5, lot L1, §4.3): no page of ours framed by another site — Strategies' sheet
#: is a frame of our own origin —, no plug-in, no other base nor form target; no type guessed by the browser, our
#: address given to another site as its origin only, and none of the device's features the app never uses (framing 91,
#: lot 6: the wallets are the browser's own, injected — no camera, no payment, no USB)
FRAMING = (("Content-Security-Policy", "frame-ancestors 'self'; object-src 'none'; base-uri 'self'; form-action 'self'"),
           ("X-Frame-Options", "SAMEORIGIN"),
           ("X-Content-Type-Options", "nosniff"),
           ("Referrer-Policy", "strict-origin-when-cross-origin"),
           ("Permissions-Policy", "accelerometer=(), camera=(), display-capture=(), geolocation=(), gyroscope=(), "
                                  "hid=(), magnetometer=(), microphone=(), midi=(), payment=(), serial=(), usb=()"))
#: THE SCRIPTS' POLICY, ENFORCED ON EVERY PAGE (framing 91, lot 6; reported only until then): our files, our inline
#: scripts by their hash, our reads, our images — the list `app.page_scripts` writes (this server importing nothing of
#: ours), compared with the code by tests/test_pages_policy.py. The pages that sign carry the desk's own (`app.policy.strict`,
#: with the signer's frame): sent as the desk says it, this one then left out
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "page_scripts.json"), encoding="utf-8") as _f:
    SCRIPTS = json.load(_f)
_INLINE = re.compile(rb"<script[^>]*>(.*?)</script>", re.S | re.I)
#: A FILE'S POLICY, COMPUTED ONCE PER VERSION: `{path: ((mtime_ns, size), policy)}`, the last few
_POLICIES: dict = {}


#: A PATH OF OUR OWN SITE (`app.policy._PATH`): one « / », then never a second nor a backslash, printable ASCII only
_PATH = re.compile(r"/(?![/\\])[!-\[\]-~]*")


def _ours(body: bytes) -> bool:
    """A script carrying the render's data (`app.policy.ours`, read again here): exactly our words around it — the
    head known by its SHA-256 and length, the tail by itself —, the data between them its shape's kind: any JSON
    document, or a JSON string that is a path of our own site (a redirect: never another site's)."""
    for s in SCRIPTS["shapes"]:
        n, tail = s["head_length"], s["tail"].encode()
        if len(body) > n + len(tail) and body.endswith(tail) and hashlib.sha256(body[:n]).hexdigest() == s["head_sha256"]:
            try:
                got = json.loads(body[n:len(body) - len(tail)])
            except ValueError:
                return False
            return s["data"] == "json" or (s["data"] == "path" and isinstance(got, str)
                                           and _PATH.fullmatch(got) is not None)
    return False


def _sha(body: bytes) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(body).digest()).decode() + "'"


def page_policy(page: "bytes | None") -> str:
    """A page's scripts policy (`app.policy.scripts`): the listed hashes, and those of its data scripts that are ours."""
    hashes = set(SCRIPTS["hashes"])
    hashes |= {_sha(body) for body in _INLINE.findall(page or b"") if _ours(body)}
    return (f"script-src 'self' 'unsafe-hashes' {' '.join(sorted(hashes))}; connect-src {SCRIPTS['connect']}; "
            f"img-src {SCRIPTS['img']}")


def _file_policy(path: str) -> "str | None":
    """The policy of a page of the site, by its file; None for anything but an HTML file."""
    if not path.endswith(".html"):
        return None
    try:
        st = os.stat(path)
        key = (st.st_mtime_ns, st.st_size)
        got = _POLICIES.get(path)
        if got is None or got[0] != key:
            with open(path, "rb") as f:
                got = (key, page_policy(f.read()))
            if len(_POLICIES) > 256:
                _POLICIES.clear()
            _POLICIES[path] = got
        return got[1]
    except OSError:
        return None


def _mode() -> str:
    """« single » (unset, the default) or « session »; any other value is refused — never read as one of them (Codex
    adversarial review of 337dc5fb: `sessions` served every page as « single » while the desk refused to start)."""
    got = os.environ.get(MODE_ENV) or "single"
    if got not in ("single", SESSION):
        raise ValueError(f"{MODE_ENV}={got!r}: single or {SESSION} only")
    return got


def _session_mode() -> bool:
    return _mode() == SESSION


def _ip(text):
    try:
        ip = ipaddress.ip_address(text.strip()) if isinstance(text, str) else None
    except ValueError:
        return None
    return ip.ipv4_mapped if getattr(ip, "ipv4_mapped", None) else ip


def _client(handler) -> "str | None":
    """THE CLIENT'S ADDRESS, as `openinterests.account.limits.forwarded` names it (this server imports nothing of ours;
    compared by tests/test_account_signin_limits.py): the peer's — or, ONLY WHEN THE PEER IS LOOPBACK (Caddy, on this
    machine), the last X-Forwarded-For entry, the address Caddy saw. A header alone is never believed. Without it,
    the desk would see this server's loopback address for every user: one client, everyone refused at the first flood.
    NONE — nothing passed on — for a request of this machine itself (a loopback peer, no X-Forwarded-For: the SSH
    tunnel, a check): the desk then sees the same (`web_decide.from_machine`), whom the profiler answers."""
    peer = _ip(handler.client_address[0])
    if peer is None:
        return str(handler.client_address[0])
    if peer.is_loopback:
        sent = handler.headers.get_all(CLIENT)
        if not sent:
            return None
        peer = _ip(",".join(sent).split(",")[-1]) or peer
    return str(peer)


#: THE FORMER ADDRESSES (until 2026-10-12, Telegram's older links): a market and a trade were under the first
#: strategy's name; a trade is now /trade/<n> (its number is one for all strategies); a market has no page any more
#: (Vincent, 2026-10-16): its former address leads to Markets
_FORMER = re.compile(r"^/momentum-breakout/([a-z0-9-]+)(?:/trade/(\d+)(?:/orders/(\d+))?)?/?(?:[?#].*)?$")
#: A MARKET'S PAGE AND ITS FORMER FILE (until 2026-10-16), whatever an earlier render left there
_MARKET = re.compile(r"^/(?:market/[A-Za-z0-9-]+(?:/(?:index\.html)?)?|market-[^/]+\.html)(?:[?#].*)?$")
#: AN ASSET'S PAGE (manual trade process mandate, revision 6, §0quinquies.7): rendered on demand by the desk
_ASSET = re.compile(r"^/asset/([a-z0-9-]+)/?(?:\?(.*))?$")
#: AN ASSET'S ADDRESS AS ANYONE MAY WRITE IT: its canonical spelling redirected to (`_asset_spelling`)
_ASSET_ANY = re.compile(r"^/asset/([^/?#]+)/?(?:\?(.*))?$")
#: THE ACCOUNT'S PAGES RENDERED NOW BY THE DESK, FOR THE REQUEST'S ACCOUNT: Risk and Set my risk (Vincent, 2026-11-10:
#: the Profile saved shows at once); Settings (beta Mainnet mandate, amendment 3.3 point 5: every account's, by its
#: session) — each address and the page the desk is asked (`profile_page.now`, its `which`)
_NOW = re.compile(r"^/(portfolio/risk/set|portfolio/risk|portfolio/settings)/(?:index\.html)?(?:\?(.*))?$")
_WHICH = {"portfolio/risk/set": "set", "portfolio/risk": "risk", "portfolio/settings": "settings"}
#: THEIR FILES, AS THE SERVER RESOLVES A REQUEST (`_site_file`; Codex adversarial review of 9ee46678): any other
#: spelling of these addresses — an escaped letter, a doubled slash, a dotted segment — is the same page, the desk's
_NOW_FILES = {f"{folder}/index.html": folder for folder in _WHICH}
#: PORTFOLIO, ITS JOURNAL AND THE TRADE PAGES IN « SESSION » MODE (Testnet switch, lot P2; amendment 3.3 point 5): the
#: trader's session the minute's file, as before; any other account's own, rendered now by the desk for the request's
#: session (`ACCOUNT_PAGE_PATH`) — judged on the file the server resolves (`_site_file`), there or not
ACCOUNT_PAGE_PATH = "/api/page/account"
_BY_SESSION = re.compile(r"portfolio(/journal)?(?:/index\.html)?|trade/(\d+(?:-[a-z0-9-]+)?)(?:/orders/\d+)?(?:/index\.html)?")


#: NOTIFICATIONS' FILE (Testnet switch, lot B): the minute's, the trader's, for the trader's session; without a trader,
#: the operator's rendered now by the strategy editor (`strategies.notifications_page.for_session`)
NOTIFICATIONS_FILE = "profile/notifications/index.html"


def by_session(site_file: str) -> "str | None":
    """The desk's address of an account page another account than the trader's gets its own of, or None."""
    m = _BY_SESSION.fullmatch(site_file.lower())
    if m is None:
        return None
    return ACCOUNT_PAGE_PATH + (f"?which=trade&trade={m.group(2)}" if m.group(2)
                                else "?which=journal" if m.group(1) else "?which=portfolio")
#: STRATEGIES' PAGES, RENDERED NOW BY THE STRATEGY EDITOR (lot 4 review: a copy saved, an archive, a restore were
#: missing until the minute's render): the library, a strategy's page, its Builder, its copy's — never the former
#: Builder (`/watchlist/<id>/edit/`) nor the generic pages (`edit`, `preview`). NEVER IDEAS (`/watchlist/`, Strategies ›
#: Ideas mandate §3.1): the minute's render, whose process reads the orders' register as Markets and the asset do
#: A STUCK EDITOR NEVER HOLDS A PAGE (lot 4 review): past this, the minute's file
STRATEGY_PAGE_TIMEOUT_S = 2.5
#: A PAGE THE DESK DOES NOT ANSWER (its restart, about 20 s on Mainnet on 2026-11-25) IS ASKED AGAIN BY ITSELF THIS OFTEN
RESTART_RETRY_S = 3
#: A STRATEGY'S PAGE, ITS BUILDER, ITS COPY'S, BY THE FILE THE SERVER WOULD SEND (`translate_path`, the server's own
#: resolution) — never by whether that file is there, which would say whether one existed: in « session » mode never
#: served from the minute's file (plan A6, lot 10) — the library, everybody's, and a former Builder are not
_STRATEGY_FILE = re.compile(r"watchlist/(?!(?:edit|preview|library)(?:/|$))[^/]+(?:/(?:simple|duplicate))?(?:/index\.html)?",
                            re.I)


def _strategy_address(handler) -> bool:
    """Whether a request is for a strategy's page, its Builder or its copy's: judged on the path the server resolves
    and serves (the coordinator's security finding on 1600495c: a normalisation of its own judged `../watchlist/<id>/`
    no strategy's while the server served its file)."""
    rel = os.path.relpath(handler.translate_path(handler.path), handler.directory).replace(os.sep, "/")
    return bool(_STRATEGY_FILE.fullmatch(rel))
#: AND AN ADDRESS'S PUBLIC PROFILE (`/watchlist/by/<address>/`, UX-B1 mockup 13): the editor's alone, no minute's file
_STRATEGY_PAGE = re.compile(r"^/watchlist/(?:(?!edit/|preview/)[a-z0-9-]+/(?:(?:simple|duplicate)/)?|by/[^/?#]+/)"
                            r"(?:index\.html)?(?:[?#].*)?$")
#: PORTFOLIO'S PAGES (Portfolio mandate rev. 3 §1.1): the former pages' exact addresses. `/watchlist/` is the
#: Strategies library again (framing 61, lot 4): it no longer moves to the Playbook — and the Playbook, Portfolio's tab no
#: more, is Library filtered on Followed (Strategies › Ideas mandate §4; `strategies.library.FOLLOWED`)
_MOVED = {"/positions.html": "/portfolio/", "/journal.html": "/portfolio/journal/",
          "/performance.html": "/portfolio/journal/", "/profile/capital": "/portfolio/risk/",
          "/profile/capital/": "/portfolio/risk/", "/profile/capital/index.html": "/portfolio/risk/",
          #: THE PLAYBOOK, LIBRARY'S « FOLLOWED » SINCE: the Home, the Watchlist out of the interface (lot H1)
          **dict.fromkeys(("/portfolio/playbook", "/portfolio/playbook/", "/portfolio/playbook/index.html"), "/home/")}


def former_address(path: str):
    """A former address → its object's address now, or None."""
    moved = _MOVED.get(re.split(r"[?#]", path, maxsplit=1)[0])
    if moved:
        return moved
    if _MARKET.match(path):
        return MARKETS
    m = _FORMER.match(path)
    if m is None:
        return None
    coin, n, oid = m.groups()
    if n is None:
        return MARKETS
    return f"/trade/{n}" + (f"/orders/{oid}" if oid else "")


#: THE WATCHLIST'S FORMER ADDRESSES (until 2026-11-18; Vincent, on `/strategies/`: « tu n'as pas mis à jour l'url de la
#: page watchlist »): every page of the section — Ideas, Library, a strategy's page, its Builder, its copy's — was under
#: `/strategies/`; a bookmark, a Telegram link, a tab left open lead to the same page under `/watchlist/`, the query kept.
#: The API (`/api/strategies/…`) does not move
FORMER_SECTION, SECTION = "strategies", "/watchlist/"
#: THE WATCHLIST OUT OF THE INTERFACE (lot H1; `openinterests-reviews/81-trading-intelligence/RETRAIT-SURFACES.md`: Library,
#: Builder, Follow and the public profiles removed from the interface, their code, data and the strategy editor's service
#: kept): every page under `/watchlist/` — and under its former `/strategies/` — answers 301 to the Home, judged before
#: the relay to the strategy editor; `/api/strategies/…` untouched
GONE_SECTIONS, HOME = ("watchlist", FORMER_SECTION), "/home/"
#: MARKETS' FORMER ADDRESSES (until 2026-11-18; Vincent, on `/index.html`: « tu pourras renommer ça en /markets »):
#: Markets' former file `screener.html` — Telegram's older links — leads to Markets at its address, the query kept. THE
#: SITE'S ROOT AND ITS `index.html` LEAD TO THE HOME (lot H1: Home · Markets · Portfolio). Files, judged whole
FORMER_PAGES, MARKETS = ("screener.html",), "/markets/"
ROOT_PAGES = (".", "index.html")


def former_section(handler) -> "str | None":
    """A FORMER ADDRESS → its address now, or None: the root → the Home; `screener.html` → Markets, its query kept; any
    page of the Watchlist (or its former `/strategies/`) → the Home. Judged on the path the server resolves
    (`translate_path`: doubled, dotted or climbing segments, an escaped letter or slash, the letters' case — any spelling
    reaching the former folder or file), the Watchlist's by its prefix alone, before any file, account or strategy is
    looked up: the same answer whether a strategy exists or not, whoever asks (plan A6, lot 10) — and never a file an
    earlier render left there. The query escaped again: no address writes a header of its own."""
    from urllib.parse import quote
    resolved = handler.translate_path(handler.path)
    rel = os.path.relpath(resolved, handler.directory).replace(os.sep, "/")
    query = handler.path.split("#", 1)[0].partition("?")[2]
    query = f"?{quote(query, safe='=&;%+,/:@!$*()~-._')}" if query else ""
    if rel.lower() in ROOT_PAGES:
        return HOME
    if rel.lower() in FORMER_PAGES:
        return MARKETS + query
    head, _, _rest = rel.partition("/")
    if head.lower() in GONE_SECTIONS:
        return HOME
    return None


class Handler(SimpleHTTPRequestHandler):
    api_port = 8789
    #: AN ACCOUNT'S PAGE IS NEVER KEPT BY THE BROWSER (« no-store » on every account route, mandate §4.1)
    _no_store = False
    #: THE STRATEGY EDITOR'S PROCESS, when its port is given (`--strategies`): its own API
    strategies_port = None

    def log_message(self, fmt, *args):
        return

    def _relayed(self, names) -> dict:
        """EVERY VALUE OF EACH HEADER NAMED, never its first only (Codex adversarial review of 77cb55b1: two session
        cookies reached the desk as one): the cookies joined as one Cookie header, any other header's values by a comma
        — two Origins are never one."""
        got = {k: self.headers.get_all(k) for k in names}
        return {k: ("; " if k == "Cookie" else ", ").join(v) for k, v in got.items() if v}

    def _restarting(self) -> None:
        """A PAGE ASKED WHILE THE DESK DOES NOT ANSWER (Mainnet, 2026-11-25 14:27:35Z: the approval service restarting,
        about 20 s, the asset's page `GET /asset/btc/?from=1` got the API's raw JSON as a whole page): a page — never
        JSON — that asks for itself again in a few seconds, its address and query kept; « 503 » with `Retry-After`,
        never kept by the browser."""
        data = (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
                f'<meta name="viewport" content="width=device-width,initial-scale=1">'
                f'<meta http-equiv="refresh" content="{RESTART_RETRY_S}"><title>OpenInterests</title>'
                f'<link rel="stylesheet" href="/oi.css"></head><body><main aria-busy="true">'
                f'<p>Reconnecting…</p></main></body></html>').encode()
        self.send_response(503)
        for k, v in (("Content-Type", "text/html; charset=utf-8"), ("Cache-Control", "no-store"),
                     ("Retry-After", str(RESTART_RETRY_S)), ("Content-Length", str(len(data)))):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _forward(self, method, fallback=None, page=False):
        n = int(self.headers.get("Content-Length") or 0)
        #: A VIEW'S OR THE BANNER'S READS OF ITS ACCOUNT, AS ITS BROWSER GOT THEM (trading plan, lot L5), the review's
        #: candles its page read: a megabyte
        live = self.path.split("?")[0] in ("/api/asset/view", "/api/orders/nostop", "/api/asset/review")
        body = self.rfile.read(n) if 0 < n <= (1 << 20 if live else 4096) else None
        port = (self.strategies_port if self.strategies_port and self.path.startswith("/api/strategies")
                else self.api_port)
        try:
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=120 if port == self.strategies_port else 20)
            c.request(method, self.path, body=body,
                      headers={**self._relayed(FORWARDED), MODE_HEADER: _mode(),
                               **({CLIENT: client} if (client := _client(self)) else {})})
            r = c.getresponse()
            data, status = r.read(), r.status
            headers = [(k, r.getheader(k)) for k in RETURNED if r.getheader(k)]
        except OSError:
            if fallback is not None:
                #: THE DESK DOWN, THE MINUTE'S RENDER OF THE PAGE STILL SERVED (Risk, Set my risk)
                self.path = fallback
                return super().do_GET()
            if page:
                return self._restarting()
            data = json.dumps({"say": "The strategy editor is not running." if port == self.strategies_port
                               else "Decisions here are unavailable now — Telegram still works."}).encode()
            #: NEVER KEPT BY THE BROWSER, as every answer of the desk (plan A3, §7)
            status, headers = 502, [("Content-Type", "application/json"), ("Cache-Control", "no-store")]
        kind = dict(headers).get("Content-Type") or ""
        already = dict(headers).get("Content-Encoding")
        if not dict(headers).get("Content-Security-Policy"):            # the desk's own, on a page that signs
            self._page(data, kind, already)
        if not already and self._gzip_accepted() and len(data) > COMPRESS_ABOVE and ("json" in kind or "text/" in kind
                                                                                      or "javascript" in kind):
            data = gzip.compress(data, 5)
            headers = headers + [("Content-Encoding", "gzip"), ("Vary", "Accept-Encoding")]
        self.send_response(status)
        for k, v in headers:
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self._send_body(data)

    def _send_body(self, data: bytes) -> None:
        """THE ANSWER'S BYTES, TO A BROWSER THAT MAY HAVE LEFT (Mainnet, 2026-11-25 14:54:01: a visitor gone mid-forward,
        `BrokenPipeError` printed as a traceback among the real errors): gone, nothing to send — the connection closed,
        nothing printed."""
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def _strategy_page(self, path=None, served=(200, 404, 410)) -> bool:
        """The editor's answer for a page of Strategies, sent — its page, or its 410 / 404 that sends on (a strategy
        deleted, an archived one's Builder: never the minute's old file); False to serve the minute's file only when the
        editor cannot answer (unreachable, slow past `STRATEGY_PAGE_TIMEOUT_S`, or failing). `path`, the page asked
        (the request's own by default); `served`, the statuses relayed."""
        from urllib.parse import quote
        try:
            c = http.client.HTTPConnection("127.0.0.1", self.strategies_port, timeout=STRATEGY_PAGE_TIMEOUT_S)
            #: WITH THE REQUEST'S SESSION (plan A2, lot L3): the editor renders the page for its account
            c.request("GET", "/api/strategies/page?path=" + quote(path or re.split(r"[?#]", self.path, maxsplit=1)[0]),
                      headers={**self._relayed(("Cookie",)), MODE_HEADER: _mode()})
            r = c.getresponse()
            data = r.read()
        except (OSError, http.client.HTTPException):
            return False
        #: ONLY A PAGE IS RELAYED (lot 4 review: an editor of before, still running while the dashboard restarts, answers
        #: this path a JSON 404 — never shown raw): anything but HTML, the minute's file
        if r.status not in served or not (r.getheader("Content-Type") or "").startswith("text/html"):
            return False
        self._page(data)
        if self._gzip_accepted() and len(data) > COMPRESS_ABOVE:
            data, extra = gzip.compress(data, 5), [("Content-Encoding", "gzip"), ("Vary", "Accept-Encoding")]
        else:
            extra = []
        self.send_response(r.status)
        #: ITS CACHE AS THE EDITOR SAYS IT (plan A3, §7): « no-store » for a strategy's page, an account's
        cache = [("Cache-Control", r.getheader("Cache-Control"))] if r.getheader("Cache-Control") else []
        for k, v in [("Content-Type", "text/html; charset=utf-8")] + cache + extra:
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        return True

    def _site_file(self) -> str:
        """THE FILE THIS REQUEST WOULD BE SENT, under the site, in ONE canonical form: the base class's own resolution
        (`translate_path`: the query and the fragment dropped, escapes undone, empty, `.` and `..` segments dropped), a
        folder its index.html — and the file a symbolic link reaches, as the base class opens it (Codex adversarial
        review of 2232b3cb); one outside the site reads `../…`, never a public name."""
        p = self.translate_path(self.path)
        if os.path.isdir(p):
            p = os.path.join(p, "index.html")
        real, base = os.path.realpath(p), os.path.realpath(self.directory)
        return os.path.relpath(real, base).replace(os.sep, "/")

    def _account_page_refused(self, own=None) -> bool:
        """IN « SESSION » MODE, A MINUTE'S ACCOUNT PAGE IS SERVED TO ITS ACCOUNT ONLY (plan A2, lot L3): the desk judges
        the request's session (`PAGES_PATH`); refused — its 401 or 403, or 503 when the desk cannot say — the refusal
        is sent and True returned. Never a page without the desk's 204. `own`: the desk's address of the page another
        account gets its own of (`by_session`), sent in place of the 403."""
        try:
            c = http.client.HTTPConnection("127.0.0.1", self.api_port, timeout=20)
            c.request("GET", PAGES_PATH,
                      headers={**self._relayed(("Cookie",)), MODE_HEADER: _mode()})
            r = c.getresponse()
            r.read()
            status = r.status
        except (OSError, http.client.HTTPException):
            status = 503
        if status == 204:
            return False
        if status == 403 and own is not None:
            #: ANOTHER ACCOUNT'S OWN PAGE (Testnet switch, lot P2), the desk judging its session again
            self.path = own
            self._forward("GET", page=True)
            return True
        #: NOTIFICATIONS BY SESSION (Testnet switch, lot B): without a trader, the operator's rendered now by the strategy
        #: editor, its page alone relayed — the editor refusing (with a trader, another account), down or failing, the
        #: refusal below, as before
        if (status == 403 and self.strategies_port and self._site_file().lower() == NOTIFICATIONS_FILE
                and self._strategy_page("/profile/notifications/", served=(200,))):
            return True
        status = status if status in (401, 403) else 503
        #: FOR WANT OF A SESSION, THE PAGE'S FRAME AND THE CONNECT WINDOW (plan A5, lots L3 and L4; mockup UX-B1 22): the
        #: render's `connect.html` (`ui.connect_page`, this server importing nothing of ours) — arrived by a link from
        #: another site, the cookie was not sent: its script asks, and the same address comes back
        data = f"<!doctype html><title>{status}</title><p>Not available.".encode()
        if status == 401:
            try:
                with open(os.path.join(self.directory, "connect.html"), "rb") as f:
                    data = f.read()
            except OSError:
                data = b'<!doctype html><html data-oi-arrive><base href="/"><title>401</title><script src="oi.js"></script>'
        self._page(data)
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        return True

    def _asset_spelling(self) -> bool:
        """AN ASSET'S ADDRESS IN ANOTHER SPELLING LEADS TO ITS PAGE (the whole-product review of 2026-11-21: `/asset/BTC/`
        and `/asset/xyz:nvda/` answered the Connect window of an account's page): its canonical address — `ui.slug`'s
        rule, this server importing nothing of ours: lower case, every other run of characters a « - » — by a permanent
        redirect, its query kept; the canonical one itself, untouched."""
        m = _ASSET_ANY.match(self.path)
        if m is None:
            return False
        canonical = re.sub(r"[^a-z0-9]+", "-", m.group(1).lower()).strip("-")
        target = f"/asset/{canonical}/" + (f"?{m.group(2)}" if m.group(2) else "")
        if not canonical or _ASSET.match(self.path) and m.group(1) == canonical:
            return False
        self.send_response(301)
        self.send_header("Location", target)
        self.send_header("Content-Length", "0")
        self.end_headers()
        return True

    def _moved_section(self) -> bool:
        """The Watchlist's or Markets' former address answered by its permanent redirect (`former_section`), or False."""
        now = former_section(self)
        if now is None:
            return False
        self.send_response(301)
        self.send_header("Location", now)
        self.send_header("Content-Length", "0")
        self.end_headers()
        return True

    def list_directory(self, path):
        """A FOLDER IS NEVER LISTED (lot 4 review: « Directory listing for /strategies/gone-copy/ »): without its
        index.html, 404."""
        self.send_error(404, "File not found")
        return None

    def _gzip_accepted(self) -> bool:
        return "gzip" in (self.headers.get("Accept-Encoding") or "").lower()

    def _static_gzipped(self) -> bool:
        """A static page sent compressed, or False to let the base class send it as it is (absent, small, a
        directory listing, a client that does not accept gzip). Revalidation kept: unchanged since → 304."""
        if not self._gzip_accepted():
            return False
        path = self.translate_path(self.path)
        if os.path.isdir(path):
            path = os.path.join(path, "index.html")
        if not path.endswith(COMPRESSED) or not os.path.isfile(path):
            return False
        st = os.stat(path)
        if st.st_size <= COMPRESS_ABOVE:
            return False
        self._policy = _file_policy(path)
        since = self.headers.get("If-Modified-Since")
        if since:
            try:
                if int(st.st_mtime) <= email.utils.parsedate_to_datetime(since).timestamp():
                    self.send_response(304)
                    self.end_headers()
                    return True
            except (TypeError, ValueError, IndexError, OverflowError):
                pass
        key = (st.st_mtime_ns, st.st_size)
        got = _GZIPPED.get(path)
        if got is None or got[0] != key:
            with open(path, "rb") as f:
                got = (key, gzip.compress(f.read(), 6))
            if len(_GZIPPED) > 64:
                _GZIPPED.clear()
            _GZIPPED[path] = got
        self.send_response(200)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Encoding", "gzip")
        self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(got[1])))
        self.send_header("Last-Modified", self.date_time_string(st.st_mtime))
        self.end_headers()
        self.wfile.write(got[1])
        return True

    def send_header(self, keyword, value):
        if keyword.lower() == "cache-control":
            self._cache_said = True
        if keyword.lower() == "content-security-policy":
            self._enforced = True
        return super().send_header(keyword, value)

    def end_headers(self):
        #: EVERY PAGE REVALIDATED (Vincent, 2026-10-10: the list showed states of an older copy):
        #: the pages are re-rendered each minute, so a browser asks again each visit — a 304 when unchanged; NEVER OVER
        #: A CACHE ALREADY SAID (plan A3, §7: the editor's « no-store » for a strategy's page)
        if not self.path.startswith("/api/") and not getattr(self, "_cache_said", False):
            self.send_header("Cache-Control", "no-store" if self._no_store else "no-cache")
        enforced = getattr(self, "_enforced", False)
        for k, v in FRAMING:
            self.send_header(k, v)
        if not enforced:
            self.send_header("Content-Security-Policy", getattr(self, "_policy", None) or page_policy(None))
        self._cache_said = self._enforced = False
        self._policy = None
        super().end_headers()

    def _page(self, data: bytes, kind: str = "text/html", encoding: "str | None" = None) -> None:
        """THE PAGE ABOUT TO BE SENT: its scripts policy, from its own bytes (an HTML answer only)."""
        if "text/html" in (kind or ""):
            if encoding == "gzip":
                try:
                    data = gzip.decompress(data)
                except (OSError, EOFError):
                    data = b""
            self._policy = page_policy(data)

    def send_head(self):
        """A FILE OF THE SITE: its policy computed from it (`_file_policy`), then sent as the base class sends it."""
        path = self.translate_path(self.path)
        if os.path.isdir(path):
            path = os.path.join(path, "index.html")
        self._policy = _file_policy(path)
        return super().send_head()

    def do_GET(self):
        if self.path.startswith("/api/"):
            return self._forward("GET")
        if self._asset_spelling():
            return None
        m = _ASSET.match(self.path)
        if m:
            self.path = f"/api/page/asset?slug={m.group(1)}" + (f"&{m.group(2)}" if m.group(2) else "")
            return self._forward("GET", page=True)      # a page: never the API's JSON while the desk restarts
        m = _NOW.match(self.path)
        #: ITS LETTERS' CASE ASIDE (Codex adversarial review of 6610e835: a case-insensitive file system serves
        #: `/PORTFOLIO/SETTINGS/` the minute's file)
        folder, query = (m.group(1), m.group(2)) if m else (_NOW_FILES.get(self._site_file().lower()), None)
        if folder is not None:
            if m is None:
                query = self.path.split("#", 1)[0].partition("?")[2] or None
            #: THE MINUTE'S FILE, WHEN THE DESK IS DOWN, ONLY IN « SINGLE » MODE: in « session » mode no one judges whose
            static = None if _session_mode() else f"/{folder}/"
            self.path = f"/api/page/risk?which={_WHICH[folder]}" + (f"&{query}" if query else "")
            return self._forward("GET", fallback=static, page=True)
        #: THE WATCHLIST'S OR MARKETS' FORMER ADDRESS, BEFORE ANY LOOKUP (its strategy's page, the minute's file, the
        #: account)
        if self._moved_section():
            return None
        if self.strategies_port and _STRATEGY_PAGE.match(self.path) and self._strategy_page():
            return None
        #: A FORMER ADDRESS (Telegram's older links) leads to its object's address now — before any file left there
        now = former_address(self.path)
        if now is not None:
            self.send_response(301)
            self.send_header("Location", now)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        if _session_mode() and not self.path.startswith("/"):
            #: A TARGET WITHOUT ITS « / » (« ../x », « %2e%2e/x »): no page of ours, refused before any file is judged
            return self.send_error(400)
        if _session_mode() and not PUBLIC.fullmatch(self._site_file()):
            self._no_store = True
            if self._account_page_refused(by_session(self._site_file())):
                return None
            #: NO MINUTE'S FILE FOR A STRATEGY'S PAGE IN « SESSION » MODE, THE TRADER'S SESSION INCLUDED (plan A6, lot 10;
            #: Codex adversarial review of the lot): a strategy archived or deleted since the file was written, or its
            #: address escaped past the editor's relay, is the editor's to answer — unanswered, not available
            if _strategy_address(self):
                return self.send_error(503, "Not available")
        if self._static_gzipped():
            return None
        return super().do_GET()

    def do_HEAD(self):
        """IN « SESSION » MODE, NO HEAD (plan A2, lot L3): the base class would answer it beside the account check — an
        account page's length and date."""
        if _session_mode():
            return self.send_error(405)
        if self._moved_section():
            return None
        return super().do_HEAD()

    def do_POST(self):
        if self.path.startswith("/api/"):
            return self._forward("POST")
        self.send_error(405)


def main(argv=None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--directory", required=True)
    a.add_argument("--port", type=int, default=8787)
    a.add_argument("--api", type=int, default=8789)
    a.add_argument("--strategies", type=int, default=None)
    args = a.parse_args(argv)
    _mode()                                             # an unknown account mode: no start
    Handler.api_port = args.api
    Handler.strategies_port = args.strategies
    Server(("127.0.0.1", args.port), functools.partial(Handler, directory=args.directory)).serve_forever()
    return 0


class Server(ThreadingHTTPServer):
    """A BURST OF CONNECTIONS QUEUED, NEVER REFUSED (the simulated load, 2026-11-20: `socketserver`'s backlog of five
    refused pages pressing together — on Linux, retried one second later, then three)."""
    request_queue_size = 128


if __name__ == "__main__":
    raise SystemExit(main())
