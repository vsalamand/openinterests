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


def _filter_notes(state, read) -> dict:
    """{direction: reason} for branches the swing-2.0 emission filter takes
    off the table — SAME source as the Decision Box and the branch line
    (the chart was the one surface with no observation-only flag once, and
    must never be again). Empty when state is absent (agent variant,
    caption-only calls) — the caption then falls back to the R:R flag."""
    if not isinstance(state, dict):
        return {}
    from openinterests.renderers.long_form import _emission_filter_note
    profile = "swing" if "swing" in ((read.meta.cadence) or "") else "full"
    out = {}
    for lv in read.levels:
        note = _emission_filter_note(state, lv, profile)
        if note:
            out[lv.direction] = note
    return out


def plan_caption(read, state: "dict | None" = None) -> str:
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
    notes = _filter_notes(state, read)
    for d, trig, tgt, inv, grade, rr in ups + dns:
        arrow = "▲" if d == "up" else "▼"
        side = "Long" if d == "up" else "Short"
        cmp_ = ">" if d == "up" else "<"
        out.append(f"{arrow} {side} {cmp_} {_fmt_px(trig, scale)}")
        net = (rr - friction) if rr else None
        tail = (f"   target {_fmt_px(tgt, scale)} · stop {_fmt_px(inv, scale)}")
        if d in notes:
            # Same verdict as the Decision Box: filtered by rule beats the
            # ratio flag — the picture is the entry point and must not
            # advertise a branch the plan of record does not offer.
            tail += " — observation only (filtered)"
        elif net is not None:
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


