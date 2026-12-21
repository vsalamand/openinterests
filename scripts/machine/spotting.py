#!/usr/bin/env python3
"""SPOTTING, ONE HOURLY RUN — epic-spotting-notifications, S1 (« Events reach Vincent »).

    OI_NETWORK=mainnet OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout OI_SPOT_DIR=/var/lib/openinterests/spot \\
        OI_PUBLIC_ORIGIN=https://app.openinterests.trade OI_TG_TOKEN_AGENT=… OI_TG_CHAT_AGENT=… \\
        python scripts/machine/spotting.py
    python scripts/machine/spotting.py --replay 2026-12-17 [--coin SOL]
    python scripts/machine/spotting.py --ask-now      # the week's questions now (the Testnet trial, AD-108)

Run at :04:30 UTC by `openinterests-spotting.timer`. Detects the three universal events on the checked accounts'
watchlists (`spotting.live.checked`: the operator's, every account's while the 1h serving switch is on, story 7.4) at
the 1h close just past (and the closes a stopped service missed, logged dropped late), reading Hyperliquid as the
background reader « spotting » within the background readers' one ceiling; computes the event markets' closed-hour
readings with the asset page's functions; on Mainnet, sends one message per close to each checked account's own linked
chat, its alerts on (`spotting.send.chat_of`; the operator's S1 chat until he links one). On Testnet it
detects and logs, with no Telegram call. `--replay DAY` lists the events the detection finds over that served day's
kept candles and funding, beside each one's fate in the operator's log — never scored against later prices.
Exit 0 on a run, 1 when it failed, 2 when refused."""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.simulation.pilot import PilotRefusal, refuse_keys  # noqa: E402

H, DAY = 3_600_000, 86_400_000
#: THE SERVED PRODUCT'S ADDRESS OF EACH NETWORK, the links' (Vincent, 2026-12-16: « ok »); `OI_PUBLIC_ORIGIN` first
ORIGINS = {"mainnet": "https://app.openinterests.trade", "testnet": "https://testnet.openinterests.trade"}
#: THE COINBASE COLLECTOR'S FILES, named here rather than imported: the collector stays out of the GO's footprint
#: (`tests/test_spot_deploy_unit.py`); `tests/test_spotting_run.py` checks they are its own
STATUS, WATCHED = "coinbase/trades/status.json", "coinbase/trades/watched.json"
#: THE DAILY CANDLES THE KEY LEVELS NEED: the month before the current one, from its first day
DAILY_DAYS = 70
#: THE REVIEW'S BOUNDS (incident of 2026-12-21: from 02:04 to 04:15, three runs held until systemd's stop at :15 by the
#: review's whole read of 5m candles, weight 88, that never found room under the background's ceiling of 192 while
#: Markets' pass read 130 to 190 a minute; the run printed nothing): a read waits REVIEW_WAIT_S at most for its room,
#: none starts REVIEW_UNTIL_MS after the close; its series is then « not read » and the review ends well before :15
REVIEW_WAIT_S, REVIEW_UNTIL_MS = 30, 11 * 60_000
#: ONE PAGE OF BINANCE OR DERIBIT IN THE REVIEW: a public page of 60 kB answers in under a second (Mainnet, 2026-12-21:
#: 0.5 to 0.7 s); the decisions service keeps `outside.TIMEOUT_S`
REVIEW_OUTSIDE_TIMEOUT_S = 10
#: THE RUN'S OWN READS (adversarial review of #1801): the detection's and the readings' reads wait RUN_WAIT_S at most
#: for their room and none starts RUN_UNTIL_MS after the close — a market skipped is unread, judged at the next run (its
#: events then dropped late), the reads skipped kept on the run's line (`late_reads`); the day counters read before a
#: message wait until COUNTERS_UNTIL_MS at most (their read then unread). Every send leaves by :15 (`send.WINDOW_MS`)
RUN_WAIT_S, RUN_UNTIL_MS, COUNTERS_UNTIL_MS = 60, 9 * 60_000, 13 * 60_000
#: `--ask-now` REFUSED FROM A MINUTE BEFORE THE TIMER'S :04:30 TO SYSTEMD'S STOP AT :15 (TimeoutStartSec), each hour;
#: outside, its questions stop at the next :03:30
ASK_NOW_FROM_MS, ASK_NOW_TO_MS = (3 * 60 + 30) * 1000, 15 * 60_000


