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

#: Volume profile gets its OWN hue, because it is its own indicator: on
#: TradingView a profile is read as one object (POC + value area), not as
#: three unrelated levels. Blue keeps it clear of green/red (the plan) and
#: of amber (the no-trade band).
VP_COLOR = "#6f8fbf"

LONG_COLOR = "#43c58a"
SHORT_COLOR = "#e07a77"


def _volume_profile(state: dict, scale: float) -> "dict | None":
    """The weekly volume profile, rendered the way every trader reads one.

    Vincent, 2026-08-07: *"le volume profile affiche le POC et VAH et VAL
    … chaque indicateur a un rendu standard sur TradingView."* We had the
    three numbers in state and were drawing a nameless grey band with a
    caption. A profile is POC + value area, named, in one colour, so it
    reads as ONE indicator instead of three mystery lines.
    """
    vp = ((state or {}).get("structure") or {}).get("vp_week") or {}
    val, vah, poc = vp.get("val"), vp.get("vah"), vp.get("poc")
    if not all(isinstance(v, (int, float)) for v in (val, vah, poc)):
        return None
    return {"val": float(val), "vah": float(vah), "poc": float(poc),
            "val_txt": f"VAL {_fmt_px(float(val), scale)}",
            "vah_txt": f"VAH {_fmt_px(float(vah), scale)}",
            "poc_txt": f"POC {_fmt_px(float(poc), scale)}"}


def _structure_lines(state: dict, spot: float, scale: float) -> list:
    """Context lines that are NOT the volume profile — today, the anchored
    VWAP nearest spot. Named like the indicator it is."""
    st = (state or {}).get("structure") or {}
    avwaps = [v for v in (st.get("avwap_low_usd"), st.get("avwap_high_usd"))
              if isinstance(v, (int, float))]
    if not avwaps:
        return []
    px = min(avwaps, key=lambda v: abs(v - spot))
    return [{"price": float(px), "color": STRUCTURE_COLOR, "style": 2,
             "width": 1, "title": f"AVWAP {_fmt_px(float(px), scale)}"}]


def _positions(branches: list, scale: float, friction: float) -> list:
    """The plan as TRADE POSITIONS, in TradingView's own vocabulary.

    Vincent, 2026-08-07: *"un trade est affiché avec l'outil long ou short
    de TradingView."* That tool is not three lines and three labels — it
    is ONE object: an entry, a GREEN profit box up to the target, a RED
    risk box down to the stop, and the ratio. Which is why five rounds of
    reviewers could not tell a short's target from a short's stop: I was
    asking colour and dash pattern to carry a distinction the standard
    carries with an area. A box above the entry is profit; a box below is
    risk. Nobody has to be told.
    """
    out = []
    for d, trig, tgt, inv, grade, rr in branches:
        long_ = d == "up"
        net = (rr - friction) if rr else None
        out.append({
            "side": "LONG" if long_ else "SHORT",
            "color": LONG_COLOR if long_ else SHORT_COLOR,
            "entry": trig, "target": tgt, "stop": inv,
            # The picture is the reader's entry point, and it was the ONE
            # surface with no observation-only flag: a full green profit
            # box for a branch the Decision Box and the caption both call
            # untradable (2026-08-07).
            "weak": net is not None and net < 2.0,
            "entry_txt": f"{'LONG' if long_ else 'SHORT'} "
                         f"{_fmt_px(trig, scale)}",
            "short_txt": f"{'LONG' if long_ else 'SHORT'} "
                         f"{_fmt_px(trig, scale)}",
            "target_txt": _fmt_px(tgt, scale),
            "stop_txt": _fmt_px(inv, scale),
            # NET of product friction, like the Decision Box and the
            # caption. The same trade must not carry two ratios across
            # three surfaces.
            "rr": f"{net:.1f}R" if net is not None else "",
        })
    return out


