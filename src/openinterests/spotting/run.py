"""ONE HOURLY RUN OF SPOTTING (technical design AD-1, AD-4, AD-9, AD-19), its reads and sends passed in so that a test
runs it whole: the operator's watchlist read (the union of watched markets until S4 opens spotting to every account),
each market's closes since its last run detected, the event coins' closed-hour readings computed, each event written
once, then each account's own watchlist's lines sent to the chat its resolver gives — on Mainnet only: Testnet detects
and logs, with no Telegram call. Every run leaves one line in the runs log."""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from openinterests.spotting import counters as ct
from openinterests.spotting import detect as dt
from openinterests.spotting import facts as sf
from openinterests.spotting import limits as lm
from openinterests.spotting import live as lv
from openinterests.spotting import quiet as qt
from openinterests.spotting import send as sd
from openinterests.spotting import store

H = dt.H
#: A MARKET'S CLOSES CAUGHT UP AT MOST (a service down a day): older ones are never detected again
CATCH_UP = 24
#: THE COINBASE COLLECTOR'S RUN AFTER THE CLOSE IS WAITED FOR UNTIL :08 AT MOST (AD-4)
COINBASE_WAIT_MS = 8 * 60_000
#: A SEND PAST :12 IS SAID IN THE DAY'S DIGEST (AD-19)
LATE_SEND_MS = 12 * 60_000
#: THE FUNDING READ FOR A CLOSE: its 24 hours and the catch-up's
FUNDING_SPAN_MS = (dt.FUNDING_HOURS + CATCH_UP + 1) * H
#: A MARKET'S STATE KEPT AFTER IT LEAVES THE WATCHLIST: the longest period a level is spent in (a month)
KEPT_MS = 40 * dt.DAY
#: THE CLOSES A MARKET NEW TO SPOTTING IS WARMED ON, SILENTLY: two days, so that a level held beyond since is spent
WARM_CLOSES = 48


class Unread(Exception):
    """A market's candles not read at this run."""


@dataclass
class Inputs:
    """What a run reads and calls, each a function: the real ones in `scripts/machine/spotting.py`, doubles in tests."""
    watchlist: object               # (address) -> [coins], the account's own watchlist
    operator: object                # () -> address | None
    accounts: object                # () -> [address]
    candles: object                 # (coin) -> closed 1h candles, or raises Unread
    daily: object                   # (coin) -> closed Daily candles ([] unread)
    funding: object                 # (coin, first_ms, last_ms) -> {paid: {h: rate}, in_force: {h: rate}}
    row: object                     # (coin) -> (facts, row) of the closed hour, as the asset page builds it
    coinbase: object = lambda coin: False          # does the coin have a Coinbase product?
    coinbase_done: object = lambda close_ms: True  # has the collector's run after this close ended?
    want: object = lambda coin: None               # keep the coin's paid funding to the hour (`kept_series.want`)
    watched: object = lambda coins: None           # tell the Coinbase collector the watched coins
    measures: object = lambda: {}                  # {weight, tails, served}
    now: object = lambda: int(time.time() * 1000)
    sleep: object = time.sleep
    send: object = None                            # (account_dir, chat, close_ms, lines) -> log lines; None: no send
    chat: object = lambda address: None            # the chat resolver (`send.chat_of`)
    account_dir: object = None                     # (address) -> its folder
    #: S3: ONE FRESH READ OF AN ACCOUNT'S DAY COUNTERS, `(address, folder) -> line`, before its message of a close when
    #: a limit applies (AD-9, SP-REQ-61); None: no read (Testnet sends nothing)
    counters: object = None
    #: PRE-ORDER REVIEW S4 (design 2.4.0, AD-86): THE CLOSE'S EVENTS' TYPICAL ORDERS REVIEWED, `(events) -> [line]`
    #: (`spotting.typical.review_events` on the map of the close), once the close's sends are done; None: no review
    review: object = None
    #: S5 (design 2.6.0, AD-108): THE WEEK'S QUESTIONS, `(until_ms) -> said`, after the close's alerts (Monday at or
    #: after 08:04:30 UTC, `coach.question.ask`, none sent from `until_ms`); None: none asked (Testnet sends nothing)
    question: object = None
    #: EACH PHASE OF THE RUN SAID AS IT STARTS, `(words) -> None` (incident of 2026-12-21: three runs stopped at :15 had
    #: printed nothing): the journal names where a run that hangs stands; the runs log's line too (`phase`)
    say: object = lambda words: None
    #: S4 (story 7.4, AD-4): `() -> bool`, every account's watchlist read — only while the 1h serving switch is on
    #: (`live.every_account`); else the followed account's alone
    every: object = lambda: False
    #: S4 (SP-REQ-51): `(address) -> (on, since_ms)`, the account's alerts switch and since when its alerts leave
    #: (`link.on`, `link.since`); None: on, always (S1's operator)
    alerts: object = None
    notes: list = field(default_factory=list)


