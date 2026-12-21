"""YOUR TRADES (epic history report, S3): the account's history record (`account.insights`, `history-insights.json`)
drawn where the user already looks — the validated mock-ups of round 12 (`ux-epic-history-report/scripts/insight.py`,
reviews commit 8383bacc; Vincent, 2026-12-16: « ok je valide les cinq recommandations »), ported, never imported:

- PORTFOLIO'S BLOCK (`block`), after Positions — after Balances on a phone (HR-REQ-109) —: the account's tiles (« Last
  month » from 10 trades, « All trades »), What costs, What pays, the trades under 10, Stops and exits, the period line
  (HR-REQ-63); its loading (HR-REQ-90); one trade, its row and « 1 trade · <date> » (HR-REQ-92).
- THE ASSET PAGE'S TILE (`asset_tile`), « Your <coin> trades », first of Market data (HR-REQ-95).
- THE TRADE JOURNAL'S FILTERS (`filters`, `filters_html`): a row or a tile opens the journal on its trades (`?f=<id>`),
  its chip, Clear, Rename for a profile, the filtered summary (HR-REQ-56, HR-REQ-97, HR-REQ-98, HR-REQ-59).

Every figure is the record's — its trades, each with its net, its stop status and its R, its profiles, its 1 % read —,
summed at most, never recomputed from fills; the record « not read » or without a trade, nothing (HR-REQ-78,
HR-REQ-80). Fixed labels, the profiles' short names, figures and the user's names only (INV-2, HR-REQ-58); every dollar
result with its sample (INV-5). Market data's tile (`market_data._card`) and the journal's rows only: no new component,
no script on Portfolio (its minute's refresh swaps the page in place) — « Show all » a `<details>`."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from decimal import Decimal as D

from openinterests.account import insights as I, month_ends as ME
from openinterests.app import market_data, ui
from openinterests.app.balances import usd

h = ui.h
#: NO CURVE UNDER 5 TRADES (HR-REQ-89: a line through 2 points draws a trend that is not there)
CURVE_FROM = 5
#: FIVE ROWS, THEN « SHOW ALL » (HR-REQ-55)
SHOW = 5
#: THE LISTS' MARKS, THE TRADES UNDER 10 AND « LAST MONTH » FROM THIS MANY TRADES (HR-REQ-46, HR-REQ-79, HR-REQ-88)
FROM = 10
LOADING = "loading"
JOURNAL = "portfolio/journal/"
GONE = "Had gone 1 % their way"
NO_STOP = "No stop"


# -- the record, read -----------------------------------------------------------------------------------------------
def trades(rec) -> "list | str | None":
    """THE BLOCK'S STATE: None — no block: the history not read (HR-REQ-80), or read without a trade (HR-REQ-78) —;
    `LOADING` — no record yet, or one made before its trades were kept (HR-REQ-90) —; else the trades, oldest first,
    each `{k, coin, side, closed_ms, net: D, won, stop, r: D | None}`."""
    last = (rec or {}).get("last") or {}
    if last.get("status") == I.NOT_READ:
        return None
    if not rec or not isinstance(rec.get("trades"), list):
        return LOADING
    out = []
    for t in rec["trades"]:
        net = D(str(t["net"]))
        out.append(dict(t, net=net, won=net > 0, r=None if t.get("r") is None else D(str(t["r"]))))
    return sorted(out, key=lambda t: t["closed_ms"]) or None


def _profiles(rec) -> "dict | None":
    got = (rec or {}).get("profiles")
    return got if isinstance(got, dict) else None


def _r_on(ts) -> bool:
    """R SHOWN ONLY WHILE MORE THAN HALF OF THE ACCOUNT'S TRADES HAVE *STOP KNOWN* (HR-REQ-113, HR-REQ-86); its R « not
    read »: none (the record keeps an R for a *stop known* trade only)."""
    return sum(1 for t in ts if t["r"] is not None) * 2 > len(ts)


# -- the words ------------------------------------------------------------------------------------------------------
def _n(n: int) -> str:
    return "1 trade" if n == 1 else f"{n:,} trades"


def evidence(n: int, won: int, mark=None) -> str:
    """THE FOOT LINE (INV-5): the sample and its wins, then the mark the record gives (« few trades », « steady »,
    « mixed », « N % from one trade »); one trade, « 1 trade »."""
    if n == 1:
        return "1 trade"
    return f"{_n(n)} · {won:,} won" + (f" · {mark}" if mark else "")


def _r_text(x) -> str:
    from openinterests.app.portfolio_page import _r_text
    return _r_text(x)


def _counted(n: int, with_stop: bool) -> str:
    """THE R LINE'S COUNT: « 21 trades »; on the monthly report's panel « 21 with stop » (framing 100-monthly-report,
    departure 6: served, the panel put 25, 26, 29 and 31 « trades » side by side)."""
    return f"{n:,} with stop" if with_stop else _n(n)


def r_line(ts, on: bool, with_stop: bool = False) -> str:
    """THE R UNDER THE DOLLARS (the builder's decision of 2026-12-17, HR-REQ-21): « −3.57R · 21 trades », the sum of the
    R of the set's *stop known* trades and their number; none while few stops are known."""
    known = [t["r"] for t in ts if t["r"] is not None]
    return f"{_r_text(sum(known, D(0)))} · {_counted(len(known), with_stop)}" if on and known else ""


def tone(x) -> str:
    return "pos" if x > 0 else "neg" if x < 0 else ""


def _date(ms: int, year: bool = True) -> str:
    d = datetime.fromtimestamp(ms / 1000, ui.PARIS)
    return f"{d.day} {d.strftime('%b %Y' if year else '%b')}"


def curve(ts, cls: str = "") -> str:
    """THE SET'S CUMULATIVE NET BY CLOSE (HR-REQ-110), in Market data's curve place (90 × 28); under 5 trades none
    (HR-REQ-89)."""
    if len(ts) < CURVE_FROM:
        return ""
    ys, run = [D(0)], D(0)
    for t in sorted(ts, key=lambda t: t["closed_ms"]):
        run += t["net"]
        ys.append(run)
    lo, hi = min(ys), max(ys)
    span = (hi - lo) or D(1)
    n = len(ys) - 1
    pts = " ".join(f"{2 + 86 * i / n:.1f},{26 - float((y - lo) / span) * 24:.1f}" for i, y in enumerate(ys))
    return (f'<svg class="mds icv {cls}" viewBox="0 0 90 28" width="90" height="28" aria-hidden="true">'
            f'<polyline points="{pts}" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg>')


# -- the filters' ids -------------------------------------------------------------------------------------------------
def profile_id(p: dict) -> str:
    return "p-" + hashlib.sha1(I.definition(p).encode()).hexdigest()[:12]


def month_of(now_ms: int) -> tuple:
    """THE LAST FULL UTC MONTH before `now_ms`: `(year, month)`."""
    d = datetime.fromtimestamp(now_ms / 1000, timezone.utc)
    return (d.year, d.month - 1) if d.month > 1 else (d.year - 1, 12)


def _in_month(t, ym) -> bool:
    d = datetime.fromtimestamp(t["closed_ms"] / 1000, timezone.utc)
    return (d.year, d.month) == ym


def month_title(ym) -> str:
    """« November »: the month tile's title, the trades closed in that UTC month (Vincent, 2026-12-18: « December plutôt
    que closed in December »)."""
    return datetime(ym[0], ym[1], 1).strftime("%B")


def month_id(ym) -> str:
    return f"m-{ym[0]:04d}-{ym[1]:02d}"


def month_end_ms(ym) -> int:
    """THE MONTH'S END: the first instant of the next UTC month."""
    y, m = (ym[0], ym[1] + 1) if ym[1] < 12 else (ym[0] + 1, 1)
    return int(datetime(y, m, 1, tzinfo=timezone.utc).timestamp() * 1000)


def first_read_ms(rec) -> "int | None":
    """THE ACCOUNT'S FIRST COMPLETE HISTORY READ HOLDING A TRADE, the record's own: its baseline's time, or the oldest
    baseline it superseded (`insights.run`); none, None."""
    sets = [(rec or {}).get("baseline"), *((rec or {}).get("superseded") or [])]
    got = [int(x["at_ms"]) for x in sets if isinstance(x, dict) and isinstance(x.get("at_ms"), int)]
    return min(got) if got else None


def raises(rec, state: dict, now_ms: int) -> list:
    """THE DOTS ON « PORTFOLIO » THE RECORD RAISES NOW (HR-REQ-100, HR-REQ-101), `state` (`usage.dot`'s) updated: their
    causes, « first » and « month ». Nothing while the record holds no trade, is not read (HR-REQ-78, HR-REQ-80) or has
    no complete read. « first » once, after the first complete read holding a trade; « month » when a monthly recap
    becomes new — the block's own « Last month » (an account of 10 trades or more, a trade in the last full month) —,
    that month ended after the first read, never twice for one month."""
    ts = trades(rec)
    first = first_read_ms(rec)
    if not isinstance(ts, list) or not ts or first is None:
        return []
    out = []
    if not isinstance(state.get("first_ms"), int):
        state.update(first_ms=first, portfolio="first", recap=None, recap_new=False)
        out.append("first")
    ym = month_of(now_ms)
    if len(ts) >= FROM and any(_in_month(t, ym) for t in ts) and month_end_ms(ym) > state["first_ms"] \
            and state.get("recap") != month_id(ym):
        #: A RECAP NEW AT THE FIRST READ ITSELF (a month ended between the first read and the first view after it): one
        #: dot on « Portfolio », the first read's, counted once; the dot beside « Last month » all the same
        state.update(recap=month_id(ym), recap_new=True)
        if not out:
            state.update(portfolio="month")
            out.append("month")
    return out


def coin_id(coin: str) -> str:
    return "c-" + ui.slug(coin)


def _href(ident: str) -> str:
    return f"{JOURNAL}?f={ident}"


# -- the parts ------------------------------------------------------------------------------------------------------
def tile(ident: str, name: str, net, ts, *, href: "str | None", foot: str, r: str = "", name_html: str = "") -> str:
    """MARKET DATA'S TILE (`market_data._card`) AS A LINK: its name, its dollars and their curve, the R under the
    dollars while stops are known, its foot — no pill, no mark line (round 12)."""
    figs = f'<b class="{tone(net)}">{h(usd(net, sign=True))}</b>' + (f'<span class="ir">{h(r)}</span>' if r else "")
    return market_data._card(ident, name_html or h(name), "", figs, curve(ts, tone(net)), h(foot), "itile", href=href)


def skeleton(name: str) -> str:
    """A TILE LOADING AT ITS FINAL HEIGHT (HR-REQ-90): its name, its figure, curve and foot blurred."""
    return market_data._card("loading", h(name) or "&nbsp;", "", '<b class="oi-sk" aria-busy="true"></b>',
                             '<span class="mds oi-sk" aria-busy="true"></span>',
                             '<span class="oi-sk" aria-busy="true"></span>', "itile")


def stats(ts) -> tuple:
    return len(ts), sum(1 for t in ts if t["won"]), sum((t["net"] for t in ts), D(0))


def _all(rec, ts, on: bool, with_stop: bool = False) -> tuple:
    """ALL TRADES, the pass's own result (`last.results.all`, the exact nets and R summed and rounded once): `(n, won,
    net, its R line)` — its trades' sums when it has none."""
    got = (((rec or {}).get("last") or {}).get("results") or {}).get("all") or {}
    if got.get("trades") == len(ts) and got.get("dollars") is not None:
        r, known = got.get("r"), int(got.get("r_trades") or 0)
        line = (f"{_r_text(D(str(r)))} · {_counted(known, with_stop)}"
                if on and known and r not in (None, I.NOT_READ) else "")
        return len(ts), int(got.get("won") or 0), D(str(got["dollars"])), line
    return (*stats(ts), r_line(ts, on, with_stop))


def trade_row(t, two=()) -> str:
    """A TRADE'S ROW (HR-REQ-91, HR-REQ-114): its market and side, its first two short names, its net and its close;
    it opens the Trade journal (HR-REQ-115)."""
    pill = f'<span class="pill side{" short" if t["side"] == "Short" else ""}">{h(t["side"])}</span>'
    sub = f'<div class="sub">{h(" · ".join(two))}</div>' if two else ""
    return (f'<a class="row hold jrow irow" href="{JOURNAL}">{ui.logo(t["coin"])}<div class="mid"><div class="name">'
            f'{ui.name(t["coin"])}{pill}</div>{sub}</div><div class="end"><div class="fig {tone(t["net"])}">'
            f'{h(usd(t["net"], sign=True))}</div><div class="sub">{h(_date(t["closed_ms"], False))}</div></div></a>')


def _two(rec, t) -> list:
    return list((((_profiles(rec) or {}).get("per_trade") or {}).get(t["k"]) or {}).get("two") or [])


def row(p: dict, names: dict, by_key: dict, flag: "str | None" = None, mark: bool = True) -> str:
    """A LIST'S ROW (the journal's `.jrow`): the user's name or the short name, its foot — the computed name first when
    the user named it (HR-REQ-60), the sample, wins and mark —, its curve, its dollars and, while stops are known, its R
    and the trades it covers. `flag`: the profile turned losing at the month end (value measure, VM-REQ-34), its pill
    after the name, the row opening the journal on the flag's own trades (`flag` its filter id, VM-REQ-24); `mark`
    False, no mark (a What costs row with the pill: « steady » read as the opposite verdict, framing 100, departure 7)."""
    mine = names.get(I.definition(p))
    sub = (f'{p["name"]} · ' if mine else "") + evidence(int(p["n"]), int(p["won"]), p.get("mark") if mark else None)
    dollars = D(str(p["dollars"]))
    ts = [by_key[k] for k in p.get("trades") or () if k in by_key]
    r = f'{_r_text(p["r"])} · {_n(int(p["r_trades"]))}' if p.get("r") is not None and p.get("r_trades") else ""
    pill = TURNED if flag else ""
    return (f'<a class="row hold jrow irow" href="{h(_href(flag or profile_id(p)))}"><div class="mid"><div class="name">'
            f'<span class="rn">{h(mine or p["name"])}</span>{pill}</div><div class="sub">{h(sub)}</div></div>'
            f'{curve(ts, tone(dollars))}<div class="end"><div class="fig {tone(dollars)}">{h(usd(dollars, sign=True))}'
            f'</div>' + (f'<div class="sub">{h(r)}</div>' if r else "") + "</div></a>")


def listing(title: str, ps: list, names: dict, by_key: dict, tried: int, flagged: "dict | None" = None) -> str:
    """WHAT COSTS, WHAT PAYS (HR-REQ-48, HR-REQ-49): five rows, the rest behind « Show all » (HR-REQ-55), « None » when
    empty (HR-REQ-116); behind the title's ⓘ, how many listed of the groupings tried, by dollars (HR-REQ-53).
    `flagged`: `{definition: the flag's filter id}`, a flagged profile among the five rows carrying the pill in the
    place of its mark (VM-REQ-34)."""
    flagged = flagged or {}
    rows = []
    for i, p in enumerate(ps):
        fid = flagged.get(I.definition(p)) if i < SHOW else None
        rows.append(row(p, names, by_key, flag=fid, mark=not fid))
    more = (f'<details class="rmore"><summary class="btn rall">Show all</summary>{"".join(rows[SHOW:])}</details>'
            if len(rows) > SHOW else "")
    body = "".join(rows[:SHOW]) + more or '<div class="empty">None</div>'
    tip = ui.info(f"{len(ps):,} listed · {tried:,} tried · by dollars") if tried else ""
    return f'<section class="rsec ilist"><div class="rh"><h5 class="rinfo">{h(title)}{tip}</h5></div>{body}</section>'


def apart(rec, ts) -> str:
    """STOPS AND EXITS (HR-REQ-64, HR-REQ-66): the trades without a stop, the losing trades that had gone 1 % their way
    — dollars and number, no curve (HR-REQ-111) —; from 10 trades a tile of fewer than 10 left out (HR-REQ-93); the
    title after what it holds, none when empty (HR-REQ-94)."""
    without = [t for t in ts if t.get("stop") == I.WITHOUT_STOP]
    one = (_profiles(rec) or {}).get("one_percent") or {}
    gone = list(one.get("trades") or [])
    out = []
    if without and not (len(ts) >= FROM and len(without) < FROM):
        out.append(tile("nostop", NO_STOP, stats(without)[2], [], href=_href("nostop"), foot=_n(len(without))))
    if gone and not (len(ts) >= FROM and len(gone) < FROM):
        tip = ui.info("Price 1 % past the entry their way on an hourly candle, then closed at a loss · "
                      f"{int(one.get('covered') or 0):,} losing trades read")
        out.append(tile("gone", GONE, D(str(one.get("dollars") or 0)), [], href=_href("gone"),
                        foot=f"{len(gone):,} losing trade{'' if len(gone) == 1 else 's'}",
                        name_html=f'<span class="rinfo">{h(GONE)}{tip}</span>'))
    if not out:
        return ""
    title = "Stops and exits" if len(out) == 2 else "Stops" if 'data-t="nostop"' in out[0] else "Exits"
    return (f'<section class="rsec iapart"><div class="rh"><h5>{title}</h5></div>'
            f'<div class="igrid i{len(out)}">{"".join(out)}</div></section>')


def read_line(ts) -> str:
    """THE PERIOD LINE (HR-REQ-70): the first and last closes and the markets; one trade, « 1 trade · <date> »
    (HR-REQ-92). The date from which a cut history is complete stays in the record (HR-REQ-71)."""
    if len(ts) == 1:
        return f'<div class="iread"><span>1 trade · {h(_date(ts[0]["closed_ms"]))}</span></div>'
    markets = len({t["coin"] for t in ts})
    return (f'<div class="iread"><span>{h(_date(ts[0]["closed_ms"]))} to {h(_date(ts[-1]["closed_ms"]))} · '
            f'{markets:,} market{"" if markets == 1 else "s"}</span></div>')


HEAD = '<div class="rh"><h5>Your trades</h5></div>'


# -- the month's review (pre-order review S3.6; mock-ups 98-pre-order-review-s3, team review's synchro point 1) -------
ALERTS = "alert"
FROM_ALERTS = "From alerts"


def from_alerts(ts, ym) -> list:
    """HIS TRADES OPENED FROM AN ALERT AND CLOSED IN THE MONTH `ym` (AD-76, AD-83): the opening item, his first reviewed
    entry, carries an `alert_id` (`coach.week.from_alerts`' rule); the Portfolio row and the journal's `?f=alert` both
    read this one list."""
    return [t for t in ts or () if _in_month(t, ym) and (t.get("reviews") or ())
            and isinstance(t["reviews"][0], dict) and t["reviews"][0].get("alert_id")]


def review_of(root, net: str, address: str, now_ms: int) -> "dict | None":
    """THE MONTH'S « MEASURE » OF THE ACCOUNT (AD-83): `coach.measure.sums` of the person's outcomes register over the
    last full UTC month — each outcome dated at its end, as the month tile dates a trade by its close —, its total, or
    None while the register holds none for this account (not written yet, the night not run: no row, never a zero)."""
    from openinterests.coach import measure, outcomes, person
    ym = month_of(now_ms)
    start = int(datetime(ym[0], ym[1], 1, tzinfo=timezone.utc).timestamp() * 1000)
    end = month_end_ms(ym)
    lines = outcomes.register(person.folder(root, net, address), start, end)
    return measure.sums(lines, address, start, end).get(measure.TOTAL)


def _jrow(name: str, sub: str, fig, href: "str | None") -> str:
    """What costs' row (`row`) with no curve: its name, its foot, its dollars; a link only when trades are behind it."""
    tag, attr = ("a", f' href="{h(href)}"') if href else ("div", "")
    return (f'<{tag} class="row hold jrow irow"{attr}><div class="mid"><div class="name"><span class="rn">{h(name)}'
            f'</span></div><div class="sub">{h(sub)}</div></div><div class="end"><div class="fig {tone(fig)}">'
            f'{h(usd(fig, sign=True))}</div></div></{tag}>')


def review_section(m: "dict | None", alerts: list, ym) -> str:
    """« REVIEW · NOVEMBER » UNDER THE TWO TILES: « Avoided » (« Missed » when the month's net is below zero) with what
    was dropped and changed, the net of the replays and the changes as if sent — no trade list behind it —; « From
    alerts » with its trades and wins, opening the Trade journal on them; behind the title's ⓘ the window and what each
    counts. Neither: no block."""
    rows = ""
    #: ONLY WHAT HAS A FIGURE (review of ea5ed3a4): « changed then added » has none in the net (`measure.sums`), so it
    #: is neither counted in « changed » nor makes a row of $0.00 on its own
    if m and (int(m.get("dropped") or 0) or int(m.get("changed") or 0)):
        net = D(str(m.get("net_usd") or 0))
        changed = int(m.get("changed") or 0)
        parts = [f'{int(m["dropped"]):,} dropped'] if int(m.get("dropped") or 0) else []
        parts += [f"{changed:,} changed"] if changed else []
        rows += _jrow("Avoided" if net >= 0 else "Missed", " · ".join(parts), net, None)
    if alerts:
        n, won, net = stats(alerts)
        rows += _jrow(FROM_ALERTS, evidence(n, won), net, _href(ALERTS))
    if not rows:
        return ""
    name = month_title(ym)
    tip = ui.info(f"Closed in {name} · Dropped or changed after a flag, as if sent · Trades opened from an alert · "
                  "not in your balance")
    return (f'<section class="rsec ilist irv"><div class="rh"><h5 class="rinfo">Review · {h(name)}{tip}</h5></div>'
            f'{rows}</section>')


# -- the monthly report (epic value measure, story 2.2; framing 96-value-measure, drawn on the served page in framing
# 100-monthly-report, Vincent 2026-12-21: « Ok pour les mquattes du rapportmensuel ») -----------------------------------
#: THE PILL OF A PROFILE TURNED LOSING (VM-REQ-34): the served red pill
TURNED = '<span class="pill short vmturn">Turned losing</span>'
#: THE R COLUMN'S ⓘ (VM-REQ-26, VM-REQ-40): fixed words, no sentence (framing 100, departure 3)
R_TIP = "Sum of R, last 30 trades with a stop, at each month end, ±1 standard error"
#: THE HISTOGRAM (VM-REQ-33, framing 100, departure 1): bars 14 px wide, 26 px apart, over 30 px; the last ten month
#: ends at most, the widest that fits the R column at 1280
PITCH, BAR, AREA, LAST = 26, 14, 30, 10


def month_key(ym) -> str:
    return f"{ym[0]:04d}-{ym[1]:02d}"


def shown(ends, month: str, hide_logic: "dict | None" = None) -> "dict | None":
    """A MONTH END AS THE PAGE READS IT (C4, VM-REQ-37, VM-REQ-39): its `current`, the value the last complete pass
    kept — a month end no longer computable (a history cut) keeps its result of a former logic, shown all the same
    (adversarial review of 3bb98e7f, finding 1) —; while the file is stale and a pass is due, `hide_logic` the code's
    logic, a result of another logic none. None without a record."""
    if not isinstance(ends, dict) or not isinstance(ends.get("months"), dict):
        return None
    entry = ends["months"].get(month)
    cur = entry.get("current") if isinstance(entry, dict) else None
    if not isinstance(cur, dict) or (hide_logic is not None and cur.get("logic") != hide_logic):
        return None
    return cur


def trend(ends, upto: str, hide_logic: "dict | None" = None) -> list:
    """THE MONTH ENDS' R, oldest first, from the first that showed R up to `upto` (VM-REQ-33, VM-REQ-52): each a month
    end shown (`shown`) whose `shows_r` is true; a dollars-only month end between two gives no bar."""
    out = []
    for month, entry in sorted((ends.get("months") or {}).items()):
        if month > upto:
            break
        cur = shown(ends, month, hide_logic)
        if cur and cur.get("shows_r") and (cur.get("r") or {}).get("r") is not None:
            out.append({"month": month, "end_ms": int(entry["end_ms"]), "r": D(str(cur["r"]["r"]))})
    return out


def day(end_ms: int) -> str:
    """THE MONTH END'S LAST DAY, « Dec 31 » (framing 100, departure 3)."""
    d = datetime.fromtimestamp(end_ms / 1000 - 86400, timezone.utc)
    return f"{d.strftime('%b')} {d.day}"


def bars(ends: list) -> str:
    """THE MONTH ENDS' R AS A HISTOGRAM (VM-REQ-33): one solid bar per month end on one scale, a zero line, green above,
    red below, the month in three letters under it; its day and R said on a tap or a click (the ⓘ's tip), and in its
    name; none under two month ends."""
    if len(ends) < 2:
        return ""
    vals = [float(m["r"]) for m in ends]
    top, bot = max(max(vals), 0.0), min(min(vals), 0.0)
    px = AREA / ((top - bot) or 1.0)
    zero = top * px
    out, said = [], []
    for i, (m, x) in enumerate(zip(ends, vals)):
        hgt = max(abs(x) * px, 1.5)
        y = zero - hgt if x > 0 else zero
        say = f'{day(m["end_ms"])}: {_r_text(m["r"])}'
        said.append(say)
        name = datetime.strptime(m["month"], "%Y-%m").strftime("%b")
        out.append(f'<button type="button" class="vb oii {tone(m["r"])}" data-tip="{h(say)}" aria-label="{h(say)}" '
                   f'style="left:{i * PITCH + (PITCH - BAR) // 2}px;top:{y:.1f}px;height:{hgt:.1f}px"></button>'
                   f'<span class="vl" style="left:{i * PITCH}px">{h(name)}</span>')
    return (f'<span class="vbars" role="img" aria-label="{h("; ".join(said))}" style="width:{len(vals) * PITCH}px">'
            f'<i class="vz" style="top:{zero:.1f}px"></i>{"".join(out)}</span>')


def r_part(cur: dict, end_ms: int, ends: list) -> str:
    """THE MONTH END'S R COLUMN (VM-REQ-29, VM-REQ-30, VM-REQ-33): « Last N with stop ⓘ », the recorded R and its
    « ± », the histogram, the month end's day; it opens the Trade journal."""
    n = int(cur["r"]["trades"])
    r = D(str(cur["r"]["r"]))
    fig = f'<b class="{tone(r)}">{h(_r_text(r))}</b>' + (f'<em>±{h(str(cur["se"]))}R</em>' if cur.get("se") else "")
    name = f'<span class="mdn rinfo">Last {n:,} with stop{ui.info(R_TIP)}</span>'
    return (f'<a class="vmp vmrp" href="{JOURNAL}"><div class="mdr">{name}</div><div class="mdb"><div class="mdf">'
            f'{fig}</div>{bars(ends[-LAST:])}</div><div class="mdl">{h(day(end_ms))}</div></a>')


R_LOADING = ('<div class="vmp vmrp" aria-busy="true"><div class="mdr"><span class="mdn">&nbsp;</span></div><div class="mdb">'
             '<div class="mdf"><b class="oi-sk"></b></div></div><div class="mdl"><span class="oi-sk"></span></div></div>')


def flags_of(cur: "dict | None") -> list:
    """THE PROFILES TURNED LOSING AT THE SHOWN MONTH END (VM-REQ-34, VM-REQ-35): its recorded flags, none while they
    are pending."""
    if not cur or cur.get("flags_status") != ME.COMPLETE:
        return []
    return [f for f in cur.get("flags") or () if isinstance(f, dict) and f.get("key") and f.get("trades")]


def flag_id(month: str, f: dict) -> str:
    """THE FLAG'S FILTER (VM-REQ-24): `f-<YYYY-MM>-<its definition's digest>`, the flag's recorded trades."""
    return f"f-{month}-" + hashlib.sha1(I.definition(f).encode()).hexdigest()[:12]


SEP = " · "
_WON = re.compile(r"\b(\d[\d,]*) won\b")
_ATTR = re.compile(r'\b((?:data-tip|title|aria-label|alt)=")([^"]*)"')
_NAME = re.compile(r'(<span class="rn">)([^<]*)')
#: THE 12 PX SPACE BETWEEN A LINE'S PARTS: a space within, kept (`white-space:pre`) inside its fixed width, so that the
#: line's text reads « 4 trades 2 wins », never « 4 trades2 wins »
GAP = '<span class="vgap"> </span>'


def plain_name(text: str) -> str:
    """A SHORT NAME WITHOUT « · » (round 9): « Shorts · ZEC » is « Shorts, ZEC », « Under 1h · With 4h trend » « Under
    1h, with 4h trend »."""
    parts = text.split(SEP)
    return ", ".join([parts[0]] + [p[0].lower() + p[1:] if len(p) > 1 and p[1].islower() else p for p in parts[1:]])


def wins(text: str) -> str:
    return _WON.sub(lambda m: f'{m.group(1)} {"win" if m.group(1) == "1" else "wins"}', text)


def standard(html: str) -> str:
    """ROUND 9 (Vincent, 2026-12-17), « YOUR TRADES » ONLY: no « · » — a line's parts apart by the 12 px space
    (`.vgap`), a tip's by commas, a short name's by a comma —, « N wins » for « N won »."""
    html = _NAME.sub(lambda m: m.group(1) + plain_name(m.group(2)), html)
    parts = re.split(r"(<[^>]*>)", html)
    for i, p in enumerate(parts):
        if p.startswith("<"):
            parts[i] = _ATTR.sub(lambda m: m.group(1) + wins(m.group(2)).replace(SEP, ", ") + '"', p)
        else:
            parts[i] = wins(p).replace(SEP, GAP)
    return "".join(parts)


def panel(tiles: list, cur: "dict | None", ends, month: str, *, loading: bool, flag_rows: str,
          hide_logic: "dict | None" = None) -> str:
    """« YOUR TRADES » AS ONE PANEL (VM-REQ-27 to VM-REQ-32): the month tile, the month end's R column while the record
    shows R (VM-REQ-31; dollars only, none), « All trades »; the R column only with the month's tile (VM-REQ-28),
    loading while this view's pass records the month ends (AD-27); the flags across the panel."""
    has_month = bool(tiles) and 'data-t="month"' in tiles[0]
    col = ""
    if has_month and loading:
        col = R_LOADING
    elif has_month and cur and cur.get("shows_r") and (cur.get("r") or {}).get("r") is not None:
        col = r_part(cur, int(ends["months"][month]["end_ms"]), trend(ends, month, hide_logic))
    cells = (tiles[0] + col + "".join(tiles[1:])) if has_month else "".join(tiles)
    n = 3 if col else 2 if has_month else 1
    flags = f'<div class="vmflag">{flag_rows}</div>' if flag_rows else ""
    return f'<div class="vmrow vmr{n}">{cells}{flags}</div>'


def block(rec, names=None, *, now_ms: int, review: "dict | None" = None, ends: "dict | None" = None,
          ends_loading: bool = False, hide_logic: "dict | None" = None) -> str:
    """PORTFOLIO'S « YOUR TRADES » (HR-REQ-63, HR-REQ-109): none, loading, one trade, 2 to 9, 10 and more; under its
    tiles the month's review (`review`, `review_of`'s; pre-order review S3.6). Its tiles one panel with the month end's
    R from `ends` (`account.month_ends`' record, story 2.2), its R column loading while `ends_loading`; `hide_logic`
    (the file stale, a pass due): no result of another logic (`shown`)."""
    names = names or {}
    ts = trades(rec)
    if ts is None:
        return ""
    if ts == LOADING:
        return (f'<section class="iyou ipf" id="iyou">{HEAD}<div class="igrid i2">{skeleton("")}{skeleton("All trades")}'
                f'</div></section>')
    if len(ts) == 1:
        return standard(f'<section class="iyou ipf" id="iyou">{HEAD}<div class="ilist ione">'
                        f'{trade_row(ts[0], _two(rec, ts[0]))}</div>{read_line(ts)}</section>')
    on = _r_on(ts)
    tiles = []
    ym = month_of(now_ms)
    month = [t for t in ts if _in_month(t, ym)]
    if len(ts) >= FROM and month:
        n, won, net = stats(month)
        #: SAID BY WHAT IT IS (pre-order review PRD, revision 4, slice 0): the trades closed in that UTC month, never
        #: « Last month » beside the month end's « last 30 trades at 1 Dec »
        tiles.append(tile("month", month_title(ym), net, month, href=_href(month_id(ym)), foot=evidence(n, won),
                          r=r_line(month, on, with_stop=True)))
    n, won, net, r = _all(rec, ts, on, with_stop=True)
    tiles.append(tile("all", "All trades", net, ts, href=JOURNAL, foot=evidence(n, won), r=r))
    key = month_key(ym)
    cur = shown(ends, key, hide_logic) if tiles and 'data-t="month"' in tiles[0] else None
    prof = _profiles(rec)
    by_key = {t["k"]: t for t in ts}
    #: A PROFILE TURNED LOSING (VM-REQ-34): among What costs' five rows, the pill on its row; else its row across the
    #: panel, as What costs names it; either opens the journal on the flag's recorded trades (VM-REQ-24)
    shown_costs = {I.definition(p) for p in ((prof or {}).get("costs") or [])[:SHOW]}
    flagged, across = {}, ""
    for f in [] if ends_loading else flags_of(cur):
        fid = flag_id(key, f)
        if I.definition(f) in shown_costs:
            flagged[I.definition(f)] = fid
        else:
            across += row(f, names, by_key, flag=fid)
    out = (f'<section class="iyou ipf" id="iyou">{HEAD}'
           f'{panel(tiles, cur, ends, key, loading=ends_loading, flag_rows=across, hide_logic=hide_logic)}'
           f'{review_section(review, from_alerts(ts, ym), ym)}</section>')
    lists = ""
    if prof is not None:
        tried = int(prof.get("tried") or 0)
        lists = (f'<div class="itwo">{listing("What costs", prof.get("costs") or [], names, by_key, tried, flagged)}'
                 f'{listing("What pays", prof.get("pays") or [], names, by_key, tried)}</div>')
        if len(ts) < FROM:
            rows = "".join(trade_row(t, _two(rec, t)) for t in sorted(ts, key=lambda t: -t["closed_ms"]))
            lists += f'<section class="rsec ilist"><div class="rh"><h5>Trades</h5></div>{rows}</section>'
    return standard(out + f'<div class="irep">{lists}{apart(rec, ts)}{read_line(ts)}</div>')


def asset_tile(rec, coin: str) -> str:
    """« YOUR <COIN> TRADES » (HR-REQ-95), first of the asset page's Market data while the account holds a closed trade
    on that market; it opens the journal on them (HR-REQ-96)."""
    ts = trades(rec)
    if not isinstance(ts, list):
        return ""
    mine = [t for t in ts if t["coin"] == coin]
    if not mine:
        return ""
    n, won, net = stats(mine)
    return tile("mine", f"Your {ui.short(coin)} trades", net, mine, href=_href(coin_id(coin)), foot=evidence(n, won),
                r=r_line(mine, _r_on(ts)))


# -- the Trade journal, filtered ------------------------------------------------------------------------------------
def filters(rec, names=None, *, now_ms: int, asked=(), ends: "dict | None" = None,
            hide_logic: "dict | None" = None) -> dict:
    """EACH FILTER A ROW OR A TILE OPENS (`?f=<id>`): `{id: {chip, count, won, net, hrefs: the journal rows' addresses,
    and for a profile key, computed, mine}}` — the profiles listed (`p-…`), the profiles turned losing at the shown
    month end (`f-YYYY-MM-…`, `ends`' flags: their recorded trades, VM-REQ-24), the last full month (`m-YYYY-MM`), each
    market (`c-<slug>`), the trades without a stop (`nostop`), those that had gone 1 % their way (`gone`). A profile's
    and a flag's in round 9's words (« XRP (10) », « 2 wins »: the journal opened on a profile)."""
    from openinterests.app.portfolio_page import trade_href
    names = names or {}
    ts = trades(rec)
    if not isinstance(ts, list):
        return {}
    by_key = {t["k"]: t for t in ts}

    def one(chip, sel, n=None, won=None, net=None, **more):
        k, w, x = stats(sel)
        n, won, net = (k if n is None else n), (w if won is None else won), (x if net is None else net)
        return dict(chip=f"{chip} · {n:,}", count=_n(n), won=f"{won:,} won", net=usd(net, sign=True),
                    hrefs=[trade_href(t) for t in sel], **more)

    def opened(p, sel):
        mine = names.get(I.definition(p))
        n, won = int(p["n"]), int(p["won"])
        return dict(one(mine or p["name"], sel, n, won, D(str(p["dollars"])), key=I.definition(p),
                        computed=plain_name(p["name"]), mine=mine or ""),
                    chip=f"{plain_name(mine or p['name'])} ({n:,})", won=wins(f"{won:,} won"))
    out = {}
    prof = _profiles(rec) or {}
    for p in (prof.get("costs") or []) + (prof.get("pays") or []):
        out[profile_id(p)] = opened(p, [by_key[k] for k in p.get("trades") or () if k in by_key])
    ym = month_of(now_ms)
    for f in flags_of(shown(ends, month_key(ym), hide_logic)):
        out[flag_id(month_key(ym), f)] = opened(f, [by_key[k] for k in f["trades"] if k in by_key])
    month = [t for t in ts if _in_month(t, ym)]
    if month:
        out[month_id(ym)] = one(datetime(ym[0], ym[1], 1).strftime("%b %Y"), month)
    for coin in sorted({t["coin"] for t in ts}):
        out[coin_id(coin)] = one(ui.short(coin), [t for t in ts if t["coin"] == coin])
    without = [t for t in ts if t.get("stop") == I.WITHOUT_STOP]
    if without:
        out["nostop"] = one(NO_STOP, without)
    gone = [by_key[k] for k in (prof.get("one_percent") or {}).get("trades") or () if k in by_key]
    if gone:
        out["gone"] = one(GONE, gone)
    #: G1'S ONE SET (pre-order review S3.6, AD-82): the trades the ticket's « −xR on n trades » sums, its chip named as
    #: the ticket's row and counted by the set's own n — the proof's n, by construction
    g1 = (rec or {}).get("g1")
    if isinstance(g1, dict) and int(g1.get("n") or 0) > 0:
        sel = [by_key[k] for k in g1.get("keys") or () if k in by_key]
        if sel:
            got = one(g1_title(), sel, n=int(g1["n"]))
            #: THE −xR CLICKED, BESIDE THE SUMMARY'S NET (mock-ups 98, round 5: a phone's rows carry no R): the proof's
            #: own text, from the set's own R
            if g1.get("r") is not None:
                from openinterests.preorder.facts import r_text
                got["net"] += f" · {r_text(g1['r'])}R"
            out[G1] = got
    #: « FROM ALERTS » OF THE MONTH'S REVIEW (S3.6): the same list as its row on Portfolio
    alerts = from_alerts(ts, ym)
    if alerts:
        out[ALERTS] = one(FROM_ALERTS, alerts)
    #: « OPEN JOURNAL » OF THE WEEK'S QUESTION (S5, design 2.6.0, AD-109): each unit asked, this account's trades « with
    #: it » as the counts take them (`effects.in_unit`, a simple fact under its combined fact out), its chip the
    #: question's title
    if asked:
        from openinterests.coach import effects as fx, question as q
        from openinterests.preorder import catalogue as cm
        combined = cm.load().combined
        for u in asked:
            fid, horizon = q.split(u)
            out[q.journal_id(u)] = one(q.title(fid, horizon), [t for t in ts if fx.in_unit(t, u, combined)])
    return out


def asked_of(root, net: str, address: str) -> list:
    """THE UNITS THE WEEK'S QUESTION ASKED (AD-109): the person's `asked.jsonl`, that of `deploy/person.json`'s person
    when it names the account."""
    from openinterests.coach import person, question
    return question.asked_units(person.folder(root, net, address))


#: G1'S FILTER (`preorder.facts.G1_FILTER`) AND ITS TITLE, the catalogue's words for the ticket's row
G1 = "g1"


def g1_title() -> str:
    from openinterests.preorder import catalogue
    return catalogue.load().any_row("G1")["left"]["long"]


def filters_html(rec, names=None, *, now_ms: int, asked=(), ends: "dict | None" = None,
                 hide_logic: "dict | None" = None) -> str:
    """THE JOURNAL'S FILTERS AND THEIR SCRIPT, only while the record holds trades: `?f=<id>` keeps its rows (the journal
    is served without its query, `scripts/machine/dashboard_server.py`: the browser filters, as `?origin=`)."""
    got = filters(rec, names, now_ms=now_ms, asked=asked, ends=ends, hide_logic=hide_logic)
    if not got:
        return ""
    data = json.dumps(got, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    return f'<script type="application/json" id="oiyf">{data}</script>' + FILTER_JS


#: THE FILTER (HR-REQ-56, HR-REQ-97, HR-REQ-98): the rows of its trades, its chip « <name> · N », Rename for a profile
#: (HR-REQ-59: the design system's `.psheet`, posting the name), Clear, the computed name under a name of the user's
#: (HR-REQ-60) and the summary; an unknown id, the journal unfiltered
FILTER_JS = """<script>(function(){var d=document.getElementById("oiyf"),F;if(!d)return;try{F=JSON.parse(d.textContent);}catch(e){return;}
var id=new URLSearchParams(location.search).get("f"),f=id&&Object.prototype.hasOwnProperty.call(F,id)?F[id]:null;if(!f)return;
var rows=document.querySelectorAll(".jrow,.jj .jr"),on={};if(!rows.length)return;f.hrefs.forEach(function(x){on[x]=1;});
rows.forEach(function(r){r.hidden=!on[r.getAttribute("href")];});
var bk=document.querySelector(".jbook");if(bk){bk.setAttribute("data-origin","");delete bk.dataset.f;}
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e;}
var box=document.createDocumentFragment(),bar=el("div","jfilter rfilter");bar.appendChild(el("span","fchip on",f.chip));
if(f.key){var rn=el("button","rlink","Rename");rn.type="button";rn.addEventListener("click",rename);bar.appendChild(rn);}
bar.appendChild(el("span","grow"));var cl=el("a","sec","Clear");cl.href="portfolio/journal/";bar.appendChild(cl);box.appendChild(bar);
if(f.mine)box.appendChild(el("div","rcomp sec",f.computed));
var sum=el("div","jt rsum"),l=el("div","jtl");l.appendChild(el("span","",f.count));l.appendChild(el("span","sec",f.won));
l.appendChild(el("span","grow"));l.appendChild(el("b","",f.net));sum.appendChild(l);box.appendChild(sum);
var pfo=document.querySelector(".pfo");if(pfo)pfo.insertBefore(box,pfo.firstChild);
function rename(){var M=el("div","psheet");M.setAttribute("role","dialog");M.setAttribute("data-still","");
  M.innerHTML='<div class="scrim"></div><div class="pbox"><h3>Rename</h3><input class="pin" maxlength="40" aria-label="Name">'
   +'<div class="psay" aria-live="polite"></div><div class="pfoot"><button type="button" class="pno">Cancel</button>'
   +'<button type="button" class="pgo">Save</button></div></div>';
  var i=M.querySelector(".pin");i.value=f.mine||"";i.placeholder=f.computed;document.body.appendChild(M);i.focus();
  M.addEventListener("click",function(e){if(e.target.closest(".pno")||e.target.classList.contains("scrim"))return M.remove();
    var go=e.target.closest(".pgo");if(!go||go.disabled)return;go.disabled=true;
    fetch("/api/history/name",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
      body:JSON.stringify({key:f.key,name:i.value})}).then(function(r){return r.json().then(function(j){if(!r.ok)throw j;
      location.reload();});}).catch(function(j){go.disabled=false;M.querySelector(".psay").textContent=(j&&j.say)||"Not saved";});});
  i.addEventListener("keydown",function(e){if(e.key==="Enter")M.querySelector(".pgo").click();if(e.key==="Escape")M.remove();});}
})();</script>"""


#: THE ASSEMBLY (the mock-ups' `report.css`, round 12): where the design system's components sit — tokens only, every
#: rule under this block's own classes (the asset page's left pane has its own `.irow`, `.ilist`)
CSS = """
/* YOUR TRADES (epic history report, S3; the validated mock-ups, round 12) */
.ipf{margin:16px 0 8px}
.ipf .rh,.irep .rh{display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding:8px 0 4px}
.ipf .rh{padding:0 0 8px}
.ipf .rh h5,.irep .rh h5{margin:0;font-size:var(--oi-fs-lg);font-weight:600;color:var(--oi-text)}
.ipf .rinfo .oii,.irep .rinfo .oii{width:20px;height:20px;min-height:0;flex:none}
.igrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.mdc.itile{display:block;margin:0;padding:12px 14px;background:var(--oi-panel);color:inherit;text-decoration:none}
.mdc.itile .mdf b{font-size:var(--oi-fs-lg);white-space:nowrap}
.mdc.itile .mdf .ir{display:block;margin-top:2px;color:var(--oi-sub);font-size:var(--oi-fs-sm);font-variant-numeric:tabular-nums}
.mdc.itile .mdf b.oi-sk{display:inline-block;min-width:120px;min-height:24px}
.mdc.itile .mdl .oi-sk{display:inline-block;min-width:120px;min-height:14px}
.mdc.itile .mds.oi-sk{display:block}
.mdin>.mdc.itile{margin-bottom:8px}
.icv{color:var(--oi-sub)}.icv.pos{color:var(--oi-up)}.icv.neg{color:var(--oi-down)}
.irep{padding:0 0 24px}
/* THE MONTH'S REVIEW UNDER THE TWO TILES (pre-order review S3.6, mock-ups 98): the block's own list rows, What costs'
   card on a computer, no hairline under its last row */
.ipf .irv{margin-top:16px}
.ipf .irv .jrow:last-child{border-bottom:0}
.irep .rsec{margin-top:16px}
.ipf .irow,.irep .irow{display:flex;align-items:center;gap:12px}
.ipf .irow .mid,.irep .irow .mid{flex:1;min-width:0}
.ipf .irow .icv,.irep .irow .icv{flex:none}
.ipf .irow .end,.irep .irow .end{min-width:104px;text-align:right}
.ipf .irow .end .sub,.irep .irow .end .sub{color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.ipf .irow .sub,.irep .irow .sub{white-space:normal;overflow:visible}
.ipf .ilist .jrow,.irep .ilist .jrow{padding-left:0;padding-right:0;min-height:48px}
.irep .rsec .empty{padding-left:0;padding-right:0}
.itwo{display:grid;grid-template-columns:minmax(0,1fr);gap:16px}
.rmore>summary{list-style:none;cursor:pointer}.rmore>summary::-webkit-details-marker{display:none}.rmore[open]>summary{display:none}
.rall{display:flex;width:100%;margin-top:12px}
.iread{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:16px 0;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.iapart .igrid.i1{grid-template-columns:minmax(0,1fr)}
.rfilter{flex-wrap:wrap;row-gap:4px}.rfilter .fchip{margin:0}
.rlink{padding:0;border:0;background:none;color:var(--oi-text);font:inherit;font-size:var(--oi-fs-sm);cursor:pointer}
.rcomp{font-size:var(--oi-fs-sm);padding:0 12px}
.rsum{padding:0 12px}.rsum .jtl{margin-top:4px}
@media (max-width:899px){
 .ipf{padding:0 16px}
 .irep{padding:0 16px 24px}
 .irep .rsec .rh{padding-top:12px}
 .igrid{grid-template-columns:minmax(0,1fr);gap:8px}
 .iyou .igrid{grid-template-columns:repeat(2,minmax(0,1fr))}
 .iyou .mdc.itile{padding:10px 12px}
 .iyou .mdr{flex-direction:column;align-items:flex-start}
 .iyou .mdn{white-space:normal}
 .iyou .mdb{flex-wrap:wrap;row-gap:4px}
 .iyou .mds{width:100%}
 .ipf .irow .icv,.irep .irow .icv{display:none}
}
@media (min-width:900px){
 .irep{display:flex;flex-direction:column;gap:16px;padding-top:16px}
 .irep .rsec{margin:0;padding:16px;border-radius:16px;border:1px solid var(--oi-line);background:var(--oi-panel)}
 .irep .rh{padding:0 0 8px}
 .ipf .irv{padding:16px;border-radius:16px;border:1px solid var(--oi-line);background:var(--oi-panel)}
 .iapart .igrid .mdc.itile{background:var(--oi-bg)}
 .iread{padding:0 4px}
 .ipf .mds{flex:0 1 90px;min-width:48px}
 .rall{display:inline-flex;width:auto;min-height:36px;font-size:var(--oi-fs-sm)}
 .rcomp,.rsum{padding-left:0;padding-right:0}
}
/* THE MONTHLY REPORT (epic value measure, story 2.2; the validated mock-ups `vm.css`, rounds 8 and 9, drawn on the
   served page in framing 100-monthly-report): « Your trades » one panel, the tiles' content unchanged in its columns,
   their frame shared; the month end's R between them, its histogram under the figure (departure 1); on a phone the R
   column across the panel under the two tiles (departure 2); a flag across the panel; no « · » (`.vgap`, 12 px) */
.vmrow{display:grid;gap:0;padding:12px 0;border:1px solid var(--oi-line);border-radius:12px;background:var(--oi-panel)}
.iyou .vmrow>a.mdc.itile,.vmrow>.vmp{display:flex;flex-direction:column;margin:0;padding:0 14px;border:0;border-radius:0;
  background:transparent;color:inherit;text-decoration:none}
.vmrow>.mdc.itile .mdl,.vmrow>.vmp .mdl{margin-top:auto}
.iyou .vmrow>*+a.mdc.itile,.vmrow>*+.vmp{border-left:1px solid var(--oi-line)}
.vmr1{grid-template-columns:minmax(0,1fr)}
.vmr2{grid-template-columns:repeat(2,minmax(0,1fr))}
.vmr3{grid-template-columns:repeat(3,minmax(0,1fr))}
.vmrp .mdf em{margin-left:6px}
.vmrp .mdn.rinfo{display:inline-flex;align-items:center;gap:4px}
.vmrp .mdb{flex-direction:column;align-items:flex-start}
.vmrp .mdf b.oi-sk{display:inline-block;min-width:120px;min-height:24px}
.vmrp .mdl .oi-sk{display:inline-block;min-width:60px;min-height:14px}
.vbars{position:relative;display:inline-block;flex:none;height:48px;margin:8px 0 6px}
.vbars .vb{position:absolute;display:block;width:14px;margin:0;padding:0;border:0;border-radius:2px;background:var(--oi-sub);cursor:pointer}
.vbars .vb.pos{background:var(--oi-up)}.vbars .vb.neg{background:var(--oi-down)}
.vbars .vz{position:absolute;left:0;right:0;height:1px;background:var(--oi-sub)}
.vbars .vl{position:absolute;bottom:0;width:26px;text-align:center;font-size:var(--oi-fs-xs);line-height:14px;color:var(--oi-dim);font-style:normal}
.vgap{display:inline-block;width:12px;white-space:pre}
.vmflag{grid-column:1/-1;margin:12px 0 -12px;padding:0 14px;border-top:1px solid var(--oi-line)}
.vmflag .jrow{border-bottom:0}
.vmflag .name{display:flex;align-items:center;gap:8px}
.vmflag .row.jrow .name .pill.vmturn{display:inline-block;margin-left:0}
.irep .row.jrow .name .pill.vmturn{display:inline-block;margin-left:8px;vertical-align:1px}
@media (max-width:899px){
 .vmr3{grid-template-columns:repeat(2,minmax(0,1fr))}
 .iyou .vmrow>a.mdc.itile,.vmrow>.vmp{padding:0 12px}
 .vmrow .mdb{flex-direction:column;align-items:flex-start}
 .vmr3>.vmp{grid-column:1/-1;order:3;border-left:0!important;border-top:1px solid var(--oi-line);margin-top:12px;padding-top:12px}
 .vmflag{padding:0 12px;order:4}
}
"""
