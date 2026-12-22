"""YOUR TRADES (epic history report, S3): the account's history record (`account.insights`, `history-insights.json`)
drawn where the user already looks — the validated mock-ups of round 12 (`ux-epic-history-report/scripts/insight.py`,
reviews commit 8383bacc; Vincent, 2026-12-16: « ok je valide les cinq recommandations »), ported, never imported:

- PORTFOLIO'S BLOCK (`block`), after Positions — after Balances on a phone (HR-REQ-109) —: the account's tiles (« Last
  month » from 10 trades, « All trades »), What costs, What pays, the trades under 10, Stops and exits, the period line
  (HR-REQ-63); its loading (HR-REQ-90); one trade, its row and « 1 trade  <date> » (HR-REQ-92); drawn as framing 107.
- THE ASSET PAGE'S TILE (`asset_tile`), « Your <coin> trades », first of Market data (HR-REQ-95).
- THE TRADE JOURNAL'S KINDS (`filters`, `filters_html`; framing 107): a row or a tile opens the journal on its trades
  (`?f=<id>`), each kind with its rule and, for a profile, its Rename (HR-REQ-56, HR-REQ-59).

Every figure is the record's — its trades, each with its net, its stop status and its R, its profiles, its 1 % read —,
summed at most, never recomputed from fills; the record « not read » or without a trade, nothing (HR-REQ-78,
HR-REQ-80). Fixed labels, the profiles' short names, figures and the user's names only (INV-2, HR-REQ-58); every dollar
result with its sample (INV-5). « Show all » is the page's (`portfolio_page.PF_JS`)."""
from __future__ import annotations

import hashlib
import json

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
NA = '<i class="na">N/A</i>'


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


def _spans(parts) -> str:
    """A LINE'S PARTS, a span each, a space between them for who reads or copies it; 12 px apart by the sheet."""
    return " ".join(f"<span>{h(x)}</span>" for x in parts if x)


def _fig(x, cls: str = "net", fn=None) -> str:
    """A FIGURE TONED BY WHAT IT SHOWS: $0.00 is neither a gain nor a loss."""
    x = D(str(x))
    return f'<span class="{f"{cls} {tone(x.quantize(D("0.01")))}".strip()}">{h(fn(x) if fn else usd(x, sign=True))}</span>'


def _wins(n: int) -> str:
    return f'{n:,} {"win" if n == 1 else "wins"}'


def account_tile(ident: str, name: str, net, ts, *, href: str, n: int, won: int, r: str = "") -> str:
    """A FIGURE OF « YOUR TRADES » (framing 107), a link: its name, its net, its R and the trades it covers, its sample;
    its curve from 1280 px."""
    rr = ""
    if r:
        text, count = r.split(" · ")
        rr = f' <span class="rl"><i class="{"neg" if text.startswith("−") else "pos" if text.startswith("+") else ""}">{h(text)}</i> <i>{h(count)}</i></span>'
    return (f'<a class="ytc" href="{h(href)}" data-t="{ident}"><span class="nm">{h(name)}</span>'
            f'<span class="fg"><b class="{tone(D(str(net)).quantize(D("0.01")))}">{h(usd(net, sign=True))}</b>{rr}</span>'
            f'<span class="ft">{_spans([_n(n), _wins(won)])}</span>{curve(ts, tone(net))}</a>')


def trade_row(t, two=(), at=None) -> str:
    """A TRADE'S ROW (HR-REQ-91, HR-REQ-114): its market and side, its first two short names, its close and its net; it
    opens the Trade journal (HR-REQ-115). A PHONE'S SECOND LINE (framing 107): its close, its entry and its exit (`at`,
    the closed trade as Trade history has it; not read, « N/A »), its R, or that it had no stop."""
    from openinterests.app.portfolio_page import _px
    dex = f'<span class="dex">{h(t["coin"].split(":")[0])}</span>' if ":" in t["coin"] else ""
    side = f'<i class="{"neg" if t["side"] == "Short" else "pos"}">{h(t["side"])}</i>'
    names = plain_name(SEP.join(two)) if two else ""
    rr = (f'<i class="{tone(t["r"])}">{h(_r_text(t["r"]))}</i>' if t["r"] is not None
          else NO_STOP if t.get("stop") == I.WITHOUT_STOP else NA)
    return (f'<a class="yr tr" href="{JOURNAL}"><span class="nm">{ui.logo(t["coin"])}<b>{h(ui.short(t["coin"]))}</b>{dex} {side}</span> '
            f'<span class="l2">{_spans([names])}</span> <span class="dy">{h(_date(t["closed_ms"], False))}</span>'
            f'<span class="ee">{_px(at["entry"]) + " → " + _px(at["exit"]) if at else NA}</span> {_fig(t["net"])}<span class="tr2">{rr}</span></a>')


def _two(rec, t) -> list:
    return list((((_profiles(rec) or {}).get("per_trade") or {}).get(t["k"]) or {}).get("two") or [])