def _closes(state: dict, close_ms: int) -> list:
    last = state.get("last_close_ms")
    if last is None:
        return [close_ms]
    first = max(int(last) + H, close_ms - (CATCH_UP - 1) * H)
    return list(range(first, close_ms + 1, H))


def _enrich(root, events: list, x: Inputs, *, now_ms: int) -> dict:
    """The closed hour's spot share, readings and open interest on each event; the rows kept for the asset page. A
    reading or spot unread: left out, spot not agreeing (epic PRD, « Cases »). Spot agrees by the CVD Spot tile's rule
    (`detect.agrees`)."""
    rows, kept = {}, {}
    for e in events:
        coin = e["coin"]
        if coin not in rows:
            try:
                rows[coin] = x.row(coin)
                kept[coin] = (rows[coin][0], now_ms)
            except Exception as exc:                    # noqa: BLE001 — a reading unread is left out, never a stop
                x.notes.append(f"{coin} readings unread: {type(exc).__name__}: {exc}")
                rows[coin] = None
        got = rows[coin]
        spot = sf.spot(got[0], e["kind"]) if got else None
        e["spot"] = None if spot is None else dict(spot, agrees=dt.agrees(e, spot))
        e["readings"] = [{"words": w, "tone": "hot"} for w in (sf.readings(got[1], e["kind"]) if got else [])]
        #: S5 (PO-OQ-3): THE READINGS ON EVERY WINDOW A STYLE READS THEM ON, each account's alert taking its own
        #: (`sf.readings_window`); none while the row is unread
        e["readings_by"] = ({w: [{"words": x, "tone": "hot"} for x in sf.readings(got[1], e["kind"], w)]
                             for w in sf.reading_windows(e["kind"])} if got else {})
        oi = (got[1] or {}).get("oi") if got else None
        e["oi_usd"] = None if oi is None else str(oi)
    if kept:
        sf.keep(root, kept, now_ms=now_ms)
    return rows


def run(root, x: Inputs, *, net: str, base: str) -> dict:
    """ONE RUN, never two at once (a run by hand during the timer's would read the fates before the other logs its
    « sending »). Its line in the runs log, written whatever stops it, returned too."""
    t0 = x.now()
    close_ms = t0 // H * H
    line = {"t_ms": t0, "close_ms": close_ms, "net": net, "coins": [], "unread": [], "events": 0, "sent": 0,
            "late_sends": [], "dropped": [], "refused": []}
    with store.run_lock(root) as mine:
        if not mine:
            #: ANOTHER RUN HOLDS THE CLOSE: this one stops at once, never a failure that alerts
            line.update(notes=["another run in progress"], duration_s=0.0)
            return line
        try:
            _run(root, x, line, net=net, base=base)
            #: A RUN THAT ENDS KEEPS NO PHASE: only a run stopped on its way says where it stood
            line.pop("phase", None)
        except BaseException as exc:
            line["failed"] = f"{type(exc).__name__}: {exc}"[:300]
            raise
        finally:
            line.update(x.measures() or {})
            line["duration_s"] = round((x.now() - t0) / 1000, 1)
            line["notes"] = x.notes[:20]
            store.note_run(root, line)
    return line


def _phase(x: Inputs, line: dict, words: str) -> None:
    """THE PHASE THE RUN ENTERS, said at once and kept on its line until it ends."""
    line["phase"] = words
    x.say(words)


