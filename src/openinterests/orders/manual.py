"""A MANUAL TRADE (manual trade process mandate §1.1, ratified by Vincent 2026-11-01): a record of the recommendations'
schema written by the trader's own gesture — `origin: "manual"`, no strategy, no version, nothing in the activation
register — kept APART under `recommendations/manual/`, as a wait is under `waiting/`, so that no reader of the
recommendations takes it for one: the Notifier never proposes it, no list counts it, it is never « Not taken ».

Its order goes through the common circuit as a recommendation's does — proposed under `MANUAL_KEY`
(`recommendations_telegram`), sealed « manual <id> », re-read at Confirm and at the send — in the CONTRACT'S FORM
(`ends: {contract: true, fails: []}`, the « no end » mark for its validity): ended by its events alone — Cancel, its
Target or its stop reached before the fill, the GO over, a Profile that no longer gives its sealed size —, never by
time, a version, a signal or a filter. Its risk is the Profile's max (`profile.attach`), never a strategy's fraction."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from decimal import Decimal as D
from decimal import InvalidOperation
from pathlib import Path

from openinterests.ideas import recommendations as recs

ORIGIN = recs.MANUAL
#: AN IMMEDIATE ENTRY'S CAP (mandate §1.3): the existing immediate entry, at most 1 % beyond the price the trader saw
MARKET_CAP = D("0.01")
KINDS = ("market", "limit")


class Refused(ValueError):
    """A manual trade not written, and why — in the product's words."""


def is_manual(r) -> bool:
    return isinstance(r, dict) and r.get("origin") == ORIGIN


def folder(root) -> Path:
    return recs.manual_dir(root)


def read(root) -> list:
    from openinterests.account import files as account_files
    if account_files.nobody():                          # nobody's render (a fresh root, no trader): no account's trades
        return []
    d = folder(root)
    return [json.loads(p.read_text()) for p in sorted(d.glob("*.json"))] if d.exists() else []


def live(root, coin: str, approval_dir=None) -> "dict | None":
    """THE ONE MANUAL TRADE OF A MARKET still under way (mandate §1.7: one preparation per asset), or None: not
    cancelled, and its last attempt not ended in the trader's log."""
    return next((m for m in read(root) if m["instrument"] == coin and m["status"] == "open"
                 and not ended(root, approval_dir, m)), None)


def ended(root, approval_dir, m: dict) -> bool:
    """A MANUAL TRADE OVER (mandate §1.4): cancelled; or its last attempt ended in the trader's log — no trade, not
    filled, or its position closed. A preparation not yet approved is under way; without the approval folder, or a
    register unread, it is under way too — UNKNOWN IS NEVER « ENDED »."""
    if recs.revoked(root, m["id"]):
        return True
    if approval_dir is None:
        return False
    from openinterests.notify import recommendations as rt
    from openinterests.execution.l4 import registry
    from openinterests.execution.l4.lifecycle import PROPOSEE
    from openinterests.execution import trader
    try:
        lines = registry.read(Path(approval_dir) / rt.INTENTIONS)
        trades = registry.read(trader.paths(root)["trades"])
        if lines["verdict"] not in (registry.INTACT, registry.ABSENT) \
                or trades["verdict"] not in (registry.INTACT, registry.ABSENT):
            return False
        tries = [l["intention_id"] for l in lines.get("lines") or () if l.get("event") == PROPOSEE
                 and rt.is_manual(l) and rt.rec_id_of(l) == m["id"]]
        return bool(tries) and any(l.get("intention_id") == tries[-1] and l.get("event") in ("closed", "no_trade")
                                   for l in trades.get("lines") or ())
    except Exception:                                   # noqa: BLE001 — unread: under way
        return False


def filled(root, approval_dir, m: dict) -> bool:
    """Did any attempt of the manual trade `m` fill, in the trader's log? Unread: True — an order that may have filled
    never gives its idea back (Trade Ideas mandate §4.3)."""
    if approval_dir is None:
        return True
    from openinterests.notify import recommendations as rt
    from openinterests.execution.l4 import registry
    from openinterests.execution.l4.lifecycle import PROPOSEE
    from openinterests.execution import trader
    try:
        lines = registry.read(Path(approval_dir) / rt.INTENTIONS)
        trades = registry.read(trader.paths(root)["trades"])
        if lines["verdict"] not in (registry.INTACT, registry.ABSENT) \
                or trades["verdict"] not in (registry.INTACT, registry.ABSENT):
            return True
        tries = {l["intention_id"] for l in lines.get("lines") or () if l.get("event") == PROPOSEE
                 and rt.is_manual(l) and rt.rec_id_of(l) == m["id"]}
        return any(l.get("intention_id") in tries and l.get("event") == "entry" for l in trades.get("lines") or ())
    except Exception:                                   # noqa: BLE001 — unread: may have filled
        return True