def _by_dollars(ps) -> list:
    """A LIST'S ORDER, ITS DOLLARS' (framing 107): the largest first, whatever its number of trades."""
    return sorted(ps or [], key=lambda p: -abs(D(str(p["dollars"]))))


def row(p: dict, names: dict, by_key: dict, flag: "str | None" = None, across: bool = False, more: bool = False) -> str:
    """A KIND OF TRADE (framing 107): its name — the user's, then the computed one (HR-REQ-60) —, its trades, its wins, its
    curve from 1440 px, its R and the trades with a stop it covers while stops are known, its net; two lines on a phone.
    `flag`: turned losing at the month end (value measure, VM-REQ-34), said in the place of its mark, the row opening the
    journal on the flag's own trades (VM-REQ-24); `across`, the row under the panel; `more`, behind « Show all »."""
    mine, short = names.get(I.definition(p)), plain_name(p["name"])
    n, won, dollars = int(p["n"]), int(p["won"]), D(str(p["dollars"]))
    ts = [by_key[k] for k in p.get("trades") or () if k in by_key]
    mark = TURNED if flag else f'<i>{h(p["mark"])}</i>' if p.get("mark") else ""
    r = p.get("r") is not None and p.get("r_trades")
    word = lambda x, w: f'<span class="{w[0]}">{x:,}<em> {w if x != 1 else w[:-1]}</em></span>'        # noqa: E731
    return (f'<a class="yr{" fl" if across else ""}{" x" if more else ""}" href="{h(_href(flag or profile_id(p)))}">'
            f'<span class="nm"><b class="rn">{h(mine or short)}</b>{f" <i>{h(short)}</i>" if mine else ""} <span class="mk">{mark}</span></span> '
            f'<span class="l2">{f"<span class=own>{h(short)}</span> " if mine else ""}{word(n, "trades")} {word(won, "wins")} <span class="mk">{mark}</span></span> '
            f'<span class="cv">{curve(ts, tone(dollars))}</span>'
            f'<span class="r2">{_fig(p["r"], "r", _r_text) if r else "<span class=\"r\"></span>"} '
            f'<span class="s">{f"{int(p["r_trades"]):,}<em> with stop</em>" if r else ""}</span></span> {_fig(dollars)}</a>')


def listing(kind: str, title: str, ps: list, names: dict, by_key: dict, tip: str, flagged: "dict | None" = None) -> str:
    """WHAT COSTS, WHAT PAYS (HR-REQ-48, HR-REQ-49): five rows by dollars, the rest behind « Show all N » (HR-REQ-55),
    « None » when empty (HR-REQ-116). `flagged`: `{definition: the flag's filter id}`, a flagged profile among the five
    rows said in the place of its mark (VM-REQ-34)."""
    flagged = flagged or {}
    rows = "".join(row(p, names, by_key, flag=flagged.get(I.definition(p)) if i < SHOW else None, more=i >= SHOW)
                   for i, p in enumerate(_by_dollars(ps)))
    more = (f'<button type="button" class="pfmore" data-all="{kind}" data-n="{len(ps)}" aria-expanded="false">Show all {len(ps):,}</button>'
            if len(ps) > SHOW else "")
    heads = " ".join(f'<span class="{c}">{t}</span>' for t, c in (
        ("Trades", "t"), ("Wins", "w"), ("", "cv"), ("R", "r"), ("With stop", "s"), ("Net", "net")))
    return (f'<section class="yl" data-l="{kind}"><div class="yh"><h2>{h(title)}{tip}</h2> {heads}</div>'
            f'{rows or """<div class="pfnone">None</div>"""}{more}</section>')


def _small(title: str, about: str, rows, cls: str) -> str:
    """A SHORT TABLE (framing 107): each row its name, its parts and its net; a link only when trades are behind it."""
    out = ""
    for name, parts, net, href, tip in rows:
        tag, attr = ("a", f' href="{h(href)}"') if href else ("div", "")
        out += (f'<{tag} class="yr sm"{attr}><span class="nm"><b>{h(name)}</b>{tip}</span> <span class="l2">{_spans(parts)}</span> '
                f'{_fig(net)}</{tag}>')
    return f'<section class="yl {cls}"><div class="yh sm"><h2>{h(title)}</h2> {about} <span class="net">Net</span></div>{out}</section>'


def apart(rec, ts) -> str:
    """STOPS AND EXITS (HR-REQ-64, HR-REQ-66): the trades without a stop, the losing trades that had gone 1 % their way;
    from 10 trades a row of fewer than 10 left out (HR-REQ-93); the title after what it holds, none when empty
    (HR-REQ-94)."""
    without = [t for t in ts if t.get("stop") == I.WITHOUT_STOP]
    one = (_profiles(rec) or {}).get("one_percent") or {}
    gone = list(one.get("trades") or [])
    out = []
    if without and not (len(ts) >= FROM and len(without) < FROM):
        out.append((NO_STOP, [_n(len(without))], stats(without)[2], _href("nostop"), ""))
    if gone and not (len(ts) >= FROM and len(gone) < FROM):
        tip = ui.info(f"{GONE}\n{GONE_RULE}\n{int(one.get('covered') or 0):,} losing trades read.")
        out.append((GONE, [f"{len(gone):,} losing trade{'' if len(gone) == 1 else 's'}"], D(str(one.get("dollars") or 0)), _href("gone"), tip))
    if not out:
        return ""
    title = "Stops and exits" if len(out) == 2 else "Stops" if out[0][0] == NO_STOP else "Exits"
    return _small(title, "", out, "yap")


