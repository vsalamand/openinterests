"""THE ASSET PAGE'S CHART SETTINGS AND DRAWINGS, FRAMING 106, LOTS 4 AND 5 (Vincent, 2026-12-21, on the mock-ups of
openinterests-reviews `106-asset-page`: « j'adore, bravo. Je valide ! »; shots `chart-settings-1280`, `drawing-1280`).

Two scripts:

- `KEPT_JS`, in the chart's library: the settings he kept, read at each drawing (so the first one has no flash), the time
  axis in his own time zone, and their one door (`oiLazy`);
- `LAZY_JS`, in the library too but run only on the first use of a tool, or once the chart is drawn when this
  asset holds drawings: the settings dialog, the right click's menu, the drawing bar's tools, their handles, their
  floating bar, undo and redo. A first visit that draws nothing never runs it.

The settings are one object of the chart's store (`cs`), every asset's; the drawings one key per asset (`oi.dr.<coin>`),
each point a time and a price, so a drawing holds at every interval. Nothing here reads or writes an order."""
from __future__ import annotations

import json

#: THE MOCK-UP'S ICONS (`mockup/js/icons.js`), TradingView's shapes redrawn
ICONS = {
    "cross": '<path d="M12 3v7M12 14v7M3 12h7M14 12h7"></path>',
    "trend": '<path d="M5 19L19 5"></path><circle cx="5" cy="19" r="1.6"></circle><circle cx="19" cy="5" r="1.6"></circle>',
    "ray": '<path d="M5 19L21 3"></path><circle cx="5" cy="19" r="1.6"></circle><circle cx="11" cy="13" r="1.6"></circle>',
    "hline": '<path d="M3 12h18"></path><circle cx="12" cy="12" r="1.6"></circle>',
    "hray": '<path d="M7 12h14"></path><circle cx="7" cy="12" r="1.6"></circle>',
    "vline": '<path d="M12 3v18"></path><circle cx="12" cy="12" r="1.6"></circle>',
    "fib": '<path d="M3 5h18M3 9.5h18M3 14h18M3 19h18"></path><circle cx="6" cy="19" r="1.4"></circle><circle cx="18" cy="5" r="1.4"></circle>',
    "rect": '<rect x="4.5" y="6.5" width="15" height="11" rx="1"></rect>',
    "long": '<path d="M4 4.5v15h16"></path><path d="M7 6h12v5H7z" fill="currentColor" opacity=".25" stroke="none"></path><path d="M7 11h12M7 11v6h12"></path>',
    "short": '<path d="M4 4.5v15h16"></path><path d="M7 12h12v5H7z" fill="currentColor" opacity=".25" stroke="none"></path><path d="M7 12h12M7 12V6h12"></path>',
    "text": '<path d="M6 6h12M12 6v13M9.5 19h5"></path>',
    "measure": '<path d="M4 16L16 4l4 4L8 20z"></path><path d="M8 12l1.5 1.5M10.5 9.5l1.5 1.5M13 7l1.5 1.5"></path>',
    "mag": '<path d="M6 4v8a6 6 0 0012 0V4"></path><path d="M6 8h3M15 8h3M9 4v8a3 3 0 006 0V4"></path>',
    "dlk": '<rect x="5.5" y="10.5" width="13" height="9" rx="1.5"></rect><path d="M8.5 10.5V8a3.5 3.5 0 016.8-1.2"></path>',
    "dlk1": '<rect x="5.5" y="10.5" width="13" height="9" rx="1.5"></rect><path d="M8.5 10.5V8a3.5 3.5 0 017 0v2.5"></path>',
    "dhd": '<path d="M2.8 12s3.4-6 9.2-6 9.2 6 9.2 6-3.4 6-9.2 6-9.2-6-9.2-6z"></path><circle cx="12" cy="12" r="2.6"></circle>',
    "bin": '<path d="M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 12.5h9l1-12.5M10 10.5v6M14 10.5v6"></path>',
    "pen": '<path d="M4.5 19.5l1-4.5L16 4.5l3.5 3.5L9 18.5z"></path><path d="M13.5 7l3.5 3.5"></path>',
    "gear": '<circle cx="12" cy="12" r="2.8"></circle><path d="M12 3.5l1.6 1.9 2.4-.5.8 2.3 2.3.8-.5 2.4 1.9 1.6-1.9 1.6.5 2.4-2.3.8-.8 2.3-2.4-.5L12 20.5l-1.6-1.9-2.4.5-.8-2.3-2.3-.8.5-2.4L3.5 12l1.9-1.6-.5-2.4 2.3-.8.8-2.3 2.4.5z"></path>',
    "width": '<path d="M4 7h16" stroke-width="1"></path><path d="M4 12h16" stroke-width="2"></path><path d="M4 17.5h16" stroke-width="3"></path>',
    "candles": '<path d="M8 4v3M8 17v3M16 3v4M16 15v5"></path><rect x="5.5" y="7" width="5" height="10" rx="1"></rect><rect x="13.5" y="7" width="5" height="8" rx="1"></rect>',
}
#: THE BAR (DIRECTION §2.8): each button's key, its name, whether it holds several tools; None the hairline
BAR = (("cross", "Crosshair", 0), ("trend", "Lines", 1), ("fib", "Fib retracement", 0), ("rect", "Rectangle", 0),
       ("long", "Position", 1), ("text", "Text", 0), ("measure", "Measure", 0), None,
       ("mag", "Magnet", 0), ("dlk", "Lock all drawings", 0), ("dhd", "Hide all drawings", 0), ("bin", "Remove", 1))


def bar_html() -> str:
    """THE LEFT BAR, 40 px, on a computer (a phone opens the same tools from the pencil of the chart's bar)."""
    def one(x):
        if x is None:
            return "<hr>"
        k, name, many = x
        group = {"trend": "lines", "long": "pos"}.get(k, k)
        return (f'<button type="button" data-dt="{group}" aria-label="{name}" title="{name}"'
                + (' aria-haspopup="menu"' if k == "bin" else f' aria-pressed="{"true" if k == "cross" else "false"}"')
                + f'><svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[k]}</svg>{"<i></i>" if many else ""}</button>')
    return '<div class="dbar" id="oidb" role="toolbar" aria-label="Drawing">' + "".join(map(one, BAR)) + "</div>"


