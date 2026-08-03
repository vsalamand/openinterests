"""Interactive hero-chart brief — a self-contained HTML page.

Renders BTC 4h candles with every computed level overlaid (triggers, value
area, walls, liquidation estimates, options magnets) plus the volume-profile
histogram, using TradingView's open-source Lightweight Charts (vendored +
inlined — no external hosts, so it works inside the artifact sandbox). The
readable brief renders below the chart.

The Python side only assembles strings from `read` + `state`; the chart is
client-side JS. No plotting dependency — the runtime stays stdlib-only.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

from openinterests.read import Read

_VENDOR = Path(__file__).parent / "vendor" / "lightweight-charts.standalone.production.js"


def _esc(s) -> str:
    return html.escape(str(s), quote=True)


def _num(v) -> str:
    """Comma-grouped, trailing-zero-trimmed — matches the audit table's feel."""
    if isinstance(v, bool) or v is None:
        return ""
    if isinstance(v, int) or (isinstance(v, float) and float(v).is_integer()):
        return f"{int(v):,}"
    return f"{v:,.4f}".rstrip("0").rstrip(".")


# --- chart data (pure, testable) ------------------------------------------

def chart_levels(state: dict) -> list[dict]:
    """Overlay price-lines OTHER than the value area (walls / liq / options).

    The weekly value area (VAH=breakout, VAL=breakdown, POC) is handled
    separately in chart_data — the triggers ARE the value-area edges
    (levels.py: bull_trigger=vah, bear_trigger=val), so drawing them again
    here would just duplicate those lines. Each line carries its `source`
    so the legend can explain where it comes from (no 'magic lines').
    """
    ob = state.get("orderbook", {}) or {}
    op = state.get("options", {}) or {}
    # Liquidation clusters relocate to the perps panel; options magnets to the
    # options panel (a later cycle). The price chart keeps only genuine price
    # structure: order-book walls (plus the value-area band + AVWAP elsewhere).
    candidates = [
        (ob.get("top_bid_wall_price"), "Bid wall", "wall", False, "order book"),
        (ob.get("top_ask_wall_price"), "Ask wall", "wall", False, "order book"),
        (op.get("max_pain"), "Max pain", "option", False, "options"),
        (op.get("flip_usd"), "Gamma flip", "option", False, "options"),
    ]
    out = []
    for price, title, role, dashed, source in candidates:
        if price is None:
            continue
        out.append({"price": float(price), "title": title, "role": role,
                    "dashed": dashed, "source": source})
    return out


def chart_data(state: dict) -> dict | None:
    """Everything the JS needs, or None when there's no candle series to draw."""
    series = (state.get("series") or {}).get("candles_4h") or []
    if not series:
        return None
    vp = ((state.get("structure") or {}).get("vp_week") or {})
    buckets = vp.get("buckets") or []
    va_lo, va_hi = vp.get("val"), vp.get("vah")
    vp_out = []
    for b in buckets:
        price = b.get("price")
        in_va = va_lo is not None and va_hi is not None and va_lo <= price <= va_hi
        vp_out.append({"price": price, "vol": b.get("vol", 0), "inVA": bool(in_va),
                       "poc": price == vp.get("poc")})
    return {
        "candles": [{"t": c["t"], "o": c["o"], "h": c["h"], "l": c["l"], "c": c["c"], "v": c["v"]}
                    for c in series],
        "vp": vp_out,
        # the value area: breakout (VAH) / breakdown (VAL) / POC — the folded triggers
        "va": {"val": vp.get("val"), "vah": vp.get("vah"), "poc": vp.get("poc")},
        # two anchored VWAPs (from the recent swing low & high), aligned to candles
        "avwap": (state.get("series") or {}).get("avwap"),
        "levels": chart_levels(state),
        # perps subpanel: OI / funding / CVD time-series + the relocated liq estimate
        "perps": _perps_data(state),
    }


