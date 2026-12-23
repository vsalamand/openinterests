"""THE ASSET PAGE'S ORDER TAGS, FRAMING 106, LOT 6b (Vincent, 2026-12-21, on the mock-ups of openinterests-reviews
`106-asset-page`: « j'adore, bravo. Je valide ! »; shots `ticket-review-1280`, `limit-1280`, `order-resting-1280`,
`position-open-1280`, `position-stop-1280`; BUILD-NOTES « The rules of the axis »).

On the asset page alone (its payload's `tags`), the chart's own lines — the order's entry, stop and Target, the position's
entry, its Liq. price, the stop proposed by a drag — are said as TradingView's order lines:

- each price filled on the axis in its line's colour (rule 1, the first tier), the stop and Liq. price red, the Target
  green, the entry white; the stop proposed and pending outlined, as a fact not yet his;
- its word beside it, at the same height (rule 4): « Target +$94.65 », « Stop −$25.35 », « Liq. price » — the P&L the
  ticket and the position's block say, size × distance from the entry, no fee;
- in price order, pushed apart as one cluster around their lines, the last price and its countdown never moved (rules 2
  and 3); none hidden while its line is in the frame — out of it, its name at the frame's edge as served;
- the box from the last bar (or 140 px from the edge, the further right) to the plot's edge, its one label in its target
  zone (« RR 2.2 » while preparing, « Long 0.050 » once held), a line's handle at its left edge.

Indicator values stay off the axis (rule 1's third tier: every indicator series is drawn `lastValueVisible: false`).
Its code rides in the chart's library (`chart.library`), after the bar; nothing here runs on a chart without `tags`."""
from __future__ import annotations

#: A TAG'S HEIGHT ON THE AXIS, IN PX: the library's own label at the axis' 11 px font is 19 px high; one more keeps the
#: library from moving the tags laid here (its `alignLabels` pushes apart only labels that overlap)
TAG_H = 20

