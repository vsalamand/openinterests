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
from datetime import datetime
from pathlib import Path
from decimal import Decimal
from html import escape
from zoneinfo import ZoneInfo

from openinterests.research.paper import dashboard

from . import sessions

PARIS = ZoneInfo("Europe/Paris")
RULES_VERSION = "Rules v1"


def h(text) -> str:
    return escape(str(text), quote=True)


def _d(x) -> Decimal:
    return Decimal(str(x))


def pct(x, signed=True) -> str:
    v = _d(x) * 100
    return f"{v:+.1f} %" if signed else f"{v:.1f} %"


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
    problems = []
    if record["reads"].get("market_caps") != "read":
        problems.append("Market caps could not be read; the instruments that needed "
                        "them are excluded.")
    if not record["reads"].get("identity_rechecked", True):
        problems.append("CoinGecko's Hyperliquid listing could not be read again; "
                        "identities come from the versioned map.")
    if not problems:
        return ""
    return ('<div class="banner"><b>Data problem at this scan</b><span class="sec">'
            + " ".join(h(p) for p in problems) + "</span></div>")


SORT_JS = """<script>(function(){var t=document.getElementById('cands');if(!t)return;
t.querySelectorAll('th').forEach(function(th,i){th.style.cursor='pointer';
th.addEventListener('click',function(){var rows=[].slice.call(t.querySelectorAll('tr')).slice(1),
up=th.dataset.up!=='1';th.dataset.up=up?'1':'0';rows.sort(function(a,b){
var x=a.children[i].dataset.v||a.children[i].textContent,y=b.children[i].dataset.v||b.children[i].textContent,
nx=parseFloat(x),ny=parseFloat(y);var c=isNaN(nx)||isNaN(ny)?x.localeCompare(y):nx-ny;
return up?c:-c;});rows.forEach(function(r){t.appendChild(r);});});});})();</script>"""


def _candidate_detail(c) -> str:
    d, s = c["daily"], c["score"]
    lo, hi = c["volume_bounds"]
    body = [
        kv("24 h volume", f"{usd_m(c['day_notional'])} (> $5 M)"),
        kv("Market cap", f"{usd_m(c['market_cap'])} (> $50 M) · CoinGecko {c['asset_id']}"),
        kv("24 h · 7 days", f"{pct(d['change_24h'])} · {pct(d['change_7d'])}"),
        kv("Breakout", f"close {d['close']} above the 20-day high {d['high_20']}"),
        kv("Quote volume", f"{_d(lo):.2f}× – {_d(hi):.2f}× the 20-day average "
                           f"(≥ 1.8×; score on the estimate "
                           f"{_d(s['relative_volume_estimate']['value']):.2f}×)"),
        kv("Candle", f"body {pct(d['body'], False)}, upper wick {pct(d['upper_wick'], False)}"),
        kv("Trend", f"above the 50 EMA {_d(d['ema_50']):.4g} · RSI {_d(d['rsi_14']):.0f} · "
                    f"ADX {_d(d['adx_14']):.0f}"),
        kv("Outperformance", f"against {s['comparator']}"),
        kv("Open interest", f"{pct(_d(c['oi_now']) / _d(c['oi_d3']) - 1)} since "
                            f"{paris(c['oi_d3_at_ms'])} (Hyperliquid)"),
        kv("Funding", f"{_d(c['funding']) * 100:+.4f} %/h"),
    ]
    f = s["factors"]
    score = (f"volume {_d(f['relative_volume']):.1f} · cleanliness {_d(f['cleanliness']):.1f} · "
             f"outperformance {_d(f['outperformance']):.1f} · ADX {_d(f['adx']):.1f} · "
             f"open interest {_d(f['open_interest']):.1f} · funding {_d(f['funding']):.1f}")
    return (f'<details id="c-{h(c["coin"])}"><summary class="note">'
            f'<span class="dk">{h(c["coin"])} · </span>'
            f'Criteria, score and sources</summary>'
            + "".join(body) + kv("Score", score)
            + f'<p class="note">The score ranks setups; it is not a probability. '
              f'<a style="display:inline;text-decoration:underline" href="{chart_url(c["coin"])}">'
              f'Open on TradingView ›</a></p></details>')


