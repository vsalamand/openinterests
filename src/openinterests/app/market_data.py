"""THE MARKET DATA COLUMN OF AN ASSET'S PAGE (framing 88, the asset page for deciding a trade, §9, lot 2; maquettes
validated by Vincent on 2026-12-07, board v20): what the page shows of the market beside its chart, in one look — in
place of Markets' list and of the Data tab under the chart, both retired (Vincent, 15:37: « On va juste garder market
data »; 14:50: the trend, the price changes, ADX, DI, VWAP and the levels in text « je les vois directement sur le
chart »).

The period as a segmented control (1h · 4h · 24h · 7d, Markets' windows), then nine tiles in Vincent's order (14:59):
Vol Spot, Vol Perps, CVD Spot, CVD Perps, OI, Funding, OB ±5%, Volatility, RSI 14. Each tile: its name and its pill on
one row — the pill the words of its rule in `readings` (§9 ter, C2) —, its figure and its curve on the next.

- Every figure is Markets' own for the asset (`columns.value`, `columns.value_text`): one object, one figure.
- A figure not read is « Not available », never zero.
- The curves are drawn by the browser AFTER THE CHART (§9, « Rien de secondaire ne bloque le premier rendu »), each from
  a series a venue serves: Hyperliquid's candles (Vol Perps, RSI 14 · 1h), Binance spot's klines (Vol Spot, CVD Spot),
  Hyperliquid's funding history (Funding), the open interest of the captures kept seven days (OI, the desk's
  `/api/asset/pane`). CVD Perps has no series the browser reads (Binance USDⓈ-M): its figure alone, never an invented
  curve. OB ±5% is a two-colour gauge, Volatility a gauge of `volatility_x` (C6), no curve.
- Only the period shown is read; another period's series are read when it is chosen."""
from __future__ import annotations

from decimal import Decimal
from html import escape as h

from openinterests.app import columns, ui
from openinterests.market import readings

D = Decimal
PERIODS = ("1h", "4h", "24h", "7d")
#: THE TILES, IN VINCENT'S ORDER (2026-12-07 14:59), RSI LAST (14:55)
TILES = ("svol", "act", "cvs", "prs", "pos", "fund", "book", "vol", "rsi")
#: THE RSI'S UNIT OF EACH PERIOD (the mock-up v8c), and the units its foot names, the longest first
RSI_UNIT = {"1h": "1h", "4h": "4h", "24h": "1D", "7d": "1W"}
RSI_UNITS = ("1W", "1D", "4h", "1h")
#: THE BOOK'S VENUES AS THE BROWSER READS THEM (`ui.LIVE_JS`'s `BOOK`)
NA = readings.NOT_AVAILABLE
#: A WORD THAT SAYS A SIDE, GREEN OR RED; EVERY OTHER WORD NEUTRAL (C2: « sa couleur reste neutre quand le mot l'est »)
POS = ("Spot buying", "Perps buying", "Bullish divergence")
NEG = ("Spot selling", "Perps selling", "Bearish divergence")
#: VOLATILITY'S GAUGE: `volatility_x` from 0 to 2× its 90 days, the usual (1×) marked
GAUGE_MAX = D(2)


def side(r: dict) -> str:
    """« pos », « neg » or « »: the colour of a rule's word — a side only when the word says one and its rule holds; the
    OI's quadrant its own (`readings.oi_quadrant`, C9: « pos soft » for Short covering, « neg soft » for Long
    liquidation)."""
    if r["tone"] != readings.HOT:
        return ""
    if r.get("side") is not None:
        return r["side"]
    w = r["words"]
    return "pos" if w.startswith(POS) else "neg" if w.startswith(NEG) else ""


def pill(r: dict, period: "str | None" = None, live: str = "") -> str:
    """A tile's pill: its rule's words, in its tone and side (`side`)."""
    p = f' data-p="{period}"' if period else ""
    cls = " ".join(x for x in ("mdp", r["tone"], side(r)) if x)
    return f'<span class="{cls}"{p}{live}>{h(r["words"])}</span>'


def _text(f: dict, metric: str, window: "str | None") -> "str | None":
    """Markets' text of a metric for the asset at a window; None when not read."""
    x = columns.value(f, metric, window)
    return None if x is None else columns.value_text(metric, x, window)


def _sign(x) -> str:
    return "" if x is None else "pos" if x > 0 else "neg" if x < 0 else ""


def _na() -> str:
    return f'<b class="na">{NA}</b>'