KEPT_JS = r"""
//: FRAMING 106, LOT 4: THE CHART'S SETTINGS (the gear; `chart-settings-1280`), one object of the store; what it does not
//: hold is the default here. b, e, w: the body, the borders, the wick, u and d their colours up and down; pc coloured on the
//: previous close; l…: the legend's parts; gr the grid, cr the crosshair's style, bg the background
var OI_CS0 = {b: 1, bu: "#3DD68C", bd: "#F0616D", e: 1, eu: "#3DD68C", ed: "#F0616D", w: 1, wu: "#3DD68C", wd: "#F0616D", pc: 0,
  ls: 1, lo: 1, lc: 1, lv: 1, li: 1, ln: 1, cd: 1, pl: 1, rp: 1, hl: 0, iv: 0, tz: "utc", gr: "h", cr: 2, bg: ""};
function oiCs(k) { var o = oiStoreGet("cs", null), v = o && typeof o === "object" ? o[k] : undefined; return v === undefined ? OI_CS0[k] : v; }
//: THE CANDLES' COLOURS WHERE EVERY TYPE READS THEM (`oiCt`, `oiLastColour`, the countdown)
function oiCsCol() { OI_UP = oiCs("bu"); OI_DN = oiCs("bd"); OI_UP_DIM = oiRgba(OI_UP, .32); OI_DN_DIM = oiRgba(OI_DN, .32); }
//: EACH CANDLE COLOURED ON THE CLOSE BEFORE IT (TradingView's): its own colours, taken away with the setting or the type
function oiPcOne(k, a, hollow) { var up = k.close >= (a ? a.close : k.open), c = up ? OI_UP : OI_DN;
  return {time: k.time, open: k.open, high: k.high, low: k.low, close: k.close, color: !oiCs("b") || hollow && k.close >= k.open ? OI_NONE : c,
    borderColor: hollow ? c : oiCs(up ? "eu" : "ed"), wickColor: oiCs(up ? "wu" : "wd")}; }
function oiPc(c, on, hollow) { if (!on && !c.oiPcOn) return; var s = c.oiSeries, d = s.data(), ts = c.timeScale(), r = ts.getVisibleLogicalRange();
  c.oiPcOn = on ? hollow ? 2 : 1 : 0;
  s.setData(d.map(function (k, i) { return on ? oiPcOne(k, d[i - 1], hollow) : {time: k.time, open: k.open, high: k.high, low: k.low, close: k.close}; }));
  if (r) ts.setVisibleLogicalRange(r); }
function oiPcLast(c) { if (!c.oiPcOn) return; var d = c.oiSeries.data(), n = d.length; if (n) c.oiSeries.update(oiPcOne(d[n - 1], d[n - 2], c.oiPcOn === 2)); }
//: THE HIGHEST AND THE LOWEST PRICE IN VIEW, their prices on the axis
function OiHl(c) { this.c = c; this.v = []; }
OiHl.prototype.attached = function (a) { this.a = a; };
OiHl.prototype.detached = function () { this.a = null; };
OiHl.prototype.updateAllViews = function () { var c = this.c, d = c.oiSeries.data(), r = c.timeScale().getVisibleLogicalRange(), hi = null, lo = null, i, k; this.v = [];
  if (!r || !d.length) return;
  for (i = Math.max(0, Math.ceil(r.from)); i <= Math.min(d.length - 1, Math.floor(r.to)); i++) { k = d[i]; if (hi === null || k.high > hi) hi = k.high; if (lo === null || k.low < lo) lo = k.low; }
  if (hi !== null) this.v = [["High", hi], ["Low", lo]]; };
OiHl.prototype.priceAxisViews = function () { var c = this.c; return this.v.map(function (x) { return {coordinate: function () { return c.oiSeries.priceToCoordinate(x[1]); },
  text: function () { return oiPrice(x[1]); }, textColor: function () { return "#ECEDEF"; }, backColor: function () { return "#363A45"; },
  visible: function () { return true; }, tickVisible: function () { return false; }}; }); };
OiHl.prototype.paneViews = function () { var me = this; return [{zOrder: function () { return "top"; }, renderer: function () { return {draw: function (t) {
  t.useMediaCoordinateSpace(function (sc) { var g = sc.context; g.font = "500 11px Inter,system-ui,sans-serif"; g.textAlign = "right"; g.textBaseline = "middle"; g.fillStyle = "#9299A3";
    me.v.forEach(function (x) { var y = me.c.oiSeries.priceToCoordinate(x[1]); if (y !== null) g.fillText(x[0], sc.mediaSize.width - 6, y); }); }); }}; }}]; };
//: THE SETTINGS ON A CHART JUST DRAWN, OR LIVE FROM THE DIALOG; the candles' own are `oiCt`'s
function oiCsOn(c) { if (!c || !c.oiSeries || !c.oiP) return;
  var s = c.oiSeries, now = !c.oiP.to, g = oiCs("gr"), cr = oiCs("cr"), el = c.oiEl;
  if (c.oiBg === undefined) c.oiBg = c.options().layout.background.color;
  c.applyOptions({layout: {background: {type: "solid", color: oiCs("bg") || c.oiBg}}, grid: {vertLines: {visible: g === "b", color: "#161c25"}, horzLines: {visible: g !== "n"}},
    crosshair: {vertLine: {style: cr}, horzLine: {style: cr}}});
  s.applyOptions({priceLineVisible: now && !!oiCs("pl"), lastValueVisible: now && !!oiCs("rp")});
  c.oiLast = now && !!oiCs("rp");
  if (!!oiCs("hl") !== !!c.oiHl) { if (c.oiHl) { s.detachPrimitive(c.oiHl); c.oiHl = null; } else { c.oiHl = new OiHl(c); s.attachPrimitive(c.oiHl); } }
  if (el) [["ls", "nS"], ["lo", "nO"], ["lc", "nC"], ["lv", "nV"], ["li", "nI"], ["ln", "nL"]].forEach(function (x) { el.classList.toggle(x[1], !oiCs(x[0])); });
  if (c.oiCount && c.oiCount.a) c.oiCount.a.requestUpdate(); }
function oiCountOn(c) { return !!(c.oiCount && oiCs("cd") && oiCs("rp")); }
//: THE TIME AXIS IN UTC OR IN HIS OWN TIME: the library weighs its marks in UTC, so a day would change at 01:00 in Paris;
//: read in local time, each point is weighed at its local hour
function oiTzOff(t) { return oiCs("tz") === "local" ? -new Date(t * 1000).getTimezoneOffset() * 60 : 0; }
function oiZ(v) { return (v < 10 ? "0" : "") + v; }
function oiTzTick(t, k) { var o = oiTzOff(t), d; if (!o) return null; d = new Date((t + o) * 1000);
  return k === 0 ? String(d.getUTCFullYear()) : k === 1 ? d.toLocaleString("en-US", {month: "short", timeZone: "UTC"}) : k === 2 ? String(d.getUTCDate())
    : oiZ(d.getUTCHours()) + ":" + oiZ(d.getUTCMinutes()); }
//: THE CROSSHAIR'S DATE (DIRECTION §2.10): « Mon 21 Dec '26 12:00 »
function oiTzTime(t) { var d = new Date((t + oiTzOff(t)) * 1000), n = function (o) { o.timeZone = "UTC"; return d.toLocaleString("en-US", o); };
  return n({weekday: "short"}) + " " + d.getUTCDate() + " " + n({month: "short"}) + " '" + oiZ(d.getUTCFullYear() % 100) + (OI_U < 86400 ? " " + oiZ(d.getUTCHours()) + ":" + oiZ(d.getUTCMinutes()) : ""); }
function oiTzMake(el, o) { var L = LightweightCharts, B = L.defaultHorzScaleBehavior(), b = new B(), f = b.fillWeightsForPoints;
  b.fillWeightsForPoints = function (p, i) { var n = p.length, a = Math.max(0, (i || 0) - 1), q;
    if (!n || oiCs("tz") !== "local") return f.call(b, p, i);
    q = p.slice(a).map(function (x) { var t = +x.originalTime; return {time: b.convertHorzItemToInternal(t + oiTzOff(t)), timeWeight: x.timeWeight, originalTime: t}; });
    f.call(b, q, i ? 1 : 0); q.forEach(function (x, j) { p[a + j].timeWeight = x.timeWeight; }); };
  o.localization.timeFormatter = oiTzTime; o.timeScale.tickMarkFormatter = oiTzTick;
  return L.createChartEx(el, b, o); }
function oiTzSet() { (window.oiCharts || []).slice().forEach(function (c) { if (c.oiEl && c.oiEl.oiRedraw) c.oiEl.oiRedraw(); }); if (window.oiClock) window.oiClock(); }
function oiTzName() { var m = -new Date().getTimezoneOffset(), a = Math.abs(m); return "UTC" + (oiCs("tz") !== "local" || !m ? "" : (m < 0 ? "\u2212" : "+") + Math.floor(a / 60) + (a % 60 ? ":" + oiZ(a % 60) : "")); }
//: THE TOOLS AND THE DIALOG, SET UP ONCE ON THE FIRST USE (`oiToolsRun`): a visit that draws nothing never runs them
function oiLazy(f) { if (!window.oiDt) oiToolsRun(); f(); }
function oiDrKey(c) { return "oi.dr." + ((c && c.oiP && c.oiP.coin) || ""); }
//: THE BAR'S THREE SWITCHES AS KEPT, THE TOOL IN HAND
function oiDbMarks(tool) { [].forEach.call(document.querySelectorAll("#oidb [data-dt]"), function (b) { var k = b.dataset.dt; if (k === "bin") return;
  b.setAttribute("aria-pressed", (k === "mag" || k === "dlk" || k === "dhd" ? !!oiStoreGet(k, 0) : k === (tool || "cross")) ? "true" : "false"); }); }
//: IN A FIELD EVERY KEY TYPES (build rule 1)
function oiField(t) { return !!(t && t.closest && t.closest("input,textarea,select,[contenteditable]")); }
var OI_DK = {KeyT: "trend", KeyH: "hline", KeyV: "vline", KeyF: "fib"};
function oiToolsInit(el) { var hold = 0, held = null, db = document.getElementById("oidb"); oiDbMarks();
  document.addEventListener("click", function (e) { var t = e.target.closest ? e.target : null, b = t && t.closest("[data-dt]"), g = t && t.closest("[data-cset]");
    if (t && t.closest("#oiclk")) { var o = Object.assign({}, oiStoreGet("cs", null)); if (oiCs("tz") === "local") delete o.tz; else o.tz = "local"; oiStoreSet("cs", o); oiTzSet(); return; }
    if (g) return oiLazy(function () { window.oiCsOpen(g); });
    if (!b) return; if (held === b) { held = null; return; }
    var mark = !!t.closest("[data-dt]>i"); oiLazy(function () { window.oiDt(b, mark); }); });
  //: A LONG PRESS ON A GROUP OPENS ITS TOOLS, as a press on its mark
  if (db) { db.addEventListener("pointerdown", function (e) { var b = e.target.closest("[data-dt]"); held = null; clearTimeout(hold); if (!b || !b.querySelector("i")) return;
      hold = setTimeout(function () { held = b; oiLazy(function () { window.oiDt(b, true); }); }, 450); });
    ["pointerup", "pointerleave", "pointercancel"].forEach(function (k) { db.addEventListener(k, function () { clearTimeout(hold); }); }); }
  el.addEventListener("contextmenu", function (e) { if (oiP5Phone() || oiField(e.target)) return; e.preventDefault(); var x = e.clientX, y = e.clientY;
    oiLazy(function () { window.oiCtx(x, y); }); });
  document.addEventListener("keydown", function (e) { var k = OI_DK[e.code]; if (!k || !e.altKey || e.metaKey || e.ctrlKey || oiField(e.target) || document.querySelector(".ilw,.wz,.sheet[open]")) return;
    e.preventDefault(); oiLazy(function () { window.oiDrArm(k); }); });
  //: DRAWINGS KEPT FOR THIS ASSET, or a group's last tool: the file read once the chart is on screen
  el.addEventListener("oi-drawn", function () { var ls = oiLs(), v = null; if (window.oiDt) return;
    try { v = ls && ls.getItem(oiDrKey(el.oiChart)); } catch (x) {}
    if (v && v !== "[]" || oiStoreGet("dl", null)) setTimeout(function () { oiLazy(function () {}); }, 0); }); }
"""

