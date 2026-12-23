"""THE MOMENTUM CHART — TradingView Lightweight Charts on Hyperliquid 4h candles.

Vincent, 2026-10-04: the chart is the element that validates a decision; it
must be on the card and at the top of the plan's page, on the 4h, with the
position and the key levels drawn. ChatGPT's review the same day: a chart
shown BEFORE the trade holds only what was known when it was sent — the
closed candles, the plan price and the buy limit — and the fill appears only
after the execution.

- The candles are the detection's own: it reads 180 closed 4h candles for
  every instrument that passed the Daily filters, and keeps them here at no
  extra read (`save_candles`).
- Two moments (`payload`): « pre » — the closed candles up to a given close,
  the plan price, the buy limit, the stop and the Target; « post » — the
  closed candles and the position from its fill.
- One drawing (`DRAW_JS`) for the plan's page (`script`) and the card's
  picture (`render_png`, a headless Chromium screenshot on the VPS).

The library is vendored (`vendor/`), Apache-2.0, TradingView's attribution
logo kept on the chart.
"""
from __future__ import annotations

import gzip
import bisect
import json
import os
from decimal import Decimal
from pathlib import Path

from .candles import DAILY_DIR, INTERVAL_MS, NotServed, _safe, require_last_daily  # noqa: F401
from openinterests.ideas.indicators import HUNDRED, atr_pct_last

H4_MS = 4 * 3600 * 1000
CANDLES_DIR = "candles-4h"
#: the engine's Daily cache's folder (`strategies.daily_cache`)
CHARTS_DIR = "charts"
#: How many 4h candles a chart frames (about seven days).
FRAMED = 42
#: THE WINDOW EACH TIMEFRAME SHOWS (Vincent, 2026-10-06: « mieux dimensionné pour
#: fit le timeframe »), as trading screens frame them: a day of 15-minute candles,
#: five days of hours, fifteen days of 4h, four months of days, two years of weeks.
FRAMES = {900: 96, 3600: 120, 14400: 90, 86400: 120, 604800: 104}
#: A PAGE'S CHART'S DENSITY AT ITS OPENING (Vincent, 2026-11-29: « pas assez d'historique par défaut » ; 2026-11-30 :
#: « en regardant ce qui est fait par les concurrents pour faire de même »): one candle every 6 px of its width, as the
#: references open theirs — measured on their public pages at 1 440 px, Hyperliquid's 1h 6.0 px, Binance Futures' 1D
#: 6.7 px; TradingView's and Lightweight Charts' own default spacing
BAR_PX = 6
#: THE SHARE OF AN ASSET PAGE'S FRAME ITS CANDLES KEEP (Vincent, 2026-12-06: « fit initial sur bougies visibles sans
#: écrasement par cible distante »): a level joins the frame only while the candles in view still fill a quarter of the
#: PANE, ITS MARGINS INCLUDED (framing 88, the asset page for deciding a trade; its lot 0, the flattened chart; ENA's real 1h candles, 2026-12-07: a quarter of the price range made
#: 77 px of a 402 px pane once the scale's margins, .18 and .14, and the legend's on a phone, up to .45, were taken off).
#: A farther level is named at the frame's edge with its price — the audit of 071404ba's Target at .10411 over candles at
#: .0884–.0951 (27 % of the range, 18 % of the pane) as its Target at .19067
FIT_PCT = 25