def _run(root, x: Inputs, line: dict, *, net: str, base: str) -> None:
    close_ms = line["close_ms"]
    _phase(x, line, "watchlist")
    operator = x.operator()
    #: THE WATCHLISTS READ, CHOSEN BY `checked` ALONE (AD-1, story 7.6): the Home marks exactly the accounts whose
    #: watchlist was read; the account spotting follows, written here first, and S4's every account only while the 1h
    #: serving switch is on (AD-4)
    lm.note_followed(root, operator, every=bool(x.every()))
    try:
        accounts = list(x.accounts())
    except Exception as exc:                            # noqa: BLE001 — the operator's markets still detected
        x.notes.append(f"accounts unread: {type(exc).__name__}: {exc}"[:300])
        accounts = []
    readers = [a for a in dict.fromkeys([operator, *accounts]) if a and lv.checked(root, a)]
    coins = sorted({c for a in readers for c in x.watchlist(a)})
    line["coins"] = coins
    _phase(x, line, f"detection of {len(coins)} markets")
    x.watched(coins)
    for coin in coins:
        x.want(coin)
    #: A MARKET LEFT OUT OF THE WATCHLIST KEEPS ITS STATE FOR THE LONGEST PERIOD (a watchlist read empty by accident
    #: never forgets the levels spent nor the funding's sign): dropped 40 days after its last close
    states = {c: s for c, s in store.markets(root).items()
              if c in coins or int(s.get("last_close_ms") or 0) > close_ms - KEPT_MS}
    found, now_events = [], []
    #: EACH MARKET WHOSE CLOSE WAS JUDGED, ITS CANDLES AND FUNDING AS READ: its live event (`live.json`, AD-21); a rerun's
    #: markets, judged already, keep the entry written at this close
    read, carried = {}, lv.kept_entries(root, close_ms)
    #: THE MARKETS WHOSE EVENTS WERE ALL JUDGED AT THIS CLOSE (agent watchlist, AW-REQ-11): the others, unknown
    judged = lv.kept_judged(root, close_ms) & set(coins)
    for coin in coins:
        #: ITS MARKET KEPT ON THE LINE, NOT SAID (one line a market would fill the journal)
        line["phase"] = f"detection of {len(coins)} markets: {coin}"
        st = dict(states.get(coin) or {})
        todo = _closes(st, close_ms)
        if todo and st.get("sign") is not None and "flip_sign" not in st:
            #: STORY 7.7: A STATE WRITTEN BEFORE IT, IN A COOLDOWN AT ITS FIRST CLOSE JUDGED, SEEDED FROM THE LAST FLIP
            st = dt.seeded(st, store.events_of(root, coin, close_ms - 2 * KEPT_MS, close_ms), todo[0])
        if not todo:
            #: THIS CLOSE ALREADY DETECTED (a rerun): nothing read again
            states[coin] = st
            if coin in carried:
                read[coin] = None
            continue
        try:
            candles = x.candles(coin)
        except Unread as exc:
            line["unread"].append(coin)
            x.notes.append(f"{coin} candles unread: {exc}")
            continue
        daily = x.daily(coin)
        if not daily:
            line["unread"].append(coin)
            x.notes.append(f"{coin} daily candles unread")
            continue
        warm = [] if st else list(range(close_ms - WARM_CLOSES * H, close_ms, H))
        #: THE FUNDING READ REACHES 48 HOURS BEFORE THE CLOSE AT LEAST: a flip's later means judge its life (AD-21)
        funding = x.funding(coin, min((warm or todo)[0] - FUNDING_SPAN_MS, close_ms - lv.FUNDING_MS), close_ms)
        #: A MARKET NEW TO SPOTTING (independent review): its closes before this one judged silently first, so that a
        #: level broken days ago is spent, never announced as new; the funding's sign set the same way
        for c in warm:
            if any(int(k["t"]) == c - H for k in candles):
                _, st = dt.detect(st, coin, candles, daily, funding, c)
        flip_judged = dt.funding_mean(funding, close_ms)[0] is not None
        if not flip_judged:
            x.notes.append(f"{coin} funding of the last 24 hours not kept: no flip judged")
        for c in todo:
            if not any(int(k["t"]) == c - H for k in candles):
                #: THE CLOSE'S CANDLE NOT SERVED YET: judged at the next run, never marked done unjudged
                line["unread"].append(coin)
                x.notes.append(f"{coin} candle of {c} not read")
                break
            events, st = dt.detect(st, coin, candles, daily, funding, c)
            for e in events:
                e.update(spot=None, readings=[], oi_usd=None)
            found += events
            if c == close_ms:
                now_events += events
            st["last_close_ms"] = c
        states[coin] = st
        if st.get("last_close_ms") == close_ms:
            read[coin] = (candles, funding)
            if flip_judged:
                judged.add(coin)
    #: THE COINBASE COLLECTOR'S RUN AFTER THE CLOSE, FOR AN EVENT COIN IT COLLECTS, UNTIL :08 AT MOST
    if any(x.coinbase(e["coin"]) for e in now_events):
        _phase(x, line, "the Coinbase collector's run awaited")
        while not x.coinbase_done(close_ms) and x.now() < close_ms + COINBASE_WAIT_MS:
            x.sleep(5)
    _phase(x, line, f"readings of {len(now_events)} events")
    _enrich(root, now_events, x, now_ms=x.now())
    store.write_events(root, found)
    store.save_markets(root, states)
    line["events"] = len(found)
    #: THE LIVE SET OF THIS CLOSE (AD-21): each judged market's latest event alive, ids only; replaced whole
    lv.write(root, close_ms, {**{c: carried[c] for c, got in read.items() if got is None},
                              **lv.entries(root, close_ms, {c: got for c, got in read.items() if got is not None})},
             judged)
    if x.send is not None:
        #: THIS CLOSE'S EVENTS AS WRITTEN, a rerun's too (its detection finds nothing new): the fates already logged
        #: keep each one from leaving twice
        #: THE CATCH-UP'S CLOSES TOO: an event written by a run that failed before sending (one run or several) gets
        #: its fate, dropped late, at the next run that sends
        known = {e["id"] for e in found}
        stored = [e for c in range(close_ms - (CATCH_UP - 1) * H, close_ms + 1, H) for e in store.events_at(root, c)]
        _phase(x, line, "sends")
        _send(root, x, found + [e for e in stored if e["id"] not in known], close_ms, base, line)
    elif net == "mainnet":
        #: MAINNET SENDS: its bot's settings or its address missing is said, and the run fails so that it alerts
        line["sending"] = "not configured"
    else:
        line["sending"] = "off: this network detects and logs only"
    #: THE TYPICAL ORDERS' REVIEW BEFORE THE WEEK'S QUESTIONS (adversarial review of #1792 c7225082): the questions never
    #: eat its window, and have their own bound
    _review(root, x, now_events, line)
    _question(x, line)


