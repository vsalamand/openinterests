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
#: THE MENU AND THE LEGEND (the mock-ups' `IND`): key, TradingView's name, the legend's short name and inputs, settings
MENU = (("vr", "Volume profile visible range", "VRVP", "Up/Down 70",
         "Volume Up/Down · Value area 70% · Width 30%"),
        ("svp", "Session volume profile", "SVP", "Up/Down 70",
         "Session Week · Row size Auto · Volume Up/Down · Value area 70%"),
        ("tpo", "TPO", "TPO", "70", "Period 1 week · Block size 4 hours · Row size Auto · Value area 70%"),
        ("kl", "Key levels", "Key levels", "",
         "Previous day, week and month high and low · Confluence 0.3%"),
        ("rsi", "Relative Strength Index", "RSI", "14 close", "Length 14 · Source close · Levels 70, 50, 30"))
#: THE PANES OF MARKET DATA'S TILES (framing 88, lot 5, the mock-ups v9b Vincent validated on 2026-12-08: « j'ai dit ok
#: pour le lot 5 »), under « Indicators » in the group « Market data », off by default: key, name, the legend's name, no
#: input, the settings said, the row that opens it (`market_data.ROWS`)
PANES = (("oi", "Open Interest", "Open Interest", "", "Source Hyperliquid · Candles at the chart's unit · USD", "pos"),
         ("cvdp", "CVD Perps", "CVD Perps", "", "Source Binance USDⓈ-M · Cumulative from the first candle in view · USD",
          "prs"),
         ("cvds", "CVD Spot", "CVD Spot", "", "Source Binance spot · Cumulative from the first candle in view · USD", "cvs"),
         ("fund", "Funding", "Funding", "",
          "Source Hyperliquid · 15m and 1h the hourly rate · 4h, D and W the mean of the hours · %/h", "fund"))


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
    OI_KEYS_N = %(keys)d, OI_TPO_S = %(tpo)d, OI_DAY = 86400, OI_I3S = null, OI_ROWS_BY = %(rows_by)s,
    OI_ROWS_MIN = %(rows_min)d, OI_ROWS_MAX = %(rows_max)d, OI_RSI_AT = 1e9, OI_I3DEF = false,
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
function oiProfile(cs, rows, step) {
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
  var pi = oiPoc(tot), va = oiValueArea(tot, pi, OI_VA);
  return {lo: lo, hi: hi, st: st, up: up, dn: dn, tot: tot, pi: pi, ai: va[0], zi: va[1],
          poc: lo + (pi + .5) * st, vah: lo + (va[1] + 1) * st, val: lo + va[0] * st}; }
function oiNice(x) { var e = Math.pow(10, Math.floor(Math.log10(x))), m = x / e;
  return (m >= 5 ? 5 : m >= 2.5 ? 2.5 : m >= 2 ? 2 : 1) * e; }
