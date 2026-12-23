"""THE LONG / SHORT POSITION TOOL OF FRAMING 88, LOT 4 (the asset page for deciding a trade; the mock-ups Vincent validated
on 2026-12-07, `DeskSimulation`): launched from « Indicators » (« Forecasting and measurement », Long Position and Short
Position), drawn as TradingView draws it — from the last candle to the right, the profit box green from the Entry to the
Target, the stop box red from the Entry to the Stop, flat fills without a border, a solid grey Entry line; square handles
on the Target and the Stop, round ones at the Entry line's two ends (the right one its width); TradingView's labels
(distance, %, ticks, Amount; « Open P&L: 0 », Qty, Risk; Risk/reward ratio), compact on a phone. No dotted outline and no
word « Simulation » (A6 revised, Vincent 14:52 and 15:12): while it is selected the real lines and zones are dimmed.

ITS SIZE IS THE TICKET'S (B1): asked of the server (`/api/asset/tool`, `Desk.tool_size`: the ticket's own verdict on the
preparation « Prepare » would write, its quote and free margin included) at each change, never computed here; without
one, the ticket's reason in its place, and no « Prepare ». Placed at the last close, its risk the larger of 1.5 ATR(14)
and 12 % of the prices in view, its Target at 2R and within view.

SELECTED (A2, B4): TradingView's floating bar above it — settings, lock, bin — and « Prepare », our one addition, where
the page says a preparation may be written (`oiToolHost.can`: the account's view read, the ticket a preparation — no
position, no order resting, nothing under way) and the ticket gives its size; the desk judges both again. The real lines' handles are inert while it is selected, and a press
within 5 px of it is its own, selected or not (`oiToolOwns`, read by the page's drag). A press elsewhere unselects it
when released; Escape unselects it, the bin or Delete removes it.

PREPARE (A3, B2, B3): the page's own change of the ticket (`oiToolHost.prepare`): a Limit in the tool's direction at its
three prices, the size, risk, leverage typed and an idea's origin emptied, in one change; nothing sent to an exchange —
the order is the ticket's « Place order » alone. Written, the tool is removed and the preparation keeps its own handles;
refused, the tool stays and its bar says why.

Nothing of it runs until it is chosen; its code rides in the chart's library (`chart.library`)."""
from __future__ import annotations