LAZY_CSS = """
.cset.sd{width:640px;height:460px;left:calc(50% - 320px);top:max(16px,calc(50% - 230px))}
.cset .cm{display:flex;flex:1;min-height:0;border-top:1px solid var(--oi-line2)}.cset .cl{width:168px;flex:none;box-sizing:border-box;padding:8px;border-right:1px solid var(--oi-line2)}
.cset .cl button{display:flex;align-items:center;gap:10px;width:100%;height:36px;padding:0 10px;border:0;border-radius:6px;background:none;color:var(--oi-sub)}
.cset .cl .on{background:var(--oi-chip);color:var(--oi-text)}.cset .sb{padding:12px 24px}
.dfy{position:fixed;z-index:1004;width:236px;padding:4px 0;border:1px solid var(--oi-line2);border-radius:8px;background:var(--oi-raise);box-shadow:0 8px 24px rgba(0,0,0,.5)}
.dfy button{display:flex;align-items:center;gap:10px;width:100%;height:32px;padding:0 12px;border:0;background:none;color:var(--oi-text);font-size:var(--oi-fs-xs);text-align:left}
.dfy svg{color:var(--oi-sub)}.dfy button:hover,.dfy button:focus-visible{background:var(--oi-chip);outline:0}.dfy button:disabled{color:var(--oi-dim);background:none;cursor:default}
.dfy kbd{margin-left:auto;padding:0;border:0;background:none;color:var(--oi-sub);font:inherit}.dfy hr{height:1px;margin:4px 0;border:0;background:var(--oi-line2)}.dfy button[aria-pressed=true]::after{content:"✓";margin-left:auto}
.dfl{position:absolute;z-index:6;display:flex;align-items:center;gap:2px;padding:3px;border:1px solid var(--oi-line2);border-radius:8px;background:var(--oi-raise);box-shadow:0 8px 24px rgba(0,0,0,.5)}
.oimx:not(.oimx0)>.dfl{visibility:hidden!important}.dfl>button{display:flex;align-items:center;justify-content:center;width:28px;height:28px;padding:0;border:0;border-radius:6px;background:none;color:var(--oi-sub)}
.dfl>button:hover{background:var(--oi-chip);color:var(--oi-text)}.dfl>button>i{width:14px;height:14px;border-radius:3px}.dfl>s{width:1px;height:16px;margin:0 2px;background:var(--oi-line2)}
.dtx{position:absolute;z-index:6;width:200px;padding:2px 4px;border:1px solid var(--oi-line2);border-radius:4px;background:var(--oi-bg);color:var(--oi-text);font:500 var(--oi-fs-md) var(--oi-font);outline:0}
.oidw,.oidw *{cursor:crosshair!important}.oidh,.oidh *{cursor:pointer!important}
@media (max-width:899px){.cset.sd{left:0;top:auto;width:100%;height:70dvh}.cset .cm{flex-direction:column}.cset .cl{display:flex;width:100%;border-right:0;border-bottom:1px solid var(--oi-line2);overflow-x:auto}
 .cset .cl button{width:auto;height:40px}.dfy.up{left:0;right:0;bottom:0;width:auto;max-height:70dvh;overflow:auto;padding:8px 0 calc(8px + env(safe-area-inset-bottom));border-width:1px 0 0;border-radius:14px 14px 0 0}
 .dfy.up button{height:44px;padding:0 16px;font-size:var(--oi-fs-ph)}.dfy.up kbd{display:none}.dfl>button{width:40px;height:40px}.dtx{font-size:var(--oi-fs-ph)}}
"""

