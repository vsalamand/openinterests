"""THE USAGE EVENTS — lot A0, the Admin's minimal collection (framing `openinterests-reviews/77-trade-like-a-machine/v2/
build/D1/KPI.md`, « La collecte minimale (lot A0) »; Vincent, 2026-11-30: « Réutilise les données existantes et ajoute
uniquement la collecte minimale indispensable » ; « Les données d'usage sont agrégées globalement, sans exposer de comptes
individuels »).

One append-only file a day per network, written by the decisions service alone (`start`, at its start):

    <root>/<network>/events/YYYY-MM-DD.jsonl      {"t": ms, "kind": …, "acct": …, "id": …, …}, one ASCII JSON line each

where `<root>` is the Momentum data root (`OI_MOMENTUM_DIR`, `<state>/momentum-breakout`).

THE KINDS, EACH FOR A KPI ROW OF KPI.md, and nothing else (Vincent, O44 and the review of 2026-11-30: a kind no KPI uses
is not collected — `seen_day`, `press`, `enable`, `disable` and `closed` are not):
- `signin` — Total users (distinct `acct`);
- `placed{order, coin, idea, system_id, version, setup_id}` — Active traders, Orders placed, Ideas taken, Traders using
  ideas, Orders from ideas: an entry order accepted by Hyperliquid; `idea` the idea's id, whose publication instant is in
  the ideas' book or the registry, so an idea is counted taken whatever the period between the two;
- `filled{order, notional_usd, fees_usd}` — Trading volume, Orders filled: ONE PER EXECUTION (its Hyperliquid trade id),
  so a fill counted once whatever the passes, the partial fills or the replays; `order` joins it to its `placed`;
- `refused{gesture, why}` — Operations › Components, the order path: a refusal of the relay, its words without a figure.

EXACT DESPITE REPLAYS: every line has `id`, the same for the same fact — the sign-in's session, the order's entry cloid,
the execution's trade id, the refused request's gesture id and step — so a reader counts distinct ids and a fact written
twice (a pass replayed after a crash) is counted once.

NO ACCOUNT IN IT: `acct`, `id` and `order` are HMAC-SHA256 under a random key of this machine (`KEY_FILE`, born at the
first event, mode 0600, under the Momentum data root): the lower-cased address, the fact's reference, the entry's cloid —
never one of them in clear (a cloid or a trade id is public on Hyperliquid beside its address). The key is never logged,
never in an answer, never sent; it leaves the machine only inside Mainnet's encrypted backup (`scripts/machine/
state_backup.py`, `SEALED_ONLY`) — Testnet's backup, in clear, never carries it (a Testnet restored counts its accounts
again under a new key). No field holds an address (a line that would is dropped) nor a Profile value; the only amounts are
the notional and the fees of the product's own executions.

NEVER THE ORDER PATH'S BEHAVIOUR (capital column; Vincent, O43): the hooks call `emit`, `placed` and `refused`, which
only put a tuple in a bounded queue — no disk, no wait, no exception out of them, whatever happens. A thread of its own
writes; it imports nothing of the orders and calls nothing back: no write can retry, re-enter or repeat an order. Full,
the event is dropped. A writer that fails or hangs loses events, said once in the log, and never holds a request.

THE WRITE, the system registry's (`ideas/registry.py` `append`, lot C2, not on `main` yet — the same few lines, here,
shared with `passes.jsonl` and `health.jsonl`): O_APPEND, never a truncation, a torn last line closed first, fsync."""
from __future__ import annotations

import atexit
import hashlib
import hmac
import json
import logging
import os
import queue
import re
import secrets
import threading
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

_log = logging.getLogger(__name__)

#: THE KINDS AND THEIR FIELDS — closed; `t`, `kind`, `acct` and `id` on every line
KINDS = {
    "signin": (),
    #: `modified`: « Modify order »'s placement again — a new order at Hyperliquid (its own cloid, which its fills name),
    #: the same order of the user's: « Orders placed » counts those without it, « Orders filled » joins either
    "placed": ("order", "coin", "idea", "system_id", "version", "setup_id", "modified"),
    "filled": ("order", "notional_usd", "fees_usd"),
    #: `class` (O46, KPI.md « États des composants »): `functional` — the product refusing by its rule (one trade per
    #: market, the GO, the bound, entries paused, new figures, nothing to close…) — or `technical` — Hyperliquid or the
    #: relay unread, a signature not the account's, the read budget full, a malformed or unknown refusal
    "refused": ("gesture", "why", "class"),
}
#: THE FIELDS WRITTEN KEYED, NEVER IN CLEAR (a cloid is public on Hyperliquid beside its address)
KEYED = ("order",)
DIR = "events"
KEY_FILE = "usage-hmac-key"
#: AT MOST THIS MANY EVENTS WAITING FOR THE WRITER; past it, dropped
QUEUED = 10_000
TEXT_MAX = 160
_ADDRESS = re.compile(r"0x[0-9a-fA-F]{40}")