def _perps_data(state: dict) -> dict:
    s = state.get("series", {}) or {}
    lq = state.get("liquidations", {}) or {}
    return {
        "oi": [{"t": x["t"], "v": x["oi_btc"]} for x in (s.get("oi_4h") or [])],
        "funding": [{"t": x["t"], "v": x["fr"]} for x in (s.get("funding_hist") or [])],
        "cvd": [{"t": x["t"], "v": x["cvd"]} for x in (s.get("cvd_4h") or [])],
        "liq": {
            "long_price": lq.get("top_long_price"), "long_btc": lq.get("top_long_btc"),
            "short_price": lq.get("top_short_price"), "short_btc": lq.get("top_short_btc"),
        },
    }


# --- brief body (HTML) ----------------------------------------------------

def _blocks_html(blocks) -> str:
    return "\n".join(f"<p>{_esc(b.prose)}</p>" for b in blocks)


def _levels_html(read: Read) -> str:
    rows = []
    for lv in read.levels:
        arrow = {"up": "↑", "down": "↓"}.get(lv.direction, "•")
        rows.append(
            f'<div class="level"><span class="lvl-head">{arrow} {_esc(lv.trigger.display)} '
            f'· {_esc(lv.distance_pct.display)}% away</span> {_esc(lv.prose_chain)} '
            f'<em>{_esc(lv.guardrail)}</em></div>'
        )
    return "\n".join(rows)


def _md_table_to_html(md: str) -> str:
    """Convert the audit render_full_data markdown (#### headers + | tables |) to HTML."""
    out, in_tbl = [], False
    for line in md.splitlines():
        s = line.strip()
        if s.startswith("#### "):
            if in_tbl:
                out.append("</tbody></table>"); in_tbl = False
            out.append(f"<h4>{_esc(s[5:])}</h4>")
        elif s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if set("".join(cells)) <= set("-: "):  # separator row
                continue
            if not in_tbl:
                out.append('<table class="data"><tbody>'); in_tbl = True
                out.append("<tr>" + "".join(f"<th>{_esc(c)}</th>" for c in cells) + "</tr>")
            else:
                out.append("<tr>" + "".join(f"<td>{_esc(c)}</td>" for c in cells) + "</tr>")
        else:
            if in_tbl:
                out.append("</tbody></table>"); in_tbl = False
            if s:
                out.append(f"<p>{_esc(s)}</p>")
    if in_tbl:
        out.append("</tbody></table>")
    return "\n".join(out)


def _legend_html(data: dict) -> str:
    """A legend naming every line AND its source — so nothing is a 'magic line'."""
    rows = [
        ("up", "Breakout", "top of weekly value"),
        ("down", "Breakdown", "bottom of weekly value"),
        ("value", "POC", "volume profile"),
    ]
    rows += [(lv["role"], lv["title"], lv["source"]) for lv in data.get("levels", [])]
    if data.get("avwap"):
        rows.append(("avwap1", "AVWAP", "from recent swing low"))
        rows.append(("avwap2", "AVWAP", "from recent swing high"))
    pp = data.get("perps") or {}
    if pp.get("oi"):
        rows.append(("wall", "OI", "perps panel — open interest"))
        rows.append(("avwap1", "CVD", "perps panel — spot cumulative"))
    if pp.get("funding"):
        rows.append(("up", "Funding", "perps panel — Binance"))
    items = "".join(
        f'<span class="lg"><i class="sw {r}"></i>{_esc(n)} <em>{_esc(s)}</em></span>'
        for r, n, s in rows
    )
    return f'<div class="legend">{items}</div>'


def _liq_caption(data: dict) -> str:
    """The relocated liquidation-estimate clusters, labelled as an estimate."""
    liq = (data.get("perps") or {}).get("liq") or {}
    lp, sp = liq.get("long_price"), liq.get("short_price")
    if lp is None and sp is None:
        return ""
    bits = []
    if lp is not None:
        bits.append(f'longs ~{_num(lp)} ({_num(liq.get("long_btc"))} BTC)')
    if sp is not None:
        bits.append(f'shorts ~{_num(sp)} ({_num(liq.get("short_btc"))} BTC)')
    return ('<p class="liqcap"><strong>Liquidation estimate</strong> '
            '(leverage map, not observed): ' + ' · '.join(bits) + '</p>')


