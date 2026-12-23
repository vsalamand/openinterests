"""THE MARKET DATA COLUMN OF AN ASSET'S PAGE (framing 88, the asset page for deciding a trade, §9, lot 2; maquettes
validated by Vincent on 2026-12-07, board v20): what the page shows of the market beside its chart, in one look — in
place of Markets' list and of the Data tab under the chart, both retired (Vincent, 15:37: « On va juste garder market
data »; 14:50: the trend, the price changes, ADX, DI, VWAP and the levels in text « je les vois directement sur le
chart »).

Framing 106 (Vincent, 2026-12-21, on the mock-ups: « j'adore, bravo. Je valide ! »): the column sits between the chart
and the ticket. Its title and the period (1h 4h 24h 7d) on one line, the reading line, then six rows: Volume spot,
Volume perps, CVD spot, CVD perps, Open interest, Funding. Each row: its name (its source behind a ⓘ), its figure and
its second figure; on its right a curve and one status word, the words of its rule in `readings` (§9 ter, C2).

- Every figure is Markets' own for the asset (`columns.value`, `columns.value_text`): one object, one figure.
- A figure not read is « Not available », never zero.
- The curves are drawn by the browser AFTER THE CHART (§9, « Rien de secondaire ne bloque le premier rendu »), each from
  a series a venue serves: Hyperliquid's candles (Volume perps), Binance spot's klines (Volume spot, CVD spot),
  Hyperliquid's funding history (Funding), the open interest of the captures kept seven days (OI, the desk's
  `/api/asset/pane`). CVD Perps has no series the browser reads (Binance USDⓈ-M): its figure alone, never an invented
  curve.
- Only the period shown is read; another period's series are read when it is chosen."""
from __future__ import annotations

from decimal import Decimal
from html import escape as h

from openinterests.app import columns, ui
from openinterests.market import readings

D = Decimal
PERIODS = ("1h", "4h", "24h", "7d")
#: THE BOOK'S VENUES AS THE BROWSER READS THEM (`ui.LIVE_JS`'s `BOOK`)
NA = readings.NOT_AVAILABLE
#: A WORD THAT SAYS A SIDE, GREEN OR RED; EVERY OTHER WORD NEUTRAL (C2: « sa couleur reste neutre quand le mot l'est »)
POS = ("Spot buying", "Perps buying", "Bullish divergence")
NEG = ("Spot selling", "Perps selling", "Bearish divergence")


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


#: A ROW'S STATUS IN ONE WORD GROUP (framing 106, DIRECTION §4.1): a usual volume says it once, in its figure (« 0.8×
#: usual »); a flow under its floor, « Thin volume »; the funding's side without its APR, which is its second figure
SAID = {"Usual volume": "", readings.THIN_SPOT: "Thin volume", readings.THIN_PERPS: "Thin volume"}


def status(words: str) -> str:
    """The words a row's status says for its rule's `words`."""
    return SAID.get(words, words.split(" · ", 1)[0])


def pill(r: dict, period: "str | None" = None, live: str = "") -> str:
    """A row's status: its rule's words (`status`), in its tone and side (`side`) — the side colours its curve."""
    p = f' data-p="{period}"' if period else ""
    cls = " ".join(x for x in ("mdp", r["tone"], side(r)) if x)
    return f'<span class="{cls}"{p}{live}>{h(status(r["words"]))}</span>'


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
        #: TWO FIGURES SIDE BY SIDE, NEVER JOINED BY A MIDDLE DOT (framing 106); the share in white, the sum in its side
        return f"<b{tone}>{h(big)}</b>" + (f"<em>{h(share)}</em>" if share else "")
    if tile == "pos":
        #: THE PERIOD'S CHANGE ALONE (framing 106): the header says the open interest's total
        chg = _text(f, "oi_change", w)
        if chg is None:
            return _na()
        return f'<b class="{_sign(columns.value(f, "oi_change", w))}">{h(chg)}</b>'
    if tile == "fund":
        #: THE HOUR'S RATE IN WHITE, ITS APR BESIDE IT (framing 106: one funding string everywhere, the header's)
        fr = f.get("funding")
        if fr is None:
            return _na()
        from openinterests.app.asset_page import funding_text
        rate, apr = funding_text(D(str(fr)))
        return f"<b>{h(rate)}</b><em>{h(apr)} APR</em>"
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


