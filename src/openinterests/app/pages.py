"""THE SCREENER AND THE RULES PAGE — Momentum Breakout Swing, mandate §7.

Pure: `render(scans, rendered_ms)` returns `{file name: html}` for the
dashboard's site: `screener.html` (the latest dated scan), `scans.html`
(the scans kept, newest first), one `scan-<id>.html` per scan, and
`strategy.html` (the rules, read-only). The pages use the production
dashboard's style and navigation.

What a reader sees, from the early UX review (v4): the scan's label with
its market's local time then Paris time; an empty scan as one sentence;
the candidates ranked by score, their values and sources one touch away;
the exclusions collapsed; a banner only when a source failed. No plan is
issued at this step, so no stop, risk or decision appears. A chart is
TradingView's, reached by the exact Hyperliquid perpetual's link, never
another market; OpenInterests draws none.
"""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from decimal import Decimal
from html import escape
from zoneinfo import ZoneInfo

from openinterests.app import dashboard

from openinterests.ideas import plan_levels
from openinterests.ideas import sessions
from . import ui

PARIS = ZoneInfo("Europe/Paris")
from openinterests.orders.record import RULES_VERSION as _RULES_V


#: The version of the rules in force; each scan and plan names its own.
RULES_VERSION = f"Rules v{_RULES_V}"


def version_of(record_or_fiche) -> str:
    """« Rules vN » of a scan (`rules_version`) or a plan (`version`); a scan
    recorded before versions were written is v1."""
    return f"Rules v{record_or_fiche.get('rules_version') or record_or_fiche.get('version') or 1}"


def on_tradingview(coin: str) -> bool:
    """TradingView lists Hyperliquid's first-market perpetuals only; a
    deployer's contract (`xyz:TSLA`) has no chart there."""
    return ":" not in coin


def h(text) -> str:
    return escape(str(text), quote=True)


def _d(x) -> Decimal:
    return Decimal(str(x))


def pct(x, signed=True) -> str:
    v = _d(x) * 100
    return f"{v:+.1f}%" if signed else f"{v:.1f}%"


def usd_m(x) -> str:
    v = _d(x) / 1_000_000
    return f"${v:,.0f} M" if v >= 100 else f"${v:,.1f} M"


def paris(ms) -> str:
    return datetime.fromtimestamp(ms / 1000, PARIS).strftime("%a %-d %b, %H:%M")


def chart_url(coin: str) -> str:
    return f"https://www.tradingview.com/chart/?symbol=HYPERLIQUID:{coin.upper()}USDC.P"


def shell(title: str, body: str, rendered_ms: int) -> str:
    ctx = dashboard.context(rendered=rendered_ms / 1000, driver_sha="", screener=True)
    snap = {"status": {"system": "online"}}
    return dashboard.shell(title, "Screener", body, snap, ctx)


def kv(k, v, *, raw=False) -> str:
    return dashboard.kv(h(k), v if raw else h(v))


def _banner(record) -> str:
    unread = record["reads"].get("unread_markets") or []
    if not unread:
        return ""
    return ('<div class="banner"><b>Data problem at this scan</b><span class="sec">'
            f'These Hyperliquid markets could not be read; their contracts were not judged: '
            f'{h(", ".join(unread))}.</span></div>')


#: THE SCREENER BEHAVES LIKE AN APP, NOT A DOCUMENT (Vincent, 2026-09-29: « ça
#: ressemble à un pdf »). The production dashboard's own components: rows
#: with a chevron that open a page, big figures, chips that filter, the plan
#: drawn on one axis. No paragraph at the first level, no underlined link.
UI = """<style>
.sub{padding:0 20px;display:flex;align-items:center;gap:8px;flex-wrap:wrap;color:var(--oi-sub);font-size:15px}
.pill{display:inline-block;font-size:12px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;
 padding:3px 8px;border-radius:4px;background:var(--oi-chip);color:var(--oi-soft);white-space:nowrap}
.pill.go{background:#13241A;color:var(--oi-up)}.pill.warn{background:#2A2214;color:var(--oi-amber)}
.pill.off{background:var(--oi-chip);color:var(--oi-sub)}
.kpis{display:flex;gap:28px;padding:18px 20px 6px}.kpis div{display:flex;flex-direction:column}
.kpis b{font-size:28px;font-weight:600;font-variant-numeric:tabular-nums;line-height:1.1;white-space:nowrap}
.kpis span{font-size:13px;color:var(--oi-sub)}
.group{padding:22px 20px 8px;font-size:12px;letter-spacing:.1em;text-transform:uppercase;color:var(--oi-sub)}
.ok{color:var(--oi-up);font-weight:600;margin-right:8px}
details.fold{border-top:1px solid rgba(255,255,255,.09)}
details.fold>summary{list-style:none;cursor:pointer;padding:18px 20px;display:flex;align-items:center;gap:10px}
details.fold>summary::-webkit-details-marker{display:none}
details.fold>summary .t{font-size:17px}
details.fold>summary svg.chev{transition:transform .15s}
details.fold[open]>summary svg.chev{transform:rotate(90deg)}
.item .name small{font-size:14px;font-weight:400;color:var(--oi-sub);margin-left:6px}
.right .sec{display:block}
.empty{padding:26px 20px 8px}.empty b{display:block;font-size:22px;font-weight:600}
.empty span{display:block;margin-top:6px;color:var(--oi-sub);font-size:15px}
</style>"""


def _when(record) -> str:
    """« London open » and « Fri 2 Oct · 08:00 London · 09:00 Paris », from the
    session and the decision instant; a record without a known session keeps
    its label."""
    s = sessions.SESSIONS.get(record.get("session"))
    if not s:
        return f'<span>{h(record["label"])}</span>'
    name, city, zone = s[0], s[1], s[2]
    from datetime import timezone as _tz
    t = datetime.fromtimestamp(record["decision_ms"] / 1000, _tz.utc)
    local, fr = t.astimezone(zone), t.astimezone(PARIS)
    day = f"{fr:%a} {fr.day} {fr:%b}"
    return (f'<span class="pill">{h(name)}</span><span>{h(day)} · {local:%H:%M} {h(city)} · '
            f'{fr:%H:%M} Paris</span>')


def _row(href, left, right="", sub="", *, kind=None, hidden=False, extra="") -> str:
    attrs = f' data-kind="{kind}"' if kind else ""
    cls = "item hide" if hidden else "item"
    return (f'<a class="{cls}" href="{h(href)}"{attrs}><div class="row"><span>{left}'
            + (f'<span class="sec" style="display:block;margin-top:3px">{sub}</span>' if sub else "")
            + f'</span><span class="grow"></span><span class="right">{right}</span>'
            f'{dashboard.CHEVRON}</div>{extra}</a>')


def _fold(title, right, inner, *, kind=None, hidden=False, open_=False) -> str:
    attrs = f' data-kind="{kind}"' if kind else ""
    cls = "fold hide" if hidden else "fold"
    return (f'<details class="{cls}"{attrs}{" open" if open_ else ""}><summary>'
            f'<span class="t">{title}</span><span class="grow"></span>'
            f'<span class="sec">{right}</span>{dashboard.CHEVRON}</summary>{inner}</details>')


def levels(stop, entry, plus2r) -> str:
    """The plan drawn on one axis, from the stop to +2 R, the entry marked."""
    s, e, p = _d(stop), _d(entry), _d(plus2r)
    where = float((e - s) / (p - s)) if p > s else 0.0
    return (f'<div class="bar"><i style="left:0;right:{1 - where:.1%};background:#3A2A30"></i>'
            f'<i style="left:{where:.1%};right:0;background:#1F3A2A"></i>'
            f'<u style="left:{where:.1%}"></u></div>'
            f'<div class="legend"><div>{h(stop)}<span>stop</span></div>'
            f'<div class="m">{h(entry)}<span>entry</span></div>'
            f'<div class="e">{h(plus2r)}<span>+2R · trailing</span></div></div>')


def _state_pill(f) -> str:
    choice = f["decision"]["choice"]
    if f["status"] == "closed":
        return '<span class="pill off">Ended</span>'
    if choice == "pending":
        return '<span class="pill warn">To approve</span>'
    if choice == "approved":
        return ('<span class="pill go">Traded</span>' if f["execution"]["state"] == "declared"
                else '<span class="pill go">Approved</span>')
    return f'<span class="pill off">{h(choice.capitalize())}</span>'


def _plan_row(f, *, hidden) -> str:
    what = ("4h pivot breakout" if f["score"] is None else f'score {h(f["score"]["total"])}')
    sub = f'#{f["rank"]} · {what} · 1R {usd(f["risk_ref_usd"])}'
    return _row(f'plan-{f["plan_id"]}.html',
                f'<span class="name">{h(f["instrument"])}<small>LONG</small></span>',
                _state_pill(f), sub, kind="plan", hidden=hidden,
                extra=levels(f["initial_stop"], f["entry"]["price"], f["activation_2r_price"]))


def _is_v3(record, c) -> bool:
    """A rules-v3 signal (the 4h structure, or the former pivot signal): never
    drawn as a v2 candidate, which has a Daily change and a score."""
    return "signal" in c or record.get("rules_version") == 3


def _signal_row(record, c, *, hidden) -> str:
    """Rules v3: a signal of the detection that is not a plan, with why."""
    s = c.get("signal") or {"close": c["facts"]["close"],
                            "level": c["facts"]["structure"]["entry"]}
    why = (record.get("withheld") or {}).get(c["coin"]) or (
        "ranked beyond the plan limit in force until 8 Oct" if c.get("state") == "candidate" else None)
    sub = (f'#{c["rank"]} · 4h close {h(s["close"])} > pivot {h(s["level"])}'
           + (f' · <span class="warn">not a plan: {h(why)}</span>' if why else ""))
    return _row(f'scan-{record["scan_id"]}.html', f'<span class="name">{h(c["coin"])}</span>',
                '<span class="sec">signal</span>', sub, kind="candidate", hidden=hidden)


def _candidate_row(record, c, *, hidden) -> str:
    if _is_v3(record, c):
        return _signal_row(record, c, hidden=hidden)
    d = c["daily"]
    why = (record.get("withheld") or {}).get(c["coin"])
    sub = (f'#{c["rank"]} · {pct(d["change_24h"])} 24 h · {pct(d["change_7d"])} 7 d'
           + (f' · <span class="warn">not a plan: {h(why)}</span>' if why else ""))
    return _row(candidate_page(record, c), f'<span class="name">{h(c["coin"])}</span>',
                f'<span class="v small n">{h(c["score"]["total"])}</span>'
                f'<span class="sec">score</span>', sub, kind="candidate", hidden=hidden)


def candidate_page(record, c) -> str:
    return f'candidate-{record["scan_id"]}-{c["coin"]}.html'


def _excluded_rows(record, *, hidden) -> str:
    by_reason = {}
    for coin, reason in record["excluded"].items():
        by_reason.setdefault(reason, []).append(coin)
    rows = []
    for reason, count in record["counts"].items():
        coins = ", ".join(h(c) for c in sorted(by_reason.get(reason, [])))
        rows.append(_fold(h(reason), f'<b class="n" style="color:var(--oi-text)">{count}</b>',
                          f'<p class="note">{coins}</p>', kind="excluded", hidden=hidden))
    return "".join(rows)


def wait_fiches(root, approval_dir, now_ms: int, label=None) -> list:
    """EACH WAIT'S PAGE (Mainnet readiness plan, M3, lot P4): a wait still waiting, at its own address
    (`ui.wait_href`) — opened from its Telegram card, never a row of Markets —, with its latest proposal's number; one whose
    trade runs, as a recommendation's."""
    from openinterests.ideas import recommendations as recs
    from openinterests.notify import recommendations as rt
    from openinterests.execution.l4 import registry
    from openinterests.simulation.model import signal_number
    import os
    if root is None:
        return []
    folder = approval_dir or os.environ.get("OI_APPROVAL_DIR")
    lines = registry.read(Path(folder) / "intentions.jsonl").get("lines", ()) if folder else ()
    last = {rt.rec_id_of(l): l for l in lines if l.get("event") == "proposée" and rt.is_recommendation(l)}
    out = []
    try:
        waits = recs.waiting(root)
    except (OSError, ValueError):
        return []
    for w in waits:
        ev = recs.events_of(root, w["id"])
        filled = any(e.get("kind") == "filled" for e in ev)
        running = filled and not any(e.get("kind") == "exit" for e in ev)
        l = last.get(w["id"])
        f = recs.as_fiche(w, events=ev, attempt=None if l is None else l["intention_id"],
                          number=None if l is None else signal_number(l["intention_id"]), now_ms=now_ms, label=label)
        alive = _order_alive(root, folder, f, l)
        if not (running or (w.get("status") == recs.WAITING and w["valid_until_ms"] > now_ms) or alive):
            continue
        if alive is None and l is not None and l.get("send_after") and _authorised(root, folder, f, l):
            #: AUTHORISED, NOT SENT YET (the four journeys' review, 2026-10-29): its header says so before the desk
            f = dict(f, prepared_state="prepared", trigger_unit=l["send_after"].get("timeframe"))
        out.append(dict(alive or f, href=ui.wait_href(w["id"])))
    return out


def _authorised(root, folder, f, line) -> bool:
    """A wait's proposal approved and nothing sent yet (`prepared.PREPARED`); unread: False."""
    from openinterests.orders import prepared
    try:
        s = prepared.state(root, folder, f, line)
    except Exception:                                   # noqa: BLE001
        return False
    return s is not None and s["state"] == prepared.PREPARED