def render_interactive_html(read: Read, state: dict | None = None) -> str:
    m, v = read.meta, read.validity
    data = chart_data(state) if state else None
    lib = _VENDOR.read_text(encoding="utf-8")

    # brief body
    parts = [
        f'<header><h1>Edge Brief · {_esc(m.datetime_display)}</h1>',
        f'<p class="thesis-h">{_esc(read.bias)}</p>',
        f'<p class="snap">{_esc(v.snapshot)} {_esc(v.horizon)} {_esc(v.spot_display)}</p></header>',
        f'<p class="verdict">{_esc(read.verdict.prose)}</p>',
    ]
    if data:
        parts.append(
            '<figure class="chart">'
            '<div class="chart-wrap"><div id="lwc"></div>'
            '<canvas id="vp"></canvas>'
            f'<span class="sym">{_esc(m.asset)} · 4h</span></div>'
            + _legend_html(data)
            + _liq_caption(data)
            + '<figcaption>Pinch/scroll to zoom · the value-area band is the breakout/breakdown structure</figcaption></figure>')
    else:
        parts.append('<p class="chart-missing">Chart unavailable — no candle series in this facts file.</p>')
    parts.append('<h3>The levels that matter</h3>')
    parts.append(_levels_html(read))
    parts.append(f'<p class="changed"><strong>What changed:</strong> {_esc(m.change_note)}</p>')
    parts.append('<h3>The story</h3>')
    parts.append(_blocks_html(read.story))
    if read.bias_check:
        parts.append(f'<details><summary>Bias check</summary>{_blocks_html(read.bias_check)}</details>')
    # under the hood
    hood = [f'<p><strong>Frame.</strong> {_esc(m.dominant_block)} Promotes otherwise: {_esc(m.promotion_check)}</p>']
    if state:
        from openinterests.renderers.audit import render_coverage, render_full_data
        hood.append(f'<p class="cov">{_esc(render_coverage(state))}</p>')
        hood.append(_md_table_to_html(render_full_data(state)))
    parts.append(f'<details><summary>Under the hood — full data</summary>{"".join(hood)}</details>')
    parts.append(f'<footer>Lexicon v{_esc(m.lexicon_version)} · state: <code>{_esc(m.state_path)}</code> '
                 f'· {_esc(m.frame_note)}. <em>Descriptive, not investment advice.</em></footer>')
    body = "\n".join(parts)

    data_json = json.dumps(data) if data else "null"
    return f"""<title>Edge Brief · {_esc(m.asset)} · {_esc(m.datetime_display)}</title>
<style>{_CSS}</style>
<main>
{body}
</main>
<script>{lib}</script>
<script>
const DATA = {data_json};
{_CHART_JS}
</script>
"""