def _inputs(root, environ, net: str, *, clock, sleep, call):
    from openinterests.account import files as account_files
    from openinterests.app import watchlist as wl
    from openinterests.market import candle_tails, capture as cap, daily_cache, kept_series as series
    from openinterests.market import candles as cd, markets_facts as mf
    from openinterests.market.kept_candles import composing, kept
    from openinterests.market.spot import live
    from openinterests.spotting import facts as sf, run as sr, send as sd

    now = lambda: int(clock() * 1000)                                       # noqa: E731
    started = clock()

    def say(words):
        """ONE LINE A PHASE IN THE JOURNAL, its time since the run started; a line not written never stops the run."""
        try:
            print(f"spotting: {words} (+{clock() - started:.1f} s)", file=sys.stderr, flush=True)
        except Exception:                               # noqa: BLE001 — the journal's pipe closed or full: the run goes on
            pass
    close_s = now() // H * H / 1000

    class Late(cd.Unavailable):
        """A read the run's own bounds skipped: unavailable to every reader of `cd.Unavailable`."""

    def until(ms):
        """A pacer's sleep that never carries past `close + ms`: refused, its read skipped."""
        def bounded(s):
            if clock() + s > close_s + ms / 1000:
                raise Late("the run's time for reads is over")
            sleep(s)
        return bounded
    pacer = cd.pacer_for(root, "spotting", clock=clock, sleep=until(RUN_UNTIL_MS), within=RUN_WAIT_S)
    count = {"tails": 0, "late": []}

    def rest(coin, iv, start, end, **_k):
        try:
            if clock() >= close_s + RUN_UNTIL_MS / 1000:
                raise Late("the run's time for reads is over")
            try:
                return cd.read(coin, iv, start, end, pacer=pacer)
            except cd.Deferred:
                raise Late(f"no room in the background's minute within {RUN_WAIT_S} s") from None
        except Late:
            count["late"].append(f"{coin} {iv}")
            raise
    shadow = candle_tails.shadowed(root, rest)

    def tails(coin, iv, start, end, **k):
        if iv == "1h":
            count["tails"] += 1
        return shadow(coin, iv, start, end, **k)
    read = composing(root, tails, writer="spotting")
    daily_read = daily_cache.reader(root, read)
    spot_dir = environ.get("OI_SPOT_DIR")

    def watchlist(address):
        with account_files.acting(root, address):
            return list(wl.load(root).get("coins") or [])

    def candles(coin):
        try:
            return kept(root, coin, "1h", now_ms=now(), read=read, renew=False, writer="spotting")
        except cd.Unavailable as exc:
            raise sr.Unread(str(exc)) from None

    def daily(coin):
        try:
            return daily_read(coin, "1d", now() - DAILY_DAYS * DAY, now(), renew=False)
        except cd.Unavailable:
            return []

    def funding(coin, first, last):
        return series.funding_hours(root, coin, first, last)

    def row(coin):
        t = now()
        return sf.merged(root, coin, now_ms=t, capture=cap.latest(root, now_ms=t), read=read, daily_read=daily_read,
                         coinbase_rows=lambda c: mf.coinbase_hours(c, spot_dir))

    def product(coin):
        return (live.COLLECTED.get(coin) or {}).get("product")

    def watched(coins):
        if not spot_dir:
            return
        products = sorted(p for p in (product(c) for c in coins) if p)
        path = Path(spot_dir) / WATCHED
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"products": products, "t_ms": now()}))
        os.replace(tmp, path)

    def coinbase_done(close_ms):
        try:
            status = json.loads((Path(spot_dir) / STATUS).read_text())
            return int(status.get("updated_ms") or 0) >= close_ms
        except (OSError, ValueError, TypeError):
            return True

    #: THE REVIEW'S OWN PACER (S4, AD-87), its spend said beside the run's
    reviewing = {}

    def measures():
        served = sum(shadow.served.values()) if hasattr(shadow, "served") else 0
        got = {"weight": pacer.total, "tails": count["tails"], "served": served,
               "served_share": round(served / count["tails"], 3) if count["tails"] else None}
        if "pacer" in reviewing:
            got["review_weight"] = reviewing["pacer"].total
        if count["late"]:
            got["late_reads"] = list(count["late"])
        return got
    send = None
    base = environ.get("OI_PUBLIC_ORIGIN") or ORIGINS.get(net, "")
    token = environ.get(sd.TOKEN_ENV)
    counters = None
    if net == "mainnet" and token and base:
        def send(folder, chat, close_ms, lines, gate=None):
            return sd.deliver(folder, chat, close_ms, lines, token=token, base=base, now=now, call=call, sleep=sleep,
                              gate=gate)
        #: S3: THE DAY COUNTERS READ BEFORE A CLOSE'S MESSAGE, AS « spotting-counters » (AD-9, AD-12)
        from openinterests.spotting import counters as ct
        info, mark_00, _measures = ct.hyperliquid(root, net, clock=clock, sleep=until(COUNTERS_UNTIL_MS))

        def counters(address, folder):
            return ct.read(folder, address, now_ms=now(), info=info, mark_00=mark_00)
    def review(events):
        """PRE-ORDER REVIEW S4 (design 2.4.0, AD-86, AD-87): each event's typical order on the map of its close, built
        here from the files the run and the facts pass keep, as the decisions service's worker reads them, but as
        « spotting » (its reader and its kept files' writer role) and with no capture after the close; on the
        catalogue of the followed account's person (the packaged one when the night wrote none). No map-cache, no
        spent state written. Its reads bounded (REVIEW_WAIT_S, REVIEW_UNTIL_MS): a series they miss is « not read »."""
        from openinterests.coach import person
        from openinterests.preorder import catalogue as cm, map as pmap, worker
        from openinterests.spotting import typical
        close = max(int(e["close_ms"]) for e in events)
        reads = worker.Reads(root, clock=clock, sleep=sleep, who="spotting", not_after=True, within=REVIEW_WAIT_S,
                             until=(close + REVIEW_UNTIL_MS) / 1000, timeout=REVIEW_OUTSIDE_TIMEOUT_S)
        reviewing["pacer"] = reads.pacer
        w = worker.Worker(root, reads=reads, clock=clock, sleep=sleep)
        address = sd.operator(root, environ, net)
        catalogue = cm.load(person_dir=person.folder(root, net, address) if address else None)

        def map_of(coin, close_ms):
            say(f"review: the map of {coin}")
            return pmap.build(coin, close_ms, w.series(coin, close_ms))
        #: THE PREDICTED FUNDING AT THE EVENT'S CLOSE, its newest capture at or before it (design 2.5.0, AD-94)
        return typical.review_events(events, map_of, catalogue, now(), live_of=w.live)
    from openinterests.spotting import limits as lm, link, live as lv
    op = sd.operator(root, environ, net)
    #: THE S1 CHAT IN USE, WRITTEN FOR THE CARD (story 7.4): never the chat itself
    lm.note_followed(root, op, s1=sd.uses_s1(root, op, environ, net))

    def alerts(address):
        """S4 (SP-REQ-51): the account's alerts switch, on by default for the account spotting followed before S4."""
        doc = lm.profile_doc(account_files.account_root(root, address, net))
        followed = (address or "").lower() == (sd.operator(root, environ, net) or "")
        return link.on(doc, followed=followed), link.since(doc)
    return sr.Inputs(
        every=lambda: lv.every_account(root, environ), alerts=alerts,
        watchlist=watchlist, operator=lambda: sd.operator(root, environ, net),
        accounts=lambda: [p.name for p in account_files.accounts_with_data(root, net)],
        candles=candles, daily=daily, funding=funding, row=row,
        coinbase=lambda coin: bool(spot_dir and product(coin)), coinbase_done=coinbase_done,
        want=lambda coin: series.want(root, coin, now_ms=now()), watched=watched, measures=measures,
        now=now, sleep=sleep, send=send, chat=lambda address: sd.chat_of(root, address, environ, net),
        account_dir=lambda address: account_files.account_root(root, address, net), counters=counters,
        review=review, say=say,
        question=_question(root, environ, net, now=now, call=call, sleep=sleep) if send is not None else None), base