def _named(name: str, source: "str | None" = None) -> str:
    """A row's name, no period in it (framing 106: the period is said once, at the column's head); its source behind a
    ⓘ when another venue than Hyperliquid's gives it."""
    return h(name) + (ui.info(source) if source else "")


def _curve(kind: str) -> str:
    """A curve's place, drawn by the browser after the chart (`SCRIPT`): empty until then, never a curve invented."""
    return f'<svg class="mds" data-s="{kind}" viewBox="0 0 90 28" width="90" height="28" aria-hidden="true"></svg>'


#: THE TILES A MARKET MAY NOT HAVE, WITH THE METRICS THAT WOULD SAY IT HAS THEM (framing 90, C24)
VENUED = {"svol": ("volume_spot",), "cvs": ("spot_cvd", "spot_cvd_pct"), "prs": ("cvd_perps", "cvd_perps_pct")}


def absent(coin: str, f: dict, books: "str | None" = None) -> set:
    """THE ROWS THIS ASSET'S MARKET DOES NOT HAVE (framing 90, C24, Vincent 2026-12-09: « quand un indicateur dans une
    page asset est unavailable, tu le caches par défaut […] les vignettes »): decided once per asset, never per period,
    so the column keeps the same rows on 1h, 4h, 24h and 7d. Volume spot and CVD spot without a Binance spot pair, CVD
    perps without a Binance USDⓈ-M symbol (the pairs Markets' facts pass reads), and in each case only when no period
    has a figure: a value read is never hidden. Hyperliquid's own rows (Volume perps, Open interest, Funding) are always
    there; their « Not available » says a read that failed, never an absence. `books` is no longer read (framing 106:
    no order book on the page)."""
    from openinterests.market import binance
    has = {"svol": binance.facts_spot_symbol(coin), "cvs": binance.facts_spot_symbol(coin),
           "prs": binance.facts_symbol(coin)}
    return {t for t, ms in VENUED.items()
            if not has[t] and not any(columns.value(f, m, w) is not None for m in ms for w in PERIODS)}


#: THE READINGS AN ALERT MAY NAME, IN THEIR ORDER: ITS OWN VALIDATED LIST (framing 95-spotting-notifications, validated
#: by Vincent on 2026-12-16; epic-spotting-notifications, copy/COPY.md `tg.readings`), not the page's rows. Vol Spot is
#: none of the PRD's readings; Volatility and RSI 14 left the asset page's column (framing 106) but stay in the alert
#: (Vincent, 2026-12-22: « Le rsi divergence est important. Et c'est quelque chose que je regarde pour confirmer un
#: trade »)
ALERT_TILES = ("act", "cvs", "prs", "pos", "fund", "vol", "rsi")
#: THE RSI UNITS AN ALERT'S PERIOD READS ITS DIVERGENCE ON (`markets_facts.RSI_DIV`), the first that stands said: the
#: closed hour its 1h; 24 hours (Swing, a funding flip) the Daily, then the 4h, the higher unit first as the ticket's
#: swing horizon says it (round 29, PRD 4.7 rule 7)
RSI_UNITS = {"1h": ("1h",), "4h": ("4h",), "24h": ("1D", "4h"), "7d": ("1D",)}
#: A REGULAR RSI DIVERGENCE IN AN ALERT (round 29, Vincent's « ok » of 2026-12-22, in place of round 2's « RSI
#: divergence »): the ticket's name, its side and its unit, « Bullish RSI div 1h »; SP-REQ-14 exempts these two names only
ALERT_DIVERGENCE = {1: "Bullish RSI div {unit}", -1: "Bearish RSI div {unit}"}