#: A PRICE AS IT IS SHOWN (manual trade mandate §0septies.1, 2026-11-03): « $76,541 » typed back is read; a decimal
#: comma too (« 6,94 », Vincent 2026-11-18) — the one rule of every typed number (`typed.plain`)
_PLAIN = re.compile(r"\d+(\.\d+)?")


def read_price(text) -> "D | None":
    """A price typed or shown, positive and finite, or None."""
    from openinterests.app.typed import plain
    p = plain(text)
    if p is None or not _PLAIN.fullmatch(p):
        return None
    try:
        x = D(p)
    except InvalidOperation:
        return None
    return x if x.is_finite() and x > 0 else None


def _price(text, what: str) -> D:
    if isinstance(text, D):
        x = text
    elif isinstance(text, (int, float)) and not isinstance(text, bool):
        x = D(str(text))
    else:
        x = read_price(text)
    if x is None or not x.is_finite() or x <= 0:
        raise Refused(f"the {what} is not a price")
    return x


def _leverage(x) -> int:
    try:
        lev = int(str(x))
    except ValueError:
        lev = 0
    if lev < 1:                                         # its bound, the asset's maximum, read where it is used
        raise Refused("the leverage is not a whole leverage")
    return lev


def _iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _text(x: D) -> str:
    return format(x.normalize(), "f")


def create(root, *, coin: str, direction: str, entry: dict, stop, target, now_ms: int,
           approval_dir=None, assisted_prices=None, page: bool = False, risk_usd=None, leverage=None,
           origin=None, size=None) -> dict:
    """THE RECORD OF A MANUAL TRADE, written once (`build`), one under way per market — with its assisted prices'
    options, recomputed until Confirm (§1.3). Refused, nothing written."""
    #: THE TRADER'S OWN PATH (the desk's, mandate §6.7: kept byte for byte) WRITES BOTH LEVELS: its order goes through the
    #: trader's circuit, which sizes, protects and exits by them — the optional levels of lot 4 are the signed path's
    if stop in (None, "") or target in (None, ""):
        raise Refused("the stop and the Target are set")
    m = build(coin=coin, direction=direction, entry=entry, stop=stop, target=target, now_ms=now_ms)
    #: ITS RISK FORCED FOR THIS TRADE (capital contract R6 §2.2): written with it, at most the max loss when sized
    #: (`profile.attach`); none: the Profile's
    if risk_usd is not None:
        m["forced_risk_usd"] = _text(_price(risk_usd, "risk"))
    #: ITS SIZE TYPED FOR THIS TRADE (Vincent, 2026-11-19): kept through every quote until Confirm, its risk with it
    if size is not None:
        m["forced_qty"] = _text(_price(size, "size"))
    #: ITS LEVERAGE CHOSEN FOR THIS TRADE (Vincent, 2026-11-10): at most the margin rule's (`margin.choose`)
    if leverage is not None:
        m["forced_leverage"] = _leverage(leverage)
    if assisted_prices:
        m["assisted"] = assisted_prices
    #: ITS IDEA (Trade Ideas mandate §7): the idea it was prepared from — its strategy and its four parts as they were at
    #: its birth, their fingerprint —, copied by the page at « Use this plan »; a free trade has none
    if origin:
        m["idea"] = _origin(origin)
    #: MADE IN A PAGE (2026-11-09, SOL): until Confirm it is that page's preparation, reset at the next visit as its
    #: draft was; one a tool writes (False) is kept — a record without the mark predates it, and is reset
    m["page"] = bool(page)
    if live(root, coin, approval_dir) is not None:
        raise Refused(f"a manual trade on {coin} is already prepared")
    d = folder(root)
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f".{m['id']}.tmp"
    tmp.write_text(json.dumps(m, sort_keys=True, indent=1) + "\n")
    os.replace(tmp, d / f"{m['id']}.json")
    return m