def _question(root, environ, net: str, *, now, call, sleep=time.sleep, force: bool = False):
    """S5 (design 2.6.0, AD-108): the week's questions of `deploy/person.json`'s person, to the operator's chat, as a
    `(until_ms) -> said` for the run; None when the bot, the public origin, the person or the chat is missing."""
    from openinterests.coach import person, question as q
    from openinterests.preorder import catalogue as cm
    from openinterests.spotting import send as sd
    token = environ.get(sd.TOKEN_ENV)
    base = environ.get("OI_PUBLIC_ORIGIN") or ORIGINS.get(net, "")
    name = person.read().get("person")
    address = sd.operator(root, environ, net)
    chat = sd.chat_of(root, address, environ, net) if address else None
    if not (token and base and name and chat):
        return None
    folder = Path(root) / net / person.COACH / name

    def colour_of(unit):
        #: I2 BY ITS BAND (`I2:amber@swing`): the band's colour in the person's version, its red band fixed
        fid, horizon = q.split(unit)
        fid, _, band = fid.partition(":")
        row = cm.load(person_dir=folder).row(fid, horizon) or {}
        return (row.get("band_colours") or {}).get(band, band) if band else row.get("colour")

    def ask(until_ms=None):
        return q.ask(folder, now_ms=now(), chat=chat, base=base, colour_of=colour_of, force=force,
                     until_ms=until_ms, clock=now, sleep=sleep, send=lambda body: sd.one(token, body, call=call),
                     remove=lambda message_id: sd.markup(token, chat, message_id, None, call=call))
    return ask