def figures(f: dict, tile: str, w: str) -> str:
    """A tile's figure row at the period `w`, Markets' figures."""
    if tile in ("svol", "act"):
        #: ONE REFERENCE, THE USUAL (C13, as TradingView's RVOL): « $10.0M 15.6× usual », never the period before
        m, x = ("volume_spot", "spot_volume_x") if tile == "svol" else ("volume_usd", "volume_x")
        big, vx = _text(f, m, w), (f.get(x) or {}).get(w)
        if big is None:
            return _na()
        return f"<b>{h(big)}</b>" + (f"<em>{h(readings.times(vx))} usual</em>" if vx is not None else "")
    if tile in ("cvs", "prs"):
        m, s = ("spot_cvd", "spot_cvd_pct") if tile == "cvs" else ("cvd_perps", "cvd_perps_pct")
        big, share = _text(f, m, w), _text(f, s, w)
        if big is None:
            return _na()
        #: GREEN OR RED ONLY WHEN THE PILL SAYS A PRESSURE (independent review of v7b, finding 1)
        r = readings.spot_pressure(f, w) if tile == "cvs" else readings.perps_pressure(f, w)
        tone = f' class="{side(r)}"' if side(r) else ""
        return f"<b{tone}>{h(big)}</b>" + (f"<em{tone}>· {h(share)}</em>" if share else "")
    if tile == "pos":
        chg, oi = _text(f, "oi_change", w), _text(f, "oi", None)
        if chg is None:
            return _na()
        return f'<b class="{_sign(columns.value(f, "oi_change", w))}">{h(chg)}</b>' + (f"<em>{h(oi)}</em>" if oi else "")
    raise ValueError(tile)


def _inputs(f: dict, w: str) -> str:
    """THE COMBINED LINE'S INPUTS, its hover (the mock-up v8c): « Price +2.0% · OI −2.6% · CVD Perps +4.0% · CVD Spot
    −1.8% · Funding 0.0013%/h · Vol Perps 3.0× · Vol Spot 2.0× usual · 4h », each as its tile writes it."""
    parts = [f"{n} {t}" for n, t in (("Price", _text(f, "price_change", w)), ("OI", _text(f, "oi_change", w)),
                                       ("CVD Perps", _text(f, "cvd_perps_pct", w)), ("CVD Spot", _text(f, "spot_cvd_pct", w)))
             if t]
    fr = _text(f, "funding", "%/h")
    vols = [f"{n} {readings.times(x)}" for n, x in (("Vol Perps", (f.get("volume_x") or {}).get(w)),
                                                     ("Vol Spot", (f.get("spot_volume_x") or {}).get(w))) if x is not None]
    if vols:
        vols[-1] += " usual"
    return " · ".join(parts + ([f"Funding {fr}/h"] if fr else []) + vols + [w])


def _card(tile: str, name: str, pills: str, figs: str, curve: str = "", foot: str = "", cls: str = "",
          href: "str | None" = None) -> str:
    """A TILE (framing 88): its name and its pill, its figure and its curve, its foot. `href`: the tile as a link — the
    history report's tiles (`your_trades`), the same component."""
    tag, link = ("a", f' href="{h(href)}"') if href else ("div", "")
    return (f'<{tag} class="mdc{(" " + cls) if cls else ""}"{link} data-t="{tile}"><div class="mdr"><span class="mdn">{name}</span>'
            f'{pills}</div><div class="mdb"><div class="mdf">{figs}</div>{curve}</div>'
            + (f'<div class="mdl">{foot}</div>' if foot else "") + f"</{tag}>")


def _named(name: str) -> str:
    """A tile's name and its period, the period's own (`data-p`)."""
    return h(name) + "".join(f'<i data-p="{w}"> · {w}</i>' for w in PERIODS)


def _curve(kind: str) -> str:
    """A curve's place, drawn by the browser after the chart (`SCRIPT`): empty until then, never a curve invented."""
    return f'<svg class="mds" data-s="{kind}" viewBox="0 0 90 28" width="90" height="28" aria-hidden="true"></svg>'


#: THE TILES A MARKET MAY NOT HAVE, WITH THE METRICS THAT WOULD SAY IT HAS THEM (framing 90, C24)
VENUED = {"svol": ("volume_spot",), "cvs": ("spot_cvd", "spot_cvd_pct"), "prs": ("cvd_perps", "cvd_perps_pct")}