_CSS = """
:root{
  --bg:#f7f7f5; --panel:#fff; --fg:#1a1c1e; --muted:#5b6066; --line:#e3e2dd;
  --accent:#b7791f; --value:#8a7a52; --wall:#2a9d8f; --liq:#c0504d; --option:#7b5ea7;
  --avwap1:#2f77c0; --avwap2:#c06a2f; --up:#2f9e6f; --down:#c0504d;
}
@media (prefers-color-scheme:dark){
  :root{ --bg:#131517; --panel:#1a1d20; --fg:#e8e6e1; --muted:#9aa0a6; --line:#2a2e33;
    --accent:#e0a458; --value:#c2b08a; --wall:#4fd1b8; --liq:#e07a77; --option:#b295d6;
    --avwap1:#5c9fe0; --avwap2:#e0955c; --up:#43c58a; --down:#e07a77; }
}
:root[data-theme="light"]{ --bg:#f7f7f5; --panel:#fff; --fg:#1a1c1e; --muted:#5b6066; --line:#e3e2dd;
  --accent:#b7791f; --value:#8a7a52; --wall:#2a9d8f; --liq:#c0504d; --option:#7b5ea7; --avwap1:#2f77c0; --avwap2:#c06a2f; --up:#2f9e6f; --down:#c0504d; }
:root[data-theme="dark"]{ --bg:#131517; --panel:#1a1d20; --fg:#e8e6e1; --muted:#9aa0a6; --line:#2a2e33;
  --accent:#e0a458; --value:#c2b08a; --wall:#4fd1b8; --liq:#e07a77; --option:#b295d6; --avwap1:#5c9fe0; --avwap2:#e0955c; --up:#43c58a; --down:#e07a77; }
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);
  font:15px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  -webkit-text-size-adjust:100%;}
main{max-width:760px;margin:0 auto;padding:22px 18px 60px;}
header h1{font-size:.82rem;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:var(--muted);margin:0 0 10px}
.thesis-h{font-size:1.5rem;font-weight:700;line-height:1.25;margin:.1em 0 .3em;text-wrap:balance}
.snap{color:var(--muted);font-size:.9rem;font-style:italic;margin:0 0 18px}
.verdict{font-size:1.06rem;font-weight:600;background:var(--panel);border:1px solid var(--line);
  border-left:3px solid var(--accent);border-radius:8px;padding:14px 16px;margin:0 0 22px}
figure.chart{margin:0 0 24px}
.chart-wrap{position:relative}
#lwc{width:100%;height:560px;background:var(--panel);border:1px solid var(--line);border-radius:8px;overflow:hidden}
#vp{position:absolute;top:0;right:1px;height:330px;width:22%;pointer-events:none}
.liqcap{font-size:.8rem;color:var(--muted);margin:8px 2px 0}
.liqcap strong{color:var(--liq)}
.sym{position:absolute;top:10px;left:12px;font-size:.82rem;font-weight:700;letter-spacing:.03em;
  color:var(--fg);background:color-mix(in srgb,var(--panel) 78%,transparent);padding:2px 8px;border-radius:5px;pointer-events:none}
.legend{display:flex;flex-wrap:wrap;gap:6px 14px;margin:10px 2px 0;font-size:.78rem}
.legend .lg{display:inline-flex;align-items:center;gap:5px;white-space:nowrap}
.legend .lg em{color:var(--muted);font-style:normal}
.legend .sw{width:12px;height:3px;border-radius:2px;display:inline-block;flex:none}
.sw.up{background:var(--up)} .sw.down{background:var(--down)} .sw.value{background:var(--value)}
.sw.wall{background:var(--wall)} .sw.liq{background:var(--liq);height:0;border-top:2px dashed var(--liq)}
.sw.option{background:var(--option)} .sw.avwap1{background:var(--avwap1)} .sw.avwap2{background:var(--avwap2)}
figcaption{color:var(--muted);font-size:.8rem;margin-top:10px;text-align:center}
.chart-missing{color:var(--muted);font-style:italic;padding:20px;border:1px dashed var(--line);border-radius:8px;text-align:center;margin:0 0 24px}
h3{font-size:.8rem;font-weight:600;letter-spacing:.05em;text-transform:uppercase;color:var(--muted);
  border-bottom:1px solid var(--line);padding-bottom:6px;margin:26px 0 12px}
.level{margin:0 0 12px}
.lvl-head{font-weight:700;font-variant-numeric:tabular-nums}
.level em{color:var(--muted);font-size:.9rem}
.changed{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:10px 14px;margin:16px 0}
p{margin:0 0 12px}
details{margin:18px 0;border:1px solid var(--line);border-radius:8px;background:var(--panel)}
summary{cursor:pointer;padding:12px 16px;font-weight:600;font-size:.82rem;letter-spacing:.04em;text-transform:uppercase;color:var(--muted)}
details[open]{padding-bottom:8px}
details>*:not(summary){padding:0 16px}
details p{margin:0 0 12px}
h4{font-size:.9rem;margin:16px 16px 6px}
table.data{width:calc(100% - 32px);margin:0 16px 12px;border-collapse:collapse;font-size:.86rem;font-variant-numeric:tabular-nums}
table.data td,table.data th{border-bottom:1px solid var(--line);padding:4px 8px;text-align:left;vertical-align:top}
table.data th{color:var(--muted);font-weight:600}
.cov{color:var(--muted);font-size:.85rem;padding:0 16px}
footer{color:var(--muted);font-size:.82rem;margin-top:30px;border-top:1px solid var(--line);padding-top:14px}
code{font-size:.85em}
"""


