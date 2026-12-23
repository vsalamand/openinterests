"""THE CHART'S INDICATORS OF FRAMING 88, LOT 3 (the asset page for deciding a trade; the mock-ups Vincent validated on
2026-12-07, planche v20): Volume profile visible range, Session volume profile, TPO, Key levels and the Relative
Strength Index, each under « Indicators », off by default, each with its legend line (show / hide, settings, remove).

TradingView's standard (« inspire-toi de TradingView, Kiyotaka notamment. Ne réinvente pas la roue »):
- A PROFILE is computed on a finer unit than the chart's: the finest Hyperliquid serves whose candles, from the range's
  start to now, stay under 5,000 (Hyperliquid serves the 5,000 most recent of each unit). 24 rows; each fine candle's
  volume spread evenly between its low and its high, Up when it closes at or over its open; the POC the fullest row, the
  value area grown from it, row by row towards the fuller side, until it holds 70 % of the volume.
- THE TPO counts the blocks (A to Z, then a to v) that traded at each row (framing 88, C7, the mock-ups v8c, TradingView's
  TPO inputs): a session of one week from Monday 00:00 UTC on a chart of 4h and over, else of one UTC day; a block the
  chart's unit, 30 minutes at least; Row size Auto, TradingView's: the range of the chart's last 300 bars over 80 rows,
  in whole ticks (the price's last decimal). The Session volume profile has the same session and Row size.
- KEY LEVELS: the previous day's, week's and month's highs and lows (PDH, PDL, PWH, PWL, PMH, PML) from the key-level
  matrix (`levels.key_levels`, served by `/api/strategies/assisted`), nothing else (framing 88, C23: no POC, VAH nor VAL,
  which the volume profile draws itself when shown); two within 0.3 % of the Mark one level, its names joined, its line
  thicker (confluence).
- RSI 14 on closes (Wilder), in its own pane under the chart, the 30 to 70 band filled, 70, 50 and 30 dashed.

A4 (framing 88, §6 bis): a profile reads the very candles' source the chart shows (the same network, the same path,
`c.oiNet`); the candle still forming is left out; a read that is empty or refused says « Not available », one that does
not reach the range's start says the range it covers (« From 3 Dec 14:05 ») — never a profile presented as complete.

LOT 5 (the mock-ups v9b, validated on 2026-12-08), THE PANES OF MARKET DATA'S TILES: Open Interest (Hyperliquid's, per
candle, `/api/asset/series`), CVD Perps and CVD Spot (Binance's klines, the cumulative from the first candle in view, the
legend the candle's delta first), Funding (the hourly rate on 15m and 1h, the mean of the hours on 4h, D and W) — each a
pane of the one chart, opened from Indicators or its tile; one at a time on a phone.

NOTHING OFF COSTS (framing 88, §9, Vincent's constraint « ultra rapide »): no read and no computation for an indicator
that is off; the chart attaches nothing while none is on. The code rides in the chart's library (`chart.library`),
which every asset page already loads."""
from __future__ import annotations

ROWS = 24
#: EACH PROFILE'S « NUMBER OF ROWS » BY DEFAULT, TradingView's setting in its ⚙ (framing 88, C6, Vincent 2026-12-08: the
#: visible range's bands « beaucoup trop larges » at 24; 80 measured on the mock-ups v8c)
ROWS_BY = {"vr": 80}
#: the rows a setting accepts
ROWS_MIN, ROWS_MAX = 4, 200
#: ROW SIZE AUTO OF THE TPO AND THE SESSION PROFILE (C7, TradingView's): the last 300 bars' range over 80 rows, in ticks;
#: the ticks per row a setting accepts
AUTO_BARS, AUTO_ROWS, TICKS_MAX = 300, 80, 100000
#: a chart of this unit and over has weekly sessions (C7: « 1W » on a 4h chart)
WEEK_FROM_S = 14400
VALUE_AREA = 0.70
#: the most candles Hyperliquid serves of one unit (`candleSnapshot`)
FINE_MAX = 5000
CONFLUENCE = 0.003
KEYS_EACH_SIDE = 3
TPO_PERIOD_S = 1800
#: Hyperliquid's units a profile reads, finest first (its `candleSnapshot` intervals; 3m left out, as framing 88 §4 reads
#: TradingView's rule: five days of 1h candles take 5-minute ones, 1,440)
UNITS = (("1m", 60), ("5m", 300), ("15m", 900), ("30m", 1800), ("1h", 3600), ("2h", 7200),
         ("4h", 14400), ("8h", 28800), ("12h", 43200), ("1d", 86400), ("1w", 604800))
#: THE LEGEND'S (framing 88, lot 3; framing 106, lot 3): key, the legend's short name
MENU = (("oip", "OI profile"), ("liq", "Liquidations"), ("vr", "VRVP"), ("svp", "SVP"), ("tpo", "TPO"), ("kl", "Key levels"), ("rsi", "RSI"))
#: THE PANES (framing 88, lot 5, the mock-ups v9b Vincent validated on 2026-12-08: « j'ai dit ok pour le lot 5 »; MACD and
#: ATR framing 106, lot 3), off by default: key, the legend's name, the row of Market data that opens it
#: (`market_data.ROWS`), none for the two computed on the chart's own candles
PANES = (("oi", "Open interest", "pos"), ("cvdp", "CVD perps", "prs"), ("cvds", "CVD spot", "cvs"), ("fund", "Funding", "fund"),
         ("macd", "MACD", ""), ("atr", "ATR", ""))


def has_pane(p: "dict | None", key: str) -> bool:
    """WHETHER THE ASSET'S MARKET HAS A PANE'S SOURCE (framing 90, C24): CVD Spot a Binance spot pair, CVD Perps a
    Binance USDⓈ-M symbol (`chart.p["panes"]`, the page's); the others are Hyperliquid's own. A pane the market has not
    is neither in Indicators nor drawn (`oiP5Has`)."""
    panes = (p or {}).get("panes")
    if panes is None:
        return True
    return bool(panes.get("spot")) if key == "cvds" else bool(panes.get("perp")) if key == "cvdp" else True


#: THE MOST PAGES ONE PANE READS (Binance: 1,000 spot or 1,500 perps klines a page; Hyperliquid: 500 funding hours)
PANE_PAGES = 6


def _js_list(xs) -> str:
    import json
    return json.dumps([list(x) for x in xs], ensure_ascii=False)