#: Phone rows, desktop table: the row's heading is the table's line.
LAYOUT = ("<style>.dk{display:none}@media(min-width:900px){.dk{display:inline}.mb{display:none}}"
          "#cands td,#cands th{padding:8px 10px 8px 0;text-align:left}"
          "#cands tr+tr{border-top:1px solid rgba(255,255,255,.09)}</style>")


def _candidates(record, plans=None) -> str:
    """`plans` maps an instrument of this scan to its issued plan's id."""
    plans = plans or {}
    rows, table = [], []
    for c in record["candidates"]:
        d = c["daily"]
        pid = plans.get(c["coin"])
        if pid:
            state = (f'<a style="display:inline" href="plan-{h(pid)}.html">'
                     f'<b class="pos">Plan</b> ›</a>')
            cell = f'<a style="display:inline" href="plan-{h(pid)}.html">Plan ›</a>'
        else:
            state = cell = '<span class="sec">Candidate</span>'
        rows.append(f'<div class="item"><div class="mb"><div class="row"><span class="name">'
                    f'{h(c["coin"])}</span><span class="grow"></span><span class="right">'
                    f'<span class="v small n">{h(c["score"]["total"])}</span></span></div>'
                    f'<div class="sec">#{c["rank"]} · {state} · {pct(d["change_24h"])} 24 h · '
                    f'{pct(d["change_7d"])} 7 days</div></div>{_candidate_detail(c)}</div>')
        table.append(
            f'<tr><td data-v="{c["rank"]}">{c["rank"]}</td>'
            f'<td><a style="display:inline" href="#c-{h(c["coin"])}"><b>{h(c["coin"])}</b></a></td>'
            f'<td>{cell}</td>'
            f'<td data-v="{h(c["score"]["total_unrounded"])}">{h(c["score"]["total"])}</td>'
            f'<td data-v="{h(d["close"])}">{h(d["close"])}</td>'
            f'<td data-v="{h(d["change_24h"])}">{pct(d["change_24h"])}</td>'
            f'<td data-v="{h(d["change_7d"])}">{pct(d["change_7d"])}</td>'
            f'<td data-v="{h(c["day_notional"])}">{usd_m(c["day_notional"])}</td></tr>')
    desk = ('<div class="desk" style="padding:0 20px 14px;overflow-x:auto"><table id="cands" '
            'class="n" style="width:100%;border-collapse:collapse;color:#F2F2F0;font-size:15px">'
            '<tr class="sec"><th>#</th><th>Instrument</th><th>State</th><th>Score ▾</th><th>Close</th>'
            '<th>24 h</th><th>7 days</th><th>24 h volume</th></tr>'
            + "".join(table) + "</table></div>")
    return LAYOUT + desk + "".join(rows) + SORT_JS


def _exclusions(record) -> str:
    n = len(record["excluded"])
    if not n:
        return ""
    counts = "".join(kv(reason, count) for reason, count in record["counts"].items())
    each = ", ".join(f"{h(c)}: {h(r)}" for c, r in record["excluded"].items())
    return (f'<details><summary class="note">Why each instrument was excluded ({n})</summary>'
            f'{counts}<p class="note">{each}</p></details>')


def scan_body(record, *, latest: bool, plans=None) -> str:
    n = len(record["candidates"])
    head = [f'<div class="hero"><h1>{"Screener" if latest else "Scan"}</h1></div>']
    if n:
        lead = (f'{h(record["label"])} · <b>{n} candidate{"s" if n > 1 else ""}</b>, '
                f'{len(record["excluded"])} excluded.')
    else:
        lead = (f'{h(record["label"])} · <b>no candidate.</b> Of {record["universe"]} '
                f'perpetuals, none passed every filter.')
    head.append(f'<p class="note" style="color:#C8C8C4;font-size:16px">{lead}</p>')
    head.append('<p class="note"><a style="display:inline;text-decoration:underline" '
                'href="strategy.html">View strategy</a> · <a style="display:inline;'
                'text-decoration:underline" href="scans.html">Previous scans</a></p>')
    return "".join(head) + _banner(record) + (_candidates(record, plans) if n else "") \
        + _exclusions(record) + '<div class="tail"></div>'