def opened_on(tf_s: int, width: float) -> int:
    """HOW MANY CANDLES A PAGE'S CHART `width` PX WIDE OPENS ON AT MOST, ITS UNIT `tf_s` (the page's own rule,
    `oiDrawChart`): all of them while its candles stay in its unit's window's price range (`oiOpenedOn`, review 85)."""
    return max(FRAMES.get(tf_s, FRAMED), int(width // BAR_PX))
#: THE LIVE PRICE LINE AS TRADINGVIEW DRAWS IT (Vincent, 2026-12-09, framing 90 C25: « exactement le même format que
#: sur TradingView […] des petits points, et tu peux la faire de la même couleur que la candle en cours »): small dots,
#: an empty colour so the library colours it as the last candle (it replaces the white long dashes of 2026-10-15).
PRICE_LINE_COLOUR = ""
PRICE_LINE_STYLE = 1                                    # LineStyle.Dotted
VENDOR = Path(__file__).with_name("vendor") / "lightweight-charts.standalone.production.js"
#: THE EMAS' COLOURS (Vincent, 2026-12-01, on review 85's page: « couleurs des EMA: 20 rouge, 50 bleu foncé, 200
#: jaune »): the lines, their legend and the Indicators menu alike, each a hue the product already draws — TradingView's
#: red and blue (the Builder's charts), the yellow of a move's ends. The red is not the candles' nor the stop's
#: (`--oi-down`), and the EMAs' lines are solid where the plan's are dashed or dotted
#: CHANGED WITH THE ASSET PAGE'S MOCK-UPS (framing 106, rule 5 of the axis, validated by Vincent on 2026-12-21: « j'adore,
#: bravo. Je valide ! »): NO INDICATOR COLOUR REUSES A MEANING — red is the stop, Liq. price and down, amber the heat —:
#: EMA 20 sky, 50 blue, 200 light grey (the violet of the chosen limit's EMA, `oiEmaOn`, kept)
EMA_COLOURS = {20: "#7FD4FF", 50: "#3B6EF5", 200: "#C9CDD4", 800: "#A78BFA"}


# -- the candles, kept from the detection -------------------------------------------------

def _kept(root, coin: str, interval: str) -> Path:
    """The file of `coin`'s kept candles: its 4h ones as always, another interval beside them (« AVAX.1h.json.gz »)."""
    return Path(root) / CANDLES_DIR / (f"{_safe(coin)}.json.gz" if interval == "4h" else f"{_safe(coin)}.{interval}.json.gz")


def save_candles(root, by_coin: dict, *, close_ms: int, interval: str = "4h") -> None:
    """Keep each instrument's closed 4h candles as the detection read them,
    one file per instrument, replaced at each detection — or, `interval`, those of an entry's unit (timeframe
    mandate: a 1H entry's card)."""
    folder = Path(root) / CANDLES_DIR
    folder.mkdir(parents=True, exist_ok=True)
    for coin, candles in by_coin.items():
        #: ITS VOLUME TOO when read (Hyperliquid's `v`, the market's units): the asset page's volume bars (manual trade
        #: process, UX-M1 a6); a file kept before has five columns and still loads
        rows = [[k["t"], str(k["o"]), str(k["h"]), str(k["l"]), str(k["c"])] + ([str(k["v"])] if "v" in k else [])
                for k in candles]
        path = _kept(root, coin, interval)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_bytes(gzip.compress(json.dumps(
            {"coin": coin, "close_ms": close_ms, "candles": rows}).encode()))
        os.replace(tmp, path)


def load_candles(root, coin: str, interval: str = "4h") -> list:
    """The closed 4h candles kept for `coin` — or those of `interval` —, oldest first: `[{t, o, h, l, c}]`
    with Decimal prices; [] when none were kept."""
    path = _kept(root, coin, interval)
    try:
        doc = json.loads(gzip.decompress(path.read_bytes()))
    except (OSError, ValueError):
        return []
    return [dict({"t": r[0], "o": Decimal(r[1]), "h": Decimal(r[2]), "l": Decimal(r[3]), "c": Decimal(r[4])},
                 **({"v": Decimal(r[5])} if len(r) > 5 else {})) for r in doc["candles"]]


def kept_close(root, coin: str) -> "int | None":
    """The close the kept 4h candles of `coin` run to (`save_candles`' `close_ms`); None when none are kept."""
    path = Path(root) / CANDLES_DIR / f"{_safe(coin)}.json.gz"
    try:
        return int(json.loads(gzip.decompress(path.read_bytes()))["close_ms"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


# -- what a chart shows ------------------------------------------------------------------

def _ms(iso: str) -> int:
    from openinterests.orders.record import ms
    return ms(iso)


def price_decimals(price) -> int:
    """The decimals a price shows, as Hyperliquid quotes it: five significant
    figures, six decimals at most (Vincent, 2026-10-05: two fixed decimals
    showed every CRV level as « 0.40 »)."""
    x = abs(Decimal(str(price)))
    if x == 0:
        return 2
    return max(0, min(6, 4 - x.adjusted()))


def payload(fiche: dict, candles: list, *, mode: str, until_ms: "int | None" = None, step_ms: int = H4_MS) -> dict:
    """The data of one chart. `mode` « pre »: the candles closed by
    `until_ms` (the moment the chart is sent), the plan price and the buy
    limit — nothing after. « post »: the candles and the position from the
    fill (`execution.declared`). Prices as floats for the browser. `step_ms`: the
    candles' period (4h unless the card's picture is drawn on Daily candles)."""
    if mode not in ("pre", "post"):
        raise ValueError(f"mode {mode!r}")
    declared = fiche["execution"].get("declared")
    if mode == "post" and not declared:
        raise ValueError("a chart after the fill needs a fill")
    if mode == "pre":
        if until_ms is None:
            raise ValueError("a chart before the trade needs the moment it is sent")
        candles = [k for k in candles if k["t"] + step_ms <= until_ms]
    bars = [{"time": k["t"] // 1000, "open": float(k["o"]), "high": float(k["h"]),
             "low": float(k["l"]), "close": float(k["c"])} for k in candles]
    t, s = fiche["target"], fiche["signal"]
    if mode == "post":
        entry, entry_label = float(declared["entry_price"]), "Entry"
        start = _ms(declared["at"]) // H4_MS * H4_MS
    else:
        entry, entry_label = float(fiche["execution"]["suggested"]["entry_price"]), "Plan price"
        start = bars[-1]["time"] * 1000 if bars else _ms(fiche["entry"]["at"])
    return {
        "coin": fiche["instrument"], "mode": mode, "bars": bars, "tf": "4H", "tf_s": 14400,
        "stop": float(fiche["initial_stop"]), "target": float(t["price"]),
        "target_kind": t["kind"], "entry": entry, "entry_label": entry_label,
        "limit": float(fiche["entry_window"]["max_price"]) if mode == "pre" else None,
        "from": start // 1000, "dec": price_decimals(entry),
        "levels": [float(o["price"]) for o in t.get("obstacles", []) if o["price"] != t["price"]],
        "keys": key_levels(fiche, entry),
        #: the structure's points, for a plan that has one (a recommendation of another strategy has none)
        "abc": [{"name": n, "price": float(s[p]), "time": _ms(s[a]) // H4_MS * H4_MS // 1000}
                for n, p, a in (("A", "origin", "origin_at"), ("B", "entry", "entry_at"),
                                ("C", "low", "low_at"))] if s else [],
        #: THE REAL FILL, A MARK AT ITS MOMENT AND ITS PRICE (the four journeys' review, 2026-10-29): never a line
        #: alone, which reads as a price planned or an order resting
        "fills": [{"time": _ms(declared["at"]) // 1000, "price": float(declared["entry_price"])}] if mode == "post" else [],
    }


#: A TIMEFRAME'S WORDS → its seconds
TF_S = {"1h": 3600, "4h": 14400, "Daily": 86400, "Weekly": 604800}


def trigger_payload(trigger: "dict | None", *, short: bool) -> "dict | None":
    """WHAT THE CHART DRAWS OF THE TRIGGER the engine recorded (`strategies.trigger.drawing`), in the browser's
    seconds: the signal candle, a divergence's pivots, a swept level's segment, a structure's A·B·C; None for a
    record written before (nothing more is drawn)."""
    if not trigger:
        return None
    tf_s = TF_S.get(trigger.get("timeframe"), 14400)
    out = {"side": "short" if short else "long",
           "signal": {"time": int(trigger["signal_close_ms"]) // 1000 - tf_s, "tf_s": tf_s}}
    if trigger.get("pivots"):
        out["pivots"] = [{"time": int(v["t_ms"]) // 1000, "price": float(v["price"]),
                          "text": f"RSI {v['rsi']}" if v.get("rsi") else ""} for v in trigger["pivots"]]
        out["pivots_tf_s"] = TF_S.get(trigger.get("pivots_timeframe"), tf_s)
    lv = trigger.get("level")
    if lv:
        out["level"] = {"price": float(lv["price"]), "from": int(lv["from_ms"]) // 1000 if lv.get("from_ms") else None,
                        "to": int(lv["candle_ms"]) // 1000, "tf_s": TF_S.get(lv.get("timeframe"), 14400)}
    #: A·B·C ON THEIR OWN UNIT (timeframe mandate §2): a configuration's, its unit; a record before, the 4h
    abc_s = TF_S.get(trigger.get("abc_timeframe"), 14400)
    if trigger.get("abc"):
        out["abc"] = [{"name": x["name"], "price": float(x["price"]), "time": int(x["t_ms"]) // 1000 // abc_s * abc_s}
                      for x in trigger["abc"]]
    if trigger.get("abc_timeframe"):
        out["abc_tf_s"] = abc_s
    #: A CONFIGURATION'S B AND C, AND THE TRIGGER'S LEVEL, NAMED IN THE CHART — each on the charts its unit reads
    if trigger.get("named"):
        out["named"] = [{"price": float(x["price"]), "title": x["title"], "tf_s": TF_S.get(x.get("timeframe"), 14400),
                         "kind": x.get("kind", "configuration")} for x in trigger["named"]]
    return out


#: THE KEY LEVELS THAT MATTER (Vincent, 2026-10-06: « les key levels importants, pas
#: simplement les deux plus proches »), named on the chart.
KEY_KINDS = {"previous month high": "Month high", "weekly swing high": "Swing high",
             "Hyperliquid all-time high": "ATH"}


#: KEY LEVELS APART (DOGE #15, 2026-10-07: six lines above the Target, four within 3 %):
#: two levels closer than this are one line, and none this close to the Target.
KEY_APART, KEY_OFF_TARGET = 0.02, 0.01
#: THE MORE IMPORTANT KEPT when two meet: the all-time high, the month's high, the
#: extensions, then the weekly swing highs.
KEY_RANK = ("ATH", "Month high", "1.618× ext.", "1.0× ext.", "Swing high")


def key_levels(fiche: dict, entry: float) -> list:
    """`[{price, title}]`: ABOVE THE TARGET (Vincent, 2026-10-06), up to a band (the larger
    of 2R and 10 %): the previous month's high, the weekly swing highs, the all-time high
    and the 1.0 and 1.618 extensions — the more important first, the nearest the Target
    among equals, each kept only 2 % apart from those kept and 1 % from the Target."""
    t = fiche.get("target") or {}
    if not t:
        return []
    target, stop = float(t["price"]), float(fiche["initial_stop"])
    top = target + max(2 * (entry - stop), 0.10 * target)
    levels = fiche.get("levels") or {}
    found = [(float(o["price"]), KEY_KINDS[o["kind"]]) for o in levels.get("observed", [])
              if o["kind"] in KEY_KINDS]
    proj = levels.get("projected") or {}
    found += [(float(proj[k]), name) for k, name in (("x1", "1.0× ext."), ("x1618", "1.618× ext."))
              if proj.get(k)]
    apart = lambda a, b, gap: abs(a / b - 1) >= gap                     # noqa: E731
    kept = []
    for price, title in sorted(found, key=lambda x: (KEY_RANK.index(x[1]), x[0])):
        if (target < price <= top and apart(price, target, KEY_OFF_TARGET)
                and all(apart(price, k["price"], KEY_APART) for k in kept)):
            kept.append({"price": price, "title": title})
    return sorted(kept, key=lambda k: k["price"])


def closed(p: dict, *, exit_ms: int) -> dict:
    """A CLOSED TRADE'S CHART (Vincent, 2026-10-05): the zones stop at the exit's
    candle, and the chart is framed on the trade — sixteen candles before the
    entry, six after the exit; no price now."""
    times = [b["time"] for b in p["bars"]]
    to = exit_ms // H4_MS * H4_MS // 1000
    #: A CANDLE STILL OPEN IS NOT KEPT (DOGE #15, 2026-10-06): an entry or an exit inside
    #: it is framed on the last kept candle, never a page left unrendered.
    at = lambda t: bisect.bisect_right(times, t) - 1                     # noqa: E731
    #: `end`, the exact end (2026-10-08): the 1h and 15m views of a closed chart stop there
    return {**p, "to": to, "end": exit_ms // 1000, "frame": {"from": at(p["from"]) - 16, "to": at(to) + 6}}


#: ONE DRAWING for the page and the picture: candles, the stop, entry and Target
#: lines named on the axis, the levels between in grey, A·B·C, and the risk and
#: reward zones from the entry's candle to the right edge. With `{web: true}`
#: (the frozen UX of 2026-10-05), the web chart names no position line — the
#: zones say the trade —, keeps the key levels' lines without their value, shows
#: the price now with its value and says it is Hyperliquid's; the page and the
#: card's picture quote prices to the market's own precision.
DRAW_JS = r"""
//: THE CHART'S ONE VERSIONED STORE (framing 106, lot 2): every choice the chart keeps in this browser under one key,
//: `oi.chart` = {v, tf, favs, ct, lg, ind, ind3, ind3h, ind3r, candleW, scale, seen}. THE EIGHT KEYS SERVED BEFORE IT
//: (`oi.tf`, `oi.ct`, `oi.lg`, `oi.ind`, `oi.ind3`, `oi.ind3h`, `oi.ind3r`, `oi.candleW`) are read into it, never
//: deleted (a page of the version before still reads them): one whose value changed since the store last read it —
//: the first visit after this version, a tab of the version before — is applied to it, removed meaning its default.
//: `oi.tf` keeps being written beside the store (`price_window.py` reads it). Storage unreadable (a private window),
//: the store lives in the page and every choice still applies until it is left
var OI_STORE = "oi.chart", OI_STORE_V = 1, OI_STORE_C = null,
    OI_OLD = {tf: "oi.tf", ct: "oi.ct", lg: "oi.lg", ind: "oi.ind", ind3: "oi.ind3", ind3h: "oi.ind3h", ind3r: "oi.ind3r",
              candleW: "oi.candleW"};
function oiLs() { try { var l = window.localStorage; l.getItem(OI_STORE); return l; } catch (e) { return null; } }
//: A KEY SERVED BEFORE, AS THE STORE HOLDS IT; undefined for its default (absent or unreadable). The chart types TPO and
//: Session volume profile became indicators (framing 106: the chart type menu is TradingView's): their indicator stays
//: on, the type is Candles
function oiStoreOld(k, raw) {
  if (raw === null || raw === undefined || raw === "") return undefined;
  if (k === "tf") return raw;
  if (k === "lg") return raw === "1" ? true : raw === "0" ? false : undefined;
  if (k === "ct") return raw === "tpo" || raw === "svp" ? "candles" : raw;
  var v = null;
  try { v = JSON.parse(raw); } catch (e) { return undefined; }
  if (k === "ind" || k === "candleW") return Array.isArray(v) ? v : undefined;
  return v && typeof v === "object" && !Array.isArray(v) ? v : undefined;
}
function oiStoreRead() {
  var ls = oiLs(), s = OI_STORE_C;
  if (!ls) return s || (OI_STORE_C = {v: OI_STORE_V, seen: {}});
  if (!s) { try { s = JSON.parse(ls.getItem(OI_STORE)); } catch (e) { s = null; }
    //: A STORE OF ANOTHER VERSION IS MIGRATED HERE, version by version; none yet past the first
    if (!s || typeof s !== "object" || s.v !== OI_STORE_V) s = {v: OI_STORE_V, seen: {}};
    if (!s.seen || typeof s.seen !== "object") s.seen = {}; }
  var changed = false;
  Object.keys(OI_OLD).forEach(function (k) { var raw = null;
    try { raw = ls.getItem(OI_OLD[k]); } catch (e) { return; }
    if (raw === (s.seen[k] === undefined ? null : s.seen[k])) return;
    s.seen[k] = raw; changed = true;
    var v = oiStoreOld(k, raw);
    if (v === undefined) delete s[k]; else s[k] = v; });
  if (changed) { try { ls.setItem(OI_STORE, JSON.stringify(s)); } catch (e) {} }
  return (OI_STORE_C = s);
}
function oiStoreGet(k, dflt) { var v = oiStoreRead()[k]; return v === undefined ? dflt : v; }
function oiStoreSet(k, v) {
  var s = oiStoreRead(), ls = oiLs();
  if (v === undefined || v === null) delete s[k]; else s[k] = v;
  if (k === "tf" && ls) { try { ls.setItem(OI_OLD.tf, v); s.seen.tf = v; } catch (e) {} }
  if (ls) { try { ls.setItem(OI_STORE, JSON.stringify(s)); } catch (e) {} }
}
//: ANOTHER TAB'S CHOICE READ AGAIN AT THE NEXT USE
try { window.addEventListener("storage", function () { if (oiLs()) OI_STORE_C = null; }); } catch (e) {}
window.oiStoreGet = oiStoreGet; window.oiStoreSet = oiStoreSet;
//: A·B·C ON THE CANDLE THAT CARRIES THE PIVOT (2026-10-08): on 1h or 15m, a letter sits on
//: the sub-candle of its 4h candle whose high (B) or low (A, C) is the pivot's price; on 4H, on
//: the pivot's own candle. No candle carrying it — a window not loaded, another network's
//: prices — and the letter is not drawn: never on a candle that does not carry its pivot.
//: ABOVE A HIGH, UNDER A LOW, BY THE PIVOT'S OWN PRICE (grouped validation, 2026-10-15: a short's A′ and C′ are
//: highs, its B′ a low — PAXG's sat on the wrong side of their candles): never by the letter's name.
function oiAbcMarkers(abc, bars, tfs) {
  var H4 = 14400, out = [];
  var on = function (v, x) { return Math.abs(v - x) <= 1e-9 * Math.abs(x); };
  abc.forEach(function (m) {
    var at = null;
    if (tfs < H4) {
      at = bars.filter(function (b) { return b.time >= m.time && b.time < m.time + H4 &&
        (on(b.high, m.price) || on(b.low, m.price)); })[0] || null;
    } else {
      var t = Math.floor(m.time / tfs) * tfs;
      at = bars.filter(function (b) { return b.time === t; })[0] || null;
    }
    var high = at && Math.abs(at.high - m.price) <= Math.abs(at.low - m.price);
    if (at) out.push({time: at.time, position: high ? "aboveBar" : "belowBar", color: "#d2a8ff", shape: "circle", text: m.name});
  });
  return out;
}
//: THE TRIGGER, DRAWN WITHOUT A WORD ON THE AXIS (Vincent, 2026-10-13, reviews 17-designer-review v3): a
//: divergence's two pivots (a dot with its RSI above or under the candle) joined by a line, on their own
//: timeframe; a swept level's segment from where it comes from to the rejection candle, up to its timeframe; the
//: signal candle's arrow, no text, on its own timeframe — never on a wider one.
function oiTriggerAt(bars, time, tfs) { var k = Math.floor(time / tfs) * tfs;
  return bars.filter(function (b) { return b.time === k; })[0] || null; }
function oiTriggerMarks(t, bars, tfs) {
  var out = [];
  if (!t) return out;
  if (t.pivots && t.pivots_tf_s === tfs) t.pivots.forEach(function (v) { var b = oiTriggerAt(bars, v.time, tfs);
    if (b) out.push({time: b.time, position: Math.abs(b.high - v.price) <= Math.abs(b.low - v.price) ? "aboveBar" : "belowBar",
                     color: "#d2a8ff", shape: "circle", text: v.text || ""}); });
  if (t.signal && t.signal.tf_s === tfs) { var b = oiTriggerAt(bars, t.signal.time, tfs);
    if (b) out.push({time: b.time, position: t.side === "short" ? "aboveBar" : "belowBar", color: "#F0C541",
                     shape: t.side === "short" ? "arrowDown" : "arrowUp", text: ""}); }
  return out;
}
function oiTriggerLines(c, L, t, bars, tfs) {
  if (!t || !bars.length || !L.LineSeries) return;
  var opts = {color: "#d2a8ff", lineWidth: 1, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false};
  if (t.pivots && t.pivots_tf_s === tfs) {
    //: joined at the extremes of the candles shown (a Testnet chart's candles are not Mainnet's): the line meets its dots
    var pts = t.pivots.map(function (v) { var b = oiTriggerAt(bars, v.time, tfs);
      return b ? {time: b.time, value: Math.abs(b.high - v.price) <= Math.abs(b.low - v.price) ? b.high : b.low} : null; })
                      .filter(function (x) { return x; });
    if (pts.length === 2) c.addSeries(L.LineSeries, opts).setData(pts);
  }
  if (t.level && tfs <= t.level.tf_s) {
    var from = Math.floor(Math.max(t.level.from || bars[0].time, bars[0].time) / tfs) * tfs,
        to = Math.floor((t.level.to + t.level.tf_s - 1) / tfs) * tfs;
    if (to > from) c.addSeries(L.LineSeries, opts).setData([{time: from, value: t.level.price}, {time: to, value: t.level.price}]);
  }
}
//: THE NAMES AND HANDLES OVER A CHART: ONE MODEL, ONE PASS, ONE OWNER (framing 88, lot 0; the redesign after the code
//: review of 893f0b3b: each fix had added one rule per pair of boxes, or one placement per source, and each one missing
//: became the next defect). The orders' names, handles and aimed price (`oiHeldNames`) and the levels' names (`oiNamed`)
//: are made and registered in `c.oiItems`, never placed there; `c.oiLayout` alone sets where each one is, every time
//: from the prices — the same answer however often and in whatever order it runs
function oiLayoutOn(el, c, s) {
  c.oiItems = c.oiItems || [];
  if (c.oiLayout) return;
  el.style.position = "relative";
  c.oiLayout = function () { oiLayout(el, c, s); };
  //: ONE FRAME FOR EVERY TRIGGER: a change of the price scale (`oiWatchScale`), a scroll of the time axis, the legend,
  //: the replay at 400 ms; the page's own (`also`, `regrip`, `oiHeldLine`…) call `c.oiPlaceNames` in their frame
  var queued = false;
  c.oiLayoutSoon = function () { if (queued) return; queued = true;
    requestAnimationFrame(function () { queued = false; c.oiLayout(); }); };
  c.oiPlaceNames = c.oiLayout;
  //: ONE SUBSCRIPTION PER CHART (the code review of 893f0b3b: one more at each plan drawn again, never removed)
  c.timeScale().subscribeVisibleLogicalRangeChange(c.oiLayoutSoon);
  oiWatchScale(el, c, s);
}
//: `kinds` registered again: `items` in place of those the chart had, laid out once the chart is drawn and at 400 ms
function oiRegister(el, c, s, kinds, items) {
  oiLayoutOn(el, c, s);
  c.oiItems = c.oiItems.filter(function (i) { return kinds.indexOf(i.kind) < 0; }).concat(items);
  requestAnimationFrame(c.oiLayoutSoon);
  setTimeout(c.oiLayoutSoon, 400);
}
//: A NAME'S BOX AND ITS TWO PARTS (the code review of d91c7d04, Fable's rule: a name never changes row because of its
//: width, it shrinks): one row whatever its length; its title cut short with « … » first, its price never — the arrow
//: the page draws from `data-edge` never shrinks either; THE BOX CUTS WHAT ITS ROW CANNOT HOLD, never drawn under the
//: price axis (the code review of f7b81693: three handles by the mark on a 320 px phone left less than a price).
//: Shown with `display`, hidden with `hidden`
var OI_NAME_CSS = "position:absolute;left:8px;z-index:3;pointer-events:none;font-size:11px;line-height:15px;" +
                  "background:rgba(11,14,19,.78);padding:0 5px;border-radius:4px;white-space:nowrap;box-sizing:border-box;" +
                  "overflow:hidden;";
function oiNameText(t, name, price) {
  var a = t.firstChild, b = a && a.nextSibling;
  if (!b || a.className !== "oit") { t.textContent = "";
    a = document.createElement("span"); a.className = "oit"; a.style.cssText = "min-width:0;overflow:hidden;text-overflow:ellipsis";
    b = document.createElement("span"); b.className = "oip"; b.style.cssText = "flex:none;white-space:pre";
    t.appendChild(a); t.appendChild(b); }
  var p = price ? " " + price : "";
  if (a.textContent !== name) a.textContent = name;
  if (b.textContent !== p) b.textContent = p;
}
function oiNameHide(t) { t.hidden = true; t.style.display = ""; }
//: WHERE EACH NAME AND EACH HANDLE IS — the code review of d91c7d04, Fable's rule: A NAME NEVER CHANGES ROW BECAUSE OF
//: ITS WIDTH, IT SHRINKS (`oiNameText`); no width is read, so no font, no hidden chart can move one:
//: 1. three bands, set before any name is placed: under the legend, one row for each name at the frame's top edge;
//:    over the time axis, one for each at its bottom edge, 3 px clear of the axis; the frame's names between them;
//: 2. a name at an edge on its band's row, in its lines' order (A LEVEL OUT OF THE FRAME, NAMED AT THE FRAME'S EDGE —
//:    Vincent, 2026-12-06: « fit initial sur bougies visibles sans écrasement par cible distante »), the aimed price's
//:    last;
//: 3. a name in the frame by its line, the orders' and the levels' together, 16 px apart (Builder cadrage 42: « Limit ·
//:    Fib 50% » over « Weekly · Previous low »): pushed down from the band's top, then up from its end — AN IN-FRAME
//:    LINE ALWAYS HAS ITS NAME on the asset's page (`c.oiEdges`; the code review of d91c7d04: a name hidden on a phone);
//: 4. its left side after the obstacles its row meets — the library's mark (the ergonomics review of 0735e332:
//:    « Liquidation » over it) and the handles (the code reviews of e7465b05 and 893f0b3b: a name under its own handle,
//:    or another line's), each of a fixed width; from 8 px, from 52 px over the time axis (mock-up 1796555864-7b22:
//:    « ↓ » names from 56 px); its width bounded by the pane's, under the price axis never (the code review of
//:    40cabe16).
//: Read from the page once: the chart's height, its pane's, the legend's last line, the mark — never for a chart the
//: page has drawn again (the code review of 40cabe16)
function oiLayout(el, c, s) {
  var items = (c.oiItems || []).filter(function (i) { return i.el.isConnected; });
  if (!items.length || (window.oiCharts || []).indexOf(c) < 0) return;
  var hgt = el.clientHeight, size = c.paneSize ? c.paneSize() : {}, pane = size.height || hgt, wide = size.width || el.clientWidth;
  //: NEVER OVER THE LEGEND (independent review of df7f6d4b: « Target » over the OHLC line on a phone): under it
  //: ON THE ASSET PAGE (framing 106, lot 3), beside its indicators' rows on a computer, under them on a phone (`beside`)
  var lg = el.querySelector(".ohlc"), lh = lg && el.clientWidth >= 600 && lg.querySelector(".olgh"), logo = oiLogoBox(el),
      floor = lg ? lg.offsetTop + (lh ? lh.offsetTop + lh.offsetHeight : lg.offsetHeight) + 2 : -83,
      rows = lh ? [].map.call(lg.querySelectorAll(".ilg,.olgc"), function (r) { var y = lg.offsetTop + r.offsetTop;
        return {top: y, bottom: y + r.offsetHeight, right: r.offsetWidth ? lg.offsetLeft + r.offsetLeft + r.offsetWidth + 6 : 0}; }) : [];
  function beside(top, base) { rows.forEach(function (r) { if (top < r.bottom && top + 15 > r.top) base = Math.max(base, r.right); }); return base; }
  var dd = c.oiLast ? s.data() : [], py = dd.length ? s.priceToCoordinate(dd[dd.length - 1].close) : null;
  //: A LINE THE SCALE GIVES NO COORDINATE, NAMED ON ITS SIDE OF THE FRAME (framing 88, B7, the adverse review's finding
  //: « every real line has its edge name »): over the price at the frame's top, or under the price at its bottom — ONLY
  //: WHILE THE SCALE GIVES THOSE PRICES (code review of 3e839bc3: a scale not ready sent the entry and the stop to an
  //: edge by the last close); a scale without value names no line (code review of df1dc054: a price inside the frame
  //: was sent to an edge by the middle's)
  var hiPx = pane ? s.coordinateToPrice(0) : null, loPx = pane ? s.coordinateToPrice(pane) : null;
  function side(y, px) { if (y !== null) return y < 0 ? "up" : y > pane ? "down" : null;
    return hiPx === null || loPx === null ? null : px > hiPx ? "up" : px < loPx ? "down" : null; }
  var over = window.oiHeldOverride || {}, called = window.oiHeldNameOf || {}, grips = [], inside = [], ups = [], downs = [];
  items.forEach(function (it) { var t = it.el;
    //: THE HANDLE ON THE LEFT, ON ITS LINE (Vincent, 2026-12-06: « poignées de drag ordre à gauche sans conflit axe
    //: droit »; mock-up 1796555864-7b22, C2) — never by the price axis, whose own gesture is the scale's; shown only while
    //: the page says it may be taken (`oiGrip`)
    if (it.kind === "grip") { var st = c.oiHeld && c.oiHeld[it.key], pq = window.oiProposal;
      //: ON THE ASSET PAGE, A STOP PROPOSED KEEPS ITS HANDLE, FILLED, ON THE PRICE PROPOSED (`position-stop-1280`)
      var on = c.oiTags && pq && !pq.pending && pq.key === it.key && c.oiProp;
      if (on) st = c.oiProp;
      var gy = st ? s.priceToCoordinate(st.options().price) : null;
      t.hidden = !(window.oiGrip && window.oiGrip(c, it.key)) || gy === null || gy < 8 || gy > pane - 8;
      if (c.oiTags) t.style.background = on ? oiTagColour(it.key) : OI_TG.bg;
      if (!t.hidden) grips.push({it: it, top: Math.round(gy - (c.oiTags ? 4 : 7))});
      return; }
    //: THE PRICE A WINDOW AIMS AT, OUT OF THE FRAME (`c.oiAim`, the asset page's `also`): named at the edge as a line
    if (it.kind === "aim") { var a = c.oiAim, ay = a ? s.priceToCoordinate(a.price) : null, aout = c.oiEdges && a ? side(ay, a.price) : null;
      if (aout) (aout === "up" ? ups : downs).push({it: it, name: a.title, price: oiPrice(a.price), color: a.color, at: 2e9});
      else oiNameHide(t);
      return; }
    //: A LEVEL'S NAME OUT OF THE FRAME IS HIDDEN, never laid over the timeframes' tabs (M3, revision 4); over its line
    if (it.kind === "named") { var ny = s.priceToCoordinate(it.price);
      if (ny === null || (c.oiEdges ? ny < 0 || ny > pane : ny < 17 || ny > hgt)) oiNameHide(t);
      else inside.push({it: it, want: Math.round(ny - 17), name: it.text});
      return; }
    //: A LIMIT CHOSEN AT THE TRADE NAMED AT ONCE (`oiHeldName`); a line moved, at its price (`oiHeldLine`)
    var o = over[it.key], px = o && o.price ? o.price : it.price, name = called[it.key] || it.title, y = s.priceToCoordinate(px);
    //: OUT OF THE FRAME ONLY (a line drawn in the pane, under the legend, is never also named at its edge)
    var out = c.oiEdges ? side(y, px) : null;
    if (out) { (out === "up" ? ups : downs).push({it: it, name: name, price: oiPrice(px), at: y === null ? 1e9 : y}); return; }
    //: hidden near the chart's top and under it only on a chart without edges (`c.oiEdges`): there a line is in the frame
    if (y === null || (!c.oiEdges && (y < 17 || y > hgt))) { oiNameHide(t); return; }
    //: IN THE FRAME, A LINE SAID BY ITS TAG ON THE ASSET PAGE (lot 6b): its word is the tag's, beside the axis
    if (c.oiTags && c.oiTagged && c.oiTagged[it.key]) { oiNameHide(t); return; }
    //: NEVER ON THE PRICE'S LINE (independent review of lot 2, finding 3: « Idea max buy » laid on the dashed live
    //: price as the price neared it, read as its name): a name the price's line would cross goes above its own line
    //: — while there is room under the top edge's names (`mid`, the code review of f7b81693: lifted into their band, it
    //: was pushed down again across its own line)
    //: ABOVE ITS LINE, AT THE RIGHT EDGE (framing 88, C14, the v8c mock-ups), under it when the price's line crosses there
    var top = Math.round(y - 17), cross = py !== null && py > top - 3 && py < top + 18;
    inside.push({it: it, want: cross ? Math.round(y + 2) : top, lift: null, name: name}); });
  //: EACH NAME'S TEXT AND STATE
  function dress(q, edge) { var t = q.it.el; t.hidden = false; t.style.display = "inline-flex";
    if (edge) t.dataset.edge = edge; else t.removeAttribute("data-edge");
    oiNameText(t, q.name, edge ? q.price : "");
    //: READ OVER THE CANDLES (the ergonomics review of 0735e332: « ↑ Target $0.19067 » over them on a phone): its chip
    //: nearly opaque at the frame's edges, where the candles run; its arrow drawn by the page's CSS from `data-edge`
    t.style.background = edge ? "rgba(11,14,19,.92)" : "rgba(11,14,19,.78)";
    if (q.color) t.style.color = q.color; }
  inside.forEach(function (q) { dress(q, null); });
  ups.forEach(function (q) { dress(q, "up"); }); downs.forEach(function (q) { dress(q, "down"); });
  //: 1. THE BANDS: [floor, mid) the top edge's, [mid, end) the frame's, [end, pane − 3) the bottom edge's
  var mid = floor + 16 * ups.length, end = pane - 3 - 16 * downs.length;
  //: the row it is lifted to, the band's first included (the code review of dfe358b1)
  inside.forEach(function (q) { if (q.lift !== undefined && q.lift !== null && q.lift >= mid) q.want = q.lift; });
  //: 4. THE OBSTACLES: the mark, then each handle shown on its line, after those its row meets; `next`, where a box
  //: beside it may start
  var placed = logo ? [{top: logo.top, bottom: logo.bottom, next: logo.right}] : [];
  function after(top, h, base) { var left = base;
    placed.forEach(function (b) { if (top < b.bottom && top + h > b.top) left = Math.max(left, b.next); });
    return left; }
  //: ON THE ASSET PAGE, EACH HANDLE AT THE BOX'S LEFT EDGE, ON ITS LINE (lot 6b, the mock-up's `handle`)
  //: — NEVER UNDER ITS LINE'S WORD (a phone's narrow box): left of it then
  if (c.oiTags) { var bx = Math.round(oiTagBoxX(c) + 7); grips.forEach(function (q) { var k = q.it.key, pq = window.oiProposal,
      w = el.querySelector(':scope > .oitag[data-k="' + (pq && !pq.pending && pq.key === k ? "Proposed" : k) + '"]:not([hidden])');
    q.it.el.style.top = q.top + "px"; q.it.el.style.left = (w ? Math.min(bx, w.offsetLeft - 15) : bx) + "px"; });
    grips = []; }
  grips.sort(function (a, b) { return a.top - b.top; }).forEach(function (q) { var left = after(q.top, 14, 8);
    placed.push({top: q.top, bottom: q.top + 14, next: left + 26 + 6});
    q.it.el.style.top = q.top + "px"; q.it.el.style.left = left + "px"; });
  function put(q, top, base) { var t = q.it.el, left = after(top, 15, beside(top, base));
    t.style.top = top + "px"; t.style.left = left + "px"; t.style.maxWidth = Math.max(0, wide - left - 4) + "px"; }
  //: 2. THE EDGES' NAMES, row k of their band, in their lines' order
  function byAt(a, b) { return a.at - b.at; }
  ups.sort(byAt).forEach(function (q, k) { put(q, floor + 16 * k, 8); });
  downs.sort(byAt).forEach(function (q, k) { put(q, end + 16 * k, 52); });
  //: 3. THE FRAME'S NAMES, down from their lines, then up from the band's end
  //: AN ORDER'S NAME AT THE RIGHT EDGE, BESIDE ITS PRICE ON THE AXIS (framing 88, C14: « Target, Entry, Stop loss » were
  //: laid on the chart's legend, drawn from the left edge): a column of its own, on its line — the legend, on the left,
  //: never pushes it down (the review of 9661b0df: « Target » sent under the open legend, far from its line); a level's
  //: name stays on the left, under the legend and the top edge's names
  function stack(qs, from) { qs.sort(function (a, b) { return a.want - b.want; });
    var tops = [], n = qs.length, i;
    for (i = 0; i < n; i++) tops[i] = Math.max(qs[i].want, i ? tops[i - 1] + 16 : from);
    for (i = n - 1; i >= 0; i--) tops[i] = Math.min(tops[i], end - 16 * (n - i));
    return tops; }
  var left = inside.filter(function (q) { return q.it.kind !== "held"; }),
      right = inside.filter(function (q) { return q.it.kind === "held"; });
  stack(left, mid).forEach(function (top, k) { put(left[k], top, 8); });
  stack(right, 2).forEach(function (top, k) { var t = right[k].it.el; t.style.top = top + "px";
    t.style.maxWidth = Math.max(0, wide - 12) + "px"; t.style.left = Math.max(8, wide - t.offsetWidth - 6) + "px"; });
}
//: THE LIBRARY'S MARK, bottom left, in its chart's own pixels, 3 px kept clear around it (the delta ergonomics review of
//: df1dc054: « Entry » edge to edge on top of it); `right`, where a box beside it starts — none on a chart without it
function oiLogoBox(el) {
  var g = el.querySelector("#tv-attr-logo"), r = g ? g.getBoundingClientRect() : null;
  if (!r || !r.width) return null;
  var e = el.getBoundingClientRect();
  return {top: r.top - e.top - 3, bottom: r.bottom - e.top + 3, right: Math.round(r.right - e.left + 7)};
}
//: NAMED IN THE CHART, NEVER IN THE PRICE COLUMN (timeframe mandate §2, checkpoint A): a configuration's B and C on the
//: charts of a shorter unit, the trigger's level on its own — a dashed line, its name at its price on the left
function oiNamed(el, c, s, t, tfs) {
  [].slice.call(el.querySelectorAll(".oinamed")).forEach(function (n) { n.remove(); });
  if (c.oiItems) c.oiItems = c.oiItems.filter(function (i) { return i.kind !== "named"; });
  //: THE LINES DRAWN BEFORE TAKEN AWAY (the code review of 40cabe16: each call added its lines again, never removed)
  (c.oiNamedLines || []).forEach(function (l) { try { s.removePriceLine(l); } catch (e) {} });
  c.oiNamedLines = [];
  //: THE THRESHOLD AWAITED ON EVERY UNIT (the four journeys' review, 2026-10-29): a wait's fixed level (`awaited`) is a
  //: price — shown on the chart the page opens on too, named « Trigger · … », never mistaken for the order placed; a
  //: recommendation's trigger, crossed already, keeps its own unit and its name as validated
  var xs = ((t && t.named) || []).filter(function (x) { return x.kind === "trigger" ? (x.awaited || x.tf_s === tfs) : x.tf_s > tfs; });
  //: ONE NAME PER LEVEL (M3, revision 4): a trigger on B is the configuration's B — its trigger's name alone
  xs = xs.filter(function (x) { return x.kind === "trigger" || !xs.some(function (y) { return y.kind === "trigger" && y.price === x.price; }); });
  if (!xs.length) return;
  //: EACH NAME MADE AND REGISTERED, PLACED BY THE CHART'S LAYOUT ALONE (`oiLayout`) — on a drag of the price axis too
  //: (the code review of e7465b05: the orders' names followed it, the levels' stayed)
  oiRegister(el, c, s, ["named"], xs.map(function (x) {
    c.oiNamedLines.push(s.createPriceLine({price: x.price, color: "#8b98a7", lineWidth: 1, lineStyle: 2, lineVisible: true,
                                           axisLabelVisible: false, title: ""}));
    var n = document.createElement("span"), text = x.awaited ? "Trigger · " + x.title : x.title; n.className = "oinamed";
    n.textContent = text; n.hidden = true;
    n.style.cssText = OI_NAME_CSS + "color:#C9C9C4";
    el.appendChild(n); return {kind: "named", price: x.price, text: text, el: n}; }));
}
//: A HELD LINE'S STYLE BY ITS ROLE — [lineStyle, lineWidth]: 0 solid, 2 dashed, 4 sparse dots (the four journeys' review)
//: A LIMIT ON THE BOOK DRAWN AS THE STOP AND THE TARGET, dashed, their width (Vincent's test, 2026-11-08)
var OI_ROLE_STYLE = {plan: [2, 1], bound: [4, 1], limit: [2, 1], placed: [2, 1]};
//: A PRICE PROPOSED BY A DRAG, ITS HANDLE AND ITS LINE IN ITS ROLE'S COLOUR (framing 84; a resting order's lines,
//: Vincent, 2026-12-01): the stop red, the entry blue, the Target green — fainter once pending
var OI_PROPOSED_COLOUR = {Stop: "#F0616D", Entry: "#58a6ff", Target: "#3DD68C"};
var OI_PROPOSED_FAINT = {Stop: "rgba(240,97,109,.5)", Entry: "rgba(88,166,255,.5)", Target: "rgba(61,214,140,.5)"};
//: THE REAL FILLS, a mark at the candle of their moment and at their price (the four journeys' review, 2026-10-29)
function oiFillMarks(fills, bars, tfs) {
  //: ONLY ON ITS OWN CANDLE (Vincent's review, 2026-10-29: a fill at 04:02 was marked on the 00:00 candle — antedated):
  //: a fill whose candle the series does not hold gets no mark at all; its price stays said by its line, « Filled »
  return (fills || []).map(function (x) { var b = oiTriggerAt(bars, x.time, tfs);
    //: a dot alone at its price — its name « Filled » sits beside its line, never over the candle
    return b ? {time: b.time, position: "atPriceMiddle", price: x.price, color: "#58a6ff", shape: "circle", text: ""} : null; })
    .filter(function (x) { return x; });
}
//: AN IDEA'S LEVELS ONLY WHILE ITS CARD IS OPEN (Vincent, 2026-11-21): the lines marked `idea` left out when the page
//: says its card folded (`window.oiIdeaShown`, the asset page's); a page without it draws them all
function oiShownHeld(xs) {
  var shown = typeof window.oiIdeaShown !== "function" || window.oiIdeaShown();
  return (xs || []).filter(function (l) { return shown || !l.idea; });
}
//: A HELD LINE NAMED IN THE CHART, as a configuration's level (`oiNamed`): « Max buy », « Limit » — never in the
//: price column; it follows its line when the line moves (`oiHeldLine`)
function oiHeldNames(el, c, s, xs) {
  [].slice.call(el.querySelectorAll(".oiheld,.oigrip,.oiaim")).forEach(function (n) { n.remove(); });
  //: THE STOP'S HANDLE WHERE IT IS DRAGGED (framing 84, §4.7; independent product review of aeddd388: on a phone nothing
  //: said the line could be taken): on the stop in force's line, left of the price column, as Hyperliquid's own; shown
  //: only while the page says it may be taken (`oiGrip`, the asset page's: « Move stop » permitted, nothing under way)
  //: — A RESTING ORDER'S ENTRY, STOP AND TARGET TOO (Vincent, 2026-12-01: « oui mais en voie rapide »), each in its
  //: role's colour; the stop's first
  var grips = ["Stop", "Entry", "Target"].map(function (k) {
    var col = OI_PROPOSED_COLOUR[k], grip = document.createElement("span"); grip.className = "oigrip"; grip.hidden = true;
    grip.dataset.k = k; grip.setAttribute("aria-hidden", "true");
    //: ON THE ASSET PAGE, THE MOCK-UP'S SQUARE IN ITS LINE'S COLOUR, filled while it is a price proposed (lot 6b)
    if (c.oiTags) { grip.style.cssText = "position:absolute;z-index:3;pointer-events:none;width:9px;height:9px;box-sizing:border-box;" +
      "border:1px solid " + oiTagColour(k) + ";background:" + OI_TG.bg;
      el.appendChild(grip); return grip; }
    grip.style.cssText = "position:absolute;z-index:3;pointer-events:none;width:26px;height:14px;box-sizing:border-box;" +
      "border:1px solid " + col + ";border-radius:7px;background:#0b0e13;" +
      "background-image:linear-gradient(" + col + "," + col + "),linear-gradient(" + col + "," + col + ");background-size:12px 1px;" +
      "background-repeat:no-repeat;background-position:center 4px,center 7px";
    el.appendChild(grip); return grip; });
  el.style.position = "relative";
  var tags = xs.map(function (x) {
    var n = document.createElement("span"); n.className = "oiheld"; n.textContent = x.title; n.hidden = true;
    //: A POSED LINE'S NAME IN ITS ROLE'S COLOUR (R3, reviews/47): Stop loss red, Target green, Entry blue — the position's
    //: Liquidation amber, as its line (Vincent, 2026-11-25)
    //: A PRICE PROPOSED BY A DRAG IN ITS ROLE'S (the order resting dragged: « New entry », « New stop », « New target »)
    //: AND AN IDEA'S, BY ITS LINE'S COLOUR (review 85's next lot: « Idea stop », « Idea target » and « 20-candle high »
    //: read the entry's blue; pushed apart by levels close together, a name kept no tie to its line): red, green, amber,
    //: grey as their lines, the entries' blue
    var key = x.key === "Proposed" ? x.role : x.key, line = String(x.color || "").toUpperCase();
    var col = key === "Stop" || line === "#F0616D" ? "#ff7b72"
            : key === "Target" || line === "#3DD68C" ? "#56d4b0" : key === "Liquidation" || line === "#E9B44C" ? "#E9B44C"
            : line === "#9299A3" ? "#C9C9C4" : "#9ecbff";
    n.style.cssText = OI_NAME_CSS + "color:" + col;
    el.appendChild(n); return n; });
  //: TWO NAMES AT ONE PRICE NEVER LAID OVER EACH OTHER (the four journeys' review, 2026-10-29): « Filled » and the
  //: « Limit » of its rest, one under the other
  //: NEVER OVER THE LEGEND (independent review of df7f6d4b: « Target » over the OHLC line on a phone): under it
  //: A LEVEL OUT OF THE FRAME, NAMED AT THE FRAME'S EDGE (Vincent, 2026-12-06: « fit initial sur bougies visibles sans
  //: écrasement par cible distante »; the audit of 071404ba: « représenter les niveaux hors champ par un repère de bord
  //: explicite »), on the asset's page (`c.oiEdges`): « ↑ Target $0.19067 » under the legend, « ↓ … » over the time
  //: axis, in its line's colour — a name, never a control (brief of 2026-12-06: no new function; the trader's own zoom
  //: and drag of the price axis reach it); the price a window aims at (`c.oiAim`) named at the edge the same
  var aim = document.createElement("span"); aim.className = "oiaim"; aim.hidden = true;
  aim.style.cssText = OI_NAME_CSS;
  el.appendChild(aim);
  //: EACH ONE MADE AND REGISTERED, PLACED BY THE CHART'S LAYOUT ALONE (`oiLayout`): the handles, the names, the aimed price
  oiRegister(el, c, s, ["grip", "held", "aim"], grips.map(function (g) { return {kind: "grip", key: g.dataset.k, el: g}; })
    .concat(xs.map(function (x, k) { return {kind: "held", key: x.key, price: x.price, title: x.title, el: tags[k]}; }))
    .concat([{kind: "aim", el: aim}]));
  //: WHERE A LINE'S HANDLE IS (its centre, in the chart's own pixels) — none while it is not shown: what a finger takes
  c.oiGripAt = function (k) { var g = grips.filter(function (x) { return x.dataset.k === k; })[0];
    return g && !g.hidden ? {x: g.offsetLeft + g.offsetWidth / 2, y: g.offsetTop + g.offsetHeight / 2} : null; };
}
//: LAID OUT AGAIN ON EVERY CHANGE OF THE PRICE SCALE (framing 88, B7: a drag of the price axis took a line out of the
//: frame, its name at the edge left behind): the library redraws its series' primitives at each change — once a frame,
//: the layout runs when the prices at the pane's top and bottom moved; never for a chart the page has drawn again
function oiWatchScale(el, c, s) {
  if (c.oiScaleWatch) return;
  var seen = "", queued = false;
  c.oiScaleWatch = {updateAllViews: function () { if (queued) return; queued = true;
    requestAnimationFrame(function () { queued = false;
      if ((window.oiCharts || []).indexOf(c) < 0 || (el.oiChart && el.oiChart !== c)) return;
      var h = c.paneSize().height, key = s.coordinateToPrice(0) + "|" + s.coordinateToPrice(h) + "|" + h;
      if (key !== seen) { seen = key; if (c.oiLayout) c.oiLayout(); } }); }};
  s.attachPrimitive(c.oiScaleWatch);
}
//: THE ASSET PAGE'S LEGEND AND VOLUME (manual trade process, UX-M1 a6; pump.fun's chart), on that page alone (`legend`):
//: the open, high, low and close of the candle under the cursor, else the last, its change from the close before; its
//: volume in the market's own units (Hyperliquid's `v`), bars under the candles
//: A PRICE AS EVERY SURFACE WRITES IT (`ui.price_text`): $, the thousands' separator, `dec` decimals — else
//: Hyperliquid's five significant figures, six decimals at most
function oiPrice(x, dec) {
  x = +x;
  if (dec === undefined || dec === null) { var a = Math.abs(x); dec = a ? Math.max(0, Math.min(6, 4 - Math.floor(Math.log10(a)))) : 2; }
  return (x < 0 ? "−" : "") + "$" + Math.abs(x).toLocaleString("en-US", {minimumFractionDigits: dec, maximumFractionDigits: dec});
}
window.oiPrice = oiPrice;
function oiLegend(el, c, s, p) {
  var L = LightweightCharts, bars = p.bars || [], unit = p.coin.split(":").pop(), dec = p.dec === undefined ? 4 : p.dec;
  var vols = bars.filter(function (k) { return k.volume !== undefined; });
  if (vols.length && L.HistogramSeries) {
    var v = c.oiVol = c.addSeries(L.HistogramSeries, {priceScaleId: "vol", priceFormat: {type: "volume"}, lastValueVisible: false,
      priceLineVisible: false});
    c.priceScale("vol").applyOptions({scaleMargins: {top: p.indicators ? .82 : .87, bottom: 0}, visible: false});
    v.setData(vols.map(function (k) { return {time: k.time, value: k.volume,
      color: k.close >= k.open ? "rgba(61,214,140,.45)" : "rgba(240,97,109,.45)"}; }));
    if (p.indicators && window.oiVolSty) window.oiVolSty(c, p);
  }
  var box = el.querySelector(".ohlc");
  if (!box) { box = document.createElement("div"); box.className = "ohlc"; el.appendChild(box); }
  //: FOLDED, AS TRADINGVIEW'S (framing 88, lot 2; Vincent, 2026-12-07 14:51): the symbol's line and the count of the
  //: indicators drawn, a chevron; open, the candle's OHLC and volume and each indicator's value — the choice kept in this
  //: browser (`oi.lg`). The EMAs' values live in it (`#oiindl`, `oiIndData`), never in the bar
  //: SINCE FRAMING 106, LOT 3 (the shots `legend-hover-1280`, `default-400`): the symbol, its unit and the candle's OHLC on
  //: one line, then a row per indicator, a chevron under them folding the rows to their count
  var fold = !!p.indicators, head = null, body = box, inds = null, foot = null;
  if (fold) {
    box.textContent = "";
    box.classList.add("olg");
    head = document.createElement("div"); head.className = "olgh"; box.appendChild(head);
    head.innerHTML = '<span class="olgn"></span><i class="olgd" hidden></i><span class="olgb"></span>';
    head.firstChild.textContent = unit + "-USD · " + oiTfLabel(p.tf || "4H") + " · Hyperliquid" + (p.net === "test" ? " Testnet" : "");
    body = head.lastChild;
    var rows = document.createElement("div"); rows.className = "olgr"; box.appendChild(rows);
    inds = document.getElementById("oiindl");
    if (!inds) { inds = document.createElement("div"); inds.id = "oiindl"; inds.className = "indl"; }
    rows.appendChild(inds);
    //: AND THE LINE OF EACH INDICATOR OF FRAMING 88, LOT 3 (`chart_indicators`): its inputs, show / hide, settings, remove
    var i3 = document.getElementById("oiind3l");
    if (!i3) { i3 = document.createElement("div"); i3.id = "oiind3l"; i3.className = "ind3l"; }
    rows.appendChild(i3);
    foot = document.createElement("button"); foot.type = "button"; foot.className = "olgc"; foot.setAttribute("aria-label", "Legend");
    foot.setAttribute("data-noshot", ""); foot.innerHTML = '<b></b><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 14l5-5 5 5"></path></svg>';
    box.appendChild(foot);
    if (window.oiI3Legend) window.oiI3Legend(c);
  }
  //: OPEN ON A FIRST VISIT (framing 106, lot 3, the mock-ups validated on 2026-12-21), then as he left it
  function lgOpen() { return oiStoreGet("lg", true) !== false; }
  function f(x) { return oiPrice(x); }
  function vol(x) { var a = Math.abs(x), u = [[1e9, "B"], [1e6, "M"], [1e3, "K"]];
    for (var i = 0; i < u.length; i++) if (a >= u[i][0]) {
      if (Math.abs(+(x / u[i][0]).toFixed(2)) >= 1000 && i > 0) i--;
      return (x / u[i][0]).toFixed(2) + u[i][1]; }
    return (+x).toFixed(a >= 10 ? 0 : 2); }
  var index = {}, hover = null;
  bars.forEach(function (k, i) { index[k.time] = i; });
  function show() {
    var d = s.data(), i = hover === null ? d.length - 1 : hover, b = d[i], a = d[i - 1], k = bars[i] || {};
    if (!b) { box.hidden = true; return; }
    box.hidden = false;
    var ch = a ? (b.close / a.close - 1) * 100 : null, cls = ch === null || ch >= 0 ? "pos" : "neg";
    //: ON A PHONE, THE CLOSE AND ITS CHANGE (2026-11-15: three lines of legend ran over the price lines) — `.ohl`
    if (fold) {
      var open = lgOpen(), n = window.oiLgCount ? window.oiLgCount() : 0;
      foot.setAttribute("aria-expanded", open); foot.hidden = open && n < 3 || !n;
      foot.firstChild.textContent = open ? "" : n + " indicator" + (n > 1 ? "s" : "");
      box.classList.toggle("open", open);
      head.children[1].hidden = !(c.oiLiveAt && Date.now() - c.oiLiveAt < 30000);
      if (window.oiLgVals) window.oiLgVals(c, i, b);
    }
    //: ON HEIKIN ASHI, ITS OPEN, HIGH, LOW AND CLOSE ONLY, MARKED « HA » (framing 106, the r2 reviews): the real price
    //: is on the axis, no real change beside an averaged close
    var hb = c.oiHa && c.oiHa[i];
    if (hb) { b = hb; ch = null; cls = hb.close >= hb.open ? "pos" : "neg"; }
    if (fold) body.innerHTML = '<span class="olc ' + cls + '">' + (hb ? '<span class="oha">HA</span> ' : "") + '<span class="ohl"><i>O</i> ' + f(b.open)
      + ' <i>H</i> ' + f(b.high) + ' <i>L</i> ' + f(b.low) + ' <i>C</i> </span>' + f(b.close) + "</span>"
      + (ch === null ? "" : ' <span class="olx ' + cls + '">' + (ch >= 0 ? "+" : "\u2212") + f(Math.abs(b.close - a.close)) + " (" + (ch >= 0 ? "+" : "\u2212")
        + Math.abs(ch).toFixed(2) + "%)</span>");
    else body.innerHTML = '<div class="' + cls + '">' + (hb ? '<span class="oha">HA</span> ' : "") + '<span class="ohl">O ' + f(b.open) + " H " + f(b.high) + " L " + f(b.low) + " </span>C " + f(b.close)
      + (ch === null ? "" : " " + (ch >= 0 ? "+" : "\u2212") + Math.abs(ch).toFixed(2) + "%") + "</div>"
      + (k.volume === undefined ? "" : '<div class="vl">Volume ' + vol(k.volume) + " " + unit + "</div>");
    under();
    //: THE NAMES UNDER IT LAID OUT AGAIN (`oiLayout`)
    if (c.oiLayoutSoon) c.oiLayoutSoon(); }
  //: NO PRICE LINE THROUGH THE LEGEND (Vincent, 2026-11-15: « la capture après montre encore Target traverser son
  //: texte »): the frame's top margin starts under the legend's last line, at every width — never less than the .18
  //: every chart keeps, NEVER MORE THAN THE TOP KEPT FOR THE LEGEND (`oiReserve`; framing 88, B6, the phone's legend margin): the share the frame
  //: is measured on is never more than the candles get, whatever the legend says — a legend over three lines runs over
  //: the lines rather than squeeze the candles
  function under() { var h = c.paneSize ? c.paneSize().height : el.clientHeight; if (!h) return;
    var m = s.priceScale().options().scaleMargins, top = Math.max(.18, Math.min(oiReserve(c), (box.offsetTop + box.offsetHeight + 4) / h));
    if (Math.abs(top - m.top) > .004) s.priceScale().applyOptions({scaleMargins: {top: top, bottom: m.bottom}}); }
  //: AND THE NAMES LAID OUT AGAIN (the code review of d91c7d04): a chart laid out while hidden is laid out when shown
  //: NEVER FOR A CHART REMOVED (framing 88, lot 5's full proof, run 48082334483: a change of unit draws a new chart on the
  //: same element, whose panes then set its height; the removed chart's observer measured itself, « Value is undefined »)
  if (window.ResizeObserver) { var ro = new ResizeObserver(function () { requestAnimationFrame(function () {
    if ((window.oiCharts || []).indexOf(c) < 0) { ro.disconnect(); return; }
    under(); if (c.oiLayout) c.oiLayout(); }); }); ro.observe(el); }
  c.subscribeCrosshairMove(function (q) {
    hover = q && q.time !== undefined && index[q.time] !== undefined ? index[q.time] : null; show(); });
  c.oiLegend = show;
  //: THE LEGEND MEASURED AGAIN WHEN THE PAGE'S FONTS ARRIVE (the code review of f7b81693: on every first visit the top
  //: kept for the legend, `oiReserve`, and the names under it stayed as the fallback font drew them; Inter loads with
  //: `display=swap`): that top read again, the legend and the names laid again — no name's width is read. ON EVERY
  //: CHART WITH A LEGEND, names or none (the code review of dfe358b1: an asset page without a position or an idea never
  //: had it). Let go when the page draws the chart again (`c.oiFontsOff`), or at the next font for a chart it no
  //: longer holds
  function fonts() {
    if ((window.oiCharts || []).indexOf(c) < 0) { c.oiFontsOff(); return; }
    c.oiReserveAt = null;
    show();
    if (c.oiLayoutSoon) c.oiLayoutSoon(); }
  c.oiFontsOff = function () { if (document.fonts && document.fonts.removeEventListener) document.fonts.removeEventListener("loadingdone", fonts); };
  if (document.fonts && document.fonts.addEventListener) {
    document.fonts.addEventListener("loadingdone", fonts);
    if (document.fonts.ready) document.fonts.ready.then(fonts); }
  show();
}
function oiDrawChart(el, p, o) {
  o = o || {};
  var L = LightweightCharts, H4 = 14400, small = !!o.small, web = !!o.web;
  //: THE ASSET PAGE'S TIME AXIS, IN UTC OR IN HIS OWN TIME (framing 106, lot 4, `chart_tools.oiTzMake`)
  var c = (web && p.indicators && typeof oiTzMake === "function" ? oiTzMake : L.createChart)(el, {autoSize: true,
    //: ONE FORMAT FOR EVERY PRICE (manual trade mandate §0septies.1, 2026-11-03): $, the thousands' separator,
    //: the market's precision — the axis and the price labels as the page writes them
    //: EACH PRICE AT ITS OWN PRECISION (review of 4156e29e: 0.099999 read « $0.10000 » on a chart fixed at five
    //: decimals) — Hyperliquid's five significant figures, as the panel and the menu write it
    //: NO TICK WRITTEN UNDER A LINE'S PRICE (review 85, Vincent's capture of 2026-12-01: « $0.097990 » over « $0.10000 »):
    //: a tick of the axis within a label's height of a line's price label is left blank, as TradingView's axis does
    //: THE RSI PANE'S VALUES, CARRIED AT `OI_RSI_AT` ABOVE THEIR OWN (framing 88, C8: the chart's one formatter writes
    //: every scale), written as TradingView writes them, « 70.00 »; no price comes near it. AND THE PANES OF LOT 5, each in
    //: its band and its unit (`chart_indicators.oiBand`): « $20.15M », « 0.028%/h »
    localization: web ? {priceFormatter: function (x) { var b = typeof oiBand === "function" ? oiBand(x) : null;
                           return b !== null ? b : oiPrice(x); },
                         tickmarksPriceFormatter: function (xs) { return oiTicks(c, xs); }} : {},
    layout: {background: {color: o.bg || "#0b0e13"}, textColor: "#8b98a7", fontSize: o.font || 11, attributionLogo: !small,
             panes: {separatorColor: "#2A2E39", separatorHoverColor: "#2A2E39"}},
    grid: {vertLines: {visible: false}, horzLines: {color: small ? "transparent" : "#161c25"}},
    //: the bottom margin leaves room for a letter under the lowest candle (A, C) — never clipped
    rightPriceScale: {visible: !small, borderVisible: false, scaleMargins: {top: .18, bottom: small ? .08 : .14}},
    timeScale: {visible: !small, borderVisible: false, rightOffset: small ? 4 : 10},
    handleScroll: !small, handleScale: !small,
    //: THE CURSOR'S CROSS NEVER TAKEN FOR A LINE OF THE CHART (review 85: its dashes at $0.092483 read as a line without
    //: a name beside the live price's): short dashes, dim, its labels on the blocks' grey — the price line's are long
    //: and white
    crosshair: web ? {mode: 0, vertLine: {color: "#55555A", style: 2, labelBackgroundColor: "#26262B"},
                                horzLine: {color: "#55555A", style: 2, labelBackgroundColor: "#26262B"}}
                   : {mode: small ? 2 : 0}});
  var s = c.addSeries(L.CandlestickSeries, {upColor: "#3DD68C", downColor: "#F0616D", borderVisible: false,
    wickUpColor: "#3DD68C", wickDownColor: "#F0616D", priceLineVisible: web && !p.to, lastValueVisible: web && !p.to,
    priceLineColor: "%(price_line_colour)s", priceLineStyle: %(price_line_style)d,
    //: THE STOP AND THE TARGET ALWAYS IN THE FRAME, on either side (grouped validation, 2026-10-15: a short's Target,
    //: under its candles, fell out of HOOD's picture — the frame assumed a long's Target above, its stop under)
    autoscaleInfoProvider: function (orig) { var r = orig(), pp = c.oiP || p; if (!r) return r;
      function framed(lo, hi) { return {priceRange: {minValue: lo, maxValue: hi}}; }
      //: ON THE ASSET'S PAGE, THE CANDLES IN VIEW FIRST (Vincent, 2026-12-06: « fit initial sur bougies visibles sans
      //: écrasement par cible distante »; the audit of 071404ba: a Target at .19067 left 16 px to candles between .0884
      //: and .0951, 73 px with it at .10411): a level joins the frame only while the candles keep %(fit_pct)d % of it
      //: (`oiFitLevels`), the nearest first; a farther one is named at the frame's edge. The cards' pictures, which
      //: nobody scrolls, keep every level (grouped validation, 2026-10-15)
      function fitted(xs, entry) { var lo = r.priceRange.minValue, hi = r.priceRange.maxValue;
        (c.oiEdges ? oiFitPlan(lo, hi, xs, entry, oiShare(c)) : xs).forEach(function (x) { hi = Math.max(hi, x); lo = Math.min(lo, x); });
        return framed(lo, hi); }
      //: EVERY LINE OF A PREPARATION IN THE FRAME, its prices not all set yet (2026-11-03: a Target off the chart)
      if (pp.stop === null) { if (!web || !pp.held || !pp.held.length) return framed(r.priceRange.minValue, r.priceRange.maxValue);
        return fitted(oiShownHeld(pp.held).filter(function (l) { return l.frame !== false; }).map(function (l) { return l.price; })); }
      var tg = pp.target_rule ? pp.stop : pp.target, xs = [tg, pp.stop];
      (web && p.keys || []).forEach(function (k) { xs.push(k.price); });
      //: A WAIT'S TRIGGER LEVEL IN THE FRAME on its unit's chart (M3, revision 4): the level the next close must pass
      ((web && p.trigger && p.trigger.named) || []).forEach(function (k) {
        if (k.kind === "trigger" && (k.awaited || k.tf_s === (p.tf_s || H4))) xs.push(k.price); });
      return fitted(xs, oiFrameEntry(c, pp)); }});
  c.oiEdges = !!(web && p.legend); c.oiEl = el;
  //: THE ASSET PAGE'S ORDER TAGS (framing 106, lot 6b; `chart_tags`): its lines' prices and words laid by the page
  c.oiTags = !!(web && p.tags && typeof oiTagsOn === "function");
  //: THE PRICE SCALE NEVER NARROWS (Vincent, 2026-12-09, his third recording, 6 s without a gesture: « cet écran qui saute
  //: là, de gauche à droite, de gauche à droite »): the library sizes the scale on its marks, by steps of 2 px, and every
  //: pane under the chart shares it; a CVD counted from the first candle in view changed its marks as the frame moved one
  //: candle, the scale 2 px with them, the frame one candle again — the chart swung each time the CVD was read. As
  //: TradingView's, the scale widens when a label needs it and keeps that width while the chart lives (`oiAxisW`, carried
  //: to the next unit's chart by `draw`)
  if (web) { c.oiAxisHold = function () { try { var w = Math.ceil(c.priceScale("right").width());
      if (w > (c.oiAxisW || 0)) { c.oiAxisW = w; c.priceScale("right").applyOptions({minimumWidth: w}); } } catch (e) {} };
    c.timeScale().subscribeVisibleLogicalRangeChange(function () { requestAnimationFrame(c.oiAxisHold); }); }
  s.setData(p.bars);
  //: THE MARKET'S OWN PRECISION ON THE PAGE AND ON THE CARD'S PICTURE ALIKE (grouped validation, 2026-10-15: two
  //: fixed decimals read every kPEPE price « 0.00 » on its card)
  if (p.dec !== undefined) s.applyOptions({priceFormat: {type: "price", precision: p.dec, minMove: Math.pow(10, -p.dec)}});
  if (web && p.legend) oiLegend(el, c, s, p);
  c.oiLines = []; c.oiLast = web && !p.to; c.oiSeries = s; c.oiNet = p.net || "main";
  function Box(p0, p1, color) { this.p0 = p0; this.p1 = p1; this.color = color; }
  Box.prototype.attached = function (a) { this.a = a; };
  Box.prototype.paneViews = function () { var me = this; return [{zOrder: function () { return "bottom"; },
    renderer: function () { return {draw: function (t) {
      //: ON THE ASSET PAGE (lot 6b): from the last bar, or 140 px from the plot's edge, the further right; a stop proposed
      //: by a drag, the risk zone to it (`position-stop-1280`)
      var q = window.oiProposal, p0 = me.p0, p1 = me.p1;
      if (c.oiTags && q && !q.pending && q.key === "Stop" && me.stop) p0 = q.price;
      var x0 = c.oiTags ? oiTagBoxX(c) : me.a.chart.timeScale().timeToCoordinate(Math.floor(p.from / (p.tf_s || H4)) * (p.tf_s || H4)),
          y0 = me.a.series.priceToCoordinate(p0),
          y1 = me.a.series.priceToCoordinate(p1);
      if (x0 === null || y0 === null || y1 === null) return;
      t.useBitmapCoordinateSpace(function (sc) { var g = sc.context;
        var ts = me.a.chart.timeScale(), x1 = p.to ? ts.timeToCoordinate(p.to) : null;
        var w = x1 === null ? sc.bitmapSize.width - x0 * sc.horizontalPixelRatio
                            : (x1 + ts.options().barSpacing / 2 - x0) * sc.horizontalPixelRatio;
        //: DIMMED WHILE THE LONG / SHORT POSITION TOOL IS SELECTED (framing 88, lot 4, A2)
        g.globalAlpha = c.oiDim ? .35 : 1;
        g.fillStyle = me.color; g.fillRect(x0 * sc.horizontalPixelRatio, Math.min(y0, y1) * sc.verticalPixelRatio,
          w, Math.abs(y1 - y0) * sc.verticalPixelRatio); g.globalAlpha = 1; }); }}; }}]; };
  //: THE PLAN'S BOXES AND LINES, REPLAYABLE ON THE SAME CHART (Vincent's test, 2026-11-03: « le chart se recharge alors
  //: que c'est le même chart »): `c.oiReplan(p)` takes the old ones away and draws the new — the candles, the zoom and
  //: the scroll stay
  function boxes(p) {
    (c.oiBoxes || []).forEach(function (b) { if (b) { try { s.detachPrimitive(b); } catch (e) {} } });
    c.oiBoxes = null;
    if (p.entry === null || p.entry === undefined) return;
    //: A BOX BETWEEN TWO PRICES KNOWN ONLY (Testnet, 2026-11-10: a position's chart had its entry and no stop or Target —
    //: each box ran from the entry to the axis' zero, the pane shaded under the candles)
    var known = function (x) { return typeof x === "number" && isFinite(x) && x > 0; };
    //: A PREPARED ENTRY'S PRICE APPLIED ON ITS PAGE (M3, lot P4): `oiPlanEntry`, kept across a timeframe switch
    var e0 = window.oiPlanEntryAt != null ? window.oiPlanEntryAt : p.entry;
    //: THE ASSET PAGE'S ZONES AS THE MOCK-UP'S (lot 6b), quieter once the position is held (`quiet`)
    var tg = c.oiTags, qt = !!p.quiet;
    c.oiBoxes = [null, known(p.stop) && known(e0) ? new Box(p.stop, e0, tg ? (qt ? "rgba(240,97,109,.12)" : "rgba(240,97,109,.24)")
                                                                          : "rgba(240,97,109,.2)") : null];
    if (c.oiBoxes[1]) c.oiBoxes[1].stop = true;
    //: A TARGET KNOWN AT THE FILL ONLY (B, « 2R from the fill »; user review of 747ab456): no reward box before it
    if (!p.target_rule && known(p.target) && known(e0)) c.oiBoxes[0] = new Box(e0, p.target, tg ? (qt ? "rgba(61,214,140,.12)" : "rgba(61,214,140,.22)")
                                                                                                    : "rgba(61,214,140,.16)");
    c.oiBoxes.forEach(function (b) { if (b) s.attachPrimitive(b); });
  }
  c.oiP = p;
  boxes(p);
  //: NO LINE DOUBLES THE POSITION (Vincent, 2026-10-04): the entry, the stop,
  //: the Target and the buy limit are read on the box and named on the axis;
  //: only the key levels keep their horizontal line.
  function line(price, color, title, style, w, drawn) { var axis = !small && !(web && drawn);
    c.oiLines.push({price: price, axis: axis, title: small || web ? "" : title});
    s.createPriceLine({price: price, color: color, lineWidth: w, lineStyle: style, lineVisible: !!drawn,
      axisLabelVisible: axis, title: small || web ? "" : title}); }
  if (!web && p.entry !== null) {
    line(p.target, "#3DD68C", "Target", 0, 2, false); line(p.entry, "#58a6ff", p.entry_label, 0, 2, false);
    line(p.stop, "#F0616D", "Stop", 0, 2, false);
    //: THE WORST ENTRY, NAMED BY ITS SIDE (Vincent, 2026-10-15): « Entry ≤ » on a long, « Entry ≥ » on a short
    if (p.limit !== null && !small) {
      //: A LIMIT ORDER, SOLID AND NAMED (the four journeys' review, 2026-10-29); an immediate entry's worst price a bound
      if (p.limit_role === "limit") line(p.limit, "#58a6ff", p.limit_label || "Limit", 0, 2, true);
      else line(p.limit, "#8b98a7", p.limit_label || "", 2, 1, false);
    }
  }
  if (!small && !(web && p.keys)) p.levels.forEach(function (v) { line(v, "#4b5563", "", 1, 1, true); });
  //: THE KEY LEVELS THAT MATTER, NAMED (2026-10-06)
  //: NO NAME IN THE PRICE COLUMN (Vincent, 2026-10-13): a key level's line and its price, never its name
  if (web && p.keys) p.keys.forEach(function (k) { var title = k.title;
    c.oiLines.push({price: k.price, axis: true, title: web ? "" : title});
    s.createPriceLine({price: k.price, color: "#6b7280", lineWidth: 1, lineStyle: 1, lineVisible: true,
      axisLabelVisible: true, title: web ? "" : title}); });
  //: A POSITION HELD (Vincent, 2026-10-06, SUI #17): its filled entry, the stop resting on
  //: Testnet and the Target sale — read from the orders, named, as on Hyperliquid.
  //: EACH LINE BY ITS ROLE, MOVED IN PLACE (2026-10-12): the Entry line follows the order's figures (its limit) until the fill, then
  //: sits at the fill — `oiHeldLine`, kept across a timeframe switch
  function heldLines(p) {
  Object.keys(c.oiHeld || {}).forEach(function (k) { try { s.removePriceLine(c.oiHeld[k]); } catch (e) {} });
  if (c.oiProp) { try { s.removePriceLine(c.oiProp); } catch (e) {} c.oiProp = null; }
  c.oiLines = (c.oiLines || []).filter(function (x) { return !x.held; });
  [].slice.call(el.querySelectorAll(".oiheld")).forEach(function (n) { n.remove(); });
  c.oiHeld = {}; c.oiRoles = {};
  //: FOUR THINGS NEVER DRAWN ALIKE (the four journeys' review, 2026-10-29): the planned prices (stop, Target) dashed;
  //: an immediate entry's worst price, a BOUND, sparse dots, named « Max buy » / « Min sell »; a LIMIT, dashed until it
  //: is on the book, then solid and thicker, named « Limit »; the real fill a mark (`p.fills`), never a line alone
  var named = [], q = web && window.oiProposal;
  //: THE LINES SAID BY A TAG ON THE ASSET PAGE (lot 6b, `chart_tags`): their price on the axis is the tag's, their name in
  //: the frame its word — out of the frame, still named at its edge
  c.oiTagged = {};
  if (web && p.held) oiShownHeld(p.held).forEach(function (l) {
    var o =(window.oiHeldOverride || {})[l.title] || {}, price = o.price || l.price, title = o.title || l.title;
    //: A LIMIT CHOSEN AT THE TRADE (`oiHeldName`) keeps its role across a timeframe switch
    (c.oiBaseRoles = c.oiBaseRoles || {})[l.title] = l.role || "plan";
    var r0 = (window.oiHeldRoleOf || {})[l.title] || l.role;
    l = Object.assign({}, l, {role: r0});
    var role = l.role === "limit" && window.oiOnBookNow ? "placed" : (l.role || "plan"), st = OI_ROLE_STYLE[role];
    var tagged = c.oiTags && l.tag !== undefined;
    if (tagged) { c.oiTagged[l.title] = true;
      //: Liq. price dotted (`position-open-1280`); the stop under a proposal dotted, the stop the proposal replaces
      if (l.title === "Liquidation" || (q && !q.pending && q.key === l.title)) st = [1, 1]; }
    c.oiLines.push({price: price, axis: !tagged, title: web ? "" : title, held: true});
    c.oiRoles[l.title] = l.role === "placed" ? "limit" : (l.role || "plan");
    c.oiHeld[l.title] = s.createPriceLine({price: price, color: l.color, lineWidth: st[1], lineStyle: st[0], lineVisible: true,
      axisLabelVisible: l.axis !== false && !tagged, title: web ? "" : title});
    //: A LINE NAMED BY ITS PAYLOAD ONLY (the full proof of 58021c7a: a fallback to its role's name laid « Stop », « Target »
    //: on the trade pages, whose plan says them on the axis — `test_entry_choice_page`): the asset page names each of its
    //: lines itself (`asset_page.chart_payload`, `idea_card.lines`, `market_page.held_lines`)
    if (l.name) named.push({key: l.title, price: price, title: l.name, color: l.color}); });
  //: AN OPEN POSITION'S STOP DRAGGED (framing 84; Vincent, 2026-11-30: « Garde le stop en vigueur identifiable jusqu'à la
  //: confirmation par Hyperliquid »): THE PRICE PROPOSED ITS OWN LINE (`oiPropose`), never the stop in force's — which
  //: stays where Hyperliquid's read puts it, named « Stop loss », dashed —: long dashes, « New stop », while it is chosen,
  //: dotted and « New stop · pending » once confirmed, until the gesture's end
  if (q && c.oiHeld[q.key] && c.oiTags && c.oiTagged[q.key]) {
    //: ON THE ASSET PAGE (lot 6b, `position-stop-1280`): the price proposed drawn as the stop it would be, its tag the
    //: page's (`chart_tags`); pending, fainter, its tag outlined
    c.oiTagged.Proposed = true;
    c.oiProp = s.createPriceLine({price: q.price, color: q.pending ? "rgba(240,97,109,.5)" : oiTagColour(q.key), lineWidth: 1,
                                  lineStyle: 2, lineVisible: true, axisLabelVisible: false, title: ""});
    var nw = {Stop: "New stop", Entry: "New entry", Target: "New Target"}[q.key];
    named.push({key: "Proposed", role: q.key, price: q.price, title: q.pending ? nw + " · pending" : nw});
  } else if (q && c.oiHeld[q.key]) {
    //: NEVER DRAWN AS THE STOP IN FORCE (independent product review of aeddd388, 3.5/5: pending, dotted, it read as the
    //: stop in force): long dashes in both states, fainter once pending; its price on the axis dark, in red — the stop in
    //: force's label filled red. A NATIVE LABEL, so the price column keeps every label apart itself (Entry, the price,
    //: the stop in force, the one proposed, where they close up)
    //: — A RESTING ORDER'S ENTRY AND TARGET (Vincent, 2026-12-01) the same, in their role's colour: « New entry »,
    //: « New Target »
    var col = OI_PROPOSED_COLOUR[q.key], word = {Stop: "New stop", Entry: "New entry", Target: "New Target"}[q.key];
    c.oiProp = s.createPriceLine({price: q.price, color: q.pending ? OI_PROPOSED_FAINT[q.key] : col, lineWidth: 1,
                                  lineStyle: 3, lineVisible: true, axisLabelVisible: true, axisLabelColor: "#0b0e13",
                                  axisLabelTextColor: col, title: ""});
    named.push({key: "Proposed", role: q.key, price: q.price, title: q.pending ? word + " · pending" : word});
  }
  if (named.length) oiHeldNames(el, c, s, named);
  if (c.oiTags) { oiTagsOn(el, c, s); if (c.oiTagPrim.a) c.oiTagPrim.a.requestUpdate(); }
  }
  heldLines(p);
  c.oiReplan = function (np) { c.oiP = np; boxes(np); heldLines(np); if (c.oiDimW) c.oiDimW = {};
    if (window.oiToolDim) window.oiToolDim(c); };
  c.oiBarTimes = {}; p.bars.forEach(function (k) { c.oiBarTimes[k.time] = 1; });
  //: THE EMA A CHOSEN LIMIT SITS ON, kept across a timeframe switch (`oiEmaCurve`)
  if (web && window.oiEmaOn) window.oiEmaOn(c);
  //: THE INDICATORS THE PAGE OFFERS (framing 74, lot 2: an asset's page), each on the candles drawn
  if (web && p.indicators && window.oiIndOn) window.oiIndOn(c);
  (window.oiCharts = window.oiCharts || []).push(c);
  //: AND THOSE OF FRAMING 88, LOT 3 (`chart_indicators`), once the page holds the chart — none read while all are off
  if (web && p.indicators && window.oiInd3) setTimeout(function () {
    if ((window.oiCharts || []).indexOf(c) >= 0) { window.oiInd3(c);
      //: AND THE LONG / SHORT POSITION TOOL OF LOT 4, drawn again on the new chart while it is on
      if (window.oiToolOn && window.oiToolState && window.oiToolState()) window.oiToolOn(c); } }, 0);
  //: THE TIMEFRAME, named on the chart (Vincent, 2026-10-04).
  //: ON THE ASSET PAGE THE FOLDED LEGEND SAYS IT (framing 88, lot 2): no watermark under it
  if (!small && !(web && p.legend && p.indicators) && L.createTextWatermark) L.createTextWatermark(c.panes()[0], {horzAlign: "left", vertAlign: "top",
    lines: [{text: (web ? (p.net === "test" ? "Hyperliquid Testnet · " : "Hyperliquid · ") : "")
                   + p.coin.split(":").pop() + " · " + (p.tf || "4H"),
             color: "rgba(200,200,196,.55)", fontSize: 13}]});
  var tfs = p.tf_s || H4;
  //: A·B·C are the 4h structure's pivots: named up to 4H, never on a wider timeframe. THE TRIGGER (2026-10-13): its
  //: pivots, its swept level and its signal candle, on the timeframe that carries them
  if (!small) {
    //: A CONFIGURATION'S LETTERS ON ITS OWN UNIT ALONE (timeframe mandate §2), its B and C named below it
    var atf = p.abc_tf_s || H4, letters = p.abc_tf_s ? tfs === atf : tfs <= H4;
    var mk = (letters ? oiAbcMarkers(p.abc, p.bars, tfs) : []).concat(web ? oiTriggerMarks(p.trigger, p.bars, tfs) : [])
      .concat(web ? oiFillMarks(p.fills, p.bars, tfs) : []);
    mk.sort(function (a, b) { return a.time - b.time; });
    L.createSeriesMarkers(s, mk);
    if (web) oiTriggerLines(c, L, p.trigger, p.bars, tfs);
    //: THE CARD'S PICTURE NAMES THEM AS THE PAGE (Vincent, 2026-10-18): given its configuration's named levels
    if (web || (p.trigger && p.trigger.named)) oiNamed(el, c, s, p.trigger, tfs);
  }
  var n = p.bars.length;
  if (p.frame) { c.timeScale().setVisibleLogicalRange(p.frame); return c; }
  //: THE CARD'S PICTURE FRAMES ITS OWN COUNT (Vincent, 2026-10-16: `card_payload`'s `shown`)
  //: A PAGE'S CHART OPENS ON ONE CANDLE EVERY %(bar_px)d PX OF ITS WIDTH, NEVER FEWER THAN ITS UNIT'S WINDOW (Vincent,
  //: 2026-11-29: « le chart ne montre pas assez d'historique par défaut ») — a desktop's wider chart more history, a
  //: phone's its unit's window as before
  //: AS MUCH HISTORY AS ITS PRICE KEEPS READABLE (review 85, Vincent, 2026-12-01: « le chart mal dimensionné. Il est
  //: entassé. C'est dur de distinguer le price action »): the candles of one every %(bar_px)d px at most, going back from its
  //: unit's window only while each candle still meets the price range of that window and the plan's levels — a month
  //: of a fall never squeezes the last two weeks into the axis' lower third; a market in a range keeps its whole
  //: density. The history before is one scroll away; the frame is every candle in view, as any chart
  var recent = %(frames)s[tfs] || %(framed)d;
  var shown = p.shown || (small ? 30 : web ? oiOpenedOn(p.bars, recent, Math.floor((el.clientWidth || 0) / %(bar_px)d),
                                                        oiPlanPrices(p), c.oiEdges ? oiShare(c) : null,
                                                        oiFrameEntry(c, p)) : %(framed)d);
  //: NEVER BEFORE THE FIRST CANDLE (2026-10-06: BTC drawn squeezed to the right)
  c.timeScale().setVisibleLogicalRange({from: Math.max(0, n - shown), to: n + (small ? 4 : 10)});
  return c;
}
//: HOW MANY CANDLES A PAGE'S CHART OPENS ON (review 85): its unit's window `k`, then each older candle while it meets
//: the price range of that window and of the plan's `extra` prices, `most` at most
//: — `fit` (the asset's page: the share of its pane its frame is measured on, `oiShare`, the same as its frame's; null
//: elsewhere): only the levels its frame takes (`oiFitLevels`): a far Target no longer opens the chart on more history
//: than its candles' own range calls for; `entry`, the one its frame weighs (`oiFrameEntry`), by the same rule
function oiOpenedOn(bars, k, most, extra, fit, entry) {
  var n = bars.length, lo = Infinity, hi = -Infinity, i;
  if (most <= k || n <= k) return Math.max(k, Math.min(most, n));
  for (i = n - k; i < n; i++) { hi = Math.max(hi, bars[i].high); lo = Math.min(lo, bars[i].low); }
  (fit !== null && fit !== undefined ? oiFitPlan(lo, hi, extra || [], entry, fit) : extra || []).forEach(function (x) { hi = Math.max(hi, x); lo = Math.min(lo, x); });
  var count = k;
  for (i = n - k - 1; i >= 0 && count < most && bars[i].low <= hi && bars[i].high >= lo; i--) count++;
  return count;
}
//: THE ENTRY AN ASSET PAGE'S FRAME WEIGHS, ONCE A STOP IS SET (the ergonomics review of 0735e332: over flat candles the
//: entry stayed out of the frame, the stop in, the frame weighing only the stop and the Target): the one its plan's box
//: draws (`e0`, `boxes`) — the entry applied on the page (`oiPlanEntryAt`), else the payload's; none elsewhere
function oiFrameEntry(c, p) {
  if (!c.oiEdges || p.stop === null) return null;
  return window.oiPlanEntryAt != null ? window.oiPlanEntryAt : p.entry;
}
//: THE PLAN'S LEVELS A FRAME TAKES, ITS STOP BEFORE ITS ENTRY (code review of df1dc054: on a losing position the entry,
//: nearer to the candles, was kept first and pushed the stop out): the levels as `oiFitLevels` keeps them, then the
//: entry only while it costs none of them
function oiFitPlan(lo, hi, xs, entry, room) {
  var base = oiFitLevels(lo, hi, xs, room);
  if (!(typeof entry === "number" && isFinite(entry) && entry > 0)) return base;
  var all = oiFitLevels(lo, hi, xs.concat([entry]), room);
  return base.every(function (x) { return all.indexOf(x) >= 0; }) ? all : base;
}
//: THE LEVELS A FRAME TAKES BESIDE ITS CANDLES (2026-12-06): from the nearest to the candles' range `lo`–`hi` outwards,
//: each one kept while the candles still fill %(fit_pct)d % of the PANE — `room`, the share of the pane the price
//: range is drawn on, its margins taken off (framing 88, lot 0); none given, the whole pane —; candles without a range
//: keep all
function oiFitLevels(lo, hi, xs, room) {
  var span = hi - lo, ok = function (x) { return typeof x === "number" && isFinite(x) && x > 0; };
  xs = xs.filter(ok); if (!(span > 0)) return xs;
  var far = function (x) { return Math.max(0, lo - x, x - hi); }, a = lo, b = hi, kept = [];
  var share = room === null || room === undefined ? 1 : room;
  xs.slice().sort(function (x, y) { return far(x) - far(y); }).forEach(function (x) {
    var na = Math.min(a, x), nb = Math.max(b, x);
    if (span / (nb - na) * share >= %(fit_pct)d / 100) { a = na; b = nb; kept.push(x); } });
  return kept;
}
//: THE SHARE OF THE PANE A FRAME IS MEASURED ON (framing 88, lot 0 and B6; the redesign after the code review of
//: 893f0b3b: a share copied at the draw went stale after a hover, a tick or a wrap of the legend): the pane less the top
//: kept for the legend (`oiReserve`) and the scale's bottom margin, computed at each call — no copy kept. The legend's
//: real margin never exceeds that top (`oiLegend`, `under`), so the candles get at least the share the frame counts on
function oiShare(c) {
  var m = c.priceScale("right").options().scaleMargins || {};
  return Math.max(0, 1 - oiReserve(c) - (m.bottom || 0));
}
//: THE TOP KEPT FOR THE LEGEND: its top, three of its lines and 4 px — the price and its change wrapped once, then the
//: volume —, never less than the .18 every chart keeps, never more than .45 (a pane still small as the chart is laid
//: out: a margin over 1 stopped the library); a function of the pane's size alone (its lines measured once per size:
//: one line of the legend is its volume's, 3 px above it)
function oiReserve(c) {
  var ps = c.paneSize ? c.paneSize() : null, h = ps && ps.height, box = c.oiEl && c.oiEl.querySelector(".ohlc");
  //: THE ASSET PAGE'S LEGEND LIES OVER THE CANDLES (framing 106, lot 3, its shots; TradingView's): no more room kept for it
  if (!h || !box || box.hidden || !box.children.length || box.classList.contains("olg")) return .18;
  var key = ps.width + "|" + h;
  if (c.oiReserveAt && c.oiReserveAt.key === key) return c.oiReserveAt.top;
  var line = Math.min.apply(null, [].slice.call(box.children).map(function (d) { return d.offsetHeight; }));
  c.oiReserveAt = {key: key, top: Math.max(.18, Math.min(.45, (box.offsetTop + 3 * line + 3 + 4) / h))};
  return c.oiReserveAt.top;
}
//: THE PLAN'S PRICES AS ITS SERIES' PROVIDER FRAMES THEM (independent review of review 85: a far liquidation widened the
//: history opened on, never in the frame): the stop and the Target once both are set, else the lines held and shown
function oiPlanPrices(p) {
  var ok = function (x) { return typeof x === "number" && isFinite(x) && x > 0; };
  if (ok(p.stop)) return [p.stop, p.target_rule ? p.stop : p.target].filter(ok);
  return oiShownHeld(p.held).filter(function (l) { return l.frame !== false; }).map(function (l) { return l.price; }).filter(ok);
}
//: A TICK OF THE PRICE AXIS UNDER A LABEL, LEFT BLANK (review 85): the labels are the lines' drawn with their price on
//: the axis — the plan's, the position's, the key levels — and the live price's
//: A LABEL'S HEIGHT (the integration's capture of a drag at 400 px: « $0.10500 » half under « $0.10892 », 17 px apart) —
//: the axis' font at 11 px, its label 19 px high
var OI_LABEL_PX = 20;
function oiTicks(c, xs) {
  var s = c && c.oiSeries, ys = [];
  if (s) try {
    Object.keys(c.oiHeld || {}).forEach(function (k) { var o = c.oiHeld[k].options();
      if (o.axisLabelVisible) ys.push(s.priceToCoordinate(o.price)); });
    (c.oiLines || []).forEach(function (l) { if (l.axis && !l.held) ys.push(s.priceToCoordinate(l.price)); });
    //: the stop proposed while it is dragged (framing 84), its own label on the axis
    if (c.oiProp && !c.oiTags) ys.push(s.priceToCoordinate(c.oiProp.options().price));
    //: AND THE ASSET PAGE'S TAGS, WHERE THEY ARE LAID (lot 6b, `chart_tags`): no scale figure half under one
    (c.oiTags && c.oiTagYs || []).forEach(function (y) { ys.push(y); });
    (c.oiLvYs || []).forEach(function (y) { ys.push(y); });
    var d = s.data();
    if (c.oiLast && d.length) ys.push(s.priceToCoordinate(d[d.length - 1].close));
  } catch (e) { ys = []; }
  ys = ys.filter(function (y) { return y !== null; });
  //: THE RSI PANE'S TICKS AT THEIR OWN WIDTH (the review of 9661b0df: « $1,000,000,050 », transparent, widened the axis
  //: by 40 px): its value as its scale writes it; the panes' of lot 5 the same (`oiBand`)
  return xs.map(function (x) { var b = typeof oiBandTick === "function" ? oiBandTick(c, x) : null; if (b !== null) return b;
    var y = ys.length ? s.priceToCoordinate(x) : null;
    return y !== null && ys.some(function (v) { return Math.abs(v - y) < OI_LABEL_PX; }) ? "" : oiPrice(x); });
}
""".replace("%(framed)d", str(FRAMED)).replace("%(bar_px)d", str(BAR_PX)).replace("%(frames)s", json.dumps({str(k): v for k, v in FRAMES.items()})) \
    .replace("%(price_line_colour)s", PRICE_LINE_COLOUR).replace("%(price_line_style)d", str(PRICE_LINE_STYLE)) \
    .replace("%(fit_pct)d", str(FIT_PCT))
#: THE BLOCKS' SURFACE, the web chart's background (`market.CSS` `.chartcard`)
SURFACE = "#15171B"



#: THE SPOT CVD PANE (Vincent, 2026-10-14, with the product designer's amendments): under the price chart, on its time
#: axis and timeframe; Binance spot's public klines read by the BROWSER (CORS open), no read in the server's render;
#: cumulative Σ (2 × taker buy quote − quote volume) from the FIRST loaded candle of the timeframe, its last point the
#: last CLOSED candle; one neutral line, a dashed zero, values only on the axis, the watermark « CVD · Binance spot ·
#: 4H »; a read that fails hides the pane — never an empty one. On 1H and 4H, Coinbase's flows from the spot cache are
#: added over the candles both venues hold (`oiCvdSpan`), the watermark then « CVD · Binance spot + Coinbase · 4H » —
#: only when that common run covers the whole loaded range (Vincent, 2026-10-16, `oiCvdSeries`).
CVD_JS = r"""
//: THE WEB CHART ON ITS BLOCK'S SURFACE (Vincent, 2026-10-16: « une surface légèrement distincte du fond »): the
//: blocks' own grey, price and CVD panes alike — the card's picture keeps its own background
var OI_SURFACE = "%(surface)s";
function oiCvdPoints(rows, now) {
  var out = [], sum = 0;
  rows.forEach(function (k) { if (+k[6] >= now) return; sum += 2 * (+k[10]) - (+k[7]);
    out.push({time: Math.floor(+k[0] / 1000), value: sum}); });
  return out;
}
//: BINANCE SPOT + COINBASE (Vincent, 2026-10-15): on a timeframe whose Coinbase flows the cache holds (1H, 4H), the
//: cumulative sum over the longest run of consecutive closed candles both venues hold, ending at the latest one they
//: both hold — never a candle one venue lacks; fewer than two candles: null, the pane is Binance spot's as before
function oiCvdSpan(rows, now, cb, tfs) {
  var s = cb && cb[tfs], step = tfs * 1000;
  if (!s || !s.flows) return null;
  var at = function (t) { var i = (t - s.from) / step;
    return i >= 0 && i % 1 === 0 && i < s.flows.length && s.flows[i] !== null ? s.flows[i] : null; };
  var k = rows.filter(function (r) { return +r[6] < now; }), end = k.length - 1;
  while (end >= 0 && at(+k[end][0]) === null) end--;
  var start = end;
  while (start > 0 && at(+k[start - 1][0]) !== null && +k[start][0] - +k[start - 1][0] === step) start--;
  if (end - start < 1) return null;
  var out = [], sum = 0;
  for (var i = start; i <= end; i++) { sum += 2 * (+k[i][10]) - (+k[i][7]) + at(+k[i][0]);
    out.push({time: Math.floor(+k[i][0] / 1000), value: sum}); }
  return out;
}
//: THE PANE'S POINTS ARE THE PRICE CHART'S BARS (Vincent, 2026-10-15): one item per bar time `times` (seconds), a value
//: where the CVD is known — Binance spot's cumulative sum, or Binance spot + Coinbase over `oiCvdSpan`'s run —, a
//: whitespace bar where it is not (a candle a venue lacks, the forming one), never interpolated nor collapsed; each
//: segment coloured by its direction, green rising, red falling, neutral when flat or after a whitespace bar
var OI_CVD_UP = "#3DD68C", OI_CVD_DOWN = "#F0616D", OI_CVD_FLAT = "#9299A3";
//: THE AGGREGATE ONLY OVER THE WHOLE LOADED RANGE (Vincent, 2026-10-16: Coinbase collected since 2026-10-14 17:00 UTC,
//: the 4H pane of ~40 days drew its last two days only and looked cut): Binance spot + Coinbase when their common run
//: holds every closed bar of the chart Binance spot holds; else Binance spot alone over every one of them — never two
//: sources in one cumulative curve
function oiCvdSeries(times, rows, now, cb, tfs) {
  var span = oiCvdSpan(rows, now, cb, tfs), alone = oiCvdPoints(rows, now), by = {}, prev = null;
  if (span) {
    var held = {}, bar = {};
    span.forEach(function (x) { held[x.time] = true; });
    times.forEach(function (t) { bar[t] = true; });
    if (alone.some(function (x) { return bar[x.time] && !held[x.time]; })) span = null;
  }
  (span || alone).forEach(function (x) { by[x.time] = x.value; });
  var data = times.map(function (t) {
    if (by[t] === undefined) { prev = null; return {time: t}; }
    var v = by[t], color = prev === null || v === prev ? OI_CVD_FLAT : v > prev ? OI_CVD_UP : OI_CVD_DOWN;
    prev = v;
    return {time: t, value: v, color: color};
  });
  return {agg: !!span, data: data};
}
function oiCvdMoney(x) { var a = Math.abs(x), s = x < 0 ? "\u2212" : "", u = [[1e9, "B"], [1e6, "M"], [1e3, "K"]];
  if (a < 0.5) return "0";
  for (var i = 0; i < u.length; i++) if (a >= u[i][0]) {
    if (+(a / u[i][0]).toFixed(1) >= 1000 && i > 0) i--;
    return s + "$" + (a / u[i][0]).toFixed(1) + u[i][1]; }
  return s + "$" + a.toFixed(0); }
var OI_CVD_TF = {900: "15m", 3600: "1h", 14400: "4h", 86400: "1d", 604800: "1w"};
//: THE PANE WAITED AS A SKELETON OF ITS HEIGHT (2026-10-14): the line in its place, or the pane hidden as before
function oiCvdDone(el, shown) { el.classList.remove("oi-sk", "blk"); el.removeAttribute("aria-busy"); el.hidden = !shown; }
function oiCvd(el, symbol, label, tfs, count, main, endMs, cb) {
  if (!el || !symbol || !OI_CVD_TF[tfs]) { if (el) oiCvdDone(el, false); return; }
  var L = LightweightCharts, ask = el.oiCvdAsk = {};
  fetch("https://data-api.binance.vision/api/v3/klines?symbol=" + encodeURIComponent(symbol) + "&interval=" + OI_CVD_TF[tfs]
        + "&limit=" + Math.max(2, Math.min(1000, (count || 160) + 1)) + (endMs ? "&endTime=" + endMs : ""))
    .then(function (r) { if (!r.ok) throw r.status; return r.json(); })
    .then(function (rows) {
      //: THE LATEST PRICE CHART'S READ ONLY (the chart is drawn again when its fresh candles arrive): an earlier read
      //: answering last never draws a pane on a price chart no longer shown
      if (el.oiCvdAsk !== ask) return;
      var bars = main && main.oiSeries ? main.oiSeries.data().map(function (b) { return b.time; }) : null;
      var got = oiCvdSeries(bars || oiCvdPoints(rows, Date.now()).map(function (x) { return x.time; }), rows, Date.now(), cb, tfs),
          span = got.agg;
      if (!got.data.some(function (x) { return x.value !== undefined; })) { oiCvdDone(el, false); return; }
      if (el.oiCvdChart) { el.oiCvdChart.remove(); }
      oiCvdDone(el, true);
      var c = el.oiCvdChart = L.createChart(el, {autoSize: true,
        layout: {background: {color: OI_SURFACE}, textColor: "#8b98a7", fontSize: 11, attributionLogo: false},
        grid: {vertLines: {visible: false}, horzLines: {color: "#161c25"}},
        rightPriceScale: {borderVisible: false, scaleMargins: {top: .15, bottom: .1}},
        timeScale: {visible: false, borderVisible: false, rightOffset: 10}, handleScroll: true, handleScale: true,
        crosshair: {mode: 2}});
      var s = c.oiCvdSeries = c.addSeries(L.LineSeries, {color: OI_CVD_FLAT, lineWidth: 1.5, priceLineVisible: false,
        lastValueVisible: false, crosshairMarkerVisible: false, priceFormat: {type: "custom", formatter: oiCvdMoney, minMove: 1},
        //: THE ZERO ALWAYS IN VIEW: the scale spans 0 and the line, whatever their signs
        autoscaleInfoProvider: function (orig) { var r = orig(); if (!r) return r;
          return {priceRange: {minValue: Math.min(0, r.priceRange.minValue), maxValue: Math.max(0, r.priceRange.maxValue)}}; }});
      s.setData(got.data);
      s.createPriceLine({price: 0, color: "#55555A", lineWidth: 1, lineStyle: 2, lineVisible: true, axisLabelVisible: true, title: ""});
      c.oiCvdName = "CVD \u00b7 " + (span ? "Binance spot + Coinbase" : "Binance spot") + " \u00b7 " + label;
      if (L.createTextWatermark) L.createTextWatermark(c.panes()[0], {horzAlign: "left", vertAlign: "top",
        lines: [{text: c.oiCvdName, color: "rgba(200,200,196,.55)", fontSize: 12}]});
      //: NO POINT OF THE LINE IN VIEW, NO LINE (2026-10-15): the library keeps painting a line series' last drawing when
      //: none of its points is in the visible range — a pan off the CVD's bars showed it under the wrong candles
      var shown = function (r) { var b = r && s.barsInLogicalRange(r), any = !!(b && b.from !== undefined);
        if (s.options().visible !== any) s.applyOptions({visible: any}); };
      c.timeScale().subscribeVisibleLogicalRangeChange(shown);
      if (main && main.timeScale && bars) oiCvdLink(main, c);
      shown(c.timeScale().getVisibleLogicalRange());
    }).catch(function () { oiCvdDone(el, false); });
}
//: THE TWO PANES ON ONE AXIS (Vincent, 2026-10-15): the same bars, so the same logical range is the same instants at the
//: same x \u2014 zoom and pan from either pane carried to the other; both price scales of the wider one's width
function oiCvdLink(main, c) {
  var a = main.timeScale(), b = c.timeScale();
  function same(x, y) { return x && y && Math.abs(x.from - y.from) < 1e-9 && Math.abs(x.to - y.to) < 1e-9; }
  function carry(dst) { return function (r) { if (!r || same(dst.getVisibleLogicalRange(), r)) return;
    try { dst.setVisibleLogicalRange(r); } catch (e) {}
    oiCvdWidths(main, c); requestAnimationFrame(function () { oiCvdWidths(main, c); }); }; }
  a.subscribeVisibleLogicalRangeChange(carry(b));
  b.subscribeVisibleLogicalRangeChange(carry(a));
  var r = a.getVisibleLogicalRange();
  if (r) b.setVisibleLogicalRange(r);
  oiCvdWidths(main, c);
  requestAnimationFrame(function () { oiCvdWidths(main, c); });
}
//: THE WIDEST LABEL THE PANE'S FORMATTER WRITES, « −$888.8K », measured in the axis's font: the library sizes a custom
//: formatter's scale on its range's ends, and a mark between them (« −$500.0K ») was clipped at 400 px
function oiCvdLabelWidth() {
  try { var g = document.createElement("canvas").getContext("2d");
    g.font = "11px -apple-system, BlinkMacSystemFont, 'Trebuchet MS', Roboto, Ubuntu, sans-serif";
    return Math.ceil(g.measureText("−$888.8K").width) + 18; } catch (e) { return 0; }
}
function oiCvdWidths(main, c) {
  try { var w = Math.ceil(Math.max(main.priceScale("right").width(), c.priceScale("right").width(), main.oiCvdWidth || 0,
                                   oiCvdLabelWidth()));
    if (w > 0 && w !== main.oiCvdWidth) { main.oiCvdWidth = w;
      main.priceScale("right").applyOptions({minimumWidth: w}); c.priceScale("right").applyOptions({minimumWidth: w}); }
  } catch (e) {}
}
""".replace("%(surface)s", SURFACE)


#: THE TIMEFRAMES OF THE WEB CHART (Vincent, 2026-10-04): 4H by default, from
#: the detection's candles; the others read by the browser itself from
#: Hyperliquid's public info (it allows any origin) — no read from the VPS.
TIMEFRAMES = (("15M", "15m", 900), ("1H", "1h", 3600), ("4H", "4h", 14400), ("1D", "1d", 86400),
              ("1W", "1w", 604800))
SWITCH_JS = r"""
//: A UNIT'S WORD ON THE CHART (« 1H », « 1D »): its button's `data-w`, else its text
function oiTfWord(b) { return (b.dataset && b.dataset.w) || b.textContent; }
//: AND ITS LABEL IN THE BAR'S WORDS (the legend, as TradingView's: « 1h », « D »)
function oiTfLabel(w) { return {"1D": "D", "1W": "W"}[w] || String(w).toLowerCase(); }
//: THE CHART'S TYPE (framing 88, lot 2; TradingView's Bars, Candles, Line, Area — the four Lightweight Charts draws), kept
//: in this browser (`oi.ct`): the candles stay the chart's series, which frames it and carries its lines, drawn
//: transparent under another type's series of the same candles, which never frames anything
//: FRAMING 88, C4 (Vincent, 2026-12-08: « volume, session profile et TPO » in the types): Volume candles, each candle's
//: width its volume against the widest in view (TradingView's); Time Price Opportunity and Session volume profile, the
//: candles dimmed under the indicator of that name, turned on (C7)
//: FRAMING 106, LOT 2 (the chart type menu of the mock-ups, TradingView's): Bars, Candles, Hollow candles, Volume candles,
//: Line, Area, Heikin Ashi. TPO and Session volume profile are indicators (under « Indicators », as TradingView's), no
//: longer types: a type kept as one of them reads Candles (`oiStoreOld`), its indicator still on
var OI_CT = ["bars", "candles", "hollow", "vcandles", "line", "area", "heikin"], OI_UP = "#3DD68C", OI_DN = "#F0616D",
    OI_NONE = "rgba(0,0,0,0)", OI_UP_DIM = "rgba(61,214,140,.32)", OI_DN_DIM = "rgba(240,97,109,.32)";
function oiVcPaint(c, g) {
  var s = c.oiSeries, d = s.data(), ts = c.timeScale(), r = ts.getVisibleLogicalRange(), vb = {};
  if (!d.length || !r || !c.oiVol) return;
  c.oiVol.data().forEach(function (x) { vb[x.time] = x.value; });
  var a = Math.max(0, Math.floor(r.from)), z = Math.min(d.length - 1, Math.ceil(r.to)), mx = 0, i;
  for (i = a; i <= z; i++) mx = Math.max(mx, vb[d[i].time] || 0);
  var bs = ts.options().barSpacing;
  for (i = a; i <= z; i++) { var k = d[i], x = ts.timeToCoordinate(k.time), o = s.priceToCoordinate(k.open),
      cl = s.priceToCoordinate(k.close), hi = s.priceToCoordinate(k.high), lo = s.priceToCoordinate(k.low);
    if (x === null || o === null || cl === null || hi === null || lo === null) continue;
    var w = Math.max(1, (mx ? (vb[k.time] || 0) / mx : 1) * bs * .9), col = k.close >= k.open ? OI_UP : OI_DN;
    g.fillStyle = col; g.fillRect(Math.round(x) - .5, hi, 1, Math.max(1, lo - hi));
    g.fillRect(x - w / 2, Math.min(o, cl), w, Math.max(1, Math.abs(cl - o))); } }
function oiCtNow() { var t = oiStoreGet("ct", "candles"); return OI_CT.indexOf(t) >= 0 ? t : "candles"; }
function oiCtPoint(t, k) { return t === "bars" ? {time: k.time, open: k.open, high: k.high, low: k.low, close: k.close} : {time: k.time, value: k.close}; }
//: HEIKIN ASHI (TradingView's formula): the close the mean of the candle's four prices, the open the middle of the HA
//: candle before (the first candle's open and close), the high and low the real ones widened to them. `ha` the HA
//: candles already computed for the first of `d`, extended to all of them
function oiHeikin(d, ha) {
  var out = (ha || []).slice(0, d.length);
  if (out.length && out[0].time !== d[0].time) out = [];
  for (var i = out.length; i < d.length; i++) { var k = d[i], c = (k.open + k.high + k.low + k.close) / 4,
      o = i ? (out[i - 1].open + out[i - 1].close) / 2 : (k.open + k.close) / 2;
    out.push({time: k.time, open: o, high: Math.max(k.high, o, c), low: Math.min(k.low, o, c), close: c}); }
  return out;
}
//: THE REAL LAST PRICE ON THE AXIS, WHATEVER THE TYPE (framing 106, lot 2: « Heikin Ashi with the real price on the
//: axis »): the candles' series keeps the last price's line and label, in the real last candle's colour — also when the
//: candles are drawn transparent under another type (the label took their transparent colour)
function oiLastColour(c) { var d = c.oiSeries.data(), n = d.length, k = d[n - 1];
  return k && k.close < (c.oiPcOn && n > 1 ? d[n - 2].close : k.open) ? OI_DN : OI_UP; }
function oiCt(c) {
  if (!c || !c.oiSeries) return;
  var L = LightweightCharts, t = oiCtNow(), s = c.oiSeries;
  if (c.oiCtS) { try { c.removeSeries(c.oiCtS); } catch (e) {} c.oiCtS = null; }
  if (c.oiVc) { try { s.detachPrimitive(c.oiVc); } catch (e) {} c.oiVc = null; }
  c.oiHa = null;
  //: HIS COLOURS AND THE PARTS HE KEEPS (framing 106, lot 4, `chart_tools`)
  oiCsCol();
  var on = t === "candles" || t === "hollow", dim = !!(window.oiI3Dim && window.oiI3Dim()),
      up = on ? (dim ? OI_UP_DIM : OI_UP) : OI_NONE, dn = on ? (dim ? OI_DN_DIM : OI_DN) : OI_NONE;
  //: HOLLOW CANDLES (TradingView's): a rising candle its outline only, a falling one filled
  var part = function (k) { return !on ? OI_NONE : dim ? oiRgba(oiCs(k), .32) : oiCs(k); }, body = !!oiCs("b"), hollow = t === "hollow";
  oiPc(c, on && !dim && !!oiCs("pc"), hollow);
  s.applyOptions({upColor: hollow || !body ? OI_NONE : up, downColor: body ? dn : OI_NONE, wickVisible: !!oiCs("w"),
                  wickUpColor: part("wu"), wickDownColor: part("wd"), borderVisible: hollow || !!oiCs("e"),
                  borderUpColor: hollow ? up : part("eu"), borderDownColor: hollow ? dn : part("ed"), priceLineColor: oiLastColour(c)});
  if (t === "vcandles" && window.OiPrim) { c.oiVc = new OiPrim(function (g) { oiVcPaint(c, g); }); s.attachPrimitive(c.oiVc); }
  if (on || t === "vcandles") { if (c.oiLegend) c.oiLegend(); return; }
  var o = {priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false,
           autoscaleInfoProvider: function () { return null; }};
  c.oiCtS = t === "bars" ? c.addSeries(L.BarSeries, Object.assign({upColor: OI_UP, downColor: OI_DN, thinBars: false}, o))
    : t === "heikin" ? c.addSeries(L.CandlestickSeries, Object.assign({upColor: OI_UP, downColor: OI_DN, wickUpColor: OI_UP,
                                                                       wickDownColor: OI_DN, borderVisible: false}, o))
    : t === "area" ? c.addSeries(L.AreaSeries, Object.assign({lineColor: "#58a6ff", topColor: "rgba(88,166,255,.28)",
                                                              bottomColor: "rgba(88,166,255,0)", lineWidth: 2}, o))
    : c.addSeries(L.LineSeries, Object.assign({color: "#58a6ff", lineWidth: 2}, o));
  if (t === "heikin") { c.oiHa = oiHeikin(s.data()); c.oiCtS.setData(c.oiHa); }
  else c.oiCtS.setData(s.data().map(function (k) { return oiCtPoint(t, k); }));
  if (c.oiLegend) c.oiLegend();
}
//: THE TYPE'S SERIES FOLLOWS THE CANDLES' LAST ONE (a tick, the minute's read); Heikin Ashi's last candle computed again
//: from the one before it
function oiCtLast(c) { if (!c || !c.oiSeries) return; var d = c.oiSeries.data(), k = d[d.length - 1];
  try { oiPcLast(c); c.oiSeries.applyOptions({priceLineColor: oiLastColour(c)}); } catch (e) {}
  if (!c.oiCtS || !k) return;
  try { if (c.oiHa) { var n = c.oiHa.length; c.oiHa = oiHeikin(d, c.oiHa.slice(0, d.length - 1));
      if (c.oiHa.length - n > 1 || c.oiHa.length < n) c.oiCtS.setData(c.oiHa); else c.oiCtS.update(c.oiHa[c.oiHa.length - 1]); }
    else c.oiCtS.update(oiCtPoint(oiCtNow(), k)); } catch (e) { oiCt(c); } }
//: THE TYPE'S ICON ON THE BAR'S ONE BUTTON (framing 106: TradingView's bar shows the type drawn)
function oiCtSet(t) { oiStoreSet("ct", t);
  (window.oiCharts || []).forEach(function (c) { try { oiCt(c); } catch (e) {} });
  document.querySelectorAll("[data-ct]").forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.ct === t ? "true" : "false"); });
  var t0 = document.getElementById("oictl");
  if (t0) t0.content.querySelectorAll("[data-ct]").forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.ct === t ? "true" : "false"); });
  if (window.oiCtIcon) window.oiCtIcon(); }
window.oiCt = oiCt; window.oiCtNow = oiCtNow;
//: AN INTERVAL WHOSE CANDLES COULD NOT BE READ SAYS SO (framing 88, lot 2: « chaque intervalle charge ses bougies, ou dit
//: Not available »): over the chart, its word and « Not available », never moving an element; the unit drawn kept
function oiNotAvailable(el, b) {
  var n = el.querySelector(".tfna");
  if (!n) { n = document.createElement("div"); n.className = "tfna"; n.setAttribute("role", "status"); el.appendChild(n); }
  n.textContent = (b.dataset.l || b.textContent) + " · Not available"; n.hidden = false;
  clearTimeout(n.oiT); n.oiT = setTimeout(function () { n.hidden = true; }, 4000);
}
document.addEventListener("click", function (e) {
  var b = e.target.closest && e.target.closest("[data-ct]");
  if (b) { oiCtSet(b.dataset.ct); if (b.closest(".cpop") && window.oiUI) window.oiUI.close(); return; }
  //: THE LEGEND FOLDED OR OPEN (`oi.lg`), every chart's legend drawn again with it
  var g = e.target.closest && e.target.closest(".ohlc .olgc");
  if (g) { var open = g.getAttribute("aria-expanded") !== "true";
    oiStoreSet("lg", open);
    (window.oiCharts || []).forEach(function (c) { if (c.oiLegend) c.oiLegend(); }); return; }
  //: AN INTERVAL OF THE LIST (framing 88, lot 2; TradingView's interval menu): a favourite's button chosen; another
  //: interval its own button at the end of the bar, the one there before replaced
  //: FRAMING 106, LOT 2: ITS STAR KEEPS IT IN THE BAR OR TAKES IT OUT, the menu open (TradingView's); the interval
  //: chosen closes it, its button in the bar until another is chosen (`oiTfButton`)
  var u = e.target.closest && e.target.closest(".cpop [data-tfl]");
  if (u && e.target.closest(".tfst") && window.oiFavToggle) { window.oiFavToggle(u.dataset.tfl); return; }
  if (u) { var bar = document.getElementById("oitf"), el = document.getElementById("oichart");
    if (!bar || !el || !el.oiPick || !window.oiTfButton) return;
    var t = window.oiTfButton(u.dataset.tfl);
    if (window.oiUI) window.oiUI.close();
    if (t) t.click(); }
});
window.oiHeldOverride = window.oiHeldOverride || {};
function oiHeldLine(key, price, title) {
  window.oiHeldOverride[key] = {price: price, title: title || key};
  (window.oiCharts || []).forEach(function (c) { var l = c.oiHeld && c.oiHeld[key];
    if (l) { try { l.applyOptions({price: price}); } catch (e) {} }
    if (c.oiPlaceNames) requestAnimationFrame(c.oiPlaceNames); });
}
function oiHeldLines(lines) {
  lines.forEach(function (l) { oiHeldLine(l.title, l.price, l.title); });
}
//: A LIMIT ON THE BOOK (the four journeys' review, 2026-10-29): its line solid and thicker from the desk's answer —
//: before, a price planned; kept across a timeframe switch
function oiOnBook(on) {
  window.oiOnBookNow = !!on;
  (window.oiCharts || []).forEach(function (c) { Object.keys(c.oiRoles || {}).forEach(function (k) {
    if (c.oiRoles[k] !== "limit" || !c.oiHeld[k]) return;
    var st = OI_ROLE_STYLE[on ? "placed" : "limit"];
    try { c.oiHeld[k].applyOptions({lineStyle: st[0], lineWidth: st[1]}); } catch (e) {} }); });
}
//: A LIMIT CHOSEN AT THE TRADE, NAMED AND DRAWN AS A LIMIT AT ONCE (Builder cadrage 42; lot B3's review: the name came at
//: the next render only): « Limit · Fib 50% », dashed; `name` null gives the line back its own name and role
window.oiHeldNameOf = window.oiHeldNameOf || {}; window.oiHeldRoleOf = window.oiHeldRoleOf || {};
function oiHeldName(key, name, role) {
  if (name) { window.oiHeldNameOf[key] = name; window.oiHeldRoleOf[key] = role; }
  else { delete window.oiHeldNameOf[key]; delete window.oiHeldRoleOf[key]; }
  (window.oiCharts || []).forEach(function (c) { var l = c.oiHeld && c.oiHeld[key];
    var r = role || (c.oiBaseRoles || {})[key] || "plan";
    if (l && c.oiRoles) { c.oiRoles[key] = r === "placed" ? "limit" : r;
      var st = OI_ROLE_STYLE[r === "limit" && window.oiOnBookNow ? "placed" : r];
      try { l.applyOptions({lineStyle: st[0], lineWidth: st[1]}); } catch (e) {} }
    if (c.oiPlaceNames) requestAnimationFrame(c.oiPlaceNames); });
}
//: THE EMA A CHOSEN LIMIT SITS ON, ITS CURVE DRAWN (maquette j6): its points on the Setup's unit, each at a candle the
//: chart holds — none on a frame whose candles it does not share; `points` null takes it away
function oiEmaOn(c) {
  if (c.oiEma) { try { c.removeSeries(c.oiEma); } catch (e) {} c.oiEma = null; }
  var pts = (window.oiEmaNow || []).filter(function (x) { return c.oiBarTimes && c.oiBarTimes[x[0]]; });
  if (pts.length < 2) return;
  c.oiEma = c.addSeries(LightweightCharts.LineSeries, {color: "#c4a0ff", lineWidth: 1, priceLineVisible: false,
    lastValueVisible: false, crosshairMarkerVisible: false, autoscaleInfoProvider: function () { return null; }});
  c.oiEma.setData(pts.map(function (x) { return {time: x[0], value: x[1]}; }));
}
function oiEmaCurve(points) {
  window.oiEmaNow = points || null;
  (window.oiCharts || []).forEach(function (c) { try { oiEmaOn(c); } catch (e) {} });   //: a chart removed by a switch
}
window.oiHeldName = oiHeldName; window.oiEmaCurve = oiEmaCurve; window.oiEmaOn = oiEmaOn;
//: THE INDICATORS (framing 74, lot 2; Vincent, 2026-11-27: « des indicateurs sur le graphique, par exemple l'EMA »): EMA
//: 20, 50 and 200, the periods the ideas' and the market's code cite, chosen under « Indicators » and kept in this
//: browser as the unit is (`oi.ind`; EMA 20 and 50 until a choice). THE PRODUCT'S OWN EMA (`simulation.strategy_ema.ema`,
//: the proposed « EMA n » limits' — TradingView's `ta.ema`): 2 ÷ (n + 1), seeded by the simple mean of the first n
//: closes, its first point at the n-th candle; on the candles the chart holds, none when it holds fewer than n
var OI_EMAS = %(emas)s;
function oiEma(closes, n) {
  if (closes.length < n) return null;
  var a = 2 / (n + 1), v = 0, i;
  for (i = 0; i < n; i++) v += closes[i];
  v = v / n;
  var out = [v];
  for (i = n; i < closes.length; i++) { v = a * closes[i] + (1 - a) * v; out.push(v); }
  return out;
}
//: THE SET SERVED BEFORE FRAMING 106's LOT 3 (`ind`), read into the instances (`chart_indicators`, `oiInds`)
function oiIndShown() {
  var k = oiStoreGet("ind", null); if (Array.isArray(k)) return k.filter(function (n) {
    return OI_EMAS.some(function (e) { return e[0] === n; }); });
  return [20, 50];
}
window.oiEma = oiEma; window.oiIndShown = oiIndShown;
window.oiHeldLine = oiHeldLine; window.oiHeldLines = oiHeldLines; window.oiOnBook = oiOnBook;
//: THE PRICE PROPOSED FOR AN OPEN POSITION'S STOP (framing 84), on every chart of the page beside the stop in force:
//: moved in place while it is dragged; proposed, pending or gone (`price` null), the held lines drawn again with it
//: — A RESTING ORDER'S ENTRY, STOP OR TARGET TOO (`key`, the held line's title; Vincent, 2026-12-01)
window.oiProposal = window.oiProposal || null;
function oiPropose(price, pending, key) {
  var q = window.oiProposal, on = price !== null && price !== undefined && isFinite(+price) && +price > 0;
  key = OI_PROPOSED_COLOUR[key] ? key : "Stop";
  var same = on && q && !!q.pending === !!pending && q.key === key;
  window.oiProposal = on ? {key: key, price: +price, pending: !!pending} : null;
  if (on) window.oiHeldOverride.Proposed = {price: +price}; else delete window.oiHeldOverride.Proposed;
  (window.oiCharts || []).forEach(function (c) {
    if (same && c.oiProp) { try { c.oiProp.applyOptions({price: +price}); } catch (e) {}
      if (c.oiPlaceNames) requestAnimationFrame(c.oiPlaceNames); return; }
    if (c.oiReplan && c.oiP) { try { c.oiReplan(c.oiP); } catch (e) {} } });
}
window.oiPropose = oiPropose;
function oiPlanEntry(price) {
  window.oiPlanEntryAt = price;
  (window.oiCharts || []).forEach(function (c) { var b = c.oiBoxes; if (!b) return;
    if (b[0]) b[0].p0 = price; b[1].p1 = price;
    b.forEach(function (x) { if (x && x.a && x.a.requestUpdate) x.a.requestUpdate(); }); });
  oiHeldLine("Entry", price);
}
window.oiPlanEntry = oiPlanEntry;
//: THE PLAN IN FORCE, MOVED IN PLACE (2026-11-03): every chart of the page replays it; a timeframe switch draws it too
function oiReplan(plan) {
  window.oiPlanP = plan;
  (window.oiCharts || []).forEach(function (c) { if (c.oiReplan) { try { c.oiReplan(Object.assign({}, c.oiP, plan)); } catch (e) {} } });
}
window.oiReplan = oiReplan;
//: ALL THE HISTORY HYPERLIQUID SERVES (Vincent, 2026-11-25: « le chart doit afficher un max d'historique possible »): the
//: 5 000 most recent candles of a unit — asked for more, it answers those (probed on the public info, 2026-11-25); a
//: negative start is refused (422), so a week's read starts at 0. A UNIT READ AHEAD, 400 CANDLES (2026-11-29: 160 drew
//: a unit chosen on fewer than its opening frame, `BAR_PX`, on a desktop — 26 of the minute's weight, not 22)
var OI_CANDLES_ALL = 5000, OI_CANDLES_AHEAD = 400;
function oiCandleStart(end, sec, n) { return Math.max(0, end - sec * 1000 * n); }
//: THE BROWSER'S MINUTE (Hyperliquid: 1 200 per minute per address; `candleSnapshot` weighs 20 plus 1 per 60 candles —
//: 103 for 5 000, 22 for 161): the chart counts what its reads weighed over the last minute, shared by this browser's
//: pages (`oi.candleW`, else this page's own count). A read that may be left out is sent only within its share — the
//: whole history within 700, a read ahead within 400 —, so the account's and the price's reads keep the rest
var OI_CANDLE_SHARE = {all: 700, ahead: 400}, oiCandleOwn = [];
function oiCandleWeight(n) { return 20 + Math.floor((Math.min(n, OI_CANDLES_ALL - 1) + 1) / 60); }
function oiCandleSpend(w, share) {
  var now = Date.now(), log = oiStoreGet("candleW", oiCandleOwn);
  if (!Array.isArray(log)) log = [];
  log = log.filter(function (x) { return x && now - x[0] < 60000 && now >= x[0]; });
  var used = log.reduce(function (a, x) { return a + (+x[1] || 0); }, 0);
  if (share !== undefined && used + w > share) return false;
  log.push([now, w]); oiCandleOwn = log;
  oiStoreSet("candleW", log);
  return true;
}
function oiTimeframes(el, bar, p) {
  //: A TESTNET TRADE'S CHART IS TESTNET'S (2026-10-06, SUI #17: its header, its position
  //: and Hyperliquid's own Testnet screen read 1.2065; Mainnet's candles, 1.1940).
  var MAIN = "https://api.hyperliquid.xyz/info";
  var info = p.net === "test" ? "https://api.hyperliquid-testnet.xyz/info" : MAIN;
  //: KEPT CANDLES TOO SHORT FOR THE 4H WINDOW are read from Hyperliquid, as the other timeframes
  var kept = p.bars.length < %(need)d ? [] : p.bars;
  var chart = null, base = p.net === "test" ? [] : kept;
  //: A NETWORK WITHOUT CANDLES FOR THIS MARKET IS NO CHART (ZEC, 2026-10-16: listed on Testnet, its candles `[]` at
  //: every timeframe — the chart drew its watermark alone): Testnet's answer EMPTY or unread, the chart is Mainnet's —
  //: its kept 4h candles, else Mainnet's read — at every timeframe, its watermark naming Hyperliquid (Mainnet)
  function mainnet() { p = Object.assign({}, p, {net: "main"}); info = MAIN; base = kept; }
  function draw(q) { if (window.oiPlanP) q = Object.assign({}, q, window.oiPlanP);
    //: ANOTHER UNIT AT THE SAME ZOOM, ITS LAST CANDLE WHERE THE LAST ONE WAS (Vincent, 2026-12-09: « à chaque fois que je
    //: passe d'une time frame à une autre, ça saute complètement », as TradingView): the candles in view and the room
    //: after the last one kept from the chart replaced, when it was on its last candles
    if (chart && !q.frame && !q.to) { try { var vr = chart.timeScale().getVisibleLogicalRange(), pn = chart.oiSeries.data().length,
        n1 = (q.bars || []).length, rr = vr ? vr.to - (pn - 1) : -1;
      //: NEVER BEFORE ITS FIRST CANDLE (review of 6f83443b: a young market's 1D squeezed to the right): too few, its own frame
      var f0 = n1 - 1 + rr - (vr ? vr.to - vr.from : 0);
      if (vr && rr >= 0 && n1 && f0 >= 0) q = Object.assign({}, q, {frame: {from: f0, to: n1 - 1 + rr}}); } catch (e) {} }
    var axw = chart ? chart.oiAxisW || 0 : 0;
    if (chart) { window.oiCharts = (window.oiCharts || []).filter(function (x) { return x !== chart; });
      if (chart.oiFontsOff) chart.oiFontsOff(); chart.remove(); }
    //: A CHART WHOSE DRAWING FAILED LEAVES NO FRAME UNDER THE NEXT (a read answering no usable candle threw in the
    //: drawing, its element kept: the next chart drawn under it, off the screen once the chart takes the centre's
    //: height, framing 90, C26)
    [].slice.call(el.children).forEach(function (n) { if (n.classList.contains("tv-lightweight-charts")) n.remove(); });
    chart = el.oiChart = oiDrawChart(el, q, {web: true, bg: q.bg || OI_SURFACE}); chart.oiTfS = q.tf_s || 14400;
    //: THE NEXT UNIT'S SCALE AS WIDE AS THE LAST ONE'S: its last candle where the last one was (« ça saute complètement »)
    if (axw > (chart.oiAxisW || 0)) { chart.oiAxisW = axw; chart.priceScale("right").applyOptions({minimumWidth: axw}); }
    if (p.indicators) { oiCsOn(chart); oiCt(chart); }
    //: SAID ONCE DRAWN (independent review, 2026-11-07): what the page marks on it is marked again, however late
    try { el.dispatchEvent(new Event("oi-drawn")); } catch (e) {}
    //: THE CVD PANE FOLLOWS THE CHART'S TIMEFRAME (2026-10-14): read again from that timeframe's candles
    //: a closed trade's pane ends with its period, as its chart does
    if (p.cvd) oiCvd(document.getElementById("oicvd"), p.cvd.symbol, q.tf || "4H", q.tf_s || 14400, (q.bars || []).length, chart,
                     q.to ? ((q.end || q.to) + (q.tf_s || 14400)) * 1000 : null, p.cvd.coinbase); }
  //: THE SIGNAL'S TIMEFRAME FIRST (Vincent, 2026-10-13: a Daily divergence opens on 1D)
  var first = p.open_tf || "4h";
  //: THE ASSET PAGE'S BAR (framing 106, lot 2, `chart_bar.BAR_JS`): the favourite intervals he kept, the type's icon, the
  //: scale, the ranges, the camera, fullscreen and the countdown — before the first chart is drawn
  if (p.indicators && window.oiBarInit) window.oiBarInit(el, first);
  if ((base.length || p.net !== "test") && first === "4h") draw(p);
  //: THE LAST CANDLE FOLLOWS THE PAGE'S PRICE (2026-10-06): the header and the chart read
  //: the same live mid of the same network, never two prices for one market.
  document.addEventListener("oi-mid", function (e) {
    var v = e.detail.mids[p.coin];
    if (e.detail.net !== (p.net || "main") || v === undefined || !chart || p.to) return;
    var d = chart.oiSeries.data(), k = d[d.length - 1], x = +v, sec = chart.oiTfS || 14400;
    //: A NEW PERIOD OPENS ITS CANDLE (independent review of df7f6d4b: the chart is no longer drawn again each minute) —
    //: a week's candle aside, its start Hyperliquid's own
    var t0 = Math.floor(Date.now() / 1000 / sec) * sec;
    if (k && sec < 604800 && t0 > k.time) chart.oiSeries.update({time: t0, open: x, high: x, low: x, close: x});
    else if (k) chart.oiSeries.update({time: k.time, open: k.open, high: Math.max(k.high, x), low: Math.min(k.low, x), close: x});
    //: THE TYPE'S LAST CANDLE FIRST (Heikin Ashi's recomputed), THEN THE LEGEND THAT SAYS IT (review of #1818)
    if (k) oiCtLast(chart);
    if (k) { chart.oiLiveAt = Date.now(); clearTimeout(chart.oiLiveT); var live = chart; live.oiLiveT = setTimeout(function () {
      if (live.oiLegend && (window.oiCharts || []).indexOf(live) >= 0) live.oiLegend(); }, 30500); }
    if (k && chart.oiLegend) chart.oiLegend();
    if (k && chart.oiIndN) window.oiIndData(chart);
    //: THE LONG / SHORT TOOL'S OPEN PNL FOLLOWS THE PRICE, as TradingView's (review of 6f83443b)
    if (k && window.oiToolText) window.oiToolText();
    //: THE NAMES PLACED AGAIN AS THE PRICE MOVES (independent review of lot 2, second pass: a name kept off the price's
    //: line at the opening, the live price climbing onto it later)
    if (k && chart.oiPlaceNames) requestAnimationFrame(chart.oiPlaceNames);
  });
  //: THE SAME CANDLES DRAWN AGAIN, THE SAME IN VIEW (the time zone changed: the axis weighs its marks at the drawing)
  el.oiRedraw = function () { if (!chart) return; var v = {}, q = chart.oiP;
    (q.bars || []).forEach(function (k) { v[k.time] = k.volume; }); if (chart.oiVol) chart.oiVol.data().forEach(function (k) { v[k.time] = k.value; });
    draw(Object.assign({}, q, {frame: chart.timeScale().getVisibleLogicalRange(), bars: chart.oiSeries.data().map(function (k) {
      return {time: k.time, open: k.open, high: k.high, low: k.low, close: k.close, volume: v[k.time]}; })})); };
  //: THE CANDLES SINCE THE LAST ONE DRAWN, READ AGAIN ON THE SAME CHART (independent review of df7f6d4b): the page
  //: asks it each minute — the unit, the zoom and the plan's lines kept
  el.oiFresh = function () {
    var c = chart, tab = drawnTab;
    if (!c || p.to || !tab) return;
    var d = c.oiSeries.data(), k = d[d.length - 1];
    if (!k) return;
    //: FROM THE CANDLE BEFORE THE LAST (review of 7e47e538): a live tick may have opened the new one — the candle just
    //: closed is read again, its final values in place of its provisional ones
    var from = (d.length > 1 ? d[d.length - 2] : k).time;
    oiCandleSpend(oiCandleWeight(Math.ceil((Date.now() / 1000 - from) / (c.oiTfS || 14400))));
    fetch(info, {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({type: "candleSnapshot", req: {coin: p.coin, interval: tab.dataset.tf, startTime: from * 1000, endTime: Date.now()}})})
      .then(function (r) { return r.json(); })
      .then(function (cs) {
        if (!Array.isArray(cs) || c !== chart || tab !== drawnTab) return;
        var got = cs.map(function (q) { return {time: Math.floor(q.t / 1000), open: +q.o, high: +q.h, low: +q.l, close: +q.c,
                                                v: q.v === undefined ? undefined : +q.v}; })
                    .filter(function (q) { return q.time >= from; });
        if (!got.length) return;
        var dd = c.oiSeries.data(), last = dd[dd.length - 1];
        function vol(q) { return {time: q.time, value: q.v, color: c.oiIndN && window.oiVolCol ? window.oiVolCol(q.close >= q.open)
          : q.close >= q.open ? "rgba(61,214,140,.45)" : "rgba(240,97,109,.45)"}; }
        if (got[0].time < last.time) {
          //: A CANDLE BEFORE THE LAST REWRITTEN: the series set again with it, the zoom kept
          var ts = c.timeScale(), zoom = ts.getVisibleLogicalRange(), by = {};
          got.forEach(function (q) { by[q.time] = q; });
          var bars = dd.map(function (x) { var q = by[x.time]; return q ? {time: q.time, open: q.open, high: q.high, low: q.low, close: q.close} : x; });
          got.forEach(function (q) { if (q.time > last.time) bars.push({time: q.time, open: q.open, high: q.high, low: q.low, close: q.close}); });
          c.oiSeries.setData(bars);
          //: EVERY VOLUME READ, set again with the prices (review of aae5a2a4: the volume of a candle a live tick had
          //: opened was never inserted)
          if (c.oiVol) {
            var vb = {};
            c.oiVol.data().forEach(function (x) { vb[x.time] = x; });
            got.forEach(function (q) { if (q.v !== undefined) vb[q.time] = vol(q); });
            c.oiVol.setData(Object.keys(vb).map(Number).sort(function (a, b) { return a - b; }).map(function (t) { return vb[t]; }));
          }
          if (zoom) ts.setVisibleLogicalRange(zoom);
        } else {
          got.forEach(function (q) {
            c.oiSeries.update({time: q.time, open: q.open, high: q.high, low: q.low, close: q.close});
            if (c.oiVol && q.v !== undefined) c.oiVol.update(vol(q)); });
        }
        if (c.oiLegend) c.oiLegend();
        if (c.oiIndN) window.oiIndData(c);
        if (p.indicators) oiCt(c); })
      .catch(function () {});
  };
  //: THE BAR'S BUTTONS READ WHEN USED: its favourites change while the page lives (framing 106, lot 2)
  var done4h = false;
  //: THE TAB SAYS THE UNIT DRAWN (independent review, 2026-10-20): a unit whose read failed never stays selected over
  //: another unit's candles — the selection goes back to the one shown
  //: AN INTERVAL'S BUTTON, ADDED TO THE ASSET PAGE'S BAR WHEN IT IS NO FAVOURITE (`oiTfButton`, review of #1818)
  function tab(tf) { return (window.oiTfButton && window.oiTfButton(tf)) || bar.querySelector('[data-tf="' + tf + '"]'); }
  var drawnTab = bar.querySelector('[data-tf="4h"]');
  function back(b) { b.classList.remove("on"); if (drawnTab && !drawnTab.isConnected) drawnTab = tab(drawnTab.dataset.tf) || drawnTab;
    if (drawnTab) { drawnTab.classList.add("on"); if (window.oiTfMark) window.oiTfMark(drawnTab.dataset.tf); } }
  //: EACH UNIT'S CANDLES READ ONCE (Vincent's test, 2026-11-06: « le chart met plusieurs secondes à se mettre à jour
  //: quand on change de timeframe »): a unit read is drawn again at once, the minute's read bringing it up to date —
  //: `{tf: {info, at, bars}}`, its network's
  var CS = {};
  function bars_of(cs) { return cs.map(function (k) { return {time: Math.floor(k.t / 1000), open: +k.o, high: +k.h, low: +k.l, close: +k.c, volume: +k.v}; }); }
  //: THE LATEST SENT IS KEPT (Codex's adversarial review of fad88452: an obsolete answer replaced the newer candles
  //: kept, and the unit chosen once more drew them): each unit's candles as of the read sent last
  //: A UNIT'S WHOLE HISTORY (`all`) NEVER REPLACED BY ITS 160 CANDLES READ AHEAD, whatever their order: the minute's read
  //: brings it up to date
  function keep(tf, sent, at, bars, all) { var k = CS[tf];
    if (!k || k.info !== sent || (all && !k.all) || (!all === !k.all && k.at <= at)) CS[tf] = {info: sent, at: at, bars: bars, all: !!all}; }
  function read(tf, sec, all) {
    //: KEPT AS THE NETWORK IT WAS SENT TO (Codex's adversarial review of 16a1aba0): a Testnet answer coming after the
    //: switch never answers for Mainnet
    var end = Date.now(), sent = info;
    return fetch(sent, {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({type: "candleSnapshot", req: {coin: p.coin, interval: tf,
        startTime: oiCandleStart(end, sec, all ? OI_CANDLES_ALL : OI_CANDLES_AHEAD), endTime: end}})})
      .then(function (r) { return r.json(); })
      .then(function (cs) { if (!Array.isArray(cs) || !cs.length) throw "no candles"; var bs = bars_of(cs);
        keep(tf, sent, end, bs, all); return bs; });
  }
  //: THE OTHER UNITS READ ONCE THE PAGE SHOWS, one after the other — never on a closed trade's chart, framed on its period;
  //: 160 candles each, never the unit chosen (its whole history is read), none past the chart's share of the minute nor
  //: while Hyperliquid holds this page's reads (a 429, `oiReadHold`)
  function ahead() {
    if (p.to) return;
    var todo = [].slice.call(bar.querySelectorAll("button[data-tf]"));
    (function next() { var b = todo.shift(); if (!b) return;
      if ((b.dataset.tf === "4h" && base.length) || CS[b.dataset.tf] || b.classList.contains("on")) return next();
      if ((window.oiReadHold && window.oiReadHold() > 0)
          || !oiCandleSpend(oiCandleWeight(OI_CANDLES_AHEAD), OI_CANDLE_SHARE.ahead)) return;
      read(b.dataset.tf, +b.dataset.s, false).catch(function () {}).then(function () { setTimeout(next, 150); }); })();
  }
  //: THE CHART WIDENED, THE SAME CANDLES IN VIEW: its visible range moved by the candles added before the first drawn
  function widened(c, bars) {
    var d = c.oiSeries.data(), r = c.timeScale().getVisibleLogicalRange(), i = 0;
    if (!d.length || !r) return null;
    while (i < bars.length && bars[i].time < d[0].time) i++;
    return {from: r.from + i, to: r.to + i};
  }
  //: A UNIT READ AHEAD, CHOSEN: drawn at once from its 160 candles, then its whole history read and drawn in their place —
  //: for the choice that asked it, on the network it was sent to, on the chart still shown; past the chart's share of
  //: the minute, or the read failed, its 160 candles brought up to date as before
  function whole(b, my) {
    var tf = b.dataset.tf, sec = +b.dataset.s, c = chart, net = p.net;
    function stays() { return my === gen && c && c === chart && drawnTab === b && net === p.net; }
    function fresh() { if (stays() && el.oiFresh) el.oiFresh(); }
    if (!oiCandleSpend(oiCandleWeight(OI_CANDLES_ALL), OI_CANDLE_SHARE.all)) return fresh();
    read(tf, sec, true).then(function (bs) {
      if (stays()) draw(Object.assign({}, p, {tf: oiTfWord(b), tf_s: sec, bars: bs, frame: widened(c, bs)})); }, fresh)
      .catch(function () {});
  }
  setTimeout(ahead, 1200);
  //: THE UNIT IS THE USER'S, WHATEVER THE ORDER ITS READS COME BACK IN (issue #1345, the nightly's state: `kept '4h'`,
  //: `15m:off`): the chart's own steps — its first unit, a refused Testnet read read again on Mainnet — draw without a
  //: click, so that no listener takes them for a choice; a read is judged on the network it was sent to; a read that
  //: comes back once another unit is chosen — candles or refusal — never replaces it
  //: EACH CHOICE ITS OWN (Codex's adversarial review of a80645c4: 1H, 1D, 1H again — the first 1H's late refusal put 1D
  //: back and the second 1H was dropped): a read answers only for the choice that sent it, the latest
  var gen = 0;
  //: TESTNET'S CHART RETIRED AT THE SWITCH (Codex's adversarial review of 16a1aba0): never left under Mainnet's minute
  //: refresh and prices while Mainnet's candles are read — nor for ever if Mainnet does not answer
  function retire() { if (!chart) return;
    window.oiCharts = (window.oiCharts || []).filter(function (x) { return x !== chart; });
    if (chart.oiFontsOff) chart.oiFontsOff(); chart.remove(); chart = el.oiChart = null; }
  function pick(b) {
      var my = ++gen;
      bar.querySelectorAll("button").forEach(function (x) { x.classList.toggle("on", x === b); });
      if (window.oiTfMark) window.oiTfMark(b.dataset.tf);
      var tf = b.dataset.tf, sec = +b.dataset.s;
      if (tf === "4h" && base.length) { drawnTab = b; draw(Object.assign({}, p, {bars: base, tf: "4H", tf_s: 14400})); complete(); return; }
      //: KEPT CANDLES DRAWN AT ONCE, HOWEVER OLD (Vincent, 2026-12-09: « il faut quand même attendre 3, 4 secondes »):
      //: past five minutes they were read again whole before being drawn; now drawn first, then read whole and drawn
      //: again at the same zoom, the candle forming where the last kept one was — never merged into the old ones (review
      //: of 6f83443b: a live tick during the minute's read left the candles between them out)
      var hit = !p.to && CS[tf];
      if (hit && hit.info === info) {
        drawnTab = b; draw(Object.assign({}, p, {tf: oiTfWord(b), tf_s: sec, bars: hit.bars, frame: null}));
        if (Date.now() - hit.at < 300000) { if (!hit.all) whole(b, my); else if (el.oiFresh) el.oiFresh(); return; }
      }
      //: THE UNIT DRAWN READS ALL ITS HISTORY (2026-11-25), within the chart's share of the minute — else 160 candles
      var all = !p.to && oiCandleSpend(oiCandleWeight(OI_CANDLES_ALL), OI_CANDLE_SHARE.all);
      if (!all) oiCandleSpend(oiCandleWeight(OI_CANDLES_AHEAD));
      var end = Date.now(), start = p.to ? end - sec * 1000 * 160 : oiCandleStart(end, sec, all ? OI_CANDLES_ALL : OI_CANDLES_AHEAD),
          last = null;
      //: A CLOSED CHART OPENS ON ITS PERIOD (2026-10-08, AVAX #25): sixteen candles before
      //: its start, none after the candle of its end — never up to now, never the 4h frame
      if (p.to && p.end) { last = Math.floor(p.end / sec) * sec; start = (p.from - 16 * sec) * 1000; end = (last + sec) * 1000; }
      var sent = info, sentNet = p.net;
      fetch(sent, {method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({type: "candleSnapshot", req: {coin: p.coin, interval: tf, startTime: start, endTime: end}})})
        .then(function (r) { return r.json(); })
        .then(function (cs) {
          if (!Array.isArray(cs) || !cs.length) throw "no candles";
          var bars = bars_of(cs).filter(function (k) { return last === null || k.time <= last; });
          if (last === null) keep(tf, sent, end, bars, all);
          if (my !== gen || sentNet !== p.net) return;
          var q = {tf: oiTfWord(b), tf_s: sec, bars: bars};
          if (last !== null) { q.frame = {from: -1, to: bars.length + 1}; } else { q.frame = null; }
          drawnTab = b;
          draw(Object.assign({}, p, q)); })
        .catch(function () {
          //: A REFUSED TESTNET READ MAKES THE WHOLE CHART MAINNET'S, AT ONCE (Codex's adversarial review of 781223a9: a
          //: late refusal left Testnet's candles under Mainnet's minute): the unit shown read again on Mainnet; any
          //: Testnet answer after that is dropped
          if (sentNet === "test") {
            if (p.net === "test") { mainnet(); retire(); var shown = bar.querySelector("button.on"); if (shown) pick(shown); }
            return;
          }
          if (my !== gen) return;
          b.classList.add("off"); oiNotAvailable(el, b);
          //: NOTHING DRAWN (Testnet's chart retired), the page's own 4H drawn — its tab said (Codex's adversarial review
          //: of cc6e1673: 1D on over 4H candles, the minute's refresh reading 1D into them)
          if (!chart) drawnTab = tab("4h");
          back(b);
          if (!chart) draw(p); });
  }
  bar.addEventListener("click", function (e) { var b = e.target.closest && e.target.closest("button[data-tf]");
    if (b && bar.contains(b)) pick(b); });
  el.oiPick = pick;
  //: A MARKET WHOSE CANDLES ARE NOT KEPT reads its 4h ones from Hyperliquid, here.
  if (!base.length || first !== "4h") { pick(tab(first)); return; }
  complete();
  //: THE CANDLES SINCE THE LAST KEPT ONE, read once the kept 4h candles are drawn (2026-10-05: the price line showed the
  //: detection's last close while the page's price was live) — not on a closed trade's chart, framed on its own period.
  //: AND ALL THE 4H HISTORY BEFORE THEM (2026-11-25), within the chart's share of the minute: the kept candles replaced
  //: by Hyperliquid's from the first it serves — at the page's opening on 4H, or when 4H is first chosen (Codex's review
  //: of f7d5f5d4); drawn framed on the recent candles, the candle now in view
  function complete() {
    if (done4h || p.to || !base.length) return;
    done4h = true;
    var last = base[base.length - 1].time * 1000, now = Date.now(),
        wide = oiCandleSpend(oiCandleWeight(OI_CANDLES_ALL), OI_CANDLE_SHARE.all),
        from = wide ? oiCandleStart(now, 14400, OI_CANDLES_ALL) : last;
    if (!wide) oiCandleSpend(oiCandleWeight(Math.ceil((now - last) / 14400000)));
    fetch(info, {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({type: "candleSnapshot", req: {coin: p.coin, interval: "4h", startTime: from, endTime: now}})})
      .then(function (r) { return r.json(); })
      .then(function (cs) {
        var fresh = cs.map(function (k) { return {time: Math.floor(k.t / 1000), open: +k.o, high: +k.h, low: +k.l, close: +k.c, volume: +k.v}; })
                      .filter(function (k) { return k.time * 1000 >= from; });
        if (!fresh.length) return;
        var cut = Math.min(last, fresh[0].time * 1000);
        base = base.filter(function (k) { return k.time * 1000 < cut; }).concat(fresh);
        if (bar.querySelector("button.on").dataset.tf === "4h") draw(Object.assign({}, p, {bars: base, tf: "4H", tf_s: 14400}));
      }).catch(function () {});
  }
}
""".replace("%(need)d", str(FRAMES[14400] + 10)).replace(
    "%(emas)s", "[" + ", ".join(f'[{n}, "{c}"]' for n, c in EMA_COLOURS.items()) + "]")


def _json(p: dict) -> str:
    return json.dumps(p, separators=(",", ":")).replace("</", "<\\/")


def script(element_id: str, p: dict, *, then: str = "") -> str:
    """One `<script>` that draws `p` into the element `element_id`: the
    library inlined (no external host), then the drawing, then `then`."""
    return ("<script>" + VENDOR.read_text(encoding="utf-8") + DRAW_JS
            + f'oiDrawChart(document.getElementById("{element_id}"),{_json(p)});{then}</script>')


def web_script(element_id: str, bar_id: str, p: dict, *, library_src: "str | None" = None) -> str:
    """The plan page's chart with its timeframe switch (`TIMEFRAMES`). With
    `library_src`, the library is one file the site serves (`LIBRARY_FILE`),
    read once by the browser for every market page, not inlined in each."""
    call = (f'oiTimeframes(document.getElementById("{element_id}"),'
            f'document.getElementById("{bar_id}"),{_json(p)});</script>')
    if library_src:
        return f'<script src="{library_src}"></script><script>' + call
    return "<script>" + VENDOR.read_text(encoding="utf-8") + DRAW_JS + CVD_JS + SWITCH_JS + _ind_js() + call


def _ind_js() -> str:
    """The indicators of framing 88, lot 3 (`chart_indicators.IND_JS`), each line's indentation left out: bytes every
    asset page loads (`tests/test_asset_page_load_budget.py`) — then lot 4's Long / Short Position tool
    (`chart_position_tool.TOOL_JS`), which runs only once chosen. THEIR WHOLE-LINE COMMENTS LEFT OUT TOO (lot 5: 8 KB the
    browser never runs; no template literal in either, so a line starting with `//` is always a comment). Then the asset
    page's chart bar of framing 106, lot 2 (`chart_bar.BAR_JS`), its order tags of lot 6b (`chart_tags.TAGS_JS`) and the
    settings he kept, lot 4 (`chart_tools.KEPT_JS`), its dialog and the drawing tools (`tools()`, run on their first use), the same way."""
    from .chart_bar import BAR_JS
    from .chart_indicators import IND_JS, LV_JS, SET_JS
    from .chart_position_tool import TOOL_JS
    from .chart_tags import TAGS_JS
    from .chart_tools import KEPT_JS, tools
    return "\n".join(x.strip() for x in (IND_JS + SET_JS + LV_JS + TOOL_JS + BAR_JS + TAGS_JS + KEPT_JS + tools()).splitlines()
                     if x.strip() and not x.strip().startswith("//")) + "\n"


def library() -> str:
    """`LIBRARY_FILE`: the library, then the drawing and the timeframe switch — ours without its lines of comment: the
    browser was sent 47 KB of them (2026-12-22; the page's weight, `tests/test_asset_page_load_budget.py`)."""
    return VENDOR.read_text(encoding="utf-8") + shipped(DRAW_JS + CVD_JS + SWITCH_JS + _ind_js())


def shipped(js: str) -> str:
    """Our script without the lines that are only a comment; no string of ours runs over several lines."""
    return "\n".join(x for x in js.split("\n") if not x.lstrip().startswith("//"))


#: The library as the site serves it to the market pages.
LIBRARY_FILE = "lwc.js"


def switch_bar_of(bar_id: str, buttons: str) -> str:
    """The switch's container with its own buttons (the asset page's favourite intervals, `market_page.tv_bar`)."""
    return f'<div class="tfbar" id="{bar_id}">{buttons}</div>'


def switch_bar(bar_id: str) -> str:
    return (f'<div class="tfbar" id="{bar_id}">'
            + "".join(f'<button type="button" data-tf="{tf}" data-s="{sec}"'
                      f'{" class=\"on\"" if tf == "4h" else ""}>{label}</button>'
                      for label, tf, sec in TIMEFRAMES) + "</div>")


def standalone_html(p: dict) -> str:
    #: THE NAMED LEVELS IN THE CHART'S OWN TYPEFACE (2026-10-18: drawn in the browser's serif default otherwise)
    return ('<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;'
            'background:#0b0e13;font-family:-apple-system,BlinkMacSystemFont,"Trebuchet MS",Roboto,Ubuntu,sans-serif}'
            '#c{position:absolute;inset:0}</style></head><body><div id="c">'
            '</div>' + script("c", p, then="window.__drawn=true;") + "</body></html>")


# -- the card's picture ------------------------------------------------------------------

#: Telegram shows a 3:2 picture well inline; drawn at twice its size, crisp.
PICTURE = (540, 360, 2)


def render_png(p: dict, path, *, size=PICTURE) -> Path:
    """The chart as a PNG at `path`, through a headless Chromium (Playwright,
    the browser it installed). Raises on any failure: no picture is ever a
    blank or partial one."""
    from playwright.sync_api import sync_playwright
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    width, height, scale = size
    tmp = path.with_name(path.name + ".tmp.png")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": width, "height": height},
                                    device_scale_factor=scale)
            page.set_content(standalone_html(p))
            page.wait_for_function("window.__drawn === true", timeout=20000)
            #: the named levels are placed once the chart has its scale (`oiNamed`)
            page.wait_for_timeout(500 if (p.get("trigger") or {}).get("named") else 200)
            page.screenshot(path=str(tmp))
        finally:
            browser.close()
    os.replace(tmp, path)
    return path


def picture_path(root, plan_id: str) -> Path:
    """Where the card's pre-trade picture of a plan is kept."""
    return Path(root) / CHARTS_DIR / f"{plan_id}-pre.png"


def _awaiting_a_decision(f: dict) -> bool:
    w = f.get("entry_window")
    return (f.get("status") == "active" and f.get("target") is not None and w is not None
            and w["state"] in ("waiting", "triggered")
            and f["execution"]["state"] == "not entered")


def _fiches(root, now_ms: int) -> list:
    """EVERY CARD'S FICHE (Vincent, 2026-10-15: « Les charts ne s'affichent plus avec les cards de trade sur
    Telegram »): since Momentum recommends through the common path (2026-10-11), a card is a recommendation's —
    read in the plan shape its trade page reads (`recommendations.as_fiche`) — beside the former plans kept to
    their end. One rule for all strategies: the same `_awaiting_a_decision`, the same picture."""
    from openinterests.ideas import recommendations as recs
    from openinterests.orders.record import Store
    return list(Store(root).all()) + [recs.as_fiche(r, events=recs.events_of(root, r["id"]), now_ms=now_ms)
                                      for r in recs.read(root) if r.get("status") == "open"]


#: THE CARD'S PICTURE AT THE SIGNAL'S TIMEFRAME, WIDE ENOUGH TO READ ITS CONTEXT (Vincent, 2026-10-16: « élargir le
#: cadrage … au timeframe du signal »): 150 4h candles (25 days), 120 Daily ones (four months) — its label, its
#: seconds, its candles' period. A 1H ENTRY (timeframe mandate): 150 1h candles (six days and a quarter), kept by the
#: engine at each pass (`engine.keep_entry_candles`) — none kept, the 4h picture as before.
CARD_FRAMES = {"4h": 150, "1d": 120, "1h": 150}
CARD_TF = {"4h": ("4H", 14400, H4_MS), "1d": ("1D", 86400, 86_400_000), "1h": ("1H", 3600, 3_600_000)}


def card_timeframe(f: dict) -> str:
    """« 1d » for a recommendation whose signal candle is a Daily one, « 1h » for a 1H entry, « 4h » otherwise."""
    trig = (f.get("rec_signal") or {}).get("trigger") or {}
    return {"Daily": "1d", "1h": "1h"}.get(trig.get("timeframe"), "4h")


def card_candles(root, f: dict, *, now_ms: int) -> tuple:
    """`(timeframe, closed candles)` of the card's picture: a Daily signal's Daily candles as the engine's Daily cache
    keeps them (`strategies.daily_cache`) — none kept, its 4h ones as before —, every other its kept 4h candles."""
    if card_timeframe(f) == "1d":
        rows = [k for k in load_daily(root, f["instrument"]) if k["t"] + CARD_TF["1d"][2] <= now_ms]
        if rows:
            return "1d", rows
    if card_timeframe(f) == "1h":
        rows = [k for k in load_candles(root, f["instrument"], "1h") if k["t"] + CARD_TF["1h"][2] <= now_ms]
        if rows:
            return "1h", rows
    return "4h", [k for k in load_candles(root, f["instrument"]) if k["t"] + H4_MS <= now_ms]


def load_daily(root, coin: str) -> list:
    """The market's Daily candles as the engine's Daily cache keeps them (`strategies.daily_cache`, its rows
    `[t, o, h, l, c, v]`), oldest first; [] when none is kept or the file is unreadable — never a read. Read here,
    not through that package: no order path imports it (`tests/test_strategies_guard.py`)."""
    try:
        doc = json.loads(gzip.decompress((Path(root) / DAILY_DIR / f"{_safe(coin)}.json.gz").read_bytes()))
        if doc["coin"] != coin:
            return []
        return [{"t": int(r[0]), "o": Decimal(r[1]), "h": Decimal(r[2]), "l": Decimal(r[3]), "c": Decimal(r[4])}
                for r in doc["rows"]]
    except (OSError, ValueError, KeyError, TypeError, IndexError, ArithmeticError):
        return []


def volatility_1d(root, coin: str, *, now_ms: int) -> "Decimal | None":
    """THE ASSET'S DAILY VOLATILITY FOR THE ORDER SIZE (Portfolio mandate §1.6, §0ter decision 1): ATR 14 (Wilder)
    over the last close, as a fraction, on the kept Mainnet Daily candles (`load_daily`) closed by `now_ms` — a
    forming day never enters. THE LAST EXPECTED CLOSED DAILY CANDLE OR NOTHING (Vincent, 2026-11-09: a value is
    better absent than stale): the one closing at the latest 00:00 UTC must be kept (`candles.require_last_daily`,
    the detection's own rule), else None — as without 50 closed candles, or with a missing or unreadable file.
    Read from the kept file alone: no Hyperliquid read."""
    candles = [k for k in load_daily(root, coin) if k["t"] + INTERVAL_MS["1d"] <= now_ms]
    try:
        require_last_daily(candles, now_ms=now_ms)
    except NotServed:
        return None
    pct = atr_pct_last(candles, 14)
    return None if pct is None else pct / HUNDRED


def card_payload(f: dict, candles: list, *, now_ms: int, tf: str = "4h") -> dict:
    """THE CARD'S PICTURE of a fiche: the chart before the trade (`payload`) on `tf`'s candles, framed on
    `CARD_FRAMES`, a recommendation's A·B·C read from the trigger the engine recorded, as its trade page draws them;
    the worst entry's line named by its side (Vincent, 2026-10-15): « Entry ≤ » on a long, « Entry ≥ » on a short —
    every strategy alike."""
    label, seconds, step = CARD_TF[tf]
    p = payload(f, candles, mode="pre", until_ms=now_ms, step_ms=step)
    p.update(tf=label, tf_s=seconds, shown=CARD_FRAMES[tf])
    short = f.get("direction") == "short"
    if f.get("rec_signal") is not None:
        trig = trigger_payload(f["rec_signal"].get("trigger"), short=short)
        p["abc"] = (trig or {}).get("abc") or p["abc"]
        #: A 1H ENTRY ON A DAILY CONFIGURATION (Vincent, 2026-10-18: « nommer B, C et le déclencheur comme sur la
        #: page »): its letters on their own unit alone, its B, C and trigger level named in the picture
        if (trig or {}).get("named"):
            p.update(abc_tf_s=trig.get("abc_tf_s"), trigger={"named": trig["named"]})
    p["limit_label"] = "Entry ≥" if short else "Entry ≤"
    order = f.get("limit_order") or (f.get("wait") or {}).get("order")
    if order:
        #: A LIMIT IS AN ORDER, NAMED « LIMIT » AT ITS OWN PRICE (the four journeys' review, 2026-10-29): never the
        #: immediate entry's worst price, never drawn like it
        p.update(limit=float(order["price"]), limit_role="limit",
                 limit_label=f"Limit · {order['level']['words']}" if order.get("chosen") else "Limit")
    return p


#: THE PICTURES' UNIT, and how long a card waits for it (Vincent, 2026-10-15: a card opened as soon as its list
#: arrived left as text — the pictures are drawn after the engine, without waiting)
PICTURES_UNIT = "openinterests-momentum-charts.service"
DRAW_WAIT_S = 60


def draw_now(*, run=None, timeout_s: int = DRAW_WAIT_S) -> None:
    """THE MISSING PICTURES, DRAWN NOW, for a card about to leave without its own: `systemctl start` of the
    pictures' unit — it joins a run already going, or starts one; systemd runs one at a time — waited for
    `timeout_s` at most. Chromium stays in that unit's memory bound (600M), never in the caller's. Raises
    when the run fails or outlasts the bound: the card then leaves as text."""
    import subprocess
    (run or subprocess.run)(["systemctl", "start", PICTURES_UNIT], check=True, timeout=timeout_s,
                            capture_output=True)


class CardDrawer:
    """THE WAIT FOR A CARD'S CHART, OFF THE PRESSES' PATH (Vincent, 2026-10-15: « waiting for a card's chart must
    not hold the other presses »). One worker thread, one card at a time: it draws (`draw`, bounded by its own
    timeout — `draw_now`'s DRAW_WAIT_S), WITHOUT the presses' lock, then runs the card's sending UNDER that lock
    — the decision state keeps its single writer. Like the web's thread, it lives here, outside L4."""

    def __init__(self, draw, lock):
        import queue
        self._draw, self._lock = draw, lock
        self._jobs = queue.Queue()
        self._thread = None

    def defer(self, then) -> None:
        """`then(why)` runs under the lock once the drawing ended — `why` None, or why it failed —, both IN THE
        CONTEXT IT WAS DEFERRED FROM: the account whose card it is (plan A2, lot L2), never the worker's none."""
        import threading
        from openinterests.account.files import carried
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="card-drawer", daemon=True)
            self._thread.start()
        self._jobs.put((carried(self._card), then))

    def _card(self, then) -> None:
        why = None
        try:
            self._draw()
        except Exception as exc:                        # noqa: BLE001 — said by the card's sending
            why = f"{type(exc).__name__}: {exc}"[:200]
        with self._lock:
            then(why)

    def _run(self) -> None:
        import logging
        while True:
            card, then = self._jobs.get()
            try:
                card(then)
            except Exception as exc:                    # noqa: BLE001 — the worker never dies on one card
                logging.getLogger("openinterests.approval").error("a card after its drawing: %s: %s",
                                                                  type(exc).__name__, exc)
            finally:
                self._jobs.task_done()

    def join(self) -> None:
        """Every card deferred so far sent (or given up)."""
        self._jobs.join()


#: THE PICTURES' RUN, RECORDED AT ITS END whatever its outcome (Vincent, 2026-10-16: the list leaves after its cards'
#: pictures): the fiches it saw — drawn, kept, failed or skipped, each settled for its list
RUN = "run.json"


def last_run(root) -> "dict | None":
    """The last pictures' run that ended: `{at_ms, ended_ms, seen}`, or None (none recorded, or unreadable)."""
    try:
        doc = json.loads((Path(root) / CHARTS_DIR / RUN).read_text())
        return {"at_ms": int(doc["at_ms"]), "ended_ms": int(doc.get("ended_ms", doc["at_ms"])),
                "seen": [str(x) for x in doc["seen"]]}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def pictures_settled(root, plan_ids) -> bool:
    """Every one of `plan_ids` has its picture, or a pictures' run that saw it has ended — a failed picture is
    settled too: its card says its text."""
    seen = set((last_run(root) or {}).get("seen") or ())
    return all(i in seen or picture_path(root, i).exists() for i in plan_ids)


class PicturesUnit:
    """THE PICTURES' UNIT AS THE NOTIFIER SEES IT (review of #991): whether a run is going, and a run asked without
    waiting — systemd runs one at a time. Never raises on `active`: unknown is « not going »."""

    def __init__(self, run=None):
        import subprocess
        self._run = run or subprocess.run

    def active(self) -> bool:
        try:
            r = self._run(["systemctl", "is-active", PICTURES_UNIT], capture_output=True, text=True, timeout=10)
            return (r.stdout or "").strip() in ("active", "activating", "reloading")
        except Exception:                               # noqa: BLE001 — unknown: a request merges into a run anyway
            return False

    def start(self) -> None:
        self._run(["systemctl", "start", "--no-block", PICTURES_UNIT], check=True, timeout=10, capture_output=True)


def refresh_pictures(root, *, now_ms: int, render=render_png, clock=None) -> dict:
    """The card's picture of every plan or recommendation still awaiting a
    decision, from the candles closed by `now_ms` — redrawn when a newer 4h
    candle has closed, removed once it no longer awaits one. A picture that
    fails is named, and the card falls back to its text. The run's end is
    recorded (`RUN`), even when it fails — reading the fiches included."""
    import time
    fiches = []
    try:
        fiches = _fiches(root, now_ms)
        return _refresh(root, fiches, now_ms=now_ms, render=render)
    finally:
        try:
            folder = Path(root) / CHARTS_DIR
            folder.mkdir(parents=True, exist_ok=True)
            tmp = folder / (RUN + ".tmp")
            tmp.write_text(json.dumps({"at_ms": now_ms, "ended_ms": int((clock or time.time)() * 1000),
                                       "seen": sorted(f["plan_id"] for f in fiches)}))
            os.replace(tmp, folder / RUN)
        except OSError:                                 # unrecorded: a list waits its bound, never more
            pass


def _refresh(root, fiches, *, now_ms: int, render) -> dict:
    folder = Path(root) / CHARTS_DIR
    out = {"rendered": [], "kept": [], "removed": [], "skipped": [], "failed": {}}
    wanted = set()
    for f in fiches:
        if not _awaiting_a_decision(f):
            continue
        tf, candles = card_candles(root, f, now_ms=now_ms)
        if not candles:
            #: A plan issued before the candles were kept: its card keeps its text.
            out["skipped"].append(f["plan_id"])
            continue
        wanted.add(f["plan_id"])
        png, meta = picture_path(root, f["plan_id"]), folder / f"{f['plan_id']}-pre.json"
        close = candles[-1]["t"] + CARD_TF[tf][2]
        try:
            #: kept only for the same last candle AND the same frame: a picture drawn before 2026-10-16 is redrawn
            done = json.loads(meta.read_text())
            if png.exists() and done["close_ms"] == close and (done.get("tf"), done.get("shown")) == (tf, CARD_FRAMES[tf]):
                out["kept"].append(f["plan_id"])
                continue
        except (OSError, ValueError, KeyError):
            pass
        try:
            folder.mkdir(parents=True, exist_ok=True)
            render(card_payload(f, candles, now_ms=now_ms, tf=tf), png)
            meta.write_text(json.dumps({"close_ms": close, "rendered_ms": now_ms, "tf": tf, "shown": CARD_FRAMES[tf]}))
            out["rendered"].append(f["plan_id"])
        except Exception as exc:                        # noqa: BLE001
            out["failed"][f["plan_id"]] = f"{type(exc).__name__}: {exc}"[:200]
    if folder.exists():
        for old in folder.glob("*-pre.png"):
            pid = old.name[:-len("-pre.png")]
            if pid not in wanted:
                old.unlink()
                old.with_name(f"{pid}-pre.json").unlink(missing_ok=True)
                out["removed"].append(pid)
    return out
