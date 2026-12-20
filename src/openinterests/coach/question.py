"""THE WEEK'S QUESTION ON TELEGRAM (99-pre-order-review-s5, screen 3 « Screen 3 redrawn on Telegram », Vincent
2026-12-20: « Oui je valide », with « Open journal » and « Change answer » kept until the next question; technical
design 2.6.0, AD-107 to AD-109): one message per proposal of the night (`coach.versions._proposals`), sent by spotting's
run on Monday, answered by a press the approval service reads.

- THE TEXT (`text`), one pure function for the message sent and every edit of it, in the bot's HTML: « Review ·
  <title> » in bold, a blank line, what the fact reads (`TABLE`), the kept effect, the wins and counts, the source and
  its first day, the observed gap; a blank line; then the question in bold, or the answer's line and « May ask again
  after 30 more orders ».
- THE KEYBOARD (`keyboard`): asked, the two answers on one row; answered, « Change answer »; under them in every state,
  « Open journal », the Trade journal filtered on the orders « with it » (`?f=q-<fact>-<horizon>`).
- THE REGISTER (`asked.jsonl`, beside the person's decisions): each send's line before and after its call, the
  proposal and the row's colour kept, so that every edit is drawn from the files, never from the message.
- WHO: `deploy/person.json`'s person (`coach.person.read`), on both sides.

Imports nothing of the orders, the execution, the accounts or the app."""
from __future__ import annotations

import datetime as dt
import json
import re
from decimal import Decimal as D
from html import escape
from pathlib import Path

from openinterests.coach import decisions as dc

ASKED = "asked.jsonl"
SENDING, SENT, DROPPED, REFUSED = "sending", "sent", "dropped", "refused"
#: THE BOT'S LINE: 36 characters at most on a phone (the validated alerts' rule, `spotting.texts`)
MAX_LINE = 36
PREFIX = "Review · "
AGAIN = "May ask again after 30 more orders"
CHANGE = "Change answer"
JOURNAL = "Open journal"
#: MONDAY'S FIRST SPOTTING RUN AT OR AFTER 08:04:30 UTC (`deploy/openinterests-spotting.timer`)
ASK_AT_MS = (8 * 60 + 4) * 60_000 + 30_000
KINDS = {"trace costs": "t", "to trace": "s"}
COLOUR_WORD = {"amber": "orange", "red": "red"}