def absent(coin: str, f: dict, books: "str | None") -> set:
    """THE TILES THIS ASSET'S MARKET DOES NOT HAVE (framing 90, C24, Vincent 2026-12-09: « quand un indicateur dans une
    page asset est unavailable, tu le caches par défaut […] les vignettes »): decided once per asset, never per period,
    so the column keeps the same tiles on 1h, 4h, 24h and 7d. Vol Spot and CVD Spot without a Binance spot pair, CVD
    Perps without a Binance USDⓈ-M symbol (the pairs Markets' facts pass reads), OB ±5% without a venue's book — and in
    each case only when no period has a figure: a value read is never hidden. Hyperliquid's own tiles (Vol Perps, OI,
    Funding, Volatility, RSI) are always there; their « Not available » says a read that failed, never an absence."""
    from openinterests.market import binance
    has = {"svol": binance.facts_spot_symbol(coin), "cvs": binance.facts_spot_symbol(coin),
           "prs": binance.facts_symbol(coin)}
    out = {t for t, ms in VENUED.items()
           if not has[t] and not any(columns.value(f, m, w) is not None for m in ms for w in PERIODS)}
    return out | ({"book"} if not books else set())


#: THE TILES AN ALERT MAY NAME, IN THE TILES' ORDER (epic-spotting-notifications, copy/COPY.md `tg.readings`): Vol Spot
#: and OB ±5% are none of the PRD's readings
ALERT_TILES = ("act", "cvs", "prs", "pos", "fund", "vol", "rsi")
#: AN ALERT SAYS NO SIDE (round 2 of its copy): the asset page's divergence badge, in an alert, is « RSI divergence »
ALERT_DIVERGENCE = "RSI divergence"


def alert_readings(f: dict, period: str, *, funding: bool = True) -> list:
    """THE READINGS AN ALERT CARRIES (SP-REQ-64, SP-REQ-65): the words of the tiles this column shows at `period`, by
    the same rules, only those the page shows as not usual (`hot`), in the tiles' order; a reading not read is left
    out. `funding` False: the Funding tile left out (a funding flip's own event)."""
    rules = {"act": lambda: readings.perps_activity(f, period), "cvs": lambda: readings.spot_pressure(f, period),
             "prs": lambda: readings.perps_pressure(f, period), "pos": lambda: readings.oi_quadrant(f, period),
             "fund": lambda: readings.funding(f), "vol": lambda: readings.volatility(f)}
    out = []
    for tile in ALERT_TILES:
        if tile == "fund" and not funding:
            continue
        if tile == "rsi":
            #: THE PILL THE PAGE SHOWS: a divergence said « RSI divergence » (COPY round 2), else its zone when hot
            r, zone = readings.rsi(f, RSI_UNIT[period]), readings.rsi(f, RSI_UNIT[period], divergence=False)
            if r["tone"] == readings.HOT:
                out.append(ALERT_DIVERGENCE if r["words"] != zone["words"] else r["words"])
            continue
        r = rules[tile]()
        if r["tone"] == readings.HOT:
            out.append(r["words"])
    return out