TAGS_JS = r"""
//: FRAMING 106, LOT 6b: THE PAGE'S PALETTE (`ui.py`'s `--oi-up`, `--oi-down`, `--oi-text`, `--oi-bg`), a tag's height,
//: the box's width from the edge
var OI_TG = {up: "#3DD68C", down: "#F0616D", text: "#ECEDEF", bg: "#0B0C0E"}, OI_TG_H = %(tag_h)d, OI_TG_BOX = 140;
function oiTagColour(key) { return key === "Target" ? OI_TG.up : key === "Stop" || key === "Liquidation" ? OI_TG.down : OI_TG.text; }
//: THE P&L AT A PRICE, AS THE TICKET AND THE BLOCK SAY IT (`asset_page.level_pnl`): size × distance from the entry, to
//: the cent; a ticket's stop a loss and its Target a gain (`abs`), a position's signed. "" without a size
//: — ITS CENTS THE SERVER'S (review of #1837: `quantize`, half to even; 0.15 × 10.3 = 1.545 is −$1.54 in the block, never
//: −$1.55 on the tag): each figure read as its decimal text, as Python's `Decimal(str(x))`, counted exactly
function oiTagDec(x) {
  var s = String(x), T = BigInt(10);
  if (/e/i.test(s)) s = Number(x).toFixed(20);
  var neg = s.charAt(0) === "-", i, w, f;
  if (neg) s = s.slice(1);
  i = s.indexOf(".");
  w = i < 0 ? s : s.slice(0, i);
  f = i < 0 ? "" : s.slice(i + 1).replace(/0+$/, "");
  var m = BigInt(w + f || "0");
  return {m: neg ? -m : m, k: f.length, T: T};
}
function oiTagCents(qty, at, price, short) {
  var q = oiTagDec(qty), a = oiTagDec(at), p = oiTagDec(price), T = q.T, k = Math.max(a.k, p.k);
  var d = p.m * T ** BigInt(k - p.k) - a.m * T ** BigInt(k - a.k), n = (short ? -d : d) * q.m, K = k + q.k;
  if (K <= 2) return n * T ** BigInt(2 - K);
  var dv = T ** BigInt(K - 2), A = n < 0 ? -n : n, Q = A / dv, R2 = (A % dv) * BigInt(2);
  if (R2 > dv || (R2 === dv && Q % BigInt(2) === BigInt(1))) Q += BigInt(1);
  return n < 0 ? -Q : Q;
}
function oiTagPnl(q, key, price) {
  if (!q || !(q.qty > 0) || !(q.at > 0) || !(price > 0)) return "";
  var c = oiTagCents(q.qty, q.at, price, q.short), v = c < 0 ? -c : c, f = String(v % BigInt(100));
  var neg = q.abs ? key === "Stop" : c < 0;
  return (c === BigInt(0) ? "" : neg ? "\u2212" : "+") + "$" + Number(v / BigInt(100)).toLocaleString("en-US") + "." + (f.length < 2 ? "0" + f : f);
}
//: A LINE'S WORD: the server's at the price it drew (its exact figure), else counted again at the price it is moved to
//: — A LIMIT BEING PREPARED (`follow`): counted from its entry line where it is, while its entry is dragged
function oiTagWord(c, key, price, l) {
  var q = (c.oiP || {}).pnl, e = c.oiHeld && c.oiHeld.Entry, at = q && q.follow && e ? e.options().price : q ? q.at : null;
  if (l && typeof l.tag === "string" && Math.abs(l.price - price) < 1e-12 && (!q || Math.abs(at - q.at) < 1e-12)) return l.tag;
  if (key === "Liquidation") return "Liq. price";
  if (key !== "Stop" && key !== "Target") return "";
  var m = q ? oiTagPnl(Object.assign({}, q, {at: at, qty: (q.of || {})[key] || q.qty}), key, price) : "";
  return m ? key + " " + m : key;
}
//: THE BOX'S LEFT EDGE (the mock-up's `boxX`): 4 px past the last bar, or 140 px from the plot's edge, the further right
function oiTagBoxX(c) {
  var W = c.paneSize().width, d = c.oiSeries.data(), x = d.length ? c.timeScale().timeToCoordinate(d[d.length - 1].time) : null;
  return Math.max(x === null ? 0 : x + 4, W - OI_TG_BOX);
}
//: THE TAGS OF THE LINES DRAWN, their word and colour: the held lines whose payload names a tag (`tag`), the price
//: proposed by a drag; the stop under a proposal dotted and untagged until it is confirmed (`position-stop-1280`)
function oiTagItems(c) {
  var P = c.oiP || {}, q = window.oiProposal, base = {}, out = [];
  (P.held || []).forEach(function (l) { base[l.title] = l; });
  Object.keys(c.oiHeld || {}).forEach(function (k) { var l = base[k];
    if (!l || l.tag === undefined || l.axis === false) return;
    if (q && c.oiProp && q.key === k && !q.pending) return;
    var price = c.oiHeld[k].options().price;
    out.push({key: k, price: price, col: oiTagColour(k), word: oiTagWord(c, k, price, l), out: false}); });
  if (q && c.oiProp) { var pp = c.oiProp.options().price, w = oiTagWord(c, q.key, pp, null);
    out.push({key: "Proposed", price: pp, col: oiTagColour(q.key), word: w ? w + (q.pending ? " \u00b7 pending" : "") : "", out: !!q.pending}); }
  return out;
}
//: RULES 2 AND 3: in price order, a cluster of tags too close pushed apart around its lines' mean, within the pane; the
//: last price and its countdown a fixed member — the cluster laid around it
function oiTagLay(c, items) {
  var s = c.oiSeries, H = c.paneSize().height, d = s.data(), xs = [], half = OI_TG_H / 2;
  if (c.oiLast && d.length) { var ly = s.priceToCoordinate(d[d.length - 1].close);
    if (ly !== null) xs.push({y: ly, up: half, dn: half + (oiCountOn(c) ? 17 : 0), fixed: true}); }
  items.forEach(function (t) { var y = s.priceToCoordinate(t.price); t.at = null;
    if (y === null || y < 0 || y > H) return; t.y = y; t.up = t.dn = half; xs.push(t); });
  xs.sort(function (a, b) { return a.y - b.y; });
  function solve(k) { var o = 0, fx = null, sum = 0;
    k.ts.forEach(function (t, i) { if (i) o += k.ts[i - 1].dn + t.up; t.o = o; if (t.fixed) fx = t; sum += t.y - o; });
    var last = k.ts[k.ts.length - 1], lo = k.ts[0].up, hi = H - last.dn - last.o;
    k.c = fx ? fx.y - fx.o : Math.min(Math.max(sum / k.ts.length, lo), Math.max(lo, hi)); }
  var cl = [];
  xs.forEach(function (t) { var k = {ts: [t]}; solve(k); cl.push(k);
    while (cl.length > 1) { var a = cl[cl.length - 2], b = cl[cl.length - 1], al = a.ts[a.ts.length - 1], bf = b.ts[0];
      if (a.c + al.o + al.dn <= b.c + bf.o - bf.up) break;
      cl.pop(); a.ts = a.ts.concat(b.ts); solve(a); } });
  cl.forEach(function (k) { k.ts.forEach(function (t) { t.at = Math.round(k.c + t.o); }); });
}
//: ONE HTML NODE PER KIND AND PLACE, made once and reused
function oiTagNode(el, cls, i) {
  var all = el.querySelectorAll(":scope > ." + cls), n = all[i];
  if (!n) { n = document.createElement("span"); n.className = cls; n.setAttribute("aria-hidden", "false"); el.appendChild(n); }
  return n;
}
function oiTagSet(n, text, css) { if (n.textContent !== text) n.textContent = text; if (n.oiCss !== css) { n.oiCss = css; n.style.cssText = css; } }
//: EACH TIME THE LIBRARY DRAWS: the tags laid again from the lines' prices, their words and the box's label placed
function oiTagsRun(t) {
  var c = t.c, el = t.el; if (!c.oiTags || (window.oiCharts || []).indexOf(c) < 0) return;
  var items = oiTagItems(c), dec = (c.oiP || {}).dec;
  oiTagLay(c, items);
  t.items = items.filter(function (x) { return x.at !== null; });
  c.oiTagYs = t.items.map(function (x) { return x.at; });
  var aw = 0; try { aw = c.priceScale("right").width(); } catch (e) {}
  var k = 0;
  t.items.forEach(function (x) { x.text = oiPrice(x.price, dec);
    if (!x.word) return;
    var n = oiTagNode(el, "oitag", k++); n.hidden = false; n.dataset.k = x.key; x.node = n;
    oiTagSet(n, x.word, "position:absolute;z-index:3;pointer-events:none;font-size:11px;line-height:16px;height:18px;" +
      "padding:1px 6px;box-sizing:border-box;border-radius:3px;white-space:nowrap;top:" + (x.at - 9) + "px;right:" + (aw + 4) +
      "px;" + (x.out ? "background:" + OI_TG.bg + ";color:" + x.col + ";border:1px solid " + x.col + ";padding:0 5px"
                     : "background:" + x.col + ";color:" + OI_TG.bg)); });
  [].slice.call(el.querySelectorAll(":scope > .oitag")).slice(k).forEach(function (n) { n.hidden = true; });
  //: THE BOX'S ONE LABEL IN ITS TARGET ZONE (TradingView's place): « RR 2.2 » while preparing, the size held after
  var P = c.oiP || {}, b = oiTagNode(el, "oibox", 0), ent = c.oiHeld && c.oiHeld.Entry, tg = c.oiHeld && c.oiHeld.Target;
  var e0 = ent ? ent.options().price : window.oiPlanEntryAt != null ? window.oiPlanEntryAt : P.entry,
      t0 = tg ? tg.options().price : P.target, s = c.oiSeries, H = c.paneSize().height;
  var ye = e0 ? s.priceToCoordinate(e0) : null, yt = t0 ? s.priceToCoordinate(t0) : null, top = ye === null || yt === null ? null : Math.round((ye + yt) / 2 - 10);
  if (!P.boxlab || top === null || top < -4 || top > H - 8) { b.hidden = true; return; }
  b.hidden = false; b.dataset.k = "box";
  oiTagSet(b, P.boxlab, "position:absolute;z-index:3;pointer-events:none;font-size:11px;line-height:18px;height:20px;" +
    "padding:0 7px;box-sizing:border-box;border-radius:4px;white-space:nowrap;background:#15171B;border:1px solid #262A31;" +
    "color:" + OI_TG.text + ";top:" + top + "px;left:" + Math.round(oiTagBoxX(c) + 20) + "px");
}
//: THE TAGS' PRIMITIVE: laid at each draw (`updateAllViews`), their prices on the axis at the height their words sit
function OiTags(c, el) { this.c = c; this.el = el; this.items = []; }
OiTags.prototype.attached = function (a) { this.a = a; };
OiTags.prototype.detached = function () { this.a = null; };
OiTags.prototype.updateAllViews = function () { try { oiTagsRun(this); } catch (e) {} };
//: A WORD PUSHED OFF ITS LINE BY ITS NEIGHBOURS KEEPS A STROKE TO IT (the fixed frame, Vincent, 2026-12-22: four panes open,
//: the price's pane is short and its tags close up); its width read again only when its word changes
OiTags.prototype.paneViews = function () { var me = this; return [{zOrder: function () { return "top"; },
  renderer: function () { return {draw: function (t) { t.useMediaCoordinateSpace(function (sc) { var g = sc.context, W = sc.mediaSize.width;
    me.items.forEach(function (x) { var n = x.node; if (!n || n.hidden || x.y === undefined || Math.abs(x.at - x.y) <= 4) return;
      if (n.oiW !== x.word) { n.oiW = x.word; n.oiWd = n.offsetWidth; }
      var r = W - 4 - n.oiWd; g.strokeStyle = x.col; g.lineWidth = 1; g.beginPath(); g.moveTo(r, x.at); g.lineTo(r - 6, x.at); g.lineTo(r - 14, x.y); g.stroke(); }); }); }}; }}]; };
OiTags.prototype.priceAxisViews = function () { return this.items.map(function (x) { return {
  coordinate: function () { return x.at; }, text: function () { return x.text; },
  textColor: function () { return x.out ? x.col : OI_TG.bg; }, backColor: function () { return x.out ? OI_TG.bg : x.col; },
  visible: function () { return true; }, tickVisible: function () { return false; }}; }); };
function oiTagsOn(el, c, s) {
  if (c.oiTagPrim) return;
  c.oiTagPrim = new OiTags(c, el); s.attachPrimitive(c.oiTagPrim);
}
window.oiTagPnl = oiTagPnl;
""".replace("%(tag_h)d", str(TAG_H))