_sink = None                     # (root, network) once `start`ed — the decisions service's; None: nothing written
_queue: "queue.Queue" = queue.Queue(maxsize=QUEUED)
_thread = None
_guard = threading.Lock()
_said: set = set()
_keys: dict = {}
_keys_guard = threading.Lock()   # the writer's alone


def _say_once(what: str, exc: "BaseException | None" = None) -> None:
    """A failure said once per kind of it — its type only, never an address, a value nor the key."""
    tag = (what, type(exc).__name__ if exc else "")
    if tag in _said:
        return
    _said.add(tag)
    _log.warning("usage events: %s%s — events may be lost, the request served as ever", what,
                 f" ({type(exc).__name__})" if exc else "")


# -- the shared write -------------------------------------------------------------------------------------------------

def line(obj: dict) -> str:
    """One ASCII JSON line: no byte to tear inside a character, no U+2028 for a reader to split on."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":")) + "\n"


def append(path, objs) -> int:
    """Appends each object as one line of `path` — O_APPEND, a torn last line closed first, fsync. Returns how many."""
    p = Path(path)
    texts = [line(o) for o in objs]
    if not texts:
        return 0
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(p, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        size = os.fstat(fd).st_size
        torn = size > 0 and os.pread(fd, 1, size - 1) != b"\n"
        data = (("\n" if torn else "") + "".join(texts)).encode("ascii")
        while data:                                     # a short write finished, never lost in silence
            data = data[os.write(fd, data):]
        os.fsync(fd)
    finally:
        os.close(fd)
    return len(texts)


# -- the key and the digests ------------------------------------------------------------------------------------------

def key(root) -> bytes:
    """THIS MACHINE'S KEY: read, else born once — 32 random bytes, hex, mode 0600, linked into place so that two writers
    never see half of one, and one never replaced. Unreadable or malformed: ValueError, nothing written over it."""
    p = Path(root) / KEY_FILE
    with _keys_guard:
        if str(p) in _keys:
            return _keys[str(p)]
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_name(f".{KEY_FILE}.{secrets.token_hex(8)}.tmp")
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                os.write(fd, secrets.token_hex(32).encode())
                os.fsync(fd)
            finally:
                os.close(fd)
            try:
                os.link(tmp, p)                          # never over an existing key
            except FileExistsError:
                pass
            finally:
                os.unlink(tmp)
        fd = os.open(p, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            text = os.read(fd, 200).decode("ascii", "replace").strip()
        finally:
            os.close(fd)
        if not re.fullmatch(r"[0-9a-f]{64}", text):
            raise ValueError("the usage key is not 64 hex characters")
        _keys[str(p)] = bytes.fromhex(text)
        return _keys[str(p)]


def keyed(k: bytes, text: str) -> str:
    return hmac.new(k, str(text).encode(), hashlib.sha256).hexdigest()


# -- the events -------------------------------------------------------------------------------------------------------

def start(root, net: str) -> None:
    """The decisions service's events, written under `root` for `net` from now on, by a thread of their own."""
    global _sink, _thread
    if net not in ("testnet", "mainnet"):
        raise ValueError(f"{net!r}: testnet or mainnet")
    with _guard:
        _sink = (Path(root), net)
        if _thread is None or not _thread.is_alive():
            _thread = threading.Thread(target=_drain_forever, name="usage-events", daemon=True)
            _thread.start()


def start_here(root) -> bool:
    """`start` on the network this process declares (`OI_NETWORK`) — the decisions service's; never raises."""
    try:
        net = os.environ.get("OI_NETWORK", "")
        if net not in ("testnet", "mainnet"):
            raise ValueError("no network declared")
        start(root, net)
        return True
    except Exception as exc:                            # noqa: BLE001 — the service starts without its usage events
        _say_once("not started", exc)
        return False


def stop() -> None:
    """No event written from now on (tests); those queued are dropped."""
    global _sink
    with _guard:
        _sink = None
    while True:
        try:
            _queue.get_nowait()
            _queue.task_done()
        except queue.Empty:
            return


def _value(v):
    if v is None or isinstance(v, bool) or isinstance(v, int):
        return v
    if isinstance(v, Decimal):
        return f"{v:f}"
    if isinstance(v, str):
        if _ADDRESS.search(v):
            raise ValueError("an address in a usage field")
        return v[:TEXT_MAX]
    raise ValueError(f"a usage field is text, a number or null, not {type(v).__name__}")


