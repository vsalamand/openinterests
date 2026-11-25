"""THE TRADER'S JOURNEY ON TESTNET, IN GOOGLE CHROME, BY THE PAGE ITSELF (Testnet session of 2026-11-23: the owner's
gestures found defects a scene did not). The product served on its public name, driven by clicks on its own controls as
a trader makes them, on the dedicated Testnet account D2 alone, within the signed GO: Testnet only, D2 only, at most
20 $ of notional per order — computed AFTER any change (a limit moved keeps its risk and grows its size) —, at least
10 $ per order (Hyperliquid's minimum, a Reduce's part and its rest included), every price within 3 % of the mid.

First, (0) « H4 noop probe » (framing 65, H4 — Hyperliquid's real answers to a noop, « Invalidate Pending Nonce »):
three noops signed by THIS BROWSER'S TRADING KEY THROUGH THE PRODUCT'S OWN SIGNER (the page's frame, asked by message as
the page asks it — the key never leaves it) and sent to Hyperliquid TESTNET'S exchange: a fresh nonce, the same nonce
again, a fresh nonce whose `expiresAfter` has passed; each answer kept verbatim (HTTP status and body) in the report.
Only a noop, ever: no order, no exposure. Then on AVAX: (1) Market buy, its Risk, Stop and Target computed from the live
mid for a notional of 12–18 $ — aimed at 22 $ (21–24 $) when the Reduce follows, THE REDUCE'S OWN ALLOWANCE (Vincent,
2026-11-25, REDUCE_ALLOWANCE): its part and its rest each ≥ 10 $, checked on the ticket before its press; when it
cannot fit under the Profile's maximum risk, said before anything is sent, the Reduce left unproven and the entry made
in the 12–18 $ band —; EVERY TICKET'S RISK AT MOST 90 % OF THE PROFILE'S MAXIMUM THE RISK SHEET STATES, the stop brought
nearer when needed, never under 1 % from the entry (RISK_SHARE, STOP_FLOOR); (2) Move
stop, then Move target; (3) Reduce 50 %, its part and its rest checked again ≥ 10 $ before its press; (4) Close
position → Confirm; (5) Limit buy ~1 % under the mid, Modify its price (its notional after the change ≤ 20 $, the Risk
chosen for it), Cancel; (6) Market buy, the tab closed right after « Place order », opened again 30 s later, then
whatever is held closed. After each gesture: the time from the press to the page's final message (its toast), the
page's state against Hyperliquid's read directly (public `info`: `clearinghouseState`, `frontendOpenOrders` — reads
only), the 5 s criterion of the exits (Close, Reduce, Cancel), never relaxed; a verdict. The account flat with no order
at the end, else said loudly — nothing is ever sent to flatten it beyond the gestures above. A report:
`~/.cache/openinterests/trials/reports/journey-<UTC>.{json,txt}`.

ITS PROFILE IS ITS OWN (`OI_JOURNEY_PROFILE`, default `~/.cache/openinterests/trials/journey-profile`): Chrome's
persistent profile, its extensions allowed — the wallet is installed there once —; the session's cookie and this
browser's trading key (the signer's storage) are kept there between runs. The first run is headed
(`OI_JOURNEY_HEADED=1`): the page not signed in, or trading not enabled for D2, it waits up to 10 minutes for the human
to sign in with their wallet and press « Enable trading », then goes on. Signed in as any other account: it stops before
anything is sent.

Run by hand, never by the CI (`testpaths` is `tests/`; this module reads the public names and sends real Testnet
orders), from the repository's root. The first run:
    OI_JOURNEY_APP=https://testnet.openinterests.trade OI_JOURNEY_GO=1 OI_JOURNEY_HEADED=1 \\
        nice -n 19 ~/.cache/openinterests/venv312/bin/python -m pytest scripts/signer/testnet_journey.py \\
        -k testnet_journey -q -s -p no:cacheprovider
Later runs: the same, `OI_JOURNEY_HEADED=1` kept while the wallet's extension must run (the page's watch closes a
session whose wallet is not announced, `app/wallet.py`). Without `OI_JOURNEY_GO=1`, nothing is sent: skipped.

ITS PROOF WITHOUT ANY ORDER (`OI_JOURNEY_DRY=1`): the same journey, the same code, against the stack the Testnet scene
serves locally (`tests/test_orders_enable_journey.stack`: the shipped dashboard's server in « session » mode, the desk's
real routes, the product's signer on its own origin) over Hyperliquid's double — the fake wallet signing in and
« Enable trading » pressed by a double of the human, through the same wait:
    OI_JOURNEY_DRY=1 PYTHONPATH=src:. nice -n 19 ~/.cache/openinterests/venv312/bin/python -m pytest \\
        scripts/signer/testnet_journey.py -k dry -q -s -p no:cacheprovider
"""
from __future__ import annotations

import base64
import datetime
import json
import os
import re
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
from decimal import ROUND_DOWN, ROUND_HALF_EVEN, Decimal as D
from pathlib import Path
from urllib.parse import urlsplit

import pytest

#: THE ONE ACCOUNT THIS JOURNEY TRADES (the GO: « D2 only ») — never read from the environment
D2 = "0x2442F08b7f62113Bc6e93CBDE5F058306a1Fd338"
COIN = "AVAX"
INFO = "https://api.hyperliquid-testnet.xyz/info"
#: THE GO'S BOUNDS: at most 20 $ of notional per order, at least Hyperliquid's 10 $, prices within 3 % of the mid; the
#: notional this journey aims at, inside them
CAP_USD, MIN_USD, BAND = D("20"), D("10"), D("0.03")
AIM = (D("12"), D("18"))
#: THE REDUCE'S OWN ALLOWANCE — the entry of the position the Reduce acts on (gesture 1, when 3 follows), and it alone:
#: aimed at 22 $, within 21–24 $, at most 24 $, so that 50 % and its rest are each ≥ 10 $ with room for the mid's move;
#: every other order keeps the GO's 20 $ and AIM
REDUCE_CAP_USD, REDUCE_AIM, REDUCE_TO = D("24"), (D("21"), D("24")), D("22")
#: THE RISK NEVER ABOVE THE PROFILE'S MAXIMUM AS THE PAGE STATES IT (Vincent's journey of 2026-11-25 08:56, 081181d1:
#: the Reduce's 22 $ entry asked $0.51, the sheet said « Max $0.50 », the whole journey stopped): every ticket's risk at
#: most RISK_SHARE of the maximum the Risk sheet carries (`#oirk[data-max]`), read on each fill — never a constant —, the
#: stop brought nearer the entry when the notional aimed needs more; never nearer than STOP_FLOOR — the journey's own:
#: the product asks only a stop under the entry (`orders/manual.build`), and the Reduce's position must outlive a
#: minute of the mid's noise
RISK_SHARE, STOP_FLOOR = D("0.9"), D("0.01")
REDUCE_ALLOWANCE = ("24 $ for the Reduce gesture's entry alone, so that its 5 s is measured for real — Vincent, "
                    "2026-11-25: « Ok go et fais tout ce dont tu as besoin… » (relayed by the convergence's coordinator)")
#: THE GESTURES JUDGED ON THE 5 S CRITERION (never relaxed), from the press to the page's final message: the exits and
#: the moves of a position's stop and Target (Vincent, 2026-11-23: « il exclut actuellement les déplacements de stop
#: et de Target »)
EXITS, EXIT_S = ("close", "reduce", "cancel", "move"), 5.0
#: WHAT A RUN PROVES, GUARANTEE BY GUARANTEE (Vincent, 2026-11-23: « Distingue aussi les gestes sautés des garanties
#: réellement éprouvées »): each is proven only when every gesture it needs passed; a skipped or absent one leaves it
#: unproven, and a run with any unproven guarantee is PARTIAL — never a full qualification
GUARANTEES = (
    ("Hyperliquid's real answers to a noop — fresh nonce, same nonce again, expired — observed verbatim (H4)", ("0",)),
    ("an immediate entry is placed with its stop and Target, the page as Hyperliquid holds it", ("1",)),
    ("a position's stop moves within 5 s, said as it is", ("2a",)),
    ("a position's Target moves within 5 s, said as it is", ("2b",)),
    ("a reduce is done within 5 s", ("3",)),
    ("a close is done within 5 s, the account flat after it", ("4",)),
    ("a limit is placed with its stop and Target", ("5a",)),
    ("a limit's change ends with the new order, never half-way", ("5b",)),
    ("a limit's cancel is done within 5 s", ("5c",)),
    ("an entry interrupted by a closed tab leaves nothing unconfirmed", ("6a",)),
)

#: WHAT NO GESTURE OF THIS JOURNEY CAN PROVE — said in every report, never counted
NOT_COVERED = ("the 5 s of an exit whose answer is lost: the lost answer itself is never provoked (the noop's real "
               "answers are observed by gesture 0, not the path that uses them)",)


def proven(gestures) -> list:
    """`[{guarantee, status, gestures}]`: proven when each gesture it needs PASSED; failed when one FAILED; else
    unproven (skipped, or never reached)."""
    by = {g["n"]: g for g in gestures}
    out = []
    for text, ns in GUARANTEES:
        v = [by.get(n, {}).get("verdict") for n in ns]
        out.append({"guarantee": text, "gestures": list(ns),
                    "status": "failed" if "FAIL" in v else "proven" if all(x == "PASS" for x in v) else "unproven",
                    "why": "; ".join(f"{n}: {by[n]['skipped']}" for n in ns if by.get(n, {}).get("skipped"))
                    or ("never reached" if any(x is None for x in v) else "")})
    return out
#: HOW LONG A HUMAN IS WAITED FOR, AND A PAGE'S FINAL MESSAGE
HUMAN_S, SAID_S = 600, int(os.environ.get("OI_JOURNEY_SAID_S") or 60)

APP = os.environ.get("OI_JOURNEY_APP")
PROFILE = Path(os.environ.get("OI_JOURNEY_PROFILE") or "~/.cache/openinterests/trials/journey-profile").expanduser()
REPORTS = Path("~/.cache/openinterests/trials/reports").expanduser()
GO = os.environ.get("OI_JOURNEY_GO") == "1"
HEADED = os.environ.get("OI_JOURNEY_HEADED") == "1"
DRY = os.environ.get("OI_JOURNEY_DRY") == "1"
#: A READ-ONLY STAY ON THE SIGNED ASSET PAGE AFTER THE LAST GESTURE, IN SECONDS (Vincent, 2026-11-24: « vérifie une
#: capture complète sur le serveur avec une page de trading connectée ouverte »): the page left open, untouched — no
#: click, nothing sent beyond what the page itself asks —, its requests counted by path; 0, none (today's journey)
STAY_S = int(os.environ.get("OI_JOURNEY_STAY_S") or 0)
#: THE MARKET BUY BEGUN THIS LONG AFTER THE LIMIT ALONE'S PRESS (Vincent, 2026-11-24): its figure comparable with a
#: quiet minute's (6.58 s on a0abf558)
LIMIT_ALONE_GAP_S = int(os.environ.get("OI_JOURNEY_LIMIT_GAP_S") or 65)


def say(*words):
    """Said to the terminal as it happens, whatever pytest captures."""
    print("[journey]", *words, file=sys.__stderr__, flush=True)


class Stop(Exception):
    """A condition of the GO or of the account not met: nothing more is sent."""


class NoFit(Stop):
    """THE REDUCE'S ENTRY CANNOT BE MADE WITHIN ITS BOUNDS (21–24 $, its halves ≥ 10 $) AND UNDER THE PROFILE'S MAXIMUM
    RISK, seen before its press: nothing sent; the Reduce skipped as unproven, gesture 1 made in the 20 $ band (`run`)."""


# -- what the browser records: every toast as it is seen, and the last press -----------------------------------------

#: ON EVERY PAGE OF THE CONTEXT, FROM ITS FIRST BYTE (the document observed: its root is not there yet): each
#: toast (its element numbered) as it changes — waiting or said, its title, failure or not —, and the time of the
#: last click, both on the page's clock
RECORDER = r"""(() => { if (window.__oj) return; const J = window.__oj = {toasts: [], pressed: 0}; let n = 0;
  const seen = () => document.querySelectorAll('.oitoast').forEach(t => { if (!t.dataset.ojn) t.dataset.ojn = ++n;
    const b = t.querySelector('b');
    const x = {n: +t.dataset.ojn, wait: t.classList.contains('wait'), no: t.classList.contains('no'),
               title: b ? b.textContent.trim() : '', text: t.innerText.replace(/\s+/g, ' ').trim(), at: performance.now()};
    const last = J.toasts.filter(y => y.n === x.n).pop();
    if (!last || last.wait !== x.wait || last.title !== x.title || last.text !== x.text) J.toasts.push(x); });
  document.addEventListener('click', () => { J.pressed = performance.now(); }, true);
  new MutationObserver(seen).observe(document, {childList: true, subtree: true, characterData: true,
                                                                attributes: true, attributeFilter: ['class']}); })()"""