def alert_divergence(side: int, unit: str) -> str:
    """« Bullish RSI div <unit> » (`side` 1) or « Bearish RSI div <unit> » (−1)."""
    return ALERT_DIVERGENCE[1 if side > 0 else -1].format(unit=unit)


def alert_readings(f: dict, period: str, *, funding: bool = True) -> list:
    """THE READINGS AN ALERT CARRIES (SP-REQ-64, SP-REQ-65), its own list (`ALERT_TILES`): the five rows this column
    shares with it (Volume perps, CVD spot, CVD perps, Open interest, Funding) by the same rules and as the page shows
    them not usual (`hot`), then Volatility and RSI 14, which the page no longer shows, by their own rules
    (`readings.volatility`, `readings.rsi`): Volatility when hot, the RSI only on a regular divergence on one of the
    period's units (`RSI_UNITS`), said once by its side and the first unit where it stands, « Bullish RSI div 4h », never
    its Overbought or Oversold zone. In that order; a reading not read is left
    out. `funding` False: the Funding tile left out (a funding flip's own event)."""
    rules = {"act": lambda: readings.perps_activity(f, period), "cvs": lambda: readings.spot_pressure(f, period),
             "prs": lambda: readings.perps_pressure(f, period), "pos": lambda: readings.oi_quadrant(f, period),
             "fund": lambda: readings.funding(f), "vol": lambda: readings.volatility(f)}
    out = []
    for tile in ALERT_TILES:
        if tile == "fund" and not funding:
            continue
        if tile == "rsi":
            for u in RSI_UNITS[period]:
                zone, div = readings.rsi(f, u, divergence=False), readings.rsi(f, u)
                if div["tone"] == readings.HOT and div["words"] != zone["words"]:
                    out.append(alert_divergence(1 if div["words"].startswith("Bullish") else -1, u))
                    break
            continue
        r = rules[tile]()
        if r["tone"] == readings.HOT:
            out.append(r["words"])
    return out


def positioning(read: bool = True) -> str:
    """POSITIONING, THE COLUMN'S LAST BLOCK (framing 106, lot 7; `default-1280`, `marketdata-400`): the OI walls and the
    liquidation levels as a book around the mark, filled by the browser after the chart (`SCRIPT`); its ⓘ says whose
    positions they are, and their age past 30 minutes. A market not collected (`read` False): « Not available »
    (`not-collected-1280`)."""
    rows = "".join(ui.skeleton("div", cls="ldsk") for _ in range(3))
    heads = '<div class="ldc"><span>Price</span><span>Distance</span><span>Value</span><span></span></div>'
    if not read:
        return (f'<div class="ldp"><div class="ldh"><h3>Positioning</h3>{ui.info(NA)}</div>{heads}'
                f'<div class="ldb"><div class="ldn">{NA}</div></div></div>')
    return (f'<div class="ldp" data-ld><div class="ldh"><h3>Positioning</h3>{ui.info("")}</div>'
            f'{heads}'
            f'<div class="ldb" aria-busy="true">{rows}</div></div>')


#: THE ROWS (framing 106, DIRECTION §4.1, the mock-ups Vincent validated on 2026-12-21): Volume spot, Volume perps, CVD
#: spot, CVD perps, Open interest, Funding. The order book's gauge, Volatility and RSI 14 leave the column: no order book
#: on the page, RSI and ATR are the chart's indicators
ROWS = ("svol", "act", "cvs", "prs", "pos", "fund")