//: `unit`, the candles' own length: THE INITIAL BALANCE THE SESSION'S FIRST 60 MINUTES, as TradingView's, whatever the
//: block — the candles wholly inside them; none when a candle is longer (the review of 9661b0df: two blocks of 4h made
//: an « Initial balance » of 8 hours)
function oiTpo(cs, start, row, block, unit) {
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
  var tot = p.map(function (r) { return r.length; }), pi = oiPoc(tot), va = oiValueArea(tot, pi, OI_VA);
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
function oiI3Hid() { return oiI3Get("oi.ind3h"); }
function oiI3Count() { var on = oiI3On(); return OI_I3.filter(function (x) { return on[x[0]]; }).length; }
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
  function line(x0, x1, yy, col, dash) { if (yy === null) return; g.save(); g.strokeStyle = col; g.lineWidth = 1;
    g.setLineDash(dash || []); g.beginPath(); g.moveTo(x0, Math.round(yy) + .5); g.lineTo(x1, Math.round(yy) + .5); g.stroke(); g.restore(); }
  function rows(p, x0, wmax, right) { var mx = Math.max.apply(null, p.tot);
    p.tot.forEach(function (t, i) { var a = y(p.lo + (i + 1) * p.st), b = y(p.lo + i * p.st); if (!t || a === null || b === null) return;
      var wd = t / mx * wmax, va = i >= p.ai && i <= p.zi, h = Math.max(1, b - a - 1), wu = wd * p.up[i] / t, x = right ? x0 - wd : x0;
      g.fillStyle = "rgba(21,146,230," + (va ? .6 : .3) + ")"; g.fillRect(x, a + .5, wu, h);
      g.fillStyle = "rgba(251,193,35," + (va ? .6 : .3) + ")"; g.fillRect(x + wu, a + .5, wd - wu, h); }); }
  c.oiDrawn = {};
  if (on.svp && !hid.svp && st.svp && st.svp.ss) st.svp.ss.slice(W < 600 ? -2 : 0).forEach(function (x) {
    var x0 = oiX(c, x.start), x1 = oiX(c, x.start + st.svp.per); if (x0 === null || x1 === null || !x.p) return;
    rows(x.p, x0, (x1 - x0) * .7, false);
    line(x0, x1, y(x.p.poc), "#FF0000"); line(x0, x1, y(x.p.vah), "#B0B0B0", [4, 3]); line(x0, x1, y(x.p.val), "#B0B0B0", [4, 3]); });
  if (on.tpo && !hid.tpo && st.tpo && st.tpo.ss) { var put = [];
    g.font = "600 9px Inter,system-ui,sans-serif"; g.textAlign = "right";
    st.tpo.ss.slice(W < 600 ? -2 : 0).forEach(function (x) { var T = x.p, x0 = oiX(c, x.start), x1 = oiX(c, x.start + st.tpo.per); if (x0 === null || x1 === null || !T) return;
      //: C7 (mock-ups v8c): a block per period stacked from the session's open, letters where a row has room, else one
      //: bar per row; the value area blue, the POC white, the rest grey
      x0 += 1; var mx = Math.max.apply(null, T.tot), cell = Math.min(9, Math.max(.5, (x1 - x0 - 4) / mx)), rh = y(T.r0) - y(T.r0 + T.row),
        big = rh >= 10 && cell >= 6.5;
      T.p.forEach(function (r, j) { var top = y(T.r0 + (j + 1) * T.row), va = j >= T.ai && j <= T.zi,
          col = j === T.pi ? "242,242,240" : va ? "21,146,230" : "128,128,128", op = j === T.pi ? .75 : va ? .42 : .3;
        if (!r.length) return;
        if (!big) { g.fillStyle = "rgba(" + col + "," + op + ")"; g.fillRect(x0, top + .5, Math.max(1, r.length * cell - .6), Math.max(1, rh - 1)); return; }
        r.forEach(function (pi, k) { var xx = x0 + k * cell;
          g.save(); g.textAlign = "center"; g.font = Math.min(10, rh - 1).toFixed(0) + "px Inter,system-ui,sans-serif";
          g.fillStyle = "rgb(" + col + ")"; g.fillText(OI_L48[pi] || "", xx + cell / 2, top + rh / 2 + 3.5); g.restore(); }); });
      line(x0, x1 - 2, y(T.vah), "#B0B0B0", [4, 3]); line(x0, x1 - 2, y(T.val), "#B0B0B0", [4, 3]);
      if (T.ib) { g.fillStyle = "#26A69A"; g.fillRect(x0 - 3, y(T.ib[1]), 2, Math.max(1, y(T.ib[0]) - y(T.ib[1]))); }
      [["POC", T.poc, "#ECEDEF"], ["VAH", T.vah, "#B0B0B0"], ["VAL", T.val, "#B0B0B0"]].forEach(function (l) {
        var yy = y(l[1]), bx = [x0 - 28, yy - 6, x0 - 4, yy + 6];
        if (yy === null || put.some(function (b) { return b[0] < bx[2] && bx[0] < b[2] && b[1] < bx[3] && bx[1] < b[3]; })) return;
        put.push(bx); g.lineWidth = 3; g.strokeStyle = "#0b0e13"; g.strokeText(l[0], x0 - 4, yy + 3); g.fillStyle = l[2]; g.fillText(l[0], x0 - 4, yy + 3); }); }); }
  if (on.vr && !hid.vr && st.vr && st.vr.p) { var v = st.vr.p;
    rows(v, W, W * .3, true);
    c.oiDrawn.vr = {poc: y(v.poc), vah: y(v.vah), val: y(v.val)};
    line(0, W, y(v.poc), "#FF0000"); line(0, W, y(v.vah), "#B0B0B0", [4, 3]); line(0, W, y(v.val), "#B0B0B0", [4, 3]); } }