def wait_state_words(f) -> "str | None":
    """THE WORDS OF A WAIT DECIDED, THE DESK'S OWN (the four journeys' review, 2026-10-29): « Waiting for its 1H trigger
    · #3 » once authorised, « Order resting · #4 » once its limit rests — None before a decision (« Watching »)."""
    unit = {"1h": "1H", "4h": "4H", "1d": "Daily", "Daily": "Daily"}
    word = {"prepared": f"Waiting for its {unit.get(f.get('trigger_unit'), f.get('trigger_unit'))} trigger",
            "sending": "Sending", "resting": "Order resting", "partly": "Partly filled"}.get(f.get("prepared_state"))
    n = (f.get("approval") or {}).get("number")
    return f"{word}{f' · #{n}' if n else ''}" if word else None


def _next_scan(after_ms: int) -> str:
    """The next opening after `after_ms`, as « US open · today 15:30 Paris »."""
    from datetime import date as _date, timedelta as _td, timezone as _tz
    start = datetime.fromtimestamp(after_ms / 1000, _tz.utc).date()
    best = None
    for k in range(8):
        day = start + _td(days=k)
        for name in sessions.SESSIONS:
            if sessions.runs_on(name, day):
                t = sessions.scan_instant(name, day)
                if t > after_ms and (best is None or t < best[0]):
                    best = (t, name)
        if best:
            break
    if not best:
        return ""
    fr = datetime.fromtimestamp(best[0] / 1000, PARIS)
    return f"{sessions.SESSIONS[best[1]][0]} · {fr:%a} {fr.day} {fr:%b}, {fr:%H:%M} Paris"