def column(coin: str, f: "dict | None", *, period: str = "24h", pair: "str | None" = None,
           books: "str | None" = None, series: "str | None" = None, updated_ms: "int | None" = None,
           levels: "str | None" = None) -> str:
    """THE COLUMN (framing 106): its title and the period on one line, the reading line, six rows — a name, a figure and
    its second figure; a curve and one status word. `pair`: Binance spot's pair (Volume spot's and CVD spot's curves);
    `series`: where the desk serves the open interest's series; `levels`: where it serves the positions' levels, None on a
    market not collected, whose Positioning says « Not available ». `books` and `updated_ms` are no longer read."""
    period = period if period in PERIODS else "24h"
    seg = "".join(f'<button type="button" role="tab" data-p="{w}" aria-selected="{"true" if w == period else "false"}">'
                  f"{w}</button>" for w in PERIODS)
    head = f'<div class="mdh"><h2>Market data</h2><div class="mdseg" role="tablist" aria-label="Period">{seg}</div></div>'
    if f is not None:
        #: THE COMBINED LINE OF EACH PERIOD (C11, `readings.combined`), under the period; none when it adds nothing
        for w in PERIODS:
            line = readings.combined(f, w)
            if line:
                cls = " ".join(x for x in ("mdcb", line["side"]) if x)
                head += f'<div class="{cls}" data-p="{w}" title="{h(_inputs(f, w))}">{h(line["words"])}</div>'
    if f is None:
        tiles = "".join(ui.skeleton("div", cls="mdsk") for _ in ROWS)
        return f'<aside class="lp md" id="oimd"><div class="mdin" data-period="{period}">{head}{tiles}</div></aside>'
    gone = absent(coin, f)

    def per(rule, figs) -> tuple:
        return ("".join(pill(rule(w), w) for w in PERIODS),
                "".join(f'<div class="mdw" data-p="{w}">{figs(w)}</div>' for w in PERIODS))
    #: EACH SOURCE BEHIND ITS ⓘ: the spot venues the facts pass names for the period (framing 83, O74), Binance's perps
    spot = (f.get("spot_cvd_source") or {}).get(period) or "Binance spot"
    rows = {}
    p, g = per(lambda w: readings.spot_activity(f, w), lambda w: figures(f, "svol", w))
    rows["svol"] = _card("svol", _named("Volume spot", "Binance spot"), p, g, _curve("svol") if pair else "")
    p, g = per(lambda w: readings.perps_activity(f, w), lambda w: figures(f, "act", w))
    rows["act"] = _card("act", _named("Volume perps"), p, g, _curve("act"))
    p, g = per(lambda w: readings.spot_pressure(f, w), lambda w: figures(f, "cvs", w))
    rows["cvs"] = _card("cvs", _named("CVD spot", spot), p, g, _curve("cvs") if pair else "")
    #: CVD PERPS, NO CURVE: Binance USDⓈ-M, which the browser does not read (C3) — its figure alone
    p, g = per(lambda w: readings.perps_pressure(f, w), lambda w: figures(f, "prs", w))
    rows["prs"] = _card("prs", _named("CVD perps", "Binance USDⓈ-M"), p, g)
    #: THE OI'S QUADRANT (C9): its words the status, its curve in their side
    p, g = per(lambda w: readings.oi_quadrant(f, w), lambda w: figures(f, "pos", w))
    rows["pos"] = _card("pos", _named("Open interest"), p, g, _curve("pos") if series else "")
    #: FUNDING NOW, ITS HISTORY OVER THE PERIOD (green when longs pay, red when shorts do)
    rows["fund"] = _card("fund", _named("Funding"), pill(readings.funding(f)), figures(f, "fund", period), _curve("fund"))
    attrs = (f' data-coin="{h(coin)}"' + (f' data-pair="{h(pair)}"' if pair else "")
             + (f' data-series="{h(series)}"' if series else "") + (f' data-levels="{h(levels)}"' if levels else ""))
    #: NO « UPDATED HH:MM » UNDER THE ROWS (framing 88, C12, Vincent 2026-12-08: « supprimer toutes les mentions qui
    #: mettent quand c'est été updaté »)
    return (f'<aside class="lp md" id="oimd"><div class="mdin" data-period="{period}"{attrs}>{head}'
            + "".join(rows[t] for t in ROWS if t not in gone) + positioning(bool(levels)) + "</div></aside>")