IND_JS = r"""
var OI_IV = %(units)s, OI_I3 = %(menu)s, OI_ROWS = %(rows)d, OI_VA = %(va)s, OI_FINE_N = %(fine)d, OI_CONF = %(conf)s,
    OI_KEYS_N = %(keys)d, OI_TPO_S = %(tpo)d, OI_DAY = 86400, OI_ROWS_BY = %(rows_by)s,
    OI_ROWS_MIN = %(rows_min)d, OI_ROWS_MAX = %(rows_max)d, OI_RSI_AT = 1e9,
    OI_AUTO_BARS = %(auto_bars)d, OI_AUTO_ROWS = %(auto_rows)d, OI_TICKS_MAX = %(ticks_max)d, OI_WEEK_AT = %(week_at)d,
    OI_HL3 = {main: "https://api.hyperliquid.xyz/info", test: "https://api.hyperliquid-testnet.xyz/info"},
    OI_L48 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuv";
function oiFine(fromS, nowS, unitS) {
  var u = OI_IV.filter(function (x) { return x[1] <= unitS; });
  for (var i = 0; i < u.length; i++) if ((nowS - fromS) / u[i][1] <= OI_FINE_N) return u[i];
  return u[u.length - 1] || OI_IV[0];
}
function oiPoc(tot) { var mid = (tot.length - 1) / 2, pi = 0;
  tot.forEach(function (v, i) { if (v > tot[pi] || (v === tot[pi] && Math.abs(i - mid) < Math.abs(pi - mid))) pi = i; });
  return pi; }
function oiValueArea(tot, pi, va) {
  var sum = tot.reduce(function (a, x) { return a + x; }, 0), got = tot[pi], a = pi, z = pi;
  while (got < sum * va && (a > 0 || z < tot.length - 1)) {
    var up = z < tot.length - 1 ? tot[z + 1] : -1, dn = a > 0 ? tot[a - 1] : -1;
    if (up >= dn) { z++; got += up; } else { a--; got += dn; } }
  return [a, z]; }
//: `step`, a row's height in price (Row size in ticks, C7): the rows aligned on it; else `rows` rows over the range
function oiProfile(cs, rows, step, share) {
  rows = rows || OI_ROWS;
  var lo = Infinity, hi = -Infinity, up = [], dn = [], i;
  cs.forEach(function (k) { lo = Math.min(lo, k.l); hi = Math.max(hi, k.h); });
  if (!(hi > lo)) return null;
  if (step > 0) { lo = Math.floor(lo / step + 1e-9) * step; rows = Math.max(1, Math.ceil((hi - lo) / step - 1e-9));
    if (rows > 1000) { rows = 1000; step = (hi - lo) / rows; } }
  var st = step > 0 ? step : (hi - lo) / rows;
  for (i = 0; i < rows; i++) { up.push(0); dn.push(0); }
  cs.forEach(function (k) { var v = +k.v, b = k.c >= k.o ? up : dn; if (!(v > 0)) return;
    var r0 = Math.min(rows - 1, Math.floor((k.l - lo) / st)), r1 = Math.min(rows - 1, Math.floor((k.h - lo) / st));
    if (r0 === r1) { b[r0] += v; return; }
    for (var r = r0; r <= r1; r++) { var a = Math.max(k.l, lo + r * st), z = Math.min(k.h, lo + (r + 1) * st);
      if (z > a) b[r] += v * (z - a) / (k.h - k.l); } });
  var tot = up.map(function (u, j) { return u + dn[j]; });
  if (!(tot.reduce(function (a, x) { return a + x; }, 0) > 0)) return null;
  var pi = oiPoc(tot), va = oiValueArea(tot, pi, share || OI_VA);
  return {lo: lo, hi: hi, st: st, up: up, dn: dn, tot: tot, pi: pi, ai: va[0], zi: va[1],
          poc: lo + (pi + .5) * st, vah: lo + (va[1] + 1) * st, val: lo + va[0] * st}; }
function oiNice(x) { var e = Math.pow(10, Math.floor(Math.log10(x))), m = x / e;
  return (m >= 5 ? 5 : m >= 2.5 ? 2.5 : m >= 2 ? 2 : 1) * e; }
//: `unit`, the candles' own length: THE INITIAL BALANCE THE SESSION'S FIRST 60 MINUTES, as TradingView's, whatever the
//: block — the candles wholly inside them; none when a candle is longer (the review of 9661b0df: two blocks of 4h made
//: an « Initial balance » of 8 hours)
function oiTpo(cs, start, row, block, unit, share) {
  var per = [], lo = Infinity, hi = -Infinity, ib = null;
  block = block || OI_TPO_S; unit = unit || OI_TPO_S;
  cs.forEach(function (k) { var j = Math.floor((k.t - start) / block); if (j < 0) return;
    var q = per[j] || (per[j] = [Infinity, -Infinity]); q[0] = Math.min(q[0], k.l); q[1] = Math.max(q[1], k.h);
    if (k.t + unit <= start + 3600) ib = ib ? [Math.min(ib[0], k.l), Math.max(ib[1], k.h)] : [k.l, k.h];
    lo = Math.min(lo, k.l); hi = Math.max(hi, k.h); });
  if (!(hi >= lo)) return null;
  function ix(x) { return Math.floor(x / row + 1e-9); }
  var r0 = ix(lo), p = [], i;
  for (i = ix(hi) - r0; i >= 0; i--) p.push([]);
  per.forEach(function (q, j) { for (var r = ix(q[0]); r <= ix(q[1]); r++) p[r - r0].push(j); });
  var tot = p.map(function (r) { return r.length; }), pi = oiPoc(tot), va = oiValueArea(tot, pi, share || OI_VA);
  return {r0: r0 * row, row: row, p: p, tot: tot, pi: pi, ai: va[0], zi: va[1], poc: (r0 + pi + .5) * row,
          vah: (r0 + va[1] + 1) * row, val: (r0 + va[0]) * row, ib: ib}; }
function oiKeyLevels(src, mark, conf, n) {
  //: A GROUP UNDER 0.3 %% OF THE MARK FROM ITS FIRST PRICE, never chained; its level a real price, the one of its sources
  //: nearest the Mark, which sets its side; a level on the Mark a resistance (review of eaa9ed4d: the mean moved a
  //: level across the Mark, and one equal to it vanished)
  var g = [];
  src.filter(function (x) { return x && isFinite(x.price) && x.price > 0; }).sort(function (a, b) { return a.price - b.price; })
    .forEach(function (x) { var q = g[g.length - 1];
      if (q && Math.abs(x.price - q.ps[0]) / mark < conf) { q.ps.push(x.price); q.names.push(x.name); }
      else g.push({ps: [x.price], names: [x.name]}); });
  var lv = g.map(function (q) { return {price: q.ps.reduce(function (a, x) { return Math.abs(x - mark) < Math.abs(a - mark) ? x : a; }),
                                        names: q.names, conf: q.names.length > 1}; });
  //: THE PREVIOUS DAY'S AND WEEK'S HIGHS AND LOWS ALWAYS, however far (framing 88, C10, as TradingView's indicator);
  //: AND THE MONTH'S (C23); any other source the n nearest on each side
  function keep(l, i) { return i < n || l.names.some(function (x) { return /^P[DWM][HL]$/.test(x); }); }
  return {above: lv.filter(function (l) { return l.price >= mark; }).filter(keep),
          below: lv.filter(function (l) { return l.price < mark; }).reverse().filter(keep)}; }
//: A SESSION'S OPEN (C7): Monday 00:00 UTC for a week (the epoch's first day a Thursday), 00:00 UTC for a day
function oiPerStart(t, per) { var d = Math.floor(t / OI_DAY); return (per > OI_DAY ? d - (d + 3) %% 7 : d) * OI_DAY; }
function oiSessions(cs, sec, per) {
  var by = {};
  cs.forEach(function (k) { var d = oiPerStart(k.t, per || OI_DAY); (by[d] = by[d] || []).push(k); });
  return Object.keys(by).map(Number).sort(function (a, b) { return a - b; })
    .filter(function (d) { return by[d][0].t < d + sec; }).map(function (d) { return {start: d, cs: by[d]}; }); }
//: THE SESSION OF THE TPO AND THE SESSION PROFILE (C7, mock-ups v8c): a week on a chart of 4h and over, else a UTC day;
//: the TPO's block the chart's unit, 30 minutes at least
function oiI3Per(c) { return (c.oiP.tf_s || 14400) >= OI_WEEK_AT ? 7 * OI_DAY : OI_DAY; }
function oiI3Block(c) { return Math.max(c.oiP.tf_s || 14400, OI_TPO_S); }
//: A TICK, the price's last decimal as the chart writes it (`p.dec`, five significant figures)
function oiTick(c) { var d = c.oiP.dec, cs = c.oiSeries.data(), x = cs.length ? cs[cs.length - 1].close : 0;
  if (d === undefined || d === null) d = x ? Math.max(0, Math.min(6, 4 - Math.floor(Math.log10(x)))) : 2;
  return Math.pow(10, -d); }
//: ROW SIZE AUTO, TradingView's: the range of the chart's last 300 bars over 80 rows, in whole ticks
function oiAutoTicks(c) { var lo = Infinity, hi = -Infinity;
  c.oiSeries.data().slice(-OI_AUTO_BARS).forEach(function (k) { lo = Math.min(lo, k.low); hi = Math.max(hi, k.high); });
  return hi > lo ? Math.max(1, Math.round((hi - lo) / OI_AUTO_ROWS / oiTick(c))) : 1; }
//: THE USER'S TICKS PER ROW (its ⚙, kept in this browser, `oi.ind3r`), 0 for Auto
function oiI3Ticks(k) { var t = +oiI3Get("oi.ind3r")[k]; return t >= 1 && t <= OI_TICKS_MAX ? Math.round(t) : 0; }
function oiI3Step(c, k) { return (oiI3Ticks(k) || oiAutoTicks(c)) * oiTick(c); }
function oiFrom(cs, fromS, sec) { return !cs || !cs.length ? null : cs[0].t >= fromS + sec ? cs[0].t : fromS; }
var OI_FINE3 = {};
function oiFineRead(c, iv, fromS) {
  var info = OI_HL3[c.oiNet === "test" ? "test" : "main"], key = info + "|" + c.oiP.coin + "|" + iv[0], k = OI_FINE3[key],
      now = Date.now();
  if (k && k.from <= fromS && now - k.at < 60000) return k.p;
  oiCandleSpend(oiCandleWeight(Math.ceil((now / 1000 - fromS) / iv[1])));
  var p = fetch(info, {method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({type: "candleSnapshot", req: {coin: c.oiP.coin, interval: iv[0], startTime: Math.floor(fromS) * 1000, endTime: now}})})
    .then(function (r) { if (!r.ok) throw r.status; return r.json(); })
    .then(function (cs) { if (!Array.isArray(cs)) throw 0; var t1 = Date.now() / 1000;
      return cs.map(function (q) { return {t: Math.floor(q.t / 1000), o: +q.o, h: +q.h, l: +q.l, c: +q.c, v: +q.v}; })
        .filter(function (q) { return q.t + iv[1] <= t1; }); });
  OI_FINE3[key] = {from: fromS, at: now, p: p};
  p.catch(function () { if (OI_FINE3[key] && OI_FINE3[key].p === p) delete OI_FINE3[key]; });
  return p; }
//: KEPT IN THE CHART'S ONE STORE (`chart.DRAW_JS`, `oiStoreGet`; framing 106, lot 2): `oi.ind3` is its `ind3`
function oiI3Get(n) { var k = oiStoreGet(n.replace(/^oi\./, ""), null); return k && typeof k === "object" ? k : {}; }
function oiI3Put(n, o) { oiStoreSet(n.replace(/^oi\./, ""), o); }
function oiI3On() { return oiI3Get("oi.ind3"); }
//: HIDDEN BY ITS EYE (`oiI3HidE`), or by its Visibility at the unit drawn (framing 106, lot 3)
function oiI3HidE() { return oiI3Get("oi.ind3h"); }
function oiI3Hid() { var h = Object.assign({}, oiI3HidE()), all = oiObj(oiStoreGet("indp", null));
  Object.keys(all).forEach(function (k) { if (!oiVis(oiObj(all[k]))) h[k] = 1; }); return h; }
function oiI3Count() { var on = oiI3On(), c = oiI3Chart(); return OI_I3.filter(function (x) { return on[x[0]] && oiLvRow(c, x[0]); }).length; }
//: A PROFILE'S NUMBER OF ROWS (C6, C7): the user's, set in its ⚙ and kept in this browser (`oi.ind3r`), else its default
function oiI3Rows(k) { var r = +oiI3Get("oi.ind3r")[k];
  return r >= OI_ROWS_MIN && r <= OI_ROWS_MAX ? Math.round(r) : OI_ROWS_BY[k] || OI_ROWS; }
//: THE CANDLES DIMMED UNDER A SESSION'S PROFILE OR A TPO (C7, as TradingView's TPO type), shown and on, or the type's own
function oiI3Dim() { var on = oiI3On(), hid = oiI3Hid(), t = window.oiCtNow ? window.oiCtNow() : "";
  return (on.tpo && !hid.tpo) || (on.svp && !hid.svp) || t === "tpo" || t === "svp"; }
function OiPrim(paint) { this.paint = paint; }
OiPrim.prototype.attached = function (a) { this.a = a; };
OiPrim.prototype.detached = function () { this.a = null; };
OiPrim.prototype.paneViews = function () { var me = this; return [{zOrder: function () { return "bottom"; },
  renderer: function () { return {draw: function (t) { if (me.a) t.useMediaCoordinateSpace(function (sc) {
    me.paint(sc.context, sc.mediaSize.width, me.a); }); }}; }}]; };
function oiX(c, t) {
  var d = c.oiSeries.data(), n = d.length, ts = c.timeScale(), sec = c.oiP.tf_s || 14400, lo = 0, hi = n - 1;
  if (!n) return null;
  while (lo < hi) { var m = (lo + hi + 1) >> 1; if (d[m].time <= t) lo = m; else hi = m - 1; }
  var x = ts.logicalToCoordinate(lo + (t - d[lo].time) / sec);
  return x === null ? null : x - ts.options().barSpacing / 2; }
function oiI3Draw(c, g, W) {
  var s = c.oiSeries, on = oiI3On(), hid = oiI3Hid(), st = c.oiI3 || {};
  function y(p) { return s.priceToCoordinate(p); }
  function line(x0, x1, yy, col, dash, w) { if (yy === null) return; g.save(); g.strokeStyle = col; g.lineWidth = w || 1;
    g.setLineDash(dash || []); g.beginPath(); g.moveTo(x0, Math.round(yy) + .5); g.lineTo(x1, Math.round(yy) + .5); g.stroke(); g.restore(); }
  function rows(p, k, x0, wmax, right) { var mx = Math.max.apply(null, p.tot), o = oiO(k), ud = oiIv(o, k, "vt") === "ud",
      va = oiPl(o, k, "va"), vo = oiPl(o, k, "t"), up = oiPl(o, k, "up"), dn = oiPl(o, k, "dn");
    p.tot.forEach(function (t, i) { var a = y(p.lo + (i + 1) * p.st), b = y(p.lo + i * p.st); if (!t || a === null || b === null) return;
      var wd = t / mx * wmax, inn = i >= p.ai && i <= p.zi, h = Math.max(1, b - a - 1), wu = wd * p.up[i] / t, x = right ? x0 - wd : x0;
      if (!ud) { var s1 = inn && !va.off ? va : vo; if (!s1.off) { g.fillStyle = s1.c; g.fillRect(x, a + .5, wd, h); } return; }
      g.globalAlpha = inn ? 1 : .5;
      if (!up.off) { g.fillStyle = up.c; g.fillRect(x, a + .5, wu, h); }
      if (!dn.off) { g.fillStyle = dn.c; g.fillRect(x + wu, a + .5, wd - wu, h); }
      g.globalAlpha = 1; }); }
  //: A PROFILE'S THREE LEVELS IN ITS STYLE: its POC and its value area's two edges
  function levels(p, k, x0, x1) { var o = oiO(k), q = oiPl(o, k, "poc"), e = oiPl(o, k, "vl");
    if (!q.off) line(x0, x1, y(p.poc), q.c, null, q.w);
    if (!e.off) { line(x0, x1, y(p.vah), e.c, [4, 3], e.w); line(x0, x1, y(p.val), e.c, [4, 3], e.w); } }
  c.oiDrawn = {};
  oiLvDraw(c, g, W);
  if (on.svp && !hid.svp && st.svp && st.svp.ss) st.svp.ss.slice(W < 600 ? -2 : 0).forEach(function (x) {
    var x0 = oiX(c, x.start), x1 = oiX(c, x.start + st.svp.per); if (x0 === null || x1 === null || !x.p) return;
    rows(x.p, "svp", x0, (x1 - x0) * .7, false); levels(x.p, "svp", x0, x1); });
  if (on.tpo && !hid.tpo && st.tpo && st.tpo.ss) { var put = [], ot = oiO("tpo"), tv = oiPl(ot, "tpo", "va"), tt = oiPl(ot, "tpo", "t"),
      tp = oiPl(ot, "tpo", "poc"), tl = oiPl(ot, "tpo", "vl");
    g.font = "600 9px Inter,system-ui,sans-serif"; g.textAlign = "right";
    st.tpo.ss.slice(W < 600 ? -2 : 0).forEach(function (x) { var T = x.p, x0 = oiX(c, x.start), x1 = oiX(c, x.start + st.tpo.per); if (x0 === null || x1 === null || !T) return;
      //: C7 (mock-ups v8c): a block per period stacked from the session's open, letters where a row has room, else one
      //: bar per row; the value area, the POC and the rest in their style
      x0 += 1; var mx = Math.max.apply(null, T.tot), cell = Math.min(9, Math.max(.5, (x1 - x0 - 4) / mx)), rh = y(T.r0) - y(T.r0 + T.row),
        big = rh >= 10 && cell >= 6.5;
      T.p.forEach(function (r, j) { var top = y(T.r0 + (j + 1) * T.row), va = j >= T.ai && j <= T.zi,
          sy = j === T.pi && !tp.off ? tp : va && !tv.off ? tv : tt;
        if (!r.length || sy.off) return;
        if (!big) { g.fillStyle = sy.c; g.fillRect(x0, top + .5, Math.max(1, r.length * cell - .6), Math.max(1, rh - 1)); return; }
        r.forEach(function (pi, k) { var xx = x0 + k * cell;
          g.save(); g.textAlign = "center"; g.font = Math.min(10, rh - 1).toFixed(0) + "px Inter,system-ui,sans-serif";
          g.fillStyle = sy.h; g.fillText(OI_L48[pi] || "", xx + cell / 2, top + rh / 2 + 3.5); g.restore(); }); });
      if (!tl.off) { line(x0, x1 - 2, y(T.vah), tl.c, [4, 3], tl.w); line(x0, x1 - 2, y(T.val), tl.c, [4, 3], tl.w); }
      if (T.ib) { g.fillStyle = "#26A69A"; g.fillRect(x0 - 3, y(T.ib[1]), 2, Math.max(1, y(T.ib[0]) - y(T.ib[1]))); }
      [["POC", T.poc, "#ECEDEF"], ["VAH", T.vah, "#B0B0B0"], ["VAL", T.val, "#B0B0B0"]].forEach(function (l) {
        var yy = y(l[1]), bx = [x0 - 28, yy - 6, x0 - 4, yy + 6];
        if (yy === null || put.some(function (b) { return b[0] < bx[2] && bx[0] < b[2] && b[1] < bx[3] && bx[1] < b[3]; })) return;
        put.push(bx); g.lineWidth = 3; g.strokeStyle = "#0b0e13"; g.strokeText(l[0], x0 - 4, yy + 3); g.fillStyle = l[2]; g.fillText(l[0], x0 - 4, yy + 3); }); }); }
  if (on.vr && !hid.vr && st.vr && st.vr.p) { var v = st.vr.p;
    //: AT THE LEFT EDGE WHILE THE OPEN INTEREST HOLDS THE RIGHT ONE (framing 106, lot 7), never one over the other
    var lf = oiLvSeen(c, "oip"), v0 = lf ? 0 : W * .8;
    rows(v, "vr", lf ? 0 : W, W * .2, !lf);
    c.oiDrawn.vr = {poc: y(v.poc), vah: y(v.vah), val: y(v.val)};
    levels(v, "vr", v0, v0 + W * .2); } }
function oiI3Paint(c) { if (c.oiLvP && c.oiLvP.a) c.oiLvP.a.requestUpdate();
  if (c.oiI3P && c.oiI3P.a) c.oiI3P.a.requestUpdate(); }
function oiI3Lines(c) {
  var s = c.oiSeries, on = oiI3On(), hid = oiI3Hid(), st = c.oiI3 || {};
  (c.oiI3L || []).forEach(function (l) { try { s.removePriceLine(l); } catch (e) {} });
  c.oiI3L = [];
  function add(o) { c.oiI3L.push(s.createPriceLine(Object.assign({lineWidth: 1, lineStyle: 0, axisLabelVisible: true}, o))); }
  var v = on.vr && !hid.vr && st.vr && st.vr.p, k = on.kl && !hid.kl && st.kl && st.kl.lv;
  //: ITS PRICES ON THE SCALE ONLY WHEN ASKED (framing 106, the axis's rules: an indicator's value stays in the legend)
  if (v && oiFlag(oiO("vr"), "vr", "sc")) [["POC", v.poc, "#363A45", "#FFFFFF"], ["VAH", v.vah, "#2A3038", "#C9D1D9"], ["VAL", v.val, "#2A3038", "#C9D1D9"]].forEach(function (l) {
    add({price: l[1], color: "rgba(0,0,0,0)", lineVisible: false, title: l[0], axisLabelColor: l[2], axisLabelTextColor: l[3]}); });
  var kp = oiPl(oiO("kl"), "kl", "l");
  if (k && !kp.off) k.above.concat(k.below).forEach(function (l) {
    add({price: l.price, color: kp.c, lineStyle: 2, lineWidth: Math.min(4, l.conf ? kp.w + 1 : kp.w), title: l.names.join(" · "), axisLabelColor: "#363A45",
         axisLabelTextColor: "#D1D4DC"}); });
  var el = c.oiEl, na = el && el.querySelector(".pna"), say = !!(on.vr && !hid.vr && st.vr && st.vr.na);
  if (el && say && !na) { na = document.createElement("span"); na.className = "pna"; na.textContent = "Not available"; el.appendChild(na); }
  if (na) na.hidden = !say;
  oiI3Paint(c); }
function oiWhen(t) { var d = new Date(t * 1000);
  return d.getUTCDate() + " " + "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ")[d.getUTCMonth()] + " "
    + ("0" + d.getUTCHours()).slice(-2) + ":" + ("0" + d.getUTCMinutes()).slice(-2); }
var OI_EYE = '<path d="M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12z"></path><circle cx="12" cy="12" r="2.8"></circle>',
    OI_GEAR = '<circle cx="12" cy="12" r="3"></circle><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"></path>';
//: A ROW'S THREE GESTURES (TradingView's): its eye, its settings, its removal, seen as the pointer is on the row or, on a
//: phone, once it is touched
function oiI3Btns(id, name, off) { function b(a, lab, p) { return '<button type="button" data-i3="' + a + '" data-k="' + id + '" aria-label="' + lab
    + '" title="' + lab + '"' + (a === "eye" ? ' aria-pressed="' + !off + '"' : "") + '><svg viewBox="0 0 24 24" aria-hidden="true">' + p + "</svg></button>"; }
  return '<span class="olb" data-noshot>' + b("eye", (off ? "Show " : "Hide ") + name, OI_EYE + (off ? '<path d="M4 4l16 16"></path>' : ""))
    + b("set", "Settings · " + name, OI_GEAR) + b("x", "Remove " + name, '<path d="M6 6l12 12M18 6L6 18"></path>') + "</span>"; }
function oiI3Note(q) { return !q ? "" : q.na ? "Not available" : q.at > q.from ? "From " + oiWhen(q.at) : ""; }
function oiI3Chart() { return (document.getElementById("oichart") || {}).oiChart; }
function oiTfName(s) { return s >= OI_DAY ? s / OI_DAY + "D" : s >= 3600 ? s / 3600 + "h" : s / 60 + "m"; }
function oiDurName(s) { var n = s >= OI_DAY ? [s / OI_DAY, "day"] : s >= 3600 ? [s / 3600, "hour"] : [s / 60, "minute"];
  return n[0] + " " + n[1] + (n[0] > 1 ? "s" : ""); }
//: THE LEGEND'S INPUTS (framing 106, lot 3): « 70 », « 1W Auto 70 », « 1W 4h Auto 70 », « 14 »
function oiI3Inputs(k) { var c = oiI3Chart(), o = oiO(k);
  if (k === "vr") return String(oiIv(o, k, "va"));
  if (k === "oip") return oiIv(o, k, "st") === "bars" ? "Bars" : "Heat";
  if ((k === "svp" || k === "tpo") && c && c.oiP) { var per = oiI3Per(c) === OI_DAY ? "1D" : "1W";
    return per + " " + (k === "tpo" ? oiTfName(oiI3Block(c)) + " " : "") + (oiI3Ticks(k) || "Auto") + " " + oiIv(o, k, "va"); }
  return oiInp(o, k); }
//: THE LEGEND'S ROWS, KEPT WHILE THEIR SHAPE IS THE SAME: only the figures change at a tick or under the crosshair, so a row
//: never goes from under the pointer; `v`, its figures' HTML, none when « Value in the legend » is unchecked
function oiEyeOff(id) { var x = oiInst(id); return !!(x ? x.hid : oiI3HidE()[id]); }
function oiLg(box, xs) {
  var sig = JSON.stringify(xs.map(function (x) { return [x.id, x.n, x.inp, x.off, x.na, oiEyeOff(x.id)]; }));
  if (box.oiSig !== sig || !box.children.length && xs.length) { box.oiSig = sig;
    box.innerHTML = xs.map(function (x) { return '<div class="ilg' + (x.off ? " off" : "") + (box.oiAct === x.id ? " act" : "") + '" data-lk="' + x.id
      + '"><span class="lgn">' + x.n + "</span>" + (x.inp ? '<em class="oli">' + x.inp + "</em>" : "") + '<span class="olv"></span>'
      + (x.na ? '<em class="na">' + x.na + "</em>" : "") + oiI3Btns(x.id, x.n + (x.ma ? " " + x.inp : ""), oiEyeOff(x.id)) + "</div>"; }).join(""); }
  xs.forEach(function (x, i) { var e = box.children[i].querySelector(".olv"), v = x.v || ""; if (e.oiV !== v) { e.innerHTML = v; e.oiV = v; } }); }
function oiI3Legend(ch) {
  var box = document.getElementById("oiind3l"), c = ch && ch.oiP ? ch : oiI3Chart(); if (!box) return;
  var on = oiI3On(), hid = oiI3Hid(), st = (c && c.oiI3) || {};
  oiLg(box, OI_I3.filter(function (x) { return on[x[0]] && x[0] !== "rsi" && oiLvRow(c, x[0]); }).map(function (x) {
    return {id: x[0], n: x[1], inp: oiI3Inputs(x[0]), off: !!hid[x[0]], v: oiLvVals(c, x[0]), na: oiI3Note(x[0] === "oip" || x[0] === "liq" ? oiLvNa(c) : st[x[0]])}; }));
  if (window.oiLgInds) window.oiLgInds(c); }
function oiRsi(cl, len) { var n = len || 14, g = 0, l = 0, out = [], i; if (cl.length <= n) return out;
  for (i = 1; i <= n; i++) { var d = cl[i] - cl[i - 1]; g += Math.max(d, 0); l += Math.max(-d, 0); } g /= n; l /= n;
  out.push(l === 0 ? 100 : 100 - 100 / (1 + g / l));
  for (i = n + 1; i < cl.length; i++) { var m = cl[i] - cl[i - 1]; g = (g * (n - 1) + Math.max(m, 0)) / n; l = (l * (n - 1) + Math.max(-m, 0)) / n;
    out.push(l === 0 ? 100 : 100 - 100 / (1 + g / l)); }
  return out; }
function oiI3RsiLeg(c, v) {
  var el = c.oiEl; if (!el || !c.oiRsi) return;
  var lg = el.querySelector(".rlg:not(.p5lg)"), o = oiO("rsi");
  if (!lg) { lg = document.createElement("div"); lg.className = "ohlc rlg"; el.appendChild(lg); }
  oiP5LegAt(c, "rsi", lg);
  var val = v === null || v === undefined ? c.oiRsiLast : v;
  oiLg(lg, [{id: "rsi", n: "RSI", inp: oiInp(o, "rsi"), off: !!oiI3Hid().rsi, v: val === undefined || !oiFlag(o, "rsi", "lg") ? ""
    : '<em class="rv" style="color:' + oiPl(o, "rsi", "l").h + '">' + val.toFixed(2) + "</em>"}]); }
function oiI3RsiData(c) { if (!c.oiRsi) return;
  var d = c.oiSeries.data(), o = oiO("rsi"), n = oiIv(o, "rsi", "n"), r = oiRsi(oiSrc(d, oiIv(o, "rsi", "s")), n);
  c.oiRsi.setData(r.map(function (v, i) { return {time: d[i + n].time, value: OI_RSI_AT + v}; }));
  c.oiRsiLast = r[r.length - 1]; oiI3RsiLeg(c, null); }
//: `at`, ITS PANE'S PLACE AMONG THE PANES (lot 5: it may follow Market data's), the one under the price by default
function oiI3Rsi(c, on, at) {
  if (!on) { if (c.oiRsi) { try { c.removeSeries(c.oiRsi); } catch (e) {} c.oiRsi = null; oiP5Clean(c); }
    var l0 = c.oiEl && c.oiEl.querySelector(".rlg:not(.p5lg)"); if (l0) l0.remove(); return; }
  if (!c.oiRsi) {
    //: ITS OWN SCALE ON THE RIGHT, 70, 50 AND 30 WRITTEN AT THEIR LEVEL (framing 88, C8, Vincent 2026-12-08: « C'est du
    //: 70, c'est du 30 ? »), as TradingView's: two decimals, never the chart's dollar format; its value in the legend,
    //: 70, 50 and 30 its dashed lines; no other tick, the three levels its marks
    //: (its values carried at `OI_RSI_AT` above their own, which the chart's one formatter writes « 70.00 », `chart.py`)
    var A = OI_RSI_AT, lo = A + 30, hi = A + 70;
    c.oiRsi = c.addSeries(LightweightCharts.LineSeries, {color: "#A78BFA", lineWidth: 1, priceLineVisible: false, crosshairMarkerVisible: false,
      lastValueVisible: false, priceFormat: {type: "custom", minMove: .01, formatter: function (v) { return (v - A).toFixed(2); }},
      autoscaleInfoProvider: function (o) { var r = o();
        return {priceRange: {minValue: Math.min(lo, r ? r.priceRange.minValue : lo), maxValue: Math.max(hi, r ? r.priceRange.maxValue : hi)}}; }}, at || 1);
    [70, 50, 30].forEach(function (v) { c.oiRsi.createPriceLine({price: A + v, color: "#787B86", lineWidth: 1, lineStyle: 2,
      axisLabelVisible: true, axisLabelColor: OI_SURFACE, axisLabelTextColor: "#B2B5BE", title: ""}); });
    try { c.oiRsi.priceScale().applyOptions({textColor: "rgba(0,0,0,0)", ticksVisible: false}); } catch (e) {}
    c.oiRsi.attachPrimitive(new OiPrim(function (g, W, a) { var t = a.series.priceToCoordinate(hi), b = a.series.priceToCoordinate(lo);
      if (t !== null && b !== null) { g.fillStyle = "rgba(167,139,250,.08)"; g.fillRect(0, t, W, b - t); } }));
    c.subscribeCrosshairMove(function (q) { var p = q && q.seriesData && c.oiRsi && q.seriesData.get(c.oiRsi);
      oiI3RsiLeg(c, p ? p.value - A : null); }); }
  c.oiRsi.applyOptions({visible: !oiI3Hid().rsi}); oiP5Sty(c, "rsi");
  oiI3RsiData(c);
  requestAnimationFrame(function () { oiI3RsiLeg(c, null); }); }
//: THE PANES OF MARKET DATA'S TILES (framing 88, lot 5, the mock-ups v9b): Open Interest, CVD Perps, CVD Spot and
//: Funding, each a pane of the one chart under the price — its time axis, its crosshair, its pan and zoom —, read at the
//: chart's unit, its own scale on the right in its unit; under « Indicators » after the RSI, off by default, and opened or
//: closed from its tile. NOTHING READ WHILE OFF. Each pane's values carried in a band of its own (`OI_BAND`), so that the
//: chart's one formatter writes « $20.15M » or « 0.028%%/h » on its scale, as the RSI's « 70.00 » (C8)
var OI_P5 = %(panes)s, OI_P5_PAGES = %(pages)d, OI_P5K = OI_P5.map(function (x) { return x[0]; }),
    OI_PK = ["rsi"].concat(OI_P5K), OI_TILE = {rsi: "rsi"}, OI_P5C = {},
    OI_BAND = {oi: 1e13, cvdp: 3e13, cvds: 5e13, fund: 7e13, macd: 9e13, atr: 11e13}, OI_BAND_W = 1e12, OI_FUND_X = 1e6,
    //: MACD AND ATR, PRICES: carried at this many units per dollar, set from the market's tick (`oiP5Calc`)
    OI_PX_X = 1, OI_PX_D = 2,
    //: CVD: Binance's klines and the most a page holds; W from the days of Hyperliquid's week (Thursday 00:00 UTC, the
    //: epoch's own day: Binance's `1w` opens on Monday)
    OI_BN = {cvds: ["https://data-api.binance.vision/api/v3/klines", 1000], cvdp: ["https://fapi.binance.com/fapi/v1/klines", 1500]},
    OI_BN_IV = {900: "15m", 3600: "1h", 14400: "4h", 86400: "1d", 604800: "1d"},
    OI_SU = {900: "15m", 3600: "1h", 14400: "4h", 86400: "1d", 604800: "1w"};
OI_P5.forEach(function (x) { if (x[2]) OI_TILE[x[0]] = x[2]; });
//: « $20.15M », « −$11.38M », « +$1.11M », « $932K » (the mock-ups' figures); the zero « 0 »
function oiM5(x, sg) { var a = Math.abs(x), s = x < 0 ? "−" : sg && x > 0 ? "+" : "";
  if (a < 0.5) return "0";
  return s + "$" + (a >= 1e10 ? (a / 1e9).toFixed(1) + "B" : a >= 1e9 ? (a / 1e9).toFixed(2) + "B" : a >= 1e8 ? (a / 1e6).toFixed(1) + "M"
    : a >= 1e6 ? (a / 1e6).toFixed(2) + "M" : a >= 1e3 ? (a / 1e3).toFixed(0) + "K" : a.toFixed(0)); }
//: A RATE IN %%/h: five decimals in the legend, as the header's « 0.00125%%/h »; two significant digits on the scale
function oiPct5(v, fixed) { if (Math.abs(v) < 1e-9) return "0";
  return (v < 0 ? "−" : "") + (fixed ? Math.abs(v).toFixed(5) : String(+Math.abs(v).toPrecision(2))) + "%%/h"; }
//: THE CHART'S ONE FORMATTER, PER BAND (`chart.py`'s `priceFormatter` and ticks): the RSI's, then each pane's; a price none
function oiBand(x) { if (!(x >= OI_RSI_AT / 2)) return null;
  if (x < OI_BAND.oi - OI_BAND_W) return (x - OI_RSI_AT).toFixed(2);
  for (var k in OI_BAND) { var v = x - OI_BAND[k]; if (Math.abs(v) <= OI_BAND_W) return k === "fund" ? oiPct5(v / OI_FUND_X)
    : k === "macd" || k === "atr" ? oiPrice(v / OI_PX_X, OI_PX_D) : oiM5(v); }
  return null; }
//: A PANE'S TICK UNDER ITS LABELS OR CUT AT ITS EDGE, LEFT BLANK (TradingView's; the price's own rule, `chart.oiTicks`):
//: the last value's tag, the zero's « 0 », and half a label from the pane's top and bottom
function oiBandTick(c, x) { var b = oiBand(x); if (b === null) return null;
  for (var k in OI_BAND) { if (Math.abs(x - OI_BAND[k]) > OI_BAND_W) continue;
    var s = c && c.oiPS && c.oiPS[k]; if (!s) return b;
    try { var y = s.priceToCoordinate(x), h = s.getPane().getHeight(), d = s.data(), ys = [];
      if (y === null) return b;
      if (k !== "oi" && k !== "atr") ys.push(s.priceToCoordinate(OI_BAND[k]));
      if (d.length && s.options().lastValueVisible) ys.push(s.priceToCoordinate(d[d.length - 1].value));
      if (y < 10 || y > h - 10 || ys.some(function (v) { return v !== null && Math.abs(v - y) < OI_LABEL_PX; })) return "";
    } catch (e) {}
    return b; }
  return b; }
function oiP5X(k) { return OI_P5.filter(function (x) { return x[0] === k; })[0]; }
function oiUnit5(u) { return {86400: "D", 604800: "W"}[u] || oiTfName(u); }
//: « since 18 Nov », « since 1 Dec 04:00 » under 4h, « since 12 Dec '24 » another year (TradingView's)
function oiSince(t, u) { var d = new Date(t * 1000), y = d.getUTCFullYear();
  return d.getUTCDate() + " " + "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ")[d.getUTCMonth()]
    + (y !== new Date().getUTCFullYear() ? " '" + String(y).slice(2) : "")
    + (u < 14400 ? " " + ("0" + d.getUTCHours()).slice(-2) + ":" + ("0" + d.getUTCMinutes()).slice(-2) : ""); }
function oiP5Phone() { return !!(window.matchMedia && window.matchMedia("(max-width:899px)").matches); }
//: THE PANES ON, IN THE ORDER OPENED (TradingView's: a new one at the bottom); A PHONE ONE AT A TIME, the last (v8c, v9b §1)
//: WHAT THE MARKET HAS (framing 90, C24, Vincent 2026-12-09: « quand un indicateur […] est unavailable, tu le caches
//: par défaut »): a CVD pane needs its Binance market — no spot pair, no CVD Spot; no USDⓈ-M symbol, no CVD Perps —, so
//: it is never drawn, whatever the user kept on (`oi.ind3`); a read that fails still says « Not available »
function oiP5Has(c, k) { var P = (c && c.oiP && c.oiP.panes) || null;
  return !P || (k === "cvds" ? !!P.spot : k === "cvdp" ? !!P.perp : k === "oip" || k === "liq" ? !!P.lv : true); }
function oiP5Want(c) { var on = oiI3On(), ks = Object.keys(on).filter(function (k) { return on[k] && OI_PK.indexOf(k) >= 0 && oiP5Has(c, k); });
  return oiP5Phone() ? ks.slice(-1) : ks; }
function oiP5Clean(c) { try { var ps = c.panes(); for (var i = ps.length - 1; i >= 1; i--) if (!ps[i].getSeries().length) c.removePane(i); } catch (e) {} }
//: A PANE'S TOP IN THE CHART'S BOX
function oiP5Top(c, k) { var s = k === "rsi" ? c.oiRsi : c.oiPS && c.oiPS[k], i, y = 0;
  if (!s) return 0;
  try { var pe = s.getPane().getHTMLElement(); if (pe) return pe.getBoundingClientRect().top - c.oiEl.getBoundingClientRect().top; } catch (e) {}
  try { var at = s.getPane().paneIndex(), ps = c.panes(); for (i = 0; i < at; i++) y += ps[i].getHeight() + 1; } catch (e) {}
  return y; }
function oiP5Make(c, k, at) {
  var L = LightweightCharts, A = OI_BAND[k], s,
      o = {priceLineVisible: false, priceFormat: {type: "custom", minMove: .01, formatter: oiBand}};
  //: OPEN INTEREST, ONE LINE (framing 106, `panes-1280`), the last tagged on its scale; the ATR the same; MACD's two
  //: lines over their histogram, its zero in view
  if (k === "oi" || k === "atr") s = c.addSeries(L.LineSeries, Object.assign(o, {crosshairMarkerVisible: false}), at);
  else if (k === "macd") { var o2 = Object.assign({}, o, {lastValueVisible: false, crosshairMarkerVisible: false}),
      hs = c.addSeries(L.HistogramSeries, Object.assign({base: A}, o2), at);
    s = c.addSeries(L.LineSeries, Object.assign({}, o2), at); (c.oiPE = c.oiPE || {})[k] = [hs, c.addSeries(L.LineSeries, Object.assign({}, o2), at)]; }
  //: FUNDING, COLUMNS EITHER SIDE OF A DASHED ZERO, the scale symmetric, no tag (the value the legend's, as the RSI's)
  else if (k === "fund") s = c.addSeries(L.HistogramSeries, Object.assign(o, {base: A, lastValueVisible: false,
    autoscaleInfoProvider: function (f) { var r = f(); if (!r) return r;
      var m = Math.max(Math.abs(r.priceRange.maxValue - A), Math.abs(r.priceRange.minValue - A)) || 1;
      return {priceRange: {minValue: A - m, maxValue: A + m}}; }}), at);
  //: CVD, ONE LINE, TradingView's blue (Perps) or orange (Spot), its zero always in view and written « 0 »
  else s = c.addSeries(L.LineSeries, Object.assign(o, {crosshairMarkerVisible: false,
    autoscaleInfoProvider: function (f) { var r = f(); if (!r) return r;
      return {priceRange: {minValue: Math.min(A, r.priceRange.minValue), maxValue: Math.max(A, r.priceRange.maxValue)}}; }}), at);
  if (k !== "oi" && k !== "atr") s.createPriceLine({price: A, color: "#787B86", lineWidth: 1, lineStyle: k === "fund" ? 2 : 1, axisLabelVisible: true,
    axisLabelColor: OI_SURFACE, axisLabelTextColor: "#B2B5BE", title: ""});
  //: A MARGIN ABOVE AND BELOW, the legend's line kept clear, and no figure cut at the pane's edge (v9b's scales)
  try { s.priceScale().applyOptions({scaleMargins: {top: .3, bottom: .1}, entireTextOnly: true}); } catch (e) {}
  (c.oiPS = c.oiPS || {})[k] = s; (c.oiPD = c.oiPD || {})[k] = null; oiP5Sty(c, k);
  if (!c.oiPX) { c.oiPX = 1; c.subscribeCrosshairMove(function (q) { c.oiHovT = q && q.time !== undefined ? q.time : null; oiP5Legs(c, c.oiHovT); });
    //: THE VIEW MOVED: the CVD from its new first candle, the hourly funding read further back when it needs to
    c.timeScale().subscribeVisibleLogicalRangeChange(function () { clearTimeout(c.oiPV); c.oiPV = setTimeout(function () {
      var u = c.oiP.tf_s || 14400;
      (c.oiPK || []).forEach(function (x) { if (x === "cvdp" || x === "cvds" || (x === "fund" && u < 14400)) oiP5Load(c, x); }); }, 300); }); }
  //: KEPT FRESH WHILE ON: each minute, the candles since the last read
  if (!c.oiPT) c.oiPT = setInterval(function () { if ((window.oiCharts || []).indexOf(c) < 0) return clearInterval(c.oiPT);
    (c.oiPK || []).forEach(function (x) { if (x !== "rsi") oiP5Load(c, x); }); }, 60000); }
function oiP5Drop(c, k) { var s = c.oiPS && c.oiPS[k];
  if (s) { [s].concat((c.oiPE || {})[k] || []).forEach(function (x) { try { c.removeSeries(x); } catch (e) {} });
    delete c.oiPS[k]; if (c.oiPE) delete c.oiPE[k]; }
  //: its tile back to its own figure, a « Not available » of the pane gone with it
  oiP5TileNa(k, false);
  oiP5Clean(c);
  var l = c.oiEl && c.oiEl.querySelector('.p5lg[data-pk="' + k + '"]'); if (l) l.remove(); }
//: THE PRICE AND ITS CURVES SHARE ONE HEIGHT (the fixed frame, Vincent, 2026-12-22: « oui je valdie », in place of the page
//: that grew with each pane, his tabs pushed under it): on a computer the chart keeps its frame; a pane 36 px at least and
//: 90 at most, the price what is left — 234 px where it can, half the chart where there is room. A window under 600 px
//: scrolls: the price keeps its height there, each pane adds its own. A phone's pane 100 px under a price of 256 (v9b §1)
var OI_P5_MIN = 36, OI_P5_MAX = 90, OI_P5_PRICE = 234, OI_P5_AXIS = 28;
function oiP5Term() { return !oiP5Phone() && !!(window.matchMedia && window.matchMedia("(min-width:900px) and (min-height:600px)").matches); }
function oiP5H(n, H) { return Math.max(OI_P5_MIN, Math.min(OI_P5_MAX, Math.floor(Math.min(H / 2, H - OI_P5_PRICE) / n))); }
function oiP5Size(c) { var el = c.oiEl, n = (c.oiPK || []).length, ph = oiP5Phone(), term = oiP5Term(), page = document.querySelector(".page.tri");
  if (!el) return;
  //: THE WINDOW GONE FROM ONE RULE TO THE OTHER (600 px high): the chart's own height read again
  if (el.oiTm !== undefined && el.oiTm !== term) el.oiH0 = 0;
  el.oiTm = term;
  if (term || !el.oiH0 || !n || ph) { el.style.height = ""; el.style.minHeight = ""; if (page) page.classList.remove("oipg"); el.oiH0 = el.clientHeight || 0; }
  if (ph && n) el.style.height = "384px";
  else if (!term && n && el.oiH0) { el.style.height = (el.oiH0 + n * OI_P5_MAX) + "px"; if (page) page.classList.add("oipg"); }
  //: THE DATES UNDER THE PRICE, ABOVE THE FIRST PANE, while one is open (Vincent, 2026-12-14; the asset page's `.oiax`)
  el.classList.toggle("oiax", n > 0);
  if (!n) oiP5Unmax(c);
  //: HIS OWN HEIGHTS, KEPT ON THE ELEMENT: the chart is made again at each unit, the panes the same — other panes, none
  c.oiPU = el.oiPU && el.oiPU.k === (c.oiPK || []).join() ? el.oiPU.h : null;
  //: AND AGAIN AT EACH SIZE THE CHART TAKES (the library spreads a new height over every pane)
  if (!c.oiPRO && window.ResizeObserver) { c.oiPRO = new ResizeObserver(function () { requestAnimationFrame(function () {
      if (el.oiTm !== oiP5Term() && (window.oiCharts || []).indexOf(c) >= 0) oiP5Size(c); else oiP5Hp(c); }); });
    c.oiPRO.observe(el); }
  oiP5Hands(c);
  //: THE PANE ENLARGED STAYS SO when the chart is made again (a unit, its whole history read)
  requestAnimationFrame(function () { oiP5Hp(c); var k = el.oiMxK, i; if (!k || c.oiMax || (window.oiCharts || []).indexOf(c) < 0) return;
    i = k === "price" ? 0 : (c.oiPK || []).indexOf(k) + 1; if (n && (i || k === "price")) oiP5Max(c, i); else el.oiMxK = null; }); }
function oiP5Hp(c) { var el = c.oiEl, n = (c.oiPK || []).length, ph = oiP5Phone(), ps;
  if ((window.oiCharts || []).indexOf(c) < 0) { if (c.oiPRO) c.oiPRO.disconnect(); return; }
  try { ps = c.panes(); } catch (e) { return; }
  //: THE LIBRARY SHARES THE HEIGHT BY STRETCH FACTORS: his own heights once he moved a line between two panes (`oiPU`)
  var all = Math.max(1, el.clientHeight - OI_P5_AXIS - n), hp = ph ? 100 : oiP5Term() ? oiP5H(n || 1, all) : OI_P5_MAX;
  if (!c.oiMax && ps.length > 1 && ps[0].setStretchFactor) {
    var want = c.oiPU && c.oiPU.length === ps.length ? c.oiPU : [Math.max(1, all - hp * n)]; for (var i = want.length; i < ps.length; i++) want.push(hp);
    if (ps.some(function (x, k) { return Math.abs(x.getStretchFactor() - want[k]) > .5; }))
      ps.forEach(function (x, k) { x.setStretchFactor(want[k]); }); }
  //: THE LIBRARY'S MARK STAYS IN THE PRICE'S PANE, bottom left (v9b), never on the last pane where the library puts it
  //: (lifted from the cell it lives in: moved out of it, the library could no longer remove it)
  requestAnimationFrame(function () { oiP5Quiet(c); oiP5Legs(c, null); oiI3RsiLeg(c, null); oiP5MaxAt(c);
    try { var g = el.querySelector("#tv-attr-logo"), e0 = c.panes()[0].getHTMLElement(), b0 = e0 && e0.getBoundingClientRect().height ? e0.getBoundingClientRect().bottom : 0;
      if (g) { g.style.bottom = ""; if (b0 && c.panes().length > 1) g.style.bottom = (g.getBoundingClientRect().bottom - b0 + 20) + "px"; } } catch (e) {} }); }
function oiP5S(c, k) { return k === "rsi" ? c.oiRsi : c.oiPS && c.oiPS[k]; }
//: A PANE UNDER 60 PX SHOWS ITS CURVE ALONE: its scale's figures would cover it; its value is its legend's, its scale one
//: press away (`oiP5Max`)
function oiP5Quiet(c) { (c.oiPK || []).forEach(function (k) { var s = oiP5S(c, k), small; if (!s) return;
  try { small = s.getPane().getHeight() < 60; } catch (e) { return; }
  if (s.oiSm === small) return; s.oiSm = small;
  if (oiFlag(oiO(k), k, "sc")) s.applyOptions({lastValueVisible: !small});
  try { s.priceLines().forEach(function (l) { l.applyOptions({axisLabelVisible: !small}); }); } catch (e) {} }); }
//: THE LINE BETWEEN TWO PANES MOVED: from there the heights are his, kept at every size of the window until a pane opens
//: or closes; 96 px left to the price and 24 to a pane
function oiP5Hands(c) { var el = c.oiEl; if (el.oiHands) return; el.oiHands = 1;
  el.addEventListener("pointerdown", function (e) { var td = e.target.closest && e.target.closest("td[colspan]"); if (!td) return;
    var k = el.oiChart; if (!k || k.oiMax) return;
    var hs = function () { return k.panes().map(function (p) { return p.getHeight(); }); }, was = hs().join();
    function up() { window.removeEventListener("pointerup", up, true); window.removeEventListener("pointercancel", up, true);
      requestAnimationFrame(function () { try { var now = hs(); if (now.join() === was) return;
        k.oiPU = now.map(function (h, i) { return Math.max(i ? 24 : 96, h); });
        el.oiPU = {k: (k.oiPK || []).join(), h: k.oiPU}; oiP5Hp(k); } catch (x) {} }); }
    window.addEventListener("pointerup", up, true); window.addEventListener("pointercancel", up, true); }, true);
  //: ONE BUTTON, IN THE PANE UNDER THE POINTER: it alone takes the chart's height; pressed again, or Escape, all are back
  el.addEventListener("pointermove", function (e) { var k = el.oiChart; if (!k || e.pointerType !== "mouse" || e.buttons) return;
    var y = e.clientY, at = null; try { k.panes().forEach(function (p, i) { var h = p.getHTMLElement(), r = h && h.getBoundingClientRect();
      if (r && r.height && y >= r.top && y < r.bottom) at = i; }); } catch (x) {}
    if (at !== k.oiHov) { k.oiHov = at; oiP5MaxAt(k); } });
  el.addEventListener("pointerleave", function () { var k = el.oiChart; if (k) { k.oiHov = null; oiP5MaxAt(k); } });
  document.addEventListener("keydown", function (e) { var k = el.oiChart; if (e.key !== "Escape" || e.defaultPrevented || !k || !k.oiMax) return;
    if (window.oiEscBusy || document.querySelector(".pm,.wz,.cpop,.sheet[open],.i3d,.dpos.open")) return; oiP5Unmax(k); }); }
var OI_MXI = ["M14 4h6v6M10 20H4v-6M20 4l-7 7M4 20l7-7", "M20 10h-6V4M4 14h6v6M14 10l7-7M10 14l-7 7"];
function oiP5MaxAt(c) { var el = c.oiEl, b = el && el.querySelector(".oimxb"), i = c.oiMax ? c.oiMax.at : c.oiHov, h, r;
  if (!el) return;
  try { h = (c.oiPK || []).length && !oiP5Phone() && i !== null && i !== undefined ? c.panes()[i].getHTMLElement() : null; } catch (e) { h = null; }
  if (!h) { if (b) b.hidden = true; return; }
  if (!b) { b = document.createElement("button"); b.type = "button"; b.className = "oimxb"; b.setAttribute("data-noshot", "");
    b.addEventListener("click", function () { var k = el.oiChart; if (k.oiMax) oiP5Unmax(k); else oiP5Max(k, k.oiHov); }); el.appendChild(b); }
  r = h.getBoundingClientRect(); var aw = 64; try { aw = c.priceScale("right").width(); } catch (e) {}
  b.hidden = false; b.style.top = (r.top - el.getBoundingClientRect().top + 5) + "px"; b.style.right = (aw + 6) + "px";
  var on = c.oiMax ? 1 : 0; if (b.oiOn !== on) { b.oiOn = on; b.setAttribute("aria-label", on ? "Restore" : "Maximize");
    b.innerHTML = '<svg viewBox="0 0 24 24"><path d="' + OI_MXI[on] + '"/></svg>'; } }
function oiP5Max(c, i) { if (i === null || i === undefined || c.oiMax) return; var ps = c.panes();
  if (i >= ps.length) return;
  c.oiEl.oiMxK = i ? c.oiPK[i - 1] : "price";
  c.oiMax = {at: i, was: ps.map(function (p) { return p.getStretchFactor(); })};
  ps.forEach(function (p, k) { p.setVisible(k === i); });
  c.oiEl.classList.add("oimx"); c.oiEl.classList.toggle("oimx0", i === 0); oiP5Hp(c); }
function oiP5Unmax(c) { var m = c.oiMax; if (!m) return; c.oiMax = null; c.oiEl.oiMxK = null; c.oiEl.classList.remove("oimx", "oimx0");
  try { var ps = c.panes(); ps.forEach(function (p, k) { p.setVisible(true); if (ps.length === m.was.length) p.setStretchFactor(m.was[k]); }); } catch (e) {}
  oiP5Hp(c); }
//: THE PRICE'S PANE HIDDEN BEHIND A CURVE ENLARGED: its lines keep their coordinates in the library, none may be taken
window.oiPriceHid = function (c) { return !!(c && c.oiMax && c.oiMax.at); };
//: A PANE OPENED OR CLOSED: the panes laid again in their order, each read at the chart's unit
function oiP5(c) {
  if (!c.oiMax && c.oiEl) c.oiEl.classList.remove("oimx", "oimx0");
  var want = oiP5Want(c), had = c.oiPK || [], hid = oiI3Hid();
  if (want.join() !== had.join()) {
    oiP5Unmax(c);
    had.slice().reverse().forEach(function (k) { if (k === "rsi") oiI3Rsi(c, false); else oiP5Drop(c, k); });
    c.oiPK = [];
    want.forEach(function (k, i) { if (k === "rsi") oiI3Rsi(c, true, i + 1); else oiP5Make(c, k, i + 1); c.oiPK.push(k); });
    oiP5Size(c);
    want.forEach(function (k) { if (k !== "rsi") oiP5Load(c, k); });
  } else if (c.oiRsi) { c.oiRsi.applyOptions({visible: !hid.rsi}); oiI3RsiLeg(c, null); }
  want.forEach(function (k) { var s = c.oiPS && c.oiPS[k]; if (s) [s].concat((c.oiPE || {})[k] || []).forEach(function (x) { x.applyOptions({visible: !hid[k]}); }); });
  oiP5Legs(c, null); oiP5Tiles(); }
//: READ ONCE A MINUTE AT MOST, PAGED FROM `from` (ms); after the first read only the candles since the last one
function oiP5Rows(key, from, step, limit, get) {
  var k = OI_P5C[key], now = Date.now(), tail = !!(k && k.asked <= from && k.last !== undefined), starts = [], i;
  if (k && k.asked <= from && now - k.at < 60000) return k.p;
  if (tail) starts = [k.last];
  else { var pages = Math.max(1, Math.min(OI_P5_PAGES, Math.ceil((now - from) / step / limit))), s0 = Math.max(from, now - pages * limit * step);
    for (i = 0; i < pages; i++) starts.push(s0 + i * limit * step); }
  var e = {asked: tail ? k.asked : from, at: now, rows: tail ? k.rows : {}, last: tail ? k.last : undefined};
  e.p = Promise.all(starts.map(get)).then(function (all) {
    all.forEach(function (xs) { xs.forEach(function (r) { e.rows[r[0]] = r; }); });
    var ts = Object.keys(e.rows).map(Number).sort(function (a, b) { return a - b; });
    e.last = ts.length ? ts[ts.length - 1] : undefined;
    return ts.map(function (t) { return e.rows[t]; }); });
  OI_P5C[key] = e;
  e.p.catch(function () { if (OI_P5C[key] === e) delete OI_P5C[key]; });
  return e.p; }
//: OPEN INTEREST, AND FUNDING ON 4h, D AND W, AS THE DESK SERVES THEM PER CANDLE (`/api/asset/series`, `kept_series`):
//: from the chart's first candle, the funding the mean of the hours paid within each, per hour
function oiP5Series(c, k, u, t0) { var P = c.oiP.panes || {};
  if (!P.series || !OI_SU[u]) return Promise.reject(0);
  var url = P.series + "&u=" + OI_SU[u] + "&start=" + t0 * 1000, e = OI_P5C[url], now = Date.now();
  if (!e || now - e.at >= 60000) { e = OI_P5C[url] = {at: now, p: fetch(url).then(function (r) { if (!r.ok) throw r.status; return r.json(); })};
    var me = e; e.p.catch(function () { if (OI_P5C[url] === me) delete OI_P5C[url]; }); }
  return e.p.then(function (j) {
    return {pts: k === "oi" ? (j.oi || []).map(function (x) { return {time: x[0] / 1000, o: +x[1], h: +x[2], l: +x[3], c: +x[4]}; })
                            : (j.funding || []).map(function (x) { return {time: x[0] / 1000, v: +x[1] * 100}; })}; }); }
//: FUNDING ON 15m AND 1h, HYPERLIQUID'S HOURLY RATE PAID, as the tile reads it: each candle the rate of its hour
function oiP5Fund(c, u, t0) { var info = OI_HL3[c.oiNet === "test" ? "test" : "main"], coin = c.oiP.coin, H = 3600000;
  return oiP5Rows("f|" + info + "|" + coin, t0 * 1000, H, 500, function (st) {
    oiCandleSpend(45);
    return fetch(info, {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({type: "fundingHistory", coin: coin, startTime: st, endTime: st + 500 * H})})
      .then(function (r) { if (!r.ok) throw r.status; return r.json(); })
      //: AT THE HOUR OF ITS PAYMENT, Hyperliquid's own `time` (as the desk keeps it, `kept_series.fetch_funding`): the
      //: 4h, D and W means are those of the hours their candle shows
      .then(function (xs) { if (!Array.isArray(xs)) throw 0;
        return xs.map(function (x) { return [Math.floor(+x.time / H) * H, +x.fundingRate * 100]; }); }); })
    .then(function (rows) { var by = {};
      rows.forEach(function (r) { by[r[0] / 1000] = r[1]; });
      return {pts: c.oiSeries.data().map(function (b) { var v = by[Math.floor(b.time / 3600) * 3600];
        return v === undefined ? null : {time: b.time, v: v}; }).filter(Boolean)}; }); }
//: CVD PERPS AND CVD SPOT, BINANCE'S KLINES AT THE CHART'S UNIT (the forming candle as Binance has it), each candle's delta
//: 2 × taker buy − volume, in dollars; a refusal (HTTP 451 where Binance refuses) or no pair, « Not available »
function oiP5Cvd(c, k, u, t0) { var P = c.oiP.panes || {}, sym = k === "cvdp" ? P.perp : P.spot, B = OI_BN[k], iv = OI_BN_IV[u];
  if (!sym || !iv) return Promise.reject(0);
  return oiP5Rows(k + "|" + sym + "|" + iv, t0 * 1000, (u === 604800 ? 86400 : u) * 1000, B[1], function (st) {
    return fetch(B[0] + "?symbol=" + encodeURIComponent(sym) + "&interval=" + iv + "&startTime=" + st + "&limit=" + B[1])
      .then(function (r) { if (!r.ok) throw r.status; return r.json(); })
      .then(function (rows) { if (!Array.isArray(rows)) throw 0;
        return rows.map(function (q) { return [+q[0], 2 * (+q[10]) - (+q[7])]; }); }); })
    .then(function (rows) { var by = {}, ts = [];
      rows.forEach(function (r) { var t = Math.floor(r[0] / 1000 / u) * u; if (by[t] === undefined) { by[t] = 0; ts.push(t); } by[t] += r[1]; });
      return {pts: ts.map(function (t) { return {time: t, d: by[t]}; })}; }); }
//: THE FIRST CANDLE IN VIEW (its time)
function oiP5V0(c) { var d = c.oiSeries.data(), r = c.timeScale().getVisibleLogicalRange();
  return d.length ? d[Math.min(d.length - 1, Math.max(0, Math.ceil(r ? r.from : 0)))].time : 0; }
function oiP5Load(c, k) {
  if ((window.oiCharts || []).indexOf(c) < 0) return;
  var d = c.oiSeries.data(); if (!d.length || !c.oiPS || !c.oiPS[k]) return;
  if (k === "macd" || k === "atr") return oiP5Calc(c, k);
  var u = c.oiP.tf_s || 14400, t0 = d[0].time, G = c.oiPG = c.oiPG || {}, g = G[k] = (G[k] || 0) + 1,
      v0 = oiP5V0(c);
  //: THE CVD FROM THE FIRST CANDLE IN VIEW, NOT THE FIRST OF ALL THE HISTORY THE CHART HOLDS (its 5,000 candles: on 4h a
  //: cumulative since 2024, its zero kept in view, drew a flat line); the hourly funding read from a hundred candles
  //: before it; both read again as the view moves back (`oiP5Make`)
  var pr = k === "oi" || (k === "fund" && u >= 14400) ? oiP5Series(c, k, u, t0)
      : k === "fund" ? oiP5Fund(c, u, Math.max(t0, v0 - 100 * u)) : oiP5Cvd(c, k, u, v0);
  function mine() { return G[k] === g && c.oiPS && c.oiPS[k] && (window.oiCharts || []).indexOf(c) >= 0; }
  pr.then(function (got) { if (mine()) oiP5Set(c, k, Object.assign(got, {origin: v0})); },
          function () { if (mine()) oiP5Set(c, k, {na: 1}); }); }
//: A PANE'S SERIES ON THE CHART'S CANDLES ONLY; the CVD cumulated from the first in view; a series shorter than the
//: chart says from when (A4, « From 1 Dec 00:00 »)
function oiP5Set(c, k, got) {
  var s = c.oiPS[k], A = OI_BAND[k], bars = {}, by = {}, cum = 0, d = c.oiSeries.data(), cvd = k === "cvdp" || k === "cvds";
  d.forEach(function (b) { bars[b.time] = 1; });
  var up = k === "fund" && oiPl(oiO(k), k, "up").c, dn = k === "fund" && oiPl(oiO(k), k, "dn").c;
  var pts = (got.pts || []).filter(function (x) { return bars[x.time] && !(cvd && x.time < got.origin); });
  if (got.na || !pts.length) { s.setData([]); c.oiPD[k] = {na: 1}; oiP5TileNa(k, k !== "oi" && k !== "fund"); oiP5Legs(c, null); return; }
  s.setData(pts.map(function (x) { by[x.time] = x;
    if (k === "oi") return {time: x.time, value: A + x.c};
    if (k === "fund") return {time: x.time, value: A + x.v * OI_FUND_X, color: x.v >= 0 ? up : dn};
    cum += x.d; x.cum = cum; return {time: x.time, value: A + cum}; }));
  c.oiPD[k] = {by: by, last: pts[pts.length - 1], first: pts[0].time, from: pts[0].time > d[0].time ? pts[0].time : null};
  oiP5TileNa(k, false); oiP5Legs(c, null); }
//: THE LEGEND, TradingView's: its name, its figures at the crosshair's candle or the last, show / hide, settings, remove
function oiP5Leg(c, k, t) { var x = oiP5X(k), o = oiO(k), D = c.oiPD && c.oiPD[k], off = !!oiI3Hid()[k], u = c.oiP.tf_s || 14400, v = "", q;
  if (D && D.na) v = "<em>Not available</em>";
  else if (D && !oiFlag(o, k, "lg")) v = "";
  else if (D) { q = (t !== null && D.by[t]) || D.last;
    if (k === "oi") { var ch = q.o ? (q.c - q.o) / q.o * 100 : 0;
      v = '<em style="color:' + oiPl(o, k, "l").h + '">' + oiM5(q.c) + '</em><em class="' + (ch >= 0 ? "pos" : "neg") + '">' + (ch > 0 ? "+" : ch < 0 ? "−" : "") + Math.abs(ch).toFixed(1) + "%%</em>"; }
    else if (k === "macd") v = (q.h === undefined ? "" : '<em class="' + (q.h >= 0 ? "pos" : "neg") + '">' + oiPrice(q.h, OI_PX_D) + "</em>") + '<em style="color:' + oiPl(o, k, "l").h + '">'
      + oiPrice(q.v, OI_PX_D) + "</em>" + (q.g === undefined ? "" : '<em style="color:' + oiPl(o, k, "g").h + '">' + oiPrice(q.g, OI_PX_D) + "</em>");
    else if (k === "atr") v = '<em style="color:' + oiPl(o, k, "l").h + '">' + oiPrice(q.v, OI_PX_D) + "</em>";
    //: CVD: THE CANDLE'S DELTA FIRST, then the cumulative and its origin (v9b, finding 1)
    else if (k !== "fund") v = "<em>" + oiUnit5(u) + '</em><em class="' + (q.d >= 0 ? "pos" : "neg") + '">' + oiM5(q.d, true) + '</em><em style="color:'
      + oiPl(o, k, "l").h + '">' + oiM5(q.cum) + "</em><em>since " + oiSince(D.first, u) + "</em>";
    //: FUNDING: ON 4h, D AND W THE MEAN OF THE HOURS, SAID (v9b, finding 3)
    else v = (u > 3600 ? "<em>" + oiUnit5(u) + " avg</em>" : "") + '<em class="' + (q.v >= 0 ? "pos" : "neg") + '">' + oiPct5(q.v, true) + "</em>";
    //: OPEN INTEREST STARTING AFTER THE FIRST CANDLE IN VIEW SAYS FROM WHEN (A4); the funding never (v9b)
    if (k === "oi" && D.from && D.from > oiP5V0(c)) v += '<em class="na">From ' + oiWhen(D.from) + "</em>"; }
  return {id: k, n: x[1], inp: oiInp(o, k), off: off, v: v}; }
function oiP5Legs(c, t) { var el = c.oiEl; if (!el) return;
  (c.oiPK || []).forEach(function (k) { if (k === "rsi") return;
    var lg = el.querySelector('.p5lg[data-pk="' + k + '"]');
    if (!lg) { lg = document.createElement("div"); lg.className = "ohlc rlg p5lg"; lg.dataset.pk = k; el.appendChild(lg); }
    oiP5LegAt(c, k, lg); oiLg(lg, [oiP5Leg(c, k, t)]); }); }
//: A LEGEND ON ITS PANE'S TOP, higher in a small one; hidden with its pane while another is enlarged
function oiP5LegAt(c, k, lg) { var h = 0; try { h = oiP5S(c, k).getPane().getHeight(); } catch (e) {}
  lg.classList.toggle("oip5off", !!c.oiMax && c.panes()[c.oiMax.at] !== oiP5S(c, k).getPane());
  lg.style.top = (oiP5Top(c, k) + (h && h < 60 ? 0 : 5)) + "px"; }
//: THE TILE OF A PANE ON, MARKED; ITS NAME IN INDICATORS CHECKED (`oiI3Menu`)
function oiP5Tiles() { var on = oiI3On();
  Object.keys(OI_TILE).forEach(function (k) {
    [].forEach.call(document.querySelectorAll('.mdc[data-t="' + OI_TILE[k] + '"]'), function (t) {
      t.classList.toggle("sel", !!on[k]); t.setAttribute("role", "button"); t.setAttribute("tabindex", "0");
      t.setAttribute("aria-pressed", on[k] ? "true" : "false"); }); }); }
//: A CVD BINANCE REFUSED: its tile says « Not available » as its pane (v9b, `v9b-1440-not-available`)
function oiP5TileNa(k, na) { var t = document.querySelector('.mdc[data-t="' + OI_TILE[k] + '"]'), f = t && t.querySelector(".mdf");
  if (!f) return;
  if (na && !f.querySelector(".p5na")) { var b = document.createElement("b"); b.className = "na p5na"; b.textContent = "Not available"; f.appendChild(b); }
  t.classList.toggle("p5no", !!na); }
//: ON A PHONE, A PANE OPENED FROM ITS TILE BRINGS THE ASSET'S HEADER AND THE CHART INTO VIEW (v9b, finding 5)
//: (the chart's card under the top bar and the header, both held at the top on a phone)
function oiP5Show() { if (!oiP5Phone()) return;
  //: ON A PHONE'S MARKET DATA TAB, THE CHART BROUGHT FORWARD: the curve just opened is seen (framing 106)
  if (document.querySelector(".dgrid[data-pt=md]") && window.oiPtab) window.oiPtab("chart");
  var card = document.querySelector(".dchart .chartcard"); if (!card) return;
  var off = 0;
  [document.querySelector(".wrap > .top"), document.querySelector(".dh.pf")].forEach(function (x) {
    if (x && getComputedStyle(x).position !== "static") off += x.getBoundingClientRect().height; });
  window.scrollTo(0, Math.max(0, window.scrollY + card.getBoundingClientRect().top - off)); }
//: THE KEY LEVELS' OWN ROUTE, A VISITOR'S TOO (Vincent, 2026-12-15: signed out, the chart drew none, each read a 401)
function oiAssisted3(b) {
  return fetch("/api/strategies/key-levels", {method: "POST", headers: {"Content-Type": "application/json", "X-OI-Decide": "1"},
    body: JSON.stringify(b)}).then(function (r) { if (!r.ok) throw r.status; return r.json(); })
    .then(function (j) { return j && typeof j.wait === "number" ? new Promise(function (ok) {
      setTimeout(ok, 1000 * Math.min(60, Math.max(1, j.wait))); }).then(function () { return oiAssisted3(b); }) : j; }); }
function oiI3Keys(c) {
  var now = Date.now() / 1000, from = now - 5 * OI_DAY, my = c.oiI3K = (c.oiI3K || 0) + 1;
  //: THE PREVIOUS DAY'S, WEEK'S AND MONTH'S HIGHS AND LOWS ONLY (framing 88, C23): no profile read for them
  oiAssisted3({coin: c.oiP.coin, key_levels: 1}).then(function (j) {
    return ((j && j.key_levels) || []).map(function (x) { return {name: x.name, price: +x.price}; }); }).catch(function () { return []; })
  .then(function (src) { if (my !== c.oiI3K || !oiI3On().kl) return;
    c.oiKlSrc = src; oiKlDraw(c); }); }
//: THE LEVELS HE ASKED (its Inputs: the previous day's, week's, month's), from the last read
function oiKlDraw(c) { var o = oiO("kl"), src = (c.oiKlSrc || []).filter(function (x) { var m = /^P([DWM])[HL]$/.exec(x.name); return !m || oiIv(o, "kl", "p" + m[1].toLowerCase()); });
    var d = c.oiSeries.data(), mark = d.length ? d[d.length - 1].close : 0;
    c.oiI3.kl = src.length && mark ? {lv: oiKeyLevels(src, mark, OI_CONF, OI_KEYS_N)} : (c.oiKlSrc || []).length ? {} : {na: 1};
    oiI3Lines(c); oiI3Legend(); }
function oiI3Range(c) {
  var on = oiI3On(), st = c.oiI3, my = c.oiI3G = (c.oiI3G || 0) + 1;
  ["vr", "svp", "tpo"].forEach(function (k) { if (!on[k]) st[k] = null; });
  var r = c.timeScale().getVisibleRange();
  if (!r || !(on.vr || on.svp || on.tpo)) { oiI3Lines(c); oiI3Legend(); return; }
  var now = Date.now() / 1000, unit = c.oiP.tf_s || 14400, from = +r.from, to = +r.to + unit,
      per = oiI3Per(c), open = oiPerStart(from, per), start = on.svp ? open : from, iv = oiFine(start, now, unit);
  function said(k, v) { if (my !== c.oiI3G) return; st[k] = v; oiI3Lines(c); oiI3Legend(); }
  function sessions(cs, sec, f) { var ss = oiSessions(cs.filter(function (k) { return k.t < to; }), sec, per);
    return ss.length ? {ss: ss.map(function (x) { return {start: x.start, p: f(x)}; }), from: open, at: ss[0].start, per: per} : {na: 1}; }
  if (on.vr || on.svp) oiFineRead(c, iv, start).then(function (cs) {
    if (on.vr) { var xs = cs.filter(function (k) { return k.t >= from - iv[1] && k.t < to; }), at = oiFrom(xs, from, iv[1]),
        p = at === null ? null : oiProfile(xs, oiI3Rows("vr"), 0, oiIv(oiO("vr"), "vr", "va") / 100);
      said("vr", p ? {p: p, at: at, from: from} : {na: 1}); }
    if (on.svp) { var step = oiI3Step(c, "svp");
      said("svp", sessions(cs, iv[1], function (x) { return oiProfile(x.cs, 0, step, oiIv(oiO("svp"), "svp", "va") / 100); })); }
  }, function () { if (on.vr) said("vr", {na: 1}); if (on.svp) said("svp", {na: 1}); });
  //: THE TPO'S BLOCKS THE CHART'S OWN CANDLES (C7: its unit, 30 minutes at least), closed ones only (A4); no read
  if (on.tpo) { var row = oiI3Step(c, "tpo"), B = oiI3Block(c), ks = c.oiSeries.data().filter(function (k) {
      return k.time >= open && k.time + unit <= now; }).map(function (k) { return {t: k.time, o: k.open, h: k.high, l: k.low, c: k.close}; });
    said("tpo", row > 0 ? sessions(ks, unit, function (x) { return oiTpo(x.cs, x.start, row, B, unit, oiIv(oiO("tpo"), "tpo", "va") / 100); }) : {na: 1}); } }
function oiInd3(c) { OI_U = c.oiP.tf_s || 14400;
  var on = oiI3On();
  //: THE PANES FIRST, THE RSI'S AMONG THEM (lot 5): none while all are off
  if (c.oiPK || oiP5Want(c).length) oiP5(c); else oiP5Tiles();
  oiLvOn(c);
  if (!oiI3Count() && !c.oiI3P) return;
  c.oiI3 = c.oiI3 || {};
  if (!c.oiI3P) {
    c.oiI3P = new OiPrim(function (g, W) { oiI3Draw(c, g, W); });
    c.oiSeries.attachPrimitive(c.oiI3P);
    c.timeScale().subscribeVisibleLogicalRangeChange(function () { var o = oiI3On(); if (!(o.vr || o.svp || o.tpo)) return;
      clearTimeout(c.oiI3D); c.oiI3D = setTimeout(function () { oiI3Range(c); }, 250); });
    c.oiI3T = setInterval(function () { if ((window.oiCharts || []).indexOf(c) < 0) return clearInterval(c.oiI3T);
      //: KEY LEVELS TOO (review of eaa9ed4d: read once per chart, PDH never rolled over at UTC midnight, nor the three
      //: each side followed the Mark)
      var o = oiI3On(); if (o.vr || o.svp || o.tpo) oiI3Range(c); if (o.kl) oiI3Keys(c); oiLvOn(c); }, 60000); }
  oiI3Range(c);
  if (on.kl) { if (!c.oiI3.kl) oiI3Keys(c); } else c.oiI3.kl = null;
  oiI3Lines(c); oiI3Legend(); }
function oiI3All() { (window.oiCharts || []).forEach(function (c) { if (!c.oiEdges) return; try { oiInd3(c); } catch (e) {}
  //: THE CANDLES' COLOURS AS THE PROFILES NOW SHOWN ASK (C7, `oiI3Dim`)
  try { if (window.oiCt) window.oiCt(c); } catch (e) {}
  if (c.oiLegend) c.oiLegend(); }); oiI3Legend(); if (window.oiIlDraw) window.oiIlDraw(); }
function oiI3Set(k, v) { var on = oiI3On(), h = oiI3HidE();
  //: THE LEGEND FOLDED OR OPEN AS THE USER LEFT IT (framing 88, C5: adding or removing an indicator unfolded it)
  //: A PANE OPENED LAST, AT THE BOTTOM; ON A PHONE IT REPLACES THE ONE OPEN (lot 5, v8c's rule kept by v9b)
  if (v) { oiFresh(k); if (OI_PK.indexOf(k) >= 0 && oiP5Phone()) OI_PK.forEach(function (x) { delete on[x]; });
    delete on[k]; on[k] = 1; delete h[k]; oiI3Put("oi.ind3h", h); }
  else delete on[k];
  oiI3Put("oi.ind3", on); oiI3All(); }
document.addEventListener("click", function (e) {
  var b = e.target.closest && e.target.closest("[data-i3]");
  if (b) { var k = b.dataset.k, a = b.dataset.i3;
    if (a === "set") oiSdOpen(k); else if (a === "x") oiGone(k); else if (a === "eye") oiEye(k);
    return; }
  //: ON A PHONE A TOUCH ON A ROW SHOWS ITS GESTURES (build rule 7), another touch anywhere takes them away
  var lk = e.target.closest && e.target.closest(".ilg"), was = document.querySelector(".ilg.act");
  if (was) { was.classList.remove("act"); was.parentNode.oiAct = null; }
  if (lk && lk !== was && oiP5Phone()) { lk.classList.add("act"); lk.parentNode.oiAct = lk.dataset.lk; }
  oiP5Tap(e); });
//: A TILE OPENS ITS PANE, A SECOND TAP CLOSES IT (lot 5; the RSI's tile as the four others)
function oiP5Tap(e) { var t = e.target.closest && e.target.closest(".mdc[data-t]"), k = null;
  //: A ROW'S ⓘ SAYS ITS SOURCE, NEVER OPENS ITS PANE (framing 106)
  if (!t || e.target.closest(".oii")) return;
  Object.keys(OI_TILE).forEach(function (x) { if (OI_TILE[x] === t.dataset.t) k = x; });
  if (!k) return;
  var v = !oiI3On()[k]; oiI3Set(k, v); if (v) oiP5Show(); }
document.addEventListener("keydown", function (e) { if ((e.key === "Enter" || e.key === " ") && e.target.closest
  && e.target.closest(".mdc[data-t][role=button]")) { e.preventDefault(); oiP5Tap(e); } });
function oiI3Tick(c) { if (c.oiRsi) oiI3RsiData(c);
  (c.oiPK || []).forEach(function (k) { if (k === "macd" || k === "atr") oiP5Calc(c, k); }); }
window.oiInd3 = oiInd3; window.oiI3Count = oiI3Count; window.oiI3Legend = oiI3Legend; window.oiI3Tick = oiI3Tick;
window.oiI3Set = oiI3Set; window.oiI3Dim = oiI3Dim; window.oiProfile = oiProfile; window.oiTpo = oiTpo; window.oiFine = oiFine;
window.oiBand = oiBand; window.oiBandTick = oiBandTick; window.oiP5Tiles = oiP5Tiles;
""" % {"units": _js_list(UNITS), "menu": _js_list(MENU), "rows": ROWS, "va": repr(VALUE_AREA), "fine": FINE_MAX,
       "panes": _js_list(PANES), "pages": PANE_PAGES,
       "rows_by": str(ROWS_BY).replace("'", '"'), "rows_min": ROWS_MIN, "rows_max": ROWS_MAX,
       "auto_bars": AUTO_BARS, "auto_rows": AUTO_ROWS, "ticks_max": TICKS_MAX, "week_at": WEEK_FROM_S,
       "conf": repr(CONFLUENCE), "keys": KEYS_EACH_SIDE, "tpo": TPO_PERIOD_S}