#: THE WEEK'S QUESTIONS STOP HERE, past the close (adversarial review of d78c39e0): the run's events, state, alerts and
#: typical orders' review come before them; none starts at or after :12 (adversarial review of #1792 c7225082), its
#: last call leaving well before systemd's stop at :15; the rest is asked at the next hour
QUESTION_UNTIL_MS = 12 * 60_000


def _question(x: Inputs, line: dict) -> None:
    """THE WEEK'S QUESTIONS (S5, design 2.6.0, AD-108), AFTER THE CLOSE'S ALERTS AND ITS REVIEW: a failure is a note,
    never a failed run; none past their bound."""
    if x.question is None:
        return
    if x.now() >= line["close_ms"] + QUESTION_UNTIL_MS:
        x.notes.append("the week's questions left for the next hour")
        return
    _phase(x, line, "the week's questions")
    try:
        said = x.question(line["close_ms"] + QUESTION_UNTIL_MS)
        if said and said.get("asked") != "not monday 08:04:30":
            line["question"] = said
    except Exception as exc:                            # noqa: BLE001
        x.notes.append(f"question failed: {type(exc).__name__}: {exc}"[:300])


def _review(root, x: Inputs, events: list, line: dict) -> None:
    """THE TYPICAL ORDERS OF THE RUN'S OWN CLOSE, REVIEWED AFTER ITS SENDS (pre-order review S4, AD-86): an alert never
    waits for them; the catch-up's earlier closes are not reviewed (their flows can no longer be read as of their
    close, PO-REQ-101); a review that fails is a note, never a failed run. Shown to no one (PO-REQ-100)."""
    if x.review is None or not events:
        return
    _phase(x, line, f"review of {len(events)} events")
    t0 = x.now()
    try:
        line["reviewed"] = len(store.write_typical(root, x.review(events)))
    except Exception as exc:                            # noqa: BLE001 — the run, its events and its sends stand
        x.notes.append(f"typical orders not reviewed: {type(exc).__name__}: {exc}"[:300])
    line["review_s"] = round((x.now() - t0) / 1000, 1)