def _positions(branches: list, scale: float, friction: float,
               filter_notes: "dict | None" = None) -> list:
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
            "weak": (net is not None and net < 2.0)
                    or d in (filter_notes or {}),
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
                # STATE AND SIDE, both words (Vincent, 2026-08-08 soir,
                # reversing his own morning call after seeing the render).
                # The morning ruling — state only — priced a constraint
                # that no longer exists: it bought back room in a ~84px
                # cell when three cards shared one frame, and one chart
                # per card gave every pill the whole plan space. With the
                # constraint gone, redundancy wins: the colour and the
                # AREA still carry the side, and the word confirms what
                # the colour only suggests on a phone in sunlight.
                # The SHORT FORM keeps the state and drops the side — the
                # side has two other carriers, the state has none — and
                # only fires in the packed-layout backstop.
                "entry_txt": (f"{'WAITING' if wait else 'IN'} "
                              f"{'LONG' if long_ else 'SHORT'} "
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
        # A PICTURE THAT CANNOT BE READ IS NOT A PICTURE. Measured on the
        # layout: the plan space holds three position boxes at a phone's
        # width; from the fourth the entry pills spill into the next
        # cell, opaque, over its boxes. The book already answers this —
        # it lists five orders and counts the rest — so the chart follows
        # the same rule, keeps the NEAREST three (what is about to
        # happen) and SAYS what it left out. A silent cap reads as "this
        # is everything", which is the one thing it must not say.
        # OPEN FIRST, then by proximity. Sorting on distance alone drops
        # a position that filled far from spot in favour of three waiting
        # orders — a book chart with nothing in position while its own
        # caption says "1 in position" (found by `/code-review`). The
        # text book never caps what is carried either.
        positions.sort(key=lambda q: (bool(q.get("pending")),
                                      abs(q["entry"] - spot_ref)))
        overflow = max(0, len(positions) - 3)
        positions = positions[:3]
    else:
        overflow = 0
        from openinterests.read import friction_for
        positions = _positions(branches, scale, friction_for(cadence),
                               filter_notes=_filter_notes(state, read))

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
    # AND THE SAME NUMBER, not merely the same rounding. The header said
    # `spot 64,948` (the live price) beside the badge's `64947` (the last
    # CLOSE): two different facts reading as one price rounded twice on
    # one image, filed three times at rounds 19 and 20. The badge is the
    # library's standard and is not ours to change, so the header states
    # what the badge states — the marker IS the last close.
    snapped = round(last_close / minmove) * minmove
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
        if overflow:
            rule += f" · +{overflow} further out, not drawn"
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
// A far leg must not stretch the axis until the candles are a ribbon
// (reader comparison 2026-08-06) — so the SCALE only counts a leg that
// stays inside a modest extension of the candle range. What used to
// follow from that was a second job, done by hand: every leg was
// pre-clamped onto a `drawTarget`/`drawStop` so the box would not spill
// off the pane. The plan is a canvas primitive now and the pane clips it
// natively, so the clamp survives only where it belongs — in the scale,
// and on the LABEL, which is named at the edge with an arrow.
const clamp = (v) => Math.max(cLo - room, Math.min(cHi + room, v));
// THE ENTRY IS NEVER CLAMPED. A target may sit off the frame — the
// caption carries its number and the box wears a torn edge — but an
// entry that does is a picture of nothing: no box, no line, no pill,
// and on a one-card book chart that is the whole subject (found by
// `/code-review`).
const pxs = near.map(l => l.price).concat(
  D.positions.flatMap(p => [p.entry, clamp(p.stop), clamp(p.target)]));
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

// ── The plan is a SERIES PRIMITIVE ───────────────────────────────────
// Vincent, 2026-08-08: *"pourquoi tu n'utilises pas les éléments natifs
// de TradingView ? On perd du temps à réinventer la roue."* He is right
// about the drawing layer. Lightweight Charts ships no indicator and no
// drawing tool — the long/short tool lives in the licensed Charting
// Library, which would recompute its own numbers from a datafeed, and
// the picture must show the numbers the brief states and the cards hash.
// But since v4 it exposes `attachPrimitive`, whose whole purpose is
// drawing objects in price/time space, and we were using it zero times:
// 227 lines of absolutely-positioned <div>s over the canvas, with their
// own coordinate arithmetic and their own clipping.
//
// So: LAYOUT stays ours — where a label sits is policy, and every rule
// below is a closed finding — while PAINTING is the library's canvas.
// The pane clips, which retires the pre-clamped `drawTarget`/`drawStop`
// geometry, and the layout is published on `window.__plan` so the render
// tests measure the very object the renderer paints from, instead of
// measuring a DOM result and hoping the two agree (they did not: a guard
// comparing tops against centres shipped this morning).
const FAMILY = '-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif';
const _m = document.createElement('canvas').getContext('2d');
const font = (size, weight) => (weight || 700) + ' ' + size + 'px ' + FAMILY;
const textW = (t, size, weight) => {{
  _m.font = font(size, weight);
  return _m.measureText(t).width;
}};
const TAG_GAP = 26;

// The whole plan, computed for a pane of (w, h). Pure: same inputs, same
// layout — which is what makes it testable without a browser guessing.
function planLayout(w, h) {{
  const boxes = [], lines = [], labels = [];
  // THE LIBRARY'S OWN PRICE MARKER OWNS A ROW (its dashed line across the
  // pane) AND A BADGE (on the scale, just past `w`). Every vision round
  // since 2026-08-05 filed the same collision four or five times —
  // `LONG 64,900` against the badge `64947`, `stop 1,917.5` against
  // `1,915.5`, the `IN` pill against the marker: two different prices
  // reading as one row because the plan label ends flush against the
  // badge. A label may never leave its line (that rule is what keeps a
  // stop at the stop), so the only free axis is the horizontal one —
  // Vincent's arbitration, 2026-08-08.
  const tagY = s.priceToCoordinate(D.rows[D.rows.length - 1].close);
  const onTagRow = (y) => tagY !== null && Math.abs(y - tagY) < 22;
  const planX = w * (1 - PLAN) + 4;
  const planW = w - planX - 6;
  const n = D.positions.length || 1;
  const cell = planW / n;
  const fs = n <= 2 ? 16 : 13;

  // A label is placed by its ANCHOR LINE and centred in its cell, then
  // pushed left as far as the gutters demand — never up or down. `cy` is
  // the line it speaks for; `y`/`h` are the painted box, which is what
  // collides and what the tests measure.
  const put = (cy, text, color, size, weight, cellX, cellW, price, atEdge) => {{
    // EVERY LABEL IS CONFINED TO ITS POSITION'S OWN CELL. Anything
    // anchored outside it lands on the NEIGHBOUR when the book holds
    // more than one trade, which is how "64,100" and "SHORT 63,700"
    // collided in the first place. The divs got this from `width: bw`
    // and the primitive has to say it: measured on a seven-card book,
    // dropping it printed `WAITING 67,8567,757` (found by
    // `/code-review`).
    // It SHRINKS to fit rather than spilling — losing size is cheaper
    // than losing the neighbour. A cell too small even at the floor is a
    // book with more cards than a picture can hold: the label is clipped
    // to its cell, as the divs were, and says so in the layout so a test
    // can hold the line at which it starts happening.
    let size2 = size;
    while (size2 > 9 && textW(text, size2, weight) > cellW - 2) size2--;
    const tw = Math.min(textW(text, size2, weight), cellW - 2);
    const truncated = textW(text, size2, weight) > cellW - 2;
    const bh = Math.round(size2 * 1.35);
    let cx = cellX + cellW / 2;
    // Its own cell first, then the gutters — both only ever move it
    // left, so the cell it belongs to keeps it.
    cx = Math.min(cx, cellX + cellW - tw / 2 - 1);
    cx = Math.max(cx, cellX + tw / 2 + 1);
    if (onTagRow(cy)) cx = Math.min(cx, w - TAG_GAP - tw / 2);
    cx = Math.min(cx, w - 2 - tw / 2);
    cx = Math.max(cx, tw / 2 + 2);
    size = size2;
    const lb = {{text, color, size, weight: weight || 700, cy, price: price,
                // A label named at the FRAME EDGE has left its line on
                // purpose — the box runs off the pane and the arrow says
                // so. Everything else must still be within a line-height
                // of the price it speaks for, which is the rule that
                // keeps a stop at the stop.
                atEdge: !!atEdge, truncated,
                cellX, cellW,
                x: cx - tw / 2, y: cy - bh / 2, w: tw, h: bh, plan: true}};
    labels.push(lb);
    return lb;
  }};

  D.positions.forEach((p, i) => {{
    const x = planX + i * cell;
    // A wider gutter: the long's risk box and the short's sat almost
    // flush and read as a single block, so two opposite trades looked
    // like one (round-6 review).
    // WIDER AGAIN (V-89, round 16, both voices on both books): when two
    // cards sit close in PRICE their boxes share rows, and twenty pixels
    // between them read as one object with a seam. The separation cannot
    // be vertical — a box spans the prices it spans — so it is the only
    // axis left, and it is worth more than the width it costs.
    // A REAL MARGIN BEFORE THE SCALE, on the last cell only: at 6px the
    // box edge sat against the axis and the badge above it ("boîte verte
    // collée à l'axe de prix, marge droite nulle", round 21). Taking it
    // out of the plan space instead would narrow EVERY cell, and the
    // six-figure pill has no room to give.
    const bw = Math.min(Math.max(30, cell - (n > 1 ? 30 : 0)),
                        Math.max(30, w - 14 - x));
    const yE = s.priceToCoordinate(p.entry);
    const yT = s.priceToCoordinate(p.target);
    const yS = s.priceToCoordinate(p.stop);
    if (yE === null || yT === null || yS === null) return;
    // A CLIPPED EDGE IS NOT AN EDGE. When a leg runs off the frame the
    // box stops at the pane, and that border then reads as the target
    // itself — "boîte +15.8R tronquée : cible 57,759 hors cadre, le bas
    // de boîte se lit comme la cible" (round 12). The pane does the
    // clipping now; what is still ours is knowing it happened, so the
    // border on that side is dropped and the label carries an arrow.
    const clipped = yT < 0 || yT > h;
    const stopClipped = yS < 0 || yS > h;
    // Where the cut is DRAWN — at the pane, not at the box's own edge,
    // which is off-screen by definition when the leg is clipped. In the
    // layout because it is a placement decision, and because a painting
    // nothing measures is a painting nobody can hold in place.
    const tearOf = (y) => (y < yE ? 3 : h - 3);
    // The box on the profit side is profit, whichever way the trade
    // points — the AREA is the semantics, which is why five rounds of
    // reviewers could not tell a short's target from its stop while
    // colour and dash pattern were being asked to carry it.
    // V-31 IS SUPERSEDED, deliberately and said out loud. It capped the
    // red fill at 0.195 because a heavier one hid the library's dashed
    // price line — a real defect, filed once. Against it: "le remplissage
    // de la boîte rouge est quasi invisible, seule la bordure porte
    // l'aire" has now been filed at rounds 15, 16, 18 and 19, by every
    // voice, on both products. The AREA is the semantics of this
    // standard: a risk zone nobody can see is the object failing at its
    // one job, while the price line stays visible everywhere outside the
    // box and on the axis badge, which is where a trader reads it. The
    // trade is stated because a closed row is not reopened silently.
    const alpha = (warm) => (p.pending ? .17 : .20) * (warm ? 1.3 : 1);
    boxes.push({{x, w: bw, y0: yE, y1: yT, rgb: '67,197,138', warm: false,
                 alpha: alpha(false), pending: !!p.pending, weak: !!p.weak,
                 clipped, tearY: clipped ? tearOf(yT) : null, pos: i}});
    boxes.push({{x, w: bw, y0: yE, y1: yS, rgb: '224,122,119', warm: true,
                 // THE HUE, NOT THE ALPHA. "Le risque se lit moins vite
                 // que le gain" (round 16, on the book): at equal alpha a
                 // dark salmon on #131517 carries less than the mint
                 // green does — so the fill also gets a brighter red,
                 // and the border keeps the colour the side is
                 // identified by. (The alpha itself is set above.)
                 fillRgb: '245,120,114',
                 alpha: alpha(true), pending: !!p.pending, weak: !!p.weak,
                 clipped: stopClipped,
                 tearY: stopClipped ? tearOf(yS) : null, pos: i}});
    // A WAITING ORDER HAS NO ENTRY LINE, and does not need one: its
    // entry is the edge the two boxes SHARE, drawn across the whole cell
    // by the boxes themselves and named by the pill sitting on it. The
    // line was a third drawing of the same level and it cost a finding
    // every round it existed — dashes read as the open position's
    // (three rounds), dashes crossing the neighbouring cards (round 12),
    // and the stray mark left where the opaque pill covered its first
    // hundred pixels (round 15, both voices).
    // NEUTRAL, like the tool's own entry line: a short's entry drawn in
    // red carries the same code as "stop". It FADES into the history
    // rather than slicing through it — at full strength across the frame
    // it was "du bruit visuel à gauche" on both agent charts.
    if (!p.pending) lines.push({{x0: 0, x1: w, y: yE, pos: i,
                             rgb: '232,230,225'}});

    // EACH LABEL ON ITS OWN EDGE, both directions. A short's target is
    // BELOW its entry and its stop ABOVE — the long-only arithmetic put
    // both back on the entry line, which is the "label away from its
    // line" defect this whole rewrite exists to end.
    // The entry pill occupies [yE-10, yE+10]; a target or stop label
    // whose own row falls inside it is pushed just clear, never more
    // than the 22px the anchor test allows.
    // Stated in CENTRES, because a canvas label is placed by its middle
    // where a div was placed by its top. Same geometry as the DOM
    // version to the pixel — the numbers are its `-19 / -35 / +16` plus
    // the half line-height the anchor test was already adding back.
    const outer = (y, ref) => (y < ref ? Math.min(y - 8, ref - 24)
                                       : Math.max(y + 11, ref + 27));
    // A clipped leg is named at the EDGE of the frame — the box may run
    // off it, the number may not, or the reader loses the price
    // entirely. The arrow says which way it continues.
    let clampedEdge = false;
    const edge = (y) => {{
      // 22, not 14: a clipped leg now draws a TORN EDGE at the pane
      // boundary, and a label clamped to 14 printed straight over it.
      const v = Math.min(Math.max(y, 22), h - 22);
      if (v !== y) clampedEdge = true;
      return v;
    }};
    const yTgt = edge(outer(yT, yE));
    const tgtClamped = clampedEdge;
    put(yTgt, (clipped ? (p.target > p.entry ? '\\u2191 ' : '\\u2193 ') : '')
        + p.target_txt, '#7fe3b4', fs, 700, x, bw, p.target, clampedEdge);
    // THE RATIO RIDES THE TARGET, always. What a ratio prices is the
    // distance to the target, so it belongs to that number — inside the
    // profit box when the box has room, just beyond the target label
    // when it does not, which is a choice of SIDE, never of anchor.
    // AMBER under the minimum, not red: the ratio sits INSIDE the profit
    // box, and a red warning on a green area is a colour contradiction
    // ("label rouge dans la boîte verte du long", round 11).
    if (p.rr) {{
      // V-86, SIX FOIS EN UN ROUND, les deux voix, sur les quatre charts:
      // "ratios trop fins/petits sur mobile sombre". It was the smallest
      // and lightest text on the picture, and it is the number that
      // prices the trade. One step down from the price it qualifies, not
      // three, and at the same weight — the hierarchy survives a single
      // step.
      // THE SAME BODY AS THE PRICES. Round 16 raised it one step and
      // round 17 confirmed V-86 closed — then round 18 came back five
      // times with a DIFFERENT argument, and a better one: "le ratio est
      // en corps plus petit que les prix d'arête alors que c'est l'info
      // décisionnelle", "le payoff mérite le même corps de texte". A
      // price says where; the ratio says whether it is worth taking.
      // Nothing on this picture outranks it, so nothing above it in size.
      const rsize = fs;
      const rh = Math.round(rsize * 1.35), th = Math.round(fs * 1.35);
      // INSIDE THE PROFIT BOX when the box has room, which is where the
      // standard puts it and where it stays ATTACHED to what it prices.
      // Placed unconditionally beyond the target it sat OUTSIDE the box,
      // and on a wide plan the target clips to the frame, so the ratio
      // ended up alone against the time axis (round 10).
      // FROM THE BOX EDGE, not from the target label. The label sits
      // just OUTSIDE the box, so stepping off it put the ratio three
      // pixels inside the border — "annotation collée au bord bas,
      // padding interne inégal", eleven filings in round 17, the
      // dominant finding of the round. Measured from `yT`, the inset is
      // the same on every box whatever the label did.
      const step = th / 2 + rh / 2 + 3;
      const inset = rh / 2 + 10;
      const room2 = Math.abs(yTgt - yE) > th + rh + 24;
      // …EXCEPT when the leg is clipped: there is no visible box edge to
      // inset from, and insetting from the off-frame one puts the ratio
      // on the target label that was itself pushed to the frame.
      // …and whenever the TARGET LABEL was pushed to the frame, clipped
      // or not: insetting from a `yT` the label could not follow puts the
      // two on each other. A target thirty pixels from the pane edge is
      // not clipped and still moves its label (found by `/code-review`).
      const ry = (room2 && !clipped && !tgtClamped)
        ? (yTgt < yE ? yT + inset : yT - inset)
        : room2 ? (yTgt < yE ? yTgt + step : yTgt - step)
                : (yTgt < yE ? yTgt - step : yTgt + step);
      put(edge(ry), p.rr + (p.weak ? ' \\u00b7 below 2R' : ''),
          p.weak ? '#e0a458' : '#7fe3b4', rsize, 700, x, bw, null);
    }}
    // EVERY BOX NAMES ITS OWN RISK EDGE. A stop that is also another
    // position's entry lives in ANOTHER CELL, so dropping its label does
    // not remove a duplicate, it removes the only number on that box's
    // edge — "stop du LONG sans prix affiché", filed twice, once GRAVE.
    clampedEdge = false;
    const ySl = edge(outer(yS, yE));
    put(ySl, (stopClipped ? (p.stop > p.entry ? '\\u2191 ' : '\\u2193 ') : '')
        + p.stop_txt, '#f0a3a0', fs, 700, x, bw, p.stop, clampedEdge);

    // THE ENTRY PILL. On the line, on a pill: centred in the box it read
    // as a box edge ("SHORT 63,300 à cheval sur la frontière rouge/verte
    // — entrée ? cible ?"). A pill says "this names the line", which it
    // does. LEFT-ALIGNED in its cell and inside the plan space: centred,
    // it drifted against the price scale; pushed out to the left of the
    // cell, it landed on the last candles and hid the wicks it covered.
    // Same gutter as the labels when the entry sits on the marker's row
    // — an entry AT the live price is exactly when a book is worth
    // looking at, and it is the piece reviewers named most often against
    // the badge.
    const gap = onTagRow(yE) ? TAG_GAP : 2;
    const avail = Math.min(cell - (n > 1 ? 6 : 0), w - gap - x);
    // It SHRINKS to fit, and the P&L is the first thing to go — the
    // state and the level are what the pill exists for. Dropping
    // `IN`/`WAITING` by CARD COUNT cost the reader exactly that: with
    // three cards a filled long read `LONG 64,900`, and a reviewer
    // inferred from the price alone that it was a waiting order (V-68).
    // The old fallback swapped in `short_txt`, which has been the SAME
    // STRING as `entry_txt` since the pill became state-only — so it did
    // nothing, and a pill that did not fit spilled onto its neighbour's
    // boxes instead (found by `/code-review`, measured at today's
    // six-figure BTC scale).
    // Sheds in order: the P&L first, then size, then the SIDE (the short
    // form keeps the state, which has no other carrier, and only fires in
    // the packed-layout backstop — one chart per card gives the full pill
    // the whole plan space), and truncates only past all three.
    // …and the SIDE goes before the P&L: the side has two other carriers
    // (colour, area), the unrealised R has none — shedding the R first
    // deleted the number the pill exists for while keeping the word it
    // can afford to lose (found by `/code-review`).
    let ptxt = p.entry_txt;
    const pw = (extra, z) => textW(ptxt, z, 700)
      + (extra ? textW('  \\u00b7 ' + extra, z, 700) : 0) + 14;
    let pnl = (p.pnl && n <= 2) ? p.pnl : '', pz = fs;
    while (pz > 10 && pw(pnl, pz) > avail) pz--;
    if (pw(pnl, pz) > avail && p.short_txt !== ptxt) {{
      ptxt = p.short_txt;
      pz = fs;
      while (pz > 10 && pw(pnl, pz) > avail) pz--;
    }}
    if (pnl && pw(pnl, pz) > avail) {{
      pnl = '';
      pz = fs;
      while (pz > 10 && pw(pnl, pz) > avail) pz--;
    }}
    const pillTruncated = pw(pnl, pz) > avail;
    let ew = Math.min(pw(pnl, pz), Math.max(avail, 30));
    const ex = Math.min(w - ew - gap, x);
    // NO ORPHAN STUB. There is no pending line any more, but the entry
    // is still drawn — it is the edge the two boxes SHARE, running the
    // full cell — and an opaque pill covering all but its last few
    // pixels leaves a mark that reads as a residue: "tiret gris orphelin
    // après la pastille" came back on the ETH book in round 16, in its
    // new form. Under a dash period, the pill's own background absorbs
    // what is left rather than leaving it to be read as debris.
    const stub = (x + bw) - (ex + ew);
    if (stub > 0 && stub < 14) ew = (x + bw) - ex;
    const eh = Math.round(pz * 1.4) + 4;
    labels.push({{text: ptxt, pnl, color: p.color, size: pz, weight: 700,
                  // Coloured by SIGN, not by side: "-0.6R" printed inside
                  // a green label is a contradiction the eye resolves the
                  // wrong way.
                  pnlColor: pnl.startsWith('-') ? '#ff7b74' : '#7fe3b4',
                  cy: yE, price: p.entry, x: ex, y: yE - eh / 2,
                  // The pill is ON its line by construction: it names the
                  // entry, and the entry is where the two boxes meet.
                  atEdge: false, truncated: pillTruncated,
                  cellX: x, cellW: cell,
                  w: ew, h: eh, pill: true, plan: true}});
  }});
  // V-85 — A PRICE CARRIED BY TWO ROLES WEARS ONE COLOUR (Vincent's
  // arbitration, 2026-08-08, on a genuine conflict between two closed
  // rows). "Every box names its own risk edge" cannot yield: dropping a
  // number left "stop du LONG sans prix affiché", filed twice, once
  // GRAVE. "One price printed once" cannot yield either: the same level
  // in two graphies at one height is read as two levels — the short's
  // entry and the long's stop share the no-trade zone's lower edge by
  // construction, so this is structural, not incidental.
  //
  // Both numbers stay. What goes is the CONTRADICTION between them: the
  // shared price owns neither role's colour, exactly as a merged context
  // label already does since the round-4 review. The eye then reads one
  // level with two boxes touching it, which is the truth.
  const byPrice = {{}};
  for (const lb of labels) {{
    if (lb.price === null || lb.price === undefined) continue;
    const k = lb.price.toFixed(4);
    (byPrice[k] = byPrice[k] || []).push(lb);
  }}
  for (const k of Object.keys(byPrice)) {{
    if (byPrice[k].length < 2) continue;
    for (const lb of byPrice[k]) {{
      lb.color = '#d8d4cc';
      lb.sharedPrice = true;
    }}
  }}
  return {{boxes, lines, labels, planX, planW, cell, w, h}};
}}

function paintPlan(ctx, L) {{
  const paneH = L.h;
  ctx.save();
  ctx.textBaseline = 'middle';
  for (const b of L.boxes) {{
    // Under the 2R minimum the brief says "observation only". The box
    // says so too: dimmed, so it reads as a level to watch and not as a
    // trade on offer.
    ctx.globalAlpha = b.weak ? .45 : 1;
    const y0 = Math.min(b.y0, b.y1), y1 = Math.max(b.y0, b.y1);
    ctx.fillStyle = 'rgba(' + (b.fillRgb || b.rgb) + ',' + b.alpha + ')';
    ctx.fillRect(b.x, y0, b.w, y1 - y0);
    ctx.strokeStyle = 'rgba(' + b.rgb + ',' + (b.warm ? .95 : .75) + ')';
    ctx.lineWidth = b.warm ? 2 : 1;
    ctx.setLineDash(b.pending ? [5, 4] : []);
    ctx.beginPath();
    // The entry side and the two flanks always; the far side only when
    // the leg is on the frame — an open edge is what "it continues past
    // here" looks like.
    const far = (b.y1 < b.y0) ? y0 : y1, entry = b.y0;
    ctx.moveTo(b.x, entry); ctx.lineTo(b.x + b.w, entry);
    ctx.moveTo(b.x, y0); ctx.lineTo(b.x, y1);
    ctx.moveTo(b.x + b.w, y0); ctx.lineTo(b.x + b.w, y1);
    if (!b.clipped) {{ ctx.moveTo(b.x, far); ctx.lineTo(b.x + b.w, far); }}
    ctx.stroke();
    ctx.setLineDash([]);
    // A CUT EDGE, SAID EXPLICITLY. Dropping the border was the honest
    // half — a closed edge would claim the target is there — but "no
    // border" is a thing the reader has to NOTICE, and the round-16
    // review asked for the cut to be drawn ("clamper la boîte avec un
    // bord « coupé » explicite serait plus honnête"). A torn edge is the
    // idiom every chart uses for a broken axis, and the arrow label
    // already carries the number it continues to.
    if (b.clipped) {{
      // AT THE PANE, not at the box's own edge — which is off-screen by
      // definition when the leg is clipped, so the tear was drawn where
      // nobody could see it.
      const cy = b.tearY;
      ctx.strokeStyle = 'rgba(' + b.rgb + ',.95)';
      ctx.lineWidth = 2;
      ctx.beginPath();
      const step = 7, dir = (b.y1 < b.y0) ? 1 : -1;
      for (let px = b.x; px < b.x + b.w; px += step) {{
        ctx.moveTo(px, cy);
        ctx.lineTo(Math.min(px + step / 2, b.x + b.w), cy + dir * 4);
        ctx.lineTo(Math.min(px + step, b.x + b.w), cy);
      }}
      ctx.stroke();
    }}
  }}
  ctx.globalAlpha = 1;
  for (const ln of L.lines) {{
    const g = ctx.createLinearGradient(ln.x0, 0, ln.x1, 0);
    g.addColorStop(0, 'rgba(' + ln.rgb + ',0)');
    // IT FADES LATER (round 16): "les lignes d'entrée s'étendent jusqu'au
    // bord gauche par-dessus les bougies, alors que le plan vit à
    // droite". The level still has to read against the price action that
    // produced it — that is why it is not simply cut at the plan space —
    // but it needs less of the frame to do it.
    g.addColorStop(.55, 'rgba(' + ln.rgb + ',0)');
    g.addColorStop(.72, 'rgba(' + ln.rgb + ',.95)');
    g.addColorStop(1, 'rgba(' + ln.rgb + ',.95)');
    ctx.fillStyle = g;
    ctx.fillRect(ln.x0, ln.y - 2, ln.x1 - ln.x0, 4);
  }}
  for (const lb of L.labels) {{
    ctx.font = font(lb.size, lb.weight);
    ctx.textAlign = 'left';
    if (lb.pill) {{
      ctx.save();
      // THE PILL IS OPAQUE, AND IT WEARS ITS SIDE. At .96 over a fill of
      // .13 it read as a chip on dark; over the heavier fills of round 19
      // it reads as a brown blob — "pastille WAITING en brun foncé",
      // "noire sur ligne pointillée, texte peu contrasté", four filings
      // in round 21 while the IN pill was confirmed "parfaitement
      // alignée, conforme". Same geometry, different background: fully
      // opaque, with a hairline in the card's own colour so the pill
      // reads as an object on top rather than a hole in the box.
      ctx.strokeStyle = lb.color;
      ctx.lineWidth = 1;
      // A pill that still does not fit is clipped to its own width, so
      // it can never print over the neighbouring card's boxes.
      if (lb.truncated) {{
        ctx.beginPath();
        ctx.rect(lb.x, lb.y - 2, lb.w, lb.h + 4);
        ctx.clip();
      }}
      ctx.fillStyle = '#131517';
      ctx.beginPath();
      ctx.roundRect(lb.x, lb.y, lb.w, lb.h, 3);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = lb.color;
      ctx.fillText(lb.text, lb.x + 7, lb.cy);
      if (lb.pnl) {{
        // Coloured by SIGN, not by side: "-0.6R" printed inside a green
        // label is a contradiction the eye resolves the wrong way.
        ctx.fillStyle = lb.pnlColor;
        ctx.fillText('  \\u00b7 ' + lb.pnl,
                     lb.x + 7 + textW(lb.text, lb.size, lb.weight), lb.cy);
      }}
      ctx.restore();
    }} else {{
      ctx.save();
      // A BACKDROP, like the context labels have. A plan label crossed by
      // the library's dashed price line — or by a pending box's dashes —
      // is read one digit at a time, and "étiquette chevauche les
      // pointillés" is half of what V-91 has been counting. Light enough
      // that it reads as a shadow rather than a chip.
      // CLIP FIRST, then paint: a backdrop drawn before the cell clip
      // bleeds past the cell edge on a label the clamps pushed left.
      if (lb.truncated) {{
        ctx.beginPath();
        ctx.rect(lb.cellX, lb.y - 4, lb.cellW, lb.h + 8);
        ctx.clip();
      }}
      ctx.fillStyle = 'rgba(19,21,23,.72)';
      ctx.beginPath();
      ctx.roundRect(lb.x - 4, lb.y, lb.w + 8, lb.h, 3);
      ctx.fill();
      ctx.shadowColor = '#131517';
      ctx.shadowBlur = 3;
      ctx.shadowOffsetY = 1;
      ctx.fillStyle = lb.color;
      ctx.fillText(lb.text, lb.x, lb.cy);
      ctx.restore();
    }}
  }}
  ctx.restore();
}}

s.attachPrimitive({{
  updateAllViews() {{}},
  paneViews() {{
    return [{{
      zOrder: () => 'top',
      renderer: () => ({{
        draw(target) {{
          target.useMediaCoordinateSpace((scope) => {{
            const L = planLayout(scope.mediaSize.width,
                                 scope.mediaSize.height);
            // The layout the renderer paints from IS the layout the
            // tests read. Measuring the DOM result and hoping it agrees
            // with the rule that produced it is how a guard comparing
            // tops against centres shipped green this morning.
            window.__plan = L;
            paintPlan(scope.context, L);
          }});
        }},
      }}),
    }}];
  }},
}});

// Post-layout overlays (reader 2026-08-05): the library only renders line
// titles inside axis chips, and six stacked chips were unreadable on
// mobile. So: TP/SL lines carry NO axis chip — an in-chart label at the
// line's left end names them instead.
// The PLAN is on the canvas now; what remains here is the market
// CONTEXT — the value area, the POC, the AVWAP — whose placement is a
// collision policy, not a drawing.
requestAnimationFrame(function ctxPass() {{
  const lwc = document.getElementById('lwc');
  const w = chart.timeScale().width();
  // The plan claims its rows first, so the pass needs the layout the
  // primitive published on its first paint.
  if (!window.__plan) {{ requestAnimationFrame(ctxPass); return; }}
  // ONE LABEL QUEUE, period (2026-08-07). Three independent placement
  // systems used to write at left:10px — the band labels, the zone label
  // and the line labels — each de-colliding only against its own kind. On
  // a real chart "AVWAP", "weekly value area", "spot" and "no-trade zone"
  // therefore landed on top of each other, which is the collision every
  // vision review reported since 2026-08-05. They share a queue.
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
  // the line inside it, each named with its standard abbreviation.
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
  // A label is created by `mk`: pill on dark, at the LEFT edge — the
  // left holds the market, the right holds the plan, two regions the eye
  // can see instead of two columns of the same kind of thing.
  const mk = (text, color, price, cls) => {{
    const tag = document.createElement('div');
    // The class is the test seam: render tests walk .lbl and fail on an
    // overlap or a label that drifted off its line. `data-price` carries
    // the PRICES the label speaks for (comma-separated once merged), so
    // the anchor test recomputes the line's own y instead of trusting my
    // arithmetic.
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
  // The plan's own rows, as the primitive laid them out: a context label
  // yields to them, and they are FIXED — a plan label never absorbs a
  // context one, because "POC 64,100 · SHORT 63,700" would be two
  // indicators in one breath.
  const placed = window.__plan.labels.map(
    lb => ({{y: lb.y, x0: lb.x, x1: lb.x + lb.w, fixed: true, texts: []}}));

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


def screenshot_many(pairs, *, env: "dict | None" = None) -> int:
    """Render several (html, png_path) with ONE browser, and return how
    many landed.

    The book draws one picture per card since 2026-08-08, so a launch per
    call turned a page written on every run into a dozen Chromium starts
    (found by `/code-review`). One launch, N pages. Best-effort per item:
    a chart that fails never takes the others with it, and the whole
    thing never raises — the products ship without pictures if it comes
    to that.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return 0
    exe = _find_chromium(env)
    done = 0
    try:
        with sync_playwright() as p:
            kwargs = {"args": ["--no-sandbox", "--disable-gpu"]}
            if exe:
                kwargs["executable_path"] = exe
            browser = p.chromium.launch(**kwargs)
            for html, png_path in pairs:
                try:
                    png_path = Path(png_path)
                    png_path.parent.mkdir(parents=True, exist_ok=True)
                    page = browser.new_page(
                        viewport={"width": WIDTH, "height": HEIGHT},
                        device_scale_factor=2)
                    page.set_content(html, wait_until="load")
                    page.wait_for_timeout(400)  # let the chart paint
                    page.screenshot(path=str(png_path))
                    page.close()
                    done += png_path.exists()
                except Exception:  # noqa: BLE001 — one chart, not all
                    continue
            browser.close()
    except Exception:  # noqa: BLE001 — never blocks a product
        return done
    return done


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