def page_scans(scans, rendered_ms) -> str:
    rows = "".join(
        f'<a class="item" href="scan-{h(r["scan_id"])}.html"><div class="row">'
        f'<span>{h(r["label"])}</span><span class="grow"></span>'
        f'<span class="sec">{len(r["candidates"]) or "no"} candidate'
        f'{"" if len(r["candidates"]) == 1 else "s"}</span>{dashboard.CHEVRON}</div></a>'
        for r in scans)
    body = ('<a class="back sec" href="screener.html">‹ Screener</a>'
            '<div class="hero"><h1>Previous scans</h1></div>'
            + (rows or '<p class="note">No scan yet.</p>') + '<div class="tail"></div>')
    return shell("Previous scans", body, rendered_ms)


def _section(title, lines, open_=False) -> str:
    items = "".join(f"<li>{h(x)}</li>" for x in lines)
    return (f'<details{" open" if open_ else ""}><summary class="note" style="color:#C8C8C4">'
            f'{h(title)}</summary><ul class="note" style="margin:0;padding-left:38px">'
            f'{items}</ul></details>')


def page_strategy(rendered_ms) -> str:
    s = sessions.SESSIONS
    body = [
        '<a class="back sec" href="screener.html">‹ Screener</a>',
        '<div class="hero"><h1>Momentum Breakout Swing</h1></div>',
        f'<p class="note">{RULES_VERSION} · read-only. Proposes long plans on Hyperliquid '
        f'perpetuals that break out cleanly; you decide each one.</p>',
        _section("When it scans", [
            f"Asia open, {s['asia'][3]:%H:%M} Tokyo, Monday to Friday",
            f"London open, {s['london'][3]:%H:%M} London, Monday to Friday",
            f"US open, {s['us'][3]:%H:%M} New York, every day",
            "Local time zones and their clock changes apply; nothing else scans."], True),
        _section("Which instruments", [
            "Every tradable Hyperliquid perpetual.",
            "Each maps to its CoinGecko asset through CoinGecko's own Hyperliquid listing; "
            "a perpetual without an established identity is excluded."]),
        _section("Criteria and thresholds", [
            "24 h notional volume strictly above $5 M (Hyperliquid)",
            "Market cap strictly above $50 M (CoinGecko, updated within the hour)",
            "Daily close-to-close change over 24 h from +8 % to +30 %",
            "Over seven days from +15 % to +60 %",
            "Daily close strictly above the highest high of the 20 previous days",
            "Quote volume of the breakout day at least 1.8× the 20-day average, "
            "on exact bounds",
            "Body at least 60 % of the range, upper wick at most 30 %",
            "Close above the Daily 50 EMA; RSI 14 from 55 to 75; ADX 14 above 22",
            "Beats the same asset, BTC or ETH, over 24 h and over seven days",
            "Hyperliquid open interest above its value 72 hours earlier",
            "Hyperliquid hourly funding strictly below +0.01 % (+0.015 % and above: extreme)"]),
        _section("How the score ranks", [
            "Relative volume 25 · cleanliness 20 · outperformance 20 · ADX 15 · "
            "open-interest rise 10 · funding 10, out of 100.",
            "The volume factor uses the midpoint of exact bounds, an estimate.",
            "Ties: the unrounded score, then 24 h volume, then the symbol. "
            "The six best become plans.",
            "The score ranks setups; it is not a probability."]),
        _section("Entry, stop, trailing, exit", [
            "Entry confirmed after the breakout, or a retest within 48 hours "
            "(a 4-hour close strictly above the breakout level).",
            "Stop below the low of the breakout candle; the plan is rejected when it lies "
            "more than 10 % from the entry. The stop is never moved closer.",
            "From +2 R, a trailing stop on the whole position: the more protective of the "
            "4-hour 10 EMA and the lowest low of the last three 4-hour candles; it never "
            "goes down.",
            "Exit at the stop, or at the latest 14 days after entry. No target."]),
        _section("Risk", [
            "0.75 % of the reference capital at the stop (1 R), the size rounded down.",
            "That is the risk at the stop before fees, funding and a price gap through "
            "the stop; it is not a maximum net loss.",
            "Without a reference capital, no priced plan is issued."]),
        _section("Sources and missing data", [
            "Hyperliquid: candles, asset contexts, funding, open interest captured every "
            "5 minutes. CoinGecko: market caps and identities.",
            "Data too old or absent excludes the instrument with its reason; "
            "nothing is replaced by a default."]),
        '<div class="tail"></div>',
    ]
    return shell("Strategy", "".join(body), rendered_ms)