def _readings_of(e: dict, style: "str | None") -> dict:
    """THE READINGS AN ACCOUNT'S ALERT CARRIES (S5, PO-OQ-3): those of its style's window (`sf.readings_window`: 24 hours
    on Swing, the closed hour on Intraday), with that window when it is not the event's own hour, so that the text
    leads them with it (« 24h: »). An event written before S5 has its hour's only: those, as served."""
    w = sf.readings_window(e["kind"], style)
    got = (e.get("readings_by") or {}).get(w)
    if got is None:
        return {"readings": [r["words"] for r in e.get("readings") or []], "window": None}
    return {"readings": [r["words"] for r in got], "window": None if w == sf.window(e["kind"]) else w}


def _learned(x: Inputs, folder) -> dict:
    """The account's learned keys (`send.learned`), files only; none read, the cold order: an alert never waits on its
    place."""
    try:
        return sd.learned(folder) if folder is not None else {}
    except Exception as exc:                            # noqa: BLE001 — the order alone is lost, never a line
        x.notes.append(f"learned sort not read: {type(exc).__name__}: {exc}"[:300])
        return {}


def _send(root, x: Inputs, found: list, close_ms: int, base: str, line: dict) -> None:
    """Each account its own watchlist's lines, by close, to the chat its resolver gives; an account without one is
    sent nothing and logs nothing (SP-REQ-54). S4: only an account whose watchlist the run checked (a watchlist not
    read is never sent as quiet, AD-1), only while its alerts are on (SP-REQ-51), only the events whose window was
    still open when its alerts began (`link.since`): an alert never sent is never this account's fate."""
    by_close: dict = {}
    for e in found:
        by_close.setdefault(e["close_ms"], []).append(e)
    for address in x.accounts():
        if not lv.checked(root, address):
            continue
        since = 0
        if x.alerts is not None:
            on, since = x.alerts(address)
            if not on:
                continue
        chat = x.chat(address)
        if chat is None:
            if address == x.operator():
                x.notes.append("the operator's chat not read: nothing sent")
            continue
        mine = set(x.watchlist(address))
        folder = x.account_dir(address)
        style = lm.style(folder) if folder is not None else None
        learned = None
        for c in sorted(by_close):
            if c + sd.WINDOW_MS <= since:
                continue
            lines = [dict(_readings_of(e, style), event=e, agrees=bool((e.get("spot") or {}).get("agrees")))
                     for e in by_close[c] if e["coin"] in mine]
            if not lines:
                continue
            if learned is None:
                learned = _learned(x, folder)
            #: QUIET AT THE LIMITS (S3, AD-9): with a limit, the counters read once before the close's message, then
            #: each message judged on the day's reads — quiet or held, never sent
            gate = None
            if folder is not None and qt.watched(folder, x.now()):
                #: A READ ONLY FOR A CLOSE WITH A LINE STILL TO SEND (review of S3, finding 4): the closes of the last
                #: 24 hours already decided ask nothing of Hyperliquid
                due = any(not store.fates(folder, y["event"]["id"], c) for y in lines)
                if x.counters is not None and due:
                    with ct.reading(folder):
                        x.counters(address, folder)
                gate = (lambda f=folder: qt.gate(f, x.now()))
            for log in x.send(folder, chat, c, sd.ordered(lines, learned), gate=gate):
                if log["fate"] == sd.SENT:
                    line["sent"] += 1
                    if log["t_ms"] - c > LATE_SEND_MS:
                        line["late_sends"].append({"coin": log["coin"], "kind": log["kind"], "t_ms": log["t_ms"]})
                elif log["fate"] == sd.DROPPED:
                    line["dropped"].append({"coin": log["coin"], "kind": log["kind"], "reason": log["reason"]})
                elif log["fate"] == sd.REFUSED:
                    line["refused"].append({"coin": log["coin"], "kind": log["kind"], "reason": log["reason"]})
                elif log["fate"] == qt.QUIETED:
                    line["quieted"] = line.get("quieted", 0) + 1


def replay(root, coin: str, *, candles: list, daily: list, funding: dict, first_ms: int, last_ms: int) -> list:
    """THE REPLAY COMMAND (AD-2): the events the detection finds over the closes from `first_ms` to `last_ms`, from a
    fresh state warmed on the day before; never scored against later prices."""
    st: dict = {}
    for c in range(first_ms - dt.DAY, first_ms, H):
        _, st = dt.detect(st, coin, candles, daily, funding, c)
    out = []
    for c in range(first_ms, last_ms + 1, H):
        events, st = dt.detect(st, coin, candles, daily, funding, c)
        out += events
    return out
