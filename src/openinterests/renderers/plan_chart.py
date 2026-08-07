"""Plan chart: the trade card as ONE image, attached to the Telegram brief.

Reader ask (2026-08-02): a chart to SEE the card's trade — TradingView being
the standard, this renders with TradingView's open-source Lightweight Charts
(vendored, same lib as renderers/interactive.py), then a headless Chromium
screenshot turns it into a PNG for Telegram sendPhoto.

UX contract (mobile, dark, 2-second read):
  - last ~8 days of 4h candles for context, nothing else — no volume, no
    indicators; the PLAN is the story;
  - the two triggers as solid lines (green up / red down), each branch's
    first target dashed in its side's color, stops dotted in one red;
  - header: asset · product · timestamp, and the no-trade zone in words;
  - footer: the candle rule ("4-hour candle close · a wick doesn't count").

Everything is deterministic from (state, read) — the LLM never touches it.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

_VENDOR = Path(__file__).parent / "vendor" / "lightweight-charts.standalone.production.js"

#: 3:2 renders well inline in Telegram; scale factor 2 keeps text crisp.
WIDTH, HEIGHT = 1080, 720
#: Visible 4h candles per product. 48 (8 days) left a swing chart too tight
#: to show any structure — a channel or a compression needs weeks, and the
#: comparison chart the reader shared spans about four (2026-08-06). The
#: intraday product keeps the short window: its horizon is ~12 hours.
_CANDLES = {"swing": 90, "intraday": 48}
_CANDLES_DEFAULT = 48


def _branches(read) -> list:
    """[(direction, trigger, target, inv, grade, rr), ...] — structured
    endpoints only; grade = the EFFECTIVE grade (deterministic demotion)."""
    from openinterests.read import branch_rr, effective_grade, friction_for
    friction = friction_for(read.meta.cadence)
    out = []
    for lv in read.levels:
        if lv.first_target is None or lv.invalidation is None:
            continue
        rr = branch_rr(lv)
        out.append((lv.direction, float(lv.trigger.value),
                    float(lv.first_target.value), float(lv.invalidation.value),
                    effective_grade(lv, friction), round(rr, 1) if rr else None))
    return out


def plan_caption(read) -> str:
    """Telegram caption under the image: the plan, one branch per block.

    It used to be a single run-on line of eleven values — unreadable on a
    phone (Vincent 2026-08-06: "très peu lisible, il manque d'aération").
    Now it breathes: the zone, then one two-line block per branch, in the
    brief's own vocabulary (target/stop, ratio NET of friction, and the
    same observation-only verdict the Decision Box gives — the caption
    used to advertise "R:R 2" for a branch the brief called untradable).
    """
    from openinterests.read import friction_for
    friction = friction_for(read.meta.cadence)
    br = _branches(read)
    ups = [b for b in br if b[0] == "up"]
    dns = [b for b in br if b[0] == "down"]
    scale = max((b[1] for b in br), default=0.0)
    out = []
    if ups and dns:
        out.append(f"No-trade zone {_fmt_px(dns[0][1], scale)}"
                   f"–{_fmt_px(ups[0][1], scale)}")
        out.append("")
    for d, trig, tgt, inv, grade, rr in ups + dns:
        arrow = "▲" if d == "up" else "▼"
        side = "Long" if d == "up" else "Short"
        cmp_ = ">" if d == "up" else "<"
        out.append(f"{arrow} {side} {cmp_} {_fmt_px(trig, scale)}")
        net = (rr - friction) if rr else None
        tail = (f"   target {_fmt_px(tgt, scale)} · stop {_fmt_px(inv, scale)}")
        if net is not None:
            tail += (f" · net {net:.1f}" if net >= 2.0
                     else f" · net {net:.1f} — observation only")
        out.append(tail)
        out.append("")
    return "\n".join(out).strip()


def _fmt_px(px: float, scale: float) -> str:
    """Chart-label price: display rounding at the asset's scale — the
    vision review (2026-08-05) flagged "62,228.8" as noise on a BTC chart.
    The line itself stays at the exact price; only the LABEL rounds."""
    if scale >= 5000:
        return f"{px:,.0f}"
    if scale >= 100:
        return f"{px:,.10g}"
    return f"{px:,.2f}"


#: The single neutral hue every STRUCTURE element uses. The plan owns
#: colour (green long, red short); context owns grey. A reviewer could not
#: tell an AVWAP from a target when both were saturated (V-03).
STRUCTURE_COLOR = "#7c848c"

#: ONE colour for every stop, both sides. Per-side stop hues made the long
#: stop a dim green — the same style as its target, which the round-3
#: review read as a TP. A stop is danger; danger is red, and which stop it
#: is belongs to the label.
STOP_COLOR = "#d1544f"


def _structure_lines(state: dict, spot: float, zone: "list | None",
                     scale: float) -> list:
    """Deterministic STRUCTURE for the brief chart (Vincent 2026-08-06,
    from a chart whose hand-drawn channel showed WHY a level mattered):
    our equivalent has to be computed, not drawn — the weekly value area
    and the anchored VWAPs. Two rules keep it from becoming clutter: the
    value area is skipped when it duplicates the no-trade band, and only
    the anchored VWAP nearest spot is drawn."""
    st = (state or {}).get("structure") or {}
    out = []
    vp = st.get("vp_week") or {}
    val, vah = vp.get("val"), vp.get("vah")
    if isinstance(val, (int, float)) and isinstance(vah, (int, float)):
        dup = (zone and abs(float(zone[0]) - val) / spot < 0.0015
               and abs(float(zone[1]) - vah) / spot < 0.0015)
        if not dup:
            out.append({"band": [float(val), float(vah)],
                        "label": "weekly value area"})
    avwaps = [v for v in (st.get("avwap_low_usd"), st.get("avwap_high_usd"))
              if isinstance(v, (int, float))]
    if avwaps:
        px = min(avwaps, key=lambda v: abs(v - spot))
        # Vincent's V-07 ruling (2026-08-07): the number of lines is not
        # the point, reader UX is. So structure does not compete with the
        # plan — one neutral grey, thin and dotted, against the plan's
        # saturated green/red. Context reads as context.
        out.append({"price": float(px), "color": STRUCTURE_COLOR, "style": 2,
                    "width": 1, "title": "AVWAP", "axis": False})
    return out


def plan_chart_html(state: dict, read,
                    filled: "list | None" = None,
                    variant: str = "brief") -> "str | None":
    """`filled`: [{"direction","entry","ts"}] — live FILLED cards.

    `variant` follows the product split (2026-08-06): "brief" draws the
    plan a reader decides on — triggers, targets, stops and the
    deterministic structure behind them, no positions; "agent" draws the
    book — the same plan plus the IN lines of filled cards."""
    series = (state.get("series") or {})
    cadence = read.meta.cadence or ""
    # A day trader reads 15-minute candles, not 4-hour ones (Vincent
    # 2026-08-06). Display only: the TRIGGER rule stays the 4-hour candle
    # close, pre-registered and frozen until the round-1 verdict — the
    # footer says so. Swing keeps 4h, where its horizon lives.
    if "intraday" in cadence and series.get("candles_15m"):
        candles, tf_label, n_candles = series["candles_15m"], "15m", 96
    else:
        candles, tf_label = series.get("candles_4h") or [], "4h"
        n_candles = next((v for k, v in _CANDLES.items() if k in cadence),
                         _CANDLES_DEFAULT)
    branches = _branches(read)
    if len(candles) < 10 or not branches:
        return None
    rows = [{"time": c["t"], "open": c["o"], "high": c["h"],
             "low": c["l"], "close": c["c"]} for c in candles[-n_candles:]]
    scale = float(candles[-1]["c"])

    # Trader vocabulary on the lines (reader ask 2026-08-02: "les textes
    # doivent être au niveau attendu par un trader"): the axis chip already
    # carries the exact price, so titles carry the SEMANTICS — side + setup
    # grade on the trigger, TP / SL with their side.
    # NO LINE PAINTS AN AXIS CHIP any more (2026-08-07). The library draws
    # a chip's title ON the price scale, over the scale's own numbers —
    # "LONG · B · IN chevauche 64900 et masque 65000", reported at EVERY
    # vision review since 2026-08-05 and unfixable from my side, because
    # the chip and the scale are both painted on the library's canvas.
    # With chips off, the axis shows prices only and every title goes
    # through the one in-chart queue, which measures and de-collides.
    # `axis` survives as the flag that decides side and emphasis.
    # Vision review 2026-08-05 (3/5): SL lines were "quasi invisible"
    # (thin gray dotted, lost in the candles) — brighter + width 2 now.
    lines = []
    for d, trig, tgt, inv, grade, rr in branches:
        side = "#43c58a" if d == "up" else "#e07a77"
        word = "LONG" if d == "up" else "SHORT"
        # The A/B/C grade is trading-layer: it left the Decision Box with
        # the product split, so it leaves the BRIEF chart too (2026-08-06).
        # "LONG · B 64,900" reads as "Buy 64,900" (round-4 review) — the
        # one letter that must never be mistaken for a side. Spell it.
        g = f" · grade {grade}" if grade and variant == "agent" else ""
        # The price rides the TITLE now. It used to live on the axis chip,
        # and taking the chips away took it with them — "prix absents sur
        # les étiquettes de triggers" landed in the very next review
        # (2026-08-07). Solid and thick, so a trigger never reads as the
        # no-trade band's dotted border it often sits on.
        lines.append({"price": trig, "color": side, "style": 0, "width": 3,
                      "title": f"{word}{g} {_fmt_px(trig, scale)}",
                      "axis": True})
        # TARGET vs STOP is the pair the reviewers keep confusing — both
        # thin, both broken, and on the short side both red ("TP short
        # 62,229 peut se lire comme un stop", round 4, on two charts).
        # Line style alone cannot fix it: there are three roles, two sides
        # and two hues. So the LABEL carries the role as a glyph, which is
        # what the reviewers themselves proposed twice. Widths go to 2 —
        # "traits pointillés trop fins (1px) pour Telegram mobile".
        lines.append({"price": tgt, "color": side, "style": 2, "width": 2,
                      "title": f"◎ TP {word.lower()} {_fmt_px(tgt, scale)}",
                      "axis": False})
        # THREE roles, three unmistakable styles (round-3 vision review,
        # every chart: "lignes toutes fines et pointillées, TP/SL/triggers
        # et AVWAP se ressemblent", and worse, "SL long en vert pointillé =
        # même style que TP long"). Trigger = solid thick in its side's
        # colour, target = thin dashed in the same colour, stop = ONE
        # danger red, dotted, medium. A stop must never read as a target;
        # telling the two stops apart is the label's job, not the hue's.
        lines.append({"price": inv, "color": STOP_COLOR, "style": 1,
                      "width": 2,
                      "title": f"✕ SL {word.lower()} {_fmt_px(inv, scale)}",
                      "axis": False})
    # Both branches often share a stop level — one line, one merged label,
    # instead of two stacked boxes.
    stops = [ln for ln in lines if ln["title"].startswith("✕ SL")]
    if len(stops) == 2 and stops[0]["price"] == stops[1]["price"]:
        stops[0]["title"] = f"✕ SL both {_fmt_px(stops[0]['price'], scale)}"
        lines.remove(stops[1])
    # Live filled positions: an IN line in blue — the chart is also the
    # position tracker, not only the plan.
    for f in (filled or []) if variant == "agent" else []:
        entry = f.get("entry")
        if entry is None:
            continue
        word = "long" if f.get("direction") == "long" else "short"
        # A waiting card is a pending decision, drawn thinner and named for
        # what it is (agent chart covers the whole book, 2026-08-06).
        wait = bool(f.get("waiting"))
        lines.append({"price": float(entry), "color": "#5c9fe0",
                      "style": 3 if not wait else 1, "width": 2 if not wait else 1,
                      # With its ENTRY price: "IN long" alone left the
                      # reader asking at what (round-4 review).
                      "title": (f"IN {word} {_fmt_px(float(entry), scale)}"
                                if not wait
                                else f"waiting {word} {_fmt_px(float(entry), scale)}"),
                      "axis": True})
    # A fill sits AT its trigger: two axis chips at one price stacked
    # unreadably (vision review) — merge the IN chip into the trigger's.
    chips = [ln for ln in lines if ln["axis"]]
    for in_ln in [ln for ln in chips if ln["title"].startswith("IN ")]:
        twin = next((ln for ln in chips if ln is not in_ln
                     and ln["price"] == in_ln["price"]), None)
        if twin is not None:
            twin["title"] += " · IN"
            twin["color"] = "#5c9fe0"
            lines.remove(in_ln)

    ups = [b for b in branches if b[0] == "up"]
    dns = [b for b in branches if b[0] == "down"]
    zone = (f"No-trade zone {dns[0][1]:,.10g}–{ups[0][1]:,.10g}"
            if ups and dns else "")
    m = read.meta
    if "intraday" in cadence:
        profile, candle_rule = "Day Trade", "4-hour candle close"
    elif "swing" in cadence:
        profile, candle_rule = "Swing", "daily candle close"
    else:
        profile, candle_rule = "Edge", "4-hour candle close"

    # Axis precision a trader expects: BTC ticks whole dollars ("65,450",
    # never "65450.00"); mid-priced assets keep the half-point grid.
    last_close = float(candles[-1]["c"])
    if last_close >= 5000:
        precision, minmove = 0, 1
    elif last_close >= 100:
        precision, minmove = 1, 0.5
    else:
        precision, minmove = 2, 0.01

    zone_px = ([dns[0][1], ups[0][1]] if ups and dns else None)
    spot_ref = float((state.get("structure") or {}).get("spot_usd") or last_close)
    struct = (_structure_lines(state, spot_ref, zone_px, scale)
              if variant == "brief" else [])
    lines += [s for s in struct if "price" in s]
    va_band = next((s["band"] for s in struct if "band" in s), None)
    # THE CURRENT PRICE IS THE LIBRARY'S JOB, not mine (round-3 review,
    # asked for on the BTC chart — "pas de marqueur de prix courant sur
    # l'axe droit" — and its mirror image on the ETH one — "ligne spot
    # redondante avec le prix du titre"). Lightweight Charts draws exactly
    # that: a dashed line at the last close plus a price tag on the scale,
    # the TradingView standard every trader already reads.
    # It was switched off in August because its chip stacked on the
    # triggers' chips. There are no trigger chips any more, so the reason
    # is gone — and a hand-drawn spot line cost one more dotted line among
    # dotted lines, one more label in the pile, and doubled whatever line
    # already sat at that price.
    # Spot moved off the price axis into the header: its last-value chip
    # stacked on the trigger chip whenever price sat at the trigger
    # (vision review 2026-08-05 — "LONG·C / 64300 / 64286 empilés").
    spot_usd = (state.get("structure") or {}).get("spot_usd") or last_close
    spot_line = f"spot {_fmt_px(float(spot_usd), scale)}"
    # The A/B/C grade and the IN marker read as unexplained codes on the
    # axis chips (vision review 2026-08-06) — one legend line in the footer.
    # The footer carries the one rule that decides whether a wick counts,
    # and it was called "trop longue et petite pour mobile" twice. The
    # glyphs are self-evident from the labels (✕ SL / ◎ TP); the grade
    # is spelled out on the line itself now.
    legend = (" · IN = position filled" if filled and variant == "agent"
              else "")
    lib = _VENDOR.read_text(encoding="utf-8")
    data = json.dumps({"rows": rows, "lines": lines, "zone": zone_px,
                       "va": va_band,
                       "precision": precision, "minmove": minmove,
                       "structure": STRUCTURE_COLOR},
                      # The page is UTF-8 and the labels carry glyphs (✕ SL,
                      # ◎ TP): \u-escapes would ship as literal text.
                      ensure_ascii=False)
    return f"""<!doctype html><meta charset="utf-8">
