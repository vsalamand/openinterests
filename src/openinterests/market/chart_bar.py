"""THE ASSET PAGE'S CHART BAR, FRAMING 106, LOT 2 (Vincent, 2026-12-21, on the mock-ups of openinterests-reviews
`106-asset-page`: « j'adore, bravo. Je valide ! »; shots `timeframes-1280`, `charttype-1280`, `heikin-1280`).

TradingView's bar over the chart and its bottom bar under it, as the mock-up draws them:

- the favourite intervals, their stars in the menu of every interval (kept in the chart's store, `chart.DRAW_JS`);
- one chart type button showing the type drawn, its menu (`chart.SWITCH_JS`, `oiCt`);
- the camera: the chart's picture with its HTML legend and names painted in (they are not in the canvas);
- fullscreen: the browser's own, else a fixed overlay (an iPhone has no Fullscreen API for an element);
- the bottom bar: the ranges (each its interval, TradingView's rule: Hyperliquid keeps 5,000 candles of each), a date
  range, the UTC clock, the percent and log scales, autoscale; on a phone, A and L over the chart;
- the countdown to the candle's close, under the last price on the axis.

Its code rides in the chart's library (`chart.library`), after the switch; nothing here runs on a page without the
asset page's bar (`#oitf` with its `#oitfl` menu)."""
from __future__ import annotations

import json

#: THE INTERVALS IN THE BAR UNTIL HE STARS HIS OWN (the served favourites, `market_page.FAVOURITES`)
FAVOURITES = ("15m", "1h", "4h", "1d", "1w")
#: TRADINGVIEW'S RANGES (its bottom bar): the range, the interval it sets, its span in seconds (All: the whole history)
RANGES = (("1D", "1m", 86400), ("5D", "5m", 5 * 86400), ("1M", "30m", 30 * 86400), ("3M", "1h", 90 * 86400),
          ("6M", "2h", 180 * 86400), ("1Y", "1d", 365 * 86400), ("All", "1w", 0))