#: WHAT THE FACT READS, PER (FACT, HORIZON) (AD-107): the definition alone, both sides alike, no direction word. The two
#: lines of the validated captures are exact (T5 intraday, G10 swing); the others are the build's, to be shown to
#: Vincent as one table (`99-pre-order-review-s5/MEANING-LINES.md`, read by the copywriter and Mary). A proposal whose
#: (fact, horizon) is absent is never asked.
TABLE = {
    ("I1", "intraday"): "Stop closer than an hour's move", ("I1", "swing"): "Stop closer than an hour's move",
    ("I3", "intraday"): "Stop just past a key low or high", ("I3", "swing"): "Stop just past a key low or high",
    ("T1", "intraday"): "Untested high or low before halfway",
    ("T1", "swing"): "Untested high or low before halfway",
    ("T2", "intraday"): "A level or busy price on the way", ("T2", "swing"): "A key level or average on the way",
    ("T5", "intraday"): "Needs more than a usual day has left", ("T5", "swing"): "Needs more than a week's usual move",
    ("D1", "intraday"): "New positions against you in 4h", ("D1", "swing"): "New positions against you in 24h",
    ("D9", "intraday"): "Heavy-volume move against you, 1h", ("D9", "swing"): "Heavy-volume move against you, 24h",
    ("D4", "intraday"): "Perps flow against you this hour", ("D4", "swing"): "Perps flow against you in 24h",
    ("D8", "intraday"): "Both flows against you this hour", ("D8", "swing"): "Both flows against you for 4h",
    ("G3", "intraday"): "Perps with you, spot against you, 1h",
    ("G3", "swing"): "Perps with you, spot against you, 4h",
    ("G4", "intraday"): "Your side piling in, paying funding", ("G4", "swing"): "Your side piling in, paying funding",
    ("D2", "intraday"): "Funding costs you each hour", ("D2", "swing"): "Funding costs you each day",
    ("D6", "intraday"): "Perp far from spot, your side pays", ("D6", "swing"): "Perp far from spot, your side pays",
    ("G2", "intraday"): "Move is the other side closing, 1h",
    ("G2", "swing"): "Move is the other side closing, 24h",
    ("I7", "intraday"): "Stop tight for wide hourly swings", ("I7", "swing"): "Stop tight for wide daily swings",
    ("G12", "swing"): "Stop under a usual hour's move",
    ("D7", "intraday"): "Strong 4h trend against you", ("D7", "swing"): "Strong daily trend against you",
    ("G10", "intraday"): "Strong 4h BTC trend against you", ("G10", "swing"): "Strong daily BTC trend against you",
    ("G5", "intraday"): "Stretched your way from 4h average", ("G5", "swing"): "Stretched your way from day average",
    ("D3", "intraday"): "Untested high or low just ahead", ("D3", "swing"): "Untested high or low just ahead",
    ("G6", "intraday"): "Broke against you in 4h and held", ("G6", "swing"): "Broke against you in 24h and held",
    ("G11", "intraday"): "Your own liquidation just past stop",
    ("G11", "swing"): "Your own liquidation just past stop",
    ("Y1", "intraday"): "Another order on this market today", ("Y1", "swing"): "Another order on this market today",
    ("G1", "swing"): "Goal closer than a day's move",
    ("UR-1", "intraday"): "Order with no stop", ("UR-1", "swing"): "Order with no stop",
    ("UR-2", "intraday"): "24h funding: liquidation before stop",
    ("UR-2", "swing"): "72h funding: liquidation before stop",
    ("UR-3", "intraday"): "Adding to a position in loss", ("UR-3", "swing"): "Adding to a position in loss",
    ("UR-4", "intraday"): "More orders today than your limit", ("UR-4", "swing"): "More orders today than your limit",
    ("PROFILE", "intraday"): "Trades like this one cost you", ("PROFILE", "swing"): "Trades like this one cost you",
}
#: THE TITLE WHERE THE REVIEW'S LABEL IS TEMPLATED, TOO LONG FOR 36 CHARACTERS (AD-107), NAMES ONE SIDE (« Shorts
#: piling in » is the long's label: a question counts both sides' orders) OR ONE KIND OF THE FACT (T2's « Busy prices »)
_BOTH = {"I3": "Stop past lows or highs", "T1": "High or low on the way", "T2": "Obstacle on the way",
         "D1": "Other side piling in", "D9": "Heavy volume against you", "D4": "Into the other side's flow",
         "D8": "Spot and perps against you", "G3": "Move on leverage", "G4": "Your side crowded",
         "D6": "Your side paying up", "G2": "Other side leaving", "D3": "Level just ahead", "G6": "Level just broke",
         "G11": "Liquidation behind stop", "Y1": "Same market again today", "PROFILE": "Your costly profile"}
TITLES = {(f, h): t for f, t in _BOTH.items() for h in ("intraday", "swing")}


def split(unit: str) -> tuple:
    """`(fact, horizon)` of a unit `<fact>@<horizon>`."""
    fid, _, horizon = str(unit).rpartition("@")
    return fid, horizon


def title(fid: str, horizon: str) -> str:
    """The review's own label (the catalogue's long side, as the validated digest), else the table's."""
    if (fid, horizon) in TITLES:
        return TITLES[(fid, horizon)]
    from openinterests.preorder import catalogue as cm
    row = cm.load().row(fid, horizon)
    return ((row or {}).get("left") or {}).get("long") or fid


def person_name(path=None) -> "str | None":
    """`deploy/person.json`'s person: the one the question is asked of (AD-102)."""
    from openinterests.coach import person
    return person.read(path).get("person")


def _day(t_ms) -> str:
    return dc.day(int(t_ms))


def _r(x) -> str:
    return f"{abs(D(str(x))).quantize(D('0.01'))}R"


def askable(p: dict) -> bool:
    """A proposal the bot can ask: its (fact, horizon) in the table, every figure it prints."""
    return (isinstance(p, dict) and p.get("kind") in KINDS and split(p.get("unit", ""))[1] in ("intraday", "swing")
            and split(p["unit"]) in TABLE
            and all(p.get(k) is not None for k in ("kept", "n1", "n0", "w1", "w0", "diff", "since_ms")))