def column(coin: str, f: "dict | None", *, period: str = "24h", pair: "str | None" = None,
           books: "str | None" = None, series: "str | None" = None, updated_ms: "int | None" = None) -> str:
    """THE COLUMN: its title, the period, the nine tiles. `pair`: Binance spot's pair (Vol Spot's and CVD Spot's
    curves); `books`: the book's venues (`venue:pair` …); `series`: where the desk serves the open interest's series."""
    period = period if period in PERIODS else "24h"
    seg = "".join(f'<button type="button" role="tab" data-p="{w}" aria-selected="{"true" if w == period else "false"}">'
                  f"{w}</button>" for w in PERIODS)
    head = ('<div class="mdh"><h2>Market data</h2></div>'
            f'<div class="mdseg" role="tablist" aria-label="Period">{seg}</div>')
    if f is not None:
        #: THE COMBINED LINE OF EACH PERIOD (C11, `readings.combined`), under the period; none when it adds nothing
        for w in PERIODS:
            line = readings.combined(f, w)
            if line:
                cls = " ".join(x for x in ("mdcb", line["side"]) if x)
                head += f'<div class="{cls}" data-p="{w}" title="{h(_inputs(f, w))}">{h(line["words"])}</div>'
    if f is None:
        tiles = "".join(ui.skeleton("div", cls="mdsk") for _ in TILES)
        return f'<aside class="lp md" id="oimd"><div class="mdin" data-period="{period}">{head}{tiles}</div></aside>'
    cards = []
    gone = absent(coin, f, books)

    def per(rule, figs) -> tuple:
        return ("".join(pill(rule(w), w) for w in PERIODS),
                "".join(f'<div class="mdw" data-p="{w}">{figs(w)}</div>' for w in PERIODS))
    p, g = per(lambda w: readings.spot_activity(f, w), lambda w: figures(f, "svol", w))
    cards.append(_card("svol", _named("Vol Spot"), p, g, _curve("svol") if pair else ""))
    p, g = per(lambda w: readings.perps_activity(f, w), lambda w: figures(f, "act", w))
    cards.append(_card("act", _named("Vol Perps"), p, g, _curve("act")))
    p, g = per(lambda w: readings.spot_pressure(f, w), lambda w: figures(f, "cvs", w))
    cards.append(_card("cvs", _named("CVD Spot"), p, g, _curve("cvs") if pair else ""))
    #: CVD PERPS, NO CURVE: Binance USDⓈ-M, which the browser does not read (C3) — its figure alone
    p, g = per(lambda w: readings.perps_pressure(f, w), lambda w: figures(f, "prs", w))
    cards.append(_card("prs", _named("CVD Perps"), p, g))
    #: THE OI'S QUADRANT (C9) AND THE PERIOD'S PRICE CHANGE BESIDE ITS NAME (§4: « OI % · 4h · Price +2.0% »)
    p, g = per(lambda w: readings.oi_quadrant(f, w), lambda w: figures(f, "pos", w))
    named = h("OI %") + "".join(f'<i data-p="{w}"> · {w}' + (f" · Price {h(t)}" if t else "") + "</i>"
                                for w, t in ((w, _text(f, "price_change", w)) for w in PERIODS))
    cards.append(_card("pos", named, p, g, _curve("pos") if series else ""))
    #: FUNDING NOW, ITS HISTORY OVER THE PERIOD (green when longs pay, red when shorts do)
    fr = _text(f, "funding", "%/h")
    fund = readings.funding(f)
    cards.append(_card("fund", _named("Funding"), pill(fund),
                       _na() if fr is None else f'<b class="{_sign(f.get("funding"))}">{h(fr)}/h</b>', _curve("fund")))
    #: THE BOOK, READ BY THE BROWSER AFTER THE CHART: its words written here by the one rule (`readings.depth`), the
    #: browser picking the one its value gives (`SCRIPT`), « Not available » on a failure
    if books:
        words = {k: readings.depth(x) for k, x in (("up", 1), ("down", -1), ("flat", 0), ("fail", None))}
        live = f' data-books="{h(books)}"' + "".join(f' data-{k}="{h(r["words"])}"' for k, r in words.items())
        cards.append(_card("book", "OB ±5%", f'<span class="mdp usual oi-sk" aria-busy="true"{live}></span>',
                           '<span class="obg"><b class="pos" data-ob="b"></b><span class="obb"><i></i><i></i></span>'
                           '<b class="neg" data-ob="a"></b></span>', cls="ob"))
    else:
        cards.append(_card("book", "OB ±5%", pill(readings.depth(None)), _na(), cls="ob"))
    #: VOLATILITY: MARKETS' FIGURE (ATR 14 ÷ price, `metrics`), ITS WORD AND ITS GAUGE `volatility_x` (C6)
    vol, vx = _text(f, "volatility", "1D"), (f.get("volatility_x") or {}).get("90d")
    gauge = ""
    if vx is not None:
        at = min(D(str(vx)), GAUGE_MAX) / GAUGE_MAX * 100
        gauge = (f'<span class="vgx" role="img" aria-label="{readings.times(vx)} its 90 days"><i class="tk"></i>'
                 f'<b style="left:{at.quantize(D("0.1"))}%"></b></span>')
    cards.append(_card("vol", "Volatility · 1D", pill(readings.volatility(f)), _na() if vol is None else f"<b>{h(vol)}</b>",
                       gauge))
    #: RSI 14 IN THE COLUMN'S PERIOD (framing 88, the mock-up v8c: 1h, 4h, 24h as 1D, 7d as 1W): its zone, its figure, the
    #: other units' RSI under it, found nowhere else; its curve and its divergence only when the period's unit is the
    #: chart's, whose candles the curve reads (`SCRIPT`), the divergence the facts pass's (1h, `readings.rsi`)
    pills, figs, foot = "", "", ""
    for w in PERIODS:
        u = RSI_UNIT[w]
        zone, div = readings.rsi(f, u, divergence=False), readings.rsi(f, u)
        pills += (pill(div, w).replace('class="mdp', 'class="mdp rdv', 1) + pill(zone, w).replace('class="mdp', 'class="mdp rzn', 1)
                  if div["words"] != zone["words"] else pill(zone, w))
        t = _text(f, "rsi", u)
        figs += f'<div class="mdw" data-p="{w}">' + (_na() if t is None else f"<b>{h(t)}</b>") + "</div>"
        foot += f'<span data-p="{w}">' + h(" · ".join(f"{o} {x}" for o, x in ((o, _text(f, "rsi", o)) for o in RSI_UNITS)
                                                     if o != u and x)) + "</span>"
    named = h("RSI 14") + "".join(f'<i data-p="{w}"> · {RSI_UNIT[w]}</i>' for w in PERIODS)
    cards.append(_card("rsi", named, pills, figs, _curve("rsi"), foot=foot))
    attrs = (f' data-coin="{h(coin)}"' + (f' data-pair="{h(pair)}"' if pair else "")
             + (f' data-series="{h(series)}"' if series else ""))
    #: NO « UPDATED HH:MM » UNDER THE TILES (framing 88, C12, Vincent 2026-12-08: « supprimer toutes les mentions qui
    #: mettent quand c'est été updaté »)
    shown = [c for c in cards if c.split('data-t="', 1)[1].split('"', 1)[0] not in gone]
    return (f'<aside class="lp md" id="oimd"><div class="mdin" data-period="{period}"{attrs}>{head}'
            + "".join(shown) + "</div></aside>")