BAR_JS = r"""
//: FRAMING 106, LOT 2: THE BAR'S FAVOURITE INTERVALS (TradingView's stars), kept in the chart's store (`favs`)
var OI_FAVS = %(favs)s, OI_RANGES = %(ranges)s, OI_WANT = null;
function oiFavsNow() { var f = oiStoreGet("favs", null); return Array.isArray(f) ? f : OI_FAVS.slice(); }
function oiTfRows() { var t = document.getElementById("oitfl"); return t ? [].slice.call(t.content.querySelectorAll("[data-tfl]")) : []; }
//: THE ASSET PAGE'S BAR ALONE HOLDS THE FAVOURITES (`oiBarInit` marks it): every other page's chart keeps its own
//: buttons, whatever was starred on the asset page (review of #1818)
function oiFavBar() { var bar = document.getElementById("oitf"); return bar && bar.hasAttribute("data-favs") ? bar : null; }
//: THE BAR'S BUTTONS: the favourites in the menu's order, and the interval drawn (or `extra`) when it is none of them
function oiFavsBar(extra) {
  var bar = oiFavBar(); if (!bar || !oiTfRows().length) return;
  var favs = oiFavsNow(), on = bar.querySelector("button.on"), cur = on ? on.dataset.tf : null, keep = [];
  oiTfRows().forEach(function (u) { var tf = u.dataset.tfl, fav = favs.indexOf(tf) >= 0;
    u.classList.toggle("fav", fav);
    if (!fav && tf !== cur && tf !== extra) return;
    var b = bar.querySelector('[data-tf="' + tf + '"]');
    if (!b) { b = document.createElement("button"); b.type = "button"; b.dataset.tf = tf; b.dataset.s = u.dataset.s;
      b.dataset.w = u.dataset.w; b.textContent = u.dataset.l; }
    keep.push(b); });
  bar.replaceChildren.apply(bar, keep);
  if (cur) oiTfMark(cur, extra);
}
//: AN INTERVAL'S BUTTON IN THE BAR, ADDED WHILE IT IS DRAWN WHEN IT IS NO FAVOURITE (TradingView shows the interval drawn)
function oiTfButton(tf) { var bar = document.getElementById("oitf"); if (!bar) return null;
  var b = bar.querySelector('[data-tf="' + tf + '"]'); if (b || !oiFavBar()) return b;
  oiFavsBar(tf); return bar.querySelector('[data-tf="' + tf + '"]'); }
//: THE INTERVAL DRAWN, SAID: its chip in the menu, the phone's one button; another interval that is no favourite leaves
function oiTfMark(tf, keep) {
  var favs = oiFavsNow(), bar = oiFavBar(), u = null;
  oiTfRows().concat([].slice.call(document.querySelectorAll(".cpop [data-tfl]"))).forEach(function (x) {
    x.classList.toggle("on", x.dataset.tfl === tf); if (x.dataset.tfl === tf) u = x; });
  if (bar) [].forEach.call(bar.querySelectorAll("button[data-tf]"), function (b) {
    if (b.dataset.tf !== tf && b.dataset.tf !== keep && favs.indexOf(b.dataset.tf) < 0 && !b.classList.contains("on")) b.remove(); });
  var cur = document.querySelector(".tvb .tvcur");
  if (cur && u) cur.textContent = u.dataset.l;
}
//: A STAR: the interval kept in the bar, or taken out; the menu stays open (build rule 3)
function oiFavToggle(tf) {
  var was = oiFavsNow(), f = was.filter(function (x) { return x !== tf; });
  if (f.length === was.length) f.push(tf);
  oiStoreSet("favs", f); oiFavsBar();
  document.querySelectorAll(".cpop [data-tfl]").forEach(function (u) { u.classList.toggle("fav", f.indexOf(u.dataset.tfl) >= 0); });
}
//: THE CHART TYPE'S ONE BUTTON SHOWS THE TYPE DRAWN (its row's icon in the menu)
function oiCtIcon() { var b = document.querySelector(".tvb .ctbtn"), t = document.getElementById("oictl");
  if (!b || !t || !window.oiCtNow) return;
  var r = t.content.querySelector('[data-ct="' + oiCtNow() + '"] svg'); if (r) b.innerHTML = r.outerHTML; }
//: THE COUNTDOWN TO THE CANDLE'S CLOSE (TradingView's, under the last price): minutes and seconds under an hour, hours
//: under a day, then days and hours
function oiCountdown(s) {
  s = Math.max(0, Math.floor(s));
  var d = Math.floor(s / 86400), h = Math.floor(s %% 86400 / 3600), m = Math.floor(s %% 3600 / 60), x = s %% 60;
  function z(v) { return (v < 10 ? "0" : "") + v; }
  return d ? d + "d " + z(h) + "h" : h ? z(h) + ":" + z(m) + ":" + z(x) : z(m) + ":" + z(x);
}
//: THE LIBRARY'S OWN INK ON A LABEL (its contrast rule): dark on a light colour, white on a dark one
function oiInk(hex) { var n = parseInt(String(hex).slice(1, 7), 16);
  return 0.199 * (n >> 16) + 0.687 * (n >> 8 & 255) + 0.114 * (n & 255) < 160 ? "#FFFFFF" : "#000000"; }
function oiLastBar(c) { var d = c.oiSeries.data(); return d[d.length - 1] || null; }
//: UNDER THE LAST PRICE'S LABEL, ITS COLOUR, ONE LABEL'S HEIGHT LOWER (the library's: its font and 5/12 of it)
function OiCount(c) { this.c = c; }
OiCount.prototype.attached = function (a) { this.a = a; };
OiCount.prototype.detached = function () { this.a = null; };
OiCount.prototype.updateAllViews = function () {};
OiCount.prototype.priceAxisViews = function () { var c = this.c; return [{
  coordinate: function () { var k = oiLastBar(c), y = k ? c.oiSeries.priceToCoordinate(k.close) : null,
      fs = (c.options().layout || {}).fontSize || 11;
    return y === null ? -1000 : y + Math.round(fs * 17 / 12); },
  text: function () { var k = oiLastBar(c); return k ? oiCountdown(k.time + (c.oiTfS || 14400) - Date.now() / 1000) : ""; },
  textColor: function () { return oiInk(oiLastColour(c)); },
  backColor: function () { return oiLastColour(c); },
  visible: function () { return !!oiLastBar(c) && !(c.oiP && c.oiP.to) && !!oiCs("cd") && !!oiCs("rp"); },
  tickVisible: function () { return false; }}]; };
//: THE RANGES (TradingView's bottom bar): its interval chosen, then the span shown back from now — as soon as the
//: interval's candles cover it (its whole history arrives after its first candles), within 20 s of the press
function oiRange(k) {
  var r = OI_RANGES.filter(function (x) { return x[0] === k; })[0], el = document.getElementById("oichart");
  if (!r || !el) return;
  var b = oiTfButton(r[1]); if (!b) return;
  OI_WANT = {tf: r[1], span: r[2], until: Date.now() + 20000};
  if (b.classList.contains("on") && el.oiChart) oiRangeApply(el.oiChart); else b.click();
}
function oiRangeApply(c) {
  if (!OI_WANT) return;
  if (Date.now() > OI_WANT.until) { OI_WANT = null; return; }
  var on = document.querySelector("#oitf button.on"), d = c.oiSeries.data(), n = d.length;
  if (!on || on.dataset.tf !== OI_WANT.tf || !n) return;
  var start = Date.now() / 1000 - OI_WANT.span, from = 0;
  if (OI_WANT.span) while (from < n - 1 && d[from].time < start) from++;
  c.timeScale().setVisibleLogicalRange({from: from, to: n - 1 + (c.timeScale().options().rightOffset || 0)});
  if (!OI_WANT.span || d[0].time <= start) OI_WANT = null;
}
//: A DATE RANGE (the calendar): its first and last days in view, at the interval drawn
function oiDay(t) { var d = new Date(t * 1000); return d.toISOString().slice(0, 10); }
function oiDates(c, a, b) {
  var d = c.oiSeries.data(), n = d.length, i = 0, j = n - 1; if (!n || !(b >= a)) return false;
  while (i < n - 1 && d[i].time < a) i++;
  while (j > 0 && d[j].time > b + 86399) j--;
  if (j < i) j = i;
  c.timeScale().setVisibleLogicalRange({from: i, to: j}); return true;
}
//: THE SCALE (TradingView's bottom bar): percent or log, one at a time, kept; autoscale on or off
function oiScaleNow() { var m = oiStoreGet("scale", "normal"); return m === "log" || m === "pct" ? m : "normal"; }
function oiScale(c) { var L = LightweightCharts, m = oiScaleNow();
  try { c.priceScale("right").applyOptions({mode: m === "log" ? L.PriceScaleMode.Logarithmic
                                                   : m === "pct" ? L.PriceScaleMode.Percentage : L.PriceScaleMode.Normal}); } catch (e) {}
  oiScaleMarks(); }
function oiScaleMarks() {
  var m = oiScaleNow(), el = document.getElementById("oichart"), c = el && el.oiChart, auto = true;
  try { if (c) auto = c.priceScale("right").options().autoScale !== false; } catch (e) {}
  document.querySelectorAll("[data-scale]").forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.scale === m ? "true" : "false"); });
  document.querySelectorAll("[data-auto]").forEach(function (b) { b.setAttribute("aria-pressed", auto ? "true" : "false"); });
}
//: THE CAMERA (build rule 12): the chart's canvas, then what the page draws over it in HTML — the legend, the lines'
//: names — painted at their place, saved as a PNG named as TradingView names its own
function oiAlpha(col) { var m = /rgba?\(([^)]+)\)/.exec(col || ""); if (!m) return 0; var p = m[1].split(",");
  return p.length > 3 ? +p[3] : 1; }
function oiRound(g, x, y, w, h, r) { r = Math.min(r || 0, w / 2, h / 2); g.beginPath(); g.moveTo(x + r, y);
  g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r); g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r);
  g.closePath(); }
function oiPaint(g, n, r0, a) {
  if (n.nodeType === 3) { var t = n.textContent.replace(/\s+/g, " "); if (!t.trim()) return;
    var rg = document.createRange(); rg.selectNodeContents(n); var q = rg.getClientRects()[0]; if (!q) return;
    var st = getComputedStyle(n.parentNode);
    g.globalAlpha = a; g.font = st.fontStyle + " " + st.fontWeight + " " + st.fontSize + " " + st.fontFamily;
    g.fillStyle = st.color; g.textBaseline = "middle"; g.fillText(t, q.left - r0.left, q.top - r0.top + q.height / 2); return; }
  if (n.nodeType !== 1 || n.hidden || n.hasAttribute("data-noshot") || /^(svg|script|style|template)$/i.test(n.tagName)) return;
  var s = getComputedStyle(n); if (s.display === "none" || s.visibility === "hidden") return;
  a = a * (+s.opacity || 0); if (!a) return;
  var r = n.getBoundingClientRect(); if (!r.width || !r.height) return;
  var x = r.left - r0.left, y = r.top - r0.top, rad = parseFloat(s.borderTopLeftRadius) || 0, bw = parseFloat(s.borderTopWidth) || 0;
  g.globalAlpha = a;
  if (oiAlpha(s.backgroundColor)) { g.fillStyle = s.backgroundColor; oiRound(g, x, y, r.width, r.height, rad); g.fill(); }
  if (bw && oiAlpha(s.borderTopColor)) { g.strokeStyle = s.borderTopColor; g.lineWidth = bw;
    oiRound(g, x + bw / 2, y + bw / 2, r.width - bw, r.height - bw, rad); g.stroke(); }
  [].forEach.call(n.childNodes, function (m) { oiPaint(g, m, r0, a); });
}
function oiShotName(c) { var d = new Date(), z = function (v) { return (v < 10 ? "0" : "") + v; }, p = c.oiP || {};
  return String(p.coin || "chart").split(":").pop() + "_" + oiTfLabel(p.tf || "4H") + "_" + d.getUTCFullYear() + "-"
    + z(d.getUTCMonth() + 1) + "-" + z(d.getUTCDate()) + "_" + z(d.getUTCHours()) + "-" + z(d.getUTCMinutes()) + "-"
    + z(d.getUTCSeconds()) + ".png"; }
//: THE PHOTO AS THE PAGE DRAWS IT: with a pane open the dates sit under the price (`.oiax`), the library's own picture puts
//: them back at the foot, 28 px off every legend: its bands put where the page shows them
function oiShotRows(c, el, cv, g, k) {
  if (!el.classList.contains("oiax") || el.classList.contains("oimx")) return;
  var t = el.querySelector("table"), p0 = c.panes()[0].getHTMLElement(); if (!t || !p0) return;
  var ax = Math.round(t.lastElementChild.getBoundingClientRect().height * k), top = Math.round(p0.getBoundingClientRect().height * k),
      mid = cv.height - ax - top; if (!ax || mid <= 0) return;
  var from = document.createElement("canvas"); from.width = cv.width; from.height = cv.height; from.getContext("2d").drawImage(cv, 0, 0);
  g.drawImage(from, 0, cv.height - ax, cv.width, ax, 0, top, cv.width, ax);
  g.drawImage(from, 0, top, cv.width, mid, 0, top + ax, cv.width, mid);
}
function oiShotCanvas() {
  var el = document.getElementById("oichart"), c = el && el.oiChart; if (!c) return null;
  var cv = c.takeScreenshot(true, false), g = cv.getContext("2d"), r0 = el.getBoundingClientRect(),
      k = cv.width / (el.clientWidth || cv.width);
  oiShotRows(c, el, cv, g, k);
  g.save(); g.scale(k, k);
  [].forEach.call(el.children, function (n) { if (!n.classList.contains("tv-lightweight-charts")) oiPaint(g, n, r0, 1); });
  g.restore(); cv.oiName = oiShotName(c); return cv;
}
function oiShot() { var cv = null; try { cv = oiShotCanvas(); } catch (e) {} if (!cv) return;
  var a = document.createElement("a"); a.download = cv.oiName; a.href = cv.toDataURL("image/png");
  document.body.appendChild(a); a.click(); a.remove(); }
//: FULLSCREEN: the browser's own on the chart's card; an iPhone has none for an element, there a fixed overlay over the
//: page (build rule 12), closed by the same button or Escape
function oiFullOff() { var k = document.querySelector(".chartcard.oifull"); if (k) k.classList.remove("oifull");
  document.documentElement.classList.remove("oifull-on"); oiFullMark(); }
function oiFullMark() { var on = !!(document.fullscreenElement || document.webkitFullscreenElement || document.querySelector(".chartcard.oifull"));
  document.querySelectorAll("[data-full]").forEach(function (b) { b.setAttribute("aria-pressed", on ? "true" : "false"); }); }
function oiFull() {
  var card = document.querySelector(".chartcard"); if (!card) return;
  if (document.fullscreenElement || document.webkitFullscreenElement) {
    (document.exitFullscreen || document.webkitExitFullscreen).call(document); return; }
  if (card.classList.contains("oifull")) return oiFullOff();
  function overlay() { card.classList.add("oifull"); document.documentElement.classList.add("oifull-on"); oiFullMark(); }
  var go = card.requestFullscreen || card.webkitRequestFullscreen;
  if (!go || !(document.fullscreenEnabled || document.webkitFullscreenEnabled)) return overlay();
  try { var pr = go.call(card); if (pr && pr.catch) pr.catch(overlay); } catch (e) { overlay(); }
}
//: A PRICE WINDOW ASKED WHILE THE CHART IS FULLSCREEN (review of #1818: a dragged stop drawn, its window and Confirm out of
//: sight, nothing sent): fullscreen left first. The overlay at once (false: go on); the browser's own asynchronously,
//: `then` run once the page is back (true: wait for it)
function oiFullLeave(then) {
  if (document.querySelector(".chartcard.oifull")) { oiFullOff(); return false; }
  if (!(document.fullscreenElement || document.webkitFullscreenElement)) return false;
  var done = false;
  function go() { if (done) return; done = true;
    document.removeEventListener("fullscreenchange", go); document.removeEventListener("webkitfullscreenchange", go);
    requestAnimationFrame(function () { then(); }); }
  document.addEventListener("fullscreenchange", go); document.addEventListener("webkitfullscreenchange", go);
  setTimeout(go, 800);
  try { var r = (document.exitFullscreen || document.webkitExitFullscreen).call(document); if (r && r.catch) r.catch(go); }
  catch (e) { go(); }
  return true;
}
//: THE BAR'S GESTURES, ONE LISTENER (build rule 1: none while a field is being typed in)
//: `first`, the interval the page opens on (an idea's own, or the one restored), kept in the bar even when no favourite
//: (review of #1818: a Daily idea, 1d unstarred, drew no chart)
function oiBarInit(el, first) {
  var bar = document.getElementById("oitf");
  if (!bar || !document.getElementById("oitfl") || oiBarInit.done) return;
  oiBarInit.done = true;
  bar.setAttribute("data-favs", "");
  oiFavsBar(first); oiCtIcon(); oiScaleMarks();
  //: EACH CHART DRAWN: its scale, the range asked, its countdown
  el.addEventListener("oi-drawn", function () { var c = el.oiChart; if (!c) return;
    oiScale(c); oiRangeApply(c);
    if (!c.oiCount && !(c.oiP && c.oiP.to)) { c.oiCount = new OiCount(c); c.oiSeries.attachPrimitive(c.oiCount); } });
  document.addEventListener("click", function (e) {
    var t = e.target.closest ? e.target : null; if (!t) return;
    var r = t.closest("[data-rng]"); if (r) return oiRange(r.dataset.rng);
    var m = t.closest("[data-scale]"), c = el.oiChart;
    if (m) { oiStoreSet("scale", m.getAttribute("aria-pressed") === "true" ? "normal" : m.dataset.scale);
      (window.oiCharts || []).forEach(function (x) { oiScale(x); }); return; }
    if (t.closest("[data-auto]")) { if (c) { try { var ps = c.priceScale("right");
        ps.applyOptions({autoScale: ps.options().autoScale === false}); } catch (x) {} } oiScaleMarks(); return; }
    if (t.closest("[data-shot]")) return oiShot();
    if (t.closest("[data-full]")) return oiFull();
    if (t.closest(".cpop .rgok") && c) { var p = t.closest(".cpop"), a = p.querySelector('[data-rg="from"]'), b = p.querySelector('[data-rg="to"]'),
        f = Date.parse(a.value + "T00:00:00Z") / 1000, u = Date.parse(b.value + "T00:00:00Z") / 1000;
      if (oiDates(c, f, u) && window.oiUI) window.oiUI.close(); }
  });
  //: THE CALENDAR OPENS ON THE DAYS IN VIEW
  document.addEventListener("click", function (e) { var b = e.target.closest && e.target.closest('[data-sheet="oirng"]'),
      t = document.getElementById("oirng"), c = el.oiChart; if (!b || !t || !c) return;
    var d = c.oiSeries.data(), r = c.timeScale().getVisibleLogicalRange(); if (!d.length || !r) return;
    var a = d[Math.max(0, Math.min(d.length - 1, Math.ceil(r.from)))], z = d[Math.max(0, Math.min(d.length - 1, Math.floor(r.to)))];
    t.content.querySelector('[data-rg="from"]').setAttribute("value", oiDay(a.time));
    t.content.querySelector('[data-rg="to"]').setAttribute("value", oiDay(z.time)); }, true);
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") oiFullOff(); });
  document.addEventListener("fullscreenchange", oiFullMark);
  //: THE CLOCK (UTC, or his own time: a press changes it, lot 4) AND THE COUNTDOWN, EACH SECOND; autoscale said as the library holds it (a drag of the scale stops it)
  var clk = document.getElementById("oiclk");
  function tick() { var d = new Date(), z = function (v) { return (v < 10 ? "0" : "") + v; };
    d = new Date(+d + oiTzOff(+d / 1000) * 1000);
    if (clk) clk.textContent = z(d.getUTCHours()) + ":" + z(d.getUTCMinutes()) + ":" + z(d.getUTCSeconds()) + " " + oiTzName();
    (window.oiCharts || []).forEach(function (c) { if (c.oiCount && c.oiCount.a) c.oiCount.a.requestUpdate(); });
    oiScaleMarks(); }
  tick(); setInterval(tick, 1000); window.oiClock = tick;
  oiToolsInit(el);
}
window.oiFullLeave = oiFullLeave; window.oiFavsBar = oiFavsBar; window.oiTfButton = oiTfButton; window.oiTfMark = oiTfMark; window.oiFavToggle = oiFavToggle;
window.oiCtIcon = oiCtIcon; window.oiBarInit = oiBarInit; window.oiShotCanvas = oiShotCanvas; window.oiRange = oiRange;
""".replace("%(favs)s", json.dumps(list(FAVOURITES))).replace(
    "%(ranges)s", json.dumps([list(r) for r in RANGES])).replace("%%", "%")