#: THE COLUMN'S SCRIPT, PART OF THE PAGE'S (`asset_page.SCRIPT`): the period; then, ONCE THE CHART IS DRAWN, the curves
#: of the period shown — each read once, another period's when it is chosen; a read that fails leaves its curve empty
#: (the figure stays) — and the header's 24h range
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
//: THE HEADER'S 24H RANGE (framing 106): the low and the high of the last 24 hourly candles, the live one included —
//: the very read of the 24h period's Volume perps curve —, the dot the last close among them; never read, the field
//: leaves (a figure exact or none). ITS ENDS WRITTEN AS THE MARK (`ui.LIVE_JS` `money`, `chart.price_decimals`): five
//: significant figures, six decimals at most, its dollar sign
function range(){var R=document.querySelector("[data-range]");if(!R)return;
  function fmt(x){var a=Math.abs(x),d=a?Math.max(0,Math.min(6,4-Math.floor(Math.log10(a)))):2;
    return "$"+x.toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d});}
  var lo,hi,at,B=R.closest("[data-net]");
  function draw(){R.querySelector("[data-lo]").textContent=fmt(lo);R.querySelector("[data-hi]").textContent=fmt(hi);
    R.querySelector(".rdot").style.left=(hi>lo?Math.min(100,Math.max(0,(at-lo)/(hi-lo)*100)):50).toFixed(1)+"%";}
  candles("1h",24,3600).then(function(cs){cs=cs.slice(-24);lo=Math.min.apply(null,cs.map(function(k){return +k.l;}));
    hi=Math.max.apply(null,cs.map(function(k){return +k.h;}));at=+cs[cs.length-1].c;if(!(hi>=lo&&lo>0))throw 0;
    draw();R.classList.remove("oi-sk");R.removeAttribute("aria-busy");
    //: THE MARK AS IT STREAMS (`ui.LIVE_JS`, « oi-mid »), on the candles' own network, Mainnet's (`HL`): the range
    //: widened to it, the dot on it, never past an end shown under the price. A Testnet mark is another market's price
    if(B&&B.dataset.net==="main")document.addEventListener("oi-mid",function(e){var d=e.detail||{},
      v=d.net==="main"&&d.mids?+d.mids[M.dataset.coin]:NaN;if(!(v>0))return;
      lo=Math.min(lo,v);hi=Math.max(hi,v);at=v;draw();});})
  .catch(function(){var k=R.closest(".krg");if(k)k.remove();});}
//: POSITIONING (framing 106, lot 7): the walls and the liquidation levels around the mark, the fullest the longest bar;
//: their distance from the mark the page shows, written again as it streams; read each minute while the page is seen
var LD=M.querySelector("[data-ld]"),LJ=null,LM=0,LQ=false;
//: WHO HOLDS EACH SIDE (framing 110, Vincent's « Ok » of 2026-12-23; `asset-1280`): the group, its split, the side that leads
var HELD=[["top","Top traders"],["whales","Whales"],["retail","Retail"]],
  HELD_TIP="Top traders: $100K+ all-time closed PnL\nWhales: $1M+ in positions\nRetail: $10K to $100K in positions\n% of dollars in this market\nExcludes market makers, not hedges\nN/A: too few accounts";
function who(n,x){if(!x)return '<div class="ldw"><span>'+n+"</span><i></i><em class=\"na\">N/A</em></div>";
  var l=Math.round(x.long*100),t=[["Longs",x.long_usd,x.long_n],["Shorts",x.short_usd,x.short_n]].map(function(s){
    return s[0]+" "+window.oiLvM(s[1])+", "+s[2].toLocaleString("en-US")+" account"+(s[2]===1?"":"s");}).join("\n");
  return '<div class="ldw" title="'+t+'"><span>'+n+'</span><i class="lsb" style="--l:'+l+'%"></i><em>'+(l===50?"Even":l<50?"Shorts "+(100-l)+"%":"Longs "+l+"%")+"</em></div>";}