<style>
  html,body{{margin:0;background:#131517;color:#e8e6e1;
    font:14px/1.4 -apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}}
  #wrap{{position:fixed;inset:0}}
  header{{position:absolute;top:0;left:0;right:0;height:44px;
    display:flex;justify-content:space-between;align-items:center;
    padding:0 18px;box-sizing:border-box}}
  header b{{font-size:19px;letter-spacing:.02em}}
  header span{{color:#9aa0a6;font-size:17px}}
  #zone{{color:#e0a458;font-size:15px;font-weight:600}}
  #lwc{{position:absolute;top:44px;bottom:36px;left:0;right:0}}
  footer{{position:absolute;bottom:0;left:0;right:0;height:36px;
    color:#c8ced5;font-size:17px;padding:0 18px;box-sizing:border-box;
    display:flex;justify-content:space-between;align-items:center}}
</style>
<div id="wrap">
  <header><span><b>{m.asset}</b> · {profile} plan · {spot_line}</span>
    <span id="zone">{zone}</span>
    <span>{m.datetime_display}</span></header>
  <div id="lwc"></div>
  <footer><span>Trigger = {candle_rule}, a wick doesn't count · {tf_label} candles · UTC{legend}</span></footer>
</div>
<script>{lib}</script>
<script>
const D = {data};
const LC = LightweightCharts;
const chart = LC.createChart(document.getElementById('lwc'), {{
  autoSize: true,
  layout: {{ background: {{type: LC.ColorType.Solid, color: '#131517'}},
            textColor: '#e8e6e1', fontSize: 17 }},
  grid: {{ vertLines: {{color: '#2a2e33'}}, horzLines: {{color: '#2a2e33'}} }},
  rightPriceScale: {{ borderColor: '#2a2e33' }},
  timeScale: {{ borderColor: '#2a2e33', timeVisible: true, secondsVisible: false }},
  handleScroll: false, handleScale: false,
}});
// The scale must include the plan lines, not just the candles — the first
// render clipped both targets out of view. A line farther than 8% from the
// last close would squash the candles into a ribbon: it stays off-scale
// (the caption still carries its number).
// The CANDLES own the frame (reader comparison 2026-08-06: a far target
// stretched the axis until the price action was squashed into a ribbon and
// half the image was empty). A plan line joins the scale only while it stays
// inside a modest extension of the candle range; anything beyond clips to
// the edge with a marker, and the caption still carries its number.
const cLo = Math.min(...D.rows.map(r => r.low));
const cHi = Math.max(...D.rows.map(r => r.high));
const room = (cHi - cLo) * 0.35;
const near = D.lines.filter(l => l.price >= cLo - room && l.price <= cHi + room);
D.offscale = D.lines.filter(l => !near.includes(l));
const lo = Math.min(cLo, ...near.map(l => l.price));
const hi = Math.max(cHi, ...near.map(l => l.price));
const pad = (hi - lo) * 0.04;
const s = chart.addSeries(LC.CandlestickSeries, {{
  upColor: '#43c58a', downColor: '#e07a77', borderVisible: false,
  wickUpColor: '#43c58a', wickDownColor: '#e07a77',
  // The standard current-price marker: dashed line + tag on the price
  // scale, drawn by the library. Off since August because its chip
  // collided with the trigger chips — there are none left.
  lastValueVisible: true, priceLineVisible: true,
  priceLineColor: '#e8e6e1', priceLineWidth: 1, priceLineStyle: 2,
  priceFormat: {{ type: 'price', precision: D.precision, minMove: D.minmove }},
  autoscaleInfoProvider: () => ({{
    priceRange: {{ minValue: lo - pad, maxValue: hi + pad }},
  }}),
}});
s.setData(D.rows);
// Handles kept: a STRUCTURE line whose label yields must take its line
// with it. An unnamed dotted line is not context, it is clutter — "le
// label AVWAP flotte sans ligne évidente" cuts both ways.
const drawn = new Map();
for (const ln of near) drawn.set(ln.price, s.createPriceLine({{
  price: ln.price, color: ln.color, lineWidth: ln.width,
  lineStyle: ln.style, axisLabelVisible: false, title: ln.title,
}}));
chart.timeScale().fitContent();
// Post-layout overlays (reader 2026-08-05): the library only renders line
// titles inside axis chips, and six stacked chips were unreadable on
// mobile. So: TP/SL lines carry NO axis chip — an in-chart label at the
// line's left end names them instead — and the no-trade zone is SHADED,
// not just named in the header.
requestAnimationFrame(() => {{
  const lwc = document.getElementById('lwc');
  const w = chart.timeScale().width();
  // ONE label queue, period (2026-08-07). Three independent placement
  // systems used to write at left:10px — the band labels, the zone label
  // and the line labels — each de-colliding only against its own kind. On
  // a real chart "AVWAP", "weekly value area", "spot" and "no-trade zone"
  // therefore landed on top of each other, which is the collision every
  // vision review has reported since 2026-08-05. They now share a queue.
  const queue = [];
  const push = (y, text, color, price, kind, band) =>
    queue.push({{y, text, color, price, kind: kind || 'plan', band}});
  // Weekly value area: a faint outline behind the plan, drawn only when it
  // is NOT the same band as the no-trade zone (structure, brief variant).
  if (D.va) {{
    const a = s.priceToCoordinate(D.va[1]), b = s.priceToCoordinate(D.va[0]);
    if (a !== null && b !== null) {{
      const top = Math.min(a, b), h = Math.abs(b - a);
      const el = document.createElement('div');
      el.style.cssText = 'position:absolute;left:0;top:' + top + 'px;height:'
        + h + 'px;width:' + w + 'px;border-top:1px dotted rgba(124,132,140,.8);'
        + 'border-bottom:1px dotted rgba(124,132,140,.8);'
        + 'background:rgba(124,132,140,.07);box-sizing:border-box;'
        + 'pointer-events:none;z-index:2';
      lwc.appendChild(el);
      push(top + 2, 'weekly value area', 'rgba(155,163,171,.95)',
           D.va[1], 'ctx', el);
    }}
  }}
  if (D.zone) {{
    const y1 = s.priceToCoordinate(D.zone[1]);
    const y2 = s.priceToCoordinate(D.zone[0]);
    if (y1 !== null && y2 !== null) {{
      const band = document.createElement('div');
      const top = Math.min(y1, y2), h = Math.abs(y2 - y1);
      // NO BORDERS. The band's edges ARE the two triggers — same prices,
      // by construction — so a dashed orange border drew a second line on
      // top of each one, and every chart in the round-3 review reported
      // it ("trigger LONG confondu avec le bord orange de la zone", four
      // times). The green and red trigger lines are the edges now.
      // Which frees the fill to actually read as a zone: hatched, so it
      // is visible without the flat tint that darkened the candles
      // inside it (the mistake the round before).
      // "Hachures quasi invisibles sur fond sombre" — four voices across
      // two rounds, after "trop pâle" three times before that. A flat
      // tint alone darkened the candles inside the band (the mistake of
      // 2026-08-07), so: a faint tint the eye reads as a surface, PLUS
      // the hatch that says "not a price region, a rule". Both keyed to
      // the header's orange, which is what one reviewer asked for by
      // name.
      const cover = h / lwc.clientHeight;
      const a = cover > 0.5 ? 0.09 : 0.13;
      band.style.cssText = 'position:absolute;left:0;top:' + top + 'px;height:'
        + h + 'px;width:' + w + 'px;pointer-events:none;z-index:1;'
        + 'background:repeating-linear-gradient(45deg,'
        + 'rgba(224,164,88,' + a + ') 0 5px,'
        + 'rgba(224,164,88,' + (a / 2.6) + ') 5px 11px)';
      lwc.appendChild(band);
      // The band is NOT named in the chart any more: the header carries
      // "No-trade zone 63,700–65,450" in full, and between two coloured
      // trigger lines a hatched strip needs no caption. One label fewer
      // in a pile the reviewers called unreadable.
    }}
  }}
  // A label is created by `mk`: pill on dark, right-aligned against the
  // PLOT edge (never over the price scale — `w` is the plot, #lwc is the
  // whole widget, and confusing the two is how the labels masked the
  // graduations). Right, because that is where a trader's eye already
  // goes for a price: the scale is there, the last candle is there, and
  // TradingView puts its own line labels there. The left column tried the
  // opposite and the round-3 review called the result a stack of six
  // labels over the oldest candles.
  const mk = (text, color, price, cls) => {{
    const tag = document.createElement('div');
    // The class is the test seam: render tests walk .lbl and fail on an
    // overlap or a label that drifted off its line. Nothing else could
    // catch either — every other test asserts TEXT, and the reader's
    // complaint is about PIXELS. `data-price` carries the PRICES the
    // label speaks for (comma-separated once merged), so the anchor test
    // recomputes the line's own y instead of trusting my arithmetic.
    tag.className = 'lbl' + (cls ? ' ' + cls : '');
    if (price !== null) tag.dataset.price = String(price);
    const inner = document.createElement('span');
    inner.textContent = text;
    inner.style.cssText = 'background:rgba(19,21,23,.78);padding:1px 5px;'
      + 'border-radius:3px';
    tag.appendChild(inner);
    tag.style.cssText = 'position:absolute;left:0;top:0;'
      + 'color:' + color + ';font-size:16px;font-weight:600;'
      + 'white-space:nowrap;pointer-events:none;z-index:4';
    lwc.appendChild(tag);
    return {{tag, inner, texts: [text]}};
  }};
  const placed = [];
  for (const l of near) {{
    const y = s.priceToCoordinate(l.price);
    if (y !== null) push(y - 11, l.title, l.color, l.price,
                         l.color === D.structure ? 'ctx' : 'plan');
  }}
  // The library's own price tag occupies a row on the scale. A context
  // label landing there reads as glued to it ("AVWAP collé au ticker de
  // prix", round 4) — and unlike a plan label it is expendable.
  const tagY = s.priceToCoordinate(D.rows[D.rows.length - 1].close);
  // A LABEL NEVER LEAVES ITS LINE. The old pass pushed a colliding label
  // down 22px at a time until it found room — which is how "SL short
  // 63,700" ended up printed against the 63,300 line, and how "spot
  // 1,903.55" landed on 1,882.5 (round-3 review, both charts). That is
  // not a cosmetic defect: a reader who trusts the picture puts the stop
  // at the wrong price. So collisions are resolved by MERGING, never by
  // moving: two labels within a line-height are two roles at one level —
  // "SHORT 1,882.5 · SL long" — which is exactly what the reviewers asked
  // for and truer than either label alone.
  // PLAN FIRST: a context label is expendable, a plan label is not, so
  // the plan claims its row before structure gets a chance to occupy it.
  const all = queue.slice().sort(
    (a, b) => (a.kind === b.kind ? a.y - b.y : a.kind === 'plan' ? -1 : 1));
  for (const t of all) {{
    const twin = placed.find(p => Math.abs(p.y - t.y) < 22);
    // Context yields, never merges: "SL long 1,882.5 · SHORT · weekly
    // value area" put three registers on one line and made the SHORT
    // trigger ambiguous (round 4, twice). The appendix carries the value
    // area; the chart carries the decision.
    if (t.kind === 'ctx' && (twin || (tagY !== null
                                      && Math.abs(tagY - 11 - t.y) < 22))) {{
      const h = drawn.get(t.price);
      if (h) {{ s.removePriceLine(h); drawn.delete(t.price); }}
      else if (t.band) t.band.remove();
      continue;
    }}
    // Two roles at a price is a merge; three is a sentence. A third
    // claimant yields the same way context does.
    if (twin && twin.texts.length >= 2) continue;
    if (twin) {{
      // One price, printed once: "SL long 63,700 · SHORT 63,700" says the
      // same number twice for no reader benefit.
      const num = (t.text.match(/[\\d,.]+$/) || [''])[0];
      twin.texts.push(num && twin.texts.some(x => x.endsWith(num))
                      ? t.text.slice(0, -num.length).trim() : t.text);
      twin.inner.textContent = twin.texts.join(' · ');
      twin.tag.dataset.price += ',' + t.price;
      // Two roles at one price: the merged label owns neither side's
      // colour, or it would advertise one of them.
      twin.tag.style.color = '#d8d4cc';
      continue;
    }}
    const p = mk(t.text, t.color, t.price);
    p.y = Math.min(Math.max(t.y, 2), lwc.clientHeight - 22);
    p.tag.style.top = p.y + 'px';
    placed.push(p);
  }}
  // Off-scale lines: one edge marker each, so a far target is still named
  // without stretching the whole chart to reach it. They carry no line on
  // the frame, so they are the one label kind that may sit anywhere —
  // which is exactly why they go LAST and yield: an anchored label cannot
  // move, a free one can. Scan inward from the edge for the first row
  // nothing already occupies.
  const taken = (y) => placed.some(p => Math.abs(p.y - y) < 22);
  let up_y = 2, dn_y = lwc.clientHeight - 24;
  for (const ln of (D.offscale || [])) {{
    const up = ln.price > cHi;
    let y = up ? up_y : dn_y;
    while (taken(y) && y > 2 && y < lwc.clientHeight - 22) y += up ? 22 : -22;
    const p = mk((up ? '↑ ' : '↓ ') + ln.title, ln.color, null, 'off');
    p.tag.style.top = y + 'px';
    p.y = y;
    placed.push(p);
    if (up) up_y = y + 22; else dn_y = y - 22;
  }}
  // Widths change when labels merge, so the right alignment is a final
  // pass over everything.
  for (const p of placed) p.tag.style.left =
    Math.max(0, w - 6 - p.tag.offsetWidth) + 'px';
}});
</script>
"""


def _find_chromium(env: "dict | None" = None) -> "str | None":
    env = env or dict(os.environ)
    cand = env.get("OI_CHROMIUM")
    if cand and Path(cand).exists():
        return cand
    for name in ("chromium", "chromium-browser", "google-chrome", "chrome"):
        p = shutil.which(name)
        if p:
            return p
    # Playwright-style installs (dev container, or `playwright install`).
    for root in (env.get("PLAYWRIGHT_BROWSERS_PATH"), "~/.cache/ms-playwright"):
        if not root:
            continue
        for hit in sorted(Path(root).expanduser().glob("chromium-*/chrome-linux/chrome")):
            return str(hit)
    return None


def screenshot_html(html: str, png_path, *, env: "dict | None" = None) -> bool:
    """Render the HTML to a PNG via Playwright + headless Chromium.

    Playwright (not the chromium CLI) because only it gives an EXACT
    viewport: the CLI's --window-size applies a phantom ~0.9 zoom that
    clipped the time axis and footer (probed empirically, 2026-08-02).
    Returns False (never raises) when the browser stack is missing — the
    brief must ship regardless."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False
    png_path = Path(png_path)
    png_path.parent.mkdir(parents=True, exist_ok=True)
    exe = _find_chromium(env)
    try:
        with sync_playwright() as p:
            kwargs = {"args": ["--no-sandbox", "--disable-gpu"]}
            if exe:
                kwargs["executable_path"] = exe
            browser = p.chromium.launch(**kwargs)
            page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT},
                                    device_scale_factor=2)
            page.set_content(html, wait_until="load")
            page.wait_for_timeout(400)  # let Lightweight Charts paint
            page.screenshot(path=str(png_path))
            browser.close()
    except Exception:  # noqa: BLE001 — a chart failure never blocks the brief
        return False
    return png_path.exists()