def question_line(p: dict, colour: str) -> str:
    h = split(p["unit"])[1]
    return f"Show in orange on {h} orders?" if p["kind"] == "trace costs" else f"Hide on {h} orders?"


def buttons(p: dict, colour: str) -> tuple:
    """The two answers, the proposal first, each the row's state after the press."""
    if p["kind"] == "trace costs":
        return "Show", "Keep hidden"
    return "Hide", f"Keep {COLOUR_WORD.get(colour, 'orange')}"


def answered_line(p: dict, colour: str, answer: str, at_ms: int, applied: bool) -> str:
    """« ✓ Intraday: orange from Mar 2 », « ✓ Intraday: still hidden », « ✓ Swing: hidden from Mar 2 », « ✓ Swing:
    still orange »; « since » once the night applied it."""
    h = split(p["unit"])[1].capitalize()
    when = f"{'since' if applied else 'from'} {_day(dc.cutoff_after(at_ms))}"
    if p["kind"] == "trace costs":
        said = f"orange {when}" if answer == "y" else "still hidden"
    else:
        said = f"hidden {when}" if answer == "y" else f"still {COLOUR_WORD.get(colour, 'orange')}"
    return f"✓ {h}: {said}"


def body(p: dict) -> list:
    """The lines under the title: what the fact reads, the kept effect, the wins and counts, the source, the gap."""
    fid, h = split(p["unit"])
    kept = D(str(p["kept"]))
    return [TABLE[(fid, h)], f"{_r(kept)} {'worse' if kept < 0 else 'better'} per order with it",
            f"Won {p['w1']}/{p['n1']} with it, {p['w0']}/{p['n0']} without",
            f"Your {h} orders since {_day(p['since_ms'])}", f"Seen {_r(p['diff'])}, reduced for sample size"]


def text(p: dict, colour: str, *, answer: "str | None" = None, at_ms: "int | None" = None,
         applied: bool = False) -> str:
    """THE MESSAGE, asked (`answer` None) or answered (« y », « n », recorded at `at_ms`), in the bot's HTML."""
    fid, h = split(p["unit"])
    last = (f"{escape(answered_line(p, colour, answer, at_ms, applied))}\n{escape(AGAIN)}" if answer is not None
            else f"<b>{escape(question_line(p, colour))}</b>")
    return "\n".join([f"<b>{escape(PREFIX + title(fid, h))}</b>", "", *map(escape, body(p)), "", last])


def plain(html_: str) -> str:
    import html
    return html.unescape(re.sub(r"<[^>]+>", "", html_))


def data(p: dict, answer: str) -> str:
    """`q:<k>:<unit>:<a>`: « t » a trace row that costs, « s » a shown fact to trace; « y », « n », « u »."""
    out = f"q:{KINDS[p['kind']]}:{p['unit']}:{answer}"
    if len(out.encode()) > 64:
        raise ValueError("callback data over 64 bytes")
    return out


def parse(raw) -> "tuple | None":
    """`(kind, unit, answer)` of a `q:` press, or None."""
    if not isinstance(raw, str) or not raw.startswith("q:") or len(raw.encode()) > 64:
        return None
    head, _, answer = raw.rpartition(":")
    _q, _, rest = head.partition(":")
    k, _, unit = rest.partition(":")
    kind = next((name for name, c in KINDS.items() if c == k), None)
    if kind is None or answer not in ("y", "n", "u") or "@" not in unit:
        return None
    return kind, unit, answer


def journal_id(unit: str) -> str:
    """The Trade journal's filter of a unit's orders « with it »: `q-t5-intraday` (AD-109)."""
    return "q-" + re.sub(r"[^a-z0-9]+", "-", str(unit).lower()).strip("-")


def journal_url(base: str, unit: str) -> str:
    return f"{base.rstrip('/')}/portfolio/journal/?f={journal_id(unit)}"


def keyboard(p: dict, colour: str, *, answered: bool, base: str) -> dict:
    """Asked, the two answers on one row; answered, « Change answer »; « Open journal » under them in every state (none
    without an origin: a URL Telegram would refuse, the whole edit with it, adversarial review of 83c0e558)."""
    if answered:
        first = [{"text": CHANGE, "callback_data": data(p, "u")}]
    else:
        yes, no = buttons(p, colour)
        first = [{"text": yes, "callback_data": data(p, "y")}, {"text": no, "callback_data": data(p, "n")}]
    if not str(base or "").startswith("https://"):
        return {"inline_keyboard": [first]}
    return {"inline_keyboard": [first, [{"text": JOURNAL, "url": journal_url(base, p["unit"])}]]}