#: FRAMING 106, LOT 3 (the mock-ups validated by Vincent on 2026-12-21: « j'adore, bravo. Je valide ! »; `DIRECTION.md`
#: §2.4 to §2.7): the averages, VWAP and Bollinger Bands on the price, MACD and ATR in panes, the Indicators dialog, the
#: legend's rows and each indicator's settings. THE STORE (`oiStoreGet`): `inds`, the ordered instances on the price
#: [{id, k, c, i, p, v, sc, lg, hid}]; `indp`, the settings of the indicators there is one of; `indd`, his own defaults;
#: `istar`, the starred; `novol`, Volume removed. `i` the inputs, `p` the plots' styles, `v` the units it is shown on,
#: `sc` its value on the scale, `lg` in the legend; what is not kept is the product's (`OI_K`)
SET_JS = r"""
var OI_U = 14400, OI_IN = {n: ["Length", 1, 1000, 1], f: ["Fast length", 1, 1000, 1], sl: ["Slow length", 1, 1000, 1], sg: ["Signal length", 1, 1000, 1],
      dev: ["StdDev", .1, 20, .1], va: ["Value area volume", 10, 100, 1],
      s: ["Source", {close: "Close", open: "Open", high: "High", low: "Low", hl2: "HL2", hlc3: "HLC3", ohlc4: "OHLC4"}],
      a: ["Anchor", {auto: "Auto", d: "Session", w: "Week", m: "Month", q: "Quarter", y: "Year"}], vt: ["Volume", {t: "Total", ud: "Up/Down"}],
      pd: ["Previous day"], pw: ["Previous week"], pm: ["Previous month"]},
    //: n its name, i its inputs, li those its legend says, p its plots [key, name, colour, opacity, width or 0, off,
    //: drawn with this kind of volume only], sc its value on the scale by default (none: it has none), many added several
    //: times, nv no value in the legend, al what else finds it
    OI_K = {
      ema: {n: "EMA", many: 1, i: {n: 20, s: "close"}, li: ["n"], p: [["l", "EMA", "", 1, 1]], sc: 0, al: "exponential moving average"},
      sma: {n: "SMA", many: 1, i: {n: 20, s: "close"}, li: ["n"], p: [["l", "SMA", "", 1, 1]], sc: 0, al: "simple moving average"},
      vwap: {n: "VWAP", i: {a: "auto", s: "hlc3"}, li: ["a"], p: [["l", "VWAP", "#F28B50", 1, 1]], sc: 0, al: "volume weighted average price"},
      bb: {n: "Bollinger Bands", sh: "BB", i: {n: 20, s: "close", dev: 2}, li: ["n", "dev"], sc: 0, al: "bb",
        p: [["m", "Basis", "#8FA3BF", 1, 1], ["u", "Upper", "#8FA3BF", 1, 1], ["d", "Lower", "#8FA3BF", 1, 1], ["b", "Background", "#8FA3BF", .06, 0]]},
      vol: {n: "Volume", p: [["up", "Up", "#3DD68C", .28, 0], ["dn", "Down", "#F0616D", .28, 0]]},
      vr: {n: "Visible range volume profile", nv: 1, i: {vt: "t", va: 70}, sc: 0, al: "vrvp vpvr", p: [["t", "Volume", "#9EB2CC", .16, 0, 0, "t"],
        ["va", "Value area", "#9EB2CC", .3, 0, 0, "t"], ["up", "Up volume", "#1592E6", .6, 0, 0, "ud"], ["dn", "Down volume", "#FBC123", .6, 0, 0, "ud"],
        ["poc", "POC", "#9EB2CC", .8, 1], ["vl", "VAH and VAL", "#B0B0B0", 1, 1, 1]]},
      svp: {n: "Session volume profile", nv: 1, i: {vt: "t", va: 70}, al: "svp", p: [["t", "Volume", "#9299A3", .3, 0, 0, "t"],
        ["va", "Value area", "#9299A3", .45, 0, 0, "t"], ["up", "Up volume", "#1592E6", .6, 0, 0, "ud"], ["dn", "Down volume", "#FBC123", .6, 0, 0, "ud"],
        ["poc", "POC", "#F2F3F5", 1, 1], ["vl", "VAH and VAL", "#B0B0B0", 1, 1]]},
      tpo: {n: "Time Price Opportunity", nv: 1, i: {va: 70}, al: "tpo market profile", p: [["t", "TPO", "#9299A3", .3, 0], ["va", "Value area", "#9299A3", .45, 0],
        ["poc", "POC", "#F2F3F5", .75, 0], ["vl", "VAH and VAL", "#B0B0B0", 1, 1]]},
      kl: {n: "Key levels", nv: 1, i: {pd: 1, pw: 1, pm: 1}, p: [["l", "Levels", "#9299A3", 1, 1]], al: "pdh pdl pwh pwl pmh pml"},
      oip: {n: "OI profile", md: "st", ni: 1, i: {st: "heat"}, op: 1, sc: 1, al: "open interest walls heat", p: [["pr", "Profile", "#E9B44C", 1, 0, 0, "heat"],
        ["lo", "Longs", "#2DD4BF", 1, 0], ["sh", "Shorts", "#F472B6", 1, 0], ["w", "OI walls", "", 1, 1]]},
      liq: {n: "Liquidations", sc: 1, p: [["l", "Liquidations", "#F0616D", 1, 0]], al: "liquidation levels"},
      oi: {n: "Open interest", sc: 1, p: [["l", "Open interest", "#E9B44C", 1, 1]]},
      cvdp: {n: "CVD perps", sc: 1, p: [["l", "CVD perps", "#4F86F7", 1, 1]], al: "cumulative volume delta"},
      cvds: {n: "CVD spot", sc: 1, p: [["l", "CVD spot", "#F28B50", 1, 1]], al: "cumulative volume delta"},
      fund: {n: "Funding", p: [["up", "Positive", "#3DD68C", .8, 0], ["dn", "Negative", "#F0616D", .8, 0]]},
      rsi: {n: "RSI", i: {n: 14, s: "close"}, li: ["n"], sc: 0, p: [["l", "RSI", "#A78BFA", 1, 1]], al: "relative strength index"},
      macd: {n: "MACD", i: {f: 12, sl: 26, sg: 9, s: "close"}, li: ["f", "sl", "sg"], sc: 0, al: "moving average convergence divergence",
        p: [["l", "MACD", "#4F86F7", 1, 1], ["g", "Signal", "#F28B50", 1, 1], ["up", "Histogram up", "#3DD68C", .5, 0], ["dn", "Histogram down", "#F0616D", .5, 0]]},
      atr: {n: "ATR", i: {n: 14}, li: ["n"], sc: 0, p: [["l", "ATR", "#8FA3BF", 1, 1]], al: "average true range"},
      long: {n: "Long position", tool: 1}, short: {n: "Short position", tool: 1}},
    OI_SECS = [["Moving averages", ["ema", "sma", "vwap", "bb"]], ["Volume and profiles", ["vol", "vr", "svp", "tpo"]], ["Levels", ["kl"]],
      ["Positioning", ["oip", "liq", "oi"]], ["Flows", ["cvdp", "cvds"]], ["Funding", ["fund"]], ["Oscillators", ["rsi", "macd", "atr"]], ["Tools", ["long", "short"]]],
    OI_VU = [["m", "Minutes", 59], ["h", "Hours", 24], ["d", "Days", 366]],
    OI_FREE = ["#F28B50", "#5BC8AF", "#D9C65B", "#C58BD9", "#8FA3BF", "#7FA650", "#C9CDD4"],
    OI_PAL = ["#FFFFFF", "#C9CDD4", "#9299A3", "#5C626C", "#363A45", "#1C1F24", "#F0616D", "#F28B50", "#E9B44C", "#D9C65B", "#3DD68C", "#5BC8AF",
      "#7FD4FF", "#4F86F7", "#3B6EF5", "#A78BFA", "#C58BD9", "#F472B6", "#9B2C38", "#A8571F", "#9A7420", "#1F7A50", "#23479E", "#5B3FA6"];
function oiRgba(h, a) { return "rgba(" + parseInt(h.slice(1, 3), 16) + "," + parseInt(h.slice(3, 5), 16) + "," + parseInt(h.slice(5, 7), 16) + "," + a + ")"; }
function oiObj(x) { return x && typeof x === "object" && !Array.isArray(x) ? x : {}; }
function oiO(k) { return oiObj(oiObj(oiStoreGet("indp", null))[k]); }
function oiIv(o, k, q) { var v = oiObj(o.i)[q]; return v === undefined ? oiObj(OI_K[k].i)[q] : v; }
function oiPl(o, k, q) { var d = OI_K[k].p.filter(function (x) { return x[0] === q; })[0], s = oiObj(oiObj(o.p)[q]), h = s.c || d[2] || o.c || "#C9CDD4",
    a = s.a === undefined ? d[3] : s.a, off = s.off === undefined ? !!d[5] : !!s.off;
  return {h: h, a: a, w: s.w || d[4] || 1, off: off, c: off ? "rgba(0,0,0,0)" : a === 1 ? h : oiRgba(h, a)}; }
//: « Indicator values on the scale » (the chart's settings, lot 4) turns on those he left as they came
function oiFlag(o, k, f) { return o[f] !== undefined ? !!o[f] : f === "lg" || !!OI_K[k].sc || OI_K[k].sc !== undefined && !!oiCs("iv"); }
//: SHOWN AT THIS UNIT (its Visibility): minutes under an hour, hours under a day, days from there
function oiVis(o) { var g = OI_U < 3600 ? ["m", 60] : OI_U < 86400 ? ["h", 3600] : ["d", 86400], v = oiObj(o.v)[g[0]], n = OI_U / g[1];
  return !v || !v.off && n >= v.a && n <= v.b; }
function oiAnchor(o) { var a = oiIv(o, "vwap", "a"); return a !== "auto" ? a : OI_U < 14400 ? "d" : OI_U < 86400 ? "w" : OI_U < 604800 ? "m" : "y"; }
function oiInp(o, k) { var s = oiObj(OI_K[k].i).s, q = oiIv(o, k, "s");
  return (OI_K[k].li || []).map(function (x) { return x === "a" ? OI_IN.a[1][oiAnchor(o)] : oiIv(o, k, x); }).join(" ")
    + (s && q !== s ? " " + OI_IN.s[1][q] : ""); }
function oiSrc(d, s) { return d.map(function (k) { return s === "open" ? k.open : s === "high" ? k.high : s === "low" ? k.low
  : s === "hl2" ? (k.high + k.low) / 2 : s === "hlc3" ? (k.high + k.low + k.close) / 3 : s === "ohlc4" ? (k.open + k.high + k.low + k.close) / 4 : k.close; }); }
//: THE MEAN AND THE POPULATION'S DEVIATION OF THE LAST n (TradingView's `ta.sma`, `ta.stdev`), from the n-th candle
function oiMean(xs, n) { var out = [], a = 0, i; for (i = 0; i < xs.length; i++) { a += xs[i]; if (i >= n) a -= xs[i - n]; if (i >= n - 1) out.push(a / n); }
  return out; }
function oiDev(xs, n) { var m = oiMean(xs, n); return m.map(function (v, i) { var q = 0, j; for (j = i; j < i + n; j++) q += (xs[j] - v) * (xs[j] - v);
  return Math.sqrt(q / n); }); }
//: THE AVERAGE TRUE RANGE (`ta.atr`): the true range's mean over n, then Wilder's
function oiAtr(d, n) { var tr = d.map(function (k, i) { var p = i ? d[i - 1].close : null;
    return p === null ? k.high - k.low : Math.max(k.high - k.low, Math.abs(k.high - p), Math.abs(k.low - p)); }), out = [], a = 0, i;
  if (d.length < n) return out;
  for (i = 0; i < n; i++) a += tr[i] / n; out.push(a);
  for (i = n; i < tr.length; i++) { a = (a * (n - 1) + tr[i]) / n; out.push(a); }
  return out; }
//: MACD (`ta.macd`): the two averages' gap, its own average; each with the candle it starts on
function oiMacd(xs, f, s, g) { var a = oiEma(xs, f), b = oiEma(xs, s), at = Math.max(f, s) - 1, m = [], i;
  if (!a || !b) return null;
  for (i = at; i < xs.length; i++) m.push(a[i - f + 1] - b[i - s + 1]);
  return {at: at, m: m, g: oiEma(m, g) || [], gat: at + g - 1}; }
//: VWAP, ITS SUMS TAKEN AGAIN AT EACH ANCHOR (00:00 UTC; Monday; the month's, the quarter's, the year's first day)
function oiAnchorAt(t, a) { if (a === "d" || a === "w") return oiPerStart(t, a === "d" ? OI_DAY : 7 * OI_DAY);
  var d = new Date(t * 1000), y = d.getUTCFullYear(), m = d.getUTCMonth(); return y * 12 + (a === "y" ? 0 : a === "q" ? m - m % 3 : m); }
function oiVwap(d, xs, vol, a) { var at = null, pv = 0, v = 0, out = []; d.forEach(function (k, i) { var s = oiAnchorAt(k.time, a), q = +vol[k.time] || 0;
    if (s !== at) { at = s; pv = 0; v = 0; } pv += xs[i] * q; v += q; out.push(v > 0 ? pv / v : xs[i]); }); return out; }

//: THE INSTANCES ON THE PRICE, IN THE ORDER ADDED; before the first change, the averages kept by the versions before
function oiInds() { var v = oiStoreGet("inds", null);
  if (Array.isArray(v)) return v.filter(function (x) { return x && x.id && OI_K[x.k] && x.i; });
  return oiIndShown().map(function (n) { return {id: "ema" + n, k: "ema", c: OI_EMAS.filter(function (e) { return e[0] === n; })[0][1], i: {n: n}}; }); }
function oiInst(id) { return oiInds().filter(function (x) { return x.id === id; })[0]; }
function oiIndAll() { (window.oiCharts || []).forEach(function (c) { if (c.oiIndN) { try { oiIndOn(c); } catch (e) {} if (c.oiLegend) c.oiLegend(); } }); oiIlDraw(); }
function oiIndPut(xs) { oiStoreSet("inds", xs); oiIndAll(); }
function oiAdd(k, n) { var xs = oiInds(), many = OI_K[k].many, d = oiObj(oiObj(oiStoreGet("indd", null))[k]), x, id, j = 1, has;
  has = function (m) { return xs.some(function (q) { return q.k === k && oiIv(q, k, "n") === m; }); };
  if (many && !n) n = [20, 50, 200, 800].filter(function (m) { return !has(m); })[0] || 9;
  id = k + (many ? n : ""); while (xs.some(function (q) { return q.id === id; })) id = k + n + "_" + (++j);
  x = JSON.parse(JSON.stringify({id: id, k: k, i: Object.assign({}, d.i, many ? {n: n} : {}), p: d.p, v: d.v, sc: d.sc, lg: d.lg}));
  if (many) { if (x.p && x.p.l) delete x.p.l.c;
    x.c = (k === "ema" ? OI_EMAS.filter(function (e) { return e[0] === n; }).map(function (e) { return e[1]; }) : []).concat(OI_FREE).filter(function (c, i, all) {
      return i === all.length - 1 || !xs.some(function (q) { return oiPl(q, q.k, OI_K[q.k].p[0][0]).h === c; }); })[0]; }
  xs.push(x); oiIndPut(xs); }
function oiFresh(k) { var d = oiObj(oiStoreGet("indd", null))[k], all = oiObj(oiStoreGet("indp", null)), r;
  if (!d || all[k]) return; all[k] = JSON.parse(JSON.stringify(d)); if (d.r) { r = oiI3Get("oi.ind3r"); r[k] = d.r; oiI3Put("oi.ind3r", r); delete all[k].r; }
  oiStoreSet("indp", all); }
function oiGone(id) { if (OI_SD && OI_SD.id === id) oiSdClose();
  if (oiInst(id)) oiIndPut(oiInds().filter(function (x) { return x.id !== id; }));
  else if (id === "vol") oiVolOn(false); else oiI3Set(id, false); }
function oiEye(id) { var x = oiInst(id), xs, h;
  if (x) { xs = oiInds(); xs.forEach(function (q) { if (q.id === id) { if (q.hid) delete q.hid; else q.hid = 1; } }); oiIndPut(xs); return; }
  h = oiI3HidE(); if (h[id]) delete h[id]; else h[id] = 1; oiI3Put("oi.ind3h", h); oiVolAll(); oiI3All(); }

function oiIndCalc(c, x, d) { var o = {}, k = x.k, n = oiIv(x, k, "n"), xs = oiSrc(d, oiIv(x, k, "s")), at = n - 1, m, s, v;
  if (k === "ema") o.l = {at: at, v: oiEma(xs, n) || []};
  else if (k === "sma") o.l = {at: at, v: oiMean(xs, n)};
  else if (k === "vwap") { v = {}; (c.oiVol ? c.oiVol.data() : []).forEach(function (q) { v[q.time] = q.value; });
    o.l = {at: 0, v: c.oiVol ? oiVwap(d, xs, v, oiAnchor(x)) : []}; }
  else { m = oiMean(xs, n); s = oiDev(xs, n); v = oiIv(x, k, "dev"); o.m = {at: at, v: m};
    o.u = {at: at, v: m.map(function (q, i) { return q + v * s[i]; })}; o.d = {at: at, v: m.map(function (q, i) { return q - v * s[i]; })}; }
  return o; }
function oiIndData(c) { var d = c.oiSeries.data(); OI_U = c.oiP.tf_s || 14400;
  Object.keys(c.oiIndN || {}).forEach(function (id) { var N = c.oiIndN[id]; if (N.off) return;
    N.v = oiIndCalc(c, N.x, d); Object.keys(N.s).forEach(function (q) { var w = N.v[q];
      N.s[q].setData(w.v.map(function (y, i) { return {time: d[i + w.at].time, value: y}; })); }); });
  if (window.oiI3Tick) window.oiI3Tick(c); oiLgInds(c); }
function oiIndOn(c) { OI_U = c.oiP.tf_s || 14400;
  Object.keys(c.oiIndN || {}).forEach(function (id) { var s = c.oiIndN[id].s; Object.keys(s).forEach(function (q) { try { c.removeSeries(s[q]); } catch (e) {} }); });
  c.oiIndN = {};
  oiInds().forEach(function (x) { var N = c.oiIndN[x.id] = {x: x, s: {}, off: !!x.hid || !oiVis(x)}; if (N.off) return;
    //: AN INDICATOR NEVER WIDENS THE FRAME (review 85: the EMA 200 at $0.13–0.22 squeezed ENA's candles into the axis'
    //: lower third) — TradingView's « Scale price chart only »: out of the frame, it is cut
    OI_K[x.k].p.forEach(function (q) { if (q[0] === "b") return; var y = oiPl(x, x.k, q[0]);
      N.s[q[0]] = c.addSeries(LightweightCharts.LineSeries, {color: y.c, lineWidth: y.w, priceLineVisible: false, lineStyle: q[0] === "m" ? 2 : 0,
        lastValueVisible: !y.off && oiFlag(x, x.k, "sc"), crosshairMarkerVisible: false, autoscaleInfoProvider: function () { return null; }}); });
    if (x.k === "bb") N.s.u.attachPrimitive(new OiPrim(function (g) { oiBbFill(c, N, g); })); });
  if (!c.oiDbl && c.subscribeDblClick) { c.oiDbl = 1; c.subscribeDblClick(function (e) { var id = oiLineAt(c, e); if (id) oiSdOpen(id); }); }
  oiIndData(c); }
function oiBbFill(c, N, g) { var f = oiPl(N.x, "bb", "b"), u = N.v && N.v.u, r = c.timeScale().getVisibleLogicalRange(), i, a, z, x, y;
  if (f.off || !u || !r || !u.v.length) return;
  a = Math.max(0, Math.floor(r.from) - u.at); z = Math.min(u.v.length - 1, Math.ceil(r.to) - u.at); if (z <= a) return;
  g.beginPath();
  for (i = a; i <= z; i++) { x = c.timeScale().logicalToCoordinate(i + u.at); y = N.s.u.priceToCoordinate(u.v[i]); if (y === null) return; g.lineTo(x, y); }
  for (i = z; i >= a; i--) { x = c.timeScale().logicalToCoordinate(i + u.at); y = N.s.d.priceToCoordinate(N.v.d.v[i]); if (y === null) return; g.lineTo(x, y); }
  g.closePath(); g.fillStyle = f.c; g.fill(); }
//: THE LINE UNDER A DOUBLE CLICK, within 6 px at its candle (TradingView's: it opens its settings)
function oiLineAt(c, e) { var best = null, i = e && e.logical, at = e && e.paneIndex || 0;
  if (!e || !e.point || i === undefined || i === null) return null;
  if (at) return (c.oiPK || [])[at - 1] || null;
  Object.keys(c.oiIndN || {}).forEach(function (id) { var N = c.oiIndN[id]; Object.keys(N.v || {}).forEach(function (q) { var w = N.v[q], y;
    if (w.v[i - w.at] === undefined) return; y = N.s[q].priceToCoordinate(w.v[i - w.at]); if (y === null) return; y = Math.abs(y - e.point.y);
    if (y <= 6 && (!best || y < best[0])) best = [y, id]; }); });
  return best && best[1]; }

//: VOLUME: shown until he removes it, its two colours
function oiVolOn(v) { oiStoreSet("novol", v ? undefined : 1); var h = oiI3HidE(); delete h.vol; oiI3Put("oi.ind3h", h); if (v) oiFresh("vol"); oiVolAll(); oiIlDraw(); }
function oiVolAll() { (window.oiCharts || []).forEach(function (c) { oiVolSty(c); if (c.oiLegend) c.oiLegend(); }); }
function oiVolCol(up) { return oiPl(oiO("vol"), "vol", up ? "up" : "dn").c; }
//: `p`: the payload of a chart being drawn, before it is the chart's own (its unit judges the Visibility)
function oiVolSty(c, p) { if (!c.oiVol) return; var up = oiVolCol(true), dn = oiVolCol(false), by = {}; p = c.oiP || p; if (p) OI_U = p.tf_s || 14400;
  c.oiSeries && c.oiSeries.data().forEach(function (k) { by[k.time] = k.close >= k.open; });
  c.oiVol.setData(c.oiVol.data().map(function (q) { return {time: q.time, value: q.value, color: (by[q.time] === undefined ? /61, ?214/.test(q.color) : by[q.time]) ? up : dn}; }));
  c.oiVol.applyOptions({visible: !oiStoreGet("novol", 0) && !oiI3Hid().vol}); }
function oiVn(x) { var a = Math.abs(x), u = [[1e9, "B"], [1e6, "M"], [1e3, "K"]], i;
  for (i = 0; i < 3; i++) if (a >= u[i][0] * (i ? .999995 : 1)) return (x / u[i][0]).toFixed(2) + u[i][1];
  return (+x).toFixed(a >= 10 ? 0 : 2); }

//: THE LEGEND'S ROWS OF THE PRICE: Volume, then each instance, their figures at the crosshair's candle or the last one
function oiLgCount() { return (oiStoreGet("novol", 0) ? 0 : 1) + oiInds().length + (oiI3Count() - (oiI3On().rsi ? 1 : 0)); }
function oiLgVals(c, i, b) { c.oiLgI = i; c.oiLgUp = b.close >= b.open; oiLgInds(c); }
function oiLgInds(c) { var box = document.getElementById("oiindl"), xs = [], hid, i, q; if (!box || !c || !c.oiSeries || !c.oiP) return;
  OI_U = c.oiP.tf_s || 14400; hid = oiI3Hid(); i = c.oiLgI === undefined ? c.oiSeries.data().length - 1 : c.oiLgI;
  if (c.oiVol && !oiStoreGet("novol", 0)) { q = c.oiVol.dataByIndex(i);
    xs.push({id: "vol", n: "Vol", inp: c.oiP.coin.split(":").pop(), off: !!hid.vol, v: q && oiFlag(oiO("vol"), "vol", "lg") ? '<em class="' + (c.oiLgUp === false ? "neg" : "pos") + '">' + oiVn(q.value) + "</em>" : ""}); }
  oiInds().forEach(function (x) { var N = (c.oiIndN || {})[x.id], v = "";
    if (N && N.v && oiFlag(x, x.k, "lg")) v = OI_K[x.k].p.map(function (p) { var w = N.v[p[0]], y = w && w.v[i - w.at], s = oiPl(x, x.k, p[0]);
      return y === undefined || s.off ? "" : '<em style="color:' + s.h + '">' + oiPrice(y) + "</em>"; }).join("");
    xs.push({id: x.id, n: OI_K[x.k].sh || OI_K[x.k].n, inp: oiInp(x, x.k), ma: 1, off: !!x.hid || !oiVis(x), v: v, na: N && N.v && !oiFlat(N.v) ? "Not available" : ""}); });
  oiLg(box, xs); }
function oiFlat(v) { return Object.keys(v).some(function (q) { return v[q].v.length; }); }

//: A PANE'S STYLE; MACD AND ATR COMPUTED ON THE CHART'S OWN CANDLES
function oiP5Sty(c, k) { var s = oiP5S(c, k), o = oiO(k), l = OI_K[k].p[0][0] === "l" && oiPl(o, k, "l"), g = k === "macd" && oiPl(o, k, "g"); if (!s) return;
  if (l) s.applyOptions({color: l.c, lineWidth: l.w});
  if (g) c.oiPE[k][1].applyOptions({color: g.c, lineWidth: g.w});
  s.applyOptions({lastValueVisible: oiFlag(o, k, "sc") && !s.oiSm}); }
//: A GAP OF PRICES WRITTEN WITH ONE DECIMAL MORE THAN THE PRICE ON SCREEN (seen served on BTC: « $193.80367 » beside $47,512)
function oiGapDec(px) { return Math.min(8, (oiPrice(px).split(".")[1] || "").length + 1); }
function oiP5Calc(c, k) { var s = c.oiPS && c.oiPS[k], d = c.oiSeries.data(), A = OI_BAND[k], t = oiTick(c), o = oiO(k), by = {}, pts = [], n, r; if (!s) return;
  OI_PX_X = 1000 / t; OI_PX_D = oiGapDec(d.length ? d[d.length - 1].close : 0);
  if (k === "atr") { n = oiIv(o, k, "n"); pts = oiAtr(d, n).map(function (v, i) { return {time: d[i + n - 1].time, v: v}; }); }
  else { r = oiMacd(oiSrc(d, oiIv(o, k, "s")), oiIv(o, k, "f"), oiIv(o, k, "sl"), oiIv(o, k, "sg"));
    if (r) pts = r.m.map(function (v, i) { var g = r.g[i + r.at - r.gat]; return {time: d[i + r.at].time, v: v, g: g, h: g === undefined ? undefined : v - g}; });
    var up = oiPl(o, k, "up").c, dn = oiPl(o, k, "dn").c, sg = pts.filter(function (x) { return x.g !== undefined; });
    c.oiPE[k][0].setData(sg.map(function (x) { return {time: x.time, value: A + x.h * OI_PX_X, color: x.h >= 0 ? up : dn}; }));
    c.oiPE[k][1].setData(sg.map(function (x) { return {time: x.time, value: A + x.g * OI_PX_X}; })); }
  s.setData(pts.map(function (x) { by[x.time] = x; return {time: x.time, value: A + x.v * OI_PX_X}; }));
  c.oiPD[k] = pts.length ? {by: by, last: pts[pts.length - 1], first: pts[0].time, from: null} : {na: 1};
  oiP5Legs(c, c.oiHovT || null); }

//: THE INDICATORS DIALOG (§2.4; `indicators-1280`, `indicators-search-1280`, `indicators-sheet-400`): one list under a
//: search, his starred ones first; a press adds or removes, the dialog stays open; « ema 200 » adds that length. A sheet
//: on a phone, its « Done »
var OI_X = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"></path></svg>', OI_IL = null, OI_SD = null,
    OI_CK = '<svg class="ck" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"></path></svg>',
    OI_PLUS = '<svg class="pl" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"></path></svg>',
    OI_STAR = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8L3.6 9.7l5.8-.8z"></path></svg>';
function oiIlOn(k) { return k === "vol" ? !oiStoreGet("novol", 0) : OI_K[k].li && ["vwap", "bb"].indexOf(k) >= 0 ? !!oiInst(k) : !!oiI3On()[k]; }
function oiIlHit(k, q) { var n = OI_K[k].n.toLowerCase(), w = n.split(/\s+/).map(function (x) { return x.charAt(0); }).join("");
  return !q || n.indexOf(q) === 0 || n.indexOf(" " + q) >= 0 || w.indexOf(q) === 0 || (" " + (OI_K[k].al || "")).indexOf(" " + q) >= 0; }
//: WHAT THE SEARCH KEEPS: [section, [[kind, length or 0]]], his starred ones their own section first
function oiIlRows(q, c, fav) { var m = /^([a-z ]*[a-z])\s*(\d+)$/.exec(q), n = m ? +m[2] : 0; if (n < 1 || n > 1000) m = null;
  function ok(k) { return !!OI_K[k] && oiP5Has(c, k) && (m && OI_K[k].many ? oiIlHit(k, m[1]) : oiIlHit(k, q)); }
  return [["Favourites", fav.filter(function (k) { return !q; })]].concat(OI_SECS).map(function (s) { var out = [];
    s[1].filter(ok).forEach(function (k) { if (m && OI_K[k].many) out.push([k, n]); out.push([k, 0]); }); return [s[0], out]; })
    .filter(function (s) { return s[1].length; }); }
function oiIlRow(k, n, q, fav) { var K = OI_K[k], t = K.n + (n ? " " + n : ""), xs = K.many ? oiInds().filter(function (x) { return x.k === k; }) : [],
    on = n ? xs.some(function (x) { return oiIv(x, k, "n") === n; }) : !K.many && !K.tool && oiIlOn(k), l = t.toLowerCase(),
    i = !q ? -1 : l.indexOf(q) === 0 ? 0 : l.indexOf(" " + q) >= 0 ? l.indexOf(" " + q) + 1 : -1;
  return '<div class="ir' + (n ? " hit" : "") + '"><button type="button" class="is' + (fav.indexOf(k) >= 0 ? " on" : "") + '" data-is="' + k + '" aria-pressed="' + (fav.indexOf(k) >= 0)
    + '" aria-label="Favourite · ' + K.n + '">' + OI_STAR + '</button><button type="button" class="ib" data-ib="' + k + '" data-n="' + (n || "") + '"' + (K.tool ? ' data-tool="' + k + '"' : "")
    + (K.many && !n || K.tool ? "" : ' aria-pressed="' + on + '"') + '><span' + (q && !n ? ' class="lo"' : "") + ">" + (i < 0 ? t : t.slice(0, i) + "<b>" + t.slice(i, i + q.length) + "</b>" + t.slice(i + q.length))
    + "</span>" + (K.many && !n && xs.length ? '<em aria-label="' + xs.length + ' on the chart">' + xs.length + "</em>" : "") + (on ? OI_CK : K.many ? OI_PLUS : "") + "</button></div>"; }
function oiFavs() { var v = oiStoreGet("istar", null); return Array.isArray(v) ? v : []; }
function oiIlDraw() { if (!OI_IL) return; var q = OI_IL.querySelector("input").value.trim().toLowerCase().replace(/\s+/g, " "), f = document.activeElement, fav = oiFavs(), at,
    box = OI_IL.querySelector(".il"), s = f && box.contains(f) ? (f.dataset.is ? '[data-is="' + f.dataset.is + '"]' : '[data-ib="' + f.dataset.ib + '"][data-n="' + f.dataset.n + '"]') : "";
  box.innerHTML = oiIlRows(q, oiI3Chart(), fav).map(function (x) { return '<div class="ih">' + x[0] + "</div>" + x[1].map(function (r) { return oiIlRow(r[0], r[1], q, fav); }).join(""); }).join("")
    || '<div class="ih">No results</div>';
  if (s && (at = box.querySelector(s))) at.focus({preventScroll: true}); }
//: ON A PHONE THE SYSTEM'S BACK CLOSES THE SHEET, NOT THE PAGE (build rule 7): one entry while a sheet is open, taken back
//: once none is (a sheet opened from another keeps it)
var OI_BK = false;
function oiBackOn() { if (OI_BK || !oiP5Phone()) return; try { history.pushState({oii3: 1}, ""); OI_BK = true; } catch (e) {} }
function oiBack() { if (OI_BK) setTimeout(function () { if (OI_BK && !OI_IL && !OI_SD && !window.oiCsUp) { OI_BK = false; history.back(); } }, 0); }
window.addEventListener("popstate", function () { if (!OI_BK) return; OI_BK = false; if (window.oiCsUp) window.oiCsCancel(); if (OI_SD) oiSdCancel(); oiIlClose(); });
function oiIlClose() { if (!OI_IL) return; OI_IL.remove(); OI_IL = null; oiBack(); document.documentElement.classList.remove("ilon"); var b = document.querySelector(".indb");
  if (b) { b.setAttribute("aria-expanded", "false"); b.focus({preventScroll: true}); } }
function oiHost() { return document.fullscreenElement || document.webkitFullscreenElement || document.body; }
function oiIlOpen() { if (OI_IL) return; if (window.oiCsUp) window.oiCsCancel(); if (OI_SD) oiSdCancel(); var w = document.createElement("div"); w.className = "i3d ilw";
  w.innerHTML = '<div class="ild" role="dialog" aria-modal="true" aria-label="Indicators"><i class="hd"></i><div class="dh"><h2>Indicators</h2><button type="button" class="dx" data-ilx aria-label="Close">' + OI_X
    + '</button><button type="button" class="dn" data-ilx>Done</button></div><label class="iq"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5"></circle><path d="M16 16l4.5 4.5"></path></svg>'
    + '<input type="text" placeholder="Search" aria-label="Search" autocomplete="off" spellcheck="false" enterkeyhint="done"></label><div class="il"></div></div>';
  oiHost().appendChild(w); oiBackOn(); OI_IL = w; document.documentElement.classList.add("ilon"); oiKeep(w);
  var i = w.querySelector("input"), b = document.querySelector(".indb"); if (b) b.setAttribute("aria-expanded", "true");
  i.addEventListener("input", function () { oiIlDraw(); w.querySelector(".il").scrollTop = 0; });
  w.addEventListener("click", function (e) { var t = e.target, s = t.closest("[data-is]"), r = t.closest("[data-ib]"), v, k, n;
    if (t === w || t.closest("[data-ilx]")) return oiIlClose();
    if (s) { v = oiFavs(); k = s.dataset.is; oiStoreSet("istar", v.indexOf(k) >= 0 ? v.filter(function (x) { return x !== k; }) : v.concat(k)); return oiIlDraw(); }
    if (!r) return; k = r.dataset.ib; n = +r.dataset.n || 0;
    if (OI_K[k].tool) return oiIlClose();
    if (OI_K[k].many) { v = n && oiInds().filter(function (x) { return x.k === k && oiIv(x, k, "n") === n; })[0]; if (v) oiGone(v.id); else oiAdd(k, n); }
    else if (k === "vwap" || k === "bb") { if (oiInst(k)) oiGone(k); else oiAdd(k); }
    else if (k === "vol") oiVolOn(!oiIlOn(k)); else oiI3Set(k, !oiIlOn(k)); });
  w.addEventListener("keydown", function (e) { var all = [].slice.call(w.querySelectorAll(".ib")), j = all.indexOf(document.activeElement);
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); j += e.key === "ArrowDown" ? 1 : -1; if (j < 0) i.focus(); else if (all[j]) all[j].focus(); }
    else if (e.key === "Enter" && e.target === i && all[0]) { e.preventDefault(); if (oiP5Phone()) i.blur(); else if (i.value.trim()) all[0].click(); } });
  oiIlDraw(); if (!oiP5Phone()) i.focus(); }
//: A DIALOG KEEPS ITS KEYS: Tab turns inside it, none of its keys reaches the chart's
function oiKeep(w) { w.addEventListener("keydown", function (e) { e.stopPropagation(); if (e.key !== "Tab") return;
  var f = [].filter.call(w.querySelectorAll("button,input,select"), function (x) { return !x.disabled && x.offsetParent; }), a = f[0], z = f[f.length - 1];
  if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); } else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); } }); }
//: ESCAPE CLOSES THE TOP ONE ALONE (build rule 2), heard before the page's own
window.addEventListener("keydown", function (e) { if (e.key !== "Escape" || !OI_IL && !OI_SD) return; e.stopImmediatePropagation(); e.preventDefault();
  if (OI_SD && OI_SD.el.querySelector(".pp")) return oiPpOff(); if (OI_SD) oiSdCancel(); else oiIlClose(); }, true);
document.addEventListener("click", function (e) { if (e.target.closest && e.target.closest("[data-ind]")) oiIlOpen(); });

//: AN INDICATOR'S SETTINGS (§2.7; `indicator-settings-1280`): Inputs, Style, Visibility; each change drawn at once, Cancel
//: and Escape give back what was there, Ok keeps it
//: A COPY: what is kept, his default included, never changes under a setting being tried (the review of 06fe11754)
function oiCopy(o) { return JSON.parse(JSON.stringify(o)); }
function oiSdGet() { return oiCopy(OI_SD.many ? oiInst(OI_SD.id) || {} : oiO(OI_SD.k)); }
function oiSdPut(o) { if (OI_SD.many) { var xs = oiInds(); if (!xs.some(function (x) { return x.id === OI_SD.id; })) return;
    oiStoreSet("inds", xs.map(function (x) { return x.id === OI_SD.id ? o : x; })); }
  else { var all = oiObj(oiStoreGet("indp", null)); if (o && Object.keys(o).length) all[OI_SD.k] = o; else delete all[OI_SD.k]; oiStoreSet("indp", all); } }
function oiSdRow(v) { var r = oiI3Get("oi.ind3r"); if (v === undefined) delete r[OI_SD.k]; else r[OI_SD.k] = v; oiI3Put("oi.ind3r", r); }
function oiSdLive() { var k = OI_SD.k;
  if (OI_SD.many) return oiIndAll();
  if (k === "vol") return oiVolAll();
  (window.oiCharts || []).forEach(function (c) { if (!c.oiP) return; if (k === "kl" && c.oiI3 && c.oiI3.kl && oiI3On().kl) oiKlDraw(c);
    if (k === "rsi") { if (c.oiRsi) { oiP5Sty(c, k); oiI3RsiData(c); } } else if (c.oiPS && c.oiPS[k]) { oiP5Sty(c, k); oiP5Load(c, k); } });
  oiI3All(); }
function oiSdSet(part, q, v) { var o = oiSdGet(), p = part === "p" ? q.split(".") : null; if (part === "i") (o.i = o.i || {})[q] = v;
  else if (p) { o.p = o.p || {}; (o.p[p[0]] = o.p[p[0]] || {})[p[1]] = v; }
  else if (part === "v") { p = q.split("."); o.v = o.v || {}; var u = OI_VU.filter(function (x) { return x[0] === p[0]; })[0];
    (o.v[p[0]] = o.v[p[0]] || {a: 1, b: u[2]})[p[1]] = v; }
  else o[part] = v;
  oiSdPut(o); oiSdLive(); }
function oiSdBody() { var k = OI_SD.k, K = OI_K[k], o = oiSdGet(), c = oiI3Chart(), h = "", sel, t;
  function row(l, x) { return '<div class="sr"><span class="sl">' + l + "</span>" + x + "</div>"; }
  function num(d, l, v, mn, mx, st, off) { return '<input class="sf" type="number" inputmode="decimal" data-s="' + d + '" aria-label="' + l + '" min="' + mn + '" max="' + mx + '" step="' + st + '" value="' + v + '"' + (off ? " disabled" : "") + ">"; }
  function box(d, l, on, x) { return '<div class="sr"><label class="sc"><input type="checkbox" data-s="' + d + '"' + (on ? " checked" : "") + "><span>" + l + "</span></label>" + (x || "") + "</div>"; }
  sel = function (d, l, all, v) { return '<select class="sf" data-s="' + d + '" aria-label="' + l + '">' + Object.keys(all).map(function (q) { return '<option value="' + q + '"' + (q === v ? " selected" : "") + ">" + all[q] + "</option>"; }).join("") + "</select>"; };
  if (OI_SD.tab === "Inputs") {
    if (k === "vr") h += row("Row size", num("r", "Row size", oiI3Rows("vr"), OI_ROWS_MIN, OI_ROWS_MAX, 1));
    if (k === "svp" || k === "tpo") { t = oiI3Ticks(k); h += row("Row size", sel("rm", "Row size", {auto: "Auto", fixed: "Fixed"}, t ? "fixed" : "auto"))
      + row("Ticks per row", num("r", "Ticks per row", t || (c ? oiAutoTicks(c) : 1), 1, OI_TICKS_MAX, 1, !t)); }
    Object.keys(K.i || {}).forEach(function (q) { var d = OI_IN[q], v = oiIv(o, k, q);
      h += d.length === 1 ? box("i:" + q, d[0], v) : typeof d[1] === "object" ? row(d[0], sel("i:" + q, d[0], d[1], v)) : row(d[0], num("i:" + q, d[0], v, d[1], d[2], d[3])); }); }
  else if (OI_SD.tab === "Style") {
    if (K.md) h += '<div class="sr"><span class="sg" role="group">' + [["heat", "Heat"], ["bars", "Bars"]].map(function (m) { var on = m[0] === oiIv(o, k, K.md);
      return '<button type="button" data-sg="' + m[0] + '" aria-pressed="' + on + '"' + (on ? ' class="on"' : "") + ">" + m[1] + "</button>"; }).join("") + "</span></div>";
    K.p.forEach(function (p) { if (p[6] && p[6] !== oiIv(o, k, K.md || "vt")) return; var y = oiPl(o, k, p[0]);
      h += box("p:" + p[0] + ".off", p[1], !y.off, (!p[2] && K.md ? "" : '<button type="button" class="sw" data-pp="c" data-q="' + p[0] + '" aria-label="' + p[1] + ' colour"><i style="background:' + oiRgba(y.h, Math.max(.15, y.a)) + '"></i></button>')
        + (p[4] ? '<button type="button" class="sw wd" data-pp="w" data-q="' + p[0] + '" aria-label="' + p[1] + ' width"><i style="height:' + y.w + 'px"></i></button>' : "")); });
    if (K.op) { t = Math.round(oiOp(o) * 100); h += '<hr><div class="sr"><span class="sl">Opacity</span><label class="po"><input type="range" min="10" max="100" data-s="op" aria-label="Opacity" value="' + t + '"><b>' + t + "%</b></label></div>"; }
    if (K.sc !== undefined || !K.nv) h += "<hr>" + (K.sc !== undefined ? box("sc", "Value on the scale", oiFlag(o, k, "sc")) : "") + (K.nv ? "" : box("lg", "Value in the legend", oiFlag(o, k, "lg"))); }
  else OI_VU.forEach(function (u) { var v = Object.assign({a: 1, b: u[2]}, oiObj(o.v)[u[0]]);
    h += box("v:" + u[0] + ".off", u[1], !v.off, num("v:" + u[0] + ".a", u[1] + " from", v.a, 1, u[2], 1, v.off) + num("v:" + u[0] + ".b", u[1] + " to", v.b, 1, u[2], 1, v.off)); });
  OI_SD.el.querySelector(".sb").innerHTML = h;
  [].forEach.call(OI_SD.el.querySelectorAll("[data-tab]"), function (b) { var on = b.dataset.tab === OI_SD.tab; b.classList.toggle("on", on); b.setAttribute("aria-selected", on); }); }
//: THE FOCUS BACK ON ITS ROW'S SETTINGS when the keyboard opened it (build rule 5)
function oiSdClose() { if (!OI_SD) return; var k = OI_SD.key && OI_SD.id, b; OI_SD.el.remove(); OI_SD = null; oiBack();
  b = k && document.querySelector('.ilg[data-lk="' + k + '"] [data-i3="set"]'); if (b) b.focus({preventScroll: true}); }
function oiSdCancel() { if (!OI_SD) return; var o = JSON.parse(OI_SD.was), now = oiSdGet(); if (OI_SD.many) { if (now.hid) o.hid = 1; else delete o.hid; }
  oiSdPut(o); if (!OI_SD.many) oiSdRow(OI_SD.r);
  if (OI_SD.d) { o = oiObj(oiStoreGet("indd", null)); o[OI_SD.k] = OI_SD.d; oiStoreSet("indd", o); }
  oiSdLive(); oiSdClose(); }
function oiPpOff() { var p = OI_SD && OI_SD.el.querySelector(".pp"); if (p) p.remove(); }
function oiPp(b, html, cls) { var w = OI_SD.el, p = document.createElement("div"), r = b.getBoundingClientRect(), f = w.getBoundingClientRect(); oiPpOff();
  p.className = "pp " + cls; p.innerHTML = html; w.appendChild(p); p.style.left = Math.max(8, Math.min(w.clientWidth - p.offsetWidth - 8, r.right - f.left - p.offsetWidth)) + "px";
  p.style.top = Math.max(8, r.bottom - f.top + 4 + p.offsetHeight > w.clientHeight - 8 ? r.top - f.top - 4 - p.offsetHeight : r.bottom - f.top + 4) + "px"; }
function oiSdOpen(id) { if (OI_SD && OI_SD.id === id) return; if (window.oiCsUp) window.oiCsCancel(); if (OI_SD) oiSdCancel(); oiIlClose();
  var x = oiInst(id), k = x ? x.k : id, K = OI_K[k], w = document.createElement("div"), tabs = (K.i && !K.ni ? ["Inputs"] : []).concat("Style", "Visibility"), t; if (!K || !K.p) return;
  w.className = "i3d sd"; w.setAttribute("role", "dialog"); w.setAttribute("aria-label", K.n);
  w.innerHTML = '<i class="hd"></i><div class="dh"><h2>' + K.n + '</h2><button type="button" class="dx" data-sx="cancel" aria-label="Close">' + OI_X + '</button></div><div class="st" role="tablist">' + tabs.map(function (t) {
    return '<button type="button" role="tab" data-tab="' + t + '">' + t + "</button>"; }).join("") + '</div><div class="sb"></div><div class="sf0"><button type="button" class="df" data-pp="d">Defaults<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10l5 5 5-5"></path></svg></button><i></i>'
    + '<button type="button" data-sx="cancel">Cancel</button><button type="button" class="ok" data-sx="ok">Ok</button></div>';
  t = document.activeElement; t = !!(t && t.closest(".ilg") && t.matches(":focus-visible"));
  oiHost().appendChild(w); oiBackOn(); OI_SD = {key: t, id: id, k: k, many: !!x, el: w, tab: tabs[0], was: JSON.stringify(x || oiO(k)), r: oiI3Get("oi.ind3r")[k]}; oiKeep(w); oiSdBody();
  w.addEventListener("click", oiSdClick); w.addEventListener("input", oiSdInput); w.addEventListener("change", oiSdInput);
  w.querySelector("[data-tab]").focus({preventScroll: true}); }
function oiSdClick(e) { var t = e.target, b = t.closest("[data-pp]"), x = t.closest("[data-sx]"), tab = t.closest("[data-tab]"), c = t.closest("[data-c]"), g = t.closest("[data-w]"), d = t.closest("[data-d]"), sg = t.closest("[data-sg]"), o, y, all, k = OI_SD.k;
  if (x) { if (x.dataset.sx === "ok") oiSdClose(); else oiSdCancel(); return; }
  if (sg) { oiPpOff(); oiSdSet("i", OI_K[k].md, sg.dataset.sg); return oiSdBody(); }
  if (tab) { oiPpOff(); OI_SD.tab = tab.dataset.tab; oiSdBody(); return; }
  if (b) { o = OI_SD.el.querySelector(".pp"); if (o && OI_SD.pp === b) return oiPpOff(); OI_SD.pp = b; OI_SD.q = b.dataset.q; y = b.dataset.q && oiPl(oiSdGet(), k, b.dataset.q);
    if (b.dataset.pp === "c") oiPp(b, '<div class="pg">' + OI_PAL.map(function (h) { return '<button type="button" data-c="' + h + '" aria-label="' + h + '"' + (h === y.h.toUpperCase() ? ' class="on"' : "") + ' style="background:' + h + '"></button>'; }).join("")
        + '</div><label class="po">Opacity<input type="range" min="0" max="100" data-s="p:' + b.dataset.q + '.a" value="' + Math.round(y.a * 100) + '"><b>' + Math.round(y.a * 100) + "%</b></label>", "pc");
    else if (b.dataset.pp === "w") oiPp(b, [1, 2, 3, 4].map(function (n) { return '<button type="button" data-w="' + n + '" aria-label="' + n + ' px"' + (n === y.w ? ' class="on"' : "") + '><i style="height:' + n + 'px"></i></button>'; }).join(""), "pw");
    else oiPp(b, '<button type="button" data-d="reset">Reset</button><button type="button" data-d="save">Save as default</button>', "pd");
    return; }
  if (c) { oiSdSet("p", OI_SD.q + ".c", c.dataset.c); oiPpOff(); return oiSdBody(); }
  if (g) { oiSdSet("p", OI_SD.q + ".w", +g.dataset.w); oiPpOff(); return oiSdBody(); }
  if (d) { all = oiObj(oiStoreGet("indd", null)); o = oiSdGet(); oiPpOff();
    if (d.dataset.d === "save") { all[k] = {i: o.i, p: o.p, v: o.v, sc: o.sc, lg: o.lg, op: o.op, r: oiI3Get("oi.ind3r")[k]}; OI_SD.d = null; oiStoreSet("indd", all); return; }
    if (all[k]) OI_SD.d = oiCopy(all[k]); delete all[k]; oiStoreSet("indd", all); oiSdPut(OI_SD.many ? {id: o.id, k: k, c: o.c, i: OI_K[k].many ? {n: oiIv(o, k, "n")} : {}, hid: o.hid} : {}); if (!OI_SD.many) oiSdRow(); oiSdLive(); return oiSdBody(); }
  if (!t.closest(".pp")) oiPpOff(); }
function oiSdInput(e) { var t = e.target, s = t.dataset.s, at, part, q, v, ch = e.type === "change"; if (!s) return; at = s.indexOf(":"); part = at < 0 ? s : s.slice(0, at); q = s.slice(at + 1);
  if (t.type === "checkbox") { if (!ch) return; v = t.checked; if (/\.off$/.test(q)) v = !v; else if (part === "i") v = v ? 1 : 0; oiSdSet(part, q, v); if (part === "v") oiSdBody(); return; }
  if (t.type === "range") { t.nextSibling.textContent = t.value + "%"; oiSdSet(part, q, t.value / 100); if (ch || part === "op") return; at = OI_SD.pp && OI_SD.pp.firstChild; if (at) at.style.background = oiRgba(oiPl(oiSdGet(), OI_SD.k, OI_SD.q).h, Math.max(.15, t.value / 100)); return; }
  if (t.tagName === "SELECT") { if (!ch) return; if (part === "rm") { oiSdRow(t.value === "auto" ? undefined : oiAutoTicks(oiI3Chart())); oiSdLive(); return oiSdBody(); } return oiSdSet(part, q, t.value); }
  v = t.value === "" ? NaN : +t.value; if (t.step === "1" && v % 1) v = NaN;
  if (v >= +t.min && v <= +t.max) { t.classList.remove("bad"); if (part === "r") { oiSdRow(v); oiSdLive(); } else oiSdSet(part, q, v); }
  else if (ch) { t.classList.remove("bad"); oiSdBody(); } else t.classList.add("bad"); }
window.oiIndOn = oiIndOn; window.oiIndData = oiIndData; window.oiVolSty = oiVolSty; window.oiVolCol = oiVolCol; window.oiLgInds = oiLgInds;
window.oiLgVals = oiLgVals; window.oiLgCount = oiLgCount; window.oiIlDraw = oiIlDraw; window.oiInds = oiInds;
"""