def build(*, coin: str, direction: str, entry: dict, stop, target, now_ms: int) -> dict:
    """THE RECORD OF A MANUAL TRADE, not written: Long or Short; `entry` `{"kind": "market", "price": <the price
    seen>}` — at once, at most 1 % beyond it — or `{"kind": "limit", "price"}` — a limit resting at that exact price
    (one at or past the price is refused by the ticket and its press, `moves.limit_refusal`, but its idea's bound,
    `at_its_bound`; a record knows no price); its stop and its Target at prices, on their sides of the entry; its Target a
    price level, fixed when the entry changes. The page's figures are those of this record (lot 2).
    EACH LEVEL OPTIONAL WHERE THE CONTRACT ALLOWS IT (framing 74, lot 4): the Target always (4A — R7 never requires one),
    `"target": None`; the stop only under R8 (4B, `revision.stop_optional`), `"stop": None`; a level given is checked
    on its side of the entry as before."""
    from openinterests.ideas.activations import DIRECTIONS
    from .revision import stop_optional
    if direction not in DIRECTIONS:
        raise Refused(f"{direction} orders are not delivered")
    kind = (entry or {}).get("kind")
    if kind not in KINDS:
        raise Refused("the entry is Market or Limit")
    px = _price(entry.get("price"), "entry")
    if stop in (None, "") and not stop_optional():
        raise Refused("the stop is not set")
    sl = None if stop in (None, "") else _price(stop, "stop")
    tp = None if target in (None, "") else _price(target, "Target")
    short = direction == "short"
    if sl is not None and ((sl <= px) if short else (sl >= px)):
        raise Refused(f"the stop {_text(sl)} is not {'above' if short else 'under'} the entry {_text(px)}")
    if tp is not None and ((tp >= px) if short else (tp <= px)):
        raise Refused(f"the Target {_text(tp)} is not {'under' if short else 'above'} the entry {_text(px)}")
    worst = (px * (1 - MARKET_CAP) if short else px * (1 + MARKET_CAP)) if kind == "market" else px
    m = {"schema": recs.SCHEMA, "origin": ORIGIN, "id": f"manual-{re.sub(r'[^A-Za-z0-9.-]', '-', coin)}-{now_ms}",
         "instrument": coin, "direction": direction, "status": "open", "issued_at": _iso(now_ms),
         "valid_until": _iso(recs.NO_END_MS), "valid_until_ms": recs.NO_END_MS,
         "entry": {"worst_entry": _text(worst), "reference_price": _text(px),
                   "how": (f"at most 1 % {'under' if short else 'over'} {_text(px)}" if kind == "market"
                           else f"a limit at {_text(px)}")},
         **({"order": {"kind": "limit", "price": _text(px)}} if kind == "limit" else {}),
         "stop": None if sl is None else _text(sl),
         "target": None if tp is None else {"price": _text(tp), "kind": "price"},
         "ends": {"contract": True, "fails": []}, "verdicts": [], "events": []}
    return m


#: AN IDEA'S ORIGIN AS A TRADE KEEPS IT (Trade Ideas mandate §7): its identity, its strategy, its version and fingerprint,
#: its close, and its parts as judged at its birth — bounded, each a known shape
_ORIGIN = {"idea": 160, "strategy": 40, "name": 60}


#: A TRADE SIGNAL'S ORIGIN (« Copy trade » of a Break / Bounce Ready, `app/signal_card.plan_of`): the system and the
#: hypothesis's identity — `<market>:<side>:<scenario>:<first contact ms>` (`hypotheses.identity`) —, nothing else. It
#: grants nothing: the server's pre-send control judges the signal it names at the press and at the entry's own step
#: (`web_decide.Desk._entry_check`, `hypotheses_pass.pre_send`), and the bound it may pass is the registry's
#: (`Desk._at_its_bound`), never the page's
SIGNAL_SYSTEM = "break-bounce"
SIGNAL_ID = re.compile(r"[A-Za-z0-9:._-]{1,80}:(long|short):(break|bounce):\d{1,15}")


def is_signal(o) -> bool:
    """The origin a Trade Signal's « Copy trade » wrote (`_origin`)."""
    return isinstance(o, dict) and "signal" in o