def plan_chart_html(state: dict, read,
                    filled: "list | None" = None,
                    variant: str = "brief") -> "str | None":
    """`filled`: [{"direction","entry","target","stop"}] — live cards.

    ONE CHART PER PRODUCT, because the products do not ask the same
    question (Vincent, 2026-08-07 — "les charts n'ont pas les mêmes
    objectifs en fonction du produit"):

      "brief"  — the READER's question is *where are we and what would
                 make me act*. So: the candles, the volume profile read
                 the standard way (POC + value area), the anchored VWAP,
                 and the two conditional branches drawn as TradingView
                 long/short positions.
      "agent"  — the AGENT's question is *what am I carrying*. So: the
                 book — every live card as its own position box, with its
                 grade — and NO market structure, which is the reader's
                 furniture, not the portfolio's.
    """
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
    last_close = scale

    # THE PLAN IS DRAWN AS POSITIONS, not as loose levels. On the brief
    # that is the two conditional branches; on the agent it is the book,
    # each card carrying its own geometry.
    spot_ref = float((state.get("structure") or {}).get("spot_usd")
                     or last_close)
    if variant == "agent":
        positions = []
        for f in filled or []:
            entry, tgt, stop = (f.get("entry"), f.get("target"),
                                f.get("stop"))
            if entry is None or tgt is None or stop is None:
                continue
            long_ = f.get("direction") == "long"
            risk = abs(float(entry) - float(stop))
            rr = abs(float(tgt) - float(entry)) / risk if risk else None
            wait = bool(f.get("waiting"))
            # "Qu'est-ce que je porte" includes HOW IT IS GOING. There is
            # no size during calibration, but a filled card's unrealised R
            # is exact and is the book's own unit.
            pnl = ""
            if not wait and risk:
                v = (spot_ref - float(entry)) / risk * (1 if long_ else -1)
                # `-0.0R` is a rounding artefact, here as in the book.
                pnl = "0.0R" if abs(v) < 0.05 else f"{v:+.1f}R"
            positions.append({
                "side": "LONG" if long_ else "SHORT",
                "color": LONG_COLOR if long_ else SHORT_COLOR,
                "entry": float(entry), "target": float(tgt),
                "stop": float(stop),
                # THE STATE, AND ONLY THE STATE (Vincent, 2026-08-08,
                # arbitrating a finding on its fourth recurrence — V-77 was
                # my refusal and two more voices asked again in round 14).
                # The side already has two carriers on this picture: the
                # pill's colour and the AREA the whole standard is built on
                # (a green box above the line is a long). The state has one,
                # this word — so the word is the state's. It also buys back
                # the room a ~84px cell needs when three cards are carried,
                # which is what the two forms below used to negotiate.
                "entry_txt": (f"{'WAITING' if wait else 'IN'} "
                              f"{_fmt_px(float(entry), scale)}"),
                "short_txt": (f"{'WAITING' if wait else 'IN'} "
                              f"{_fmt_px(float(entry), scale)}"),
                "target_txt": _fmt_px(float(tgt), scale),
                "stop_txt": _fmt_px(float(stop), scale),
                # THE SAME FORM THE BOOK USES, because they travel in the
                # same message: `2.2R` alone sat between the risk carried
                # and the gain aimed at (A-22), and fixing it on the text
                # while the picture kept the old form is the coherence
                # defect SURFACES.md exists to catch.
                "rr": f"\u2192 +{rr:.1f}R" if rr else "",
                "pending": wait, "pnl": pnl,
            })
    else:
        from openinterests.read import friction_for
        positions = _positions(branches, scale, friction_for(cadence))

    ups = [b for b in branches if b[0] == "up"]
    dns = [b for b in branches if b[0] == "down"]
    zone = (f"No-trade zone {dns[0][1]:,.10g}–{ups[0][1]:,.10g}"
            if ups and dns and variant == "brief" else "")
    m = read.meta
    if "intraday" in cadence:
        profile, candle_rule = "Day Trade", "4-hour candle close"
    elif "swing" in cadence:
        profile, candle_rule = "Swing", "daily candle close"
    else:
        profile, candle_rule = "Edge", "4-hour candle close"

    # Axis precision a trader expects: BTC ticks whole dollars ("65,450",
    # never "65450.00"); mid-priced assets keep the half-point grid.
    if last_close >= 5000:
        precision, minmove = 0, 1
    elif last_close >= 100:
        precision, minmove = 1, 0.5
    else:
        precision, minmove = 2, 0.01

    zone_px = ([dns[0][1], ups[0][1]] if ups and dns and variant == "brief"
               else None)
    # Market structure is the READER's furniture. The book does not need
    # to know where the weekly value area is to tell you what you hold.
    vp = _volume_profile(state, scale) if variant == "brief" else None
    lines = _structure_lines(state, spot_ref, scale) if variant == "brief" else []
    # THE CURRENT PRICE IS THE LIBRARY'S JOB (round-3 review, asked for on
    # one chart and my hand-drawn substitute called redundant on another).
    # Lightweight Charts draws the standard: a dashed line at the last
    # close plus a price tag on the scale.
    # The axis snaps to `minmove` (ETH ticks the half-point grid), so
    # matching only the decimal count still printed 1,903.7 against
    # 1903.5 on the scale — one price, two roundings, which is the
    # finding.
    snapped = round(spot_ref / minmove) * minmove
    spot_line = f"spot {snapped:,.{precision}f}"
    title = ("Book" if variant == "agent" else f"{profile} plan")
    # "plan of Aug 6" over a chart showing IN LONG is the contradiction I
    # replaced the last one with (round-6 review). A book is as of a
    # moment; a plan is of a date.
    stamp = "as of" if variant == "agent" else "plan of"
    # THE FOOTER DESCRIBES THE PRODUCT IT SITS ON. "Trigger = daily candle
    # close" is a CONDITIONAL ENTRY rule, and on the book — where the
    # position is already open — it contradicts the picture in the two
    # seconds the reader has (round-5 review, on both agent charts). The
    # brief keeps the rule that decides whether a wick counts; the book
    # says what a box means, which is the only thing left to explain.
    if variant == "agent":
        # A LEGEND FOR A SYMBOL THAT IS NOT ON THE PICTURE is the A-21
        # defect in its purest form: the book held no waiting order and
        # the footer still explained the dashes, so a reviewer went
        # looking for one and filed the solid line as a contradiction.
        # The dash clause appears only when a dash does.
        rule = "Green box = to the target, red = to the stop"
        if any(p.get("pending") for p in positions):
            rule += " · dashed = order waiting"
    else:
        rule = (f"Trigger = {candle_rule}, a wick doesn't count"
                " · green box = target, red = stop")

    legend = ""
    lib = _VENDOR.read_text(encoding="utf-8")
    data = json.dumps({"rows": rows, "lines": lines, "zone": zone_px,
                       "vp": vp, "positions": positions,
                       "precision": precision, "minmove": minmove,
                       "vpColor": VP_COLOR},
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
    color:#dfe3e8;font-size:19px;padding:0 18px;box-sizing:border-box;
    display:flex;justify-content:space-between;align-items:center}}