def _plans_of(fiches) -> dict:
    """{scan_id: {instrument: plan_id}} for the issued plans."""
    out = {}
    for f in fiches:
        out.setdefault(f["scan_id"], {})[f["instrument"]] = f["plan_id"]
    return out


def render(scans: list, *, rendered_ms: int, fiches=()) -> dict:
    scans = sorted(scans, key=lambda r: r["decision_ms"], reverse=True)
    plans = _plans_of(fiches)
    files = {"strategy.html": page_strategy(rendered_ms),
             "scans.html": page_scans(scans, rendered_ms)}
    for r in scans:
        body = '<a class="back sec" href="scans.html">‹ Previous scans</a>' \
            + scan_body(r, latest=False, plans=plans.get(r["scan_id"]))
        files[f"scan-{r['scan_id']}.html"] = shell("Scan", body, rendered_ms)
    if scans:
        files["screener.html"] = shell("Screener", scan_body(
            scans[0], latest=True, plans=plans.get(scans[0]["scan_id"])), rendered_ms)
    else:
        files["screener.html"] = shell("Screener", '<div class="hero"><h1>Screener</h1></div>'
                                       '<p class="note">No scan yet. The first runs at the next '
                                       'opening.</p><p class="note"><a style="display:inline;'
                                       'text-decoration:underline" href="strategy.html">'
                                       'View strategy</a></p>', rendered_ms)
    for f in fiches:
        files[f"plan-{f['plan_id']}.html"] = render_plan(f, rendered_ms=rendered_ms)
    return files


def load_scans(root) -> list:
    """The recorded scans still kept (30 days), as written by `run.save`."""
    import json
    from pathlib import Path
    return [json.loads(p.read_text()) for p in sorted((Path(root) / "scans").glob("scan-*.json"))]


def write(root, site_dir, *, rendered_ms: int) -> list:
    """Render every page from the kept scans and the issued plans into the
    dashboard's site; the scan pages of scans that rolled out are removed."""
    files = render(load_scans(root), rendered_ms=rendered_ms, fiches=load_fiches(root))
    dashboard.write_site(files, site_dir)
    for old in Path(site_dir).glob("scan-*.html"):
        if old.name not in files:
            old.unlink()
    return sorted(files)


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
    from . import record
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
    from . import record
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
    return f"{f['risk_pct']} % of reference capital · 1R {usd(f['risk_ref_usd'])}, {BEFORE_FEES}"


def _plus_2r_event(f):
    return next((e for e in f["events"] if e["kind"] == "plus_2r"), None)


def _link(href, text) -> str:
    return (f'<a style="display:inline;text-decoration:underline" href="{h(href)}">'
            f'{h(text)}</a>')