def _origin(o) -> dict:
    if not isinstance(o, dict):
        raise Refused("an origin is an idea")
    if "signal" in o:
        if set(o) != {"signal", "system"} or o.get("system") != SIGNAL_SYSTEM or not isinstance(o.get("signal"), str) \
                or not SIGNAL_ID.fullmatch(o["signal"]):
            raise Refused("an origin names its signal and its system")
        return {"signal": o["signal"], "system": SIGNAL_SYSTEM}
    out = {}
    for k, n in _ORIGIN.items():
        if not isinstance(o.get(k), str) or not 0 < len(o[k]) <= n:
            raise Refused("an origin names its idea and its strategy")
        out[k] = o[k]
    for k in ("version", "close_ms"):
        if not isinstance(o.get(k), int) or isinstance(o.get(k), bool):
            raise Refused("an origin has its version and its close")
        out[k] = o[k]
    if not isinstance(o.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", o["sha256"]):
        raise Refused("an origin has its fingerprint")
    out["sha256"] = o["sha256"]
    parts = o.get("parts")
    if not isinstance(parts, list) or not parts or len(parts) > 8 or len(json.dumps(parts)) > 4000 \
            or not all(isinstance(p, dict) and p.get("role") in ("context", "precondition", "setup") for p in parts):
        raise Refused("an origin has its four parts")
    out["parts"] = parts
    #: ITS END, ITS LEVELS AND ITS NETWORK, IMMUTABLE (framing 61 §5.2): the idea's validity end — the order born from it
    #: ends there (`recs.as_plan`, `idea_end_ms`) —, its Stop and Target apart from the trade's, the network that judges
    #: it. An origin written before the rule has none: its order keeps no end (« a rule never judges an earlier order »)
    if "valid_until_ms" in o:
        end = o["valid_until_ms"]
        if not isinstance(end, int) or isinstance(end, bool) or end <= out["close_ms"] \
                or o.get("network") not in ("mainnet", "testnet"):
            raise Refused("an origin has its end and its network")
        out.update(valid_until_ms=end, stop=_text(_price(o.get("stop"), "stop")),
                   target=_text(_price(o.get("target"), "Target")), network=o["network"])
    return out


# -- the preparation of an asset (manual trade process mandate, revision 6, §0quinquies.8, lot 2) ------------------

#: ONE PREPARATION PER ASSET, kept apart: what the page holds before Approve — its side, Market or Limit, the prices
#: set so far. It is no manual trade: nothing reads it but the page and Markets' « Manual » tag; Approve writes the
#: record (`create`) from it.
DRAFTS = "drafts"
SIDES = ("long", "short")


def _slug(coin: str) -> str:
    return re.sub(r"[^A-Za-z0-9.-]", "-", coin)


def draft_path(root, coin: str) -> Path:
    return folder(root) / DRAFTS / f"{_slug(coin)}.json"


def _rev_path(root, coin: str) -> Path:
    return folder(root) / DRAFTS / f".{_slug(coin)}.rev"


def revision(root, coin: str) -> int:
    """AN ASSET'S PREPARATION REVISION, WHICH ONLY GROWS (GPT review of #1223's closure: dropped then made again, it
    restarted at 1 and an old tab's revision 1 changed the new one): kept beside the drafts, across drops."""
    try:
        kept = int(_rev_path(root, coin).read_text().strip() or 0)
    except (OSError, ValueError):
        kept = 0
    try:
        own = int((json.loads(draft_path(root, coin).read_text()) or {}).get("rev") or 0)
    except (OSError, ValueError, AttributeError):
        own = 0
    return max(kept, own)


def _set_revision(root, coin: str, rev: int) -> None:
    p = _rev_path(root, coin)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f"{p.name}.tmp")
    tmp.write_text(f"{int(rev)}\n")
    os.replace(tmp, p)


def draft(root, coin: str) -> "dict | None":
    try:
        got = json.loads(draft_path(root, coin).read_text())
    except (OSError, ValueError):
        return None
    return got if isinstance(got, dict) and got.get("coin") == coin else None


def drafts(root) -> dict:
    d = folder(root) / DRAFTS
    out = {}
    for p in sorted(d.glob("*.json")) if d.exists() else ():
        try:
            got = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(got, dict) and isinstance(got.get("coin"), str):
            out[got["coin"]] = got
    return out