</style>
<div id="wrap">
  <header><span><b>{m.asset}</b> · {tf_label} · {title} · {spot_line}</span>
    <span id="zone">{zone}</span>
    <span>{stamp} {m.datetime_display}</span></header>
  <div id="lwc"></div>
  <footer><span>{rule} · {tf_label} candles · UTC{legend}</span></footer>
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
const fits = (p) => p >= cLo - room && p <= cHi + room;
const near = D.lines.filter(l => fits(l.price));
D.offscale = D.lines.filter(l => !near.includes(l));
// A position box needs its whole geometry on screen or it is not a
// position, it is a fragment. Entry always fits (it is a plan level near
// price); a target that does not is clipped and named at the edge.
const clamp = (v) => Math.max(cLo - room, Math.min(cHi + room, v));
for (const p of D.positions) {{
  // EVERY leg clips, not just the target: a stop far from price stretched
  // the axis and squashed the candles into a ribbon — the exact
  // regression the `room` guard exists to prevent.
  p.clipped = !fits(p.target);
  p.drawTarget = clamp(p.target);
  p.drawStop = clamp(p.stop);
  p.stopClipped = !fits(p.stop);
}}
const pxs = near.map(l => l.price).concat(
  D.positions.flatMap(p => [clamp(p.entry), p.drawStop, p.drawTarget]));