_CHART_JS = """
if (DATA) {
  const LC = LightweightCharts;
  const css = getComputedStyle(document.documentElement);
  const c = n => css.getPropertyValue(n).trim();
  function palette(){
    const g = getComputedStyle(document.documentElement);
    const p = n => g.getPropertyValue(n).trim();
    return { bg:p('--panel'), fg:p('--fg'), line:p('--line'), muted:p('--muted'),
      up:p('--up'), down:p('--down'), avwap1:p('--avwap1'), avwap2:p('--avwap2'),
      role:{value:p('--value'), wall:p('--wall'), liq:p('--liq'), option:p('--option')} };
  }
  let P = palette();
  const el = document.getElementById('lwc');
  const chart = LC.createChart(el, {
    autoSize:true,
    layout:{ background:{type:LC.ColorType.Solid, color:P.bg}, textColor:P.fg, fontFamily:'inherit' },
    grid:{ vertLines:{color:P.line}, horzLines:{color:P.line} },
    rightPriceScale:{ borderColor:P.line, scaleMargins:{top:0.08, bottom:0.24} },
    timeScale:{ borderColor:P.line, timeVisible:true, secondsVisible:false },
    crosshair:{ mode:LC.CrosshairMode.Normal },
  });
  const candle = chart.addSeries(LC.CandlestickSeries, {
    upColor:P.up, downColor:P.down, borderVisible:false, wickUpColor:P.up, wickDownColor:P.down });
  candle.setData(DATA.candles.map(k=>({time:k.t, open:k.o, high:k.h, low:k.l, close:k.c})));
  const vol = chart.addSeries(LC.HistogramSeries, { priceScaleId:'', priceFormat:{type:'volume'} });
  vol.priceScale().applyOptions({ scaleMargins:{top:0.82, bottom:0} });
  vol.setData(DATA.candles.map(k=>({time:k.t, value:k.v, color:(k.c>=k.o?P.up:P.down)+'66'})));

  // Anchored VWAPs from the recent swing low & high (aligned to candles by index).
  const avw = DATA.avwap;
  let avLow=null, avHigh=null;
  if (avw) {
    avLow = chart.addSeries(LC.LineSeries, {color:P.avwap1, lineWidth:2,
      priceLineVisible:false, lastValueVisible:false, crosshairMarkerVisible:false});
    avLow.setData(DATA.candles.map((k,i)=>({time:k.t, value:avw.from_swing_low[i]})).filter(p=>p.value!=null));
    avHigh = chart.addSeries(LC.LineSeries, {color:P.avwap2, lineWidth:2,
      priceLineVisible:false, lastValueVisible:false, crosshairMarkerVisible:false});
    avHigh.setData(DATA.candles.map((k,i)=>({time:k.t, value:avw.from_swing_high[i]})).filter(p=>p.value!=null));
  }

  // Perps subpanel — OI + CVD in pane 1 (dual scale), funding in pane 2.
  // LWC v5 native panes share the price chart's time axis.
  const pp = DATA.perps;
  let oiS=null, cvdS=null, fundS=null;
  if (pp && pp.oi && pp.oi.length) {
    oiS = chart.addSeries(LC.LineSeries, {color:P.role.wall, lineWidth:2,
      priceLineVisible:false, lastValueVisible:true,
      priceFormat:{type:'volume'}, title:'OI'}, 1);
    oiS.setData(pp.oi.map(x=>({time:x.t, value:x.v})));
    cvdS = chart.addSeries(LC.LineSeries, {color:P.avwap1, lineWidth:2, priceScaleId:'cvd',
      priceLineVisible:false, lastValueVisible:false, title:'CVD'}, 1);
    cvdS.priceScale().applyOptions({scaleMargins:{top:0.15, bottom:0.15}});
    cvdS.setData(pp.cvd.map(x=>({time:x.t, value:x.v})));
    if (pp.funding && pp.funding.length) {
      fundS = chart.addSeries(LC.HistogramSeries, {priceFormat:{type:'percent'}, title:'Funding'}, 2);
      fundS.setData(pp.funding.map(x=>({time:x.t, value:x.v*100, color:(x.v>=0?P.up:P.down)+'aa'})));
    }
    const panes = chart.panes();
    if (panes[0]) panes[0].setStretchFactor(3.0);
    if (panes[1]) panes[1].setStretchFactor(1.2);
    if (panes[2]) panes[2].setStretchFactor(0.9);
  }

  let priceLines = [];
  function drawLevels(){
    priceLines.forEach(pl=>candle.removePriceLine(pl)); priceLines = [];
    // Value area = the folded triggers: VAH is the breakout, VAL the breakdown.
    const va = DATA.va || {};
    if (va.vah!=null) priceLines.push(candle.createPriceLine({price:va.vah, color:P.up,
      lineWidth:2, lineStyle:LC.LineStyle.Solid, axisLabelVisible:true, title:'Breakout'}));
    if (va.val!=null) priceLines.push(candle.createPriceLine({price:va.val, color:P.down,
      lineWidth:2, lineStyle:LC.LineStyle.Solid, axisLabelVisible:true, title:'Breakdown'}));
    if (va.poc!=null) priceLines.push(candle.createPriceLine({price:va.poc, color:P.role.value,
      lineWidth:1, lineStyle:LC.LineStyle.Dotted, axisLabelVisible:true, title:'POC'}));
    DATA.levels.forEach(L=>{
      priceLines.push(candle.createPriceLine({ price:L.price, color:P.role[L.role]||P.muted,
        lineWidth:1, lineStyle:(L.dashed?LC.LineStyle.Dashed:LC.LineStyle.Solid),
        axisLabelVisible:true, title:L.title }));
    });
  }
  drawLevels();
  chart.timeScale().fitContent();

  // Volume-profile histogram, right-aligned, mapped to the price axis.
  const vpc = document.getElementById('vp');
  const ctx = vpc.getContext('2d');
  const maxv = Math.max(1, ...DATA.vp.map(b=>b.vol));
  function drawVP(){
    const dpr = window.devicePixelRatio||1;
    const w = vpc.clientWidth||1, h = vpc.clientHeight||1;
    vpc.width = w*dpr; vpc.height = h*dpr; ctx.setTransform(dpr,0,0,dpr,0,0);
    ctx.clearRect(0,0,w,h);
    if(!DATA.vp.length) return;
    // bar height ~ price-bucket spacing in px
    const ys = DATA.vp.map(b=>candle.priceToCoordinate(b.price));
    let step = 6;
    for(let i=1;i<ys.length;i++){ if(ys[i]!=null&&ys[i-1]!=null){ step = Math.abs(ys[i]-ys[i-1])||step; break; } }
    const bh = Math.max(2, step-1);
    DATA.vp.forEach((b,i)=>{
      const y = ys[i]; if(y==null) return;
      const bw = (b.vol/maxv)*w*0.94;
      ctx.fillStyle = b.poc ? P.role.trigger+'cc' : (b.inVA ? P.role.value+'88' : P.muted+'44');
      ctx.fillRect(w-bw, y-bh/2, bw, bh);
    });
  }
  chart.timeScale().subscribeVisibleTimeRangeChange(drawVP);
  chart.subscribeCrosshairMove(()=>{});
  new ResizeObserver(drawVP).observe(el);
  requestAnimationFrame(()=>{ drawVP(); setTimeout(drawVP, 80); });

  // Re-theme on light/dark switch (matchMedia + the artifact's data-theme toggle).
  function retheme(){
    P = palette();
    chart.applyOptions({ layout:{background:{type:LC.ColorType.Solid,color:P.bg},textColor:P.fg},
      grid:{vertLines:{color:P.line},horzLines:{color:P.line}},
      rightPriceScale:{borderColor:P.line}, timeScale:{borderColor:P.line} });
    candle.applyOptions({upColor:P.up,downColor:P.down,wickUpColor:P.up,wickDownColor:P.down});
    vol.setData(DATA.candles.map(k=>({time:k.t, value:k.v, color:(k.c>=k.o?P.up:P.down)+'66'})));
    if(avLow) avLow.applyOptions({color:P.avwap1});
    if(avHigh) avHigh.applyOptions({color:P.avwap2});
    if(oiS) oiS.applyOptions({color:P.role.wall});
    if(cvdS) cvdS.applyOptions({color:P.avwap1});
    drawLevels(); drawVP();
  }
  window.matchMedia('(prefers-color-scheme:dark)').addEventListener('change', retheme);
  new MutationObserver(retheme).observe(document.documentElement, {attributes:true, attributeFilter:['data-theme']});
}
"""