# -- the register ----------------------------------------------------------------------------------------------------

def asked(person_dir) -> list:
    """`asked.jsonl`'s lines, oldest first; a line that does not parse is skipped."""
    try:
        raw = (Path(person_dir) / ASKED).read_text(encoding="utf-8")
    except OSError:
        return []
    out = []
    for line in raw.splitlines():
        try:
            got = json.loads(line)
        except ValueError:
            continue
        if isinstance(got, dict) and isinstance(got.get("unit"), str):
            out.append(got)
    return out


def note(person_dir, line: dict) -> None:
    """One line appended to the register (spotting's run, the only writer)."""
    folder = Path(person_dir)
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ASKED).open("a", encoding="utf-8") as f:
        f.write(json.dumps(line, sort_keys=True, ensure_ascii=False) + "\n")


def last_sent(lines, unit: str) -> "dict | None":
    """The unit's last question sent (its `message_id`), or None."""
    return next((x for x in reversed(list(lines)) if x.get("unit") == unit and x.get("fate") == SENT
                 and type(x.get("message_id")) is int), None)


def asked_units(person_dir) -> list:
    """Every unit a question was sent for (the journal's filters, AD-109)."""
    return sorted({x["unit"] for x in asked(person_dir) if x.get("fate") == SENT})


def due(proposals, lines, decisions: dict, week: str, week_start_ms: int = 0) -> list:
    """THE PROPOSALS TO SEND THIS WEEK (AD-108), « Show in orange » ones first (the captures' order): askable; none
    with a line this week already; a unit whose last question was sent and is unanswered (no decision names its
    message) never again; one answered since this week's Monday 00:00 UTC not again (the night proposed it before his
    answer: « May ask again after 30 more orders » holds, adversarial review of d78c39e0); a question dropped or
    refused, due again."""
    lines = list(lines)
    out = []
    for p in proposals or ():
        if not askable(p) or any(x.get("unit") == p["unit"] and x.get("week") == week for x in lines):
            continue
        d = (decisions.get("decisions") or {}).get(p["unit"]) or {}
        last = last_sent(lines, p["unit"])
        if last is not None and d.get("message_id") != last["message_id"]:
            continue
        if d and int(d.get("at_ms") or 0) >= week_start_ms:
            continue
        out.append(p)
    return sorted(out, key=lambda p: (p["kind"] != "trace costs", p["unit"]))


def is_time(now_ms: int) -> bool:
    """Monday, at or after 08:04:30 UTC."""
    d = dt.datetime.fromtimestamp(int(now_ms) / 1000, dt.timezone.utc)
    return d.weekday() == 0 and int(now_ms) % 86_400_000 >= ASK_AT_MS


def week_of(now_ms: int) -> str:
    """The ISO week holding `now_ms`: « 2027-W09 »."""
    year, week, _ = dt.datetime.fromtimestamp(int(now_ms) / 1000, dt.timezone.utc).isocalendar()
    return f"{year}-W{week:02d}"


