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

from datetime import datetime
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


def kv(k, v) -> str:
    return dashboard.kv(h(k), h(v))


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


def _candidates(record) -> str:
    rows, table = [], []
    for c in record["candidates"]:
        d = c["daily"]
        rows.append(f'<div class="item"><div class="mb"><div class="row"><span class="name">'
                    f'{h(c["coin"])}</span><span class="grow"></span><span class="right">'
                    f'<span class="v small n">{h(c["score"]["total"])}</span></span></div>'
                    f'<div class="sec">#{c["rank"]} · {pct(d["change_24h"])} 24 h · '
                    f'{pct(d["change_7d"])} 7 days</div></div>{_candidate_detail(c)}</div>')
        table.append(
            f'<tr><td data-v="{c["rank"]}">{c["rank"]}</td>'
            f'<td><a style="display:inline" href="#c-{h(c["coin"])}"><b>{h(c["coin"])}</b></a></td>'
            f'<td data-v="{h(c["score"]["total_unrounded"])}">{h(c["score"]["total"])}</td>'
            f'<td data-v="{h(d["close"])}">{h(d["close"])}</td>'
            f'<td data-v="{h(d["change_24h"])}">{pct(d["change_24h"])}</td>'
            f'<td data-v="{h(d["change_7d"])}">{pct(d["change_7d"])}</td>'
            f'<td data-v="{h(c["day_notional"])}">{usd_m(c["day_notional"])}</td></tr>')
    desk = ('<div class="desk" style="padding:0 20px 14px;overflow-x:auto"><table id="cands" '
            'class="n" style="width:100%;border-collapse:collapse;color:#F2F2F0;font-size:15px">'
            '<tr class="sec"><th>#</th><th>Instrument</th><th>Score ▾</th><th>Close</th>'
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


def scan_body(record, *, latest: bool) -> str:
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
    return "".join(head) + _banner(record) + (_candidates(record) if n else "") \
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
            "Without a reference capital, no priced plan is issued."]),
        _section("Sources and missing data", [
            "Hyperliquid: candles, asset contexts, funding, open interest captured every "
            "5 minutes. CoinGecko: market caps and identities.",
            "Data too old or absent excludes the instrument with its reason; "
            "nothing is replaced by a default."]),
        '<div class="tail"></div>',
    ]
    return shell("Strategy", "".join(body), rendered_ms)


def render(scans: list, *, rendered_ms: int) -> dict:
    scans = sorted(scans, key=lambda r: r["decision_ms"], reverse=True)
    files = {"strategy.html": page_strategy(rendered_ms),
             "scans.html": page_scans(scans, rendered_ms)}
    for r in scans:
        body = '<a class="back sec" href="scans.html">‹ Previous scans</a>' \
            + scan_body(r, latest=False)
        files[f"scan-{r['scan_id']}.html"] = shell("Scan", body, rendered_ms)
    if scans:
        files["screener.html"] = shell("Screener", scan_body(scans[0], latest=True), rendered_ms)
    else:
        files["screener.html"] = shell("Screener", '<div class="hero"><h1>Screener</h1></div>'
                                       '<p class="note">No scan yet. The first runs at the next '
                                       'opening.</p><p class="note"><a style="display:inline;'
                                       'text-decoration:underline" href="strategy.html">'
                                       'View strategy</a></p>', rendered_ms)
    return files


def load_scans(root) -> list:
    """The recorded scans still kept (30 days), as written by `run.save`."""
    import json
    from pathlib import Path
    return [json.loads(p.read_text()) for p in sorted((Path(root) / "scans").glob("scan-*.json"))]


def write(root, site_dir, *, rendered_ms: int) -> list:
    """Render every page from the kept scans into the dashboard's site;
    the scan pages of scans that rolled out are removed."""
    from pathlib import Path
    files = render(load_scans(root), rendered_ms=rendered_ms)
    dashboard.write_site(files, site_dir)
    for old in Path(site_dir).glob("scan-*.html"):
        if old.name not in files:
            old.unlink()
    return sorted(files)