def _typed(x, what: str) -> "str | None":
    if x in (None, ""):
        return None
    return _text(_price(x, what))


def save_draft(root, coin: str, changes: dict, *, now_ms: int) -> dict:
    """THE PREPARATION AS THE PAGE LEAVES IT: `changes` over what was kept — `direction` Long or Short, `kind` Market
    or Limit, `entry` (a limit's price), `stop`, `target`, each a price or empty; a price not a number refused, nothing
    written. A Market entry keeps no price: its price is the market's at Approve."""
    d = dict(draft(root, coin) or {"coin": coin, "direction": "long", "kind": "market"})
    #: THE REVISION A PAGE CHANGES (independent review of #1223): reset by another page since, the change is refused —
    #: never a preparation rebuilt on a default under the trader's eyes; the asset's revision, never the draft's alone
    now_rev = revision(root, coin)
    if "base" in changes and str(changes["base"]) != str(now_rev):
        raise Refused("changed in another page")
    if "direction" in changes:
        if changes["direction"] not in SIDES:
            raise Refused("Long or Short")
        #: A CHANGE OF SIDE EMPTIES THE OTHER SIDE'S PRICES (Vincent, 2026-11-06, HYPE: a short's stop and Target kept
        #: under « Market buy »): a limit's entry, the stop and the Target, their origins with them
        if changes["direction"] != d.get("direction"):
            for k in ("entry", "stop", "target"):
                for x in (k, f"{k}_from", f"{k}_opt", f"{k}_why"):
                    d.pop(x, None)
            d.pop("origin", None)                       # another side is no longer the idea's plan
        d["direction"] = changes["direction"]
    if "kind" in changes:
        if changes["kind"] not in KINDS:
            raise Refused("Market or Limit")
        d["kind"] = changes["kind"]
    #: « USE THIS PLAN » (Trade Ideas mandate §5.3, §7): the idea's plan and its origin, from the page — kept with the
    #: preparation until Approve writes them on the trade; nothing in it is ever read again from the ideas
    if "origin" in changes:
        d["origin"] = _origin(changes["origin"]) if changes["origin"] else None
    #: THE RISK FORCED FOR THIS TRADE (Portfolio mandate rev. 3 §1.6; R6 §2.2): a positive dollar amount, or empty for
    #: the Profile's; its cap, the max loss, is the sizing's (`profile.attach`), read when the figures are computed
    if "risk" in changes:
        d["risk"] = None if changes["risk"] in (None, "") else _text(_price(changes["risk"], "risk"))
        d["size"] = None
    #: THE SIZE TYPED FOR THIS TRADE (Vincent, 2026-11-19: « Il faudrait pouvoir définir la size »): a positive quantity
    #: of the coin, or empty for the Profile's; its risk — the size × the distance to the stop at the quote — is the risk
    #: forced for this trade (R6 §2.2), read when the figures are computed. The last of Size and Risk typed holds
    if "size" in changes:
        d["size"] = None if changes["size"] in (None, "") else _text(_price(changes["size"], "size"))
        d["risk"] = None
    #: THE LEVERAGE CHOSEN FOR THIS TRADE (Vincent, 2026-11-10: « on doit pouvoir changer le leverage »): a whole
    #: leverage, or empty for the margin rule's — never above it (`margin.choose`)
    if "lev" in changes:
        d["lev"] = None if changes["lev"] in (None, "") else _leverage(changes["lev"])
    for k, what in (("entry", "entry"), ("stop", "stop"), ("target", "Target")):
        if k in changes:
            d[k] = _typed(changes[k], what)
            #: ITS ORIGIN, when chosen in its menu (« EMA 50 · 4H »): said in the menu only; a price typed has none
            src = str(changes.get(f"{k}_from") or "").strip()[:60]
            d[f"{k}_from"] = src or None
            #: AN ASSISTED ENTRY OR STOP KEEPS ITS OPTION — its name, its unit, the close it was computed at — to be
            #: recomputed at each close of that unit until Confirm (§1.3); a typed price and the Target keep none
            d[f"{k}_opt"] = _option(changes.get(f"{k}_opt")) if k != "target" and src else None
            #: AN ASSISTED PRICE NO LONGER USABLE (not read, gone, wrong side at its unit's last close): its choice kept,
            #: why said — Approve waits until it is usable again or the trader chooses otherwise
            why = str(changes.get(f"{k}_why") or "").strip()[:80]
            d[f"{k}_why"] = why if why and d[f"{k}_opt"] else None
    #: THE IDEA'S BOUND, AS « COPY TRADE » SENDS IT BESIDE ITS ENTRY (Trade Ideas mandate §5.3: « la borne tient jusqu'à
    #: l'envoi et au carnet » — inside it, the order fills at once, never beyond it): the one limit allowed at or past
    #: the price while the Entry is still that bound (`at_its_bound`) — never read from the Entry itself: a price typed
    #: while the gesture was in flight is merged into the same change (Codex adversarial review of f48cdbd5). An Entry
    #: set by any other change — typed, chosen, dragged — is the trader's own price
    #: A COPIED TRADE WHOSE STOP IS EMPTIED IS NO LONGER THE IDEA'S (adversarial review of R8's final text, finding 3: its
    #: idea named, its bound passed, on a plan without the idea's stop): its origin gone — a manual trade, no pass at the
    #: bound (below)
    if "stop" in changes and not d.get("stop"):
        d.pop("origin", None)
    if "bound" in changes:
        d["bound"] = _typed(changes["bound"], "entry") if changes.get("origin") else None
    elif "entry" in changes:
        d["bound"] = None
    #: A TRADE SIGNAL'S COPY TURNED MARKET IS NO LONGER ITS PLAN (adversarial review of 8f3ff675, M1: it could fill past
    #: the zone's worst price): its origin gone — a manual trade, as a side changed or a stop emptied
    if d["kind"] == "market" and is_signal(d.get("origin")):
        d.pop("origin", None)
    if d["kind"] == "market" or not d.get("origin"):
        d.pop("bound", None)
    if d["kind"] == "market":
        d.pop("entry", None)
        d.pop("entry_from", None)
    d = {k: v for k, v in d.items() if v is not None}
    d["at_ms"] = int(now_ms)
    #: MADE IN A PAGE: a visit's end resets it (Vincent's test, 2026-11-08)
    if changes.get("page") is True:
        d["page"] = True
    #: EACH SAVE ITS REVISION (GPT review of #1223): a page left names the preparation it left, never a newer one
    d["rev"] = now_rev + 1
    _set_revision(root, coin, d["rev"])
    p = draft_path(root, coin)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text(json.dumps(d, sort_keys=True, indent=1) + "\n")
    os.replace(tmp, p)
    return d