function ladder(){if(!LD||!LJ)return;var b=LD.querySelector(".ldb"),j=LJ,e=document.querySelector(".kmk [data-px]"),out;
  if(j.state==="none")j={state:"na"};
  if(!LM&&e&&!e.classList.contains("oi-sk"))LM=parseFloat(e.textContent.replace(/[^0-9.]/g,""))||0;
  if(j.state!=="na"&&!LM)return;
  b.removeAttribute("aria-busy");LD.classList.toggle("old",j.state==="stale");
  LD.querySelector(".oii").dataset.tip=j.state==="na"?"Not available":"From "+j.accounts.toLocaleString("en-US")+" accounts holding "+Math.round(j.share*100)
    +"% of Hyperliquid's "+M.dataset.coin.split(":").pop()+" open interest."+(j.state==="stale"?" Read "+(j.age_min<120?j.age_min+" min":Math.floor(j.age_min/60)+"h")+" ago.":"");
  if(j.held&&j.state!=="na")LD.querySelector(".oii").dataset.tip=HELD_TIP+"\n"+LD.querySelector(".oii").dataset.tip;
  if(j.state==="na"){b.innerHTML='<div class="ldn">Not available</div>';return;}
  var d=Math.max(0,Math.min(6,4-Math.floor(Math.log10(LM)))),rows=[],mx;
  function px(x){return x.toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d});}
  [["liq_above"],["wall_above",1],["wall_below",1],["liq_below"]].forEach(function(k){var w=j[k[0]];if(!w)return;
    var s=Math.round(Math.max(w.longs,1-w.longs)*100),t=Math.round(w.top*100);
    rows.push({w:w,k:k[1]?(w.longs>=.5?"lo":"sh"):"lq",n:k[1]?window.oiLvWho(w):"Liquidations",
      t:(k[1]?s+"% "+(w.longs>=.5?"longs":"shorts"):w.accounts.toLocaleString("en-US")+" account"+(w.accounts>1?"s":""))+(t>=90&&w.accounts>1?", "+t+"% one account":w.accounts===1&&k[1]?", one account":"")});});
  mx=Math.max.apply(null,rows.map(function(r){return r.w.usd;}));rows.sort(function(a,c){return c.w.price-a.w.price;});
  function line(r){var q=(r.w.price/LM-1)*100;return '<div class="ldr '+r.k+'" title="'+r.t+'" style="--w:'+(r.w.usd/mx*100).toFixed(1)+'%"><span>'+px(r.w.price)
    +"</span><span>"+(q<0?"\u2212":"+")+Math.abs(q).toFixed(1)+"%</span><b>"+window.oiLvM(r.w.usd)+"</b><em>"+r.n+"</em></div>";}
  out=rows.filter(function(r){return r.w.price>=LM;}).map(line).join("")+'<div class="ldm"><b>'+px(LM)+"</b><span>Mark</span></div>"
    +rows.filter(function(r){return r.w.price<LM;}).map(line).join("")+(j.held?'<div class="ldg">'+HELD.map(function(x){return who(x[1],j.held[x[0]]);}).join("")+"</div>":"");
  if(b.innerHTML!==out)b.innerHTML=out;}
function levels(){if(!LD||!window.oiLvRead)return;
  window.oiLvRead(M.dataset.levels).then(function(j){LJ=j;ladder();},function(){LJ=LJ?window.oiLvAge(LJ):{state:"na"};ladder();});}
if(LD){document.addEventListener("oi-mid",function(e){var x=e.detail||{},B=document.querySelector("[data-net]"),v=x.net==="main"&&x.mids&&B&&B.dataset.net==="main"?+x.mids[M.dataset.coin]:NaN;
    if(!(v>0))return;LM=v;if(!LQ){LQ=true;setTimeout(function(){LQ=false;ladder();},1000);}});
  setInterval(function(){if(started&&!document.hidden)levels();},60000);}
function start(){if(started)return;started=true;range();load(M.dataset.period);levels();}
//: THE PERIOD: this column alone, never Markets' setting nor the chart's unit
M.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest(".mdseg [data-p]");if(!b)return;
  M.dataset.period=b.dataset.p;M.querySelectorAll(".mdseg [data-p]").forEach(function(x){
    x.setAttribute("aria-selected",x===b?"true":"false");});if(started)load(b.dataset.p);});