#: THE COLUMN'S SCRIPT, PART OF THE PAGE'S (`asset_page.SCRIPT`): the period; then, ONCE THE CHART IS DRAWN, the book and
#: the curves of the period shown — each read once, another period's when it is chosen; a read that fails leaves its
#: curve empty (the figure stays), the book « Not available ». The RSI's figure, when the pass has none, from the
#: candles its curve is drawn from — never « Not available » beside a curve (review of 3de5a9d7)
SCRIPT = r"""
//: THE HEADER'S CHEVRON (framing 88, lot 2): its four other figures shown or hidden where room is short
document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest(".kfold");if(!b)return;
  var d=b.closest(".dh"),open=!d.classList.contains("kopen");d.classList.toggle("kopen",open);
  b.setAttribute("aria-expanded",open?"true":"false");});
(function(){var A=document.getElementById("oimd"),M=A&&A.querySelector(".mdin");if(!M||!M.dataset.coin)return;
var HL="https://api.hyperliquid.xyz/info",BN="https://data-api.binance.vision/api/v3/klines",
  STEP={"1h":["5m",12,300],"4h":["15m",16,900],"24h":["1h",24,3600],"7d":["4h",42,14400]},got={},started=false;
function post(body){return fetch(HL,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)})
  .then(function(r){if(!r.ok)throw r.status;return r.json();});}
function getj(u){return fetch(u).then(function(r){if(!r.ok)throw r.status;return r.json();});}
//: ONE READ PER UNIT AND LENGTH
var CS={};
function candles(iv,n,sec){var k=iv+":"+n;if(!CS[k]){var now=Date.now();
  CS[k]=post({type:"candleSnapshot",req:{coin:M.dataset.coin,interval:iv,startTime:now-(n+1)*sec*1000,endTime:now}})
    .then(function(cs){if(!Array.isArray(cs)||!cs.length)throw 0;return cs;});}return CS[k];}
function svg(kind){return M.querySelectorAll('.mds[data-s="'+kind+'"]');}
function tone(e){var c=e.closest(".mdc"),w=M.dataset.period;
  var s=c&&(c.querySelector('.mdp[data-p="'+w+'"]')||c.querySelector(".mdp"));
  return s&&s.classList.contains("pos")?"var(--oi-up)":s&&s.classList.contains("neg")?"var(--oi-down)":"var(--oi-sub)";}
//: A CURVE: bars from zero, a line between its extremes, or bars either side of zero (funding)
function draw(kind,xs,how,guides){svg(kind).forEach(function(e){if(!xs.length){e.innerHTML="";return;}
  var W=90,H=28,lo=Math.min.apply(null,xs),hi=Math.max.apply(null,xs),col=tone(e),out="";
  if(how==="bars"){var m=hi||1,bw=W/xs.length;xs.forEach(function(v,i){var hh=Math.max(1,v/m*(H-4));
    out+='<rect x="'+(i*bw+.4).toFixed(1)+'" y="'+(H-2-hh).toFixed(1)+'" width="'+Math.max(.8,bw-1).toFixed(1)+'" height="'+hh.toFixed(1)+'" fill="'+col+'" opacity=".75"/>';});}
  else if(how==="pm"){var a=Math.max(Math.abs(lo),Math.abs(hi))||1,z=H/2,bw2=W/xs.length;xs.forEach(function(v,i){
    var hh=Math.max(1,Math.abs(v)/a*(z-2));out+='<rect x="'+(i*bw2+.4).toFixed(1)+'" y="'+(v>=0?z-hh:z).toFixed(1)+'" width="'+Math.max(.8,bw2-1).toFixed(1)
      +'" height="'+hh.toFixed(1)+'" fill="'+(v>=0?"var(--oi-up)":"var(--oi-down)")+'" opacity=".75"/>';});}
  else{if(guides){lo=0;hi=100;guides.forEach(function(g){var y=(H-2-(g-lo)/(hi-lo)*(H-4)).toFixed(1);
      out+='<line x1="0" x2="'+W+'" y1="'+y+'" y2="'+y+'" stroke="var(--oi-sub)" stroke-width=".6" stroke-dasharray="2 2" opacity=".45"/>';});}
    var span=hi-lo||1;out+='<polyline fill="none" stroke="'+col+'" stroke-width="1.4" points="'+xs.map(function(v,i){
      return (i/(xs.length-1||1)*W).toFixed(1)+","+(H-2-(v-lo)/span*(H-4)).toFixed(1);}).join(" ")+'"/>';}
  e.innerHTML=out;});}
//: WILDER'S RSI 14 ON CLOSES (`divergence.rsi_series`), every value from the 15th close
function rsi(cl){var n=14,g=0,l=0,out=[];if(cl.length<=n)return out;
  for(var i=1;i<=n;i++){var d=cl[i]-cl[i-1];g+=Math.max(d,0);l+=Math.max(-d,0);}g/=n;l/=n;
  out.push(l===0?100:100-100/(1+g/l));for(var j=n+1;j<cl.length;j++){var m=cl[j]-cl[j-1];
    g=(g*(n-1)+Math.max(m,0))/n;l=(l*(n-1)+Math.max(-m,0))/n;out.push(l===0?100:100-100/(1+g/l));}return out;}
//: THE PERIOD'S CURVES, READ ONCE EACH
function load(w){if(got[w])return;got[w]=1;var s=STEP[w];if(!s)return;
  candles(s[0],s[1],s[2]).then(function(cs){draw("act",cs.slice(-s[1]).map(function(k){return +k.v*(+k.c);}),"bars");})
    .catch(function(){});
  if(M.dataset.pair)getj(BN+"?symbol="+encodeURIComponent(M.dataset.pair)+"&interval="+s[0]+"&limit="+s[1]).then(function(rows){
    draw("svol",rows.map(function(k){return +k[7];}),"bars");
    var c=0;draw("cvs",rows.map(function(k){c+=2*(+k[10])-(+k[7]);return c;}),"line");}).catch(function(){});
  post({type:"fundingHistory",coin:M.dataset.coin,startTime:Date.now()-s[1]*s[2]*1000}).then(function(xs){
    draw("fund",(Array.isArray(xs)?xs:[]).map(function(x){return +x.fundingRate;}),"pm");}).catch(function(){});
  if(M.dataset.series)getj(M.dataset.series+"&p="+encodeURIComponent(w)).then(function(j){
    draw("pos",((j||{}).oi||[]).map(function(x){return +x[1];}),"line");}).catch(function(){});}
//: THE BOOK WITHIN ±5 %, the venues summed (`ui.LIVE_JS`'s own `band`): bids and asks as shares, its words picked
function book(){var e=M.querySelector(".mdp[data-books]"),S=window.oiSpot;if(!e)return;
  function fail(){if(S&&S.done)S.done(e);e.classList.remove("oi-sk");e.removeAttribute("aria-busy");e.textContent=e.dataset.fail;
    e.className="mdp na";}
  if(!S||!S.band||!S.book)return fail();
  Promise.all(e.dataset.books.split(" ").map(function(x){var i=x.indexOf(":"),v=x.slice(0,i),p=x.slice(i+1);
    if(!S.book[v])throw 0;return getj(S.book[v].replace("%s",encodeURIComponent(p)));})).then(function(bs){
    var b=0,a=0;bs.forEach(function(k){var s=S.band(k);if(!s)return;b+=s[0];a+=s[1];});if(!(b+a>0))throw 0;
    var pb=Math.round(b/(b+a)*1000)/10,pa=Math.round((100-pb)*10)/10,im=Math.round((b-a)/(b+a)*100),
      k=im>0?"up":im<0?"down":"flat",c=e.closest(".mdc");
    e.classList.remove("oi-sk");e.removeAttribute("aria-busy");e.textContent=e.dataset[k];
    c.querySelector('[data-ob="b"]').textContent=pb.toFixed(1)+"%";c.querySelector('[data-ob="a"]').textContent=pa.toFixed(1)+"%";
    var g=c.querySelectorAll(".obb i");g[0].style.width=pb+"%";g[1].style.width=pa+"%";c.classList.add("read");})
  .catch(fail);}
//: THE RSI TILE (the mock-up v8c): its curve and its divergence only when the period's unit is the chart's, the curve
//: Wilder's RSI 14 on the chart's own candles (no read); the figure, when the pass has none, the curve's last
var RU={"1h":3600,"4h":14400,"24h":86400,"7d":604800};
function rsiTile(){var t=M.querySelector('.mdc[data-t="rsi"]'),c=document.getElementById("oichart"),w=M.dataset.period;
  c=c&&c.oiChart;if(!t)return;var same=!!(c&&c.oiP&&c.oiP.tf_s===RU[w]);t.classList.toggle("same",same);
  if(!same){svg("rsi").forEach(function(e){e.innerHTML="";});return;}
  var r=rsi(c.oiSeries.data().map(function(k){return k.close;}));draw("rsi",r.slice(-120),"line",[30,70]);
  var na=t.querySelector('.mdw[data-p="'+w+'"] b.na');if(na&&r.length){na.textContent=r[r.length-1].toFixed(1);na.classList.remove("na");}}
function start(){if(started)return;started=true;book();load(M.dataset.period);rsiTile();}
//: THE PERIOD: this column alone, never Markets' setting nor the chart's unit
M.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest(".mdseg [data-p]");if(!b)return;
  M.dataset.period=b.dataset.p;M.querySelectorAll(".mdseg [data-p]").forEach(function(x){
    x.setAttribute("aria-selected",x===b?"true":"false");});if(started){load(b.dataset.p);rsiTile();}});
window.oiMdPeriod=function(w){var b=M.querySelector('.mdseg [data-p="'+w+'"]');if(b)b.click();};
//: AFTER THE CHART: once its first drawing is painted (the frame after it), else 4 s after the page (a chart that never
//: draws keeps nothing waiting)
function after(){requestAnimationFrame(function(){requestAnimationFrame(function(){setTimeout(start,0);});});}
var c=document.getElementById("oichart");
if(c&&c.oiChart)after();else{if(c)c.addEventListener("oi-drawn",after,{once:true});
  setTimeout(start,4000);}
//: THE CHART'S UNIT CHANGED, THE RSI TILE FOLLOWS
if(c)c.addEventListener("oi-drawn",function(){if(started)rsiTile();});
//: ON A NARROW SCREEN THE COLUMN IS THE FIRST TAB (lot 2: « au téléphone, Market data en premier onglet »): its content
//: moved into the tab's panel, and back when the screen widens
var mq=window.matchMedia&&window.matchMedia("(max-width:1179px)"),IN=M,
  phone=window.matchMedia&&window.matchMedia("(max-width:899px)");
function place(){var t=document.querySelector('.bpanel[data-panel="Market data"]');if(!t||!IN)return;
  if(mq&&mq.matches){if(IN.parentNode!==t)t.appendChild(IN);}else if(IN.parentNode!==A)A.appendChild(IN);}
//: ONLY THE PHONE OPENS ON MARKET DATA; A COMPUTER ON POSITIONS (A5)
window.oiMdFirst=function(){return !!(phone&&phone.matches);};
place();
//: AND THE PAGE OPENS ON IT THERE (the phone's mock-up `ppos`), unless it opens on History (from the Journal)
var on=document.querySelector(".btabs [data-tab].on"),mt=document.querySelector('.btabs [data-tab="Market data"]');
if(window.oiMdFirst()&&mt&&!(on&&on.dataset.tab==="History"))mt.click();
if(mq){if(mq.addEventListener)mq.addEventListener("change",place);else if(mq.addListener)mq.addListener(place);}
})();
"""