#: FRAMING 106, LOT 7 (the mock-ups Vincent validated on 2026-12-21, `default-1280`, `default-400`,
#: `indicator-settings-1280`; framing 104's rule): THE OPEN INTEREST BY PRICE AND THE LIQUIDATION LEVELS, read from the
#: desk (`/api/asset/levels`, `oi_levels.page`) once one of them is on, or by Market data's Positioning: one read for
#: both, kept a minute. A market not collected has neither (`panes.lv`)
LV_JS = r"""
var OI_LVC = {}, OI_LV_FULL = .03, OI_LV_MIN = .005, OI_LV_LIQ = .01;
//: ITS AGE GOES ON IN THE BROWSER, the desk answering or not: dimmed past 30 minutes, « Not available » past six hours
function oiLvAge(j) { if (!j || j.age_min === undefined) return j; if (j.got === undefined) { j.got = Date.now(); j.age0 = j.age_min; }
  j.age_min = j.age0 + Math.floor((Date.now() - j.got) / 60000); j.state = j.age_min > 360 ? "na" : j.age_min > 30 ? "stale" : j.state === "stale" ? "stale" : "read"; return j; }
function oiLvRead(url) { var e = OI_LVC[url], now = Date.now();
  if (!e || now - e.at >= 55000) { e = OI_LVC[url] = {at: now, p: fetch(url).then(function (r) { if (!r.ok) throw r.status; return r.json(); }).then(oiLvAge)};
    e.p.catch(function () { if (OI_LVC[url] === e) delete OI_LVC[url]; }); }
  return e.p; }
//: READ WHILE ONE IS ON; a read that fails keeps what is drawn, whose own age then says it (`stale`)
function oiLvOn(c) { var on = oiI3On(), u = c.oiP && c.oiP.panes && c.oiP.panes.lv; if (!u || !(on.oip || on.liq)) return;
  oiLvRead(u).then(function (j) { c.oiLv = j; }, function () { c.oiLv = c.oiLv ? oiLvAge(c.oiLv) : {state: "na"}; }).then(function () { if ((window.oiCharts || []).indexOf(c) < 0) return; oiI3Paint(c); oiI3Legend(c); });
  if (!c.oiLvP) { c.oiLvP = new OiLvTags(c); c.oiSeries.attachPrimitive(c.oiLvP); } }
function oiLvGood(c) { var j = c && c.oiLv; return j && (j.state === "read" || j.state === "stale") ? j : null; }
function oiLvSeen(c, k) { return !!(oiI3On()[k] && !oiI3Hid()[k] && oiLvGood(c) && oiLvRow(c, k)); }
function oiLvNa(c) { return c && c.oiLv && c.oiLv.state === "na" ? {na: 1} : null; }
//: ITS ROW IN THE LEGEND: none on a market not collected, nor Liquidations with no level (the mock-up `hype-1280`)
function oiLvRow(c, k) { if (k !== "oip" && k !== "liq") return true; var j = c && c.oiLv;
  return !!(c && c.oiP && c.oiP.panes && c.oiP.panes.lv) && !(j && j.state === "none") && !(k === "liq" && oiLvGood(c) && !j.liq_above && !j.liq_below); }
function oiOp(o) { return o.op >= .1 && o.op <= 1 ? o.op : 1; }
//: « $128.5M », one decimal, as every dollar amount beside the chart
function oiLvM(x) { var u = [[1e9, "B"], [1e6, "M"], [1e3, "K"]], i;
  for (i = 0; i < 3; i++) if (x >= u[i][0] * .99995) return "$" + (x / u[i][0]).toFixed(1) + u[i][1];
  return "$" + x.toFixed(0); }
//: WHO HOLDS A WALL: « Longs », « Shorts », its share when under 90 % (« Shorts 65% »)
function oiLvWho(w) { var s = Math.max(w.longs, 1 - w.longs); return (w.longs >= .5 ? "Longs" : "Shorts") + (s < .9 ? " " + Math.round(s * 100) + "%" : ""); }
function oiLvCol(w) { return oiPl(oiO("oip"), "oip", w.longs >= .5 ? "lo" : "sh"); }
function oiLvWalls(j) { return [j.wall_above, j.wall_below].filter(Boolean); }
function oiLvLiqs(j) { return [j.liq_above, j.liq_below].filter(Boolean); }
function oiLvVals(c, k) { var j = oiLvGood(c); if (!j || k !== "oip" && k !== "liq" || !oiFlag(oiO(k), k, "lg")) return "";
  return (k === "oip" ? oiLvWalls(j) : oiLvLiqs(j)).map(function (w) { return '<em style="color:' + (k === "oip" ? oiLvCol(w) : oiPl(oiO("liq"), "liq", "l")).h + '">' + oiLvM(w.usd) + "</em>"; }).join(""); }
//: BEHIND THE CANDLES. HEAT: each 0.5 % row its share of the market's open interest, full at 3 %, none drawn under
//: 0.5 %, fading over the plot's right 55 % (the positions held now, not a history); the walls stronger, a line and an
//: edge in their holder's colour. BARS: longs then shorts from the right edge. LIQUIDATIONS: bars from the left edge.
//: A read over 30 minutes old is dimmed
function oiLvDraw(c, g, W) { var j = oiLvGood(c), s = c.oiSeries, o, dim, pr, wp, walls; if (!j) return; dim = j.state === "stale" ? .4 : 1;
  function band(lo, hi, f) { var a = s.priceToCoordinate(hi), b = s.priceToCoordinate(lo); if (a === null || b === null) return;
    a = Math.round(a); b = Math.round(b); f(a, Math.max(1, b - a)); }
  function same(r, ws) { return ws.some(function (w) { return Math.abs(r[0] / w.low - 1) < 5e-4; }); }
  g.save();
  if (oiLvSeen(c, "oip")) { o = oiO("oip"); pr = oiPl(o, "oip", "pr"); wp = oiPl(o, "oip", "w"); walls = wp.off ? [] : oiLvWalls(j);
    var x0 = W * .45, op = oiOp(o) * dim, lo = oiPl(o, "oip", "lo"), sh = oiPl(o, "oip", "sh");
    if (oiIv(o, "oip", "st") === "bars") { var full = W * .18, bars = j.heat.filter(function (r) { return !same(r, walls); }).map(function (r) { return [r[0], r[1], r[2], r[3], .4]; })
        .concat(walls.map(function (w) { return [w.low, w.high, w.usd * w.longs, w.usd * (1 - w.longs), .95]; }));
      bars.forEach(function (r) { var len = full * Math.min(1, (r[2] + r[3]) / j.oi_usd / OI_LV_FULL), la = len * r[2] / (r[2] + r[3]);
        band(r[0], r[1], function (y, h) { h = Math.max(1, h - 1); g.globalAlpha = r[4] * op;
          if (!lo.off) { g.fillStyle = lo.c; g.fillRect(W - la, y, la, h); } if (!sh.off) { g.fillStyle = sh.c; g.fillRect(W - len, y, len - la, h); } }); });
      g.globalAlpha = 1; }
    else { var fade = function (h, a) { var q = g.createLinearGradient(x0, 0, W, 0); [[0, 0], [.2, .35], [.45, .8], [.6, 1], [1, 1]].forEach(function (x) { q.addColorStop(x[0], oiRgba(h, +(a * x[1]).toFixed(3))); }); return q; };
      if (!pr.off) { j.heat.forEach(function (r) { var q = (r[2] + r[3]) / j.oi_usd; if (q < OI_LV_MIN || same(r, walls)) return;
          band(r[0], r[1], function (y, h) { g.fillStyle = fade(pr.h, (.03 + .27 * Math.min(1, q / OI_LV_FULL)) * op * pr.a); g.fillRect(x0, y, W - x0, h); }); });
        walls.forEach(function (w) { band(w.low, w.high, function (y, h) { g.fillStyle = fade(pr.h, .62 * op * pr.a); g.fillRect(x0, y, W - x0, h); }); }); }
      walls.forEach(function (w) { var col = oiLvCol(w), y = s.priceToCoordinate(w.price); if (col.off || y === null) return;
        g.fillStyle = fade(col.h, op * col.a); g.fillRect(x0, Math.round(y), W - x0, wp.w);
        band(w.low, w.high, function (a, h) { g.fillStyle = oiRgba(col.h, op * col.a); g.fillRect(W - 3, a + 1, 3, Math.max(2, h - 2)); }); }); } }
  if (oiLvSeen(c, "liq")) { var l = oiPl(oiO("liq"), "liq", "l"), ls = oiLvLiqs(j), bar = function (r, usd, a) {
      band(r[0], r[1], function (y, h) { g.fillStyle = oiRgba(l.h, a * dim * l.a); g.fillRect(0, y, W * .08 * Math.min(1, usd / j.oi_usd / OI_LV_LIQ), Math.max(1, h - 1)); }); };
    if (!l.off) { j.liq.forEach(function (r) { if (!same(r, ls)) bar(r, r[2] + r[3], .22); }); ls.forEach(function (w) { bar([w.low, w.high], w.usd, .85); }); } }
  g.restore(); }

//: THEIR PRICES ON THE AXIS, OUTLINED (the axis's rules, the second tier: a fact of the market is never filled). Each at
//: its line, moved 9 px at the most to stay clear of the last price, of his own tags and of the key levels; with no room
//: there it is not written, its line stays
function oiLvTagsOf(c) { var j = oiLvGood(c), out = [], l; if (!j) return out;
  if (oiLvSeen(c, "oip") && oiFlag(oiO("oip"), "oip", "sc") && !oiPl(oiO("oip"), "oip", "w").off) oiLvWalls(j).forEach(function (w) { l = oiLvCol(w); if (!l.off) out.push({price: w.price, col: l.h}); });
  if (oiLvSeen(c, "liq") && oiFlag(oiO("liq"), "liq", "sc")) { l = oiPl(oiO("liq"), "liq", "l"); if (!l.off) oiLvLiqs(j).forEach(function (w) { out.push({price: w.price, col: l.h}); }); }
  return out; }
function oiLvPlace(ys, busy, H) { var got = busy.slice(), h = 20;
  return ys.map(function (y) { var i, k, at; if (y === null || y < 0 || y > H) return null;
    for (i = 0; i <= 9; i++) for (k = i ? -1 : 1; k <= 1; k += 2) { at = Math.round(y + k * i);
      if (at >= h / 2 && at <= H - h / 2 && !got.some(function (b) { return at + h / 2 > b[0] && at - h / 2 < b[1]; })) { got.push([at - h / 2, at + h / 2]); return at; } }
    return null; }); }
function oiLvLay(c) { var s = c.oiSeries, H = c.paneSize().height, d = s.data(), busy = [], xs = oiLvTagsOf(c), at, y;
  function add(p, dn) { y = s.priceToCoordinate(p); if (y !== null) busy.push([y - 10, y + 10 + (dn || 0)]); }
  if (c.oiLast && d.length) add(d[d.length - 1].close, c.oiCount ? 17 : 0);
  (c.oiTags && c.oiTagYs || []).forEach(function (v) { busy.push([v - 10, v + 10]); });
  Object.keys(c.oiHeld || {}).forEach(function (k) { var o = c.oiHeld[k].options(); if (o.axisLabelVisible) add(o.price); });
  (c.oiI3L || []).forEach(function (q) { add(q.options().price); });
  at = oiLvPlace(xs.map(function (x) { return s.priceToCoordinate(x.price); }), busy, H);
  xs.forEach(function (x, i) { x.at = at[i]; }); xs = xs.filter(function (x) { return x.at !== null; });
  c.oiLvYs = xs.map(function (x) { return x.at; }); return xs; }
function OiLvTags(c) { this.c = c; }
OiLvTags.prototype.attached = function (a) { this.a = a; };
OiLvTags.prototype.detached = function () { this.a = null; };
OiLvTags.prototype.priceAxisPaneViews = function () { var me = this; return [{zOrder: function () { return "top"; }, renderer: function () { return {draw: function (t) {
  t.useMediaCoordinateSpace(function (sc) { var g = sc.context, W = sc.mediaSize.width, L = me.c.options().layout;
    oiLvLay(me.c).forEach(function (x) { g.fillStyle = L.background.color; g.fillRect(1, x.at - 9.5, W - 2, 19); g.strokeStyle = x.col; g.lineWidth = 1; g.strokeRect(1.5, x.at - 8.5, W - 3, 17);
      g.fillStyle = x.col; g.font = L.fontSize + "px " + L.fontFamily; g.textAlign = "left"; g.textBaseline = "middle"; g.fillText(oiPrice(x.price), 10, x.at + .5); }); }); }}; }}]; };
window.oiLvRead = oiLvRead; window.oiLvAge = oiLvAge; window.oiLvM = oiLvM; window.oiLvWho = oiLvWho;
"""