def at_its_bound(d: dict, held) -> bool:
    """A LIMIT AT ITS IDEA'S BOUND (« Copy trade », Trade Ideas mandate §5.3): the preparation's Entry the bound its idea's
    plan set, unchanged since — at or past the price it fills at once by design, never beyond the bound. Any other limit
    at or past the price is refused (`moves.limit_refusal`). `held`: THE BOUND AS THE SERVER HOLDS IT (Codex adversarial
    review of #1540: the origin and the bound are the page's, a page can forge them) — the live idea the origin names,
    of this market and this side, live now (`idea_bound`), or None: no pass. The preparation's own bound only marks an Entry
    « Copy trade » set (an Entry typed since clears it); the Entry is compared with the server's."""
    e = d.get("entry")
    if not (held and d.get("origin") and d.get("kind") == "limit" and d.get("bound") and e):
        return False
    try:
        return D(str(e)) == D(str(held))
    except InvalidOperation:
        return False


def idea_bound(idea, origin, *, coin: str, direction, now_ms: int) -> "str | None":
    """THE BOUND « COPY TRADE »'S PASS MAY USE (Trade Ideas mandate §5.3; Codex adversarial review of #1540: the origin
    and the bound in a preparation are the page's): the plan's entry of `idea`, the live record the server holds
    (`pages.live_idea`) — only when it is the idea the origin names, of this market and this side, not past its validity
    end now (the hourly pass marks an end late), and when the origin carries the idea's own end, close, Stop, Target and
    network: what judges the idea dead before the send (`recs.as_plan`, `idea_dead`) is then the server's, never omitted
    or moved by the page. None otherwise: no pass."""
    if not isinstance(idea, dict) or not isinstance(origin, dict):
        return None
    if idea.get("id") != origin.get("idea") or idea.get("coin") != coin or idea.get("direction") != direction:
        return None
    try:
        end, plan = int(idea["valid_until_ms"]), idea["plan"]
        if now_ms >= end:
            return None
        if origin.get("valid_until_ms") != end or origin.get("close_ms") != int(idea["close_ms"]) \
                or origin.get("network") != "mainnet" or D(str(origin.get("stop"))) != D(str(plan["stop"])) \
                or D(str(origin.get("target"))) != D(str(plan["target"])):
            return None
        return str(plan["entry"])
    except (KeyError, TypeError, ValueError, InvalidOperation):
        return None