CSS = """
/* MARKET DATA (framing 88, lot 2): the period, then nine tiles of two rows — the name and its pill, the figure and its
   curve */
.md .mdin{padding:12px 10px 20px}
.mdin .mdh h2{margin:4px 4px 10px;font:600 var(--oi-fs-md) 'IBM Plex Sans',system-ui,sans-serif;color:var(--oi-text)}
.mdseg{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:2px;padding:3px;border-radius:10px;background:var(--oi-raise);margin:0 0 10px}
.mdseg button{min-height:30px;border:0;border-radius:8px;background:none;color:var(--oi-sub);font:500 var(--oi-fs-sm) 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.mdseg button[aria-selected="true"]{background:var(--oi-line2);color:var(--oi-text);font-weight:600}
.mdc{border:1px solid var(--oi-line);border-radius:12px;padding:7px 10px;margin-bottom:6px;background:var(--oi-bg)}
.mdc.hot.pos{border-color:rgba(74,222,128,.35)}.mdc.hot.neg{border-color:rgba(251,113,133,.35)}
.mdr{display:flex;align-items:center;justify-content:space-between;gap:4px;min-height:22px}
.mdn{flex:none;color:var(--oi-sub);font-size:var(--oi-fs-sm);white-space:nowrap}.mdn i{font-style:normal}
.mdp{flex:0 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;padding:2px 6px;border-radius:6px;
 background:var(--oi-line);color:var(--oi-soft);font-size:var(--oi-fs-xs);font-weight:600}
.mdp.hot{color:var(--oi-text)}.mdp.hot.pos{color:var(--oi-up);background:rgba(74,222,128,.12)}
.mdp.hot.neg{color:var(--oi-down);background:rgba(251,113,133,.12)}.mdp.na{color:var(--oi-dim);background:none;padding:2px 0}
.mdp.oi-sk{min-width:96px;min-height:18px}
.mdb{display:flex;align-items:center;justify-content:space-between;gap:10px;min-height:28px;margin-top:2px}
.mdf b{font-size:var(--oi-fs-lg);font-weight:600;color:var(--oi-text);font-variant-numeric:tabular-nums}
.mdf em{font-style:normal;margin-left:7px;font-size:var(--oi-fs-sm);color:var(--oi-soft);font-variant-numeric:tabular-nums}
.mdf .pos{color:var(--oi-up)}.mdf .neg{color:var(--oi-down)}.mdf b.na{font-size:var(--oi-fs-sm);color:var(--oi-dim);font-weight:500}
.mds{flex:none;width:90px;height:28px}
.mdl{margin-top:2px;color:var(--oi-dim);font-size:var(--oi-fs-xs)}
.mdin[data-period="1h"] .mdc [data-p]:not([data-p="1h"]),.mdin[data-period="4h"] .mdc [data-p]:not([data-p="4h"]),
.mdin[data-period="24h"] .mdc [data-p]:not([data-p="24h"]),.mdin[data-period="7d"] .mdc [data-p]:not([data-p="7d"]){display:none}
.mdc[data-t="rsi"]:not(.same) .rdv,.mdc[data-t="rsi"].same .rzn,.mdc[data-t="rsi"]:not(.same) .mds{display:none}
.obg{display:flex;align-items:center;gap:8px;width:100%}.obg b{font-size:var(--oi-fs-md)!important}
.obb{flex:1;display:flex;gap:2px;height:6px}.obb i{display:block;height:100%;border-radius:3px;width:50%;background:var(--oi-line2)}
.mdc.read .obb i:first-child{background:var(--oi-up)}.mdc.read .obb i:last-child{background:var(--oi-down)}
.vgx{position:relative;flex:none;width:90px;height:6px;border-radius:3px;background:var(--oi-line2)}
.vgx .tk{position:absolute;left:50%;top:-3px;width:1px;height:12px;background:var(--oi-sub)}
.vgx b{position:absolute;top:-3px;width:12px;height:12px;margin-left:-6px;border-radius:50%;background:var(--oi-text)}
.mdin .mdsk{display:block;height:64px;margin-bottom:8px;border-radius:12px}
/* THE COMBINED LINE (C11, the mock-up v8c's `.rcmb`): one line under the period, in its side's colour */
.mdcb{margin:0 0 8px;padding:8px 10px;border-radius:10px;background:var(--oi-raise);color:var(--oi-text);
 font:600 var(--oi-fs-sm)/1.35 'IBM Plex Sans',system-ui,sans-serif}
.mdcb.pos{background:#13241A;color:var(--oi-up)}.mdcb.neg{background:#2A1418;color:var(--oi-down)}
.mdin[data-period="1h"] .mdcb:not([data-p="1h"]),.mdin[data-period="4h"] .mdcb:not([data-p="4h"]),
.mdin[data-period="24h"] .mdcb:not([data-p="24h"]),.mdin[data-period="7d"] .mdcb:not([data-p="7d"]){display:none}
/* THE OI'S QUADRANT (C9): Short covering and Long liquidation, money leaving, softened (the mock-up's `soft`) */
.mdp.hot.pos.soft{background:transparent;box-shadow:inset 0 0 0 1px #1E3A28}
.mdp.hot.neg.soft{background:transparent;box-shadow:inset 0 0 0 1px #3A1E24}
/* A READING NOT READ SAYS NOTHING IN ITS PILL: its figure says « Not available » once; the tab already names the column */
.mdp.na:not([data-books]){visibility:hidden}
.bpanel .mdin .mdh{display:none}
"""