LAZY_JS = r"""
function oiToolsRun() {
var IC = %(icons)s, st = document.createElement("style"); st.textContent = %(css)s; document.head.appendChild(st);
function ic(k) { return '<svg viewBox="0 0 24 24" aria-hidden="true">' + IC[k] + "</svg>"; }
function $c() { return oiI3Chart(); }

//: ---- MENUS: a flyout beside its button, the right click's, a sheet on a phone. A press outside or Escape closes them,
//: the selected drawing stays selected (build rules 3 and 4)
var FL = null;
function flOff(back) { if (!FL) return; var f = FL; FL = null; f.el.remove(); if (f.by) f.by.setAttribute("aria-expanded", "false"); if (back && f.by) f.by.focus({preventScroll: true}); }
function row(r) { return r === 0 ? "<hr>" : '<button type="button" role="menuitem" data-go="' + r[0] + '"' + (r[4] ? " disabled" : "") + (r[5] === undefined ? "" : ' aria-pressed="' + !!r[5] + '"') + ">" + (r[1] ? ic(r[1]) : "") + "<span>" + r[2] + "</span>" + (r[3] ? "<kbd>" + r[3] + "</kbd>" : "") + "</button>"; }
function fly(by, rows, go, x, y) { if (FL && by && FL.by === by) return flOff(); flOff(); var w = document.createElement("div"), r, f;
  w.className = "i3d dfy"; w.setAttribute("role", "menu"); w.innerHTML = '<i class="hd"></i>' + rows.map(row).join(""); oiHost().appendChild(w); FL = {el: w, by: by};
  if (by) { by.setAttribute("aria-expanded", "true"); r = by.getBoundingClientRect(); x = r.right + 6; y = r.top; }
  if (oiP5Phone()) w.classList.add("up");
  else { w.style.left = Math.max(8, Math.min(x, innerWidth - w.offsetWidth - 8)) + "px"; w.style.top = Math.max(8, Math.min(y, innerHeight - w.offsetHeight - 8)) + "px"; }
  w.addEventListener("click", function (e) { var b = e.target.closest("[data-go]"); e.stopPropagation(); if (!b || b.disabled) return; flOff(); go(b.dataset.go); });
  w.addEventListener("keydown", function (e) { var d = e.key === "ArrowDown" ? 1 : e.key === "ArrowUp" ? -1 : 0, a; if (!d) return; e.preventDefault();
    a = [].filter.call(w.querySelectorAll("button"), function (b) { return !b.disabled; }); a[(a.indexOf(document.activeElement) + d + a.length) % a.length].focus(); });
  f = w.querySelector("button:not(:disabled)"); if (f && by && by.matches(":focus-visible")) f.focus({preventScroll: true}); }
document.addEventListener("pointerdown", function (e) { if (FL && !FL.el.contains(e.target) && !(FL.by && FL.by.contains(e.target))) flOff(); }, true);

//: ---- THE DRAWINGS OF THIS ASSET. `d` them, `sel` the selected one's id, `tool` the tool in hand, `cur` the one being
//: drawn, `m` a measure (never kept), `u` and `r` what undo and redo give back
var D = {key: null, d: [], sel: null, tool: "cross", cur: null, m: null, drag: null, down: null, u: [], r: []}, BLUE = "#5B9CF6",
    NM = {trend: "Trend line", ray: "Ray", hline: "Horizontal line", hray: "Horizontal ray", vline: "Vertical line", fib: "Fib retracement", rect: "Rectangle", text: "Text", measure: "Measure",
          long: "Long position", short: "Short position"},
    LN = ["trend", "ray", "hline", "hray", "vline"], KB = {trend: "⌥T", hline: "⌥H", vline: "⌥V", fib: "⌥F"},
    FIB = [[0, "#9299A3"], [.236, "#F0616D"], [.382, "#E9B44C"], [.5, "#3DD68C"], [.618, "#7FD4FF"], [.786, "#4F86F7"], [1, "#9299A3"]];
function two(k) { return ["trend", "ray", "fib", "rect", "measure"].indexOf(k) >= 0; }
function good(o) { return o && NM[o.k] && Array.isArray(o.p) && o.p.length === (two(o.k) ? 2 : 1) && o.p.every(function (q) { return q && isFinite(q.t) && q.v > 0; }); }
function load() { var c = $c(), v = null; if (!c) return; D.key = oiDrKey(c); try { v = JSON.parse(oiLs().getItem(D.key)); } catch (e) {} D.d = Array.isArray(v) ? v.filter(good) : []; }
function save() { try { if (D.d.length) oiLs().setItem(D.key, JSON.stringify(D.d)); else oiLs().removeItem(D.key); } catch (e) {} }
function draw() { (window.oiCharts || []).forEach(function (c) { if (c.oiDrP && c.oiDrP.a) c.oiDrP.a.requestUpdate(); }); bar(); }
function sel() { return D.d.filter(function (o) { return o.id === D.sel; })[0] || null; }
function select(o) { D.sel = o ? o.id : null; if (o) oiTSel(false); ppOff(); draw(); }
//: UNDO AND REDO: what was there, whole; the indicators too when a removal took them
function ind() { return JSON.stringify([oiStoreGet("inds", null), oiStoreGet("novol", null), oiI3On()]); }
function shot(i) { return {d: JSON.stringify(D.d), i: i ? ind() : null}; }
function keep(i) { D.u.push(shot(i)); if (D.u.length > 50) D.u.shift(); D.r = []; }
function back(a, b) { var x = a.pop(), v; if (!x) return; b.push(shot(x.i)); D.d = JSON.parse(x.d); D.cur = null; if (!sel()) D.sel = null; save();
  if (x.i) { v = JSON.parse(x.i); oiStoreSet("inds", v[0]); oiStoreSet("novol", v[1]); oiI3Put("oi.ind3", v[2]); indAll(); } draw(); }
function indAll() { oiIndAll(); oiVolAll(); oiI3All(); }

//: ---- A TIME'S BAR AND BACK (every point is a time and a price: it holds at every interval), as TradingView snaps to bars
function lt(c, L) { var d = c.oiSeries.data(), n = d.length, tf = c.oiTfS || 14400; if (!n) return null; L = Math.round(L);
  return L < 0 ? d[0].time + L * tf : L >= n ? d[n - 1].time + (L - n + 1) * tf : d[L].time; }
//: THE MAGNET: the nearest of the candle's open, high, low and close within 40 px
function at(c, x, y) { var L = c.timeScale().coordinateToLogical(x), v = c.oiSeries.coordinateToPrice(y), k, best = 40; if (L === null || v === null) return null;
  if (oiStoreGet("mag", 0) && (k = c.oiSeries.data()[Math.round(L)])) [k.open, k.high, k.low, k.close].forEach(function (p) { var q = Math.abs(c.oiSeries.priceToCoordinate(p) - y); if (q < best) { best = q; v = p; } });
  return v > 0 ? {t: lt(c, L), v: best < 40 ? v : oiTR(v)} : null; }
function xy(c, q) { var x = oiTX(c, q.t), y = c.oiSeries.priceToCoordinate(q.v); return x === null || y === null ? null : [x, y]; }
function ends(c, o) { var p = o.p.map(function (q) { return xy(c, q); }); return p.every(Boolean) ? p : null; }
function hands(o, p, W) { var a = p[0], b = p[1]; return o.k === "rect" ? [a, b, [a[0], b[1]], [b[0], a[1]]] : o.k === "hline" ? [[W / 2, a[1]]] : o.k === "text" ? [] : p; }
function far(a, b) { var x = b[0] - a[0], y = b[1] - a[1], l = Math.hypot(x, y) || 1; return [a[0] + x / l * 1e4, a[1] + y / l * 1e4]; }
function fibs(o) { return FIB.map(function (l) { return [l[0], l[1], o.p[1].v + (o.p[0].v - o.p[1].v) * l[0]]; }); }

//: ---- ONE DRAWING PAINTED
function paint(c, g, o, W, H) { var p = ends(c, o), a, b, x0, x1, last, t; if (!p) return; a = p[0]; b = p[1]; g.save(); g.strokeStyle = g.fillStyle = o.c || BLUE; g.lineWidth = o.w || 2; g.setLineDash([]);
  function line(x, y, u, v) { g.beginPath(); g.moveTo(x, y); g.lineTo(u, v); g.stroke(); }
  if (o.k === "trend") line(a[0], a[1], b[0], b[1]);
  else if (o.k === "ray") { t = far(a, b); line(a[0], a[1], t[0], t[1]); }
  else if (o.k === "hline" || o.k === "hray") line(o.k === "hray" ? a[0] : 0, a[1], Math.max(W, a[0]), a[1]);
  else if (o.k === "vline") line(a[0], 0, a[0], H);
  else if (o.k === "rect") { g.globalAlpha = .12; g.fillRect(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1])); g.globalAlpha = 1;
    g.strokeRect(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1])); }
  else if (o.k === "text") { g.font = "500 14px Inter,system-ui,sans-serif"; g.textBaseline = "middle"; o.tw = g.measureText(o.s || "").width; if (D.ed !== o.id) g.fillText(o.s || "", a[0], a[1]); }
  else if (o.k === "fib") { x0 = Math.min(a[0], b[0]); x1 = Math.max(a[0], b[0], x0 + 8); g.font = "500 11px Inter,system-ui,sans-serif"; g.textBaseline = "bottom"; g.lineWidth = o.w || 1; last = null;
    fibs(o).forEach(function (l) { var y = c.oiSeries.priceToCoordinate(l[2]); if (y === null) return;
      if (last !== null) { g.fillStyle = oiRgba(l[1], .08); g.fillRect(x0, Math.min(y, last), x1 - x0, Math.abs(y - last)); } last = y;
      g.strokeStyle = oiRgba(l[1], .8); line(x0, y, x1, y); g.fillStyle = l[1]; g.fillText(l[0] + " (" + oiPrice(l[2]) + ")", x0 + 4, y - 2); });
    g.setLineDash([3, 3]); g.strokeStyle = "rgba(146,153,163,.7)"; g.lineWidth = 1; line(a[0], a[1], b[0], b[1]); g.setLineDash([]); }
  else measure(c, g, o, a, b, W, H);
  if (o.id === D.sel || o === D.cur && o.k !== "measure") hands(o, p, W).forEach(function (q) { g.beginPath(); g.arc(q[0], q[1], 5, 0, 7); g.fillStyle = OI_TG.bg; g.fill(); g.strokeStyle = BLUE; g.lineWidth = 1.5; g.stroke(); });
  g.restore(); }
function span(s) { var d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.round(s % 3600 / 60); return d ? d + "d" + (h ? " " + h + "h" : "") : h ? h + "h" + (m ? " " + m + "m" : "") : m + "m"; }
function measure(c, g, o, a, b, W, H) { var dv = o.p[1].v - o.p[0].v, up = dv >= 0, col = up ? "#4F86F7" : "#F0616D", s = Math.abs(o.p[1].t - o.p[0].t), n = Math.round(s / (c.oiTfS || 14400)), w, x, y,
    tx = (up ? "+" : "") + oiPrice(dv) + " (" + (up ? "+" : "−") + Math.abs(dv / o.p[0].v * 100).toFixed(2) + "%)", t2 = n + " bar" + (n === 1 ? "" : "s") + ", " + span(s);
  g.fillStyle = oiRgba(col, .18); g.fillRect(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1])); g.font = "500 12px Inter,system-ui,sans-serif";
  w = Math.max(g.measureText(tx).width, g.measureText(t2).width) + 20; x = Math.max(4, Math.min(W - w - 4, (a[0] + b[0]) / 2 - w / 2)); y = up ? b[1] - 50 : b[1] + 8; y = Math.max(4, Math.min(H - 46, y));
  g.fillStyle = col; oiRound(g, x, y, w, 42, 6); g.fill(); g.fillStyle = "#FFFFFF"; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(tx, x + w / 2, y + 14); g.fillText(t2, x + w / 2, y + 29); }
//: ON THE CHART, OVER THE CANDLES; a horizontal line's price on the axis
function Prim(c) { this.c = c; }
Prim.prototype.attached = function (a) { this.a = a; };
Prim.prototype.detached = function () { this.a = null; };
Prim.prototype.updateAllViews = function () {};
Prim.prototype.paneViews = function () { var c = this.c; return [{zOrder: function () { return "top"; }, renderer: function () { return {draw: function (t) { t.useMediaCoordinateSpace(function (sc) {
  var W = sc.mediaSize.width, H = sc.mediaSize.height; shown().forEach(function (o) { paint(c, sc.context, o, W, H); }); if (D.m) paint(c, sc.context, D.m, W, H); if (D.cur) paint(c, sc.context, D.cur, W, H); place(c, W, H); }); }}; }}]; };
Prim.prototype.priceAxisViews = function () { var c = this.c; return shown().filter(function (o) { return o.k === "hline" || o.k === "hray"; }).map(function (o) { var h = o.c || BLUE; return {
  coordinate: function () { var y = c.oiSeries.priceToCoordinate(o.p[0].v); return y === null ? -1000 : y; }, text: function () { return oiPrice(o.p[0].v); }, textColor: function () { return oiInk(h); },
  backColor: function () { return h; }, visible: function () { return true; }, tickVisible: function () { return false; }}; }); };
function shown() { return oiStoreGet("dhd", 0) ? [] : D.d; }
function attach(c) { if (!c || !c.oiSeries || c.oiDrP) return; if (D.key !== oiDrKey(c)) load(); c.oiDrP = new Prim(c); c.oiSeries.attachPrimitive(c.oiDrP); }

//: ---- WHAT IS UNDER THE POINTER: a handle of the selected one first, then the last drawn
function seg(x, y, a, b) { var u = b[0] - a[0], v = b[1] - a[1], l = u * u + v * v, t = l ? Math.max(0, Math.min(1, ((x - a[0]) * u + (y - a[1]) * v) / l)) : 0; return Math.hypot(x - a[0] - t * u, y - a[1] - t * v); }
function over(c, o, x, y, z, W, H) { var p = ends(c, o), a, b; if (!p) return false; a = p[0]; b = p[1];
  if (o.k === "trend") return seg(x, y, a, b) <= z; if (o.k === "ray") return seg(x, y, a, far(a, b)) <= z;
  if (o.k === "hline") return Math.abs(y - a[1]) <= z; if (o.k === "hray") return Math.abs(y - a[1]) <= z && x >= a[0] - z; if (o.k === "vline") return Math.abs(x - a[0]) <= z;
  if (o.k === "text") return x >= a[0] - z && x <= a[0] + (o.tw || 40) + z && Math.abs(y - a[1]) <= 10 + z;
  if (o.k === "rect") return x >= Math.min(a[0], b[0]) - z && x <= Math.max(a[0], b[0]) + z && y >= Math.min(a[1], b[1]) - z && y <= Math.max(a[1], b[1]) + z;
  return seg(x, y, a, b) <= z || x >= Math.min(a[0], b[0]) - z && x <= Math.max(a[0], b[0]) + z && fibs(o).some(function (l) { return Math.abs(c.oiSeries.priceToCoordinate(l[2]) - y) <= z; }); }
function hit(c, x, y, z) { var W = c.paneSize().width, H = c.paneSize().height, s = sel(), h = -1, i, xs = shown(), p = s && xs.length ? ends(c, s) : null;
  if (p) { hands(s, p, W).forEach(function (q, j) { if (h < 0 && Math.hypot(q[0] - x, q[1] - y) <= z + 4) h = j; }); if (h >= 0) return {o: s, h: s.k === "hline" || s.k === "vline" || s.k === "hray" ? -1 : h}; if (over(c, s, x, y, z)) return {o: s, h: -1}; }
  for (i = xs.length - 1; i >= 0; i--) if (over(c, xs[i], x, y, z, W, H)) return {o: xs[i], h: -1};
  return null; }
//: THE POINTER IN THE PRICE'S PANE, or null (its axis, another pane, a pane enlarged, a legend or a button over it)
function spot(c, e) { if (!c || c.oiMax && c.oiMax.at || !e.target.closest || !e.target.closest(".tv-lightweight-charts") || e.target.closest("a")) return null;
  var r = c.chartElement().getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top, q = c.paneSize(); return x >= 0 && y >= 0 && x <= q.width && y <= q.height ? {x: x, y: y} : null; }
function tol(e) { return e.pointerType === "touch" ? 14 : 6; }

//: ---- A TOOL TAKEN IN HAND; drawn, back to the crosshair, the drawing selected (TradingView's)
function arm(k) { var c = $c(); if (!c) return; D.cur = null; D.m = null; flOff();
  if (k === "long" || k === "short") { last("pos", k); D.tool = "cross"; select(null); oiToolStart(k); return; }
  if (LN.indexOf(k) >= 0) last("lines", k);
  D.tool = k; if (k !== "cross") { oiTSel(false); D.sel = null; if (oiStoreGet("dhd", 0)) oiStoreSet("dhd", undefined); }
  draw(); }
function last(g, k) { var o = Object.assign({}, oiStoreGet("dl", null)); if (k) { o[g] = k; oiStoreSet("dl", o); } return NM[o[g]] ? o[g] : g === "lines" ? "trend" : "long"; }
function bar() { var el = document.getElementById("oichart"), g = LN.indexOf(D.tool) >= 0 ? "lines" : D.tool; if (el) el.classList.toggle("oidw", D.tool !== "cross"); oiDbMarks(g);
  ["lines", "pos"].forEach(function (x) { var b = document.querySelector('#oidb [data-dt="' + x + '"] svg'); if (b) b.innerHTML = IC[last(x)]; });
  var p = document.querySelector('#oidb [data-dt="pos"]'), l = document.querySelector('#oidb [data-dt="dlk"] svg'); if (p) p.setAttribute("aria-pressed", OI_T ? "true" : "false"); if (l) l.innerHTML = IC[oiStoreGet("dlk", 0) ? "dlk1" : "dlk"]; }
function style(k) { var o = Object.assign({}, oiStoreGet("dst", null))[k] || {}; return {c: o.c || (k === "text" ? "#ECEDEF" : BLUE), w: o.w || (k === "fib" ? 1 : 2)}; }
function done() { var o = D.cur; D.cur = null; D.tool = "cross"; if (!o) return draw(); if (o.k === "measure") { D.m = o; return draw(); }
  keep(); D.d.push(o); D.sel = o.id; if (o.k === "text") { draw(); return write(o, true); } save(); draw(); }
//: A TEXT IS TYPED WHERE IT STANDS: Enter or a press elsewhere keeps it, Escape gives back what it was, an empty one goes
function write(o, fresh) { var c = $c(), p = c && ends(c, o), i, was = o.s, over = false; if (!p) return; i = document.createElement("input"); i.className = "dtx"; i.value = o.s || ""; i.setAttribute("aria-label", "Text"); i.setAttribute("data-noshot", "");
  i.maxLength = 200; i.style.left = Math.max(0, Math.min(p[0][0] - 5, c.paneSize().width - 204)) + "px"; i.style.top = (p[0][1] - 12) + "px"; D.ed = o.id; c.oiEl.appendChild(i); i.focus(); draw();
  function end(ok) { if (over) return; over = true; D.ed = null; var v = ok ? i.value.trim() : was || ""; i.remove();
    if (!v) { if (!fresh) keep(); D.d = D.d.filter(function (x) { return x !== o; }); D.sel = null; if (fresh) D.u.pop(); } else if (v !== was) { if (!fresh) keep(); o.s = v; }
    save(); draw(); }
  i.addEventListener("keydown", function (e) { e.stopPropagation(); if (e.key === "Enter") end(true); else if (e.key === "Escape") { e.preventDefault(); end(false); } }); i.addEventListener("blur", function () { end(true); }); }
function gone(o) { keep(); D.d = D.d.filter(function (x) { return x !== o; }); D.sel = null; save(); draw(); }

//: ---- THE POINTER, BEFORE THE CHART'S OWN PAN
function stop(e) { e.preventDefault(); e.stopPropagation(); }
function wire(el) { var press = null;
  el.addEventListener("pointerdown", function (e) { var c = el.oiChart, q = spot(c, e), h, p; press = null; if (e.button || !q) return;
    if (D.tool !== "cross") { stop(e); p = at(c, q.x, q.y); if (!p) return; D.down = {x: e.clientX, y: e.clientY, id: e.pointerId, second: !!D.cur};
      if (D.cur) D.cur.p[1] = p; else D.cur = Object.assign({id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6), k: D.tool, p: two(D.tool) ? [p, Object.assign({}, p)] : [p]}, style(D.tool));
      return draw(); }
    if (D.m) { D.m = null; draw(); }
    if (!window.oiDrOwns(e) && (e.defaultPrevented || oiTNear(c, e, 5))) return select(null);
    h = hit(c, q.x, q.y, tol(e)); press = {x: e.clientX, y: e.clientY}; if (!h) return;
    if (h.o.id !== D.sel) select(h.o); if (h.o.l || oiStoreGet("dlk", 0)) return;
    stop(e); press = null; D.drag = {id: e.pointerId, o: h.o, h: h.h, x: q.x, y: q.y, was: JSON.stringify(D.d), p: h.o.p.map(function (z) { return {t: z.t, v: z.v, y: c.oiSeries.priceToCoordinate(z.v), L: oiTL(c, z.t)}; })};
    try { el.setPointerCapture(e.pointerId); } catch (x) {} }, true);
  el.addEventListener("pointermove", function (e) { var c = el.oiChart, G = D.drag, r, x, y, p, q, dl, n; if (!c) return;
    if (G) { if (G.id !== e.pointerId) return; stop(e); r = c.chartElement().getBoundingClientRect(); x = e.clientX - r.left; y = e.clientY - r.top; G.moved = G.moved || Math.abs(x - G.x) + Math.abs(y - G.y) > 3; if (!G.moved) return;
      if (G.h >= 0) { p = at(c, x, y); if (!p) return; q = G.o.p; if (G.h < 2) q[G.h] = p; else if (G.h === 2) { q[0] = {t: p.t, v: q[0].v}; q[1] = {t: q[1].t, v: p.v}; } else { q[1] = {t: p.t, v: q[1].v}; q[0] = {t: q[0].t, v: p.v}; } }
      else { dl = Math.round((x - G.x) / c.timeScale().options().barSpacing); n = G.p.map(function (z) { return {t: dl ? lt(c, z.L + dl) : z.t, v: oiTR(c.oiSeries.coordinateToPrice(z.y + y - G.y))}; });
        if (n.every(function (z) { return z.v > 0; })) G.o.p = n; }
      return draw(); }
    if (D.cur) { q = spot(c, e); p = q && at(c, q.x, q.y); if (p && two(D.cur.k)) { D.cur.p[1] = p; draw(); } if (D.down && e.cancelable) stop(e); return; }
    if (e.pointerType === "mouse" && !e.buttons) { q = spot(c, e); el.classList.toggle("oidh", D.tool === "cross" && !!q && D.d.length > 0 && !!hit(c, q.x, q.y, 6)); } }, true);
  function up(e) { var G = D.drag, w = D.down, no = e.type === "pointercancel";
    if (G && G.id === e.pointerId) { D.drag = null; stop(e); if (no) D.d = JSON.parse(G.was); else if (G.moved) { D.u.push({d: G.was, i: null}); D.r = []; save(); } return draw(); }
    if (w && w.id === e.pointerId) { D.down = null; stop(e); if (no) { D.cur = null; return draw(); } if (D.cur && (!two(D.cur.k) || w.second || Math.abs(e.clientX - w.x) + Math.abs(e.clientY - w.y) > 6)) done(); return; }
    if (press && D.sel && !no && Math.abs(e.clientX - press.x) + Math.abs(e.clientY - press.y) < 6) { var c = el.oiChart, q = spot(c, e); if (q && !hit(c, q.x, q.y, tol(e))) select(null); } press = null; }
  el.addEventListener("pointerup", up, true); el.addEventListener("pointercancel", up, true);
  ["mousedown", "touchstart", "touchmove"].forEach(function (t) { el.addEventListener(t, function (e) { if (!D.drag && !D.down) return; e.stopPropagation(); if (t === "touchmove" && e.cancelable) e.preventDefault(); }, {capture: true, passive: false}); });
  el.addEventListener("dblclick", function (e) { var c = el.oiChart, q = spot(c, e), h = q && hit(c, q.x, q.y, 6); if (h && h.o.k === "text" && !h.o.l && !oiStoreGet("dlk", 0)) { e.stopPropagation(); write(h.o); } }, true);
  el.addEventListener("oi-drawn", function () { attach(el.oiChart); bar(); });
  attach(el.oiChart); }
//: AN ORDER'S LINE GIVES WAY TO A TOOL IN HAND AND TO THE SELECTED DRAWING, never to another one
var owns = window.oiToolOwns;
window.oiToolOwns = function (e) { return owns(e) || window.oiDrOwns(e); };
//: AND THE POSITION TOOL TOO (`oiTEvents`): a press meant for a drawing, its bar or its text moves nothing behind it
window.oiDrOwns = function (e) { var c = $c(), s = sel(), q; if (D.tool !== "cross" || D.drag || e.target.closest && e.target.closest(".dfl,.dtx")) return true; if (!s || !c || oiStoreGet("dhd", 0)) return false;
  q = spot(c, e); q = q && hit(c, q.x, q.y, tol(e)); return !!q && q.o === s; };
//: ESCAPE HAS SOMETHING OF THE CHART'S TO CLOSE FIRST (the stop proposed asks it, `asset_page`)
window.oiChartEsc = function () { return !!(D.drag || FL || CS || PP || D.cur || D.tool !== "cross" || D.m || D.sel); };

//: ---- THE SELECTED DRAWING'S BAR, 52 px above it: colour, width, lock, remove
var PP = null;
function ppOff() { if (PP) { PP.remove(); PP = null; return true; } return false; }
function place(c, W, H) { var el = c.oiEl, b = el.querySelector(".dfl"), o = sel(), p = o && shown().length && !D.ed ? ends(c, o) : null, x, y, z, k, w;
  if (!p) { if (b) { ppOff(); b.remove(); } return; }
  if (!b) { b = document.createElement("div"); b.className = "i3d dfl"; b.setAttribute("role", "toolbar"); b.setAttribute("aria-label", "Drawing"); b.setAttribute("data-noshot", ""); b.addEventListener("click", press); el.appendChild(b); }
  k = [o.id, o.c, o.l].join(); if (b.oiK !== k) { b.oiK = k; b.innerHTML = (o.k === "fib" ? "" : '<button type="button" data-df="c" aria-label="Colour" title="Colour"><i style="background:' + (o.c || BLUE) + '"></i></button>') + (o.k === "text" ? "" : '<button type="button" data-df="w" aria-label="Width" title="Width">' + ic("width") + "</button>")
    + '<s></s><button type="button" data-df="l" aria-pressed="' + !!o.l + '" aria-label="' + (o.l ? "Unlock" : "Lock") + '" title="' + (o.l ? "Unlock" : "Lock") + '">' + ic(o.l ? "dlk1" : "dlk") + '</button><button type="button" data-df="x" aria-label="Remove" title="Remove">' + ic("bin") + "</button>"; }
  w = b.offsetWidth; z = p.map(function (q) { return q[1]; }); x = o.k === "hline" ? W / 2 : p.length > 1 ? (p[0][0] + p[1][0]) / 2 : p[0][0]; y = o.k === "vline" ? H * .4 : Math.min.apply(null, z) - 52;
  if (y < 4) y = Math.max.apply(null, z) + 14; b.style.left = Math.max(4, Math.min(W - w - 4, x - w / 2)).toFixed(0) + "px"; b.style.top = Math.max(4, Math.min(H - 42, y)).toFixed(0) + "px"; }
function press(e) { var b = e.target.closest("[data-df]"), v = e.target.closest("[data-v]"), o = sel(), a, d, was; if (!o) return;
  if (v) { keep(); a = v.dataset.k; o[a] = a === "w" ? +v.dataset.v : v.dataset.v; d = Object.assign({}, oiStoreGet("dst", null)); d[o.k] = {c: o.c, w: o.w}; oiStoreSet("dst", d); ppOff(); save(); return draw(); }
  if (!b) return; a = b.dataset.df; if (a === "x") return gone(o); if (a === "l") { keep(); if (o.l) delete o.l; else o.l = 1; ppOff(); save(); return draw(); }
  was = PP && PP.oiA; ppOff(); if (was === a) return; PP = document.createElement("div"); PP.oiA = a; PP.className = "pp " + (a === "c" ? "pc" : "pw");
  PP.innerHTML = a === "c" ? pal(o.c || BLUE) : [1, 2, 3, 4].map(function (n) { return '<button type="button" data-k="w" data-v="' + n + '" aria-label="' + n + ' px"' + (n === o.w ? ' class="on"' : "") + '><i style="display:block;height:' + n + 'px"></i></button>'; }).join("");
  b.parentNode.appendChild(PP); PP.style.left = b.offsetLeft + "px"; PP.style.top = "38px"; }
function pal(on) { return '<div class="pg">' + OI_PAL.map(function (h) { return '<button type="button" data-k="c" data-v="' + h + '" aria-label="' + h + '"' + (h === String(on).toUpperCase() ? ' class="on"' : "") + ' style="background:' + h + '"></button>'; }).join("") + "</div>"; }

//: ---- THE BAR'S BUTTONS (`mark`: the corner's, or a long press), the pencil's sheet on a phone
function tools(ks) { return ks.map(function (k) { return [k, k, NM[k], KB[k]]; }); }
function bins() { var d = D.d.length, n = oiLgCount(); return [["d", "", "Remove drawings", "", !d], ["i", "", "Remove indicators", "", !n], ["b", "", "Remove drawings and indicators", "", !d || !n]]; }
function bin(a) { var i = a !== "d"; keep(i); if (a !== "i") { D.d = []; D.sel = null; save(); }
  if (i) { if (OI_SD) oiSdCancel(); oiStoreSet("inds", []); oiStoreSet("novol", 1); oiI3Put("oi.ind3", {}); indAll(); } draw(); }
function flip(k) { oiStoreSet(k, oiStoreGet(k, 0) ? undefined : 1); if (k === "dhd") D.sel = null; draw(); }
function go(k) { if (k === "mag" || k === "dlk" || k === "dhd") flip(k); else if (k === "bd") bin("d"); else arm(k); }
window.oiDt = function (b, mark) { var k = b.dataset.dt;
  if (k === "pen") return fly(b, tools(LN).concat(0, tools(["fib", "rect", "long", "short", "text", "measure"]), 0, [["mag", "mag", "Magnet", "", 0, oiStoreGet("mag", 0)], ["dlk", "dlk", "Lock all drawings", "", 0, oiStoreGet("dlk", 0)],
    ["dhd", "dhd", "Hide all drawings", "", 0, oiStoreGet("dhd", 0)], ["bd", "bin", "Remove drawings", "", !D.d.length]]), go);
  if (k === "bin") return fly(b, bins(), bin);
  if (mark && (k === "lines" || k === "pos")) return fly(b, tools(k === "lines" ? LN : ["long", "short"]), arm);
  if (k === "lines" || k === "pos") k = last(k); if (NM[k]) return arm(D.tool === k ? "cross" : k); go(k); };
window.oiDrArm = arm;
//: THE RIGHT CLICK (Hyperliquid's own, shorter): the price under it, the two removals, the settings
window.oiCtx = function (x, y) { var c = $c(), r, p, d = D.d.length, n = oiLgCount(), v = null; if (!c || D.tool !== "cross") return arm("cross"); r = c.chartElement().getBoundingClientRect();
  if (y - r.top <= c.paneSize().height && !(c.oiMax && c.oiMax.at)) p = c.oiSeries.coordinateToPrice(y - r.top); if (p > 0) v = oiPrice(p);
  fly(null, (v ? [["p", "", "Copy price " + v], 0] : []).concat([["d", "", "Remove drawings", "", !d], ["i", "", "Remove indicators", "", !n], 0, ["s", "gear", "Settings"]]), function (a) {
    if (a === "s") return window.oiCsOpen(null); if (a !== "p") return bin(a);
    try { navigator.clipboard.writeText(v.replace(/[$,]/g, "")).then(function () { if (window.oiUI) window.oiUI.toast(true, "Copied", ""); }, function () {}); } catch (e) {} }, x, y); };

//: ---- THE CHART'S SETTINGS (`chart-settings-1280`): four sections, each change drawn at once; Cancel and Escape give
//: back what was there, Ok keeps it; a press outside never closes it (build rule 3)
var CS = null, SEC = {
  Candles: ["candles", [["k", "pc", "Colour bars on previous close"], ["c", "b", "Body"], ["c", "e", "Borders"], ["c", "w", "Wick"]]],
  Legend: ["text", [["k", "ls", "Symbol"], ["k", "lo", "OHLC"], ["k", "lc", "Change"], ["k", "lv", "Volume"], ["k", "li", "Indicator inputs"], ["k", "ln", "Indicator values"]]],
  Scales: ["measure", [["k", "cd", "Countdown to bar close"], ["k", "pl", "Last price line"], ["k", "rp", "Real price on the scale"], ["k", "hl", "High and low of the view"], ["k", "iv", "Indicator values on the scale"], ["s", "tz", "Time zone", [["utc", "UTC"], ["local", "Local"]]]]],
  Canvas: ["rect", [["s", "gr", "Grid lines", [["n", "None"], ["h", "Horizontal"], ["b", "Both"]]], ["s", "cr", "Crosshair", [[2, "Dashed"], [1, "Dotted"], [0, "Solid"]]], ["g", "bg", "Background"]]]};
function csNow() { return Object.assign({}, oiStoreGet("cs", null)); }
function csPut(o) { var tz = oiCs("tz"), iv = oiCs("iv"); oiStoreSet("cs", Object.keys(o).length ? o : undefined);
  if (oiCs("tz") !== tz) oiTzSet();
  (window.oiCharts || []).forEach(function (c) { if (!c.oiP || !c.oiP.indicators) return; oiCsOn(c); oiCt(c); }); if (oiCs("iv") !== iv) { oiIndAll(); oiI3All(); (window.oiCharts || []).forEach(function (c) { (c.oiPK || []).forEach(function (k) { oiP5Sty(c, k); }); }); } }
function csSet(k, v) { var o = csNow(); if (v === OI_CS0[k]) delete o[k]; else o[k] = v; csPut(o); }
function sw(k, l) { return '<button type="button" class="sw" data-csw="' + k + '" aria-label="' + l + '"><i style="background:' + (oiCs(k) || $c().oiBg || OI_TG.bg) + '"></i></button>'; }
function csBody() { var el = CS.el; el.querySelector(".sb").innerHTML = SEC[CS.tab][1].map(function (x) { var k = x[1];
    if (x[0] === "s") return '<div class="sr"><span class="sl">' + x[2] + '</span><select class="sf" data-cs="' + k + '" aria-label="' + x[2] + '">' + x[3].map(function (q) { return '<option value="' + q[0] + '"' + (q[0] === oiCs(k) ? " selected" : "") + ">" + q[1] + "</option>"; }).join("") + "</select></div>";
    if (x[0] === "g") return '<div class="sr"><span class="sl">' + x[2] + "</span>" + sw(k, x[2] + " colour") + "</div>";
    return '<div class="sr"><label class="sc"><input type="checkbox" data-cs="' + k + '"' + (oiCs(k) ? " checked" : "") + "><span>" + x[2] + "</span></label>" + (x[0] === "c" ? sw(k + "u", x[2] + " up colour") + sw(k + "d", x[2] + " down colour") : "") + "</div>"; }).join("");
  [].forEach.call(el.querySelectorAll("[data-tab]"), function (b) { var on = b.dataset.tab === CS.tab; b.classList.toggle("on", on); b.setAttribute("aria-selected", on); }); }
function csPop(b, html, cls) { var p = CS.el.querySelector(".pp"), f = CS.el.getBoundingClientRect(), r = b.getBoundingClientRect(), same = p && p.oiB === b; if (p) p.remove(); if (same) return;
  p = document.createElement("div"); p.oiB = b; p.className = "pp " + cls; p.innerHTML = html; CS.el.appendChild(p); p.style.left = Math.max(8, Math.min(CS.el.clientWidth - p.offsetWidth - 8, r.right - f.left - p.offsetWidth)) + "px";
  p.style.top = Math.max(8, r.bottom - f.top + 4 + p.offsetHeight > CS.el.clientHeight - 8 ? r.top - f.top - 4 - p.offsetHeight : r.bottom - f.top + 4) + "px"; }
function csOff() { if (!CS) return; var by = CS.by; if (by && by.hasAttribute("data-cset")) by.removeAttribute("aria-pressed"); CS.el.remove(); CS = null; window.oiCsUp = false; oiBack(); if (by && by.isConnected) by.focus({preventScroll: true}); }
function csCancel() { if (!CS) return; oiStoreSet("csd", JSON.parse(CS.d) || undefined); csPut(JSON.parse(CS.was)); csOff(); }
window.oiCsCancel = csCancel;
window.oiCsOpen = function (by) { if (CS) return csCancel(); if (OI_SD) oiSdCancel(); oiIlClose(); flOff(); if (window.oiUI) window.oiUI.close(); var w = document.createElement("div"); w.className = "i3d sd cset"; w.setAttribute("role", "dialog"); w.setAttribute("aria-label", "Settings");
  w.innerHTML = '<i class="hd"></i><div class="dh"><h2>Settings</h2><button type="button" class="dx" data-sx="cancel" aria-label="Close">' + OI_X + '</button></div><div class="cm"><div class="cl" role="tablist">' + Object.keys(SEC).map(function (t) { return '<button type="button" role="tab" data-tab="' + t + '">' + ic(SEC[t][0]) + t + "</button>"; }).join("")
    + '</div><div class="sb"></div></div><div class="sf0"><button type="button" class="df" data-csd>Defaults<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10l5 5 5-5"></path></svg></button><i></i><button type="button" data-sx="cancel">Cancel</button><button type="button" class="ok" data-sx="ok">Ok</button></div>';
  oiHost().appendChild(w); window.oiCsUp = true; if (by && by.hasAttribute("data-cset")) by.setAttribute("aria-pressed", "true"); oiBackOn(); CS = {el: w, by: by, tab: "Candles", was: JSON.stringify(csNow()), d: JSON.stringify(oiStoreGet("csd", null))}; oiKeep(w); csBody(); w.querySelector("[data-tab]").focus({preventScroll: true});
  w.addEventListener("change", function (e) { var t = e.target, k = t.dataset.cs; if (!k) return; csSet(k, t.type === "checkbox" ? t.checked ? 1 : 0 : k === "cr" ? +t.value : t.value); });
  w.addEventListener("click", function (e) { var t = e.target, x = t.closest("[data-sx]"), b = t.closest("[data-tab]"), s = t.closest("[data-csw]"), v = t.closest("[data-v]"), d = t.closest("[data-csd]"), a = t.closest("[data-d]"), p = w.querySelector(".pp"), o;
    if (x) return x.dataset.sx === "ok" ? csOff() : csCancel(); if (b) { if (p) p.remove(); CS.tab = b.dataset.tab; return csBody(); }
    if (s) { CS.k = s.dataset.csw; return csPop(s, pal(oiCs(CS.k)), "pc"); } if (v) { csSet(CS.k, v.dataset.v); p.remove(); return csBody(); }
    if (d) return csPop(d, '<button type="button" data-d="reset">Reset</button><button type="button" data-d="save">Save as default</button>', "pd");
    //: RESET: his own default when he saved one and is not on it, else the product's
    if (a) { p.remove(); if (a.dataset.d === "save") return oiStoreSet("csd", csNow()); o = oiStoreGet("csd", null); if (o && JSON.stringify(o) !== JSON.stringify(csNow())) csPut(Object.assign({}, o)); else { oiStoreSet("csd", undefined); csPut({}); } return csBody(); }
    if (p && !t.closest(".pp")) p.remove(); }); };

//: ---- THE KEYS (build rules 1 and 2): Escape closes the top one alone; Delete, undo and redo are the drawings'
window.addEventListener("keydown", function (e) { var k = e.key, used = true, p;
  if (k === "Escape") { if (D.drag) { D.d = JSON.parse(D.drag.was); D.drag = null; draw(); } else if (FL) flOff(true); else if (CS) { p = CS.el.querySelector(".pp"); if (p) p.remove(); else csCancel(); }
    else if (oiField(e.target) || document.querySelector(".ilw,.pm,.wz,.cpop,.sheet[open],.lgm[open]")) return; else if (ppOff()) used = true; else if (D.cur || D.tool !== "cross") arm("cross"); else if (D.m) { D.m = null; draw(); } else if (D.sel) select(null); else used = false; }
  else { if (oiField(e.target) || CS || document.querySelector(".ilw,.pm,.wz,.cpop,.sheet[open],.i3d.sd,.lgm[open]")) return;
    if ((k === "Delete" || k === "Backspace") && sel()) gone(sel()); else if ((e.metaKey || e.ctrlKey) && !e.altKey && k.toLowerCase() === "z" && (e.shiftKey ? D.r : D.u).length) { if (e.shiftKey) back(D.r, D.u); else back(D.u, D.r); } else used = false; }
  if (used) { e.preventDefault(); e.stopImmediatePropagation(); } }, true);
//: ANOTHER TAB'S DRAWINGS OF THIS ASSET
window.addEventListener("storage", function (e) { if (e.key === D.key && !D.drag && !D.cur && !D.ed) { load(); if (!sel()) D.sel = null; draw(); } });
window.oiDrState = function () { return {d: D.d, sel: D.sel, tool: D.tool, cur: D.cur, m: D.m}; };
wire(document.getElementById("oichart")); draw();
}
"""


def tools() -> str:
    """`oiToolsRun`: the settings dialog, the right click's menu and the drawing tools, our comments left out."""
    js = LAZY_JS.replace("%(icons)s", json.dumps(ICONS)).replace("%(css)s", json.dumps(LAZY_CSS))
    return "\n".join(x for x in js.split("\n") if x.strip() and not x.lstrip().startswith("//")) + "\n"
