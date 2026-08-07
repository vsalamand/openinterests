"""Plan chart: the trade card as ONE image, attached to the Telegram brief.

Reader ask (2026-08-02): a chart to SEE the card's trade — TradingView being
the standard, this renders with TradingView's open-source Lightweight Charts
(vendored, same lib as renderers/interactive.py), then a headless Chromium
screenshot turns it into a PNG for Telegram sendPhoto.

UX contract (mobile, dark, 2-second read):
  - last ~8 days of 4h candles for context, nothing else — no volume, no
    indicators; the PLAN is the story;
  - the two triggers as solid lines (green up / red down), each branch's
    first target dashed in its side's color, stops dotted gray;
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
        g = f" · {grade}" if grade and variant == "agent" else ""
        # The price rides the TITLE now. It used to live on the axis chip,
        # and taking the chips away took it with them — "prix absents sur
        # les étiquettes de triggers" landed in the very next review
        # (2026-08-07). Solid and thick, so a trigger never reads as the
        # no-trade band's dotted border it often sits on.
        lines.append({"price": trig, "color": side, "style": 0, "width": 3,
                      "title": f"{word}{g} {_fmt_px(trig, scale)}",
                      "axis": True})
        lines.append({"price": tgt, "color": side, "style": 2, "width": 1,
                      "title": f"TP {word.lower()} {_fmt_px(tgt, scale)}",
                      "axis": False})
        # Per-side stop colour: v2.1 made BOTH stops the same bright grey and
        # the vision review could no longer tell them apart when they sat
        # close together (2026-08-06). Dimmed side hue keeps them visible
        # AND distinguishable.
        stop_col = "#7fae94" if d == "up" else "#c08b89"
        lines.append({"price": inv, "color": stop_col, "style": 1, "width": 2,
                      "title": f"SL {word.lower()} {_fmt_px(inv, scale)}",
                      "axis": False})
    # Both branches often share a stop level — one line, one merged label,
    # instead of two stacked boxes.
    stops = [ln for ln in lines if ln["title"].startswith("SL")]
    if len(stops) == 2 and stops[0]["price"] == stops[1]["price"]:
        stops[0]["title"] = f"SL both {_fmt_px(stops[0]['price'], scale)}"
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
                      "title": (f"IN {word}" if not wait else f"waiting {word}"),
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
    # "You are here" (vision review 2026-08-06: the spot was named in the
    # header but drawn nowhere).
    # V-02 (vision review 2026-08-07): "spot is only in the title". It IS
    # drawn — but as a bare word, so the eye had nothing to anchor. It
    # stays OFF the price axis on purpose: an axis chip at spot stacked on
    # the trigger chip whenever price sat at the trigger (2026-08-05).
    # And when another line ALREADY sits at spot — a filled entry, a
    # trigger price is trading at — the two render as one doubled line
    # ("ligne spot doublée : tirets bleus + pointillés blancs au même
    # niveau", preview review 2026-08-07). One line, one label saying both
    # things, which is also the more useful fact: price is AT that level.
    # Tight tolerance on purpose: this merges lines the eye cannot tell
    # apart (a few pixels), not lines that merely round to the same
    # neighbourhood — claiming "spot" on a level $90 away would be worse
    # than the doubled line.
    spot_px = _fmt_px(spot_ref, scale)
    tol = abs(spot_ref) * 0.0005
    twin = min((ln for ln in lines if abs(ln["price"] - spot_ref) <= tol),
               key=lambda ln: abs(ln["price"] - spot_ref), default=None)
    if twin is not None:
        # The merged label must still carry the NUMBER: `IN long`,
        # `waiting long` and `AVWAP` have none of their own, and dropping
        # the spot line without it would reopen V-02 (no price marker).
        twin["title"] += (" · spot" if spot_px in twin["title"]
                          else f" · spot {spot_px}")
    else:
        lines.append({"price": spot_ref, "color": "#e8e6e1", "style": 2,
                      "width": 1, "title": f"spot {spot_px}", "axis": False})
    # Spot moved off the price axis into the header: its last-value chip
    # stacked on the trigger chip whenever price sat at the trigger
    # (vision review 2026-08-05 — "LONG·C / 64300 / 64286 empilés").
    spot_usd = (state.get("structure") or {}).get("spot_usd") or last_close
    spot_line = f"spot {_fmt_px(float(spot_usd), scale)}"
    # The A/B/C grade and the IN marker read as unexplained codes on the
    # axis chips (vision review 2026-08-06) — one legend line in the footer.
    legend = ("A/B/C = setup grade." if variant == "agent" else "")
    if filled and variant == "agent":
        legend += " IN = position filled."
    lib = _VENDOR.read_text(encoding="utf-8")
    data = json.dumps({"rows": rows, "lines": lines, "zone": zone_px,
                       "va": va_band,
                       "precision": precision, "minmove": minmove})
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
  <footer><span>{tf_label} candles · triggers on the {candle_rule} — a wick doesn't count. Times UTC.
    {legend}</span></footer>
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
  // Spot lives in the header now — the last-value chip stacked on the
  // trigger chip whenever price traded at the trigger (vision review).
  lastValueVisible: false, priceLineVisible: false,
  priceFormat: {{ type: 'price', precision: D.precision, minMove: D.minmove }},
  autoscaleInfoProvider: () => ({{
    priceRange: {{ minValue: lo - pad, maxValue: hi + pad }},
  }}),
}});
s.setData(D.rows);
for (const ln of near) s.createPriceLine({{
  price: ln.price, color: ln.color, lineWidth: ln.width,
  lineStyle: ln.style, axisLabelVisible: false, title: ln.title,
}});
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
  const push = (side, y, text, color) => queue.push({{y, text, color}});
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
      push('left', top + 2, 'weekly value area', 'rgba(155,163,171,.95)');
    }}
  }}
  if (D.zone) {{
    const y1 = s.priceToCoordinate(D.zone[1]);
    const y2 = s.priceToCoordinate(D.zone[0]);
    if (y1 !== null && y2 !== null) {{
      const band = document.createElement('div');
      const top = Math.min(y1, y2), h = Math.abs(y2 - y1);
      // Now that the candles own the scale, a wide no-trade zone can cover
      // most of the frame — at the same alpha it washed the whole chart
      // brown. Fade it in proportion to how much it covers.
      const cover = h / lwc.clientHeight;
      // Over-corrected once already: raising the fill to 0.20 made the
      // band readable AND darkened the red candles inside it — three
      // voices said so the same evening (2026-08-07). The BORDERS carry
      // the band now; the fill only tints it.
      const alpha = cover > 0.5 ? 0.05 : 0.09;
      band.style.cssText = 'position:absolute;left:0;top:' + top + 'px;height:'
        + h + 'px;width:' + w
        + 'px;background:rgba(224,164,88,' + alpha + ');pointer-events:none;'
        + 'border-top:2px dashed rgba(224,164,88,.95);'
        + 'border-bottom:2px dashed rgba(224,164,88,.95);'
        + 'box-sizing:border-box;z-index:3';
      lwc.appendChild(band);
      // Name the band inside the chart — the header title alone was "too
      // far from the zone" on mobile (vision review 2026-08-05).
      if (h >= 20) {{
        const zy = Math.min(Math.max(top + h / 2 - 9, 4),
                            lwc.clientHeight - 24);
        push('left', zy, 'no-trade zone', 'rgba(224,164,88,.95)');
      }}
    }}
  }}
  // Off-scale lines: one edge marker each, so a far target is still named
  // without stretching the whole chart to reach it. Same left column as
  // every other label — an edge marker parked on the right was the one
  // survivor of the zigzag the reviewers reported (V-12), and it is also
  // the one label the collision pass could not see.
  const rects = [];
  let offUp = 0, offDn = 0;
  for (const ln of (D.offscale || [])) {{
    const up = ln.price > cHi;
    // Several lines can sit off the same edge; stack them instead of
    // printing them all at the same pixel (vision review 2026-08-06).
    const slot = up ? offUp++ : offDn++;
    const tag = document.createElement('div');
    tag.className = 'lbl';
    const inner = document.createElement('span');
    inner.textContent = (up ? '↑ ' : '↓ ') + ln.title;
    inner.style.cssText = 'background:rgba(19,21,23,.72);padding:1px 5px;'
      + 'border-radius:3px';
    tag.appendChild(inner);
    const top = up ? 2 + slot * 22 : lwc.clientHeight - 24 - slot * 22;
    tag.style.cssText = 'position:absolute;left:6px;top:' + top
      + 'px;color:' + ln.color + ';font-size:15px;font-weight:600;'
      + 'white-space:nowrap;pointer-events:none;z-index:4';
    lwc.appendChild(tag);
    // Registered BEFORE the queue pass runs, so a plan label never lands
    // on an edge marker.
    rects.push({{x0: 6, x1: 6 + tag.offsetWidth, y: top, h: 22}});
  }}
  // ONE COLUMN, always the left one (preview review 2026-08-07:
  // "étiquettes réparties gauche/droite sans cohérence, lecture en
  // zigzag"). Splitting structure left and plan right was a real rule,
  // but an invisible one — the eye cannot infer a taxonomy from position,
  // it just travels twice as far. Colour already separates context (grey)
  // from plan (green/red), so position carries the one thing it is good
  // at: a single reading column. Left, not right, because the left edge
  // holds the OLDEST candles — a label has to cover something, and
  // covering two-week-old bars costs nothing while covering the last five
  // costs the whole chart.
  for (const l of near) {{
    const y = s.priceToCoordinate(l.price);
    if (y !== null) push('left', y - 22, l.title, l.color);
  }}
  // Measure each tag after insertion and push it down until it clears
  // everything already placed.
  const all = queue.slice().sort((a, b) => a.y - b.y);
  for (const t of all) {{
    const tag = document.createElement('div');
    // The class is the test seam: a render test walks .lbl and fails on
    // any overlap. Nothing else could catch a collision — every earlier
    // test asserted TEXT, and the reader's complaint was about PIXELS.
    tag.className = 'lbl';
    const inner = document.createElement('span');
    inner.textContent = t.text;
    // A pill behind the text: these labels sit over candles, and a
    // text-shadow alone left them unreadable on a dense bar.
    inner.style.cssText = 'background:rgba(19,21,23,.72);padding:1px 5px;'
      + 'border-radius:3px';
    tag.appendChild(inner);
    // `right:6px` would place the label over the PRICE SCALE — #lwc spans
    // the whole widget while `w` is the plot only. That is how "les
    // étiquettes de droite masquent l'échelle de prix" appeared the same
    // day the placement was rewritten (panel 2026-08-07). Position from
    // the left, against the plot edge, always.
    tag.style.cssText = 'position:absolute;left:6px;'
      + 'color:' + t.color + ';font-size:16px;font-weight:600;'
      + 'white-space:nowrap;pointer-events:none;z-index:4;top:0px';
    lwc.appendChild(tag);
    const x0 = 6;
    const x1 = x0 + tag.offsetWidth;
    let top = Math.max(t.y, 2);
    const hits = (y) => rects.some(r => y < r.y + r.h && r.y < y + 22
                                        && x0 < r.x1 && r.x0 < x1);
    while (hits(top)) top += 22;
    if (top > lwc.clientHeight - 22) {{ tag.remove(); continue; }}
    tag.style.top = top + 'px';
    rects.push({{x0, x1, y: top, h: 22}});
  }}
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