#: THE UNITS AN ASSISTED PRICE IS COMPUTED ON (A7), their period
UNIT_MS = {"1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}


def _option(o) -> "dict | None":
    if not isinstance(o, dict) or o.get("unit") not in UNIT_MS:
        return None
    try:
        out = {"name": str(o["name"])[:60], "unit": o["unit"], "close_ms": int(o["close_ms"])}
    except (KeyError, TypeError, ValueError):
        return None
    #: A FIB'S PRICE KEEPS ITS MOVE (R2, reviews/47): never recomputed, drawn again at the next opening
    move = frozen_move(o.get("move"))
    return dict(out, move=move) if move else out


def frozen_move(o) -> "dict | None":
    """A MOVE KEPT WITH THE PRICE TAKEN ON IT (R2, reviews/47, ratified by Vincent 2026-11-07): `{"low", "high",
    "t_low", "t_high", "unit"}`, its low under its high, or None."""
    if not isinstance(o, dict) or o.get("unit") not in UNIT_MS:
        return None
    try:
        low, high = D(str(o["low"])), D(str(o["high"]))
        t_low, t_high = int(o["t_low"]), int(o["t_high"])
    except (KeyError, TypeError, ValueError, ArithmeticError, InvalidOperation):
        return None
    if not (low.is_finite() and high.is_finite() and D(0) < low < high):
        return None
    return {"low": format(low.normalize(), "f"), "high": format(high.normalize(), "f"), "t_low": t_low,
            "t_high": t_high, "unit": o["unit"]}


def last_close(unit: str, now_ms: int) -> int:
    """The last close of `unit` at `now_ms`."""
    return int(now_ms) // UNIT_MS[unit] * UNIT_MS[unit]


def assisted(d: dict) -> dict:
    """THE ASSISTED PRICES OF A PREPARATION OR A RECORD, `{key: option}` — an Entry only for a limit."""
    if "assisted" in d:
        return dict(d["assisted"] or {})
    return {k: dict(d[f"{k}_opt"], words=d.get(f"{k}_from")) for k in ("entry", "stop")
            if d.get(f"{k}_opt") and (k != "entry" or d.get("kind") == "limit")}


def unusable(d: dict) -> "str | None":
    """« EMA 50 · 4H: above the price » — the first assisted price of the preparation no longer usable, or None."""
    for k in ("entry", "stop"):
        if d.get(f"{k}_why") and d.get(f"{k}_opt") and (k != "entry" or d.get("kind") == "limit"):
            return f"{d[f'{k}_opt']['name']}: {d[f'{k}_why']}"
    return None


def stale(options: dict, now_ms: int) -> "str | None":
    """THE UNIT WHOSE CLOSE CAME AFTER AN ASSISTED PRICE WAS COMPUTED (« 4H »), or None: Approve and Confirm wait for
    its recomputation (§1.3, until Confirm)."""
    late = [o["unit"] for o in options.values() if last_close(o["unit"], now_ms) > int(o["close_ms"])]
    return {"1h": "1H", "4h": "4H", "1d": "1D"}[late[0]] if late else None


def drop_draft(root, coin: str, *, base=None) -> bool:
    """The preparation dropped, its revision grown past it: a page holding it can no longer change what follows. With
    `base`, only the preparation of that revision (a visit's reset names the one it saw): a newer one is kept."""
    now_rev = revision(root, coin)
    if base is not None and str(base) != str(now_rev):
        return False
    try:
        draft_path(root, coin).unlink()
    except FileNotFoundError:
        pass
    _set_revision(root, coin, now_rev + 1)
    return True