def emit(kind: str, address, *, ref=None, at_ms=None, **fields) -> None:
    """The event queued for the writer — NEVER RAISES, never waits, never touches the disk: whatever fails, dropped.
    `ref`: what names the fact (its `id`, keyed); none, its instant. `at_ms`: when the fact happened (an execution's own
    instant — its day's file, whatever pass reads it, the same in a replay); none, now."""
    try:
        sink = _sink
        if sink is None:
            return
        if kind not in KINDS or set(fields) - set(KINDS[kind]):
            raise ValueError("an event outside the list")
        if not isinstance(address, str) or not _ADDRESS.fullmatch(address):
            raise ValueError("an event names its account's address")
        now_ms = int(time.time() * 1000)
        if at_ms is not None:
            if not isinstance(at_ms, int) or isinstance(at_ms, bool) or at_ms <= 0:
                raise ValueError("an event's instant is in milliseconds")
            now_ms = at_ms
        row = {k: (fields.get(k) if k in KEYED else _value(fields.get(k))) for k in KINDS[kind]}
        _queue.put_nowait((sink, now_ms, kind, address.lower(), str(now_ms if ref is None else ref), row))
    except queue.Full as exc:
        _say_once("queue full, event dropped", exc)
    except Exception as exc:                            # noqa: BLE001 — never the request's failure
        _say_once(f"{kind} not queued", exc)


def path(root, net: str, t_ms: int) -> Path:
    day = datetime.fromtimestamp(t_ms / 1000, timezone.utc).strftime("%Y-%m-%d")
    return Path(root) / net / DIR / f"{day}.jsonl"


def write(item) -> None:
    """One queued event written (the writer thread's)."""
    (root, net), t_ms, kind, address, ref, row = item
    k = key(root)
    out = {"t": t_ms, "kind": kind, "acct": keyed(k, address), "id": keyed(k, f"{kind}|{address}|{ref}")[:32]}
    for f, v in row.items():
        out[f] = (keyed(k, v)[:32] if isinstance(v, str) and v else None) if f in KEYED else v
    append(path(root, net, t_ms), [out])


def _drain_forever() -> None:
    while True:
        item = _queue.get()
        try:
            write(item)
        except Exception as exc:                        # noqa: BLE001 — said once, the next event tried
            _say_once("event not written", exc)
        finally:
            _queue.task_done()


def drain(timeout_s: float = 5.0) -> bool:
    """Waits until every queued event is written or dropped — tests, and the process's exit. True when done."""
    end = time.monotonic() + timeout_s
    while _queue.unfinished_tasks:
        if time.monotonic() > end:
            return False
        time.sleep(0.005)
    return True


atexit.register(lambda: drain(1.0))


# -- what the order path and the journal hand over, read here so that nothing of it can raise there -------------------

def _why(say) -> str:
    """A refusal's words, its figures and hex removed — never an amount of a Profile, never an address."""
    text = re.sub(r"0x[0-9a-fA-F]*", "0x", str(say or "no reason said"))
    return re.sub(r"(?<![0-9A-Za-z])0x|\d+(?:[.,]\d+)*", lambda m: m.group(0) if m.group(0) == "0x" else "#",
                  text)[:80]


#: THE RELAY'S WORDS FOR WHAT IS NOT THE PRODUCT'S RULE (`relay`): its generic refusal (a malformed request, an id
#: unknown or expired), Hyperliquid's own refusal of an approval, Hyperliquid unread, the read budget full
#: — AND, WHERE ONE WORD COVERS A DECISION AND A FAILURE, TECHNICAL (adversarial review of O46: the wrong class that
#: matters is a failure read as a rule): « Trading is not open. » (no GO, or a GO or release unreadable — `_not_open`),
#: « Above $0 … » (`_cap`, a GO unread), « Changed. » and « Not available » (a write raced, a service without its desk)
TECHNICAL_SAYS = ("Refused.", "Refused by Hyperliquid.", "Unavailable.", "Trading is not open.", "Changed.",
                  "Not available", "Expired.")
TECHNICAL_STARTS = ("Busy", "Above $0 ", "Unavailable")


def refusal_class(status, say) -> str:
    """O46: `functional` only for a refusal the product decides by rule — a 403, 404 or 409 in its own words —; anything
    else `technical`: a 5xx (Hyperliquid or the relay unread), a 401 (a signature not the account's), a 400 (malformed),
    the relay's words for what is not its rule (`TECHNICAL_SAYS`, `TECHNICAL_STARTS`), any status or path not known."""
    said = str(say or "")
    if status in (403, 404, 409) and said and said not in TECHNICAL_SAYS and not said.startswith(TECHNICAL_STARTS):
        return "functional"
    return "technical"