#: THE PAGE'S STATE AS SHOWN: the block (`#oiprep`) — a position (`data-kind="held"`), an order on the book
#: (`data-order`, or its « Cancel order », as `ui.LIVE_JS` knows a signed one), or the ticket —, its stop, target
#: and limit as their buttons hold them, its rows' words
SHOWN = r"""() => { const P = document.querySelector('#oiprep'), H = document.documentElement;
  if (!P) return {drawn: false, masked: H.classList.contains('oi-closed')};
  const menu = k => { const b = P.querySelector(`[data-row="${k}"] [data-menu]`); return b && b.dataset.v ? b.dataset.v : null; };
  const row = name => { for (const r of P.querySelectorAll('.hr')) { const s = r.querySelector(':scope > span');
      if (s && s.textContent.trim() === name) { const b = r.querySelector(':scope > b');
        return b ? b.innerText.replace(/\s+/g, ' ').trim() : ''; } } return null; };
  const go = P.querySelector('.go');
  return {drawn: !P.classList.contains('twait'), masked: H.classList.contains('oi-closed'),
          busy: P.getAttribute('aria-busy') === 'true', signed: P.hasAttribute('data-signed'),
          head: P.querySelector('.sumh') ? P.querySelector('.sumh').textContent.trim() : null,
          held: P.dataset.kind === 'held', order: !!(P.dataset.order || P.querySelector('[data-go="cancel-order"]')), dir: P.dataset.dir || null,
          size: P.dataset.size || null, entry: P.dataset.entry || null,
          stop: menu('stop'), target: menu('target'), limit: menu('entry'),
          size_row: row('Size'), risk_row: row('Risk'), testnet: row('Testnet price') !== null,
          go: go ? {text: go.textContent.trim(), act: go.dataset.go || null, disabled: go.disabled} : null,
          buttons: [...P.querySelectorAll('button[data-go], button[data-wz]')].map(b => (b.dataset.go || b.dataset.wz)
                                                                                        + ':' + b.textContent.trim())}; }"""

#: WHO THE PAGE IS SIGNED IN AS, AND WHETHER IT MAY TRADE: the session's address (`/api/account/me`), the chip's words,
#: the ticket's press — « Enable trading » until this browser's key is the agent recorded (`ui.LIVE_JS`, `oi-keyed`)
READY = r"""async () => { let me = null; try { me = (await (await fetch('/api/account/me', {cache: 'no-store'})).json()).address || null; }
  catch (e) {} const H = document.documentElement, chip = document.querySelector('.top .achip'), P = document.querySelector('#oiprep');
  return {me, chip: chip && !chip.hasAttribute('data-oi-connect') ? chip.textContent.trim() : null,
          connect: !!document.querySelector('[data-oi-connect]'), signed: !!(P && P.hasAttribute('data-signed')),
          drawn: !!(P && !P.classList.contains('twait')), keyed: H.classList.contains('oi-keyed'),
          enable: !!document.querySelector('#oiprep [data-go="enable"]'), masked: H.classList.contains('oi-closed'),
          place: !!document.querySelector('#oiprep[data-signed] [data-go="place"]')}; }"""


# -- figures -----------------------------------------------------------------------------------------------------------

def tick(x: D, szd: int) -> D:
    """A price as Hyperliquid takes it on a perp: at most 5 significant figures and 6 − szDecimals decimals."""
    places = max(0, min(6 - szd, 4 - x.adjusted()))
    return x.quantize(D(1).scaleb(-places), rounding=ROUND_HALF_EVEN)


def cents(x: D) -> D:
    return max(x.quantize(D("0.01"), rounding=ROUND_DOWN), D("0.01"))


def qty_of(words: "str | None") -> "D | None":
    """« 1.43 AVAX · $15 » → 1.43."""
    m = re.match(r"\s*([\d,.]+)\s+[A-Z]", words or "")
    return D(m.group(1).replace(",", "")) if m else None


def usd_of(words: "str | None") -> "D | None":
    m = re.search(r"\$([\d,.]+)", words or "")
    return D(m.group(1).replace(",", "")) if m else None


def within(px: D, mid: D) -> bool:
    return abs(px / mid - 1) <= BAND