window.oiMdPeriod=function(w){var b=M.querySelector('.mdseg [data-p="'+w+'"]');if(b)b.click();};
//: AFTER THE CHART: once its first drawing is painted (the frame after it), else 4 s after the page (a chart that never
//: draws keeps nothing waiting)
function after(){requestAnimationFrame(function(){requestAnimationFrame(function(){setTimeout(start,0);});});}
var c=document.getElementById("oichart");
if(c&&c.oiChart)after();else{if(c)c.addEventListener("oi-drawn",after,{once:true});
  setTimeout(start,4000);}
//: BETWEEN A PHONE AND A COMPUTER WIDE ENOUGH FOR THREE COLUMNS, THE COLUMN IS A TAB UNDER THE CHART (framing 88, lot 2):
//: its content moved into the tab's panel, and back when the screen changes; on a phone it is the page's own tab
//: (framing 106, `asset_page.phone_tabs`)
var mq=window.matchMedia&&window.matchMedia("(min-width:900px) and (max-width:1179px)"),IN=M;
function place(){var t=document.querySelector('.bpanel[data-panel="Market data"]');if(!t||!IN)return;
  if(mq&&mq.matches){if(IN.parentNode!==t)t.appendChild(IN);}else if(IN.parentNode!==A)A.appendChild(IN);}
place();
if(mq){if(mq.addEventListener)mq.addEventListener("change",place);else if(mq.addListener)mq.addListener(place);}
})();
"""

CSS = """
/* MARKET DATA (framing 88, lot 2): the period, then nine tiles of two rows — the name and its pill, the figure and its
   curve */
.md .mdin{padding:12px 10px 20px}
.mdin .mdh h2{margin:4px 4px 10px;font:600 var(--oi-fs-md) var(--oi-font);color:var(--oi-text)}
.mdseg{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:2px;padding:3px;border-radius:10px;background:var(--oi-raise);margin:0 0 10px}
.mdseg button{min-height:30px;border:0;border-radius:8px;background:none;color:var(--oi-sub);font:500 var(--oi-fs-sm) var(--oi-font);cursor:pointer}
.mdseg button[aria-selected="true"]{background:var(--oi-line2);color:var(--oi-text);font-weight:600}
.mdc{border:1px solid var(--oi-line);border-radius:12px;padding:7px 10px;margin-bottom:6px;background:var(--oi-bg)}
.mdc.hot.pos{border-color:rgba(61,214,140,.35)}.mdc.hot.neg{border-color:rgba(240,97,109,.35)}
.mdr{display:flex;align-items:center;justify-content:space-between;gap:4px;min-height:22px}
.mdn{flex:none;color:var(--oi-sub);font-size:var(--oi-fs-sm);white-space:nowrap}.mdn i{font-style:normal}
.mdp{flex:0 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;padding:2px 6px;border-radius:6px;
 background:var(--oi-line);color:var(--oi-soft);font-size:var(--oi-fs-xs);font-weight:600}
.mdp.hot{color:var(--oi-text)}.mdp.hot.pos{color:var(--oi-up);background:rgba(61,214,140,.12)}
.mdp.hot.neg{color:var(--oi-down);background:rgba(240,97,109,.12)}.mdp.na{color:var(--oi-dim);background:none;padding:2px 0}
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
 font:600 var(--oi-fs-sm)/1.35 var(--oi-font)}