TOOL_JS = r"""
var OI_T = null, OI_TD = null, OI_TQ = 0;
function oiTC() { var el = document.getElementById("oichart"); return el && el.oiChart; }
function oiTR(x) { return +String(oiPrice(x)).replace(/[$,−]/g, ""); }
function oiTDec(x) { return Math.max(0, Math.min(6, 4 - Math.floor(Math.log10(Math.abs(x) || 1)))); }
function oiTK(k) { return k.close !== undefined ? [k.high, k.low, k.close] : [k.value, k.value, k.value]; }
function oiToolStart(dir) {
  var c = oiTC(); if (!c) return;
  var d = c.oiSeries.data(), n = d.length; if (n < 2) return;
  var e = oiTK(d[n - 1])[2], a = 0, m = Math.min(14, n - 1), sg = dir === "short" ? -1 : 1;
  for (var i = n - m; i < n; i++) { var k = oiTK(d[i]), p = oiTK(d[i - 1])[2]; a += Math.max(k[0], p) - Math.min(k[1], p); }
  a = a / m || e * .01;
  //: A BOX THAT READS FIRST (reviews of b577f428, 5: on a calm chart an ATR's box was shorter than its labels): its risk
  //: the larger of 1.5 ATR(14) and 12 % of the prices in view, its Target at 2R
  //: — its Target kept in view (a quarter of its room to the pane's edge left over)
  var vr = 0, room = 0; try { var ph = c.panes()[0].getHeight(), y0 = c.oiSeries.coordinateToPrice(0),
    y1 = c.oiSeries.coordinateToPrice(ph);
    if (y0 != null && y1 != null) { vr = Math.abs(y0 - y1); room = sg > 0 ? y0 - e : e - y1; } } catch (x) {}
  a = Math.max(a * 1.5, vr * .12);
  if (room > 0) a = Math.min(a, room * .75 / 2);
  oiToolOff();
  //: ANCHORED IN TIME, AS TRADINGVIEW'S (Vincent, 2026-12-09: « copier exactement les comportements de TradingView »):
  //: from the last candle's opening `t0` to `t1`, a fifth of the pane (a third on a phone); the chart scrolled once, at
  //: its drawing, when it would run past the pane — never again, never at a change of timeframe
  var ts = c.timeScale(), bs = ts.options().barSpacing, tf = c.oiTfS || 14400, W = c.oiEl ? c.oiEl.clientWidth : 800,
      nb = Math.max(4, Math.round(W * (W < 600 ? .33 : .2) / bs)), t0 = d[n - 1].time;
  OI_T = {dir: dir, e: oiTR(e), s: oiTR(e - sg * a), t: oiTR(e + sg * 2 * a), sel: true, lock: false, t0: t0, t1: t0 + nb * tf,
          q: null};
  try { var xr = ts.logicalToCoordinate(n - 1 + nb); if (xr !== null && xr > W - 70) ts.scrollToPosition(nb + 4, false); } catch (x) {}
  (window.oiCharts || []).forEach(oiToolOn); oiTBar(); oiToolSize(); }
//: A TIME'S PLACE ON A CHART, AND ITS X: between its candles, before the first, or past the last at its unit's pace
function oiTL(c, t) { var d = c.oiSeries.data(), n = d.length; if (!n) return null; var tf = c.oiTfS || 14400, L;
  if (t >= d[n - 1].time) L = n - 1 + (t - d[n - 1].time) / tf;
  else if (t <= d[0].time) L = (t - d[0].time) / tf;
  else { var lo = 0, hi = n - 1; while (hi - lo > 1) { var m = (lo + hi) >> 1; if (d[m].time <= t) lo = m; else hi = m; }
    L = lo + (t - d[lo].time) / Math.max(1, d[hi].time - d[lo].time); }
  return L; }
function oiTX(c, t) { var L = oiTL(c, t); return L === null ? null : c.timeScale().logicalToCoordinate(L); }
function oiToolOff() { OI_T = null; OI_TD = null; (window.oiCharts || []).forEach(function (c) { oiTDrop(c); }); oiTBar(); }
//: THE DRAWING BAR'S « POSITION » PRESSED WHILE ONE IS DRAWN (framing 106, lot 5; the two buttons of framing 88, C1, there)
function oiTBar() { var b = document.querySelector('#oidb [data-dt="pos"]'); if (b) b.setAttribute("aria-pressed", OI_T ? "true" : "false"); }
function oiTDrop(c) {
  if (c.oiTP) { try { c.oiSeries.detachPrimitive(c.oiTP); } catch (e) {} c.oiTP = null; }
  (c.oiTL || []).forEach(function (l) { try { c.oiSeries.removePriceLine(l); } catch (e) {} }); c.oiTL = null;
  var b = c.oiEl && c.oiEl.querySelector(".oipt"); if (b) b.remove();
  oiToolDim(c, false); }
function oiToolDim(c, on) {
  if (on === undefined) on = !!(OI_T && OI_T.sel);
  c.oiDim = on; if (c.oiEl) c.oiEl.classList.toggle("oiptdim", on);
  Object.keys(c.oiHeld || {}).forEach(function (k) { var l = c.oiHeld[k], o = l.options(), w = (c.oiDimW = c.oiDimW || {});
    if (on && !w[k]) { w[k] = o.color; var h = String(o.color).replace("#", "");
      if (h.length === 6) l.applyOptions({color: "rgba(" + [0, 2, 4].map(function (i) { return parseInt(h.substr(i, 2), 16); }).join(",") + ",.3)"}); }
    else if (!on && w[k]) { l.applyOptions({color: w[k]}); delete w[k]; } });
  (c.oiBoxes || []).forEach(function (q) { if (q && q.a && q.a.requestUpdate) q.a.requestUpdate(); }); }
function oiToolOn(c) {
  oiTDrop(c); if (!OI_T || !c || !c.oiEl) return;
  var el = c.oiEl, s = c.oiSeries, box = document.createElement("div"); box.className = "oipt";
  //: TRADINGVIEW'S COLOURS: its labels white on #585858, its handles white ringed in its blue
  function hd(k, nm, r) { return '<div class="oipth' + (r ? " r" : "") + '" data-k="' + k + '" role="slider" aria-label="' + nm
    + '" style="border-color:#2962FF;background:#ECEDEF"></div>'; }
  //: ITS LABELS TRADINGVIEW'S (Vincent, 2026-12-09: « recopie le même style, le même design »): the Target's green, the
  //: Stop's red, the middle one green or red as its Open PnL, ringed in white
  function lb(k) { return '<div class="oiptl" data-l="' + k + '" style="color:#FFFFFF;background:'
    + (k === "s" ? "#F23645" : "#089981") + (k === "m" ? ";box-shadow:0 0 0 1px #FFFFFF" : "") + '"></div>'; }
  var ic = function (p) { return '<svg viewBox="0 0 24 24" aria-hidden="true">' + p + "</svg>"; };
  box.innerHTML = lb("t") + lb("m") + lb("s")
    + hd("t", "Move Target") + hd("s", "Move Stop") + hd("e", "Move Entry", 1) + hd("w", "Change width", 1)
    + '<div class="oiptb" role="toolbar"><button type="button" data-tb="set" aria-label="Settings" title="Settings">' + ic(OI_GEAR) + "</button>"
    + '<button type="button" data-tb="lock"></button><button type="button" data-tb="x" aria-label="Remove" title="Remove">'
    + ic('<path d="M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 12.5h9l1-12.5M10 10.5v6M14 10.5v6"></path>') + "</button>"
    + '<i class="dsep" hidden></i><button type="button" class="txt" data-tb="prep" hidden>Prepare</button><span class="oisay"></span></div>'
    + '<div class="oipts" hidden>' + ["e", "s", "t"].map(function (k) { return '<label>' + {e: "Entry", s: "Stop", t: "Target"}[k]
      + '<input inputmode="decimal" data-ts="' + k + '"></label>'; }).join("") + "</div>";
  el.appendChild(box);
  //: THREE FINE DOTTED LINES ACROSS THE CHART AT ITS TARGET, STOP AND ENTRY (framing 88, C3, Vincent 2026-12-08: « des
  //: petites lignes en continu, au niveau du stop, de l'entrée et de la target »), as TradingView's price lines
  c.oiTL = [["t", "#089981"], ["s", "#F23645"], ["e", "#808080"]].map(function (x) { return s.createPriceLine({price: OI_T[x[0]],
    color: x[1], lineVisible: true, lineWidth: 1, lineStyle: 1, axisLabelVisible: true, axisLabelColor: x[1],
    axisLabelTextColor: "#FFFFFF", title: ""}); });
  c.oiTP = new OiPrim(function (g, W) { oiTDraw(c, g, W); }); s.attachPrimitive(c.oiTP);
  if (!el.oiTOn) { el.oiTOn = 1; oiTEvents(el); }
  oiToolDim(c); oiTText(); }
function oiTGeo(c, W) {
  //: FROM `t0` TO `t1` ON EVERY TIMEFRAME (Vincent, 2026-12-09: « à chaque fois que je passe d'une time frame à une
  //: autre, ça saute complètement »): the chart's frame never moved for it; past the pane's edge it is cut, as TradingView's
  var s = c.oiSeries, bs = c.timeScale().options().barSpacing, x0 = oiTX(c, OI_T.t0), x1 = oiTX(c, OI_T.t1);
  if (x0 === null || x1 === null) return null;
  return {x0: x0, x1: Math.max(x0 + 4, x1), ye: s.priceToCoordinate(OI_T.e), ys: s.priceToCoordinate(OI_T.s),
          yt: s.priceToCoordinate(OI_T.t), bs: bs, W: W}; }
function oiTDraw(c, g, W) {
  if (!OI_T) return; var G = c.oiTG = oiTGeo(c, W); if (!G || G.ye === null || G.ys === null || G.yt === null) return;
  g.fillStyle = "rgba(8,153,129,.2)"; g.fillRect(G.x0, Math.min(G.ye, G.yt), G.x1 - G.x0, Math.abs(G.yt - G.ye));
  g.fillStyle = "rgba(242,54,69,.2)"; g.fillRect(G.x0, Math.min(G.ye, G.ys), G.x1 - G.x0, Math.abs(G.ys - G.ye));
  g.fillStyle = "#808080"; g.fillRect(G.x0, Math.round(G.ye), G.x1 - G.x0, 1);
  oiTPlace(c, G); }
function oiTPlace(c, G) {
  var b = c.oiEl.querySelector(".oipt"); if (!b) return;
  var cx = (G.x0 + G.x1) / 2, up = G.yt < G.ye, sel = OI_T.sel, H = window.oiToolHost, can = !!(H && H.can()) && oiTSized();
  function at(q, x, y, tr) { q.style.left = x.toFixed(1) + "px"; q.style.top = y.toFixed(1) + "px"; if (tr !== undefined) q.style.transform = tr; }
  var Hh = 0; try { Hh = c.panes()[0].getHeight(); } catch (e) {}
  //: EACH LABEL IN THE PANE (the audit's rule for the chart's names: never over the bar above it nor under the axis)
  function lab(q, y, above) { var w = q.offsetWidth, h = q.offsetHeight, t = above ? y - 6 - h : y;
    at(q, Math.max(2, Math.min(G.W - w - 2, cx - w / 2)), Math.max(2, Math.min((Hh || 1e4) - h - 2, t))); }
  //: THE MIDDLE LABEL BESIDE THE ENTRY LINE, NEVER ON IT (Vincent, 2026-12-09, on xyz:MSTR: « je ne vois même pas le prix
  //: d'entrée parce qu'il est recouvert par la box »): on its Target's side, 3 px from the line, as TradingView's
  var L = b.querySelectorAll(".oiptl"), m = L[1], mt = up ? G.ye - 3 - m.offsetHeight : G.ye + 3, mb = mt + m.offsetHeight + 2;
  lab(m, mt, false);
  //: A SHORT BOX: its two edge labels pushed clear of the middle one, above and under it
  lab(L[0], up ? Math.min(G.yt, mt - 2) : Math.max(G.yt + 6, mb), up);
  lab(L[2], up ? Math.max(G.ys + 6, mb) : Math.min(G.ys, mt - 2), !up);
  //: A HANDLE OUT OF THE PANE NOT DRAWN (never over the bar above it): its price still set in the settings
  [].forEach.call(b.querySelectorAll(".oipth"), function (h) { var k = h.dataset.k, y = k === "t" ? G.yt : k === "s" ? G.ys : G.ye;
    h.hidden = !sel || y < 0 || (Hh > 0 && y > Hh); at(h, k === "w" ? G.x1 : G.x0, y); });
  //: ITS BAR ABOVE ITS TOP LABEL, else under its lower one (never over a label)
  var tb = b.querySelector(".oiptb"), top = parseFloat(L[up ? 0 : 2].style.top) - 44, lw = L[up ? 2 : 0];
  if (top < 4) top = Math.min((Hh || 1e4) - 42, parseFloat(lw.style.top) + lw.offsetHeight + 6);
  tb.hidden = !sel; at(tb, cx, Math.max(4, top), "translate(-50%,0)");
  tb.querySelector('[data-tb="prep"]').hidden = tb.querySelector(".dsep").hidden = !can;
  var lk = tb.querySelector('[data-tb="lock"]'), nm = OI_T.lock ? "Unlock" : "Lock";
  if (lk.title !== nm) { lk.title = nm; lk.setAttribute("aria-label", nm); lk.setAttribute("aria-pressed", OI_T.lock);
    lk.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5.5" y="11" width="13" height="9" rx="1.5"></rect><path d="M8.5 11V8a3.5 3.5 0 0 1 7 0'
      + (OI_T.lock ? "v3" : "") + '"></path></svg>'; }
  //: ITS SETTINGS UNDER IT, never over its labels
  var lo = L[up ? 2 : 0], bot = parseFloat(lo.style.top) + lo.offsetHeight + 6, st = b.querySelector(".oipts");
  st.style.cssText = "left:" + cx.toFixed(1) + "px;top:" + Math.max(4, Math.min((Hh || 1e4) - st.offsetHeight - 2, bot)).toFixed(1) + "px"; }
function oiTText() {
  if (!OI_T) return; var T = OI_T, q = T.q || {}, dS = Math.abs(T.e - T.s), dT = Math.abs(T.t - T.e), dec = oiTDec(T.e),
      tk = Math.pow(10, -dec), rr = dS ? (dT / dS).toFixed(2) : "0", qty = q.qty && !q.why ? +q.qty : null, cap = q.cap ? +q.cap : null;
  function leg(w, d) { var x = w + ": " + d.toFixed(dec) + " (" + (d / T.e * 100).toFixed(2) + "%) " + Math.round(d / tk);
    return qty && cap ? x + ", Amount: " + (cap + (w === "Target" ? 1 : -1) * qty * d).toFixed(2) : x; }
  function cmp(d) { return Math.round(d / tk) + " (" + (d / T.e * 100).toFixed(2) + "%)"; }
  //: TRADINGVIEW'S LABELS, SMALL, ON A LINE EACH (framing 88, C2, Vincent 2026-12-08: « beaucoup trop gros. Je ne vois même
  //: pas la ligne d'entrée »): « Open P&L: 0, Qty: n » and « Risk/Reward Ratio: x »; THE TICKET'S REFUSAL NEVER ON THE
  //: CHART — it is said by the ticket after Prepare — the Qty only for a size the ticket gives
  (window.oiCharts || []).forEach(function (c) { var b = c.oiEl && c.oiEl.querySelector(".oipt"); if (!b) return;
    var ph = c.oiEl.clientWidth < 600, L = b.querySelectorAll(".oiptl");
    L[0].textContent = ph ? cmp(dT) : leg("Target", dT); L[2].textContent = ph ? cmp(dS) : leg("Stop", dS);
    L[1].innerHTML = "";
    //: TRADINGVIEW'S WORDS AND ITS OPEN PNL (Vincent, 2026-12-09): the last price against the Entry, for the Qty the
    //: ticket gives — none without it; the label's colour its sign
    var d = c.oiSeries.data(), px = d.length ? oiTK(d[d.length - 1])[2] : null,
        pnl = qty && px !== null ? (px - T.e) * qty * (T.dir === "short" ? -1 : 1) : null;
    L[1].style.background = pnl !== null && pnl < 0 ? "#F23645" : "#089981";
    if (ph) L[1].appendChild(document.createTextNode((qty ? "Qty " + q.qty + " · " : "") + "RR " + rr));
    else { L[1].appendChild(document.createTextNode(pnl !== null ? "Open PnL: " + pnl.toFixed(2) + ", Qty: " + q.qty : "Risk/reward ratio: " + rr));
      if (pnl !== null) { L[1].appendChild(document.createElement("br")); L[1].appendChild(document.createTextNode("Risk/reward ratio: " + rr)); } }
    [].forEach.call(b.querySelectorAll(".oipts input"), function (i) { if (document.activeElement !== i) i.value = String(T[i.dataset.ts]); });
    (c.oiTL || []).forEach(function (l, i) { l.applyOptions({price: T["tse"[i]]}); });
    if (c.oiTP && c.oiTP.a) c.oiTP.a.requestUpdate(); }); }
//: THE PRICES ITS SIZE WAS READ FOR; « Prepare » only on a size the ticket gives for them (reviews of b577f428)
function oiTKey(T) { return T ? T.e + "|" + T.s + "|" + T.t : ""; }
function oiTSized() { var q = OI_T && OI_T.q; return !!(q && q.qty && !q.why && q.f === oiTKey(OI_T)); }
//: ASKED ONCE ITS PRICES SETTLE (250 ms): three prices typed, one read of the ticket's figures
var OI_TW = 0;
function oiToolSize() { clearTimeout(OI_TW); ++OI_TQ; OI_TW = setTimeout(oiTAsk, 250); }
function oiTAsk() {
  var T = OI_T, H = window.oiToolHost, my = ++OI_TQ, f = oiTKey(T); if (!T || !H) return oiTText();
  H.size({direction: T.dir, entry: T.e, stop: T.s, target: T.t}).then(function (j) {
    if (my !== OI_TQ || OI_T !== T) return; T.q = j && j.ok ? j : {why: (j && j.say) || "Not available"}; T.q.f = f; oiTText(); },
    function () { if (my === OI_TQ && OI_T === T) { T.q = {why: "Not available", f: f}; oiTText(); } }); }
function oiTSel(on) { if (!OI_T || OI_T.sel === on) return; OI_T.sel = on;
  (window.oiCharts || []).forEach(function (c) { oiToolDim(c); if (c.oiTP && c.oiTP.a) c.oiTP.a.requestUpdate(); });
  if (window.oiToolMoved) window.oiToolMoved(); }
function oiTNear(c, e, tol) { var G = c && c.oiTG; if (!OI_T || !G) return false;
  var r = c.chartElement().getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
  return x >= G.x0 - tol && x <= G.x1 + tol && y >= Math.min(G.ye, G.ys, G.yt) - tol && y <= Math.max(G.ye, G.ys, G.yt) + tol; }
window.oiToolOwns = function (e) { var c = oiTC();
  return !!OI_T && (OI_T.sel || oiTNear(c, e, 5) || !!(e.target && e.target.closest && e.target.closest(".oipt"))); };
function oiTEvents(el) {
  var press = null;
  el.addEventListener("pointerdown", function (e) { var c = el.oiChart; press = null; if (!OI_T || !c || e.button || window.oiPriceHid && oiPriceHid(c)) return;
    var h = e.target.closest && e.target.closest(".oipth");
    if (e.target.closest && e.target.closest(".oiptb,.oipts")) return;
    if (window.oiDrOwns && window.oiDrOwns(e)) return;
    if (!h && !oiTNear(c, e, 5)) { press = {x: e.clientX, y: e.clientY}; return; }
    e.preventDefault(); e.stopPropagation(); oiTSel(true);
    if (OI_T.lock) return;
    var y0 = c.oiSeries.coordinateToPrice(e.clientY - c.chartElement().getBoundingClientRect().top);
    OI_TD = {k: h ? h.dataset.k : "all", id: e.pointerId, c: c, p0: y0, v: {e: OI_T.e, s: OI_T.s, t: OI_T.t},
             cx: e.clientX, t0: OI_T.t0, t1: OI_T.t1};
    try { el.setPointerCapture(e.pointerId); } catch (x) {} }, true);
  el.addEventListener("pointermove", function (e) { var D = OI_TD; if (!D || e.pointerId !== D.id) return;
    e.preventDefault(); e.stopPropagation();
    var c = D.c, r = c.chartElement().getBoundingClientRect(), px = c.oiSeries.coordinateToPrice(e.clientY - r.top);
    //: ITS WIDTH AND ITS PLACE IN WHOLE BARS OF THE CHART SHOWN, KEPT AS TIMES (TradingView's)
    var gb = c.oiTG && c.oiTG.bs, tf = c.oiTfS || 14400, bars = gb ? Math.round((e.clientX - D.cx) / gb) : 0;
    if (D.k === "w") OI_T.t1 = Math.max(OI_T.t0 + 2 * tf, D.t1 + bars * tf);
    else if (px !== null && px > 0) {
      if (D.k === "all") { var dp = px - D.p0; ["e", "s", "t"].forEach(function (k) { OI_T[k] = oiTR(D.v[k] + dp); });
        OI_T.t0 = D.t0 + bars * tf; OI_T.t1 = D.t1 + bars * tf; }
      else OI_T[D.k] = oiTR(px); }
    oiTText(); }, true);
  function up(e) { var D = OI_TD;
    if (D && e.pointerId === D.id) { OI_TD = null; oiToolSize(); return; }
    if (press && OI_T && OI_T.sel && e.type === "pointerup" && Math.abs(e.clientX - press.x) + Math.abs(e.clientY - press.y) < 6) oiTSel(false);
    press = null; }
  el.addEventListener("pointerup", up, true); el.addEventListener("pointercancel", up, true);
  ["mousedown", "mousemove", "touchstart", "touchmove"].forEach(function (t) { el.addEventListener(t, function (e) {
    if (!OI_TD && !(e.target.closest && e.target.closest(".oipt"))) return;
    e.stopPropagation(); if (t === "touchmove" && e.cancelable) e.preventDefault(); }, {capture: true, passive: false}); });
  el.addEventListener("click", function (e) { var b = e.target.closest && e.target.closest("[data-tb]"); if (!b || !OI_T) return;
    var a = b.dataset.tb, box = el.querySelector(".oipt");
    if (a === "x") return oiToolOff();
    if (a === "lock") { OI_T.lock = !OI_T.lock; return oiTText(); }
    if (a === "set") { var st = box.querySelector(".oipts"); st.hidden = !st.hidden; return oiTText(); }
    if (a === "prep" && window.oiToolHost && oiTSized()) { var T = OI_T, say = box.querySelector(".oisay");
      window.oiToolHost.prepare({direction: T.dir, entry: T.e, stop: T.s, target: T.t}, say, function () { if (OI_T === T) oiToolOff(); }); } });
  el.addEventListener("change", function (e) { var i = e.target.closest && e.target.closest("[data-ts]"); if (!i || !OI_T) return;
    var v = (window.oiPlain || Number)(i.value), x = +v; if (x > 0) { OI_T[i.dataset.ts] = oiTR(x); oiToolSize(); } oiTText(); }); }
document.addEventListener("keydown", function (e) { if (!OI_T || !OI_T.sel || (e.target.matches && e.target.matches("input,textarea"))) return;
  if (e.key === "Escape") oiTSel(false); else if (e.key === "Delete" || e.key === "Backspace") oiToolOff(); });
document.addEventListener("click", function (e) { var b = e.target.closest && e.target.closest("[data-tool]"); if (!b) return;
  if (window.oiUI) window.oiUI.close(); oiToolStart(b.dataset.tool); });
window.oiToolOn = oiToolOn; window.oiToolDim = oiToolDim; window.oiToolStart = oiToolStart; window.oiToolOff = oiToolOff;
window.oiToolText = function () { if (OI_T) oiTText(); };
window.oiToolRefresh = function () { (window.oiCharts || []).forEach(function (c) { if (c.oiTP && c.oiTP.a) c.oiTP.a.requestUpdate(); }); };
window.oiToolState = function () { return OI_T && {dir: OI_T.dir, entry: OI_T.e, stop: OI_T.s, target: OI_T.t, sel: OI_T.sel, lock: OI_T.lock, q: OI_T.q, t0: OI_T.t0, t1: OI_T.t1,
  sized: !!OI_T.q && OI_T.q.f === oiTKey(OI_T)}; };
"""
#: ITS COMMENTS STAY HERE, NEVER SENT (the page's load budget, `tests/test_asset_page_load_budget.py`)
TOOL_JS = "\n".join(line for line in TOOL_JS.splitlines() if not line.lstrip().startswith("//"))