def proposals_of(person_dir, now_ms: int) -> list:
    """The night's proposals in the person's file of the week before (`week-<YYYY>-W<ww>.json`); none when unread."""
    #: `coach.week.week_before`'s name, never imported (the journal's services would reach the night's whole week)
    name = week_of(int(now_ms) - 7 * 86_400_000)
    try:
        doc = json.loads((Path(person_dir) / f"week-{name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    got = doc.get("proposals") if isinstance(doc, dict) else None
    return [p for p in got if isinstance(p, dict)] if isinstance(got, list) else []


def message(p: dict, colour: str, chat: int, base: str) -> dict:
    """`sendMessage`'s payload of a question asked."""
    return {"chat_id": chat, "text": text(p, colour), "parse_mode": "HTML", "link_preview_options": {"is_disabled": True},
            "reply_markup": keyboard(p, colour, answered=False, base=base)}


#: ONE MESSAGE A SECOND AT MOST IN THE CHAT (Telegram's limit per chat): a burst never costs an alert a 429
PAUSE_S = 1.0


def ask(person_dir, *, now_ms: int, chat: int, base: str, colour_of, send, remove=None, force: bool = False,
        until_ms: "int | None" = None, clock=None, sleep=None) -> dict:
    """THE WEEK'S QUESTIONS SENT (AD-108), from spotting's run: on Monday at or after 08:04:30 UTC (`force`: now, the
    Testnet trial's `--ask-now`), each proposal due, one message each, `send(payload) -> (fate, reason, message_id)`;
    the register's line « sending » before the call, its fate after. A unit asked again: once the new question is
    sent, its old message's keyboard removed (`remove(message_id)`, at best; « Change answer » stays until the next
    question). None sent once `clock()` reaches `until_ms` (the rest at the next run); `sleep(PAUSE_S)` between two.
    `{asked: n, sent, dropped, refused[, left]}` or `{asked: <why not>}`."""
    if not force and not is_time(now_ms):
        return {"asked": "not monday 08:04:30"}
    try:
        decisions = dc.read(person_dir)
    except dc.Unreadable as exc:
        return {"asked": f"decisions unreadable: {exc}"}
    week_name, lines = week_of(now_ms), asked(person_dir)
    day = int(now_ms) - int(now_ms) % 86_400_000
    monday = day - dt.datetime.fromtimestamp(day / 1000, dt.timezone.utc).weekday() * 86_400_000
    out = {"asked": 0, "sent": 0, "dropped": [], "refused": []}
    todo = due(proposals_of(person_dir, now_ms), lines, decisions, week_name, monday)
    for i, p in enumerate(todo):
        if i and sleep is not None:
            sleep(PAUSE_S)
        if until_ms is not None and clock is not None and clock() >= until_ms:
            out["left"] = len(todo) - i
            break
        colour = colour_of(p["unit"])
        said = {"week": week_name, "unit": p["unit"], "proposal": p, "colour": colour, "base": base}
        note(person_dir, {**said, "t_ms": int(now_ms), "fate": SENDING})
        fate, reason, message_id = send(message(p, colour, chat, base))
        note(person_dir, {**said, "t_ms": int(now_ms), "fate": fate, "reason": reason, "message_id": message_id})
        out["asked"] += 1
        if fate == SENT:
            out["sent"] += 1
            last = last_sent(lines, p["unit"])
            if last is not None and remove is not None:
                try:
                    remove(last["message_id"])
                except Exception:                       # noqa: BLE001 — at best: the old message answers « No longer asked. »
                    pass
        else:
            out[fate if fate in (DROPPED, REFUSED) else DROPPED].append(p["unit"])
    return out


# -- the press (S5.9, AD-102): read by the approval service, before its `no_trader` cut ---------------------------------

NOT_AUTHORIZED, NOT_IN_CHAT = "Not authorized.", "Not authorized in this chat."
NO_LONGER, ALREADY, NOT_RECORDED = "No longer asked.", "Already answered.", "Not recorded."


def _int(x) -> "int | None":
    return x if type(x) is int else None


def answered_text(line: dict, d: dict, now_ms: int) -> str:
    """The message of an answered question, drawn from the files: « since » once the night's cut-off after the answer
    passed."""
    return text(line["proposal"], line.get("colour") or "", answer=d["answer"], at_ms=d["at_ms"],
                applied=int(now_ms) >= dc.cutoff_after(d["at_ms"]))


def press(callback: dict, *, person_dir, approver: int, chat: int, now_ms: int, edit, answer, remove) -> dict:
    """ONE PRESS ON A QUESTION (AD-102): `edit(message_id, html, reply_markup)`, `answer(text)` (the callback's answer,
    « » for none), `remove(message_id)` (its keyboard). Writes `decisions.json` and nothing else; every edit drawn from
    the files. `{verdict, unit?}`."""
    data = parse(callback.get("data"))
    sender = _int((callback.get("from") or {}).get("id"))
    message = callback.get("message") if isinstance(callback.get("message"), dict) else {}
    where, message_id = _int((message.get("chat") or {}).get("id")), _int(message.get("message_id"))
    if sender is None or sender != approver:
        answer(NOT_AUTHORIZED)
        return {"verdict": "not authorized"}
    if where is None or where != chat:
        answer(NOT_IN_CHAT)
        return {"verdict": "not in chat"}
    if data is None or person_dir is None or message_id is None:
        answer(NO_LONGER)
        return {"verdict": "no longer asked"}
    kind, unit, a = data
    last = last_sent(asked(person_dir), unit)
    if last is None or last["message_id"] != message_id or (last.get("proposal") or {}).get("kind") != kind:
        try:
            remove(message_id)
        except Exception:                               # noqa: BLE001 — at best
            pass
        answer(NO_LONGER)
        return {"verdict": "no longer asked", "unit": unit}
    p, colour, base = last["proposal"], last.get("colour") or "", last.get("base") or ""
    try:
        doc = dc.read(person_dir)
    except dc.Unreadable:
        answer(NOT_RECORDED)
        return {"verdict": "decisions unreadable", "unit": unit}
    d = doc["decisions"].get(unit)
    mine = d is not None and d.get("message_id") == message_id
    if a in ("y", "n") and mine:
        #: A SECOND PRESS, OR ONE REDELIVERED AFTER A RESTART: nothing written; the message drawn again from the files
        #: (an edit that failed after the write is repaired here)
        said = {"verdict": "already answered", "unit": unit}
        try:
            edit(message_id, answered_text(last, d, now_ms), keyboard(p, colour, answered=True, base=base))
        except Exception as exc:                        # noqa: BLE001 — recorded: never « Not recorded. »
            said["edit"] = f"failed: {type(exc).__name__}: {exc}"[:200]
        _answer(answer, ALREADY, said)
        return said
    if a in ("y", "n"):
        doc = dc.answer(doc, unit, kind=kind, answer=a, at_ms=int(now_ms), message_id=message_id)
        dc.write(person_dir, doc)
        said = {"verdict": "answered", "unit": unit, "answer": a}
        new = (answered_text(last, doc["decisions"][unit], now_ms), keyboard(p, colour, answered=True, base=base))
    else:
        if mine:
            dc.write(person_dir, dc.erase(doc, unit))
        said = {"verdict": "changed" if mine else "asked again", "unit": unit}
        new = (text(p, colour), keyboard(p, colour, answered=False, base=base))
    #: WRITTEN: AN EDIT THAT FAILS IS SAID, never « Not recorded. »; the next press draws the message again from the files
    try:
        edit(message_id, *new)
    except Exception as exc:                            # noqa: BLE001
        said["edit"] = f"failed: {type(exc).__name__}: {exc}"[:200]
    _answer(answer, "", said)
    return said


def _answer(answer, words: str, said: dict) -> None:
    """THE CALLBACK'S ANSWER ONCE THE FILES SAY IT, at best: its failure is said, never « Not recorded. » (review of
    83c0e558)."""
    try:
        answer(words)
    except Exception as exc:                            # noqa: BLE001
        said["edit"] = (said.get("edit", "") + f" reply failed: {type(exc).__name__}: {exc}").strip()[:300]


def since_edits(person_dir, *, now_ms: int, edit, log=None, lock=None) -> int:
    """« from » BECOMES « since » (AD-102): each decision recorded before the last cut-off and not yet marked, its
    message edited once (with the answered keyboard), then marked whether the edit succeeded or not. `lock` (the
    presses') held to read and to mark only, never across Telegram's calls (adversarial review of 83c0e558); a decision
    a press changed meanwhile is left for the next pass. The edits made."""
    import contextlib
    lock = lock if lock is not None else contextlib.nullcontext()
    with lock:
        doc = dc.read(person_dir)
        lines = asked(person_dir)
    cut = dc.cutoff_before(now_ms)
    todo = [(u, d) for u, d in sorted(doc["decisions"].items()) if not d.get("since") and d["at_ms"] < cut]
    if not todo:
        return 0
    done = 0
    for u, d in todo:
        last = last_sent(lines, u)
        if last is not None and last["message_id"] == d["message_id"]:
            try:
                edit(d["message_id"], answered_text(last, d, now_ms),
                     keyboard(last["proposal"], last.get("colour") or "", answered=True, base=last.get("base") or ""))
                done += 1
            except Exception as exc:                    # noqa: BLE001 — one attempt per decision, said
                if log is not None:
                    log(f"question {u}: « since » not edited: {type(exc).__name__}: {exc}"[:300])
    with lock:
        now = dc.read(person_dir)
        for u, d in todo:
            if now["decisions"].get(u) == d:
                now["decisions"][u] = dict(d, since=True)
        dc.write(person_dir, now)
    return done