function oiI3Paint(c) { if (c.oiI3P && c.oiI3P.a) c.oiI3P.a.requestUpdate(); }
function oiI3Lines(c) {
  var s = c.oiSeries, on = oiI3On(), hid = oiI3Hid(), st = c.oiI3 || {};
  (c.oiI3L || []).forEach(function (l) { try { s.removePriceLine(l); } catch (e) {} });
  c.oiI3L = [];
  function add(o) { c.oiI3L.push(s.createPriceLine(Object.assign({lineWidth: 1, lineStyle: 0, axisLabelVisible: true}, o))); }
  var v = on.vr && !hid.vr && st.vr && st.vr.p, k = on.kl && !hid.kl && st.kl && st.kl.lv;
  if (v) [["POC", v.poc, "#FF0000", "#FFFFFF"], ["VAH", v.vah, "#2A3038", "#C9D1D9"], ["VAL", v.val, "#2A3038", "#C9D1D9"]].forEach(function (l) {
    add({price: l[1], color: "rgba(0,0,0,0)", lineVisible: false, title: l[0], axisLabelColor: l[2], axisLabelTextColor: l[3]}); });
  if (k) k.above.concat(k.below).forEach(function (l) {
    add({price: l.price, color: "#9598A1", lineWidth: l.conf ? 3 : 1, title: l.names.join(" · "), axisLabelColor: "#363A45",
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
function oiI3Btns(x, off) { function b(a, lab, p) { return '<button type="button" data-i3="' + a + '" data-k="' + x[0] + '" aria-label="' + lab
    + '" title="' + lab + '"' + (a === "eye" ? ' aria-pressed="' + !off + '"' : "") + '><svg viewBox="0 0 24 24" aria-hidden="true">' + p + "</svg></button>"; }
  return b("eye", (off ? "Show " : "Hide ") + x[1], OI_EYE + (off ? '<path d="M4 4l16 16"></path>' : "")) + b("set", "Settings · " + x[1], OI_GEAR)
    + b("x", "Remove " + x[1], '<path d="M6 6l12 12M18 6L6 18"></path>'); }
function oiI3Note(q) { return !q ? "" : q.na ? "Not available" : q.at > q.from ? "From " + oiWhen(q.at) : ""; }
function oiI3Chart() { return (document.getElementById("oichart") || {}).oiChart; }
function oiTfName(s) { return s >= OI_DAY ? s / OI_DAY + "D" : s >= 3600 ? s / 3600 + "h" : s / 60 + "m"; }
function oiDurName(s) { var n = s >= OI_DAY ? [s / OI_DAY, "day"] : s >= 3600 ? [s / 3600, "hour"] : [s / 60, "minute"];
  return n[0] + " " + n[1] + (n[0] > 1 ? "s" : ""); }
//: THE LEGEND'S INPUTS, TradingView's (mock-ups v8c): « 80 Up/Down 70 », « 1W Auto Up/Down 70 », « 1W 4h Auto 70 »
function oiI3Inputs(x) { var k = x[0], c = oiI3Chart();
  if (k === "vr") return oiI3Rows("vr") + " " + x[3];
  if ((k === "svp" || k === "tpo") && c && c.oiP) { var per = oiI3Per(c) === OI_DAY ? "1D" : "1W", t = oiI3Ticks(k) || "Auto";
    return per + " " + (k === "tpo" ? oiTfName(oiI3Block(c)) + " " : "") + t + " " + x[3]; }
  return x[3]; }
function oiI3Line(x, q, off, extra) { var n = oiI3Note(q);
  return '<div class="ilg' + (off ? " off" : "") + '"><span>' + x[2] + "</span><em>" + oiI3Inputs(x) + "</em>" + (extra || "")
    + (n ? '<em class="na">' + n + "</em>" : "") + oiI3Btns(x, off) + "</div>"; }
//: AN INDICATOR'S SETTINGS, TradingView's dialog (framing 88, C6, C7, the mock-ups v8c): its name, Inputs / Style /
//: Visibility, its own inputs and names, Defaults, Cancel, Ok; the Row size of the volume profile and the Ticks per row of
//: the session's profile and the TPO the ones set here, the others said as they are
function oiI3Dlg() {
  var c = oiI3Chart(), el = c && c.oiEl, old = document.querySelector(".i3d"); if (old) old.remove();
  var k = OI_I3S, x = OI_I3.concat(OI_P5).filter(function (q) { return q[0] === k; })[0]; if (!el || !x) return;
  function row(l, v) { return '<div class="i3r"><label>' + l + '</label><span class="i3c">' + v + "</span></div>"; }
  //: A VALUE NOT SET HERE, PLAIN TEXT (the review of 9661b0df: a chevron promised a menu none opened)
  function sel(t) { return '<span class="i3v">' + t + "</span>"; }
  var num = sel;
  function inp(l, v, min, max, off) { return '<input class="i3i" type="number" inputmode="numeric" step="1" min="' + min + '" max="' + max
    + '" data-i3r="' + k + '" value="' + v + '" aria-label="' + l + '"' + (off ? " disabled" : "") + ">"; }
  var def = OI_I3DEF, t = def ? 0 : oiI3Ticks(k), per = oiI3Per(c) === OI_DAY;
  function size() { return row("Row size", '<select class="i3i" data-i3m="' + k + '" aria-label="Row size"><option value="auto"'
      + (t ? "" : " selected") + '>Auto</option><option value="fixed"' + (t ? " selected" : "") + ">Fixed</option></select>")
    + row("Ticks per row", inp("Ticks per row", t || oiAutoTicks(c), 1, OI_TICKS_MAX, !t)); }
  var body = k === "vr" ? row("Rows layout", sel("Number of rows")) + row("Row size", inp("Row size", def ? OI_ROWS_BY.vr : oiI3Rows("vr"), OI_ROWS_MIN, OI_ROWS_MAX))
      + row("Volume", sel("Up/Down")) + row("Value area volume", num("70"))
    : k === "tpo" ? row("Period", sel(per ? "1 day" : "1 week")) + row("Block size", sel(oiDurName(oiI3Block(c)))) + size()
      + row("Value area percentage", num("70"))
    : k === "svp" ? row("Session", sel(per ? "Day" : "Week")) + row("Rows layout", sel("Ticks per row")) + size()
      + row("Volume", sel("Up/Down")) + row("Value area volume", num("70"))
    : x[4].split(" · ").map(function (s) { return '<div class="i3r"><label>' + s + "</label></div>"; }).join("");
  var d = document.createElement("div"), name = k === "tpo" ? "Time Price Opportunity" : x[1];
  d.className = "i3d"; d.setAttribute("role", "dialog"); d.setAttribute("aria-label", name);
  d.innerHTML = '<div class="i3h">' + name + '<button type="button" data-i3="set" data-k="' + k + '" aria-label="Close">'
    + '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"></path></svg></button></div>'
    + '<div class="i3t"><span class="on">Inputs</span><span>Style</span><span>Visibility</span></div><div class="i3b">' + body + "</div>"
    + '<div class="i3f"><button type="button" class="df" data-i3="def" data-k="' + k + '">Defaults</button><i></i>'
    + '<button type="button" data-i3="set" data-k="' + k + '">Cancel</button><button type="button" class="ok" data-i3="ok" data-k="' + k + '">Ok</button></div>';
  el.appendChild(d); }
function oiI3Legend() {
  var box = document.getElementById("oiind3l"); if (!box) return;
  var on = oiI3On(), hid = oiI3Hid(), c = oiI3Chart(), st = (c && c.oiI3) || {};
  box.innerHTML = OI_I3.filter(function (x) { return on[x[0]] && x[0] !== "rsi"; }).map(function (x) {
    return oiI3Line(x, st[x[0]], !!hid[x[0]]); }).join(""); }
function oiRsi(cl) { var n = 14, g = 0, l = 0, out = [], i; if (cl.length <= n) return out;
  for (i = 1; i <= n; i++) { var d = cl[i] - cl[i - 1]; g += Math.max(d, 0); l += Math.max(-d, 0); } g /= n; l /= n;
  out.push(l === 0 ? 100 : 100 - 100 / (1 + g / l));
  for (i = n + 1; i < cl.length; i++) { var m = cl[i] - cl[i - 1]; g = (g * (n - 1) + Math.max(m, 0)) / n; l = (l * (n - 1) + Math.max(-m, 0)) / n;
    out.push(l === 0 ? 100 : 100 - 100 / (1 + g / l)); }
  return out; }
function oiI3RsiLeg(c, v) {
  var el = c.oiEl; if (!el || !c.oiRsi) return;
  var lg = el.querySelector(".rlg:not(.p5lg)"), x = OI_I3.filter(function (q) { return q[0] === "rsi"; })[0];
  if (!lg) { lg = document.createElement("div"); lg.className = "ohlc rlg"; el.appendChild(lg); }
  oiP5LegAt(c, "rsi", lg);
  var val = v === null || v === undefined ? c.oiRsiLast : v;
  lg.innerHTML = oiI3Line(x, null, !!oiI3Hid().rsi, val === undefined ? "" : '<em class="rv" style="color:#7E57C2">' + val.toFixed(2) + "</em>"); }
function oiI3RsiData(c) { if (!c.oiRsi) return;
  var d = c.oiSeries.data(), r = oiRsi(d.map(function (k) { return k.close; }));
  c.oiRsi.setData(r.map(function (v, i) { return {time: d[i + 14].time, value: OI_RSI_AT + v}; }));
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
    c.oiRsi = c.addSeries(LightweightCharts.LineSeries, {color: "#7E57C2", lineWidth: 1, priceLineVisible: false, crosshairMarkerVisible: false,
      lastValueVisible: false, priceFormat: {type: "custom", minMove: .01, formatter: function (v) { return (v - A).toFixed(2); }},
      autoscaleInfoProvider: function (o) { var r = o();
        return {priceRange: {minValue: Math.min(lo, r ? r.priceRange.minValue : lo), maxValue: Math.max(hi, r ? r.priceRange.maxValue : hi)}}; }}, at || 1);
    [70, 50, 30].forEach(function (v) { c.oiRsi.createPriceLine({price: A + v, color: "#787B86", lineWidth: 1, lineStyle: 2,
      axisLabelVisible: true, axisLabelColor: OI_SURFACE, axisLabelTextColor: "#B2B5BE", title: ""}); });
    try { c.oiRsi.priceScale().applyOptions({textColor: "rgba(0,0,0,0)", ticksVisible: false}); } catch (e) {}
    c.oiRsi.attachPrimitive(new OiPrim(function (g, W, a) { var t = a.series.priceToCoordinate(hi), b = a.series.priceToCoordinate(lo);
      if (t !== null && b !== null) { g.fillStyle = "rgba(126,87,194,.1)"; g.fillRect(0, t, W, b - t); } }));
    c.subscribeCrosshairMove(function (q) { var p = q && q.seriesData && c.oiRsi && q.seriesData.get(c.oiRsi);
      oiI3RsiLeg(c, p ? p.value - A : null); }); }
  c.oiRsi.applyOptions({visible: !oiI3Hid().rsi});
  oiI3RsiData(c);
  requestAnimationFrame(function () { oiI3RsiLeg(c, null); }); }
//: THE PANES OF MARKET DATA'S TILES (framing 88, lot 5, the mock-ups v9b): Open Interest, CVD Perps, CVD Spot and
//: Funding, each a pane of the one chart under the price — its time axis, its crosshair, its pan and zoom —, read at the
//: chart's unit, its own scale on the right in its unit; under « Indicators » after the RSI, off by default, and opened or
//: closed from its tile. NOTHING READ WHILE OFF. Each pane's values carried in a band of its own (`OI_BAND`), so that the
//: chart's one formatter writes « $20.15M » or « 0.028%%/h » on its scale, as the RSI's « 70.00 » (C8)
var OI_P5 = %(panes)s, OI_P5_PAGES = %(pages)d, OI_P5K = OI_P5.map(function (x) { return x[0]; }),
    OI_PK = ["rsi"].concat(OI_P5K), OI_TILE = {rsi: "rsi"}, OI_P5C = {},
    OI_BAND = {oi: 1e13, cvdp: 3e13, cvds: 5e13, fund: 7e13}, OI_BAND_W = 1e12, OI_FUND_X = 1e6,
    OI_P5_COL = {cvdp: "#2962FF", cvds: "#FF9800"},
    //: CVD: Binance's klines and the most a page holds; W from the days of Hyperliquid's week (Thursday 00:00 UTC, the
    //: epoch's own day: Binance's `1w` opens on Monday)
    OI_BN = {cvds: ["https://data-api.binance.vision/api/v3/klines", 1000], cvdp: ["https://fapi.binance.com/fapi/v1/klines", 1500]},
    OI_BN_IV = {900: "15m", 3600: "1h", 14400: "4h", 86400: "1d", 604800: "1d"},
    OI_SU = {900: "15m", 3600: "1h", 14400: "4h", 86400: "1d", 604800: "1w"};
OI_P5.forEach(function (x) { OI_TILE[x[0]] = x[5]; });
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
  for (var k in OI_BAND) { var v = x - OI_BAND[k]; if (Math.abs(v) <= OI_BAND_W) return k === "fund" ? oiPct5(v / OI_FUND_X) : oiM5(v); }
  return null; }
//: A PANE'S TICK UNDER ITS LABELS OR CUT AT ITS EDGE, LEFT BLANK (TradingView's; the price's own rule, `chart.oiTicks`):
//: the last value's tag, the zero's « 0 », and half a label from the pane's top and bottom
function oiBandTick(c, x) { var b = oiBand(x); if (b === null) return null;
  for (var k in OI_BAND) { if (Math.abs(x - OI_BAND[k]) > OI_BAND_W) continue;
    var s = c && c.oiPS && c.oiPS[k]; if (!s) return b;
    try { var y = s.priceToCoordinate(x), h = s.getPane().getHeight(), d = s.data(), ys = [];
      if (y === null) return b;
      if (k !== "oi") ys.push(s.priceToCoordinate(OI_BAND[k]));
      if (k !== "fund" && d.length) ys.push(s.priceToCoordinate(k === "oi" ? d[d.length - 1].close : d[d.length - 1].value));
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
  return !P || (k === "cvds" ? !!P.spot : k === "cvdp" ? !!P.perp : true); }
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
  //: OPEN INTEREST, CANDLES [open, high, low, close] in the chart's colours, the last tagged on its scale
  if (k === "oi") s = c.addSeries(L.CandlestickSeries, Object.assign(o, {upColor: "#3DD68C", downColor: "#F0616D", borderVisible: false,
    wickUpColor: "#3DD68C", wickDownColor: "#F0616D"}), at);
  //: FUNDING, COLUMNS EITHER SIDE OF A DASHED ZERO, the scale symmetric, no tag (the value the legend's, as the RSI's)
  else if (k === "fund") s = c.addSeries(L.HistogramSeries, Object.assign(o, {base: A, lastValueVisible: false,
    autoscaleInfoProvider: function (f) { var r = f(); if (!r) return r;
      var m = Math.max(Math.abs(r.priceRange.maxValue - A), Math.abs(r.priceRange.minValue - A)) || 1;
      return {priceRange: {minValue: A - m, maxValue: A + m}}; }}), at);
  //: CVD, ONE LINE, TradingView's blue (Perps) or orange (Spot), its zero always in view and written « 0 »
  else s = c.addSeries(L.LineSeries, Object.assign(o, {color: OI_P5_COL[k], lineWidth: 1, crosshairMarkerVisible: false,
    autoscaleInfoProvider: function (f) { var r = f(); if (!r) return r;
      return {priceRange: {minValue: Math.min(A, r.priceRange.minValue), maxValue: Math.max(A, r.priceRange.maxValue)}}; }}), at);
  if (k !== "oi") s.createPriceLine({price: A, color: "#787B86", lineWidth: 1, lineStyle: k === "fund" ? 2 : 1, axisLabelVisible: true,
    axisLabelColor: OI_SURFACE, axisLabelTextColor: "#B2B5BE", title: ""});
  //: A MARGIN ABOVE AND BELOW, the legend's line kept clear, and no figure cut at the pane's edge (v9b's scales)
  try { s.priceScale().applyOptions({scaleMargins: {top: .3, bottom: .1}, entireTextOnly: true}); } catch (e) {}
  (c.oiPS = c.oiPS || {})[k] = s; (c.oiPD = c.oiPD || {})[k] = null;
  if (!c.oiPX) { c.oiPX = 1; c.subscribeCrosshairMove(function (q) { oiP5Legs(c, q && q.time !== undefined ? q.time : null); });
    //: THE VIEW MOVED: the CVD from its new first candle, the hourly funding read further back when it needs to
    c.timeScale().subscribeVisibleLogicalRangeChange(function () { clearTimeout(c.oiPV); c.oiPV = setTimeout(function () {
      var u = c.oiP.tf_s || 14400;
      (c.oiPK || []).forEach(function (x) { if (x === "cvdp" || x === "cvds" || (x === "fund" && u < 14400)) oiP5Load(c, x); }); }, 300); }); }
  //: KEPT FRESH WHILE ON: each minute, the candles since the last read
  if (!c.oiPT) c.oiPT = setInterval(function () { if ((window.oiCharts || []).indexOf(c) < 0) return clearInterval(c.oiPT);
    (c.oiPK || []).forEach(function (x) { if (x !== "rsi") oiP5Load(c, x); }); }, 60000); }
function oiP5Drop(c, k) { var s = c.oiPS && c.oiPS[k];
  if (s) { try { c.removeSeries(s); } catch (e) {} delete c.oiPS[k]; }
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
  if (k === "oi" || k === "cvdp" || k === "cvds") s.applyOptions({lastValueVisible: !small});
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
  want.forEach(function (k) { var s = c.oiPS && c.oiPS[k]; if (s) s.applyOptions({visible: !hid[k]}); });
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
  var pts = (got.pts || []).filter(function (x) { return bars[x.time] && !(cvd && x.time < got.origin); });
  if (got.na || !pts.length) { s.setData([]); c.oiPD[k] = {na: 1}; oiP5TileNa(k, k !== "oi" && k !== "fund"); oiP5Legs(c, null); return; }
  s.setData(pts.map(function (x) { by[x.time] = x;
    if (k === "oi") return {time: x.time, open: A + x.o, high: A + x.h, low: A + x.l, close: A + x.c};
    if (k === "fund") return {time: x.time, value: A + x.v * OI_FUND_X, color: x.v >= 0 ? "rgba(61,214,140,.8)" : "rgba(240,97,109,.8)"};
    cum += x.d; x.cum = cum; return {time: x.time, value: A + cum}; }));
  c.oiPD[k] = {by: by, last: pts[pts.length - 1], first: pts[0].time, from: pts[0].time > d[0].time ? pts[0].time : null};
  oiP5TileNa(k, false); oiP5Legs(c, null); }
//: THE LEGEND, TradingView's: its name, its figures at the crosshair's candle or the last, show / hide, settings, remove
function oiP5Leg(c, k, t) { var x = oiP5X(k), D = c.oiPD && c.oiPD[k], off = !!oiI3Hid()[k], u = c.oiP.tf_s || 14400, v = "", q;
  if (D && D.na) v = "<em>Not available</em>";
  else if (D) { q = (t !== null && D.by[t]) || D.last;
    if (k === "oi") { var ch = q.o ? (q.c - q.o) / q.o * 100 : 0;
      v = "<em>" + oiM5(q.c) + '</em><em class="' + (ch >= 0 ? "pos" : "neg") + '">' + (ch > 0 ? "+" : ch < 0 ? "−" : "") + Math.abs(ch).toFixed(1) + "%%</em>"; }
    //: CVD: THE CANDLE'S DELTA FIRST, then the cumulative and its origin (v9b, finding 1)
    else if (k !== "fund") v = "<em>" + oiUnit5(u) + '</em><em class="' + (q.d >= 0 ? "pos" : "neg") + '">' + oiM5(q.d, true) + '</em><em style="color:'
      + OI_P5_COL[k] + '">' + oiM5(q.cum) + "</em><em>since " + oiSince(D.first, u) + "</em>";
    //: FUNDING: ON 4h, D AND W THE MEAN OF THE HOURS, SAID (v9b, finding 3)
    else v = (u > 3600 ? "<em>" + oiUnit5(u) + " avg</em>" : "") + '<em class="' + (q.v >= 0 ? "pos" : "neg") + '">' + oiPct5(q.v, true) + "</em>";
    //: OPEN INTEREST STARTING AFTER THE FIRST CANDLE IN VIEW SAYS FROM WHEN (A4); the funding never (v9b)
    if (k === "oi" && D.from && D.from > oiP5V0(c)) v += '<em class="na">From ' + oiWhen(D.from) + "</em>"; }
  return '<div class="ilg' + (off ? " off" : "") + '"><span>' + x[2] + "</span>" + v + oiI3Btns(x, off) + "</div>"; }
function oiP5Legs(c, t) { var el = c.oiEl; if (!el) return;
  (c.oiPK || []).forEach(function (k) { if (k === "rsi") return;
    var lg = el.querySelector('.p5lg[data-pk="' + k + '"]');
    if (!lg) { lg = document.createElement("div"); lg.className = "ohlc rlg p5lg"; lg.dataset.pk = k; el.appendChild(lg); }
    oiP5LegAt(c, k, lg); lg.innerHTML = oiP5Leg(c, k, t); }); }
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
    var d = c.oiSeries.data(), mark = d.length ? d[d.length - 1].close : 0;
    c.oiI3.kl = src.length && mark ? {lv: oiKeyLevels(src, mark, OI_CONF, OI_KEYS_N)} : {na: 1};
    oiI3Lines(c); oiI3Legend(); }); }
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
        p = at === null ? null : oiProfile(xs, oiI3Rows("vr"));
      said("vr", p ? {p: p, at: at, from: from} : {na: 1}); }
    if (on.svp) { var step = oiI3Step(c, "svp");
      said("svp", sessions(cs, iv[1], function (x) { return oiProfile(x.cs, 0, step); })); }
  }, function () { if (on.vr) said("vr", {na: 1}); if (on.svp) said("svp", {na: 1}); });
  //: THE TPO'S BLOCKS THE CHART'S OWN CANDLES (C7: its unit, 30 minutes at least), closed ones only (A4); no read
  if (on.tpo) { var row = oiI3Step(c, "tpo"), B = oiI3Block(c), ks = c.oiSeries.data().filter(function (k) {
      return k.time >= open && k.time + unit <= now; }).map(function (k) { return {t: k.time, o: k.open, h: k.high, l: k.low, c: k.close}; });
    said("tpo", row > 0 ? sessions(ks, unit, function (x) { return oiTpo(x.cs, x.start, row, B, unit); }) : {na: 1}); } }