def read_line(ts) -> str:
    """THE PERIOD LINE (HR-REQ-70): the first and last closes and the markets; one trade, « 1 trade  <date> »
    (HR-REQ-92). The date from which a cut history is complete stays in the record (HR-REQ-71)."""
    if len(ts) == 1:
        return f'<div class="yspan">{_spans(["1 trade", _date(ts[0]["closed_ms"])])}</div>'
    markets = len({t["coin"] for t in ts})
    return (f'<div class="yspan">{_spans([f"{_date(ts[0]["closed_ms"])} to {_date(ts[-1]["closed_ms"])}", f"{markets:,} market{"" if markets == 1 else "s"}"])}</div>')


HEAD = '<h2 class="yt">Your trades</h2>'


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


def review_section(m: "dict | None", alerts: list, ym) -> str:
    """« REVIEW », NOVEMBER'S, UNDER THE TWO FIGURES: « Avoided » (« Missed » when the month's net is below zero) with what
    was dropped and changed, the net of the replays and the changes as if sent — no trade list behind it —; « From
    alerts » with its trades and wins, opening the Trade journal on them; behind the title's ⓘ the window and what each
    counts. Neither: no block."""
    rows = []
    #: ONLY WHAT HAS A FIGURE (review of ea5ed3a4): « changed then added » has none in the net (`measure.sums`), so it
    #: is neither counted in « changed » nor makes a row of $0.00 on its own
    if m and (int(m.get("dropped") or 0) or int(m.get("changed") or 0)):
        net = D(str(m.get("net_usd") or 0))
        rows.append(("Avoided" if net >= 0 else "Missed", [f"{int(m[k]):,} {k}" for k in ("dropped", "changed") if int(m.get(k) or 0)],
                     net, None, ""))
    if alerts:
        n, won, net = stats(alerts)
        rows.append((FROM_ALERTS, [_n(n), _wins(won)], net, _href(ALERTS), ""))
    if not rows:
        return ""
    name = month_title(ym)
    tip = ui.info(f"Review\nClosed in {name}.\nDropped or changed after a flag, as if sent.\nTrades opened from an alert.\n"
                  "Not in your balance.")
    return _small("Review", f'<span class="mo">{h(name)}</span>{tip}', rows, "yrv")


# -- the monthly report (epic value measure, story 2.2; framing 96-value-measure, drawn on the served page in framing
# 100-monthly-report, Vincent 2026-12-21: « Ok pour les mquattes du rapportmensuel ») -----------------------------------
#: THE PILL OF A PROFILE TURNED LOSING (VM-REQ-34), in the place of its mark
TURNED = '<i class="neg vmturn">Turned losing</i>'
#: THE R COLUMN'S ⓘ (VM-REQ-26, VM-REQ-40): fixed words, no sentence (framing 100, departure 3)
R_TIP = "Sum of R, last 30 trades with a stop, at each month end, ±1 standard error."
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
    """THE MONTH END'S LAST DAY, « 31 Dec »."""
    d = datetime.fromtimestamp(end_ms / 1000 - 86400, timezone.utc)
    return f"{d.day} {d.strftime('%b')}"


def bars(ends: list) -> str:
    """THE MONTH ENDS' R AS A HISTOGRAM (VM-REQ-33): one solid bar per month end on one scale, a zero line, green above,
    red below, the month in three letters under it; its day and R said on a tap or a click of its column (the ⓘ's tip),
    and in its name; none under two month ends."""
    if len(ends) < 2:
        return ""
    vals = [float(m["r"]) for m in ends]
    top, bot = max(max(vals), 0.0), min(min(vals), 0.0)
    px = AREA / ((top - bot) or 1.0)
    zero = top * px
    out = []
    for i, (m, x) in enumerate(zip(ends, vals)):
        hgt = max(abs(x) * px, 1.5)
        on, r = day(m["end_ms"]), _r_text(m["r"])
        out.append(f'<button type="button" class="vb oii {tone(m["r"])}" data-tip="{h(on)}\n{h(r)}" aria-label="{h(on)} {h(r)}" '
                   f'style="left:{i * PITCH}px"><i style="top:{zero - hgt if x > 0 else zero:.1f}px;height:{hgt:.1f}px"></i>'
                   f'<span>{datetime.strptime(m["month"], "%Y-%m").strftime("%b")}</span></button>')
    return f'<div class="vbars" style="width:{len(vals) * PITCH}px"><i class="vz" style="top:{zero:.1f}px"></i>{"".join(out)}</div>'