def _widget(coin: str) -> str:
    """The OFFICIAL TradingView widget on the exact Hyperliquid perpetual; the
    plan's levels are not drawn on it (no capability verified)."""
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
backgroundColor:"#0A0A0B"}});box.appendChild(s);}}
document.querySelectorAll('[data-iv]').forEach(function(b){{b.addEventListener('click',function(){{
document.querySelectorAll('[data-iv]').forEach(function(x){{x.classList.remove('on')}});
b.classList.add('on');show(b.dataset.iv);}});}});show("D");}})();</script>
<p class="note">Entry, stop and +2R are in the plan above; they are not drawn on the chart.
{_link(chart_url(coin), "Open on TradingView ›")}</p>"""


def render_plan(f, *, rendered_ms: int) -> str:
    """The plan's detail, reached from the Screener (mandate §7)."""
    coin = f["instrument"]
    trailing = f["trailing"]
    plus = _plus_2r_event(f)
    body = [
        '<a class="back sec" href="screener.html">‹ Screener</a>',
        f'<div class="state"><b>{h(coin)} · PLAN</b><span class="sec">rank {f["rank"]} · '
        f'score {h(f["score"]["total"])} · {RULES_VERSION}</span></div>',
        kv("Entry", f["entry"]["price"]),
        kv("Stop", f["initial_stop"]),
        kv("Risk at stop", risk_line(f)),
        kv("+2R", f'{f["activation_2r_price"]} · '
                  + (f'reached {at(plus["at"])}' if plus else "trailing starts there")),
        kv("Trailing", f'active · {trailing["level"]}' if trailing["active"] else "not active"),
        kv("Valid until", at(f["signal_expires_at"])),
        _widget(coin),
        '<details><summary class="note">Criteria and sources</summary>'
        + "".join(kv(x["name"], f'{x["value"]} ({x["rule"]}) · {x["source"]} · '
                               f'{at(x["read_at"])}') for x in f["filters"]) + '</details>',
        '<details><summary class="note">Size and time limit</summary>'
        + kv("Size", f'{f["size_ref"]} {coin}') + kv("Time limit", at(f["time_limit_at"]))
        + '</details>',
        f'<p class="note">{_link("fiche-" + f["plan_id"] + ".html", "Outcome in the Journal ›")}</p>',
        '<div class="tail"></div>']
    return shell(f"{coin} plan", "".join(body), rendered_ms)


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


def journal_row(f) -> str:
    kind = journal_kind(f)
    if kind == "taken":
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
    body = ['<a class="back sec" href="journal.html">‹ Back</a>',
            f'<div class="state"><b>{etat}</b><span class="sec">{h(coin)} LONG · '
            f'Momentum Breakout · {RULES_VERSION}</span></div>',
            f'<div class="hero" style="padding-top:8px"><div class="big {cls}">{h(value)}</div>'
            f'<div class="sec" style="font-size:16px;margin-top:10px">Plan\'s reference outcome · '
            f'{h(res["state"])}</div></div>']
    body += [f'<p class="note">{h(x)}</p>' for x in _outcome_lines(res)]
    body += [kv("Entry · stop", f'{f["entry"]["price"]} · {f["initial_stop"]}'),
             kv("Risk at stop", risk_line(f)),
             kv("+2R", f'{f["activation_2r_price"]} · '
                       + (f'reached {at(plus["at"])}' if plus else "not reached")),
             f'<p class="note">{_link("plan-" + f["plan_id"] + ".html", "Plan detail ›")}</p>',
             '<div class="state" style="margin-top:14px"><b>YOUR TRADE</b></div>']
    choice, ex = f["decision"]["choice"], f["execution"]
    if choice == "pending":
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
        d = ex["declared"]
        body.append(kv("Execution declared", f'{at(d["at"])} · {d["entry_price"]} · '
                                             f'{d["size"]} {coin}'))
        body.append(kv("Risk taken at stop", f'{ex["risk_taken_pct"]} % of reference capital · '
                                             f'${_d(ex["risk_taken_usd"]):,.2f}, {BEFORE_FEES}'))
        tv, tcls = _result_value(f["trade_result"])
        body.append(kv("Result", f'<span class="{tcls}">{h(tv)}</span>', raw=True))
        body += [f'<p class="note">{h(x)}</p>' for x in _outcome_lines(f["trade_result"])]
    body.append('<div class="tail"></div>')
    return dashboard.shell(f"{coin} · Momentum Breakout", "Journal", "".join(body), snap, ctx)