function oiInd3(c) {
  var on = oiI3On();
  //: THE PANES FIRST, THE RSI'S AMONG THEM (lot 5): none while all are off
  if (c.oiPK || oiP5Want(c).length) oiP5(c); else oiP5Tiles();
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
      var o = oiI3On(); if (o.vr || o.svp || o.tpo) oiI3Range(c); if (o.kl) oiI3Keys(c); }, 60000); }
  oiI3Range(c);
  if (on.kl) { if (!c.oiI3.kl) oiI3Keys(c); } else c.oiI3.kl = null;
  oiI3Lines(c); oiI3Legend(); }
function oiI3Menu() { var on = oiI3On();
  function mark(b) { b.setAttribute("aria-pressed", on[b.dataset.k] ? "true" : "false"); }
  [].forEach.call(document.querySelectorAll('[data-i3="menu"]'), mark);
  var t = document.getElementById("oiind"); if (t && t.content) [].forEach.call(t.content.querySelectorAll('[data-i3="menu"]'), mark); }
//: THE MENU CHECKS WHAT IS SHOWN AS IT OPENS (framing 88, C22, Vincent on Mainnet: only the EMAs checked while a
//: profile, Key levels and two panes were drawn — the checks were set only by a press in the menu): before the sheet
//: copies its template (capture phase), and once the page has read what it keeps
document.addEventListener("click", function (e) { if (e.target.closest && e.target.closest('[data-sheet="oiind"]')) {
  oiI3Menu(); if (window.oiIndMenu) window.oiIndMenu(); } }, true);