def r_part(cur: dict, end_ms: int, ends: list) -> str:
    """THE MONTH END'S R (VM-REQ-29, VM-REQ-30, VM-REQ-33): « Last N with stop ⓘ », the recorded R and its « ± », the
    month end's day, then each month end's bar."""
    name = f'Last {int(cur["r"]["trades"]):,} with stop'
    r = D(str(cur["r"]["r"]))
    se = f' <i>±{h(str(cur["se"]))}R</i>' if cur.get("se") else ""
    tip = ui.info(f"{name}\n{R_TIP}")
    return (f'<div class="ytc rc"><span class="nm">{name}{tip}</span><span class="fg">'
            f'<b class="{tone(r)}">{h(_r_text(r))}</b>{se}</span><span class="ft"><span>{h(day(end_ms))}</span></span>{bars(ends[-LAST:])}</div>')


def _loading(cls: str = "") -> str:
    """A FIGURE LOADING AT ITS FINAL HEIGHT (HR-REQ-90)."""
    sk = lambda w: f'<b class="oi-sk" style="min-width:{w}px"></b>'        # noqa: E731
    return (f'<div class="ytc{cls}" aria-busy="true"><span class="nm">{sk(56)}</span><span class="fg">{sk(96)}</span>'
            f'<span class="ft">{sk(120)}</span></div>')


R_LOADING = _loading(" rc")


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
def plain_name(text: str) -> str:
    """A SHORT NAME WITHOUT « · » (round 9): « Shorts · ZEC » is « Shorts, ZEC », « Under 1h · With 4h trend » « Under
    1h, with 4h trend »."""
    parts = text.split(SEP)
    return ", ".join([parts[0]] + [p[0].lower() + p[1:] if len(p) > 1 and p[1].islower() else p for p in parts[1:]])


def panel(tiles: list, cur: "dict | None", ends, month: str, *, loading: bool, across: str,
          hide_logic: "dict | None" = None) -> str:
    """« YOUR TRADES », FIGURES SIDE BY SIDE (VM-REQ-27 to VM-REQ-32; framing 107: no card): the month, the month end's R
    while the record shows R (VM-REQ-31), all trades; the R only with the month's (VM-REQ-28), loading while this view's
    pass records the month ends (AD-27); the flags across, under them."""
    col = ""
    if len(tiles) > 1 and loading:
        col = R_LOADING
    elif len(tiles) > 1 and cur and cur.get("shows_r") and (cur.get("r") or {}).get("r") is not None:
        col = r_part(cur, int(ends["months"][month]["end_ms"]), trend(ends, month, hide_logic))
    return f'<div class="ytp{" y3" if col else ""}">{tiles[0]}{col}{"".join(tiles[1:])}</div>{across}'