.mdcb.pos{background:#13241A;color:var(--oi-up)}.mdcb.neg{background:#2A1418;color:var(--oi-down)}
.mdin[data-period="1h"] .mdcb:not([data-p="1h"]),.mdin[data-period="4h"] .mdcb:not([data-p="4h"]),
.mdin[data-period="24h"] .mdcb:not([data-p="24h"]),.mdin[data-period="7d"] .mdcb:not([data-p="7d"]){display:none}
/* THE OI'S QUADRANT (C9): Short covering and Long liquidation, money leaving, softened (the mock-up's `soft`) */
.mdp.hot.pos.soft{background:transparent;box-shadow:inset 0 0 0 1px #1E3A28}
.mdp.hot.neg.soft{background:transparent;box-shadow:inset 0 0 0 1px #3A1E24}
/* A READING NOT READ SAYS NOTHING IN ITS PILL: its figure says « Not available » once; the tab already names the column */
.mdp.na:not([data-books]){visibility:hidden}
/* IN THE TAB UNDER THE CHART (900 to 1,179 px): the tab names the column; its period switch, in its head, stays */
.bpanel .mdin .mdh h2{display:none}
/* POSITIONING (framing 106, lot 7): a book of four rows around the mark, the bar behind the whole row from its right edge */
.ldh{display:flex;align-items:center;gap:2px;height:36px;padding:0 12px}.ldh h3{margin:0;font:600 var(--oi-fs-xs) var(--oi-font);color:var(--oi-text)}
.ldh .oii{width:24px;height:24px;margin:0}.ldh .oii svg{width:14px;height:14px}
.ldc,.ldr{display:grid;grid-template-columns:52px 44px minmax(0,1fr) 78px;column-gap:6px;align-items:center;height:26px;padding:0 12px;
 color:var(--oi-text);font-size:var(--oi-fs-xs);font-variant-numeric:tabular-nums;letter-spacing:-.02em;white-space:nowrap}
.ldc{height:22px;color:var(--oi-sub)}
.ldr>:nth-child(n+2),.ldc>:nth-child(n+2){text-align:right}.ldr b{font-weight:500}.ldr em{font-style:normal}
.ldr{background:linear-gradient(to left,var(--c) var(--w),transparent var(--w))}
.ldr.lo{--c:rgba(45,212,191,.14)}.ldr.lo em{color:var(--oi-long)}.ldr.sh{--c:rgba(244,114,182,.14)}.ldr.sh em{color:var(--oi-short)}
.ldr.lq{--c:rgba(240,97,109,.14)}.ldr.lq em{color:var(--oi-down)}
.ldm{display:flex;align-items:center;gap:8px;height:28px;margin:2px 0;padding:0 12px;border:solid var(--oi-line);border-width:1px 0;font-size:var(--oi-fs-xs)}
.ldm b{color:var(--oi-text);font-size:var(--oi-fs-sm);font-weight:600;font-variant-numeric:tabular-nums}.ldm span,.ldn{color:var(--oi-sub)}
.ldg{margin-top:6px;padding:4px 0;border-top:1px solid var(--oi-line)}
.ldw{display:grid;grid-template-columns:92px minmax(0,1fr) 72px;column-gap:8px;align-items:center;height:26px;padding:0 12px;font-size:var(--oi-fs-xs);color:var(--oi-text)}
.ldw em{font-style:normal;text-align:right;white-space:nowrap}.ldw em.na{color:var(--oi-sub)}
.ldn{padding:4px 12px;font-size:var(--oi-fs-xs)}.ldp.old .ldb{opacity:.45}.ldsk{display:block;height:20px;margin:4px 12px}
@media (max-width:899px){.ldh{height:44px;padding:0 16px}.ldh h3{font-size:var(--oi-fs-md)}.ldh .oii{width:36px;height:36px}
 .ldc,.ldr{grid-template-columns:76px 64px minmax(0,1fr) 104px;height:36px;padding:0 16px;font-size:var(--oi-fs-md)}.ldc{height:28px;font-size:var(--oi-fs-xs)}
 .ldw{grid-template-columns:104px minmax(0,1fr) 90px;height:34px;padding:0 16px;font-size:var(--oi-fs-md)}
 .ldm{height:36px;padding:0 16px;font-size:var(--oi-fs-md)}.ldm b{font-size:var(--oi-fs-lg)}.ldn{padding:4px 16px;font-size:var(--oi-fs-md)}}
"""