def replay(root, net: str, day: str, coin=None) -> int:
    """THE REPLAY COMMAND (AD-2): the events of one served day from what this machine kept, beside their fates."""
    from datetime import datetime, timezone
    from openinterests.account import files as account_files
    from openinterests.app import watchlist as wl
    from openinterests.market import daily_cache, kept_series as series
    from openinterests.market.kept_candles import stored
    from openinterests.spotting import run as sr, send as sd, store
    first = int(datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000) + H
    last = first + DAY - H
    operator = sd.operator(root, os.environ, net)
    if not coin and not operator:
        print("refused: no operator account, name a market with --coin", file=sys.stderr)
        return 2
    if coin:
        coins = [coin]
    else:
        with account_files.acting(root, operator):
            coins = list(wl.load(root).get("coins") or [])
    folder = account_files.account_root(root, operator, net) if operator else None
    for c in coins:
        kept = daily_cache._load(root, c)
        daily = [k for k in (kept or {}).get("rows") or [] if k["t"] < first - H]
        funding = series.funding_hours(root, c, first - 2 * DAY, last)
        for e in sr.replay(root, c, candles=stored(root, c, "1h"), daily=daily, funding=funding,
                           first_ms=first, last_ms=last):
            fates = [x["fate"] + (f" ({x['reason']})" if x.get("reason") else "")
                     for x in (store.fates(folder, e["id"], e["close_ms"]) if folder else [])]
            print(json.dumps({"close": datetime.fromtimestamp(e["close_ms"] / 1000, timezone.utc).strftime("%H:%M"),
                              "coin": c, "kind": e["kind"], "levels": [x["name"] for x in e["levels"]],
                              "id": e["id"], "fates": fates}))
    return 0