const lo = Math.min(cLo, ...pxs);
const hi = Math.max(cHi, ...pxs);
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
// PLAN SPACE: TradingView's position tool is drawn to the RIGHT of price,
// in the future — that is where a trader expects to find a trade he has
// not taken yet. So the candles keep the left ~68% and the right ~32%
// stays empty for the boxes. It also ends the label pile-up structurally:
// the plan has its own real estate instead of competing with the candles.
const PLAN = 0.32;
chart.timeScale().setVisibleLogicalRange({{
  from: -0.5, to: (D.rows.length - 0.5) / (1 - PLAN),
}});
// Post-layout overlays (reader 2026-08-05): the library only renders line
// titles inside axis chips, and six stacked chips were unreadable on
// mobile. So: TP/SL lines carry NO axis chip — an in-chart label at the
// line's left end names them instead — and the no-trade zone is SHADED,
// not just named in the header.
requestAnimationFrame(() => {{
  const lwc = document.getElementById('lwc');
  const w = chart.timeScale().width();
  // THE LIBRARY'S OWN PRICE MARKER OWNS A ROW (its dashed line across the
  // plot) AND A BADGE (on the scale, just past `w`). Every vision round
  // since 2026-08-05 has filed the same collision four or five times —
  // `LONG 64,900` against the badge `64947`, `stop 1,917.5` against
  // `1,915.5`, the `IN` pill against the marker: two different prices
  // reading as one row because the plan label ends flush against the badge.
  // A label may never leave its line (that rule is what keeps a stop at
  // the stop), so the only free axis is the horizontal one — Vincent's
  // arbitration, 2026-08-08. Anything sharing the marker's row keeps a
  // clear gutter before the scale, and a render test holds it there.
  const tagY = s.priceToCoordinate(D.rows[D.rows.length - 1].close);
  const TAG_GAP = 26;
  const onTagRow = (y) => tagY !== null && Math.abs(y - tagY) < 22;
  // ONE label queue, period (2026-08-07). Three independent placement
  // systems used to write at left:10px — the band labels, the zone label
  // and the line labels — each de-colliding only against its own kind. On
  // a real chart "AVWAP", "weekly value area", "spot" and "no-trade zone"
  // therefore landed on top of each other, which is the collision every
  // vision review has reported since 2026-08-05. They now share a queue.
  const queue = [];
  // `rank` orders the context labels when they compete for a row: the
  // POC is a volume profile's headline level and must not yield to an
  // AVWAP two dollars away (which is what happened the first time).
  const push = (y, text, color, price, kind, band, rank) =>
    queue.push({{y, text, color, price, kind: kind || 'plan', band,
                rank: rank || 9}});
  // VOLUME PROFILE, rendered the way TradingView renders one (Vincent
  // 2026-08-07). Not three anonymous levels: ONE indicator in ONE colour
  // — the value area as a shaded region between VAL and VAH, the POC as
  // the line inside it, each named with its standard abbreviation. We had
  // the three numbers in state and were drawing a nameless grey band.
  if (D.vp) {{
    const a = s.priceToCoordinate(D.vp.vah), b = s.priceToCoordinate(D.vp.val);
    const c = s.priceToCoordinate(D.vp.poc);
    if (a !== null && b !== null) {{
      const top = Math.min(a, b), h = Math.abs(b - a);
      const el = document.createElement('div');
      // Clipped to the candle area: under the position boxes the blue
      // tint composited with the green and dulled the target
      // ("boîte verte du short chevauche la value area", round 6).
      // Market structure describes the PAST; the plan space is the future.
      el.style.cssText = 'position:absolute;left:0;top:' + top + 'px;height:'
        + h + 'px;width:' + (w * (1 - PLAN)) + 'px;'
        + 'background:rgba(111,143,191,.10);'
        + 'border-top:1px solid rgba(111,143,191,.45);'
        + 'border-bottom:1px solid rgba(111,143,191,.45);'
        + 'box-sizing:border-box;pointer-events:none;z-index:2';
      lwc.appendChild(el);
      // ONE region, TWO edges: it is removed only when BOTH yield.
      // Attaching it to each label deleted the whole shading the moment
      // either one lost its row, leaving the other naming nothing.
      const area = {{el, left: 2}};
      push(a - 11, D.vp.vah_txt, D.vpColor, D.vp.vah, 'ctx', area, 2);
      push(b - 11, D.vp.val_txt, D.vpColor, D.vp.val, 'ctx', area, 2);
    }}
    if (c !== null) {{
      // The POC is the profile's own line — solid, in the profile's
      // colour, never a dotted stranger among dotted strangers.
      const poc = document.createElement('div');
      poc.style.cssText = 'position:absolute;left:0;top:' + c + 'px;width:'
        + (w * (1 - PLAN)) + 'px;border-top:2px solid rgba(111,143,191,.9);'
        + 'pointer-events:none;z-index:2';
      lwc.appendChild(poc);
      push(c - 11, D.vp.poc_txt, D.vpColor, D.vp.poc, 'ctx',
           {{el: poc, left: 1}}, 1);
    }}
  }}
  // THE NO-TRADE BAND IS GONE from the picture (2026-08-07). It was
  // never a TradingView object, and it was asked to be "plus visible"
  // seven times across five rounds — because it was competing for the
  // one visual channel (a shaded region) that the volume profile now
  // uses for its value area. Two textures stacked on one another read as
  // neither. What a trader actually reads is already there: two entry
  // lines with a position box on each, and nothing in between. The
  // header still names the zone in full.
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
    inner.style.cssText = 'background:rgba(19,21,23,.92);padding:1px 5px;'
      + 'border-radius:3px';
    tag.appendChild(inner);
    tag.style.cssText = 'position:absolute;left:0;top:0;'
      + 'color:' + color + ';font-size:16px;font-weight:600;'
      + 'white-space:nowrap;pointer-events:none;z-index:4';
    lwc.appendChild(tag);
    return {{tag, inner, texts: [text]}};
  }};
  const placed = [];
  // ── TradingView's long/short position tool ───────────────────────────
  // Vincent 2026-08-07: "un trade est affiché avec l'outil long ou short
  // de TradingView". That tool is not three lines and three labels, it is
  // ONE object — an entry, a GREEN box up to the target, a RED box down
  // to the stop, and the ratio. Five rounds of reviewers could not tell a
  // short's target from a short's stop because I was asking colour and
  // dash pattern to carry a distinction the standard carries with an
  // AREA. A box on the profit side is profit. Nobody has to be told.
  const planX = w * (1 - PLAN) + 4;
  const planW = w - planX - 6;
  const n = D.positions.length || 1;
  const cell = planW / n;
  D.positions.forEach((p, i) => {{
    const x = planX + i * cell;
    // A wider gutter: the long's risk box and the short's sat almost
    // flush and read as a single block, so two opposite trades looked
    // like one (round-6 review).
    const bw = Math.max(30, cell - (n > 1 ? 20 : 0));
    const yE = s.priceToCoordinate(p.entry);
    const yT = s.priceToCoordinate(p.drawTarget);
    const yS = s.priceToCoordinate(p.drawStop);
    if (yE === null || yT === null || yS === null) return;
    // Red at the green's alpha reads as nothing on a dark phone ("boîte
    // rouge quasi invisible", round 6): the hue is darker to begin with.
    const box = (y1, y2, rgb, warm) => {{
      // Red reads weaker than green at the same alpha on a dark theme,
      // asked for by both voices twice — but 0.195 swallowed the
      // library's live-price line (V-31). 1.25× sits between the two.
      // RAISED AGAIN, 2026-08-08: at .13/.08 the fill was invisible on an
      // OLED phone and only the borders carried the green/red distinction
      // — three voices, on both products, in one round. The area IS the
      // semantics of this standard, so a fill nobody can see is the whole
      // object failing.
      // THE WAITING BOXES GET THE LIFT (+50%), the open ones a little
      // (+8%): the findings name the pending fills first, and 0.195 on a
      // solid red is the value V-31 recorded as swallowing the library's
      // live-price line. The open red lands at 0.175 — a tenth under a
      // number we know is too high, not four percent under it, because
      // "just below the known-bad value" is how a closed row reopens.
      const a = (p.pending ? .12 : .14) * (warm ? 1.25 : 1);
      const el = document.createElement('div');
      el.className = 'pos';
      el.style.cssText = 'position:absolute;left:' + x + 'px;width:' + bw
        + 'px;top:' + Math.min(y1, y2) + 'px;height:'
        + Math.abs(y2 - y1) + 'px;background:rgba(' + rgb + ','
        // Light enough that the library's live-price line stays visible
        // through the box: the long's risk box swallowed it whole.
        + a + ');border:' + (warm ? 2 : 1) + 'px '
        + (p.pending ? 'dashed' : 'solid') + ' rgba(' + rgb + ','
        + (warm ? .95 : .75) + ');'
        // A CLIPPED EDGE IS NOT AN EDGE. When the leg runs off the frame
        // the box stops at the pane, and that border then reads as the
        // target itself \u2014 "bo\u00eete +15.8R tronqu\u00e9e : cible 57,759 hors
        // cadre, le bas de bo\u00eete se lit comme la cible" (round 12). The
        // border on the CLIPPED side is dropped: an open edge is what "it
        // continues past here" looks like. y1 is always the entry, y2 the
        // leg, so the clipped side is simply whichever end y2 is.
        + ((warm ? p.stopClipped : p.clipped)
           ? (y2 < y1 ? 'border-top:none;' : 'border-bottom:none;')
           : '')
        + 'box-sizing:border-box;pointer-events:none;z-index:3';
      el.dataset.pos = String(i);
      lwc.appendChild(el);
    }};
    box(yE, yT, '67,197,138', false);      // profit, always green
    box(yE, yS, '224,122,119', true);      // risk, always red
    if (p.weak) {{
      // Under the 2R minimum the brief says "observation only". The box
      // says so too: dimmed, so it reads as a level to watch and not as
      // a trade on offer.
      for (const el of lwc.querySelectorAll('div.pos:not(.lbl)'))
        if (el.dataset.pos === String(i)) el.style.opacity = .45;
    }}
    // A WAITING ORDER HAS NO ENTRY LINE, and does not need one: its entry
    // is the edge the two boxes SHARE, drawn across the whole cell by the
    // boxes themselves and named by the pill that sits on it. The dashed
    // line was a third drawing of that same level, and every round it
    // cost a finding — dashes read as belonging to the open position
    // (three rounds), dashes crossing the neighbouring cards (round 12),
    // and finally the stray mark left after the opaque pill covered its
    // first hundred pixels, filed by both voices in round 15 ("tiret gris
    // orphelin", "points parasites « . » isolés"). The position tool this
    // chart follows draws no line outside its box either.
    if (!p.pending) {{
    // The entry line runs the FULL width: a plan level only means
    // something against the price action that produced it.
    const line = document.createElement('div');
    line.className = 'entryline';
    line.dataset.pos = String(i);
    // NEUTRAL, like the tool's own entry line. A short's entry drawn in
    // red carries the same code as "stop", and in two seconds 63,700 read
    // as a stop (round-5 review). Green and red belong to the BOXES; the
    // entry is the reference they are measured from, and the pill names
    // the side.
    // It FADES into the history rather than slicing through it: at full
    // strength across the whole frame it was "du bruit visuel à gauche"
    // on both agent charts. The level still reads against the price
    // action that produced it, which is why it is not simply cut.
    // Those two paragraphs used to describe a PENDING line — where it
    // started, how far it ran, why it was dashed. There is no pending
    // line any more (see above), so what is left here is the open
    // position's own: full width, fading into the history it is read
    // against.
    line.style.cssText = 'position:absolute;left:0;width:' + w + 'px;top:'
      + yE + 'px;height:4px;background:'
      + 'linear-gradient(to right,rgba(232,230,225,0) 0 38%,'
      + 'rgba(232,230,225,.95) 62%)'
      + ';pointer-events:none;z-index:3';
    lwc.appendChild(line);
    }}
    // EVERY label of a position is confined to that position's own cell.
    // Anything anchored outside it — the entry label used to hang to the
    // left of the box — lands on the NEIGHBOUR when the book holds more
    // than one trade, which is how "64,100" and "SHORT 63,700 · 8.4R"
    // collided. Inside the cell each number is unambiguous by POSITION:
    // the target on the profit edge, the stop on the risk edge, the entry
    // on the entry line, the ratio inside the profit box.
    const fs = n <= 2 ? 16 : 13;
    const tag = (top, text, color, weight, size) => {{
      const el = document.createElement('div');
      el.className = 'lbl pos';
      el.dataset.price = '';
      // HORIZONTAL SEPARATION FROM THE PRICE BADGE. The label stays on
      // its own line — that is not negotiable — so when it shares the
      // marker's row it gives up width instead: centred inside a box that
      // stops short of the scale, it moves left and the two numbers stop
      // reading as one.
      // MEASURED AT THE CENTRE, like the pill (which is handed `yE`, its
      // own line): `top` is the element's top edge, and comparing a top
      // against a centre shifts the guard window half a label height, so
      // a label 12-21px above the badge got no gutter at all — while the
      // test that holds this rule measures centres and would have
      // disagreed with it on the next fixture (found by `/code-review`).
      let lx2 = x, lw2 = bw;
      if (onTagRow(top + 11)) {{
        lw2 = Math.min(bw, w - TAG_GAP - x);
        // A cell too narrow to keep 30px inside the gutter MOVES instead
        // of re-widening: `Math.max(30, …)` put the label straight back
        // over the gutter it had just been given, on any book with enough
        // cards to make the cells small.
        if (lw2 < 30) {{
          lw2 = Math.min(bw, 30);
          lx2 = Math.max(0, w - TAG_GAP - lw2);
        }}
      }}
      el.style.cssText = 'position:absolute;left:' + lx2 + 'px;width:'
        + lw2
        + 'px;top:' + top + 'px;color:' + color + ';font-size:'
        + (size || fs) + 'px;font-weight:' + (weight || 700) + ';'
        + 'text-align:center;white-space:nowrap;overflow:hidden;'
        + 'text-shadow:0 1px 3px #131517;pointer-events:none;z-index:5';
      el.textContent = text;
      lwc.appendChild(el);
      const slot = {{y: top, x0: lx2, x1: lx2 + lw2, fixed: true}};
      placed.push(slot);
      el._slot = slot;  // NOT .slot: that is a real DOM string property
      return el;
    }};
    // EACH label on ITS OWN edge, both directions. A short's target is
    // BELOW its entry and its stop ABOVE — the long-only arithmetic put
    // both of them back on the entry line, which is the "label away from
    // its line" defect this whole rewrite exists to end.
    // A clipped leg is named ONCE, with the arrow that says it is off the
    // frame — printing both forms drew the number twice on one row.
    // The entry pill occupies [yE-10, yE+10]. A target or stop label whose
    // own row falls inside it gets pushed just clear — never more than the
    // 22px the anchor test allows, so it still reads as belonging to its
    // line. "Ligne SHORT, VAH, bas de la boîte rouge et l'étiquette
    // s'empilent sur ~10 px" (round-5, ETH chart).
    const outer = (y, ref) => (y < ref ? Math.min(y - 19, ref - 35)
                                       : Math.max(y, ref + 16));
    // THE RATIO RIDES THE TARGET, always. It used to ride the ENTRY when
    // the box was tight and sit inside it when the box was tall, so the
    // same number appeared in two different places on two charts of one
    // product, and the tight branch had it on the entry line where it
    // read as part of the entry. What a ratio prices is the distance to
    // the target, so it belongs to that number \u2014 inside the profit box
    // when the box has room, just beyond the target label when it does
    // not, which is a choice of SIDE, never of anchor.
    const yTgt = outer(yT, yE);
    const tgtEl = tag(yTgt,
        (p.clipped ? (p.target > p.entry ? '\u2191 ' : '\u2193 ') : '')
        + p.target_txt, '#7fe3b4');
    // Its OWN row, one line beyond the target, on the side away from the
    // entry: appended to the price it made a 22-character string in a
    // 150px cell and Chrome cut it to "0.3R \u00b7 under the 2\u2026" (V-47) \u2014 a
    // truncated risk warning is worse than none. Smaller and lighter than
    // the price, which is the standard: the number decides, the ratio
    // qualifies it. Stacked on MEASURED heights, never on a guessed
    // line-height \u2014 a 3px guess is how two rows of one position ended up
    // on each other.
    if (p.rr) {{
      // AMBER when the branch is under the minimum, not red: the ratio now
      // sits INSIDE the profit box, and a red warning on a green area is a
      // colour contradiction ("label rouge dans la boîte verte du long",
      // round 11). Amber is the caution channel this chart already uses
      // for the no-trade zone, and it reads as a warning against green.
      const rEl = tag(yTgt, p.rr + (p.weak ? ' \u00b7 below 2R' : ''),
                      p.weak ? '#e0a458' : '#7fe3b4',
                      p.weak ? 700 : 600, Math.max(11, fs - 3));
      // INSIDE THE PROFIT BOX when the box has room, which is where the
      // standard puts it and where it stays ATTACHED to what it prices.
      // Placed unconditionally on the far side of the target it sat
      // OUTSIDE the box, and on a wide plan the target is clipped to the
      // bottom of the frame, so the ratio ended up alone against the time
      // axis ("libellé 2.6R détaché de sa boîte, près du bord bas",
      // round 10). Outside only when the box is too short to hold it —
      // the tight branch, where it would otherwise land on the entry pill.
      const rh = rEl.offsetHeight, th = tgtEl.offsetHeight;
      // , not : a module-level  already exists
      // and / close over it.
      const roomForRatio = Math.abs(yTgt - yE) > th + rh + 24;
      const ry = roomForRatio ? (yTgt < yE ? yTgt + th + 2 : yTgt - rh - 2)
                      : (yTgt < yE ? yTgt - rh - 2 : yTgt + th + 2);
      rEl._slot.y = ry;
      rEl.style.top = ry + 'px';
    }}
    // EVERY BOX NAMES ITS OWN RISK EDGE. The one-price-one-number merge
    // was right about the pile-up and wrong about this: a stop that is
    // also another position's entry lives in ANOTHER CELL, so dropping
    // its label does not remove a duplicate, it removes the only number
    // on that box's edge \u2014 "stop du LONG sans prix affich\u00e9", filed twice
    // running, once as GRAVE. The pill it was said to be merged into is
    // 170px away.
    tag(outer(yS, yE),
        (p.stopClipped ? (p.stop > p.entry ? '\u2191 ' : '\u2193 ') : '')
        + p.stop_txt, '#f0a3a0');
    // The entry label sits on the side of the line AWAY from the stop:
    // above for a long, below for a short. Centred in the box it landed a
    // line-height from the stop label whenever the risk was tight, which
    // on a range plan it always is.
    // ON the line, on a pill: centred in the box it read as a box edge
    // ("SHORT 63,300 à cheval sur la frontière rouge/verte — entrée ?
    // cible ?"). A pill says "this names the line", which it does.
    const ent = document.createElement('div');
    ent.className = 'lbl pos entrypill';
    ent.dataset.price = '';
    const inner = document.createElement('span');
    inner.style.cssText = 'background:rgba(19,21,23,.96);padding:2px 7px;'
      + 'border-radius:3px';
    // ALWAYS the full text first. Dropping `IN`/`WAITING` by CARD COUNT
    // cost the reader the one thing the pill is for: with three cards a
    // filled long read `LONG 64,900`, and a reviewer inferred from the
    // price alone that it was a waiting order and filed the solid line as
    // a standard violation. The shrink-then-shorten pass below decides on
    // MEASUREMENT, which is the only thing that knows whether it fits.
    inner.textContent = p.entry_txt;
    if (p.pnl && n <= 2) {{
      // Coloured by SIGN, not by side: "-0.6R" printed inside a green
      // label is a contradiction the eye resolves the wrong way.
      const r = document.createElement('span');
      r.textContent = '  \u00b7 ' + p.pnl;
      // Measured pink already, and filed as "affiché en vert" twice —
      // at 13-16px beside a green label the salmon did not read as a
      // loss. Brighter, and detached by a separator.
      r.style.color = p.pnl.startsWith('-') ? '#ff7b74' : '#7fe3b4';
      inner.appendChild(r);
    }}
    ent.appendChild(inner);
    // LEFT-ALIGNED IN ITS CELL, and INSIDE the plan space. Centred, the
    // lone pill drifted against the price scale ("étiquette IN LONG
    // collée à l'axe"); pushed out to the left of the cell to fix that,
    // it landed on the last candles instead and an opaque pill then HID
    // the wicks it covered ("le label IN LONG empiète sur les dernières
    // bougies", both agent charts, round 10). The plan space is empty by
    // construction — that is what it is for — so the pill belongs at its
    // left edge: clear of the candles, clear of the scale, and sitting on
    // its own line where a pending line now starts too.
    ent.style.cssText = 'position:absolute;top:' + (yE - 10)
      + 'px;color:' + p.color + ';font-size:' + fs + 'px;font-weight:700;'
      + 'white-space:nowrap;pointer-events:none;z-index:6';
    lwc.appendChild(ent);
    // CLAMPED TO THE PLOT, and the plot edge wins. With two positions the
    // second cell ends at the price scale, so a pill wider than its cell
    // ran straight over it — the defect
    // `test_no_label_runs_over_the_price_scale` was written for, on the
    // one variant that test never drove. Applying the plan-space floor
    // LAST let a pill wider than the plan space defeat the clamp, so the
    // pill says less instead: over its own cell it falls back to the
    // short form, the same escape the three-box case already uses.
    // IT HAS TO FIT ITS OWN CELL, not merely the plot: measured against
    // the plot edge, the leftmost pill of a two-card book kept its long
    // form and spilled 31px into its neighbour's. But a cell that cannot
    // hold `IN LONG 64,200 · -0.1R` is not a reason to delete the state
    // and the P&L — those two facts ARE the book. So it SHRINKS first,
    // down to the size the context labels use, and drops to the short
    // form only if even that will not fit. Losing words is the last
    // resort, not the first. The text NODE alone, because the P&L rides
    // in a span that `textContent` would delete.
    // Same gutter as the labels when the entry sits on the marker's row:
    // the pill is the piece reviewers named most often against the badge
    // ("la pastille IN contre le marqueur"), because an entry AT the live
    // price is exactly when a book is worth looking at.
    const gap = onTagRow(yE) ? TAG_GAP : 2;
    const avail = Math.min(cell - (n > 1 ? 6 : 0), w - gap - x);
    for (let fz = fs - 1; ent.offsetWidth > avail && fz >= 11; fz--)
      ent.style.fontSize = fz + 'px';
    if (ent.offsetWidth > avail) {{
      // Back to full size with the short text: shrinking was an attempt to
      // KEEP the words, so once they go the penalty goes with them. Both
      // applied at once is one penalty too many.
      ent.style.fontSize = fs + 'px';
      ent.firstChild.firstChild.nodeValue = p.short_txt;
      for (let fz = fs - 1; ent.offsetWidth > avail && fz >= 11; fz--)
        ent.style.fontSize = fz + 'px';
    }}
    const ew = ent.offsetWidth;
    // `x` is `planX + i * cell` with `i >= 0`, so a plan-space floor here
    // could never fire: the plot edge is the only bound there is.
    const ex = Math.min(w - ew - gap, x);
    ent.style.left = ex + 'px';
    placed.push({{y: yE - 10, x0: ex, x1: ex + ew, fixed: true}});

  }});

  // Every remaining line IS context: the plan lives in position boxes now.
  for (const l of near) {{
    const y = s.priceToCoordinate(l.price);
    if (y !== null) push(y - 11, l.title, l.color, l.price, 'ctx');
  }}
  // THE PRICE TAG NO LONGER SILENCES A CONTEXT LABEL. That rule was
  // written when labels were right-aligned against the scale, where the
  // badge really did sit beside them ("AVWAP collé au ticker de prix",
  // round 4); they have lived at left:6 since 2026-08-07 and the badge
  // lives past `w`, so the two cannot touch. What the rule still did was
  // delete the value-area edge exactly when price reached it — "VAH non
  // étiqueté", filed on three rounds by two voices, a mute label at the
  // one moment the level decides anything. Collisions with other LABELS
  // are still resolved below; only the phantom one is gone.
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
    (a, b) => (a.rank !== b.rank ? a.rank - b.rank : a.y - b.y));
  // Context labels live at left:6 and are ~180px wide at most.
  const CTX_X1 = 200;
  for (const t of all) {{
    // Compare where the label WILL be, not where it wanted to be: the
    // lookup used the raw y and the store the clamped one, so three
    // off-scale profile labels all clamped onto one row and printed on
    // top of each other.
    const ty = Math.min(Math.max(t.y, 2), lwc.clientHeight - 22);
    const twin = placed.find(p => Math.abs(p.y - ty) < 22
                                  && (p.x0 === undefined
                                      || (p.x0 < CTX_X1 && 6 < p.x1)));
    // Context yields, never merges: "SL long 1,882.5 · SHORT · weekly
    // value area" put three registers on one line and made the SHORT
    // trigger ambiguous (round 4, twice). The appendix carries the value
    // area; the chart carries the decision.
    if (t.kind === 'ctx' && twin) {{
      const h = drawn.get(t.price);
      if (h) {{ s.removePriceLine(h); drawn.delete(t.price); }}
      else if (t.band && --t.band.left === 0) t.band.el.remove();
      continue;
    }}
    // Two roles at a price is a merge; three is a sentence. A third
    // claimant yields the same way context does.
    if (twin && twin.texts.length >= 2) continue;
    // A plan label never absorbs a context one: the plan is fixed, and
    // "POC 64,100 · SHORT 63,700" would be two indicators in one breath.
    if (twin && twin.fixed) continue;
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
    p.y = ty;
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
  // pass over everything. Context labels stay against the LEFT edge now:
  // the right belongs to the plan (see the boxes below), and a rule the
  // eye can see beats a rule it has to infer.
  // `placed` also holds the PLAN labels' boxes, which have no tag of
  // their own to move — they were positioned when they were drawn. This
  // loop threw on the first of them and left every context label at
  // left:0, which is exactly the kind of silent JS failure a render test
  // catches and a content test never would.
  for (const p of placed) if (p.tag) p.tag.style.left = '6px';

  // THE NO-TRADE ZONE IS OFF THE CHART (Vincent, 2026-08-07: "pour le
  // chart à mon avis pas besoin de la zone de non trade"). Three
  // renderings were tried and each collided with something: full width
  // it fought the volume profile for the one channel a shaded region
  // has; in the plan space it covered almost the same prices as the
  // long's RISK box and cost the chart a full point; as floating words
  // it sat over the candles. There was never anything to draw — the zone
  // IS the gap between two entry lines that are already on the picture,
  // and the header states its bounds. The Decision Box owns the rule.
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