def block(rec, names=None, *, now_ms: int, review: "dict | None" = None, ends: "dict | None" = None,
          ends_loading: bool = False, hide_logic: "dict | None" = None, closed=None) -> str:
    """PORTFOLIO'S « YOUR TRADES » (HR-REQ-63, HR-REQ-109): none, loading, one trade, 2 to 9, 10 and more; under its
    tiles the month's review (`review`, `review_of`'s; pre-order review S3.6). Its tiles one panel with the month end's
    R from `ends` (`account.month_ends`' record, story 2.2), its R column loading while `ends_loading`; `hide_logic`
    (the file stale, a pass due): no result of another logic (`shown`)."""
    names = names or {}
    ts = trades(rec)
    if ts is None:
        return ""
    if ts == LOADING:
        return f'<section class="yours" id="iyou">{HEAD}<div class="ytp">{_loading()}{_loading()}</div></section>'
    prices = {(x["coin"], int(x["closed_ms"])): x for x in closed or ()}
    one = lambda t: trade_row(t, _two(rec, t), prices.get((t["coin"], int(t["closed_ms"]))))        # noqa: E731
    trades_list = lambda: ('<section class="yl"><div class="yh tr"><h2>Trades</h2> <span class="dy">Closed</span> <span class="net">Net</span></div>'        # noqa: E731
                           + "".join(one(t) for t in sorted(ts, key=lambda t: -t["closed_ms"])) + "</section>")
    if len(ts) == 1:
        return f'<section class="yours" id="iyou">{HEAD}{one(ts[0])}{read_line(ts)}</section>'
    on = _r_on(ts)
    tiles = []
    ym = month_of(now_ms)
    month = [t for t in ts if _in_month(t, ym)]
    if len(ts) >= FROM and month:
        n, won, net = stats(month)
        #: SAID BY WHAT IT IS (pre-order review PRD, revision 4, slice 0): the trades closed in that UTC month, never
        #: « Last month » beside the month end's « last 30 trades at 1 Dec »
        tiles.append(account_tile("month", month_title(ym), net, month, href=_href(month_id(ym)), n=n, won=won,
                                  r=r_line(month, on, with_stop=True)))
    n, won, net, r = _all(rec, ts, on, with_stop=True)
    tiles.append(account_tile("all", "All trades", net, ts, href=JOURNAL, n=n, won=won, r=r))
    key = month_key(ym)
    cur = shown(ends, key, hide_logic) if len(tiles) > 1 else None
    prof = _profiles(rec)
    by_key = {t["k"]: t for t in ts}
    #: A PROFILE TURNED LOSING (VM-REQ-34): among What costs' five rows, said on its row; else its row across, under the
    #: figures; either opens the journal on the flag's recorded trades (VM-REQ-24)
    shown_costs = {I.definition(p) for p in _by_dollars((prof or {}).get("costs"))[:SHOW]}
    flagged, across = {}, ""
    for f in [] if ends_loading else flags_of(cur):
        fid = flag_id(key, f)
        if I.definition(f) in shown_costs:
            flagged[I.definition(f)] = fid
        else:
            across += row(f, names, by_key, flag=fid, across=True)
    under = review_section(review, from_alerts(ts, ym), ym) + (apart(rec, ts) if len(ts) >= FROM else "")
    out = (f'<section class="yours" id="iyou">{HEAD}'
           f'{panel(tiles, cur, ends, key, loading=ends_loading, across=across, hide_logic=hide_logic)}</section>'
           + (f'<div class="ytwo sub">{under}</div>' if under else ""))
    if prof is not None:
        tried, costs, pays = int(prof.get("tried") or 0), prof.get("costs") or [], prof.get("pays") or []
        tip = ui.info(f"Profiles\n{len(costs):,} and {len(pays):,} listed, {tried:,} tried, by dollars.") if tried else ""
        #: UNDER TEN TRADES AND NO KIND YET: the trades alone (framing 107)
        out += "" if len(ts) < FROM and not costs and not pays else (
                f'<div class="ytwo">{listing("costs", "What costs", costs, names, by_key, tip, flagged)}'
                f'{listing("pays", "What pays", pays, names, by_key, tip)}</div>')
    if len(ts) < FROM:
        #: THE TRADES WITH THEIR SHORT NAMES, once the pass has written them (HR-REQ-117); « No stop » needs none of it
        few = (trades_list() if prof is not None else "") + apart(rec, ts)
        out += f'<div class="ytwo">{few}</div>' if few else ""
    return out + read_line(ts)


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
#: A KIND'S RULE, THE ⓘ BESIDE ITS PILL (framing 107): one short sentence a short name, as `account.context` reads it
_RULES = {
    "Longs": "Long trades.", "Shorts": "Short trades.",
    "Under 1h": "First fill to close: under 60 minutes.", "1–24h": "First fill to close: 1 hour to under 24 hours.",
    "1–3 days": "First fill to close: 1 day to under 3 days.", "Over 3 days": "First fill to close: 3 days or more.",
    "Opened 00–08 UTC": "First fill from 00:00 to 07:59 UTC.", "Opened 08–13 UTC": "First fill from 08:00 to 12:59 UTC.",
    "Opened 13–21 UTC": "First fill from 13:00 to 20:59 UTC.", "Opened 21–24 UTC": "First fill from 21:00 to 23:59 UTC.",
    "Weekend": "First fill on a Saturday or a Sunday, UTC.", "Weekday": "First fill from Monday to Friday, UTC.",
    "Large size": "Largest value held: over 1.5 × the median of your earlier trades.",
    "Small size": "Largest value held: under 0.5 × the median of your earlier trades.",
    "Usual size": "Largest value held: 0.5 to 1.5 × the median of your earlier trades.",
    "Added to losers": "A fill added on the losing side of the average entry.",
    "No adds to losers": "No fill added on the losing side of the average entry.",
    "Near prior high": "First fill within 1% of the prior day's or week's high.",
    "Near prior low": "First fill within 1% of the prior day's or week's low.",
    "Away from levels": "First fill over 1% from the prior day's and week's highs and lows.",
    "Paying funding": "Entry hour's funding: over 0.00125% an hour for a long, under zero for a short.",
    "No funding paid": "Entry hour's funding: 0.00125% an hour or less for a long, zero or more for a short."}
#: THE SEVEN NAMES OF A MARKET STATE (`profiles.trend_names`, their order), each in the states it holds
_STATES = ("Uptrend for a long, Downtrend for a short, not stretched.",
           "a stretched Uptrend for a long, a stretched Downtrend for a short.",
           "Downtrend for a long, Uptrend for a short.", "Breakout for a long, Breakdown for a short.",
           "Breakdown for a long, Breakout for a short.", "No trend, Compression or Choppy.",
           "Pullback, Rebound, a pause, a Lower high or a Higher low.")
for _scale, _word in (("1D", "Daily"), ("4h", "4h")):
    from openinterests.account.profiles import trend_names as _trend_names
    _RULES.update({n: f"{_word} market state at the first fill: {s}" for n, s in zip(_trend_names(_scale), _STATES)})
NO_STOP_RULE = "No stop over 0.09% from the entry on the loss side, in the app's journal or in Hyperliquid's order history."
GONE_RULE = "Price 1% past the entry their way on an hourly candle, then closed at a loss."
G1_RULE = "Target closer than one usual day's move: the 14-day ATR at the first fill."
ASKED_RULE = "Said by the review of the order at entry."