def _next_detection(after_ms: int) -> str:
    """The next 4h close after `after_ms`, as « 4h close · Fri 2 Oct, 06:00 Paris »."""
    four = 14_400_000
    fr = datetime.fromtimestamp((after_ms // four + 1) * four / 1000, PARIS)
    return f"4h close · {fr:%a} {fr.day} {fr:%b}, {fr:%H:%M} Paris"


def rules_in_force(scans) -> int:
    """The rules the dashboard presents: 3 once a 4h detection is recorded."""
    return 3 if any(r.get("rules_version") == 3 for r in scans) else _RULES_V


def scan_body_v3(record, *, latest: bool, issued, cands, root=None, marks=None,
                 earlier=()) -> str:
    """Rules v3 (the AAVE journey, Vincent 2026-10-04): the plans first, each
    with its small chart and its live state; the instruments in a Daily trend
    without a pause yet; the excluded folded."""
    from openinterests.market import chart
    from openinterests.app import web
    n = len(issued)
    body = [UI, web.CSS,
            f'<div class="hero" style="padding-bottom:8px"><h1>{"Markets" if latest else "Scan"}</h1></div>',
            f'<div class="sub">{_when(record)}<span>· {h(version_of(record))}</span></div>',
            _banner(record)]
    if issued:
        body.append(f'<div class="group">{n} plan{"s" if n != 1 else ""}</div>')
        body += [web.scan_plan_row(f, chart.load_candles(root, f["instrument"]) if root else (),
                                   (marks or {}).get(f["instrument"]))
                 for f in sorted(issued, key=lambda x: x["rank"])]
    else:
        nxt = _next_detection(record["decision_ms"])
        body.append('<div class="empty"><b>No plan</b><span>No structure passed every filter.'
                    + (f' Next detection: {h(nxt)}.' if nxt and latest else "") + '</span></div>')
    #: A PLAN STAYS ONE TOUCH AWAY while it can be decided or is held, whatever
    #: close issued it: the Screener shows the latest close's plans first,
    #: then those still open from earlier closes.
    if latest and earlier:
        body.append(f'<div class="group">Earlier plans still open · {len(earlier)}</div>')
        body += [web.scan_plan_row(f, chart.load_candles(root, f["instrument"]) if root else (),
                                   (marks or {}).get(f["instrument"]))
                 for f in sorted(earlier, key=lambda x: x["scan_at"], reverse=True)]
    if cands:
        body.append(f'<div class="group">Ranked beyond the plan limit in force until 8 Oct · {len(cands)}</div>')
        body += [_candidate_row(record, c, hidden=False) for c in cands]
    body.append(web.watchlist(record))
    body.append(_fold("Excluded", str(len(record["excluded"])),
                      _excluded_rows(record, hidden=False)))
    body.append('<div class="group">More</div>')
    body.append(_row("strategy.html", '<span class="name">Strategy</span>',
                     f'<span class="sec">{h(version_of(record))}</span>',
                     "Momentum Breakout Swing · read-only"))
    body.append(_row("scans.html", '<span class="name">Previous scans</span>', "",
                     "the last 30 days"))
    body.append('<div class="tail"></div>')
    return "".join(body)


def scan_body(record, *, latest: bool, plans=None, fiches_by_id=None, root=None,
              marks=None, earlier=()) -> str:
    """The latest (or a previous) dated scan, as an app screen."""
    plans = plans or {}
    fiches_by_id = fiches_by_id or {}
    if record.get("rules_version") == 3 and "daily_qualified" in record:
        return scan_body_v3(record, latest=latest,
                            issued=[fiches_by_id[p] for p in plans.values() if p in fiches_by_id],
                            cands=[c for c in record["candidates"] if c["coin"] not in plans],
                            root=root, marks=marks, earlier=earlier)
    issued = [fiches_by_id[p] for p in plans.values() if p in fiches_by_id]
    cands = [c for c in record["candidates"] if c["coin"] not in plans]
    n_plan, n_cand, n_excl = len(issued), len(cands), len(record["excluded"])
    body = [UI, f'<div class="hero" style="padding-bottom:8px"><h1>{"Markets" if latest else "Scan"}</h1></div>',
            f'<div class="sub">{_when(record)}<span>· {h(version_of(record))}</span></div>',
            _banner(record)]
    if not (n_plan or n_cand):
        nxt = (_next_detection(record["decision_ms"]) if record.get("rules_version") == 3
               else _next_scan(record["decision_ms"]))
        body.append(f'<div class="empty"><b>No candidate</b><span>None of {record["universe"]} '
                    f'perpetuals passed every filter.'
                    + (f' Next scan: {h(nxt)}.' if nxt and latest else "") + '</span></div>')
    if record.get("rules_version") == 3 and "daily_qualified" in record:
        q, w = len(record["daily_qualified"]), len(record["without_structure"])
        body.append(f'<p class="note">{q} instrument{"s" if q != 1 else ""} passed the Daily '
                    f'filters; {w} of them had no confirmed 4h structure, so no entry and no stop: '
                    f'no plan. The Daily filters alone never make a trade.</p>')
    body.append(f'<div class="kpis"><div><b>{n_plan}</b><span>plan{"s" if n_plan != 1 else ""}</span></div>'
                f'<div><b>{n_cand}</b><span>candidate{"s" if n_cand != 1 else ""}</span></div>'
                f'<div><b>{n_excl}</b><span>excluded</span></div></div>')
    first = "plan" if n_plan else "candidate" if n_cand else "excluded"
    chips = "".join(f'<button type="button" data-filter="{k}"{" class=\"on\"" if k == first else ""}>'
                    f'{label}</button>' for k, label, n in (("plan", "Plans", n_plan),
                                                            ("candidate", "Candidates", n_cand),
                                                            ("excluded", "Excluded", n_excl)) if n)
    if chips:
        body.append(f'<div class="chips" style="padding-top:4px">{chips}</div>')
    body += [_plan_row(f, hidden=first != "plan") for f in sorted(issued, key=lambda x: x["rank"])]
    body += [_candidate_row(record, c, hidden=first != "candidate") for c in cands]
    body.append(_excluded_rows(record, hidden=first != "excluded"))
    body.append('<div class="group">More</div>')
    body.append(_row("strategy.html", f'<span class="name">Strategy</span>',
                     f'<span class="sec">{h(version_of(record))}</span>',
                     "Momentum Breakout Swing · read-only"))
    body.append(_row("scans.html", '<span class="name">Previous scans</span>', "",
                     "the last 30 days"))
    body.append('<div class="tail"></div>')
    return "".join(body)


def _checks(c) -> str:
    d, s = c["daily"], c["score"]
    lo, hi = c["volume_bounds"]
    rows = [
        ("24 h volume", f"{usd_m(c['day_notional'])}", "> $5 M"),
        ("24 h change", pct(d["change_24h"]), "+8 to +30%"),
        ("7-day change", pct(d["change_7d"]), "+15 to +60%"),
        ("Breakout", f"close {d['close']}", f"> {d['high_20']}"),
        ("Breakout volume", f"{_d(lo):.2f}–{_d(hi):.2f}×", "≥ 1.8×"),
        ("Body", f"{_d(d['body']) * 100:.0f}%", "≥ 60%"),
        ("Upper wick", f"{_d(d['upper_wick']) * 100:.0f}%", "≤ 30%"),
        ("Trend", f"above EMA 50 {_d(d['ema_50']):.4g}", ""),
        ("RSI 14", f"{_d(d['rsi_14']):.0f}", "55–75"),
        ("ADX 14", f"{_d(d['adx_14']):.0f}", "> 22"),
        ("Outperformance", f"beats {s['comparator']}", "24 h and 7 d"),
        ("Open interest", pct(_d(c["oi_now"]) / _d(c["oi_d3"]) - 1), "vs 72 h ago"),
        ("Funding", f"{_d(c['funding']) * 100:+.4f}%/h", "< +0.01%"),
    ]
    return "".join(
        f'<div class="kv"><span class="k"><span class="ok">✓</span>{h(k)}</span>'
        f'<span class="grow"></span><span class="v">{h(v)}'
        + (f' <span class="sec">{h(rule)}</span>' if rule else "") + '</span></div>'
        for k, v, rule in rows)


def _score_rows(s) -> str:
    f = s["factors"]
    rows = [("Relative volume", f["relative_volume"], 25), ("Cleanliness", f["cleanliness"], 20),
            ("Outperformance", f["outperformance"], 20), ("ADX", f["adx"], 15),
            ("Open-interest rise", f["open_interest"], 10), ("Funding", f["funding"], 10)]
    return "".join(kv(name, f"{_d(v):.1f} / {w}") for name, v, w in rows)


def page_candidate(record, c, rendered_ms) -> str:
    s = c["score"]
    why = (record.get("withheld") or {}).get(c["coin"])
    body = [UI, '<a class="back sec" href="markets/">‹ Markets</a>',
            f'<div class="state"><b>CANDIDATE · #{c["rank"]}</b></div>',
            f'<div class="hero" style="padding-bottom:6px"><h1>{h(c["coin"])}</h1></div>',
            f'<div class="sub">{_when(record)}</div>',
            f'<div class="kpis"><div><b>{h(s["total"])}</b><span>score / 100</span></div>'
            f'<div><b>{_d(c["daily"]["change_24h"]) * 100:+.1f}%</b><span>24 h</span></div>'
            f'<div><b>{_d(c["daily"]["change_7d"]) * 100:+.1f}%</b><span>7 days</span></div></div>']
    if why:
        body.append(f'<div class="banner"><b>Not a plan</b><span class="sec">{h(why)}</span></div>')
    body += ['<div class="group">Criteria · all 12 passed</div>', _checks(c),
             '<div class="group">Score</div>', _score_rows(s),
             '<p class="note">The score ranks setups; it is not a probability. The volume '
             'factor uses the midpoint of exact bounds, an estimate.</p>',
             (_row(chart_url(c["coin"]), '<span class="name">Chart on TradingView</span>', "",
                   f"HYPERLIQUID:{h(c['coin'].upper())}USDC.P") if on_tradingview(c["coin"])
              else '<p class="note">No TradingView chart for this contract: TradingView lists '
                   'no contract of this Hyperliquid market.</p>'),
             '<div class="tail"></div>']
    return shell(f"{c['coin']} candidate", "".join(body), rendered_ms)


def page_scans(scans, rendered_ms) -> str:
    rows = []
    for r in scans:
        n = len(r["candidates"])
        right = (f'<span class="v small n">{n}</span><span class="sec">candidate{"s" if n > 1 else ""}</span>'
                 if n else '<span class="sec">no candidate</span>')
        rows.append(_row(f'scan-{r["scan_id"]}.html', f'<span class="sub" style="padding:0">{_when(r)}</span>',
                         right))
    body = (UI + '<a class="back sec" href="markets/">‹ Markets</a>'
            '<div class="hero"><h1>Previous scans</h1></div>'
            + ("".join(rows) or '<div class="empty"><b>No scan yet</b></div>')
            + '<div class="tail"></div>')
    return shell("Previous scans", body, rendered_ms)


def _rules(title, rows, *, open_=False, note="") -> str:
    inner = "".join(kv(k, v) for k, v in rows) + (f'<p class="note">{h(note)}</p>' if note else "")
    return _fold(h(title), "", inner, open_=open_)


def page_strategy(rendered_ms) -> str:
    s = sessions.SESSIONS
    body = [
        UI, '<a class="back sec" href="markets/">‹ Markets</a>',
        '<div class="hero" style="padding-bottom:6px"><h1>Momentum Breakout Swing</h1></div>',
        f'<div class="sub"><span class="pill">{RULES_VERSION}</span><span>read-only · long plans, '
        f'you decide each one</span></div>',
        '<p class="note">v2 since 30 Sep 2026: no market-cap criterion, every Hyperliquid '
        'market scanned. Each scan and plan names the version that produced it.</p>',
        '<div class="kpis"><div><b>3</b><span>scans a day</span></div>'
        '<div><b>12</b><span>criteria</span></div><div><b>0.75%</b><span>risk at stop</span></div></div>',
        _rules("When it scans", [
            ("Asia open", f"{s['asia'][3]:%H:%M} Tokyo · Mon–Fri"),
            ("London open", f"{s['london'][3]:%H:%M} London · Mon–Fri"),
            ("US open", f"{s['us'][3]:%H:%M} New York · every day")],
            note="Local time zones and their clock changes apply; nothing else scans.",
            open_=True),
        _rules("Which instruments", [
            ("Universe", "every tradable perpetual, every Hyperliquid market"),
            ("Identity", "the market and the contract, as Hyperliquid names them")],
            note="A market deployed by a third party is not selected by Hyperliquid: "
                 "being listed is no guarantee of quality."),
        _rules("Criteria", [
            ("24 h volume", "> $5 M on the Hyperliquid contract"),
            ("24 h change", "+8% to +30%"), ("7-day change", "+15% to +60%"),
            ("Breakout", "close > 20-day high"), ("Breakout volume", "≥ 1.8× 20-day average"),
            ("Body · upper wick", "≥ 60% · ≤ 30%"), ("Trend", "close above EMA 50"),
            ("RSI 14", "55 to 75"), ("ADX 14", "> 22"),
            ("Outperformance", "beats BTC or ETH, 24 h and 7 d"),
            ("Open interest", "up vs 72 hours earlier"),
            ("Funding", "< +0.01%/h (+0.015%: extreme)")]),
        _rules("Score", [
            ("Relative volume", "25"), ("Cleanliness", "20"), ("Outperformance", "20"),
            ("ADX", "15"), ("Open-interest rise", "10"), ("Funding", "10"),
            ("Plans", "the six best")],
            note="The score ranks setups; it is not a probability."),
        _rules("Entry, stop, exit", [
            ("Entry", "confirmed after the breakout"), ("Retest", "within 48 hours"),
            ("Stop", "below the breakout low, ≤ 10%"),
            ("+2R", "activates the trailing stop; nothing is sold"),
            ("Trailing", "from +2R, the stop is the higher of the 4h 10 EMA and the "
                         "lowest low of the last three closed 4h candles; it is never "
                         "lowered"),
            ("Exit", "the stop, or 14 days · no target")]),
        _rules("Risk", [
            ("At the stop", "0.75% of reference capital · 1R")],
            note="That is the risk at the stop before fees, funding and gaps; "
                 "it is not a maximum net loss."),
        _rules("Sources", [
            ("Hyperliquid", "every market: candles, contexts, funding, OI every 5 min"),
            ("Missing data", "instrument excluded, never a default")]),
        '<div class="tail"></div>',
    ]
    return shell("Strategy", "".join(body), rendered_ms)


def page_strategy_v3(rendered_ms) -> str:
    """The rules in force once rules v3 run (Vincent, 2026-10-01), with what
    changed from v2 said plainly. No reference capital (Mainnet readiness plan, M1b): the Profile's allocated
    capital is the one capital."""
    body = [
        UI, '<a class="back sec" href="markets/">‹ Markets</a>',
        '<div class="hero" style="padding-bottom:6px"><h1>Momentum Breakout Swing</h1></div>',
        '<div class="sub"><span class="pill">Rules v3</span><span>read-only · long plans, '
        'you decide each one</span></div>',
        '<p class="note">v3: the plan is sent BEFORE the move, on a 4h structure already '
        'confirmed, in a Daily context — an entry by a limit order at Confirm, its invalidation '
        'and its Target. '
        'It gives more plans, an earlier entry and closer stops than v2; it is not shown to be '
        'more profitable. Each detection and plan names the version that produced it.</p>',
        '<div class="kpis"><div><b>6</b><span>detections a day</span></div>'
        '<div><b>1%</b><span>risk at stop</span></div><div><b>All</b><span>sold at the '
        'Target</span></div></div>',
        _rules("When it detects", [
            ("After each 4h close", "00, 04, 08, 12, 16, 20 UTC · every day"),
            ("Sent", "at once, when the reference follow watches the plan")], open_=True),
        _rules("Daily context (last Daily closed)", [
            ("Trend", "close above EMA 50"), ("RSI 14", "55 to 75"), ("ADX 14", "> 22"),
            ("Outperformance", "beats BTC or ETH over 7 days")]),
        _rules("Structure (4h, already confirmed)", [
            ("B — pivot", "the most recent confirmed 4h pivot high, not closed above "
                          "between its confirmation and the plan — the plan is sent BEFORE "
                          "any 4h close above it, and needs none"),
            ("C — invalidation", "the most recent confirmed pivot low after B, higher than A, "
                                 "never closed under"),
            ("A — leg's low", "the confirmed pivot low before B"),
            ("Now", "the last close lies between C and B: the move has not happened"),
            ("Pivot", "beyond the two 4h candles before and the two after, confirmed once the "
                      "second after has closed"),
            ("One plan", "per structure (contract, B, C); several per contract; a stop on "
                         "one plan blocks no other"),
            ("24 h · 7-day change", "at most +30% · +60%"),
            ("24 h volume", "> $5 M on the Hyperliquid contract"),
            ("Open interest", "up vs 72 hours earlier"),
            ("Funding", "< +0.01%/h (+0.015%: extreme)")]),
        _rules("Entry", [
            ("At Confirm", "a limit order executed at once, at the buy limit at most; what does "
                           "not fill is cancelled; no crossing of B is required"),
            ("Buy limit", "the lowest of the price where the stop would lie 10% away, one "
                          "step under a credible resistance, and the price that leaves 2R to the "
                          "Target: any fill at or under it keeps RR ≥ 2 (Vincent, 2026-10-03)"),
            ("RR", "one per plan, the same on the list, the card and this page: (Target − "
                   "price) / (price − stop), to a tenth, from the detection price — or from "
                   "the buy limit when the detection price was above it; once filled, from "
                   "the fill"),
            ("Size", "1% of the allocated capital at risk at the buy limit, at most the max risk; "
                     "a fill lower risks less"),
            ("Reference", "the plan's reference outcome enters at the first price at or under "
                          "the buy limit, as an order at Confirm would"),
            ("Closed for good", "at the stop, at the Target reached once, or when the signal "
                                "expires before any entry; a price back inside reopens nothing"),
            ("Approve", "refused at the press when closed, without a current price, at the "
                        "stop, at the Target or above the buy limit"),
            ("Your execution", "declared in the Journal: it sets your risk, size and +2R; a "
                               "fill outside the plan is recorded, marked off-plan")]),
        _rules("Stop, Target and exit", [
            ("Stop", "one tick below C; the buy limit keeps it within 10%"),
            ("B", "recognises the structure A–B–C only: never the Target, never a crossing "
                  "required, never the base of an R"),
            ("Target", "the nearest credible resistance above the zone and at least 2% above B "
                       "(a high never closed above since it formed); else the structure's "
                       "projection C + k × (B − A) on its confirmed anchors; none: no plan. "
                       "Obstacles are always shown"),
            ("At the Target", "sell the whole position: the trade ends"),
            ("Exit", "at the Target or at the stop · no trailing stop, no time limit"),
            ("Shown while it runs", "time held and funding paid so far")]),
        _rules("Risk", [
            ("At the stop", "1% of allocated capital, at most the max risk · 1R, after the size is rounded down"),
            ("Risk alerts",
             "1.5% per instrument, 3% overall — benchmarks, never a "
                                    "refusal; positions and plans waiting shown apart")],
            note="That is the risk at the stop before fees, funding and gaps; "
                 "it is not a maximum net loss."),
        _rules("No longer in v3", [
            ("Close > 20-day high", "replaced by the 4h structure, before the move"),
            ("24 h ≥ +8% · 7 d ≥ +15%", "lower bounds dropped; upper bounds kept"),
            ("Breakout volume and candle", "dropped: unknown when the plan is sent"),
            ("24 h outperformance", "dropped; 7-day kept"),
            ("Score", "none; every structure is a plan, the most liquid listed first "
                      "(no limit on plans since 8 Oct)"),
            ("One plan per contract", "dropped: one per structure"),
            ("14-day exit", "dropped — no trade duration limit"),
            ("14-day wait after a stop", "dropped — a new structure may follow at once"),
            ("Target", "new: a third at the nearest credible resistance above the zone, "
                       "at least 2% above B")]),
        '<div class="tail"></div>',
    ]
    return shell("Strategy", "".join(body), rendered_ms)


def _plans_of(fiches) -> dict:
    """{scan_id: {instrument: plan_id}} for the issued plans."""
    out = {}
    for f in fiches:
        out.setdefault(f["scan_id"], {})[f["instrument"]] = f["plan_id"]
    return out


def still_open(fiches, record) -> list:
    """The rules-v3 plans of earlier closes that can still be decided or are
    held: active, issued by another detection than `record`."""
    from .web import open_trade
    return [f for f in fiches if f.get("entry_window") and f.get("target")
            and f["status"] == "active" and f["scan_id"] != record["scan_id"]
            and (open_trade(f) or f["decision"]["choice"] == "pending")]


#: THE DETECTION'S « Screener › » LINK (Telegram's card names `scan-<id>.html`) opens the
#: Screener of today (Vincent, 2026-10-07: « le lien Screener sur Telegram ouvre toujours
#: l'ancienne version du Screener »): a rules-v3 scan's page sends on to it.
SCREENER_OF_TODAY = ui.redirect("/" + ui.MARKETS)


def render(scans: list, *, rendered_ms: int, fiches=(), root=None,
           marks=None) -> dict:
    scans = sorted(scans, key=lambda r: r["decision_ms"], reverse=True)
    plans = _plans_of(fiches)
    by_id = {f["plan_id"]: f for f in fiches}
    files = {"strategy.html": (page_strategy_v3(rendered_ms)
                               if rules_in_force(scans) == 3
                               else page_strategy(rendered_ms)),
             "scans.html": page_scans(scans, rendered_ms)}
    for r in scans:
        if r.get("rules_version") == 3:
            files[f"scan-{r['scan_id']}.html"] = SCREENER_OF_TODAY
            continue
        body = '<a class="back sec" href="scans.html">‹ Previous scans</a>' \
            + scan_body(r, latest=False, plans=plans.get(r["scan_id"]), fiches_by_id=by_id,
                        root=root, marks=marks)
        files[f"scan-{r['scan_id']}.html"] = shell("Scan", body, rendered_ms)
        for c in r["candidates"]:
            if not _is_v3(r, c) and c["coin"] not in (plans.get(r["scan_id"]) or {}):
                files[candidate_page(r, c)] = page_candidate(r, c, rendered_ms)
    #: THE SCREENER SHOWS THE LATEST RESULT OF THE RULES IN FORCE: the latest 4h
    #: detection once rules v3 run, the latest opening scan before.
    force = rules_in_force(scans)
    current = [r for r in scans if (r.get("rules_version") == 3) == (force == 3)]
    if current:
        files["screener.html"] = shell("Markets", scan_body(
            current[0], latest=True, plans=plans.get(current[0]["scan_id"]), fiches_by_id=by_id,
            root=root, marks=marks, earlier=still_open(fiches, current[0])), rendered_ms)
    else:
        files["screener.html"] = shell("Markets", UI + '<div class="hero"><h1>Markets</h1></div>'
                                       '<div class="empty"><b>No scan yet</b><span>The first runs at '
                                       'the next opening.</span></div>'
                                       + _row("strategy.html", '<span class="name">Strategy</span>',
                                              f'<span class="sec">{RULES_VERSION}</span>')
                                       + '<div class="tail"></div>', rendered_ms)
    for f in fiches:
        files[f"plan-{f['plan_id']}.html"] = render_plan(f, rendered_ms=rendered_ms, root=root,
                                                         marks=marks)
    return files


def load_scans(root) -> list:
    """The recorded scans still kept (30 days), as written by `run.save`."""
    import json
    from pathlib import Path
    return [json.loads(p.read_text()) for p in sorted((Path(root) / "scans").glob("scan-*.json"))]


def testnet_done(root) -> dict:
    """What Testnet did per plan, from the trader's log ({} when unreadable)."""
    from openinterests.execution import testnet, trader
    from openinterests.execution.l4 import registry
    log = registry.read(trader.paths(root)["trades"])
    return testnet.summary(list(log["lines"])) if log["verdict"] == registry.INTACT else {}


def with_testnet(root, fiches=None) -> list:
    done = testnet_done(root)
    return [dict(f, testnet_trade=done.get(f["plan_id"]))
            for f in (load_fiches(root) if fiches is None else fiches)]


def write(root, site_dir, *, rendered_ms: int, marks=None) -> list:
    """Render every page from the kept scans and the issued plans into the
    dashboard's site; the scan pages of scans that rolled out are removed."""
    fiches = with_testnet(root)
    files = render(load_scans(root), rendered_ms=rendered_ms, fiches=fiches,
                   root=root, marks=marks)
    dashboard.write_site(files, site_dir)
    for old in Path(site_dir).glob("scan-*.html"):
        if old.name not in files:
            old.unlink()
    return sorted(files)


def rec_fiches(root, approval_dir, now_ms: int, label=None) -> list:
    """EVERY STRATEGY'S RECOMMENDATION AS A PLAN OF THE FROZEN TRADE PAGE (Vincent, 2026-10-11): each open one,
    or one whose trade runs, with its latest proposal's number — the page is then at its trade's address."""
    from openinterests.ideas import recommendations as recs
    from openinterests.notify import recommendations as rt
    from openinterests.execution.l4 import registry
    from openinterests.simulation.model import signal_number
    import os
    if root is None:
        return []
    folder = approval_dir or os.environ.get("OI_APPROVAL_DIR")
    from openinterests.execution.l4.lifecycle import EN_VOL, VIVANTE, fin_locale
    etat = registry.read(Path(folder) / "intentions.jsonl") if folder else {"lines": ()}
    lines = etat.get("lines", ())
    last = {}
    for l in lines:
        if l.get("event") == "proposée" and rt.is_recommendation(l):
            last[rt.rec_id_of(l)] = l
    out = []
    from openinterests.orders import manual
    #: A MANUAL TRADE HAS ITS TRADE'S PAGE AS A RECOMMENDATION'S (manual trade process mandate §1.6)
    for r in recs.read(root) + manual.read(root):
        ev = recs.events_of(root, r["id"])
        filled = any(e.get("kind") == "filled" for e in ev)
        exited = any(e.get("kind") == "exit" for e in ev)
        l = last.get(r["id"])
        #: ONE PLAN PER (STRATEGY, MARKET), as Momentum's: the recommendation whose proposal is to decide, or
        #: whose trade runs — never every recommendation still valid (Markets showed seven ETH rows)
        live = l is not None and fin_locale(etat, l["intention_id"])["fin"] in (VIVANTE, EN_VOL)
        f = recs.as_fiche(r, events=ev, attempt=None if l is None else l["intention_id"],
                          number=None if l is None else signal_number(l["intention_id"]), now_ms=now_ms, label=label)
        alive = _order_alive(root, folder, f, l)
        #: A TRADE WITHDRAWN BEFORE CONFIRM IS NO PLAN (2026-11-09, SOL: its proposal, never decided, kept it listed) —
        #: what it sent is still read (`alive`, a fill)
        if recs.revoked(root, r["id"]):
            live = False
        if not ((live and r["status"] == "open" and r["valid_until_ms"] > now_ms) or (filled and not exited) or alive):
            continue
        out.append(alive or f)
    return out


def _order_alive(root, approval_dir, f, line) -> "dict | None":
    """A PREPARED ENTRY'S ORDER STILL ON THE BOOK (M3, lot P4): sent and not ended — sending, resting, partly
    filled —, its intention consumed but its trade not over: it keeps its trade's page, until its order's own end
    (C rests from its placing, past its wait's). The fiche so, or None. Unread: None."""
    if not line or not line.get("tif") or not approval_dir:
        return None
    from openinterests.orders import prepared
    try:
        s = prepared.state(root, approval_dir, f, line)
    except Exception:                                   # noqa: BLE001
        return None
    if s is None or s["state"] not in (prepared.SENDING, prepared.RESTING, prepared.PARTLY):
        return None
    #: A PART FILLED IS A POSITION: its page and Positions are the position's (`prepared.held`)
    f = prepared.held(root, approval_dir, f, line)
    #: ITS ORDER'S STATE, FOR THE HEADER RENDERED EACH MINUTE (the four journeys' review, 2026-10-29): the desk's words
    #: before its answer — never « Waiting » nor « signal … ago » over an order on the book
    f = dict(f, prepared_state=s["state"])
    if s["until_ms"]:
        from datetime import datetime, timezone
        end = datetime.fromtimestamp(s["until_ms"] / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        return dict(f, signal_expires_at=max(f["signal_expires_at"], end), status="active")
    return dict(f, status="active")


def marks_needed(root, fiches, *, now_ms: int, approval_dir=None) -> bool:
    """WHETHER THE RENDER READS TESTNET'S MARKS (production copy, 2026-10-15: read only while a former Momentum plan
    was active, they were `{}` once every one had closed, and every recommendation's page said « not listed on
    Testnet »): an active plan, a recommendation open or its trade running, an attempt sent whose outcome is not
    known yet. Unreadable: read them — one public read is cheaper than a page that refuses wrongly."""
    if any(f.get("status") == "active" for f in fiches):
        return True
    try:
        from openinterests.ideas import recommendations as recs
        from openinterests.execution.l4 import registry
        from openinterests.execution.l4.lifecycle import CONSOMMEE, ISSUE
        import os
        if root is not None:
            if recs.open_ones(root, now_ms):
                return True
            for r in recs.read(root):
                kinds = {e.get("kind") for e in recs.events_of(root, r["id"])}
                if "filled" in kinds and "exit" not in kinds:
                    return True
        folder = approval_dir or os.environ.get("OI_APPROVAL_DIR")
        if folder:
            seen = {}
            for l in registry.read(Path(folder) / "intentions.jsonl").get("lines", ()):
                seen.setdefault(l.get("intention_id"), set()).add(l.get("event"))
            if any(CONSOMMEE in ev and ISSUE not in ev for ev in seen.values()):
                return True
    except Exception:                                   # noqa: BLE001
        return True
    return False


def rec_numbers(approval_dir) -> dict:
    """`{recommendation id: [card numbers, in order]}` of every recommendation proposed (approval registry)."""
    import os
    from openinterests.notify import recommendations as rt
    from openinterests.execution.l4 import registry
    from openinterests.simulation.model import signal_number
    folder = approval_dir or os.environ.get("OI_APPROVAL_DIR")
    if not folder:
        return {}
    out = {}
    for l in registry.read(Path(folder) / "intentions.jsonl").get("lines") or ():
        if l.get("event") == "proposée" and rt.is_recommendation(l):
            n = signal_number(l["intention_id"])
            if n:
                out.setdefault(rt.rec_id_of(l), []).append((n, l["intention_id"]))
    return out


def rec_ended(root, approval_dir, now_ms: int, live_ids, label=None) -> list:
    """EVERY RECOMMENDATION ONCE PROPOSED KEEPS A PAGE (Vincent, 2026-10-12: the cards' « Recommendation › »
    links, `rec-<id>.html`, answered 404): one not open any more is a plan of the frozen template, ended — its
    closed trade if it was filled, else « Not taken », with no decision — at its trade's address: the number
    that was filled, else its latest card's."""
    from datetime import datetime, timezone
    from openinterests.ideas import recommendations as recs
    from openinterests.simulation.model import signal_number
    if root is None:
        return []
    numbers, out = rec_numbers(approval_dir), []
    from openinterests.orders import manual
    for r in recs.read(root) + manual.read(root):
        cards = numbers.get(r["id"])
        if not cards or r["id"] in live_ids:
            continue
        ev = recs.events_of(root, r["id"])
        fill = next((e for e in ev if e.get("kind") == "filled"), None)
        #: A MANUAL TRADE NEVER FILLED IS NEVER « NOT TAKEN » (mandate §1.6): it was not a recommendation
        if fill is None and manual.is_manual(r):
            continue
        n, attempt = cards[-1]
        if fill is not None and signal_number(fill.get("intention_id", "")):
            n, attempt = signal_number(fill["intention_id"]), fill["intention_id"]
        f = recs.as_fiche(r, events=ev, attempt=attempt, number=n, now_ms=now_ms, label=label)
        if f["execution"]["state"] == "not entered":
            expired = r["valid_until_ms"] <= now_ms
            at = datetime.fromtimestamp(min(now_ms, r["valid_until_ms"]) / 1000, timezone.utc)
            f = dict(f, status="closed", entry_window=dict(
                f["entry_window"], state="expired" if expired else "ended",
                closed_at=at.strftime("%Y-%m-%dT%H:%M:%S.000Z")))
        out.append(f)
    return out


def rec_href(f, taken) -> str:
    """A recommendation's trade address; a number Momentum's cards also used — before one number source for
    all strategies (#35 and #36, 2026-10-10) — gets its market beside it: `/trade/35-eth`."""
    from . import ui
    n = f["approval"]["number"]
    return ui.trade_href(f["instrument"], n) + (f"-{ui.slug(f['instrument'])}" if n in taken else "")


def rec_addresses(recos, ended, approval_dir, taken=()) -> dict:
    """Each recommendation's former page (`rec-<id>.html`) and each of its card numbers lead to its page."""
    from openinterests.ideas import recommendations as _recs
    from . import ui
    files, numbers = {}, rec_numbers(approval_dir)
    for f in list(recos) + list(ended):
        n = (f.get("approval") or {}).get("number")
        if not n:
            continue
        href = rec_href(f, taken)
        files[_recs.page_name({"id": f["plan_id"]})] = ui.redirect(href)    # the name the cards carry
        for other, _ in numbers.get(f["plan_id"], ()):
            if other != n and other not in taken:
                files.setdefault(ui.file_of(ui.trade_href(f["instrument"], other)), ui.redirect(href))
    return files


def write_now(root, site_dir, *, now_ms: int, approval_dir=None, marks=None, label=None, top=None) -> list:
    """THE PAGES WRITTEN AT ONCE (Vincent, 2026-10-11): Markets and the trade pages of the recommendations just
    proposed, before their lists get their buttons — the minute's render no longer races the card."""
    from . import ui
    from openinterests.app import dashboard
    files = render_live(root, load_fiches(root), rendered_ms=now_ms, marks=marks, approval_dir=approval_dir, label=label,
                        top=top)
    keep = {k: v for k, v in files.items()
            if k == ui.MARKETS_FILE or k.startswith("trade/")}
    dashboard.write_site(keep, site_dir)
    return sorted(keep)


def trader_account(root) -> "str | None":
    """THE ACCOUNT'S PUBLIC ADDRESS, from the trader's state even when stale (it does not change)."""
    from openinterests.execution import trader
    try:
        return json.loads(trader.paths(root)["state"].read_text()).get("account")
    except (OSError, ValueError, AttributeError):
        return None


def _with_trader_account(render):
    """The render's pages name the trader's account in their account menu — for this render only; its capture
    reads share one decompression per day file (`capture.memo`, 2026-10-14)."""
    import functools

    @functools.wraps(render)
    def wrapped(root, *a, **kw):
        from openinterests.market import capture
        from openinterests.app import portfolio_page, ui
        from openinterests.account import files as account_files, profile
        address = trader_account(root)
        #: PORTFOLIO'S HEAD, read once a render (Portfolio mandate rev. 3 §1.2) — none in nobody's render (a fresh
        #: root, no trader: Mainnet's first install, 2026-11-25)
        with ui.account(address, lambda: None if account_files.nobody() else profile.risk_steps(root)), capture.memo(), \
                portfolio_page.scope(root, address, now_ms=kw.get("rendered_ms") or int(time.time() * 1000)):
            return render(root, *a, **kw)
    return wrapped


# -- Portfolio and its Trade journal for a session's account, the minute's renderer (Testnet switch, lot P2) -----
NOT_FOUND = "<!doctype html><title>Not found</title><p>Not found."


def trade_address(root, ident: str, *, address) -> tuple:
    """A TRADE PAGE'S ADDRESS FOR THE REQUEST'S ACCOUNT (`/trade/<n>[-<market>]/`, Testnet switch, lot P2) — `(status,
    page)`: a number is the trader's numbering, the history owner's account's alone — its closed trade on its asset's
    page, History on it (`?trade=<n>`, where a manual trade's address already leads); any other account, or a number its
    records do not name, or name twice: not found, the same answer whether a page exists or not."""
    import re
    from . import portfolio_page as pf, ui
    m = re.fullmatch(r"(\d+)(?:-([a-z0-9-]+))?", ident or "")
    if m and address and str(address).lower() == pf.history_owner(root):
        coins = {c for c, _ms, n, *_x in pf.kept_numbers(root)
                 if n == int(m.group(1)) and m.group(2) in (None, ui.slug(c))}
        if len(coins) == 1:
            return 200, ui.redirect(f"{ui.asset_href(coins.pop())}?trade={int(m.group(1))}")
    return 404, NOT_FOUND


def account_page(root, which: str, *, address, now_ms: int, trading=None, trade: str = "") -> tuple:
    """PORTFOLIO OR ITS TRADE JOURNAL (`which` « portfolio », « journal »), RENDERED NOW FOR THE REQUEST'S ACCOUNT
    (Testnet switch, lot P2; beta Mainnet mandate, amendment 3.3 point 5) — `(status, page)`: its journal reconciled
    first (lot L8, at each visit), its own reads and files (the session names them, `account_files`), its signed trades;
    the trader's records for the history owner's account alone (`portfolio_page.history_owner`), never another's. A
    trade page's address (`which` « trade »): `trade_address`."""
    from openinterests.orders import journal
    from openinterests.execution import network
    from openinterests.app import portfolio_page as pf, trades, ui
    from openinterests.account import profile
    if which == "trade":
        return trade_address(root, trade, address=address)
    if which not in ("portfolio", "journal") or not address:
        return 404, NOT_FOUND
    address = str(address).lower()
    net = trading.net if trading is not None else network.current()
    read = trading._info if trading is not None else None
    if trading is not None:
        try:
            journal.reconcile(root, address, net, now_ms=now_ms, read=read)
        except Exception:                               # noqa: BLE001 — its trades as kept: to reconcile, never a figure
            import logging
            logging.getLogger(__name__).exception("journal not reconciled for %s", address[:10])
    numbers = pf.signed_numbers(pf.signed_trades(root, address, net))
    if address == pf.history_owner(root):
        numbers = pf.kept_numbers(root) + numbers
    with ui.account(address, lambda: profile.risk_steps(root)), \
            pf.scope(root, address, now_ms=now_ms, read=read, state=pf.entries_state(trading, address),
                     history=trading is not None, net=net):
        #: ON EACH BUILDER'S DEX THE ACCOUNT TRADES HERE TOO (lot H3): its positions and orders there read, never loading
        from openinterests.orders import state
        book = trades.book(root, address, dexes=state.State(root, address, net).dexes(), now_ms=now_ms,
                           post=read, funds=True) if which == "portfolio" else None
        held, orders = pf.signed_book(root, address, net, book) if book is not None else ([], ())
        #: THE MINUTE'S RENDERER, NOTHING OF THE TRADER'S FILES (no root): this account's book and records given
        files = trades.pages([], root=None, capture=None, marks={}, account=None, address=address, positions=held,
                             journal=[], orders=orders, held_book=book, numbers_of=numbers, read_ms=now_ms)
    if trading is not None:
        #: THE HISTORY INSIGHTS AT EACH CONNECTION AND VIEW (epic history report, S1): their pass started after the view's
        #: own reads of the fills and the funding — the pass reads them again only past their minute —, never waited for
        trading.insights_soon(address, root)
    return 200, files[pf.file_of("Portfolio" if which == "portfolio" else "Trade journal")]


def _markets_facts(root) -> dict:
    """THE HOURLY FACTS PASS'S LAST DOCUMENT (`strategies.markets_facts`), read as a file — nothing on the order path
    imports the strategies package; {} before any."""
    try:
        return json.loads((Path(root) / "markets-facts.json").read_text())
    except (OSError, ValueError, TypeError):
        return {}


#: THE ORDER NETWORK'S LISTING, read at most hourly (Trade Ideas mandate §5.4): a market Testnet does not trade
LISTING_FILE, LISTING_MS = "trade-ideas/testnet-listing.json", 3_600_000


def _testnet_listing(root, now_ms: int) -> "frozenset | None":
    """The markets Testnet trades — its listing less those it retired —, kept an hour; None when it cannot be read:
    unknown is never « not traded » (`web_decide._traded_here`)."""
    p = Path(root) / LISTING_FILE
    try:
        kept = json.loads(p.read_text())
        if now_ms - int(kept["at_ms"]) < LISTING_MS:
            #: AN UNREAD LISTING IS KEPT TOO, for a few minutes: a slow Testnet never delays every render
            return None if kept["markets"] is None else frozenset(kept["markets"])
    except (OSError, ValueError, TypeError, KeyError):
        pass
    try:
        import urllib.request
        from openinterests.app.market_page import TESTNET_INFO
        req = urllib.request.Request(TESTNET_INFO, data=json.dumps({"type": "meta"}).encode(),
                                     headers={"Content-Type": "application/json"})
        uni = json.load(urllib.request.urlopen(req, timeout=10))["universe"]
        got = sorted(a["name"] for a in uni if not a.get("isDelisted"))
    except Exception:                                   # noqa: BLE001 — unread: unknown, kept 5 minutes
        try:
            _keep_listing(p, {"at_ms": int(now_ms) - LISTING_MS + 300_000, "markets": None})
        except OSError:
            pass
        return None
    _keep_listing(p, {"at_ms": int(now_ms), "markets": got})
    return frozenset(got)


def _keep_listing(p: Path, kept: dict) -> None:
    """WRITTEN WHOLE OR NOT AT ALL (plan A4, lot 2): Ideas reads it while the notifier, its one writer, replaces it."""
    import os
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(kept))
    os.replace(tmp, p)


def trade_ideas(root, now_ms: int, *, listing=_testnet_listing) -> tuple:
    """WHAT MARKETS AND AN ASSET'S PAGE SHOW OF THE IDEAS (Trade Ideas mandate §4.2, §5.1): `(live ideas, active
    strategies {"id", "name", "sub"}, markets the order's network does not trade)` — read here, a renderer, never on the
    order path (§7). Unread: none, never a page left unrendered."""
    from openinterests.ideas import trade_ideas as ideas
    from openinterests.execution import network
    try:
        strategies = ideas.summaries(root)
        book = ideas.load(root)
    except Exception:                                   # noqa: BLE001
        return [], [], frozenset()
    import os
    gone = ideas.taken(root, os.environ.get("OI_APPROVAL_DIR"))
    live = [i for i in ideas.live(book, strategies={x["id"] for x in strategies}) if i["id"] not in gone]
    untraded = frozenset()
    if network.shown():
        got = listing(root, now_ms)
        untraded = frozenset(i["coin"] for i in live if got is not None and i["coin"] not in got)
    return live, strategies, untraded


#: WHAT BECAME OF AN IDEA AN ADDRESS NAMES, NOT LIVE (Strategies › Ideas mandate §5.2)
TAKEN, ENDED, UNKNOWN = "taken", "ended", "unknown"


def idea_fate(root, ident: str, coin: str, approval_dir=None) -> "str | None":
    return requested(root, ident, coin, approval_dir)[0]


def requested(root, ident: str, coin: str, approval_dir=None) -> tuple:
    """AN IDEA THE ADDRESS NAMES, NOT LIVE ON THE ASSET (§5.2): `TAKEN` by a trade — the asset shows the trade —, `ENDED`
    — its stop, its Target, its validity, its strategy off —, or `UNKNOWN`: never shown (judged too late), forgotten
    after 30 days, another market's, no idea at all — « Idea not found ». Unread: None, never a false « not found ».
    `(fate, the idea when ended)`: its « Ended » card says its reason and hour (lot E)."""
    import os
    from openinterests.ideas import trade_ideas as ideas
    try:
        #: THE BOOK READ HERE, NOT BY `ideas.load`, whose unread file is an empty book: absent, no idea at all
        path = Path(root) / ideas.DIR / ideas.FILE
        idea = (json.loads(path.read_text())["ideas"] if path.exists() else {}).get(ident)
        if idea is None or idea.get("coin") != coin or (idea.get("end") or {}).get("reason") == ideas.LATE \
                or not ideas.receivable(idea["close_ms"], idea.get("judged_at_ms") or idea["close_ms"]):
            return UNKNOWN, None
        #: THE SAME REGISTER AS THE LIVE LIST'S (`trade_ideas`)
        gone = ideas.taken(root, approval_dir if approval_dir is not None else os.environ.get("OI_APPROVAL_DIR"))
        if ident in gone:
            return TAKEN, None
        #: ITS STRATEGY ARCHIVED OR DELETED (amendment 3.3; plan A6, lot 4): its ideas leave with it — not found
        from openinterests.app import idea_list
        return (ENDED, end_known(root, idea)) if idea["strategy"] in idea_list.public(root) else (UNKNOWN, None)
    except Exception:                                   # noqa: BLE001 — unread: the page as before, nothing said
        return None, None


def end_known(root, idea: dict) -> dict:
    """AN IDEA NOT LIVE WHOSE BOOK WRITES NO END is its strategy's, switched off before a pass wrote it: « Strategy off »
    at the moment the register says it left service (its last « unobserve » or « deactivate »); unread or never written,
    no hour — never a guessed one (`idea_card.end_of`)."""
    if idea.get("end"):
        return idea
    from datetime import datetime
    from openinterests.ideas import activations
    at = None
    try:
        for e in activations.entries(root):
            if e.get("strategy") == idea["strategy"] and e.get("event") in ("unobserve", "deactivate") and e.get("at"):
                at = int(datetime.fromisoformat(e["at"].replace("Z", "+00:00")).timestamp() * 1000)
    except (OSError, ValueError, TypeError):
        at = None
    return dict(idea, end={"reason": "strategy_off", "at_ms": at})


def live_idea(root, ident) -> "dict | None":
    """THE IDEA `ident` AS THE SERVER HOLDS IT, WHILE IT LIVES (« Copy trade »'s pass, `manual.idea_bound`; Codex
    adversarial review of #1540: the origin a preparation carries is the page's): as the pages list it (`trade_ideas`: an
    active strategy's, not ended, judged in time); None otherwise, and unread. Read here, a renderer: the order path never
    imports the ideas (`tests/test_ideas_judge.py`) — what the record allows is decided in `manual`, on the order path.
    An idea a trade took is still returned: the trade prepared from it may already have taken it (its relay's journal)."""
    from openinterests.ideas import trade_ideas as ideas
    if not isinstance(ident, str) or not ident:
        return None
    try:
        book = ideas.load(root)
        live = ideas.live(book, strategies={x["id"] for x in ideas.summaries(root)})
    except Exception:                                   # noqa: BLE001 — unread: no pass, never a guessed bound
        return None
    return next((i for i in live if i["id"] == ident), None)


def _write_states(root, words: dict, hrefs: dict, plans=None) -> None:
    """`markets-states.json`: what Markets says of each market and the page its row opens — read by the desk's asset
    page (manual trade process, lot 2); written whole, never half."""
    import os
    from openinterests.account.files import MARKET_STATES, mine, nobody
    if root is None or nobody():                        # nobody's render (a fresh root, no trader): no account's file
        return
    p = mine(root) / MARKET_STATES
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text(json.dumps({"words": words, "hrefs": hrefs, "plans": plans or {}}, separators=(",", ":")))
    os.replace(tmp, p)


#: THE COMMON PAGES (plan A3, lot 2): rendered once for everybody, no account's value in them — Markets, Search, the
#: style, the script, the palette's markets (`common_pages`), Ideas and Library (`strategies.playbook.common_files`).
#: The one list: the dashboard serves these to anyone (`scripts/machine/dashboard_server.py`, `PUBLIC`, compared)
COMMON_FILES = ("oi.css", "oi.js", "oi-wallet.js", "lwc.js", ui.MARKETS_FILE, "search.html", "search.json",
                "watchlist/index.html", "watchlist/library/index.html", ui.HOME_FILE)
#: MARKETS' FORMER FILES (until 2026-11-18, Markets at `/markets/` since): its addresses redirect (`dashboard_server`),
#: its files are written no more and are removed (`paper.write_site(owned=)`)
FORMER = ("index.html", "screener.html")


def common_pages(root, *, rendered_ms: int) -> dict:
    """MARKETS, SEARCH, THE STYLE, THE SCRIPT AND THE PALETTE'S MARKETS, FOR NOBODY (plan A3, lot 2): served for no account
    (`account_files.common`: `serving(None)`) whatever the caller names — the product's setting, no position, no chip; the
    account's part put in place by the page (`/api/account/part`)."""
    from openinterests.market import capture
    from openinterests.account import files as account_files
    from openinterests.app import columns
    from openinterests.app import ui
    from openinterests.market import chart
    with account_files.common():
        cap = capture.latest(root, now_ms=rendered_ms)
        bases, extra = columns.bases(root, cap), columns.with_held(_markets_facts(root), root)
        extra = dict(extra or {}, curves=_curves(root, cap, bases))
        got = ui.pages([], capture=cap, now_ms=rendered_ms, held={}, bases=bases,
                       config=columns.default(), extra=extra, common=True)
        got[ui.HOME_FILE] = home(root, cap, bases, extra, now_ms=rendered_ms)
    #: THE CHART'S LIBRARY, everybody's (2026-11-18): a visitor's asset page draws its chart with it — refused to a
    #: visitor, the page's script stopped at « oiTimeframes is not defined », no ticket
    return dict(got, **{chart.LIBRARY_FILE: chart.library()})


def _curves(root, cap, bases) -> dict:
    """MARKETS' CURVES (`columns.curves`), from the captures on disk; not read, none: never a page unrendered."""
    from openinterests.app import columns
    try:
        return columns.curves(root, cap, bases)
    except Exception:                                   # noqa: BLE001
        import logging
        logging.getLogger(__name__).exception("markets' curves not read")
        return {}


def home(root, cap, bases, extra, *, now_ms: int) -> str:
    """THE HOME (framings 107 and 109, `app/home_page.py`), nobody's, from what the common pass holds: the open interest's
    last hours (`home_oi.window`, the capture's files), the scan's record (`home_page.trending`), Markets' facts at the
    minute and the marks kept for the curves (`_curves` ran before); the account's part put in place by the page. A capture
    late or absent gives no live figure: their places blurred, « Data delayed » said once; what was spotted stays, dated.
    Market Outlook and Trade Signals no longer on it (Vincent, 2026-12-09: « Oui, tout retirer »): their bricks still run,
    nothing here reads them."""
    from openinterests.app import columns, home_page
    from openinterests.market import home_oi, kept_series
    late = columns.is_stale(cap, now_ms) or not cap
    win, change, oi_late, table, lines = {}, None, False, {}, {}
    trend = home_page.trending(root)
    try:
        table = columns.facts(cap, bases, extra, now_ms=now_ms) if cap else {}
        lines = home_page.trend_lines(trend, cap, kept_series.kept_marks(root)) if cap and trend else {}
    except Exception:                                   # noqa: BLE001 — the block says « Data delayed », or draws no curve
        import logging
        logging.getLogger(__name__).exception("home facts not read")
    try:
        win = home_oi.window(root, "24H")
        #: THE STRIP'S OWN AGE: its sums come from a file of their own, which can stop while the capture goes on
        oi_late = bool(win) and columns.is_stale({"t_ms": win["t"][-1]}, now_ms)
        change = home_page.total_change(cap, (bases or {}).get("24h"))
    except Exception:                                   # noqa: BLE001 — unread: « N/A », never a page unrendered
        import logging
        logging.getLogger(__name__).exception("home open interest not read")
    return home_page.page(win, table, late=late, change=change, oi_late=oi_late, trend=trend, lines=lines,
                          at_ms=int((cap or {}).get("t_ms") or (trend or {}).get("written_ms") or 0))


def outlook_doc(root) -> "dict | None":
    """THE INTERPRETATION BRICK'S DOCUMENT, by its own reader (`market.interpretation.load`: `market-outlook.json`, its
    schema checked); None absent, torn or of another schema — the Outlook then says « Not read », never a word guessed."""
    from openinterests.market import interpretation
    return interpretation.load(root)


def signed_taken(root) -> set:
    """THE IDEAS A SIGNED ACCOUNT'S OWN ENTRIES CAME FROM, never a trader's manual record: each entry its relay placed
    (`orders.state`: what it opened and journaled, its idea carried from the ticket's « Use this plan ») and each one its
    journal keeps (`orders.journal.trades`, durable — the relay keeps its latest entries only: Codex's review of
    4addba96). An entry takes its idea — while its order or its position lives, and after —; one its journal judged never
    filled gives it back, as a trader's order ended without a fill does. Unknown is never « not filled »."""
    from openinterests.orders import journal, state
    from openinterests.account import files as account_files
    from openinterests.execution import network
    who, net = account_files.named(), network.current()
    entries, _live = state.State(root, who, net).journaled()
    try:
        kept = journal.trades(root, who, net)
    except (OSError, ValueError):
        kept = {}
    out = set()
    for k in entries.keys() | kept.keys():
        t = {**entries.get(k, {}), **kept.get(k, {})}
        if isinstance(t.get("idea"), str) and t["idea"] and t.get("status") != journal.NOT_FILLED:
            out.add(t["idea"])
    return out


def account_part(root, approval_dir) -> dict:
    """THE ACCOUNT'S PART OF A COMMON PAGE (plan A3, lot 1), for the account the request names: the chip and its menu as
    every page draws them, the risk steps set, Markets' setting with what Markets says of each market and its page, the
    ideas taken, the strategies it follows and those it owns — all of them: Ideas and Library keep those they list — read
    by the readers the minute's render and the store answer by, from the account's files, never from the network; nothing
    of the strategies package (`tests/test_strategies_guard.py`: the store's files read as files, `idea_list`)."""
    from openinterests.ideas import trade_ideas as ideas
    from openinterests.account import files as account_files, profile
    from openinterests.app import columns, idea_list
    from openinterests.execution import network
    from openinterests.app import ui
    path = account_files.mine(root) / account_files.MARKET_STATES          # no account named: refused, never « none »
    try:
        #: A SIGNED SESSION'S MARKETS ARE NONE OF THE TRADER'S RENDER (`account_files.signs`), as any beta account's
        kept = {} if account_files.signs(root) else json.loads(path.read_text())
    except (OSError, ValueError):
        kept = {}
    kept = kept if isinstance(kept, dict) else {}
    with ui.account(account_files.named(), lambda: profile.risk_steps(root)):
        chip, steps = ui.account_chip(network.shown()), ui.RISK_STEPS
    from openinterests.account import request
    return {"account": account_files.named().lower(), "chip": chip, "steps": steps,
            #: A SESSION'S PAGE LISTENS TO ITS WALLET (plan A5, lot L2): « session » mode only, never the Testnet's single
            "session": request.mode() == request.SESSION,
            "markets": {"config": columns.load(root), "states": dict(kept.get("words") or {}),
                        "hrefs": dict(kept.get("hrefs") or {})},
            "ideas": {"taken": sorted(ideas.taken(root, approval_dir))},
            "strategies": {"followed": sorted(idea_list.following(root)),
                           "mine": idea_list.owned(root)}}


@_with_trader_account
def render_live(root, fiches, *, rendered_ms: int, marks=None, approval_dir=None, label=None,
                strategy_dexes=None, top=None, read_book=None) -> dict:
    """Every minute, the pages whose state moves: the plans' pages, the
    Screener and the latest detection's page — the Testnet trades and the
    marks included (they were lost every minute before, 2026-10-04) — and
    the page that pairs a phone for decisions."""
    from openinterests.market import capture
    from openinterests.market import chart
    from openinterests.execution import trader
    from openinterests.app import profile_page, ui, web
    #: THE ACCOUNT'S PUBLIC ADDRESS, from the trader's state even when stale (it does
    #: not change): the leverage's denominator, the fills' owner, and the account menu of every page.
    try:
        state = json.loads(trader.paths(root)["state"].read_text())
    except (OSError, ValueError):
        state = {}
    files = {"pair.html": web.pair_page(rendered_ms)}
    #: PROFILE › CAPITAL AND RISK (capital profile mandate, lot 1): display only — an account's, none in nobody's render (a
    #: fresh root, no trader: Mainnet's first install, 2026-11-25), each account's served at its request
    from openinterests.account import files as account_files
    try:
        if not account_files.nobody():
            files.update(profile_page.render(root, address=state.get("account"), strategy_dexes=strategy_dexes,
                                             now_ms=rendered_ms))
    except Exception:                                   # noqa: BLE001 — the other pages never depend on it
        import logging
        logging.getLogger(__name__).exception("profile page not rendered")
    for f in fiches:
        files[f"plan-{f['plan_id']}.html"] = render_plan(f, rendered_ms=rendered_ms, root=root,
                                                         marks=marks)
    #: THE LATEST DETECTION'S PAGE LEADS TO MARKETS — `screener.html` is no page any more (Markets at `/markets/`,
    #: 2026-11-18; the common pass wrote Markets over it since lot 2): its address redirects (`dashboard_server`)
    scans = [r for r in load_scans(root) if r.get("rules_version") == 3]
    if scans:
        r = max(scans, key=lambda x: x["decision_ms"])
        files[f"scan-{r['scan_id']}.html"] = SCREENER_OF_TODAY
    #: THE FROZEN UX (2026-10-05): the Screener is the home page, Positions moves
    #: to its own address, the search lists the strategy's markets.
    scans_v3 = [r for r in load_scans(root) if r.get("rules_version") == 3]
    recos = rec_fiches(root, approval_dir, rendered_ms, label)
    #: THE WAITS (M3, lot P4): their pages, and their trades once filled — never a row of Markets
    waits = wait_fiches(root, approval_dir, rendered_ms, label)
    #: ONE MARKETS, ONE POSITIONS: a recommendation is a row and a position like a Momentum plan; a FORMER plan
    #: is never a plan to decide any more (execution mandate, decision 1: its structure, still valid, is a
    #: recommendation) — only its trade, if one runs (Vincent, 2026-10-11: BRENTOIL three times)
    former = [f for f in fiches if not ui.is_candidate(f, rendered_ms)]
    from openinterests.app import market_page as market
    #: THE ACCOUNT AS HYPERLIQUID STATES IT (2026-10-06): its value, and each
    #: position's size, entry, leverage, margin and result — a trade's page shows them.
    acct = market.account_state(state.get("account"))
    account = acct["value"] if acct else None
    #: MARKETS LISTS THE PLANS TRADABLE NOW (Vincent, 2026-10-13): none on a market in position — the account's
    #: own positions too
    from openinterests.app import columns
    from openinterests.orders import manual
    #: WHAT MARKETS SAYS OF EACH MARKET, for the asset's page the desk renders on demand (lot 2)
    words, hrefs_ = ui.market_states(former + recos, held=acct["positions"] if acct else {})
    #: THE STRATEGY'S TRADE EACH MARKET HOLDS — a plan to decide, its order, its position — for its asset's page
    plans = {f["instrument"]: f["plan_id"] for f in former + recos + waits if f.get("origin") != "manual"
             and (ui.is_open(f) or ui.is_candidate(f, rendered_ms) or f.get("limit_order") or f.get("wait"))}
    _write_states(root, words, hrefs_, plans)
    #: MARKETS AND SEARCH ARE EVERYBODY'S (plan A3, lot 2): the common pass, the account's part asked by the page
    files.update(common_pages(root, rendered_ms=rendered_ms))
    #: THE MARKET VIEWS (frozen UX): every plan's page and every market's.
    latest = capture.latest(root, now_ms=rendered_ms)
    from openinterests.account import profile
    #: A PLAN'S BLOCK STATES THE RISK ITS ORDER WOULD TAKE, from the profile read now (Vincent, 2026-10-12)
    #: A RECOMMENDATION'S TOP (2026-10-13): its Signal, alerts and spot values, computed by the caller's `top`
    #: (outside the order path); a failure leaves the page without them, never unrendered
    ended = rec_ended(root, approval_dir, rendered_ms, {f["plan_id"] for f in recos}, label)
    try:
        tops = top(root, recos + waits + ended, now_ms=rendered_ms, capture=latest,
                   positions=sorted(acct["positions"]) if acct else ()) if top else {}
    except Exception:                                   # noqa: BLE001
        import logging
        logging.getLogger(__name__).exception("trade page tops not computed")
        tops = {}
    files.update(market.pages(
        #: A MANUAL TRADE HAS NO PLAN PAGE: its page is its asset's, rendered on demand (§0quinquies.7)
        [profile.attach(root, f) for f in former + recos + waits if f.get("origin") != "manual"], root=root,
        capture=latest, marks=marks or {},
        tops=tops, funding_rates=funding_rates(root, fiches + recos, rendered_ms),
        scan=max(scans_v3, key=lambda x: x["decision_ms"]) if scans_v3 else None, now_ms=rendered_ms,
        account=account, numbers=card_numbers(approval_dir), held=acct["positions"] if acct else {}))
    #: POSITIONS, JOURNAL, PERFORMANCE, TRADES AND ORDERS (frozen UX, boards 03 to 06). POSITIONS LISTS EVERY OPEN
    #: POSITION, a recommendation's as a plan's — one source (2026-10-13: it listed the Momentum plans alone); THE
    #: JOURNAL AND PERFORMANCE EVERY TRADE, the recommendations ended included (2026-10-13: the same family)
    from . import trades
    taken = set(card_numbers(approval_dir))
    #: A RECOMMENDATION NUMBERED AS AN EARLIER MOMENTUM CARD keeps its own address (`rec_href`) everywhere
    ended = [dict(f, href=rec_href(f, taken)) if f["approval"]["number"] in taken else f for f in ended]
    held_waits = [f for f in waits if ui.is_open(f)]
    #: POSITIONS › ORDERS (M3, lot P4): the prepared entries authorised and not ended, read as their pages read them
    import os
    from openinterests.orders import prepared
    try:
        orders = prepared.orders(root, approval_dir or os.environ.get("OI_APPROVAL_DIR"), recos + waits)
    except Exception:                                   # noqa: BLE001 — Positions never depends on it
        import logging
        logging.getLogger(__name__).exception("orders not read")
        orders = []
    files.update(trades.pages(fiches + recos + held_waits, root=root, capture=latest, marks=marks or {},
                              account=account, address=state.get("account"), positions=fiches + recos + held_waits,
                              journal=fiches + recos + held_waits + ended, read_book=read_book, read_ms=rendered_ms,
                              orders=orders))
    #: THE RECOMMENDATIONS ENDED keep their trade's page and their orders' former addresses — only those: the
    #: lists above already hold them
    done = trades.pages(ended, root=root, capture=latest, marks=marks or {}, account=account,
                        address=state.get("account"), tops=tops, keep_nets=False)
    for k, v in done.items():
        if k.startswith(("trade/", "order-")):
            files.setdefault(k, v)
    for k, v in rec_addresses(recos, ended, approval_dir, taken).items():
        files.setdefault(k, v)
    #: THE PLAN'S FORMER JOURNAL PAGE — Telegram's « View position » until
    #: 2026-10-06 — leads to its trade.
    for f in fiches:
        files[f"fiche-{f['plan_id']}.html"] = ui.redirect(ui.page_href(f) or "/" + ui.MARKETS)
    #: A MANUAL TRADE'S PAGE IS ITS ASSET'S (manual trade process mandate, revision 6, §0quinquies.7): its trade's
    #: address — Positions', the Journal's — leads there, its History on that trade
    for f in recos + ended:
        n = (f.get("approval") or {}).get("number")
        if f.get("origin") == "manual" and n and ui.page_href(f):
            files[ui.file_of(ui.page_href(f))] = ui.redirect(f"{ui.asset_href(f['instrument'])}?trade={int(n)}")
    return files


def funding_rates(root, fiches, now_ms: int) -> "dict | None":
    """WHAT THE ORDER CARD'S FUNDING ROW READS, once per render (swing product mandate, lot 4): the funding rates on
    Testnet of the markets to decide. Any failure: None, the card without its row — never a zero."""
    from openinterests.orders import funding as order_funding
    from openinterests.app import ui
    try:
        deciding = [f["instrument"] for f in fiches if ui.is_candidate(f, now_ms) and ":" not in f["instrument"]]
        return order_funding.rates(root, deciding, now_ms=now_ms)
    except Exception:                                   # noqa: BLE001
        import logging
        logging.getLogger(__name__).exception("funding rates not read")
        return None


def card_numbers(approval_dir) -> dict:
    """`{card number: plan_id}` of every Momentum proposal in the approval
    registry (`OI_APPROVAL_DIR` when not given); empty when unread."""
    import os
    from openinterests.execution.l4 import registry
    from openinterests.simulation.model import signal_number
    from openinterests.execution import plan_intention as intention
    from openinterests.notify import momentum_texts as tg
    folder = approval_dir or os.environ.get("OI_APPROVAL_DIR")
    if not folder:
        return {}
    got = registry.read(Path(folder) / "intentions.jsonl")
    out = {}
    for l in got.get("lines") or ():
        if l.get("event") == "proposée" and l.get("strategy_id") == tg.STRATEGY_ID:
            n = signal_number(l["intention_id"])
            if n:
                out[n] = intention.plan_id_of(l)
    return out


# -- the plans (mandate §3, §5, §7) --------------------------------------------------

#: THE ROOT the dashboard and the admin read, when it exists on this machine.
DEFAULT_ROOT = Path("/var/lib/openinterests/momentum-breakout")

#: Contracts whose TradingView chart was found absent at a real-screen check
#: (mandate §3bis): coin → reason. Versioned here; empty until one is found.
NO_TRADINGVIEW: dict = {}

WIDGET_JS = "https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js"
ADMIN_URL = "http://127.0.0.1:8788"


def momentum_root(environ, *, default=None) -> "Path | None":
    """`OI_MOMENTUM_DIR` when set, else `default` (the module's): the
    directory if it exists, None otherwise — its absence changes nothing."""
    chosen = environ.get("OI_MOMENTUM_DIR") or (default if default is not None
                                                else DEFAULT_ROOT)
    path = Path(chosen)
    return path if path.is_dir() else None


def load_fiches(root) -> list:
    """Every conforming fiche under `root`; a file that does not read or
    conform is left out, never allowed to break a page."""
    from openinterests.orders import record
    out = []
    folder = Path(root) / "plans"
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            fiche = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(fiche, dict) and not record.validate(fiche):
            out.append(fiche)
    return out


def at(iso_text) -> str:
    from openinterests.orders import record
    return paris(record.ms(iso_text))


def usd(x) -> str:
    v = _d(x)
    return f"${v:,.0f}" if v == v.to_integral_value() else f"${v:,.2f}"


def r_text(x) -> str:
    return f"{_d(x):+.2f} R"


#: THE RISK AT THE STOP IS NOT A MAXIMUM NET LOSS (Vincent, 2026-09-29): fees,
#: funding and a price gap through the stop come on top of it.
BEFORE_FEES = "before fees, funding and gaps"


def risk_line(f) -> str:
    """The plan's 1R as a share of the allocated capital, read with the plan (Vincent, 2026-10-13)."""
    from openinterests.account.profile import share_text
    return f"{share_text(f, f['risk_ref_usd'])} · 1R {usd(f['risk_ref_usd'])}, {BEFORE_FEES}"


def _plus_2r_event(f):
    return next((e for e in f["events"] if e["kind"] == "plus_2r"), None)


def _link(href, text) -> str:
    return (f'<a style="display:inline;text-decoration:underline" href="{h(href)}">'
            f'{h(text)}</a>')


def _widget(coin: str) -> str:
    """The OFFICIAL TradingView widget on the exact Hyperliquid perpetual; the
    plan's levels are not drawn on it (no capability verified)."""
    if not on_tradingview(coin):
        return ('<p class="note">No TradingView chart for this contract: TradingView lists '
                'no contract of this Hyperliquid market.</p>')
    if coin in NO_TRADINGVIEW:
        return (f'<p class="note">No TradingView chart for this contract · '
                f'{h(NO_TRADINGVIEW[coin])}.</p>')
    symbol = json.dumps(f"HYPERLIQUID:{coin.upper()}USDC.P")
    return f"""<div style="padding:4px 20px 0">
<div class="chips" style="padding:0 0 8px"><button type="button" class="on" data-iv="D">Daily</button>
<button type="button" data-iv="240">4 h</button></div>
<div class="tradingview-widget-container" id="tvw" style="height:420px;width:100%"></div></div>
<script>(function(){{var box=document.getElementById('tvw');
function show(iv){{box.innerHTML='<div class="tradingview-widget-container__widget" style="height:100%;width:100%"></div>';
var s=document.createElement('script');s.src={json.dumps(WIDGET_JS)};s.async=true;
s.text=JSON.stringify({{symbol:{symbol},interval:iv,timezone:"Europe/Paris",theme:"dark",
style:"1",locale:"en",width:"100%",height:420,hide_side_toolbar:true,allow_symbol_change:false,
backgroundColor:"#0B0C0E"}});box.appendChild(s);}}
document.querySelectorAll('[data-iv]').forEach(function(b){{b.addEventListener('click',function(){{
document.querySelectorAll('[data-iv]').forEach(function(x){{x.classList.remove('on')}});
b.classList.add('on');show(b.dataset.iv);}});}});show("D");}})();</script>
<p class="note">Entry, stop and +2R are in the plan above; they are not drawn on the chart.</p>
{_row(chart_url(coin), '<span class="name">Open on TradingView</span>', "", "HYPERLIQUID:" + coin.upper() + "USDC.P")}"""


def _on_day(iso_text) -> str:
    return datetime.strptime(iso_text[:10], "%Y-%m-%d").strftime("%-d %b %Y")


def _projected_row(p, entry) -> str:
    """The two extensions of the 20-day base, shown as levels to come only
    when they lie above the entry (Vincent, 2026-10-01)."""
    if not p:
        return kv("Projected", "no reliable technical objective")
    names = (("x1", "1.0"), ("x1618", "1.618"))
    ahead = [f'{p[k]} (× {m})' for k, m in names if _d(p[k]) > _d(entry)]
    under = [f'{p[k]} (× {m})' for k, m in names if _d(p[k]) <= _d(entry)]
    if not ahead:
        return kv("Projected", f'none ahead — the 20-day-base extensions {under[0]} and '
                               f'{under[1]} are already under the entry')
    text = " · ".join(ahead)
    if under:
        text += f' — {under[0]} is already under the entry'
    return kv("Projected ahead · 20-day base", text)


#: A level this close to the entry is said to be « very close » (a display
#: convention, not a selection: Vincent, 2026-10-01).
VERY_CLOSE_R = Decimal("0.5")


def _in_r(price, f) -> Decimal:
    entry, stop = _d(f["entry"]["price"]), _d(f["initial_stop"])
    return (_d(price) - entry) / (entry - stop)


def _r_text(price, f) -> str:
    r = _in_r(price, f)
    return f'{"+" if r >= 0 else "−"}{abs(r).quantize(Decimal("0.1"))} R'


def _first_projected_ahead(p, f) -> str:
    if not p:
        return kv("First projected level ahead", "none — no reliable technical objective")
    for key, m in (("x1", "1.0"), ("x1618", "1.618")):
        if _d(p[key]) > _d(f["entry"]["price"]):
            return kv("First projected level ahead",
                      f'{p[key]} · 20-day base × {m} · {_r_text(p[key], f)}')
    return kv("First projected level ahead", "none — both 20-day-base extensions are under the entry")


def _technical_levels(f) -> str:
    """Indicative levels, read factually (Vincent, 2026-10-01): the next level
    observed above the entry, its distance in R and its source, « very close »
    when under 0.5 R; in price discovery, apart, the first projected level
    ahead or its absence; every other level in the detail. None of them is
    called the best or the main one, and nothing is sold at any of them."""
    title = '<div class="group">Technical levels — indicative, nothing is sold there</div>'
    lv = f.get("levels")
    if not lv:
        return title + kv("Technical levels", "not available — the Daily history could not be read")
    above, below = plan_levels.around(lv, f["entry"]["price"])
    p = lv["projected"]
    rows = [title]
    if above:
        nxt = above[0]
        text = (f'{nxt["price"]} · {nxt["kind"]} · {_on_day(nxt["at"])} · Hyperliquid · '
                f'{_r_text(nxt["price"], f)}')
        if _in_r(nxt["price"], f) < VERY_CLOSE_R:
            text += " · very close to the entry"
        rows.append(kv("Next observed level above", text))
    else:
        rows.append(kv("Next observed level above",
                       f'none — price discovery on Hyperliquid ({lv["history_days"]} days of '
                       f'history since {_on_day(lv["history_from"])})'))
        rows.append(_first_projected_ahead(p, f))
    detail = [kv(x["kind"][:1].upper() + x["kind"][1:],
                 f'{x["price"]} · {_on_day(x["at"])} · {_r_text(x["price"], f)}')
              for x in above + below]
    detail.append(_projected_row(p, f["entry"]["price"]))
    note = (f'Observed on the Hyperliquid contract\'s Daily candles ({lv["history_days"]} days'
            f' since {_on_day(lv["history_from"])}): ISO weeks from Monday 00:00 UTC, '
            f'calendar months UTC; a weekly swing is a week\'s high or low beyond the two '
            f'weeks before and after it, confirmed two weeks later. Distances in R from the '
            f'entry to the plan\'s stop.')
    if p:
        note += (f' The projection extends the 20-day base before the breakout, '
                 f'{p["low"]} ({_on_day(p["low_at"])}) to {p["high"]} ({_on_day(p["high_at"])}).')
    note += ' Indicative only: no rule, exit or sale depends on these levels.'
    detail.append(f'<p class="note">{h(note)}</p>')
    rows.append(_fold("All technical levels", f"{len(above) + len(below)}", "".join(detail)))
    return "".join(rows)


def _entry_rows(f) -> list:
    """Rules v3: the structure known before the move, the conditional entry
    with its zone (a convention) and its state, closed for good or not."""
    s, w = f["signal"], f["entry_window"]
    closed = {"invalidated": "the price reached the stop",
              "target reached": "the Target was reached",
              "expired before entry": "expired before any entry",
              "withdrawn": "withdrawn, issued under a superseded rule"}
    if w["state"] == "waiting":
        state = "waiting for a price at or under the buy limit"
    elif w["state"] == "triggered":
        state = f"reference entered {at(w['triggered_at'])} at {w['triggered_price']}"
    else:
        state = f"closed for good {at(w['closed_at'])}: {closed[w['state']]}"
    return [kv("Structure (4h)", f'pivot high {_px(f, s["entry"])} ({at(s["entry_at"])}) · higher '
                                 f'low {_px(f, s["low"])} ({at(s["low_at"])}) · leg low '
                                 f'{_px(f, s["origin"])} ({at(s["origin_at"])})'),
            kv("Entry", f'limit order at Confirm, at {_px(f, w["max_price"])} at most (buy limit: '
                        f'{w["max_basis"]}) · pivot {_px(f, w["level"])}, no crossing required'),
            kv("Entry state", state)]


def _px(f, x) -> str:
    """A price on a rules-v3 plan's page as on its card: the plan's precision,
    thousands separated, never « .0 »."""
    from openinterests.notify import momentum_texts as tg
    return tg.price_text(x, tg.plan_decimals(f))


def _target_rows(f, fill=None) -> list:
    """Rules v3: the Target — price, the level it is, its date, and the
    plan's RR (`targets.plan_rr`: from the reference price, or from the fill
    once there is one); a third is sold there, recommended. Its sale once it
    happened. The obstacles in R from the same price."""
    t = f.get("target")
    if not t:
        return []
    from openinterests.ideas import targets
    rr = targets.plan_rr(f)
    what = (f'{_px(f, t["price"])} · {t["kind"]}, {_on_day(t["level_at"])} · RR {rr["rr"]} '
            f'from {targets.RR_FROM[rr["basis"]]} {_px(f, rr["price"])}')
    rows = [kv("Target", what + " · sell all there")]
    fees = targets.fees_r(t, rr["price"], f["initial_stop"],
                          f["reference_fee"]["taker_rate"])
    rows.append(kv("Fees to the Target", f"≈ {fees}R (taker in and out, estimated)"))
    for o in t.get("obstacles", []):
        rows.append(kv("Obstacle" if o["price"] != t["price"] else "Target level",
                       f'{_px(f, o["price"])} · {o["kind"]}, {_on_day(o["at"])} · '
                       f'+{targets.rr(o["price"], rr["price"], f["initial_stop"])}R · '
                       f'{o["why"]}'))
    if t["anchors"]:
        a = t["anchors"]
        rows.append(kv("Fibonacci anchors", f'A {a["a"]} ({_on_day(a["a_at"])}) · B {a["b"]} '
                                            f'({_on_day(a["b_at"])}) · C {a["c"]} ({_on_day(a["c_at"])})'))
    sale = f["result"].get("target_sale")
    if sale:
        rows.append(kv("Target reached", f'{at(sale["at"])} at {sale["price"]} · a third sold '
                                         f'in the reference outcome'))
    return rows


def _running_rows(f, which: str, label: str) -> list:
    run = (f.get("running") or {}).get(which)
    if not run:
        return []
    days, rest = divmod(run["held_s"], 86400)
    held = f"{days} d {rest // 3600} h" if days else f"{rest // 3600} h {rest % 3600 // 60} min"
    funding = f'{usd(run["funding_usd"])} over {run["funding_hours"]} h'
    if run["missing_hours"]:
        funding += f' · {run["missing_hours"]} h not read yet'
    return [kv(f"{label} held", f'{held} · as of {at(run["as_of"])}'),
            kv(f"{label} funding so far", funding)]


def _criteria_rows(f) -> str:
    """Rules v3: the criteria in their four groups, with useful rounded
    numbers (Vincent, 2026-10-02: the card decides, the plan's page holds the
    detail); rules v2: each filter against its rule, as before."""
    if f.get("entry_window") is None:
        return "".join(kv(x["name"], f'{x["value"]} · {x["rule"]}') for x in f["filters"])
    from openinterests.ideas import facts
    return "".join(kv(group, values) for group, _, values in
                   (line.partition(": ") for line in facts.criteria(f)))


def _share(f, root) -> str:
    """The plan's 1R as a share of the allocated capital in the profile under `root` (Vincent, 2026-10-13)."""
    from openinterests.account import profile
    return profile.share_text(profile.attach(root, f) if root is not None else f, f["risk_ref_usd"])


def render_plan(f, *, rendered_ms: int, root=None, marks=None) -> str:
    """The plan's detail, reached from the Screener (mandate §7). Rules v3:
    the chart-first page of the AAVE journey (`web.plan_page`, Vincent
    2026-10-04); rules v2: its state, the plan on one axis, its levels, the
    official chart, then the criteria and the size one touch away."""
    coin = f["instrument"]
    if f.get("entry_window") and f.get("target"):
        from openinterests.market import chart
        from openinterests.orders import record
        from openinterests.app import web
        mark, network = (marks or {}).get(coin), None
        if root is not None and f["execution"]["state"] != "declared":
            #: BEFORE THE TRADE, THE PLAN'S OWN PRICE — Mainnet's, from the follow; its network is never shown
            #: (Vincent, 2026-11-22: « On n'affiche jamais "Mainnet" dans le produit »); Testnet's own price is said
            #: in the decision panel when it refuses (BRENTOIL, 2026-10-04).
            got = record.current_mark(root, coin, now_ms=rendered_ms)
            if got is not None:
                mark, network = Decimal(str(got[0])), "Mainnet"
        return web.plan_page(f, rendered_ms=rendered_ms,
                             candles=chart.load_candles(root, coin) if root else (),
                             mark=mark, network=network)
    trailing = f["trailing"]
    plus = _plus_2r_event(f)
    body = [
        UI, '<a class="back sec" href="markets/">‹ Markets</a>',
        f'<div class="state"><b>PLAN · #{f["rank"]}</b>{_state_pill(f)}</div>',
        f'<div class="hero" style="padding-bottom:4px"><h1>{h(coin)} <span class="sec" '
        f'style="font-size:18px">LONG</span></h1></div>',
        f'<div style="padding:0 20px 18px">{levels(f["initial_stop"], f["entry"]["price"], f["activation_2r_price"])}</div>',
        *(_entry_rows(f) if f.get("entry_window") else [kv("Entry", f["entry"]["price"])]),
        kv("Stop", f["initial_stop"]),
        kv("Risk at stop", f'{_share(f, root)} · 1R {usd(f["risk_ref_usd"])}'),
        f'<p class="note" style="padding-top:0">The risk at the stop is {BEFORE_FEES}: not a maximum '
        f'net loss.</p>',
        *_target_rows(f),
        kv("+2R", f'{f["activation_2r_price"]} · '
                  + (f'reached {at(plus["at"])}' if plus else "trailing starts there")),
        kv("Trailing", f'active · {trailing["level"]}' if trailing["active"] else "not active"),
        kv("Valid until", at(f["signal_expires_at"])),
        *_testnet_rows(f),
        _technical_levels(f),
        '<div class="group">Chart</div>',
        _widget(coin),
        _fold("Criteria and sources", f'{len(f["filters"])} ✓', _criteria_rows(f)
            + f'<p class="note">Read at {h(at(f["scan_at"]))} from Hyperliquid · {h(version_of(f))}.</p>'),
        _fold("Size and time limit", h(f'{f["size_ref"]} {coin}'),
              kv("Size", f'{f["size_ref"]} {coin}')
              + kv("Time limit", at(f["time_limit_at"]) if f["time_limit_at"]
                   else "none — the stop or the trailing stop ends it")),
        _row("fiche-" + f["plan_id"] + ".html", '<span class="name">Outcome in the Journal</span>',
             "", "the plan's reference outcome and your trade"),
        '<div class="tail"></div>']
    return shell(f"{coin} plan", "".join(body), rendered_ms)


def _testnet_rows(f) -> list:
    """WHAT TESTNET DID for this plan (Vincent, 2026-10-02): the order, its
    fill, the end and each message's delivery — Testnet prices and fills,
    apart from the plan's Mainnet levels above."""
    t = f.get("testnet_trade")
    if not t:
        return []
    #: NO NOTE NAMING MAINNET (Vincent, 2026-11-22: « On n'affiche jamais "Mainnet" dans le produit »)
    rows = ['<div class="group">Testnet trade</div>']
    if t["no_trade"]:
        rows.append(kv("Order", "none sent — " + t["no_trade"]))
    if t["sent_ms"]:
        rows.append(kv("Order", f"limit IOC sent {paris(t['sent_ms'])}"))
        e = t["entry"]
        rows.append(kv("Fill", f"{e['filled']} at {e['avg']} · {paris(e['at_ms'])}" if e
                       else "none read yet"))
    if t["closed"]:
        c = t["closed"]
        rows.append(kv("End", c["outcome"] + (f" · {usd(c['pnl_usd'])}" if c.get("pnl_usd")
                                              else "") + (f" · {c['r']}R" if c.get("r") else "")))
    odd = {k: v for k, v in t["deliveries"].items() if v != "sent"}
    rows.append(kv("Messages", "all delivered" if not odd else " · ".join(
        f"{k}: {v}" for k, v in sorted(odd.items()))))
    return rows


# -- the plans in the Journal ----------------------------------------------------------

def journal_kind(f) -> str:
    """The Journal's chip: `waiting`, `approved` (All only), `taken`, `untaken`."""
    choice = f["decision"]["choice"]
    if choice == "pending":
        return "waiting"
    if choice == "approved":
        return "taken" if f["execution"]["state"] == "declared" else "approved"
    return "untaken"


def _result_value(res) -> tuple:
    """(text, css class) of an outcome — never a final R before it is final."""
    if res is None or res["state"] == "open":
        return "running", "neu"
    if res["state"] in ("incomplete", "provisional"):
        return res["state"], "warn"
    v = _d(res["final_r_net"])
    return r_text(v), "pos" if v > 0 else "neg" if v < 0 else "neu"


#: A TESTNET TRADE HAS NO MEASURED RESULT (Vincent, 2026-09-30): the follow
#: reads Mainnet prices; no R is shown for it, not even as an estimate.
NOT_MEASURED = "Testnet result not measured"


def journal_row(f) -> str:
    from openinterests.orders import record
    kind = journal_kind(f)
    if kind == "taken" and not record.measured(f):
        value, cls = "—", "neu"
        state = "Traded · " + record.venue_shown(f["execution"]["declared"]["venue"])
        below = NOT_MEASURED
    elif kind == "taken":
        value, cls = _result_value(f["trade_result"])
        state = "Traded · " + (f["trade_result"]["state"] if f["trade_result"] else "open")
        below = "your trade"
    elif kind == "untaken":
        value, cls = _result_value(f["result"])
        state, below = f["decision"]["choice"].capitalize(), "reference"
    else:
        value, cls = "—", "neu"
        state = "To approve" if kind == "waiting" else "Approved · execution not entered"
        below = "decide in Telegram" if kind == "waiting" else "execution not entered"
    return (f'<a class="item" href="fiche-{h(f["plan_id"])}.html" data-kind="{kind}">'
            f'<div class="row"><span><span class="name">{h(f["instrument"])} LONG</span>'
            f'<span class="sec" style="display:block;margin-top:3px">{h(state)} · '
            f'Momentum Breakout</span></span><span class="grow"></span>'
            f'<span class="right"><span class="v small {cls}">{h(value)}</span>'
            f'<span class="sec" style="display:block">{h(below)}</span></span>'
            f'{dashboard.CHEVRON}</div></a>')


def incomplete_count(fiches) -> int:
    return len([f for f in fiches if f["result"]["state"] == "incomplete"])


def _outcome_lines(res) -> list:
    if res is None:
        return []
    lines = []
    if res["state"] == "incomplete":
        lines.append(f'Incomplete since {at(res["incomplete_from"])}: '
                     f'{res["incomplete_reason"]}. No final R.')
    elif res["state"] == "provisional":
        lines.append("Provisional: not final until every fee and funding hour is in.")
    elif res["state"] == "final":
        lines.append("Final, net of fees and funding.")
    else:
        lines.append("Still followed.")
    if res["exit"]:
        lines.append(f'Exit: {res["exit"]["reason"]} at {res["exit"]["price"]}, '
                     f'{at(res["exit"]["at"])}.')
    if res["missing"]:
        lines.append("Missing: " + ", ".join(res["missing"]) + ".")
    return lines


def fiche_page(f, snap, ctx) -> str:
    """The plan in the Journal: its reference outcome, then your trade, apart."""
    coin, res = f["instrument"], f["result"]
    value, cls = _result_value(res)
    plus = _plus_2r_event(f)
    etat = {"active": "FOLLOWED", "closed": "ENDED"}[f["status"]]
    from .portfolio_page import nav
    body = [nav("Trade journal"),
            f'<div class="state"><b>{etat}</b><span class="sec">{h(coin)} LONG · '
            f'Momentum Breakout · {version_of(f)}</span></div>',
            f'<div class="hero" style="padding-top:8px"><div class="big {cls}">{h(value)}</div>'
            f'<div class="sec" style="font-size:16px;margin-top:10px">Plan\'s reference outcome · '
            f'{h(res["state"])}</div></div>']
    body += [f'<p class="note">{h(x)}</p>' for x in _outcome_lines(res)]
    body += [kv("Entry · stop", f'{f["entry"]["price"]} · {f["initial_stop"]}'),
             kv("Risk at stop", risk_line(f)),
             kv("+2R", f'{f["activation_2r_price"]} · '
                       + (f'reached {at(plus["at"])}' if plus else "not reached")),
             *(_entry_rows(f)[-1:] if f.get("entry_window") else []),
             *_target_rows(f),
             *_running_rows(f, "plan", "Plan"),
             f'<p class="note">{_link("plan-" + f["plan_id"] + ".html", "Plan detail ›")}</p>',
             '<div class="state" style="margin-top:14px"><b>YOUR TRADE</b></div>']
    choice, ex = f["decision"]["choice"], f["execution"]
    declare = (f'<p class="note">'
               f'{_link(ADMIN_URL + "/momentum/" + f["plan_id"] + "/declare", "Declare execution ›")}'
               f'</p>')
    if choice != "approved" and ex["state"] == "not entered" and f.get("entry_window"):
        #: RULES v3: a trade actually made is always recordable, off-plan if need be.
        body.append(kv("Decision", {"pending": "decide in Telegram",
                                    "rejected": "rejected in Telegram",
                                    "expired": "expired without a decision"}[choice]))
        body.append(f'<p class="note">Traded anyway? It stays recordable, marked off-plan. '
                    f'{_link(ADMIN_URL + "/momentum/" + f["plan_id"] + "/declare", "Declare execution ›")}</p>')
    elif choice == "pending":
        body.append(kv("Decision", "decide in Telegram"))
    elif choice == "rejected":
        body.append(kv("Decision", "rejected in Telegram " + at(f["decision"]["at"])))
    elif choice == "expired":
        body.append(kv("Decision", "expired without a decision"))
    elif ex["state"] == "not entered":
        body.append(kv("Decision", f'approved {at(f["decision"]["at"])}'))
        body.append(kv("Execution", '<span class="warn">Approved · execution not entered</span>',
                       raw=True))
        body.append(f'<p class="note">'
                    f'{_link(ADMIN_URL + "/momentum/" + f["plan_id"] + "/declare", "Declare execution ›")}'
                    f'</p>')
    else:
        from openinterests.orders import record
        d = ex["declared"]
        body.append(kv("Execution declared", f'{at(d["at"])} · {d["entry_price"]} · '
                                             f'{d["size"]} {coin}'))
        body.append(kv("Venue", record.venue_shown(d["venue"])))
        body.append(kv("Risk taken at stop", f'{ex["risk_taken_pct"]}% of allocated capital · '
                                             f'${_d(ex["risk_taken_usd"]):,.2f}, {BEFORE_FEES}'))
        stop = _d(f["initial_stop"])
        fill = _d(d["entry_price"])
        body.append(kv("Your +2R", f'{fill + 2 * (fill - stop)} · trailing starts there'))
        if f.get("target"):
            from openinterests.ideas import targets
            r = targets.plan_rr(f)["rr"]
            body.append(kv("Target from your fill",
                           f'{_px(f, f["target"]["price"]) if f.get("entry_window") else f["target"]["price"]}'
                           f' · RR {r} · sell all there'))
        for x in ex.get("sales", []):
            body.append(kv("Sale declared", f'{at(x["at"])} · {x["size"]} at {x["price"]} · '
                                            f'${(_d(x["price"]) - fill) * _d(x["size"]):,.2f} on '
                                            f'that part, from your declared prices, before fees'))
        if ex.get("sales"):
            from openinterests.account import risk
            body.append(kv("Still held", f'{risk.held(f)} {coin}'))
        if f.get("entry_window") is not None and f["status"] == "active":
            body.append(f'<p class="note">{_link(ADMIN_URL + "/momentum/" + f["plan_id"] + "/sell", "Declare a sale ›")}</p>')
        if d.get("off_plan"):
            body.append(kv("Off-plan", '<span class="warn">' + h("; ".join(d["off_plan"]))
                           + '</span>', raw=True))
        body += _running_rows(f, "trade", "Trade")
        if not record.measured(f):
            #: NO NOTE NAMING MAINNET (Vincent, 2026-11-22: « On n'affiche jamais "Mainnet" dans le produit »)
            body.append(kv("Result", NOT_MEASURED + (" for what is still held" if ex.get("sales")
                                                     else "")))
        else:
            tv, tcls = _result_value(f["trade_result"])
            body.append(kv("Result", f'<span class="{tcls}">{h(tv)}</span>', raw=True))
            body += [f'<p class="note">{h(x)}</p>' for x in _outcome_lines(f["trade_result"])]
    body.append('<div class="tail"></div>')
    return dashboard.shell(f"{coin} · Momentum Breakout", "Journal", "".join(body), snap, ctx)