oiI3Menu();
function oiI3All() { (window.oiCharts || []).forEach(function (c) { if (!c.oiEdges) return; try { oiInd3(c); } catch (e) {}
  //: THE CANDLES' COLOURS AS THE PROFILES NOW SHOWN ASK (C7, `oiI3Dim`)
  try { if (window.oiCt) window.oiCt(c); } catch (e) {}
  if (c.oiLegend) c.oiLegend(); }); oiI3Legend(); }
function oiI3Set(k, v) { var on = oiI3On(), h = oiI3Hid();
  //: THE LEGEND FOLDED OR OPEN AS THE USER LEFT IT (framing 88, C5: adding or removing an indicator unfolded it)
  //: A PANE OPENED LAST, AT THE BOTTOM; ON A PHONE IT REPLACES THE ONE OPEN (lot 5, v8c's rule kept by v9b)
  if (v) { if (OI_PK.indexOf(k) >= 0 && oiP5Phone()) OI_PK.forEach(function (x) { delete on[x]; });
    delete on[k]; on[k] = 1; delete h[k]; oiI3Put("oi.ind3h", h); }
  else delete on[k];
  oiI3Put("oi.ind3", on); oiI3All(); oiI3Menu(); }
document.addEventListener("click", function (e) {
  var b = e.target.closest && e.target.closest("[data-i3]");
  if (b) { var k = b.dataset.k, a = b.dataset.i3;
    if (a === "menu") oiI3Set(k, b.getAttribute("aria-pressed") !== "true");
    else if (a === "x") oiI3Set(k, false);
    else if (a === "set") { OI_I3S = OI_I3S === k ? null : k; OI_I3DEF = false; oiI3Dlg(); }
    else if (a === "def") { OI_I3DEF = true; oiI3Dlg(); }
    else if (a === "ok") { var f = document.querySelector('.i3d [data-i3r="' + k + '"]'), m = document.querySelector('.i3d [data-i3m="' + k + '"]'),
        r = f ? Math.round(+f.value) : NaN, all = oiI3Get("oi.ind3r");
      //: THE VOLUME PROFILE'S ROWS; THE TICKS PER ROW OF THE OTHERS, Auto forgetting them
      if (k === "vr") { if (r >= OI_ROWS_MIN && r <= OI_ROWS_MAX) all[k] = r; }
      else if (m && m.value === "auto") delete all[k];
      else if (r >= 1 && r <= OI_TICKS_MAX) all[k] = r;
      oiI3Put("oi.ind3r", all); OI_I3S = null; OI_I3DEF = false; oiI3Dlg(); oiI3All(); }
    else { var h = oiI3Hid(); if (h[k]) delete h[k]; else h[k] = 1; oiI3Put("oi.ind3h", h); oiI3All(); }
    return; }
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
//: ROW SIZE AUTO OR FIXED: Ticks per row typed only when Fixed
document.addEventListener("change", function (e) { var m = e.target.closest && e.target.closest("[data-i3m]"); if (!m) return;
  var f = document.querySelector('.i3d [data-i3r="' + m.dataset.i3m + '"]'); if (f) f.disabled = m.value === "auto"; });
document.addEventListener("keydown", function (e) { if (e.key === "Escape" && OI_I3S) { OI_I3S = null; oiI3Dlg(); } });
function oiI3Tick(c) { if (c.oiRsi) oiI3RsiData(c); }
window.oiInd3 = oiInd3; window.oiI3Count = oiI3Count; window.oiI3Legend = oiI3Legend; window.oiI3Tick = oiI3Tick;
window.oiI3Menu = oiI3Menu; window.oiI3Set = oiI3Set; window.oiI3Dim = oiI3Dim; window.oiProfile = oiProfile; window.oiTpo = oiTpo; window.oiFine = oiFine;
window.oiBand = oiBand; window.oiBandTick = oiBandTick; window.oiP5Tiles = oiP5Tiles;
""" % {"units": _js_list(UNITS), "menu": _js_list(MENU), "rows": ROWS, "va": repr(VALUE_AREA), "fine": FINE_MAX,
       "panes": _js_list(PANES), "pages": PANE_PAGES,
       "rows_by": str(ROWS_BY).replace("'", '"'), "rows_min": ROWS_MIN, "rows_max": ROWS_MAX,
       "auto_bars": AUTO_BARS, "auto_rows": AUTO_ROWS, "ticks_max": TICKS_MAX, "week_at": WEEK_FROM_S,
       "conf": repr(CONFLUENCE), "keys": KEYS_EACH_SIDE, "tpo": TPO_PERIOD_S}