def main(environ=None, argv=None, *, clock=time.time, sleep=time.sleep, call=None) -> int:
    environ = os.environ if environ is None else environ
    argv = sys.argv[1:] if argv is None else argv
    try:
        refuse_keys(dict(environ))
        if not environ.get("OI_MOMENTUM_DIR"):
            raise PilotRefusal("missing ['OI_MOMENTUM_DIR']")
        from openinterests.execution import network
        net = network.current(environ)
    except Exception as exc:                            # noqa: BLE001 — refused: a key, a root or a network missing
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    root = environ["OI_MOMENTUM_DIR"]
    if argv[:1] == ["--replay"]:
        from datetime import datetime
        try:
            datetime.strptime(argv[1], "%Y-%m-%d")
            coin = argv[argv.index("--coin") + 1] if "--coin" in argv else None
        except (IndexError, ValueError):
            print("usage: spotting.py --replay YYYY-MM-DD [--coin COIN]", file=sys.stderr)
            return 2
        return replay(root, net, argv[1], coin)
    from openinterests.spotting import run as sr, send as sd
    if argv[:1] == ["--ask-now"]:
        #: THE TESTNET TRIAL'S DOOR (design 2.6.0, AD-108): the week's questions sent now, on any network whose bot is
        #: configured; no detection, no alert
        ask = _question(root, environ, net, now=lambda: int(clock() * 1000), call=call or sd.call, sleep=sleep,
                        force=True)
        if ask is None:
            print(f"refused: {sd.TOKEN_ENV}, {sd.CHAT_ENV}, the public origin or deploy/person.json missing",
                  file=sys.stderr)
            return 2
        from openinterests.spotting import store
        #: NEVER IN THE HOURLY RUN'S WINDOW (adversarial review of #1792 c7225082): holding the run's lock when the
        #: timer starts made the hourly run stop at once, its alerts skipped
        now_ms = int(clock() * 1000)
        into = now_ms % H
        if ASK_NOW_FROM_MS <= into < ASK_NOW_TO_MS:
            print("refused: inside the hourly spotting run's window (:03:30 to :15), try after :15", file=sys.stderr)
            return 2
        #: ITS LAST QUESTION LEAVES BEFORE THE NEXT RUN'S WINDOW OPENS
        until_ms = now_ms - into + ASK_NOW_FROM_MS + (H if into >= ASK_NOW_FROM_MS else 0)
        #: UNDER THE RUN'S LOCK (adversarial review of d78c39e0): never beside an hourly run or another `--ask-now`
        with store.run_lock(root) as mine:
            if not mine:
                print("refused: a spotting run is in progress", file=sys.stderr)
                return 2
            print(f"question: {json.dumps(ask(until_ms), sort_keys=True)}", flush=True)
        return 0
    #: SYSTEMD'S STOP AT :15 (TimeoutStartSec) AS AN EXIT: the run's line is written in its `finally`
    import signal
    main_thread = threading.current_thread() is threading.main_thread()
    before = signal.signal(signal.SIGTERM, lambda *_: sys.exit(143)) if main_thread else None
    try:
        x, base = _inputs(root, environ, net, clock=clock, sleep=sleep, call=call or sd.call)
        line = sr.run(root, x, net=net, base=base)
    finally:
        if main_thread:
            signal.signal(signal.SIGTERM, before)
    print(f"spotting {line['close_ms']}: {len(line['coins'])} markets, {line['events']} events, {line['sent']} sent, "
          f"{len(line['dropped'])} dropped, {len(line['refused'])} refused, {len(line['unread'])} unread; "
          f"weight {line.get('weight')}, {line['duration_s']} s", flush=True)
    for note in line.get("notes") or []:
        print(note, file=sys.stderr)
    if line.get("sending") == "not configured":
        print(f"Mainnet sends nothing: {sd.TOKEN_ENV} or the public origin missing", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