def rules(name: str) -> list:
    """The rule of a kind of trade, a sentence for each of its short names; any other name is a market's."""
    return [_RULES.get(part, f"Trades on {part}.") for part in name.split(SEP)]


def filters(rec, names=None, *, now_ms: int, asked=(), ends: "dict | None" = None,
            hide_logic: "dict | None" = None) -> dict:
    """EACH KIND OF TRADE THE JOURNAL FILTERS BY (`?f=<id>`), in the order of its menu `More`: `{id: {group, name, rule,
    hrefs: its trades' addresses on the journal's rows, and for a kind the user can name key, computed}}` — the trades
    without a stop (`nostop`), those that had gone 1 % their way (`gone`), G1's set (`g1`), the month's from alerts
    (`alert`), the week's questions asked (`q-…`), the profiles listed (`p-…`), the worst cost then the best first, and,
    in no group, those turned losing at the shown month end (`f-YYYY-MM-…`, their recorded trades, VM-REQ-24). The
    months and the markets are the rows' own: the page reads them there (`portfolio_page.JOURNAL_JS`), and sums the
    trades it shows — no figure here."""
    from openinterests.app.portfolio_page import trade_href
    names = names or {}
    ts = trades(rec)
    if not isinstance(ts, list):
        return {}
    by_key = {t["k"]: t for t in ts}

    def one(group, name, sel, rule, **more):
        return dict(group=group, name=name, rule=rule, hrefs=[trade_href(t) for t in sel], **more)

    def kind(group, p):
        computed = plain_name(p["name"])
        return one(group, names.get(I.definition(p)) or computed, [by_key[k] for k in p.get("trades") or () if k in by_key],
                   rules(p["name"]), key=I.definition(p), computed=computed)
    out = {}
    prof = _profiles(rec) or {}
    without = [t for t in ts if t.get("stop") == I.WITHOUT_STOP]
    if without:
        out["nostop"] = one("Stops and exits", NO_STOP, without, [NO_STOP_RULE])
    gone = [by_key[k] for k in (prof.get("one_percent") or {}).get("trades") or () if k in by_key]
    if gone:
        out["gone"] = one("Stops and exits", GONE, gone, [GONE_RULE])
    #: G1'S ONE SET (pre-order review S3.6, AD-82): the trades the ticket's « −xR on n trades » sums, named as its row
    g1 = (rec or {}).get("g1")
    if isinstance(g1, dict) and int(g1.get("n") or 0) > 0:
        sel = [by_key[k] for k in g1.get("keys") or () if k in by_key]
        if sel:
            out[G1] = one("Review", g1_title(), sel, [G1_RULE])
    #: « FROM ALERTS » OF THE MONTH'S REVIEW (S3.6): the same list as its row on Portfolio, its month said by the rule
    ym = month_of(now_ms)
    alerts = from_alerts(ts, ym)
    if alerts:
        out[ALERTS] = one("Review", FROM_ALERTS, alerts, [f"Opened from an alert, closed in {month_title(ym)}, UTC."])
    #: « OPEN JOURNAL » OF THE WEEK'S QUESTION (S5, design 2.6.0, AD-109): each unit asked, this account's trades « with
    #: it » as the counts take them (`effects.in_unit`, a simple fact under its combined fact out)
    if asked:
        from openinterests.coach import effects as fx, question as q
        from openinterests.preorder import catalogue as cm
        combined = cm.load().combined
        for u in asked:
            out[q.journal_id(u)] = one("Review", q.title(*q.split(u)), [t for t in ts if fx.in_unit(t, u, combined)],
                                       [ASKED_RULE])
    for group, rows, way in (("What costs", prof.get("costs"), 1), ("What pays", prof.get("pays"), -1)):
        for p in sorted(rows or [], key=lambda p: way * D(str(p["dollars"]))):
            out[profile_id(p)] = kind(group, p)
    for f in flags_of(shown(ends, month_key(ym), hide_logic)):
        out[flag_id(month_key(ym), f)] = kind("", f)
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
    """THE JOURNAL'S KINDS AS ITS SCRIPT READS THEM, only while the record holds trades (the journal is served without its
    query, `scripts/machine/dashboard_server.py`: the browser filters): each trade's address once (`t`), a kind's trades by
    their rank in it (`i`)."""
    #: THE RECORD READ, ITS KINDS SENT EVEN WHEN THERE IS NONE: without them the page awaits the kind its address asks
    if not isinstance(trades(rec), list):
        return ""
    got = filters(rec, names, now_ms=now_ms, asked=asked, ends=ends, hide_logic=hide_logic)
    rank: dict = {}
    doc = {ident: {"g": f["group"], "n": f["name"], "why": f["rule"], "i": [rank.setdefault(x, len(rank)) for x in f["hrefs"]],
                   **({"key": f["key"], "c": f["computed"]} if "key" in f else {})} for ident, f in got.items()}
    data = json.dumps({"t": list(rank), "f": doc}, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    return f'<script type="application/json" id="oiyf">{data}</script>'


#: THE ASSEMBLY (the mock-ups' `report.css`, round 12): where the design system's components sit — tokens only, every
#: rule under this block's own classes (the asset page's left pane has its own `.irow`, `.ilist`)
CSS = """
/* YOUR TRADES' FIGURE ON AN ASSET'S PAGE (epic history report, S3): Market data's tile as a link */
.mdc.itile{display:block;margin:0;padding:12px 14px;background:var(--oi-panel);color:inherit;text-decoration:none}
.mdc.itile .mdf b{font-size:var(--oi-fs-lg);white-space:nowrap}
.mdc.itile .mdf .ir{display:block;margin-top:2px;color:var(--oi-sub);font-size:var(--oi-fs-sm);font-variant-numeric:tabular-nums}
.mdin>.mdc.itile{margin-bottom:8px}
.icv{color:var(--oi-sub)}.icv.pos{color:var(--oi-up)}.icv.neg{color:var(--oi-down)}
"""

#: PORTFOLIO'S BLOCK (framing 107, portfolio.css): figures side by side, one-line tables; a phone two lines a row
BLOCK_CSS = """
.yours{margin-top:40px}.yours h2,.yl h2{margin:0;font-size:var(--oi-fs-phsm);font-weight:600}.yt{height:44px;padding:0 16px;border-bottom:1px solid var(--oi-line);line-height:44px}
.ytp{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}.ytc{position:relative;display:block;min-height:92px;padding:14px 16px 12px;border-bottom:1px solid var(--oi-line);color:inherit;text-decoration:none;font-size:var(--oi-fs-sm)}
.ytc>span{display:flex;gap:12px;white-space:nowrap}.ytc .nm{align-items:center;gap:2px;height:14px;color:var(--oi-sub);line-height:14px}.ytc .fg{align-items:baseline;flex-wrap:wrap;gap:4px 12px;margin-top:4px;font-size:var(--oi-fs-phsm)}
.ytc .fg b{font-size:var(--oi-fs-lg);font-weight:600;line-height:22px}.ytc .rl{display:flex;gap:12px;width:100%;font-size:var(--oi-fs-sm);line-height:15px}.ytc .rl i+i,.ytc .fg>i{color:var(--oi-sub)}
.ytc .ft{margin-top:4px;color:var(--oi-sub);line-height:15px}.ytc>.icv,.yr .cv,.yh .cv{display:none}.ytc .oi-sk{height:11px;min-height:0}.ytc.rc{grid-column:1/-1;order:3}
.vbars{position:relative;height:46px;margin-top:10px}.vbars .vz{position:absolute;left:0;right:0;height:1px;background:var(--oi-line)}.pfp .vbars .vb{position:absolute;top:0;width:26px;height:46px;min-height:0;margin:0;padding:0;border:0;border-radius:0;background:none;cursor:pointer}
.vb.pos{color:var(--oi-up)}.vb.neg{color:var(--oi-down)}.vb i{position:absolute;left:6px;width:14px;border-radius:1px;background:currentColor}
.vb span{position:absolute;left:0;right:0;top:34px;color:var(--oi-sub);font-size:10px;line-height:12px;text-align:center}.vb:hover span{color:var(--oi-text)}
.yl{margin-top:40px}.yh{display:flex;align-items:center;height:44px;padding:0 16px;border-bottom:1px solid var(--oi-line);color:var(--oi-sub);font-size:var(--oi-fs-sm)}.yh h2{display:flex;flex:1;align-items:center;justify-content:space-between;color:var(--oi-text)}
.yh>span:not(.mo){display:none}.yh .oii{margin-left:4px}
.yr{display:grid;grid-template-columns:minmax(0,1fr) auto;align-content:center;gap:3px 12px;height:60px;padding:0 16px;border-bottom:1px solid var(--oi-line);color:var(--oi-text);text-decoration:none;white-space:nowrap}
.yr.x{display:none}.yl.all .yr.x{display:grid}.yr .nm{display:flex;align-items:center;gap:6px;min-width:0;overflow:hidden;font-size:var(--oi-fs-ph);line-height:20px}.yr .nm b{overflow:hidden;text-overflow:ellipsis}
.yr .nm .logo{width:20px;height:20px;flex:none;margin-right:2px;border-radius:50%}.yr .nm>i:not([class]),.yr .nm>.mk{display:none}.yr .l2{display:flex;grid-row:2;gap:10px;color:var(--oi-sub);font-size:var(--oi-fs-phsm);line-height:17px}
.yr em{font-style:normal}.yr>.net{grid-area:1/2;font-size:var(--oi-fs-ph);line-height:20px;text-align:right}.yr .r2{display:flex;grid-area:2/2;justify-content:flex-end;gap:8px;margin-left:-96px;font-size:var(--oi-fs-phsm);line-height:17px}
.yr .s,.yr :is(.dy,.ee,.tr2){color:var(--oi-sub)}.yr.tr{grid-template-columns:auto minmax(0,1fr) auto;font-size:var(--oi-fs-phsm)}.yr.tr .nm{grid-column:1/3}.yr.tr>.net{grid-area:1/3}.yr.tr>.l2{display:none}
.yr :is(.dy,.ee,.tr2){grid-row:2;line-height:17px}.yr .tr2{text-align:right}.yr .na{color:var(--oi-dim)}.yr.sm>.net{grid-row:1/3;align-self:center}.yspan{display:flex;gap:12px;padding:20px 16px 0;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
@media(min-width:900px){
 .yours{margin-top:64px}.yours h2,.yl h2{font-size:var(--oi-fs-xs)}.yt{height:36px;padding:0 20px;line-height:36px}
 .ytp{column-gap:56px}.ytp.y3{grid-template-columns:repeat(3,minmax(0,1fr))}.ytc{min-height:84px;padding:14px 20px 12px;font-size:var(--oi-fs-xs)}a.ytc:hover,a.yr:hover{background:var(--oi-raise)}
 .ytc .nm{font-size:var(--oi-fs-xxs)}.ytc .fg{flex-wrap:nowrap;font-size:var(--oi-fs-xs)}.ytc .rl{width:auto;font-size:inherit}.ytc .ft{margin-top:3px}.ytc.rc{grid-column:auto;order:0}
 .ytwo{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));align-items:start;column-gap:56px;margin-top:64px}.ytwo.sub{margin-top:32px}.yl{margin:0;min-width:0}
 .yl .yh,.yl .yr,.yr.fl{display:grid;grid-template-columns:minmax(0,1fr) 40px 44px 68px 72px 76px;align-items:center;column-gap:0;height:36px;padding:0 20px;font-size:var(--oi-fs-xs)}
 .yl .yh{font-size:var(--oi-fs-xxs)}.yl .yh h2{justify-content:flex-start}.yl .yh>span{display:block;text-align:right}.yl .yh .cv{display:none}.yl .yr.x{display:none}.yl.all .yr.x{display:grid}
 .yl .yr>:is(.l2,.r2){display:contents}.yl .yr .l2>:is(.mk,.own),.yr em{display:none}.yr .nm{gap:12px;font-size:inherit}.yr .nm>i:not([class]){display:inline;color:var(--oi-sub)}.yr .nm>.mk{display:inline;color:var(--oi-sub)}
 .yl .yr span:is(.t,.w,.r,.s){text-align:right;font-size:var(--oi-fs-xs)}.yl .yr span:is(.t,.w){color:var(--oi-text)}.yl .yr>.net,.yr.fl>.net{grid-area:auto;font-size:inherit;line-height:inherit}
 .yl :is(.yh,.yr).sm{grid-template-columns:minmax(0,1fr) 210px 76px}.yl .yh.sm{display:flex}.yh.sm h2{flex:none}.yh.sm .mo{margin-left:12px!important;font-size:var(--oi-fs-xs)}.yh.sm>.net{margin-left:auto}
 .yl .yr.sm>.l2{display:flex;grid-row:auto;gap:12px;justify-content:flex-end;font-size:inherit}.yr.sm .nm{gap:2px}
 .yl :is(.yh,.yr).tr{grid-template-columns:minmax(0,1fr) 96px 96px}.yours>.yr.tr{display:flex;align-items:center;height:36px;padding:0 20px;font-size:var(--oi-fs-xs)}.yours>.yr.tr>.l2{display:block}.yours>.yr.tr>:is(.l2,.net){font-size:inherit;line-height:inherit}.yours>.yr.tr>.dy{margin-left:auto}.yr.tr .nm{gap:8px}.yr.tr .nm .logo{width:18px;height:18px;margin:0}
 .yl .yr.tr{grid-template-columns:auto minmax(0,1fr) 96px 96px}.yl .yr.tr>.l2{display:block;grid-row:auto;margin-left:12px;font-size:inherit}.yr.tr .nm,.yr .dy,.yr.tr>.net{grid-area:auto;line-height:inherit}.yr :is(.ee,.tr2){display:none}.yours .yr.tr>.l2{font-size:inherit}
 .yr.fl{display:flex;gap:12px}.yr.fl>.l2{display:flex;font-size:inherit;gap:12px}.yr.fl>.l2 em,.yr.fl em{display:inline}.yr.fl .l2>.mk{display:none}.yr.fl>.r2{gap:12px;margin:0 0 0 auto;font-size:inherit}.yr.fl>.net{min-width:76px}
 .yspan{padding:24px 20px 0;font-size:var(--oi-fs-xs)}
}
@media(min-width:900px) and (max-width:1199px){.ytp{column-gap:24px}.ytc{padding-right:12px}.ytwo{grid-template-columns:minmax(0,1fr);row-gap:64px}.ytwo.sub{row-gap:32px}}
@media(min-width:1280px){.ytc>.icv{position:absolute;display:block;right:20px;top:28px;width:96px}}
@media(min-width:1440px){.yl :is(.yh,.yr):not(.sm,.tr){grid-template-columns:minmax(0,1fr) 40px 44px 84px 68px 72px 76px}.yl :is(.yh,.yr) .cv{display:block}.yr .cv svg{display:block;width:72px;height:22px;margin-left:auto}}
"""