def plain(x):
    """A report's value: decimals as strings, the rest as it is."""
    if isinstance(x, D):
        return format(x, "f")
    if isinstance(x, dict):
        return {k: plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [plain(v) for v in x]
    return x


# -- Hyperliquid, read directly -----------------------------------------------------------------------------------------

def public_read(body: dict):
    """Hyperliquid Testnet's public `info`: a read, never an action."""
    req = urllib.request.Request(INFO, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "openinterests-journey"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


def _orders(rows) -> list:
    """Every order listed, its children too when a row carries them as a list (`frontendOpenOrders`)."""
    out, seen = [], set()

    def add(o):
        if o.get("oid") in seen:
            return
        seen.add(o.get("oid"))
        t, trig = o.get("orderType") or "", bool(o.get("isTrigger"))
        kind = ("sl" if "Stop" in t else "tp" if "Take Profit" in t else "trigger") if trig else "limit"
        out.append({"coin": o.get("coin"), "oid": o.get("oid"), "kind": kind, "type": t,
                    "px": D(str(o.get("triggerPx") if trig else o.get("limitPx"))), "sz": D(str(o.get("sz") or "0")),
                    "side": o.get("side"), "reduce_only": bool(o.get("reduceOnly")),
                    "position_tpsl": bool(o.get("isPositionTpsl"))})
        for c in o.get("children") or () if isinstance(o.get("children"), list) else ():
            add(c)
    for o in rows or ():
        add(o)
    return out


def hl_state(read, user: str, coin: str = COIN) -> dict:
    ch = read({"type": "clearinghouseState", "user": user.lower()})
    rows = read({"type": "frontendOpenOrders", "user": user.lower()})
    positions = {}
    for p in (ch or {}).get("assetPositions") or ():
        q = p.get("position") or {}
        if q.get("coin") and D(str(q.get("szi") or "0")):
            positions[q["coin"]] = D(str(q["szi"]))
    every = _orders(rows)
    return {"position": positions.get(coin, D(0)), "positions": positions,
            "orders": [o for o in every if o["coin"] == coin], "all_orders": every}


def compare(page: dict, hl: dict) -> list:
    """What the page shows that Hyperliquid does not hold, and the reverse."""
    out, pos, orders = [], hl["position"], hl["orders"]
    sl, tp = [o for o in orders if o["kind"] == "sl"], [o for o in orders if o["kind"] == "tp"]
    lim = [o for o in orders if o["kind"] == "limit"]

    def trig(name, shown, held):
        if shown is None:
            return [f"page shows no {name}, Hyperliquid holds {len(held)}: {[str(o['px']) for o in held]}"] if held else []
        if len(held) != 1:
            return [f"page shows the {name} at {shown}, Hyperliquid holds {len(held)}: {[str(o['px']) for o in held]}"]
        return [] if D(shown) == held[0]["px"] else [f"{name}: page {shown}, Hyperliquid {held[0]['px']}"]

    if page.get("held"):
        if not pos:
            out.append("page shows a position, Hyperliquid holds none")
        else:
            if page.get("size") is None or abs(pos) != abs(D(page["size"])):
                out.append(f"size: page {page.get('size')}, Hyperliquid {pos}")
            if (pos > 0) != (page.get("dir") != "short"):
                out.append(f"side: page {page.get('dir')}, Hyperliquid {pos}")
        out += trig("stop", page.get("stop"), sl) + trig("target", page.get("target"), tp)
        if lim:
            out.append(f"Hyperliquid holds a limit order the page does not show: {[str(o['px']) for o in lim]}")
    elif page.get("order"):
        if pos:
            out.append(f"page shows an order on the book, Hyperliquid holds a position {pos}")
        if len(lim) != 1:
            out.append(f"page shows one order on the book, Hyperliquid holds {len(lim)} limit order(s)")
        else:
            if page.get("limit") is None or D(page["limit"]) != lim[0]["px"]:
                out.append(f"limit: page {page.get('limit')}, Hyperliquid {lim[0]['px']}")
            if qty_of(page.get("size_row")) != lim[0]["sz"]:
                out.append(f"size: page {page.get('size_row')}, Hyperliquid {lim[0]['sz']}")
        out += trig("stop", page.get("stop"), sl) + trig("target", page.get("target"), tp)
    else:
        if pos:
            out.append(f"page shows the ticket (flat), Hyperliquid holds a position {pos}")
        if orders:
            out.append(f"page shows the ticket (flat), Hyperliquid holds {len(orders)} order(s): "
                       f"{[(o['kind'], str(o['px'])) for o in orders]}")
    return out


# -- H4: Hyperliquid's real answers to a noop -----------------------------------------------------------------------

#: THE ONE ACTION THE PROBE EVER SIGNS AND SENDS: Hyperliquid's « Invalidate Pending Nonce » (exchange endpoint) — it
#: « does not do anything (no operation), but causes the nonce to be marked as used »: no order, no exposure
NOOP = {"type": "noop"}
#: WHERE IT IS SENT: Hyperliquid TESTNET's exchange, written here — never read from the environment
EXCHANGE = "https://api.hyperliquid-testnet.xyz/exchange"
#: THE ONE ANSWER HYPERLIQUID DOCUMENTS (exchange endpoint, « Invalidate Pending Nonce », 200: OK)
DOCUMENTED_OK = {"status": "ok", "response": {"type": "default"}}
#: CASE 3's `expiresAfter`: this far ahead when signed (the signer refuses one already past), the send made this long
#: after it has passed — room for a clock behind Hyperliquid's
EXPIRES_SOON_MS, PAST_BY_MS = 3_000, 5_000
_PAYLOAD_KEYS = {"action", "nonce", "signature", "vaultAddress", "expiresAfter"}


def _ms() -> int:
    return int(time.time() * 1000)


def only_noop(payload) -> dict:
    """The payload, if it is a noop and nothing else — else `Stop`: the probe never sends anything but a noop."""
    if not isinstance(payload, dict) or set(payload) != _PAYLOAD_KEYS or payload["action"] != NOOP \
            or payload["vaultAddress"] is not None or not isinstance(payload["nonce"], int) \
            or not isinstance(payload["expiresAfter"], int) or not isinstance(payload["signature"], dict):
        raise Stop("the probe sends a noop and nothing else: refused, nothing sent")
    return payload


def noop_payload(nonce: int, expires_after: int, signature: dict) -> dict:
    return only_noop({"action": dict(NOOP), "nonce": int(nonce), "signature": signature, "vaultAddress": None,
                      "expiresAfter": int(expires_after)})


def _body(raw: bytes) -> dict:
    """A body as received: its text when it is UTF-8, else its bytes in base64 — never altered."""
    try:
        return {"body": raw.decode("utf-8")}
    except UnicodeDecodeError:
        return {"body": None, "body_base64": base64.b64encode(raw).decode()}


def _read(r, status) -> dict:
    """The status first, then every byte received — a body cut short kept as far as it came, the cut said."""
    import http.client
    try:
        return {"http": status, **_body(r.read())}
    except http.client.IncompleteRead as e:
        return {"http": status, **_body(e.partial), "error": f"IncompleteRead: {len(e.partial)} bytes received"}
    except OSError as e:
        return {"http": status, "body": None, "error": f"{type(e).__name__} reading the body: {e}"}


def testnet_exchange(payload: dict) -> dict:
    """ONE NOOP SENT TO HYPERLIQUID TESTNET'S EXCHANGE; its answer as received — the HTTP status and the body, verbatim
    (Codex adversarial review of 95814c71: a body cut short or not UTF-8 kept as it came) —, or why none was read."""
    only_noop(payload)
    req = urllib.request.Request(EXCHANGE, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "openinterests-journey"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return _read(r, r.status)
    except urllib.error.HTTPError as e:
        return _read(e, e.code)
    except OSError as e:
        return {"http": None, "body": None, "error": f"{type(e).__name__}: {e}"}


#: NOT A TEST: pytest collects this module (it is run with it) and would take a function named `test…` for one — its
#: `payload` asked as a fixture, the run ending 1 on that collection error, whatever the gestures did
testnet_exchange.__test__ = False


def parsed(body):
    try:
        return json.loads(body) if body is not None else None
    except ValueError:
        return None


def probe_problems(answers: list) -> list:
    """What the three answers contradict: the fresh nonce not answered as documented; the same nonce again, or an action
    past its `expiresAfter`, ANSWERED AS DOCUMENTED FOR A FRESH ONE (the nonce rule or the expiry not held); any unread."""
    out = []
    for a in answers:
        if a.get("http") is None:
            out.append(f"{a['case']}: unanswered ({a.get('error')})")
        elif a.get("error"):
            out.append(f"{a['case']}: HTTP {a['http']}, its body not read whole ({a['error']})")
        elif a["case"] == "fresh nonce" and parsed(a["body"]) != DOCUMENTED_OK:
            out.append(f"{a['case']}: not the documented answer — {a['body']!r}")
        elif a["case"] != "fresh nonce" and parsed(a["body"]) == DOCUMENTED_OK:
            out.append(f"{a['case']}: accepted as a fresh one — {a['body']!r}")
    return out


#: THE PRODUCT'S SIGNER, ASKED BY MESSAGE AS THE PAGE ASKS IT (`app/wallet.py`, `ask`): its frame, its origin, its
#: answer to this one message — the key never leaves it
ASK_SIGNER = r"""async (msg) => { const f = document.querySelector('iframe[title="signer"]');
  if (!f || !f.src || !f.contentWindow) return {error: 'no signer frame'};
  const origin = new URL(f.src).origin;
  return await new Promise(res => {
    const done = v => { clearTimeout(t); removeEventListener('message', on); res(v); };
    const t = setTimeout(() => done({error: 'signer unanswered'}), 10000);
    function on(e) { if (e.origin === origin && e.data && e.data.id === msg.id)
      done(e.data.ok ? {result: e.data.result} : {error: String(e.data.error)}); }
    addEventListener('message', on);
    f.contentWindow.postMessage(msg, origin); }); }"""
SIGNER_ORIGIN = """() => { const f = document.querySelector('iframe[title="signer"]');
  return f && f.src ? new URL(f.src).origin : null; }"""


# -- the journey -----------------------------------------------------------------------------------------------------

class Journey:
    """The gestures, by the page's own controls; `read` Hyperliquid's `info` (the public one, or the double's)."""

    def __init__(self, ctx, origin: str, account: str, read, *, human=None, reopen_s: float = 30, log=say,
                 cap: D = CAP_USD, send=None, evidence: "Path | None" = None):
        self.ctx, self.origin, self.account, self.read = ctx, origin.rstrip("/"), account.lower(), read
        #: `cap` THE GO'S 20 $ (the Reduce's entry alone: REDUCE_CAP_USD, `market_buy`)
        self.human, self.reopen_s, self.log, self.cap = human, reopen_s, log, cap
        self.page, self.results, self.szd = None, [], None
        #: `send` WHERE THE PROBE'S NOOPS GO (`testnet_exchange`; the double's in the dry run) — None: the probe skipped
        self.send = send
        #: `evidence` THE FILE EACH OF ITS ANSWERS IS APPENDED TO THE MOMENT IT IS RECEIVED (Codex adversarial reviews of
        #: f5c3f957 and fe922860: kept only in the report, a later failure — of the probe, of the journey after it — lost
        #: them): one JSON line each, whatever happens next
        self.evidence = evidence
        ctx.add_init_script(RECORDER)

    # -- Hyperliquid ---------------------------------------------------------------------------------------------------
    def mid(self) -> D:
        return D(str(self.read({"type": "allMids"})[COIN]))

    def decimals(self) -> int:
        if self.szd is None:
            (a,) = [u for u in self.read({"type": "meta"})["universe"] if u["name"] == COIN]
            self.szd = int(a["szDecimals"])
        return self.szd

    def hl(self) -> dict:
        return hl_state(self.read, self.account)

    # -- the page ------------------------------------------------------------------------------------------------------
    def open(self):
        self.page = self.ctx.new_page()
        #: THE PAGE'S OWN TIMING LINES (`oi-timing`: each step's prepare, signature, relay; then the view), kept with the
        #: instant they were said — each gesture's split (`press`)
        if not hasattr(self, "console"):
            self.console = []
        self.page.on("console", lambda m: self.console.append((time.time(), m.text)) if "oi-timing" in m.text else None)
        self.page.goto(self.origin + f"/asset/{COIN.lower()}/")
        return self.page

    def shown(self) -> dict:
        return self.page.evaluate(SHOWN)

    def ready(self) -> dict:
        for _ in range(5):
            try:
                return self.page.evaluate(READY)
            except Exception:                                   # a navigation under way: asked again
                self.page.wait_for_timeout(500)
        return {}

    def account_check(self, r: "dict | None" = None) -> dict:
        """Signed in as the journey's account, or stopped: never a gesture on another's."""
        r = r or self.ready()
        if r.get("me") and r["me"].lower() != self.account:
            raise Stop(f"signed in as {r['me']}, not {self.account}: stopped, nothing sent")
        if r.get("chip") and not (self.account[:6] in r["chip"].lower() and self.account[-4:] in r["chip"].lower()):
            raise Stop(f"the page's chip says {r['chip']!r}, not {self.account}: stopped, nothing sent")
        return r

    def wait_ready(self, headed: bool) -> dict:
        """Signed in as the account and trading enabled in this browser — else, headed, the human is waited for."""
        t0, told, waited, primed = time.monotonic(), None, False, False
        while True:
            r = self.account_check()
            base = (r.get("me") or "").lower() == self.account and r.get("signed") and r.get("drawn") and \
                not r.get("masked")
            #: THIS BROWSER'S KEY ASKED THROUGH THE PAGE'S OWN CHECK (first real run, 2026-11-23: the page asks it only
            #: once its ticket can be placed, which no human should have to fill): absent, a provisional ticket filled
            #: — nothing pressed — so that « Enable trading » shows, for the human's one approval
            key = self.key_held() if base else None
            if base and key is False and not r.get("enable") and not primed:
                self.prime()
                primed = True
                continue
            ok = base and key is True and not r.get("enable")
            if ok and not waited:
                #: READY AS DRAWN, ASKED AGAIN A FEW SECONDS LATER: just enabled, its first signed action (the
                #: market's leverage) ends first; a key check answered late changes it back to « Enable trading »
                waited = True
                self.page.wait_for_timeout(4000)
                continue
            if ok:
                return r
            waited = False
            what = ("sign in with the wallet holding " + self.account if not r.get("me") else
                    "press « Enable trading » on the AVAX page and approve it in the wallet" if r.get("enable") else
                    "nothing: the page is reading the account")
            #: HEADLESS, NOBODY TO WAIT FOR: the page given 30 s to read the account, then stopped
            if not headed and not self.human and time.monotonic() - t0 > 30:
                raise Stop(f"not ready in this profile ({what}): run once with OI_JOURNEY_HEADED=1")
            if time.monotonic() - t0 > HUMAN_S:
                raise Stop(f"not ready after {HUMAN_S // 60} minutes ({what}): nothing sent")
            if what != told and (headed or self.human):
                self.log("WAITING FOR YOU, in the Chrome window:", what)
                told = what
            if self.human:
                self.human(self.page, r)
            self.page.wait_for_timeout(2000)

    def key_held(self) -> "bool | None":
        """The page's own check of this browser's trading key (`oiWallet.keyed`): True, False, or None unread."""
        try:
            return self.page.evaluate("""() => new Promise(res => { const t = setTimeout(() => res(null), 10000);
              const done = v => { clearTimeout(t); res(v); };
              if (!window.oiWalletLoad) return done(null);
              window.oiWalletLoad(() => window.oiWallet.keyed().then(v => done(!!v), () => done(null)), () => done(null)); })""")
        except Exception:
            return None

    def prime(self):
        """A market ticket filled with this run's own figures — never pressed — so that the page shows its key's button."""
        szd, mid = self.decimals(), self.mid()
        stop, target = tick(mid * D("0.98"), szd), tick(mid * D("1.025"), szd)
        self.ticket("market", stop, target, cents((sum(AIM) / 2) * (mid - stop) / mid))

    def settle(self, timeout=20000):
        self.page.wait_for_function("() => { const P = document.querySelector('#oiprep'); return P && "
                                    "!P.classList.contains('twait') && P.getAttribute('aria-busy') !== 'true' && "
                                    "!document.querySelector('.oitoast.wait'); }", timeout=timeout)

    def agree(self, expect=None, timeout_s: float = 12) -> dict:
        """The page and Hyperliquid read together until they agree (and, with `expect`, hold what was asked), or the
        time is up: the last of both, their differences, when they first agreed."""
        t0 = time.monotonic()
        while True:
            page, hl = self.shown(), self.hl()
            diff = compare(page, hl) if page.get("drawn") else ["the page's block is not drawn"]
            if page.get("masked"):
                diff.append("the page is masked (the session's watch)")
            want = expect(page, hl) if expect else []
            if (not diff and not want) or time.monotonic() - t0 > timeout_s:
                return {"page": page, "hyperliquid": hl, "mismatches": diff, "unmet": want,
                        "read_s": round(time.monotonic() - t0, 1)}
            #: EVERY 2 S: the page's own reads of the account share this address's minute at Hyperliquid
            self.page.wait_for_timeout(2000)

    # -- presses -------------------------------------------------------------------------------------------------------
    def press(self, clicks, expected: str, retry=None) -> dict:
        """`clicks` made; the time from the last click to the page's final message. A press whose wait ends without
        a message (« New price - confirm again »: the block drawn with new figures) is `retry`'d once."""
        p = self.page
        #: THIS BROWSER'S TRADING KEY, CHECKED BY THE PAGE ONCE ITS TICKET CAN BE PLACED: known within 15 s; « Enable
        #: trading » shown instead → stopped, nothing sent (the wallet is a human's, never this script's)
        try:
            p.wait_for_function("() => document.documentElement.classList.contains('oi-keyed') || "
                                "!!document.querySelector('#oiprep [data-go=\"enable\"]')", timeout=15000)
        except Exception:
            pass
        if p.query_selector('#oiprep [data-go="enable"]'):
            raise Stop("trading is not enabled in this profile: press « Enable trading » once on the AVAX page in "
                       "this profile's Chrome and approve it in the wallet, then run again — nothing sent")
        mark = p.evaluate("window.__oj.toasts.length")
        lines = len(getattr(self, "console", ()))
        clicks()
        pressed = p.evaluate("window.__oj.pressed")
        origin_ms = p.evaluate("performance.timeOrigin")
        t0 = time.monotonic()
        try:
            end = p.wait_for_function(
                """m => { const J = window.__oj, xs = J.toasts.slice(m); if (xs.some(t => !t.wait)) return 'said';
                  const P = document.querySelector('#oiprep');
                  if (xs.length && !document.querySelector('.oitoast.wait') && P && P.getAttribute('aria-busy') !== 'true')
                    return 'dropped'; return false; }""", arg=mark, timeout=SAID_S * 1000).json_value()
        except Exception as e:
            seen = p.evaluate("m => ({recorded: window.__oj.toasts.slice(m), now: [...document.querySelectorAll('.oitoast')]"
                              ".map(t => t.className + ': ' + t.innerText.replace(/\\s+/g, ' ')), busy: (document"
                              ".querySelector('#oiprep') || {getAttribute: () => null}).getAttribute('aria-busy')})", mark)
            raise RuntimeError(f"no final message in {SAID_S} s ({type(e).__name__}); seen: {json.dumps(seen)[:600]}")
        toasts = p.evaluate("m => window.__oj.toasts.slice(m)", mark)
        if end == "dropped" and retry:
            self.log("no final message, the block drawn again (a new price?): pressed once more")
            got = self.press(retry, expected)
            got["pressed_again"] = True
            got["first_toasts"] = toasts
            return got
        said = next((t for t in toasts if not t["wait"]), None)

        def utc(ms):
            return datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        p.wait_for_timeout(100)                                 # the page's last timing line, said before its toast
        #: THE SPLIT (Fable, 2026-11-24): the page's own timing lines of this gesture, and its press and message instants
        #: in UTC to the millisecond — the server's journal gives the rest (its queue, its reservation)
        split = {"pressed_utc": utc(origin_ms + pressed), "said_utc": utc(origin_ms + said["at"]) if said else None,
                 "timing_lines": [t for _at, t in getattr(self, "console", [])[lines:]]}
        return {**split, "expected": expected, "message": said["title"] if said else None,
                "message_text": said["text"] if said else None, "failure_toast": bool(said and said["no"]),
                "press_to_message_s": round((said["at"] - pressed) / 1000, 2) if said else None,
                "wall_s": round(time.monotonic() - t0, 2), "toasts": [t["text"] for t in toasts]}

    def _menu(self, key: str, value: D):
        """A price set in its window (Entry, Stop, Target) on the ticket, its row then holding it."""
        p = self.page
        p.click(f'#oiprep [data-menu="{key}"]')
        p.wait_for_selector(".pm .pin")
        p.fill(".pm .pin", format(value, "f"))
        p.click(".pm .pmt .pgo")
        try:
            p.wait_for_selector(".pm", state="detached", timeout=10000)
        except Exception:
            words = p.evaluate("() => { const s = document.querySelector('.pm .psay'); return s ? s.textContent : ''; }")
            raise RuntimeError(f"the {key} window stayed open at {value}: {words!r}")
        p.wait_for_function("([k, v]) => { const b = document.querySelector(`#oiprep [data-row=\"${k}\"] [data-menu]`);"
                            " return b && b.dataset.v && Math.abs(+b.dataset.v - +v) < 1e-9 && "
                            "document.querySelector('#oiprep').getAttribute('aria-busy') !== 'true'; }",
                            arg=[key, format(value, "f")], timeout=15000)

    def _risk(self, risk: D) -> D:
        """The Risk sheet filled with `risk` — at most RISK_SHARE of the maximum it states (`data-max`, kept in
        `self.risk_max`), never one it would refuse —; the risk filled returned."""
        p = self.page
        p.click('#oiprep [data-sheet="oirisk"]')
        p.wait_for_selector(".cpop #oirk")
        shown = (p.get_attribute(".cpop #oirk", "data-max") or "").strip()
        self.risk_max = D(shown) if shown else None
        if self.risk_max is not None and risk > cents(self.risk_max * RISK_SHARE):
            self.log(f"risk ${risk} above {RISK_SHARE:%} of the Profile's maximum ${self.risk_max}: "
                     f"${cents(self.risk_max * RISK_SHARE)} filled")
            risk = cents(self.risk_max * RISK_SHARE)
        p.fill(".cpop #oirk", format(risk, "f"))
        ok = p.locator(".cpop .rkok")
        if ok.is_disabled():
            words = ok.inner_text()
            p.keyboard.press("Escape")
            raise Stop(f"the Risk sheet refuses ${risk}: {words!r} — nothing sent")
        ok.click()
        p.wait_for_function("w => { const P = document.querySelector('#oiprep'); if (!P || P.getAttribute('aria-busy') === 'true')"
                            " return false; for (const r of P.querySelectorAll('.hr')) { const s = r.querySelector(':scope > span');"
                            " if (s && s.textContent.trim() === 'Risk') return r.innerText.indexOf(w) >= 0; } return false; }",
                            arg=f"${risk:,.2f}", timeout=15000)
        return risk

    def read_max(self) -> "D | None":
        """THE PROFILE'S MAXIMUM RISK AS THE PAGE STATES IT: the Risk sheet opened, its `data-max` read, closed untouched;
        kept in `self.risk_max`. None when it states none."""
        p = self.page
        p.click('#oiprep [data-sheet="oirisk"]')
        p.wait_for_selector(".cpop #oirk")
        shown = (p.get_attribute(".cpop #oirk", "data-max") or "").strip()
        p.click(".cpop .rkx")                                   # its Cancel: the ticket untouched
        p.wait_for_selector(".cpop #oirk", state="detached", timeout=10000)
        self.risk_max = D(shown) if shown else None
        return self.risk_max

    def ticket(self, kind: str, stop: D, target: D, risk: D, entry: "D | None" = None) -> dict:
        """The ticket filled as a trader fills it — Long, Market or Limit, its Entry, Stop, Target, then its Risk —
        and its button « Place order », enabled."""
        self._prices(kind, stop, target, entry)
        self.filled_risk = self._risk(risk)
        self.page.wait_for_function("() => { const b = document.querySelector('#oiprep[data-signed] .go'); return b && "
                                    "b.dataset.go === 'place' && !b.disabled && document.querySelector('#oiprep')"
                                    ".getAttribute('aria-busy') !== 'true'; }", timeout=20000)
        return self.shown()

    def _prices(self, kind: str, stop: D, target: D, entry: "D | None" = None):
        """Long, Market or Limit, its Entry, Stop and Target — the Risk sheet's button then drawn."""
        p = self.page
        if not p.query_selector('#oiprep [data-set="direction"][data-v="long"].l'):
            p.click('#oiprep [data-set="direction"][data-v="long"]')
            p.wait_for_selector('#oiprep [data-set="direction"][data-v="long"].l', timeout=15000)
        if not p.query_selector(f'#oiprep [data-set="kind"][data-v="{kind}"][aria-pressed="true"]'):
            p.click(f'#oiprep [data-set="kind"][data-v="{kind}"]')
            p.wait_for_selector(f'#oiprep [data-set="kind"][data-v="{kind}"][aria-pressed="true"]', timeout=15000)
        if entry is not None:
            self._menu("entry", entry)
        self._menu("stop", stop)
        self._menu("target", target)

    def aimed(self, kind: str, stop: D, target: D, px: D, aim: D, entry: "D | None" = None) -> tuple:
        """`(the ticket, its risk, its stop)`: THE RISK THAT GIVES ABOUT `aim` $ OF NOTIONAL (Vincent's journey of
        2026-11-24 18:32, a0abf558: aimed at 15 $ from the stop's distance alone, the ticket sized 12.72 $ then 11.98 $ —
        the app's size counts the fees and the market order's bound, and the risk is in cents —, gesture 6 stopped under
        its 12 $): the ticket filled, its size read, the risk scaled to `aim` and the ticket filled again while more than
        5 % off. THE RISK UNDER THE PROFILE'S MAXIMUM (journey of 2026-11-25, 081181d1): when `aim` needs more than
        RISK_SHARE of it, the stop is brought nearer — the per-unit loss the page counted (the stop's distance and its
        costs) cut to give `aim` at that risk —, never nearer than STOP_FLOOR: else NoFit, nothing sent. The GO's
        bounds checked after, as ever (`bounded`)."""
        risk = cents(aim * (px - stop) / px)
        self._prices(kind, stop, target, entry)                 # the Risk sheet's button drawn, its maximum read
        mx = self.read_max()
        ceiling = None if mx is None else cents(mx * RISK_SHARE)
        if ceiling is not None and risk > ceiling:
            #: FIRST FILLED UNDER IT, ITS COSTS NOT YET SEEN (a risk merely capped gave a size under Hyperliquid's 10 $,
            #: the page correcting it): the stop at the distance `aim` gives at the ceiling, costs aside — nearer than
            #: STOP_FLOOR it cannot fit, its costs only adding
            distance = ceiling * px / aim
            if distance < px * STOP_FLOOR:
                raise NoFit(f"{aim} $ of {COIN} needs a risk of ${risk}, above {RISK_SHARE:%} of the Profile's maximum "
                            f"${mx}; a stop {STOP_FLOOR:%} from {px} still asks ${cents(aim * STOP_FLOOR)} and more: "
                            f"nothing sent")
            stop, risk = tick(px - distance, self.decimals()), ceiling
        for attempt in range(4):                                # the last fill is the ticket returned
            st = self.ticket(kind, stop, target, risk, entry=entry)
            risk, qty = self.filled_risk, qty_of(st.get("size_row"))
            if not qty or abs(qty * px - aim) <= aim * D("0.05") or attempt == 3:
                break
            want = cents(risk * aim / (qty * px))
            mx = getattr(self, "risk_max", None)
            ceiling = None if mx is None else cents(mx * RISK_SHARE)
            if ceiling is None or want <= ceiling:
                risk = want
                continue
            costs = risk / qty - (px - stop)
            distance = ceiling * px / aim - costs
            if distance < px * STOP_FLOOR:
                raise NoFit(f"{aim} $ of {COIN} needs a risk of ${want}, above {RISK_SHARE:%} of the Profile's maximum "
                            f"${mx}; a stop {STOP_FLOOR:%} from {px} still asks "
                            f"${cents(aim * (px * STOP_FLOOR + costs) / px)}: nothing sent")
            stop, risk = tick(px - distance, self.decimals()), ceiling
            self.log(f"{aim} $ under the Profile's maximum ${mx}: risk ${risk}, the stop brought to {stop} "
                     f"({(px - stop) / px:.2%} from {px})")
        return st, risk, stop

    def bounded(self, st: dict, px: D, mid: D, prices: dict, low=AIM[0], high=AIM[1], cap: "D | None" = None) -> D:
        """THE GO, CHECKED ON THE TICKET BEFORE ITS PRESS: its size × its price within [low, high], at most `cap` (the
        GO's 20 $, `self.cap`; the Reduce's entry alone REDUCE_CAP_USD), every price within 3 % of the mid; else
        stopped, nothing sent."""
        cap = self.cap if cap is None else cap
        qty = qty_of(st.get("size_row"))
        if qty is None:
            raise Stop(f"the ticket's size is not read ({st.get('size_row')!r}): nothing sent")
        notional = qty * max(px, mid)
        if not low <= notional <= high:
            raise Stop(f"the ticket's notional {notional:.2f} $ is outside {low}–{high} $: nothing sent")
        shown = usd_of(st.get("size_row"))
        if notional > cap or (shown is not None and shown > cap):
            raise Stop(f"the ticket says {st.get('size_row')!r}, above its {cap} $: nothing sent")
        far = {k: str(v) for k, v in prices.items() if not within(v, mid)}
        if far:
            raise Stop(f"prices beyond 3 % of the mid {mid}: {far}: nothing sent")
        return notional

    # -- the record ----------------------------------------------------------------------------------------------------
    def record(self, n: str, name: str, got: "dict | None" = None, state: "dict | None" = None, problems=(),
               skipped: "str | None" = None, probe: "list | None" = None, **figures) -> dict:
        got, state = got or {}, state or {}
        exit_ = name.split()[0] in EXITS
        problems = list(problems)
        if not skipped:
            if got.get("expected") and got.get("message") != got.get("expected"):
                problems.append(f"final message {got.get('message')!r}, expected {got.get('expected')!r}")
            problems += [f"page ≠ Hyperliquid: {m}" for m in state.get("mismatches", [])]
            problems += state.get("unmet", [])
        s = got.get("press_to_message_s")
        five = None if not exit_ or skipped else (s is not None and s <= EXIT_S)
        if five is False:
            problems.append(f"exit took {s} s, the criterion is {EXIT_S} s")
        r = {"n": n, "gesture": name, "verdict": "SKIPPED" if skipped else "PASS" if not problems else "FAIL",
             "skipped": skipped, "exit": exit_, "within_5_s": five, **got, "figures": figures,
             "page": state.get("page"), "hyperliquid": state.get("hyperliquid"),
             "mismatches": state.get("mismatches", []), "problems": problems, "at": _utc(),
             **({"probe": probe} if probe is not None else {})}
        self.results.append(plain(r))
        self.log(f"{n} {name}: {r['verdict']}" + (f" — {skipped}" if skipped else "")
                 + (f" · {got.get('message')!r} in {s} s" if got.get("message") else "")
                 + ("".join(f"\n      ✗ {x}" for x in problems)))
        return r

    def guarded(self, n: str, name: str, fn):
        """A gesture run; any failure of its own recorded, the page opened again for the next one."""
        try:
            return fn()
        except Stop:
            raise
        except Exception as e:                                  # a selector, a time-out: said, the journey goes on
            state = {}
            try:
                state = self.agree(timeout_s=3)
            except Exception:
                pass
            self.record(n, name, state=state, problems=[f"{type(e).__name__}: {str(e).splitlines()[0][:300]}"])
            try:
                self.page.close()
            except Exception:
                pass
            self.open()
            self.settle(30000)

    # -- the gestures --------------------------------------------------------------------------------------------------
    def _signer(self, msg: dict) -> dict:
        return self.page.evaluate(ASK_SIGNER, dict(msg, id="oj-" + secrets.token_hex(8)))

    def _sign_noop(self, signer: str, agent: str, nonce: int, expires_after: int) -> dict:
        """A NOOP SIGNED BY THE PRODUCT'S SIGNER: the action it fetches by its id (`/api/orders/prepared`) answered by THIS
        BROWSER, for this one id — our server never asked, nothing prepared there —, the noop on Testnet
        (`isMainnet` false: a Mainnet signer refuses it); the signer checks it as any action and signs it. `{result}`
        its signature, or `{error}`."""
        pid = secrets.token_hex(16)
        url = re.compile("^" + re.escape(f"{self.origin}/api/orders/prepared?id={pid}") + "$")  # this one URL only
        body = json.dumps({"account": self.account, "agent": agent, "action": dict(NOOP), "nonce": nonce,
                           "expiresAfter": expires_after, "isMainnet": False})

        def given(route):
            route.fulfill(status=200, content_type="application/json", body=body,
                          headers={"Access-Control-Allow-Origin": signer, "Vary": "Origin"})
        self.ctx.route(url, given)
        try:
            return self._signer({"type": "sign", "account": self.account, "prep": pid, "shown": ["noop"]})
        finally:
            self.ctx.unroute(url, given)

    def h4_probe(self, n="0", name="H4 noop probe"):
        """THREE NOOPS FOR THIS ACCOUNT'S AGENT, THEIR ANSWERS VERBATIM (H4): (1) a fresh nonce; (2) the same signed noop
        again; (3) a fresh nonce, its `expiresAfter` passed when sent. Only a noop (`only_noop`), only Testnet: the page
        says « Testnet price », the signer is Testnet's (it refuses `isMainnet` false otherwise), the exchange is
        Testnet's (`EXCHANGE`). A signature refused: nothing sent after it. ITS EVIDENCE FILE OPEN BEFORE ANYTHING IS
        SENT (Codex adversarial review of 2555b7bd): unavailable, nothing sent; an answer not written, `Stop`."""
        if self.send is None or self.evidence is None:
            return self.record(n, name, skipped="no exchange, or no evidence file, given")
        if not self.shown().get("testnet"):
            raise Stop("the ticket does not say « Testnet price »: not Testnet, no noop sent")
        try:
            self.evidence.parent.mkdir(parents=True, exist_ok=True)
            kept = self.evidence.open("a")
        except OSError as e:
            raise Stop(f"the probe's evidence file {self.evidence} unavailable ({e}): no noop sent") from None
        try:
            return self._h4_probe(n, name, kept)
        finally:
            kept.close()

    def _h4_probe(self, n, name, kept):
        signer = self.page.evaluate(SIGNER_ORIGIN)
        agent = self._signer({"type": "address", "account": self.account}) if signer else {"error": "no signer frame"}
        if not agent.get("result"):
            return self.record(n, name, problems=[f"this browser's trading key unread: {agent.get('error')}"], probe=[])
        agent, answers, problems = agent["result"], [], []

        def one(case, nonce, expires, again=None):
            if again is None:
                sig = self._sign_noop(signer, agent, nonce, expires)
                if not sig.get("result"):
                    problems.append(f"{case}: the signer refused — {sig.get('error')}")
                    return None
                payload = noop_payload(nonce, expires, sig["result"])
            else:
                payload = again
            if case == "expired":
                while _ms() < expires + PAST_BY_MS:
                    time.sleep(0.2)
            at = _ms()
            got = self.send(only_noop(payload))
            answers.append({"case": case, "nonce": payload["nonce"], "expiresAfter": payload["expiresAfter"],
                            "sent_at_ms": at, **got})
            try:
                kept.write(json.dumps(dict(answers[-1], agent=agent, account=self.account, at=_utc())) + "\n")
                kept.flush()
                os.fsync(kept.fileno())
            except OSError as e:
                raise Stop(f"{case}: its answer not written to {self.evidence} ({e}): nothing more sent") from None
            self.log(f"{n} {name}: {case} → HTTP {got.get('http')} {got.get('body') or got.get('error')}")
            return payload

        try:
            first = one("fresh nonce", _ms(), _ms() + 20_000)
            if first is not None:
                one("same nonce again", first["nonce"], first["expiresAfter"], again=first)
                nonce = max(_ms(), first["nonce"] + 1)
                one("expired", nonce, _ms() + EXPIRES_SOON_MS)
        except Stop as e:
            self.record(n, name, problems=problems + [str(e)] + probe_problems(answers), probe=answers, agent=agent)
            raise
        except Exception as e:
            #: THE ANSWERS ALREADY RECEIVED KEPT (Codex adversarial review of f5c3f957: a later step failing — the tab
            #: navigated — dropped them from the report): the failure said beside them, nothing more sent
            problems.append(f"{type(e).__name__}: {str(e).splitlines()[0][:300] if str(e) else ''}")
        return self.record(n, name, problems=problems + probe_problems(answers), probe=answers, agent=agent)

    def market_buy(self, n="1", name="market buy", low=AIM[0], high=AIM[1], for_reduce=False):
        """`for_reduce`: the position the Reduce acts on — REDUCE_ALLOWANCE (aimed at 22 $, 21–24 $, at most 24 $), its
        50 % and its rest each ≥ 10 $ on the ticket, else stopped before the press: nothing sent."""
        szd, mid = self.decimals(), self.mid()
        cap = REDUCE_CAP_USD if for_reduce else self.cap
        if for_reduce:
            low, high = REDUCE_AIM
        stop, target = tick(mid * D("0.98"), szd), tick(mid * D("1.025"), szd)
        self.pressed_entry = False
        st, risk, stop = self.aimed("market", stop, target, mid, REDUCE_TO if for_reduce else (low + high) / 2)
        self.entry_stop = stop
        try:
            notional = self.bounded(st, mid, mid, {"stop": stop, "target": target}, low, high, cap)
        except Stop as e:
            #: OUTSIDE 21–24 $ AFTER ITS FILLS: the Reduce's entry does not fit — nothing sent, the 20 $ band instead
            raise NoFit(str(e)) if for_reduce else e
        if for_reduce:
            self.halves(qty_of(st.get("size_row")), mid)
        self.log(f"{n} {name}: {st['size_row']} (≈ {notional:.2f} $), stop {stop}, target {target}, risk ${risk}"
                 + (f" — {REDUCE_ALLOWANCE}" if for_reduce else ""))

        def place():
            self.page.click("#oiprep[data-signed] .go")

        def again():
            st2, mid2 = self.shown(), self.mid()
            self.bounded(st2, mid2, mid2, {"stop": stop, "target": target}, low, high, cap)
            if for_reduce:
                try:
                    self.halves(qty_of(st2.get("size_row")), mid2)
                except NoFit as e:                              # once pressed, never the 20 $ band after it
                    raise Stop(str(e)) from None
            place()
        self.pressed_entry = True
        got = self.press(place, "Order placed", retry=again)

        def expect(page, hl):
            pos, out = hl["position"], []
            if pos <= 0:
                return ["Hyperliquid holds no long position"]
            if not MIN_USD <= abs(pos) * self.mid() <= cap:
                out.append(f"position notional {abs(pos) * self.mid():.2f} $ outside {MIN_USD}–{cap} $")
            out += [f"{k} not resting at {v}" for k, v, kind in (("stop", stop, "sl"), ("target", target, "tp"))
                    if not any(o["kind"] == kind and o["px"] == v for o in hl["orders"])]
            return out
        self.settle()
        return self.record(n, name, got, self.agree(expect), mid=mid, stop=stop, target=target, risk=risk,
                           ticket_size=st["size_row"], ticket_notional=round(notional, 2), cap_usd=cap,
                           **({"allowance": REDUCE_ALLOWANCE} if for_reduce else {}))

    def first_entry(self, for_reduce: bool, low=AIM[0], high=AIM[1]):
        """Gesture 1: the Reduce's entry when the Reduce follows; when it cannot fit (NoFit, before any press), said, the
        Reduce left unproven, and the entry made in the 20 $ band — never the whole journey stopped for it."""
        self.reduce_unfit = None
        if for_reduce:
            try:
                return self.market_buy(low=low, high=high, for_reduce=True)
            except NoFit as e:
                if getattr(self, "pressed_entry", False):
                    raise Stop(str(e)) from None
                self.reduce_unfit = str(e)
                self.log(f"1 the Reduce's entry does not fit — {e}; the Reduce skipped as unproven, the entry in the "
                         f"{low}–{high} $ band")
        return self.market_buy(low=low, high=high)

    def halves(self, qty: "D | None", mid: D) -> "tuple[D, D]":
        """`(part, rest)` of a Reduce 50 % of `qty` at `mid`, rounded down to the coin's size step as the page does —
        each ≥ Hyperliquid's 10 $, else stopped: nothing sent."""
        if qty is None:
            raise Stop("the ticket's size is not read: nothing sent")
        part = (qty * D("0.5")).quantize(D(1).scaleb(-self.decimals()), rounding=ROUND_DOWN)
        part_usd, rest_usd = part * mid, (qty - part) * mid
        if part_usd < MIN_USD or rest_usd < MIN_USD:
            raise NoFit(f"50 % of {qty} {COIN} is {part_usd:.2f} $ and leaves {rest_usd:.2f} $ — Hyperliquid's minimum "
                       f"is {MIN_USD} $ for each: nothing sent")
        return part, qty - part

    def move(self, key: str, n: str):
        """Move stop, Move target: the row's window, the new price typed, Confirm."""
        szd, mid = self.decimals(), self.mid()
        value = tick(mid * (D("0.985") if key == "stop" else D("1.02")), szd)
        held = getattr(self, "entry_stop", None)
        if key == "stop" and held is not None and value <= held:
            #: NEVER FURTHER THAN THE STOP HELD (dry run of 2026-11-25 under a low maximum: the entry's stop brought near
            #: for the Profile's maximum, the move to 1.5 % raised the risk above it, refused « Over the $x risk per
            #: trade »): halfway to the mid — its risk only falls
            value = tick((held + mid) / 2, szd)
        if not within(value, mid):
            raise Stop(f"{key} {value} beyond 3 % of the mid {mid}")
        name = f"move {key}"

        def clicks():
            p = self.page
            p.click(f'#oiprep [data-menu="{key}"]')
            p.wait_for_selector(".pm .pin")
            p.fill(".pm .pin", format(value, "f"))
            p.click(".pm .pmt .pgo")
        got = self.press(clicks, "Stop updated" if key == "stop" else "Target updated")
        kind = "sl" if key == "stop" else "tp"

        def expect(page, hl):
            return [] if any(o["kind"] == kind and o["px"] == value for o in hl["orders"]) else \
                [f"Hyperliquid's {key} is not at {value}"]
        self.settle()
        return self.record(n, name, got, self.agree(expect), mid=mid, value=value)

    def reduce(self, n="3"):
        hl, mid = self.hl(), self.mid()
        held = abs(hl["position"])
        #: UNDER 10 $ (the mid moved since the entry), NEVER SENT: the Reduce not pressed and said — a FAIL, never a
        #: skip —, the Close after it still made, so that the account ends flat
        try:
            part, _rest = self.halves(held, mid)
        except Stop as e:
            return self.record(n, "reduce 50%", problems=[str(e)], mid=mid, held=held)

        def clicks():
            p = self.page
            p.click('#oiprep [data-wz="reduce"]')
            p.click('.wz .wzp [data-v="0.5"]')
            p.click(".wz .wzf .go")
            p.wait_for_selector(".wz .wzf [data-oi-reduce]")
            p.click(".wz .wzf [data-oi-reduce]")
        got = self.press(clicks, "Reduced")

        def expect(page, hl2):
            return [] if 0 < abs(hl2["position"]) < held else [f"Hyperliquid holds {hl2['position']}, before {held}"]
        self.settle()
        return self.record(n, "reduce 50%", got, self.agree(expect), mid=mid, held=held, part=part)

    def close(self, n="4", name="close position"):
        def clicks():
            p = self.page
            p.click('#oiprep [data-go="close"]')
            p.wait_for_selector(".wz .cl")
            p.click(".wz .cl")
        got = self.press(clicks, "Closed")
        self.settle()
        return self.record(n, name, got, self.agree(lambda page, hl: [] if not hl["position"] and not hl["orders"]
                                                     else ["Hyperliquid not flat on " + COIN]))

    def limit_alone(self):
        """« LIMIT ALONE » ON A QUIET MINUTE (Vincent, 2026-11-24): the same limit as 5a — ≈ 1 % under the mid, aimed at
        15 $ (`aimed`) —, press → « Order placed », confirmed resting at Hyperliquid; then « cancel alone », under the 5 s
        of the exits; the account flat after it. The market buy waits until LIMIT_ALONE_GAP_S after this press, so that
        its own figure stays comparable."""
        szd, mid = self.decimals(), self.mid()
        e1 = tick(mid * D("0.99"), szd)
        stop, target = tick(mid * D("0.975"), szd), tick(mid * D("1.02"), szd)
        st, risk, stop = self.aimed("limit", stop, target, e1, sum(AIM) / 2, entry=e1)
        notional = self.bounded(st, e1, mid, {"entry": e1, "stop": stop, "target": target})
        self.log(f"L limit alone: {st['size_row']} at {e1} (≈ {notional:.2f} $)")
        started = time.monotonic()

        def place():
            self.page.click("#oiprep[data-signed] .go")
        got = self.press(place, "Order placed", retry=lambda: (self.bounded(self.shown(), e1, self.mid(), {}), place()))
        self.settle()
        self.record("L", "limit alone", got, self.agree(
            lambda page, hl: [] if any(o["kind"] == "limit" and o["px"] == e1 for o in hl["orders"]) and not hl["position"]
            else [f"Hyperliquid's limit is not resting at {e1} alone"]), mid=mid, entry=e1, stop=stop, target=target,
            risk=risk, ticket_size=st["size_row"], ticket_notional=round(notional, 2))
        if self.shown().get("order"):
            got = self.press(lambda: self.page.click('#oiprep [data-go="cancel-order"]'), "Cancelled")
            self.settle()
            self.record("LC", "cancel alone", got, self.agree(
                lambda page, hl: [] if not hl["position"] and not hl["orders"] else ["Hyperliquid not flat on " + COIN]))
        else:
            self.record("LC", "cancel alone", skipped="no order on the book (see L)")
        left = LIMIT_ALONE_GAP_S - (time.monotonic() - started)
        if left > 0:
            self.log(f"L: the market buy waits {left:.0f} s more, {LIMIT_ALONE_GAP_S} s after the limit alone's press")
            time.sleep(left)
        self.waited_s = round(max(left, 0), 1)

    def limit_modify_cancel(self):
        szd, mid = self.decimals(), self.mid()
        e1, e2 = tick(mid * D("0.99"), szd), tick(mid * D("0.988"), szd)
        stop, target = tick(mid * D("0.975"), szd), tick(mid * D("1.02"), szd)
        #: THE RISK FOR BOTH PRICES (a limit moved keeps its risk, its size grows): 14 $ at the first price, then
        #: checked against 20 $ at the second
        risk = cents(D(14) * (e1 - stop) / e1)
        step = D(1).scaleb(-szd)
        after = (risk / (e2 - stop)).quantize(step, rounding=ROUND_DOWN) * e2
        if not MIN_USD <= after <= self.cap:
            raise Stop(f"the limit moved to {e2} would be {after:.2f} $: nothing sent")
        st = self.ticket("limit", stop, target, risk, entry=e1)
        if self.filled_risk != risk:                            # under the Profile's maximum: the move checked again
            risk = self.filled_risk
            after = (risk / (e2 - stop)).quantize(step, rounding=ROUND_DOWN) * e2
            if not MIN_USD <= after <= self.cap:
                raise Stop(f"the limit moved to {e2} would be {after:.2f} $: nothing sent")
        notional = self.bounded(st, e1, mid, {"entry": e1, "stop": stop, "target": target, "moved to": e2})
        self.log(f"5 limit buy: {st['size_row']} at {e1} (≈ {notional:.2f} $), then {e2} (≈ {after:.2f} $)")

        def place():
            self.page.click("#oiprep[data-signed] .go")
        got = self.press(place, "Order placed", retry=lambda: (self.bounded(self.shown(), e1, self.mid(), {}), place()))

        def resting(px):
            return lambda page, hl: [] if any(o["kind"] == "limit" and o["px"] == px for o in hl["orders"]) and \
                not hl["position"] else [f"Hyperliquid's limit is not resting at {px} alone"]
        self.settle()
        self.record("5a", "limit buy", got, self.agree(resting(e1)), mid=mid, entry=e1, stop=stop, target=target,
                    risk=risk, ticket_size=st["size_row"], ticket_notional=round(notional, 2))
        if not self.shown().get("order"):
            self.record("5b", "modify order", skipped="no order on the book to modify (see 5a)")
            if self.shown().get("held"):                        # the limit filled at once: closed by the page
                return self.close("5c", "close position (the limit filled)")
            return None

        #: MODIFY: the Entry window of the order on the book, the size it gives said under the field, checked first
        p = self.page
        p.click('#oiprep [data-menu="entry"]')
        p.wait_for_selector(".pm .pin")
        p.fill(".pm .pin", format(e2, "f"))
        preview = None
        try:
            p.wait_for_function("() => { const l = document.querySelector('.pm .psz'); return l && l.textContent; }",
                                timeout=8000)
            preview = p.inner_text(".pm .psz")
        except Exception:
            pass
        shown_qty = qty_of((preview or "").replace("Size ", "", 1))
        worst = max(after, (shown_qty or D(0)) * e2)
        if not MIN_USD <= worst <= self.cap:
            p.click(".pm .pmh .x")
            raise Stop(f"the order moved to {e2} would be {worst:.2f} $ ({preview!r}): nothing sent")
        got = self.press(lambda: p.click(".pm .pmt .pgo"), "Order updated")
        self.settle()
        self.record("5b", "modify order", got, self.agree(resting(e2)), entry=e2, preview=preview,
                    notional_after=round(worst, 2))

        got = self.press(lambda: self.page.click('#oiprep [data-go="cancel-order"]'), "Cancelled")
        self.settle()
        return self.record("5c", "cancel order", got, self.agree(
            lambda page, hl: [] if not hl["position"] and not hl["orders"] else ["Hyperliquid not flat on " + COIN]))

    def tab_closed(self):
        """Market buy, the tab closed right after « Place order », the page opened again `reopen_s` later: what it
        shows against Hyperliquid; then whatever is held closed by the page."""
        szd, mid = self.decimals(), self.mid()
        stop, target = tick(mid * D("0.98"), szd), tick(mid * D("1.025"), szd)
        st, risk, stop = self.aimed("market", stop, target, mid, sum(AIM) / 2)
        notional = self.bounded(st, mid, mid, {"stop": stop, "target": target})
        self.log(f"6 market buy, tab closed: {st['size_row']} (≈ {notional:.2f} $)")
        mark = self.page.evaluate("window.__oj.toasts.length")
        self.page.click("#oiprep[data-signed] .go")
        #: RIGHT AFTER THE PRESS, ONCE THE PAGE HAS TAKEN IT (its « Sending to Hyperliquid… »), or 2 s at most
        try:
            self.page.wait_for_function("m => window.__oj.toasts.length > m", arg=mark, timeout=2000)
        except Exception:
            pass
        taken = self.page.evaluate("m => window.__oj.toasts.slice(m).map(t => t.title)", mark)
        self.page.close()
        self.log(f"6 tab closed (its toasts: {taken}); opened again in {self.reopen_s:.0f} s")
        time.sleep(self.reopen_s)
        self.open()
        self.account_check()
        self.settle(30000)
        state = self.agree(timeout_s=20)
        page = state["page"]
        found = ("a position" if page.get("held") else "an order on the book" if page.get("order") else "the ticket")
        self.record("6a", "reopened after the tab closed", state=state, mid=mid, stop=stop, target=target,
                    risk=risk, ticket_size=st["size_row"], toasts_before_closing=taken, page_shows=found)
        if page.get("held"):
            return self.close("6b", "close position after reopening")
        if page.get("order"):
            got = self.press(lambda: self.page.click('#oiprep [data-go="cancel-order"]'), "Cancelled")
            self.settle()
            return self.record("6b", "cancel order after reopening", got, self.agree(
                lambda page, hl: [] if not hl["position"] and not hl["orders"] else ["Hyperliquid not flat on " + COIN]))
        return self.record("6b", "close after reopening", skipped="the page shows nothing held")

    def stay(self, seconds: int) -> dict:
        """THE SIGNED ASSET PAGE LEFT OPEN `seconds`, UNTOUCHED: no click, nothing sent beyond what the page itself asks;
        its requests to our server counted by path, and to Hyperliquid's `info` — what writes the presence is a signed
        session's request on an asset's page, its view or its preparation (`web_decide.PRESENT_ROUTES`)."""
        seen = {}

        def count(r):
            u = urlsplit(r.url)
            path = u.path if u.netloc == urlsplit(self.origin).netloc else f"{u.netloc}{u.path}"
            seen[path] = seen.get(path, 0) + 1
        start, t0 = _utc(), time.time()
        self.log(f"STAY: the signed {COIN} page left open {seconds} s from {start} (match the server's journal)")
        self.page.on("request", count)
        try:
            self.page.wait_for_timeout(seconds * 1000)
        finally:
            self.page.remove_listener("request", count)
        end, t1 = _utc(), time.time()
        self.log(f"STAY: ended {end}; the page asked: {json.dumps(seen, sort_keys=True)}")
        return {"seconds": seconds, "from": start, "to": end, "from_s": t0, "to_s": t1, "requests": seen}

    # -- the whole -----------------------------------------------------------------------------------------------------
    def run(self, headed: bool, gestures=(0, 7, 1, 2, 3, 4, 5, 6), low=AIM[0], high=AIM[1]) -> dict:
        started, final, stopped = _utc(), None, None
        if STAY_S > 0:
            self.log(f"START {started} — a stay of {STAY_S} s on the signed {COIN} page will follow the gestures")
        try:
            self.open()
            r = self.wait_ready(headed)
            self.log(f"signed in as {r['me']} ({r.get('chip')}), trading enabled in this browser")
            self.settle(30000)
            st = self.shown()
            if not st.get("testnet"):
                raise Stop("the ticket does not say « Testnet price »: not Testnet, nothing sent")
            hl = self.hl()
            if hl["positions"] or hl["all_orders"]:
                raise Stop(f"the account is not flat at the start (positions {plain(hl['positions'])}, "
                           f"{len(hl['all_orders'])} order(s)): nothing sent")
            if 0 in gestures:
                self.guarded("0", "H4 noop probe", self.h4_probe)
            if 7 in gestures:
                self.guarded("L", "limit alone", self.limit_alone)
            if 1 in gestures:
                self.guarded("1", "market buy", lambda: self.first_entry(3 in gestures, low, high))
            for key, n, g in (("stop", "2a", 2), ("target", "2b", 2)):
                if g in gestures:
                    if self.shown().get("held"):
                        self.guarded(n, f"move {key}", lambda k=key, m=n: self.move(k, m))
                    else:
                        self.record(n, f"move {key}", skipped="no position shown (see 1)")
            if 3 in gestures:
                if getattr(self, "reduce_unfit", None):
                    self.record("3", "reduce 50%", skipped=f"unproven — its entry did not fit: {self.reduce_unfit}")
                elif self.shown().get("held"):
                    self.guarded("3", "reduce 50%", self.reduce)
                else:
                    self.record("3", "reduce 50%", skipped="no position shown")
            if 4 in gestures:
                if self.shown().get("held"):
                    self.guarded("4", "close position", self.close)
                else:
                    self.record("4", "close position", skipped="no position shown")
            for g, name, fn in ((5, "limit buy · modify · cancel", self.limit_modify_cancel),
                                (6, "market buy · tab closed", self.tab_closed)):
                if g not in gestures:
                    continue
                hl = self.hl()
                if hl["position"] or hl["orders"]:
                    self.record(str(g), name, skipped=f"the account is not flat on {COIN} (see above)")
                    continue
                self.guarded(str(g), name, fn)
        except Stop as e:
            stopped = str(e)
            self.log("STOPPED:", stopped)
        finally:
            try:
                hl = self.hl()
                final = {"flat": not hl["positions"] and not hl["all_orders"], "positions": hl["positions"],
                         "orders": hl["all_orders"]}
            except Exception as e:                              # unread is never flat
                final = {"flat": None, "error": f"{type(e).__name__}: {e}"}
        stay = None
        if STAY_S > 0 and stopped is None and final.get("flat") is True:
            stay = self.stay(STAY_S)
            try:
                hl = self.hl()
                final = {"flat": not hl["positions"] and not hl["all_orders"], "positions": hl["positions"],
                         "orders": hl["all_orders"]}
            except Exception as e:                              # unread is never flat
                final = {"flat": None, "error": f"{type(e).__name__}: {e}"}
        if final.get("flat") is not True:
            self.log("!" * 78)
            self.log("!!! THE ACCOUNT IS NOT FLAT, OR NOT READ: positions", plain(final.get("positions")),
                     "orders", len(final.get("orders") or ()), final.get("error") or "")
            self.log("!!! NOTHING WAS SENT TO FLATTEN IT: close it by hand on the page or on Hyperliquid")
            self.log("!" * 78)
        verdicts = [r["verdict"] for r in self.results]
        ok = stopped is None and final.get("flat") is True and "FAIL" not in verdicts
        guarantees = proven(self.results)
        whole = ok and all(g["status"] == "proven" for g in guarantees)
        return plain({"journey": "testnet", "app": self.origin, "account": self.account, "coin": COIN,
                      "started": started, "ended": _utc(), "commit": _commit(), "stopped": stopped,
                      "gestures": self.results, "final": final, "guarantees": guarantees, "stay": stay,
                      "waited_before_market_buy_s": getattr(self, "waited_s", None),
                      "verdict": "PASS" if whole else "PARTIAL" if ok else "FAIL",
                      "bounds": {"cap_usd": CAP_USD, "min_usd": MIN_USD, "band": BAND, "aim": list(AIM),
                                 "exit_s": EXIT_S,
                                 **({"reduce_entry": {"cap_usd": REDUCE_CAP_USD, "aim": list(REDUCE_AIM),
                                                      "aimed_at": REDUCE_TO, "allowance": REDUCE_ALLOWANCE}}
                                    if 3 in gestures else {})}})


def _utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _commit() -> "str | None":
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5,
                              cwd=Path(__file__).resolve().parent).stdout.strip() or None
    except Exception:
        return None


def write_report(report: dict, where: Path, stem: str = "journey") -> "tuple[Path, Path]":
    where.mkdir(parents=True, exist_ok=True)
    at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    j, t = where / f"{stem}-{at}.json", where / f"{stem}-{at}.txt"
    j.write_text(json.dumps(report, indent=1, ensure_ascii=False))
    lines = [f"{report['journey']} journey · {report['app']} · {report['account']} · {report['started']} → "
             f"{report['ended']} · commit {report.get('commit')}",
             f"VERDICT {report['verdict']}" + (f" · STOPPED: {report['stopped']}" if report.get("stopped") else "")]
    reduce_entry = (report.get("bounds") or {}).get("reduce_entry")
    if reduce_entry:
        lines.append(f"ALLOWANCE: the Reduce's entry (gesture 1) aimed at {reduce_entry['aimed_at']} $, within "
                     f"{reduce_entry['aim'][0]}–{reduce_entry['aim'][1]} $, at most {reduce_entry['cap_usd']} $ — "
                     f"{reduce_entry['allowance']}; every other order at most {report['bounds']['cap_usd']} $")
    for g in report["gestures"]:
        timing = f"{g['press_to_message_s']} s" if g.get("press_to_message_s") is not None else "—"
        five = "" if g.get("within_5_s") is None else (" · ≤ 5 s ✓" if g["within_5_s"] else " · > 5 s ✗")
        lines.append(f"{g['n']:>3} {g['gesture']:<34} {g['verdict']:<7} {g.get('message') or g.get('skipped') or ''!s:<28}"
                     f" {timing}{five}")
        lines += [f"      ✗ {p}" for p in g.get("problems") or ()]
        if g.get("pressed_utc"):
            lines.append(f"      pressed {g['pressed_utc']} · said {g.get('said_utc')}")
            lines += [f"      {t}" for t in g.get("timing_lines") or ()]
        lines += [f"      {a['case']}: nonce {a['nonce']} expiresAfter {a['expiresAfter']} sent {a['sent_at_ms']} → "
                  f"HTTP {a.get('http')} {a.get('body') or ('base64 ' + a['body_base64'] if a.get('body_base64') else '')}"
                  f"{' · ' + a['error'] if a.get('error') else ''}"
                  for a in g.get("probe") or ()]
    lines.append("GUARANTEES — proven only by gestures that passed; skipped is not proven:")
    for g in report.get("guarantees") or ():
        mark = {"proven": "✓ proven  ", "failed": "✗ FAILED  ", "unproven": "· unproven"}[g["status"]]
        lines.append(f"  {mark} {g['guarantee']}" + (f" — {g['why']}" if g.get("why") else ""))
    if report.get("waited_before_market_buy_s") is not None:
        lines.append(f"the market buy waited {report['waited_before_market_buy_s']} s, {LIMIT_ALONE_GAP_S} s after the "
                     f"limit alone's press")
    if report.get("stay"):
        s = report["stay"]
        lines.append(f"stayed {s['seconds']} s on the signed asset page, from {s['from']} to {s['to']} · the page asked "
                     + ", ".join(f"{k} ×{v}" for k, v in sorted(s["requests"].items())))
    lines += ["NOT COVERED by this journey:"] + [f"  · {x}" for x in NOT_COVERED]
    f = report["final"]
    lines.append("END: flat, no order ✓" if f.get("flat") is True else
                 f"END: NOT FLAT OR NOT READ ✗ — positions {f.get('positions')}, orders {len(f.get('orders') or ())}"
                 f" {f.get('error') or ''} — nothing was sent to flatten it")
    t.write_text("\n".join(lines) + "\n")
    say("report:", j, "·", t)
    say("\n" + "\n".join(lines))
    return j, t


# -- the run on Testnet ---------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def chrome():
    pw_ = pytest.importorskip("playwright.sync_api")
    with pw_.sync_playwright() as pw:
        yield pw


#: THE SITE'S GATE (deploy/gate/Caddyfile, `basic_auth`): a browser driven by the script never reuses the password
#: typed by hand in its profile. Its user from OI_JOURNEY_GATE_USER, its password from this Mac's keychain — stored once
#: by its owner (`security add-generic-password -s openinterests-testnet-gate -a <user> -w`), never in a file, an
#: environment variable or a conversation, never printed
GATE_SERVICE = "openinterests-testnet-gate"


def gate_credentials() -> dict:
    user = os.environ.get("OI_JOURNEY_GATE_USER")
    if not user:
        return {}
    got = subprocess.run(["security", "find-generic-password", "-s", GATE_SERVICE, "-a", user, "-w"],
                         capture_output=True, text=True, timeout=30)
    if got.returncode != 0 or not got.stdout.strip():
        pytest.fail(f"no keychain item {GATE_SERVICE!r} for {user!r}: add it once with "
                    f"`security add-generic-password -s {GATE_SERVICE} -a {user} -w` (it asks for the password)")
    return {"http_credentials": {"username": user, "password": got.stdout.rstrip("\n"), "send": "always"}}


@pytest.mark.skipif(not (APP and GO) or DRY, reason="OI_JOURNEY_APP names the app; OI_JOURNEY_GO=1 is required to send anything")
def test_testnet_journey(chrome):
    u = urlsplit(APP)
    if u.scheme != "https" or not (u.hostname or "").startswith("testnet."):
        pytest.fail(f"Testnet only: {APP!r} is not a Testnet origin")
    PROFILE.mkdir(parents=True, exist_ok=True)
    #: THE WALLET'S EXTENSION MAY RUN IN THIS PROFILE: Playwright's default `--disable-extensions` left out
    ctx = chrome.chromium.launch_persistent_context(str(PROFILE), channel="chrome", headless=not HEADED,
                                                    ignore_default_args=["--disable-extensions"],
                                                    viewport={"width": 1280, "height": 900},
                                                    **gate_credentials())
    try:
        evidence = REPORTS / f"h4-noop-{datetime.datetime.now(datetime.timezone.utc):%Y%m%dT%H%M%SZ}.jsonl"
        say("H4 noop probe: each answer appended as received to", evidence)
        report = Journey(ctx, APP, D2, public_read, send=testnet_exchange, evidence=evidence).run(HEADED)
    finally:
        ctx.close()
    write_report(report, REPORTS)
    assert report["final"].get("flat") is True, "THE ACCOUNT IS NOT FLAT, OR NOT READ — see the report"
    assert report["verdict"] != "FAIL", [(g["n"], g["problems"]) for g in report["gestures"] if g["verdict"] == "FAIL"]
    #: PARTIAL is said, never taken for a full qualification: the guarantees left unproven are in the report


# -- its proof without any order: the local stack over Hyperliquid's double ---------------------------------------------

if DRY:
    from tests.test_orders_enable_journey import stack  # noqa: F401 — the local stack, its double of Hyperliquid


def _dry_context(pw, s):
    """A browser as the local trials open one (`tests/test_orders_enable_journey._open`), NOT signed in: the fake
    wallet announced, every request but the stack's own refused, Hyperliquid's `info` answered by the double."""
    from tests.fake_wallet import FAKE_WALLET_JS
    from tests.test_orders_enable_journey import B, INFO as SAME, _hl
    assert SAME == INFO
    b = pw.chromium.launch(channel="chrome") if not os.environ.get("OI_CHROMIUM") else \
        pw.chromium.launch(executable_path=os.environ["OI_CHROMIUM"])
    c = b.new_context(viewport={"width": 1280, "height": 900})
    c.add_init_script("if (!localStorage.getItem('fw')) localStorage.setItem('fw', %s);"
                      % json.dumps(json.dumps({"accounts": [B], "chainId": 42161})))
    ours = "|".join(re.escape(o) for o in (s.origin, s.signer))
    c.route(re.compile(rf"^(?!(?:{ours})/).*"), lambda r: r.abort())
    c.route(INFO, lambda r: _hl(s, r))
    from tests.test_orders_enable_journey import WS, stream
    c.route_web_socket(WS, stream(s))                     # its stream's posts too (lever W)
    c.expose_function("oiFakeSign", lambda text, addr: s.table.sign(text, addr))
    c.expose_function("oiFakeSignTyped", s.sign_typed)
    c.add_init_script(FAKE_WALLET_JS)
    return b, c


def _dry_human(p, r):
    """THE HUMAN'S TWO GESTURES, BY A DOUBLE: sign in with the (fake) wallet, then « Enable trading » approved."""
    from tests.test_wallet_window import _connect
    if not r.get("me") and r.get("connect"):
        _connect(p)
    elif r.get("enable"):
        p.click('#oiprep [data-go="enable"]')
        p.wait_for_selector(".oien .eg")
        p.click(".oien .eg")


def _dry_send(s):
    """THE PROBE'S NOOPS SENT TO HYPERLIQUID'S DOUBLE (`tests/test_orders_relay.Hyperliquid`: its nonces as documented),
    an action past its `expiresAfter` refused in the bench's own words (`scripts/load/hlsim.py`) — never Hyperliquid's:
    those are what the Testnet run observes."""
    def send(payload):
        only_noop(payload)
        if payload["expiresAfter"] < _ms():
            s.hl.sent.append(payload)
            got = {"status": "err", "response": "Action expired"}
        else:
            got = s.hl.exchange(payload)
        return {"http": 200, "body": json.dumps(got)}
    return send


def _dry(s, chrome, tmp_path, cap=CAP_USD, risk_max="0.5", **run):
    """`risk_max`: the Profile's maximum risk the Risk sheet states — $0.50, Vincent's own (journey of 2026-11-25)."""
    from openinterests.account import files as af
    from tests.profile_scene import set_profile
    from tests.test_orders_enable_journey import B
    with af.account(B):
        set_profile(s.root, "10000", risk=("usd", risk_max))
    b, ctx = _dry_context(chrome, s)
    j = Journey(ctx, s.origin, B, lambda body: type(s.hl).info(s.hl, body), human=_dry_human, cap=cap,
                send=_dry_send(s), evidence=tmp_path / "reports" / "h4-noop-dry.jsonl")
    try:
        report = j.run(False, **run)
        #: SIGNED IN AS ANOTHER ACCOUNT, IT STOPS BEFORE ANYTHING IS SENT
        other = Journey(ctx, s.origin, D2, j.read)
        other.page = j.page
        sent = len(s.hl.sent)
        with pytest.raises(Stop, match="not " + D2.lower()):
            other.account_check()
        assert len(s.hl.sent) == sent
    finally:
        b.close()
    return report, write_report(report, tmp_path / "reports", "journey-dry")


@pytest.mark.skipif(not DRY, reason="OI_JOURNEY_DRY=1: the journey against the local stack, no order anywhere")
def test_dry_journey_on_the_local_stack(stack, chrome, tmp_path):  # noqa: F811
    report, (j, t) = _dry(stack, chrome, tmp_path)
    by = {g["n"]: g for g in report["gestures"]}
    assert j.exists() and t.exists() and report["stopped"] is None, report["stopped"]
    for n, said in (("1", "Order placed"), ("2a", "Stop updated"), ("2b", "Target updated"), ("3", "Reduced"),
                    ("4", "Closed"), ("5a", "Order placed"), ("5b", "Order updated"), ("5c", "Cancelled")):
        assert by[n]["verdict"] == "PASS" and by[n]["message"] == said, (n, by[n])
        assert by[n]["mismatches"] == [], (n, by[n]["mismatches"])
    assert by["3"]["within_5_s"] is True and by["4"]["within_5_s"] is True and by["5c"]["within_5_s"] is True
    assert by["2a"]["within_5_s"] is True and by["2b"]["within_5_s"] is True      # the moves judged on 5 s too
    say(f"REDUCE: pressed → « {by['3']['message']} » in {by['3']['press_to_message_s']} s (criterion {EXIT_S} s)")
    #: THE REDUCE'S OWN ALLOWANCE (Vincent, 2026-11-25): its entry aimed at 22 $, within 21–24 $, said in the report
    assert REDUCE_AIM[0] <= D(str(by["1"]["figures"]["ticket_notional"])) <= REDUCE_AIM[1], by["1"]["figures"]
    assert D(str(by["1"]["figures"]["cap_usd"])) == REDUCE_CAP_USD and "2026-11-25" in by["1"]["figures"]["allowance"]
    assert D(str(report["bounds"]["reduce_entry"]["cap_usd"])) == REDUCE_CAP_USD and "ALLOWANCE:" in t.read_text()
    assert report["verdict"] == "PASS" and all(g["status"] == "proven" for g in report["guarantees"])
    #: UNDER THE PROFILE'S $0.50 (Vincent's journey of 2026-11-25, 081181d1: $0.51 asked, the journey stopped): every
    #: entry's risk at most 90 % of it, the Reduce's entry's stop brought nearer, still ≥ 1 % and within 3 % of the mid
    for n in ("L", "1", "5a", "6a"):
        if by.get(n, {}).get("figures", {}).get("risk") is not None:
            assert D(str(by[n]["figures"]["risk"])) <= D("0.45"), (n, by[n]["figures"])
    f1 = by["1"]["figures"]
    assert D("0.01") <= (D(str(f1["mid"])) - D(str(f1["stop"]))) / D(str(f1["mid"])) < D("0.02"), f1
    assert "6a" in by and "6b" in by                            # what the reopened page showed: reported, judged
    _probed(stack, report, t)
    #: EVERY ORDER THE PAGE SENT WITHIN THE GO: each entry's size × the double's mid ≤ 20 $ and ≥ 10 $ — the Reduce's
    #: entry alone ≤ 24 $, the one above 20 $
    mid, above = stack.hl.mid, []
    for x in stack.hl.sent:
        for o in x["action"].get("orders") or ():
            if "limit" in o["t"] and not o["r"]:
                assert MIN_USD <= D(o["s"]) * mid <= (REDUCE_CAP_USD if D(o["s"]) * mid > CAP_USD else CAP_USD), o
                above += [D(o["s"])] if D(o["s"]) * mid > CAP_USD else []
        for m in x["action"].get("modifies") or ():
            if "limit" in m["order"]["t"]:
                assert MIN_USD <= D(m["order"]["s"]) * mid <= CAP_USD, m
    assert above == [qty_of(by["1"]["figures"]["ticket_size"])], above


@pytest.mark.skipif(not DRY, reason="OI_JOURNEY_DRY=1: the journey against the local stack, no order anywhere")
def test_dry_a_maximum_no_reduce_entry_fits_under_skips_the_reduce_and_runs_the_rest(stack, chrome, tmp_path):  # noqa: F811
    """A Profile's maximum so low that the Reduce's 22 $ cannot fit under it with a stop ≥ 1 % from the entry: said
    before anything is sent, the Reduce skipped as unproven with its reason, gesture 1 made in the 20 $ band, every
    other gesture run — never the whole journey stopped for it."""
    report, (_j, t) = _dry(stack, chrome, tmp_path, risk_max="0.25")
    by = {g["n"]: g for g in report["gestures"]}
    assert report["stopped"] is None and report["final"]["flat"] is True, report["stopped"]
    assert by["3"]["verdict"] == "SKIPPED" and "did not fit" in by["3"]["skipped"], by["3"]
    assert "Profile's maximum $0.25" in by["3"]["skipped"], by["3"]
    st = {g["gestures"][0]: g["status"] for g in report["guarantees"]}
    assert st["3"] == "unproven" and report["verdict"] == "PARTIAL"
    assert AIM[0] <= D(str(by["1"]["figures"]["ticket_notional"])) <= AIM[1], by["1"]["figures"]
    for n, said in (("1", "Order placed"), ("2a", "Stop updated"), ("2b", "Target updated"), ("4", "Closed"),
                    ("5a", "Order placed"), ("5b", "Order updated"), ("5c", "Cancelled")):
        assert by[n]["verdict"] == "PASS" and by[n]["message"] == said, (n, by[n])
    for g in report["gestures"]:
        if g.get("figures", {}).get("risk") is not None:
            assert D(str(g["figures"]["risk"])) <= D("0.22"), (g["n"], g["figures"])
    #: NO ENTRY ABOVE 20 $ SENT: the Reduce's allowance unused
    mid = stack.hl.mid
    for x in stack.hl.sent:
        for o in x["action"].get("orders") or ():
            if "limit" in o["t"] and not o["r"]:
                assert D(o["s"]) * mid <= CAP_USD, o
    say("NO FIT:", by["3"]["skipped"])


def _probed(stack, report, t):
    """GESTURE 0 OVER THE DOUBLE: three noops, signed by the product's signer with this browser's key (recovered to the
    account's agent), sent in that order — nothing else sent before gesture 1 —, their answers verbatim in the report."""
    from tests.test_orders_enable_journey import B, REAL
    (g,) = [g for g in report["gestures"] if g["n"] == "0"]
    assert g["verdict"] == "PASS", g["problems"]
    assert [a["case"] for a in g["probe"]] == ["fresh nonce", "same nonce again", "expired"]
    assert [parsed(a["body"]) for a in g["probe"]] == [DOCUMENTED_OK, {"status": "err", "response": "Invalid nonce: already used"},
                                                       {"status": "err", "response": "Action expired"}]
    kinds = [x["action"]["type"] for x in stack.hl.sent]
    first = kinds.index("noop")
    assert kinds[first:first + 3] == ["noop"] * 3 and "noop" not in kinds[first + 3:], kinds
    assert not {"order", "cancel", "batchModify"} & set(kinds[:first]), kinds   # before any order of the journey
    sent = stack.hl.sent[first:first + 3]
    assert [x["action"] for x in sent] == [NOOP] * 3 and sent[0] == sent[1] and sent[2]["nonce"] > sent[0]["nonce"]
    assert sent[2]["expiresAfter"] + PAST_BY_MS <= g["probe"][2]["sent_at_ms"]
    agent = stack.desk.trading._state(B).agent()["address"]
    assert g["figures"]["agent"] == agent
    if REAL:
        #: RECOVERED BY HYPERLIQUID'S OFFICIAL SDK ITSELF — never through the signed trading's modules (H7: only the
        #: relay imports them, `tests/test_orders_actions.py`'s WIRED)
        from eth_account import Account
        from eth_account.messages import encode_typed_data
        from hyperliquid.utils.signing import action_hash, construct_phantom_agent, l1_payload
        for x in (sent[0], sent[2]):
            data = l1_payload(construct_phantom_agent(action_hash(x["action"], None, x["nonce"], x["expiresAfter"]),
                                                      False))
            vrs = (x["signature"]["v"], int(x["signature"]["r"], 16), int(x["signature"]["s"], 16))
            assert Account.recover_message(encode_typed_data(full_message=data), vrs=vrs).lower() == agent
    assert "same nonce again: nonce" in t.read_text() and "Invalid nonce: already used" in t.read_text()
    kept = [json.loads(x) for x in (t.parent / "h4-noop-dry.jsonl").read_text().splitlines()]
    assert [{k: x[k] for k in ("case", "http", "body")} for x in kept] == [
        {k: a[k] for k in ("case", "http", "body")} for a in g["probe"]]


@pytest.mark.skipif(not DRY, reason="OI_JOURNEY_DRY=1: the journey against the local stack, no order anywhere")
def test_dry_h4_probe_alone(stack, chrome, tmp_path):  # noqa: F811
    """Gesture 0 alone: its three noops, nothing else sent, the account flat."""
    report, (_j, t) = _dry(stack, chrome, tmp_path, gestures=(0,))
    assert report["stopped"] is None and report["final"]["flat"] is True
    _probed(stack, report, t)
    assert len([x for x in stack.hl.sent if x["action"]["type"] == "noop"]) == 3
    assert {x["action"]["type"] for x in stack.hl.sent} <= {"noop", "updateLeverage", "approveAgent"}


@pytest.mark.skipif(not DRY, reason="OI_JOURNEY_DRY=1: the journey against the local stack, no order anywhere")
def test_dry_stay_on_the_signed_page_sends_nothing_and_checks_the_end_again(stack, chrome, tmp_path, monkeypatch):  # noqa: F811
    """`OI_JOURNEY_STAY_S`: after the gestures and their END check, the signed page left open, untouched — nothing sent
    to Hyperliquid meanwhile —, the report saying the stay and the page's requests, the END checked again after it."""
    monkeypatch.setattr(sys.modules[__name__], "STAY_S", int(os.environ.get("OI_JOURNEY_DRY_STAY_S") or 20))
    sent = []
    plain_exchange = stack.hl.exchange
    stack.hl.exchange = lambda payload: (sent.append((time.time(), payload["action"]["type"])), plain_exchange(payload))[1]
    report, (_j, t) = _dry(stack, chrome, tmp_path, gestures=(1, 4))
    stay = report["stay"]
    assert stay and stay["seconds"] == STAY_S and report["final"]["flat"] is True, report["final"]
    begun, ended = stay["from_s"], stay["to_s"]
    assert ended - begun >= STAY_S - 0.5 and not [x for x in sent if begun <= x[0] <= ended], sent
    assert f"stayed {STAY_S} s on the signed asset page" in t.read_text()
    say("STAY OBSERVED:", json.dumps(stay["requests"], sort_keys=True))


@pytest.mark.skipif(not DRY, reason="OI_JOURNEY_DRY=1: the journey against the local stack, no order anywhere")
def test_dry_not_signed_in_and_headless_it_stops_with_nothing_sent(stack, chrome):  # noqa: F811
    from tests.test_orders_enable_journey import B
    b, ctx = _dry_context(chrome, stack)
    try:
        report = Journey(ctx, stack.origin, B, lambda body: type(stack.hl).info(stack.hl, body)).run(False)
    finally:
        b.close()
    assert report["stopped"].startswith("not ready in this profile (sign in") and report["gestures"] == []
    assert stack.hl.sent == [] and report["final"]["flat"] is True


def test_the_go_s_bounds_refuse_a_ticket_before_its_press():
    """No browser, no network: the checks made on the ticket before « Place order », the price rule, a difference."""
    j = Journey.__new__(Journey)
    j.cap, mid = CAP_USD, D("10.5")
    ok = {"size_row": "1.43 AVAX · $15"}
    assert j.bounded(ok, mid, mid, {"stop": D("10.29")}) == D("1.43") * mid
    for st, prices, why in (({"size_row": "2 AVAX · $21"}, {}, "outside"), ({"size_row": "0.9 AVAX · $9"}, {}, "outside"),
                            ({"size_row": "—"}, {}, "not read"), (ok, {"stop": D("10.1")}, "beyond 3 %")):
        with pytest.raises(Stop, match=why):
            j.bounded(st, mid, mid, prices)
    #: THE REDUCE'S ENTRY ALONE UP TO 24 $, its 50 % and its rest each ≥ 10 $ — else stopped before the press
    big = {"size_row": "2.1 AVAX · $22"}
    assert j.bounded(big, mid, mid, {}, *REDUCE_AIM, REDUCE_CAP_USD) == D("2.1") * mid
    with pytest.raises(Stop, match="outside"):
        j.bounded(big, mid, mid, {})                                     # every other order: 20 $ at most
    with pytest.raises(Stop, match="outside|above"):
        j.bounded({"size_row": "2.4 AVAX · $25"}, mid, mid, {}, *REDUCE_AIM, REDUCE_CAP_USD)
    j.szd = 2
    assert j.halves(D("2.1"), mid) == (D("1.05"), D("1.05"))
    with pytest.raises(Stop, match="minimum"):
        j.halves(D("1.8"), mid)                                          # 9.45 $ each: nothing sent
    assert tick(D("10.2375"), 2) == D("10.238") and tick(D("0.726775"), 1) == D("0.72678")
    assert tick(D("97123.4"), 5) == D("97123")
    flat = {"drawn": True, "held": False, "order": False}
    assert compare(flat, {"position": D(0), "orders": [{"kind": "sl", "px": D("10")}]})
    assert compare(flat, {"position": D(0), "orders": []}) == []