def refused(address, path, body, clock, out, status=None) -> None:
    """A refusal of the relay (`relay.Trading.answer`, its « refused » line): its gesture, its words and its class; its
    `id` the request's gesture id or prepared step and its step — none, its instant."""
    try:
        body = body if isinstance(body, dict) else {}
        gesture = getattr(clock, "kind", None) or body.get("gesture") or "leverage"
        named = body.get("gid") or body.get("id")
        ref = f"{path}|{named}|{getattr(clock, 'step', '')}" if isinstance(named, str) and named else None
        say = (out or {}).get("say")
        emit("refused", address, ref=ref, gesture=str(gesture)[:20], why=_why(say),
             **{"class": refusal_class(status, say)})
    except Exception as exc:                            # noqa: BLE001
        _say_once("refused not queued", exc)


def failed(address, gesture, why, *, ref=None) -> None:
    """A FAILURE INSIDE A GESTURE (O46/O47: the order path's health counts them), always `technical`: a send Hyperliquid
    refused (`relay._exchange`). The relay answers 200 there — the gesture goes on or ends with its words —, so the
    « refused » line of `answer` never sees it."""
    try:
        emit("refused", address, ref=ref, gesture=str(gesture or "")[:20], why=_why(why), **{"class": "technical"})
    except Exception as exc:                            # noqa: BLE001
        _say_once("failed not queued", exc)


def step_refused(address, seq, why, *, ref=None, technical=False) -> None:
    """A STEP NOT GIVEN TO SIGN OR NOT POSTED (`relay._prepared`, `relay._relay_step`), or ended by the minute full
    (`_step`, `_spread`), or sent without an answer — answered 200 or 404 to the page, never an `answer` « refused »:
    `technical` when the relay says so (Hyperliquid unread, no answer, its expiry passed, the minute full), else as its
    words say (`refusal_class`)."""
    try:
        seq = seq if isinstance(seq, dict) else {}
        gesture = "modify" if seq.get("then") or seq.get("replaces") else seq.get("kind") or "step"   # `relay._kind`
        cls = "technical" if technical else refusal_class(409, why)
        emit("refused", address, ref=ref, gesture=str(gesture)[:20], why=_why(why), **{"class": cls})
    except Exception as exc:                            # noqa: BLE001
        _say_once("step refusal not queued", exc)


def placed(address, seq) -> None:
    """An entry placed (`relay._put`): named by its entry's cloid, its market, its idea and the system, version and
    setup its ticket carried. « Modify order »'s placement again (`replaces`): `modified`, so that its fills join it
    and « Orders placed » never counts it twice."""
    try:
        cloid = (seq.get("cloids") or {}).get("entry")
        src = seq.get("source") if isinstance(seq.get("source"), dict) else {}
        version = src.get("version")
        text = lambda v: v if isinstance(v, str) else None                                   # noqa: E731
        emit("placed", address, ref=cloid, order=text(cloid), coin=str(seq.get("coin") or "")[:40],
             idea=text(seq.get("idea")), system_id=text(src.get("system_id")),
             version=version if isinstance(version, (int, str)) and not isinstance(version, bool) else None,
             setup_id=text(src.get("setup_id")), modified=bool(seq.get("replaces")))
    except Exception as exc:                            # noqa: BLE001
        _say_once("placed not queued", exc)


def journal(address, before: dict, after: dict, rows: dict) -> None:
    """The journal's pass (`orders.journal.reconcile`), compared with what it held before it: each execution new to a
    trade, one `filled` — named by its trade id, its notional and fees, its order the trade's entry cloid. `before`:
    {trade: its tids} OF THE TRADES THIS PASS JUDGED — those alone (review of lot A0: a final trade, not judged, never
    written again); `rows`: Hyperliquid's fills by tid. Each line at its execution's own instant."""
    try:
        for k in sorted(before):
            t = after.get(k) or {}
            had = set(before[k] or ())
            for tid in sorted(x for x in (t.get("tids") or ()) if x not in had):
                x = rows.get(tid)
                if x is None:
                    continue
                cloid = t.get("cloid") or (t.get("cloids") or {}).get("entry")
                emit("filled", address, ref=tid, at_ms=int(x["time"]), order=cloid if isinstance(cloid, str) else None,
                     notional_usd=(Decimal(str(x["px"])) * Decimal(str(x["sz"]))).quantize(Decimal("0.01")),
                     fees_usd=Decimal(str(x["fee"])))
    except Exception as exc:                            # noqa: BLE001
        _say_once("journal events not queued", exc)
