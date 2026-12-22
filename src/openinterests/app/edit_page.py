"""THE DRAFT'S PAGE (mandate §1.3; mock-ups screens 3, 4 and 6): the strategy's one draft —
its criteria in the editor's words, a criterion's value set with what it measures, when
it is computed and when it cannot be judged, a criterion added from the closed catalogue,
the result and the risk — then « Save as v<n> » or « Discard draft ». A static page whose
script reads the draft from the editor's API and sends it small operations, every write
behind the press header; the words always come from the server.
"""
from __future__ import annotations

import json
from decimal import Decimal as D

from openinterests.app import market_page as market, ui

from openinterests.ideas.strategies import document as doc
from openinterests.ideas.strategies import limits, words
from openinterests.app import strategy_pages as pages

h = ui.h
#: How a comparison reads, and the unit a value is typed in (the document keeps fractions).
CMP = {"between": "between", "above": "over", "below": "under", "at_most": "at most", "at_least": "at least",
       "closes_above": "close above", "closes_below": "close below", "outperforms": "beats", "underperforms": "trails", "fast_above": "fast above slow",
       "fast_below": "fast below slow",
       "confirmed": "confirmed", "rising": "higher than before", "falling": "lower than before",
       "within_pct": "within x % of", "crossed_up": "crossed up", "crossed_down": "crossed down",
       "swept_above": "swept above", "swept_below": "swept below",
       "bearish": "bearish: higher high, lower indicator", "bullish": "bullish: lower low, higher indicator"}
PERCENT = ("daily.change_24h", "daily.change_7d", "4h.change_24h", "4h.change_7d", "daily.body",
           "daily.upper_wick", "ctx.funding")
CSS = ("<style>.erow{display:flex;gap:10px;align-items:baseline;padding:12px 16px;border-top:1px solid var(--oi-line);"
       "cursor:pointer}.erow b{font-weight:500;min-width:96px}.erow .where{color:var(--oi-dim);font-size:12.5px;min-width:44px}"
       ".erow .rule{margin-left:auto;text-align:right}.panel{margin:12px 16px;padding:14px;border:1px solid var(--oi-line2);"
       "border-radius:14px;background:var(--oi-panel)}.panel p{color:var(--oi-sub);font-size:13px;margin:6px 0}.panel label{display:block;"
       "margin:10px 0 4px;color:var(--oi-sub);font-size:12.5px}.panel input,.panel select{width:100%;padding:10px;border-radius:10px;"
       "border:1px solid var(--oi-line2);background:var(--oi-bg);color:var(--oi-text);font:inherit}.btns{display:flex;gap:10px;margin:16px}"
       ".btns button,.panel button{flex:1;padding:12px;border-radius:12px;border:1px solid var(--oi-line2);background:var(--oi-raise);"
       "color:var(--oi-text);font:inherit;cursor:pointer}.btns .primary{background:var(--oi-text);color:var(--oi-bg)}.say{margin:10px 16px;"
       "color:var(--oi-down)}.pick{padding:12px 0;border-top:1px solid var(--oi-line);cursor:pointer}.pick small{display:block;color:var(--oi-sub)}"
       "@media(hover:hover){.erow:hover,.pick:hover{background:var(--oi-raise)}.btns button:hover{border-color:var(--oi-check)}}"
       "button:focus-visible,.erow:focus-visible{outline:2px solid #58A6FF;outline-offset:2px}"
       ".oimx{border-collapse:collapse;font-size:13px;font-variant-numeric:tabular-nums}.oimx th{color:var(--oi-sub);font-weight:500;"
       "text-align:left;padding:6px 8px}.oimx td{padding:6px 8px;border-top:1px solid var(--oi-line);cursor:pointer}.oimx small{display:block;"
       "color:var(--oi-sub);font-size:11.5px}.oimx td.on{color:#58A6FF;background:var(--oi-raise)}@media(hover:hover){.oimx td:hover{background:var(--oi-raise)}}</style>")

def _bound(name: str, unit: str = "%") -> str:
    """What the trader executes today for this field (`limits.EXECUTION`): any value may be saved."""
    got = limits.EXECUTION.get(name.replace("exposure_", "exposure."))
    if got is None:
        return "any positive value"
    limit, how = got
    shown = f"{(D(str(limit)) * 100).normalize():f}%" if unit == "%" else f"{limit}{unit}"
    return f"executed today: {shown}, {how}; any positive value may be saved in a draft"


#: THE RISK RULES THE DRAFT SETS (mandate §6, mock-up screen 9): field (exposure ones
#: dotted), label, kind, where it applies, what it does with the code's bound, choices.
RISK = [
    ["capital_base", "Capital base", "choice", "the base",
     "Allocated capital: set in the Profile, dated, frozen on each plan. Hyperliquid account: the execution account's "
     "value on Testnet, read at most 60 s before the plan; never a key. The withdrawable is a capacity, never a base.",
     [["reference", "Allocated capital"], ["hyperliquid_account_value", "Hyperliquid account"]]],
    ["risk_per_plan", "Risk per plan", "pct", "per plan", f"Of the base, at the maximum buy price: {_bound('risk_per_plan')}."],
    ["stop_max", "Stop at most", "pct", "entry", f"Bounds the entry zone under the maximum buy price: {_bound('stop_max')}."],
    ["r_at_limit", "R at the limit", "number", "entry",
     f"R to the Target at the maximum buy price; lowers it, never rejects: {_bound('r_at_limit', '')}."],
    #: OPTIONAL (Vincent, 2026-10-16): empty, no control; under it at the order's limit, no order
    ["min_rr_at_entry", "Minimum RR at entry", "number", "entry", "RR to the Target at the order's limit; under it, no order."],
    ["validity_hours", "Valid for", "hours", "signal", f"How long a plan stays valid: {_bound('validity_hours', ' h')}."],
    ["exposure.per_instrument", "Cap per instrument", "pct", "exposure", "Residual risk of the open plans on one instrument."],
    ["exposure.book", "Cap for the book", "pct", "exposure", f"Residual risk of all open plans: {_bound('exposure_book')}."],
    ["exposure.mode", "When a cap is exceeded", "choice", "exposure",
     "Alert only, or block at approval, or block at issuance. Nothing is wired to orders before decision R2.",
     [["alert", "alert"], ["block_at_approval", "block at approval"], ["block_at_issuance", "block at issuance"]]],
]

SCRIPT = r"""
(function () {
  var K = JSON.parse(document.getElementById("oicat").textContent), S = {doc: null, words: null, open: null, draft: false};
  //: THE GENERIC PAGE (a strategy just created) takes its id from the address
  if (!K.id) { K.id = new URLSearchParams(location.search).get("id") || ""; }
  var api = "/api/strategies/" + K.id, el = function (id) { return document.getElementById(id); };
  var picked = null, coin = function () {      // the contract the levels are read on: the preview's first, else BTC
    if (picked) return picked;
    try { return (localStorage.getItem("oi-preview-coins") || "BTC").split(",")[0]; } catch (e) { return "BTC"; } };
  function esc(t) { return String(t == null ? "" : t).replace(/[&<>"]/g, function (c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]; }); }
  function shift(s, k) {                       // the decimal point moved k places, never a float
    var neg = s[0] === "-", t = neg ? s.slice(1) : s, p = t.split("."), i = p[0], f = p[1] || "";
    if (k > 0) { f = f + "0".repeat(k); i = i + f.slice(0, k); f = f.slice(k); }
    else { i = "0".repeat(-k) + i; f = i.slice(i.length + k) + f; i = i.slice(0, i.length + k); }
    i = i.replace(/^0+(?=\d)/, ""); f = f.replace(/0+$/, "");
    return (neg ? "-" : "") + (i || "0") + (f ? "." + f : "");
  }
  function shown(e, v) { return K.percent.indexOf(e) >= 0 ? shift(v, 2) : v; }
  function stored(e, v) { return K.percent.indexOf(e) >= 0 ? shift(v.trim(), -2) : v.trim(); }
  function say(t) { el("oisay").textContent = t || ""; }
  function post(verb, body) {
    return fetch(api + "/" + verb, {method: "POST", headers: {"Content-Type": "application/json", "X-OI-Decide": "1"},
      body: JSON.stringify(body || {})}).then(function (r) { return r.json().then(function (j) { return [r.status, j]; }); });
  }
  function apply(r) { if (r[0] !== 200) { say(r[1].say || "Nothing written."); return false; }
    say(""); S.doc = r[1].draft; S.words = r[1].words; S.draft = true; render(); return true; }
  function render() {
    var d = S.doc, w = S.words, rows = '<div class="erow"><b>' + esc(w.universe[0]) + '</b><span class="where">' + esc(w.universe[1]) +
      '</span><span class="rule">' + esc(w.universe[2]) + "</span></div>";
    d.selection.criteria.forEach(function (c, i) {
      var x = w.criteria[i];
      rows += '<div class="erow" tabindex="0" data-i="' + i + '"><b>' + esc(x[0]) + '</b><span class="where">' + esc(x[1]) +
        '</span><span class="rule">' + esc(x[2]) + " ›</span></div>";
      if (S.open === i) { rows += panel(c, i); }
    });
    el("oilist").innerHTML = rows;
    el("oiresult").innerHTML = '<div class="sgroup">Result · ' + esc(w.kind) + '</div><p class="prose">' + esc(w.result) +
      '</p><div class="sgroup">Risk · ' + (S.draft ? "draft" : "v" + d.version) + "</div>" + riskRows(d.risk) +
      '<div class="erow"><b>Minimum order</b><span class="where">Hyperliquid</span><span class="rule">$10 notional · read-only</span></div>';
    Array.prototype.forEach.call(document.querySelectorAll(".erow[data-r]"), function (r) {
      r.onclick = function () { S.ropen = S.ropen === r.dataset.r ? null : r.dataset.r; render(); };
    });
    if (el("oirdone")) { el("oirdone").onclick = setRisk; }
    //: WITHOUT A DRAFT the page shows the latest version: the first edit makes the draft
    el("oihead").textContent = !S.draft ? "v" + d.version + " · edit to make a draft"
      : d.version === 1 && !d.from_version ? "Draft · new" : "Draft · from v" + d.from_version + " · not running";
    el("oisave").textContent = "Save as v" + d.version;
    el("oisave").hidden = el("oidiscard").hidden = !S.draft;
    el("oipreview").href = "watchlist/preview/?id=" + K.id + "&v=" + (S.draft ? "draft" : d.version);
    Array.prototype.forEach.call(document.querySelectorAll(".erow[data-i]"), function (r) {
      r.onclick = function () { var i = +r.dataset.i; S.open = S.open === i ? null : i; render(); };
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-act]"), function (b) { b.onclick = act; });
  }
  function panel(c, i) {
    var cat = K.catalogue[c.element], help = K.help[c.element] || ["", "", ""], cmps = cat[2], out = '<div class="panel">';
    out += "<p>" + esc(help[0]) + "</p><p>Computed at " + esc(help[1]) + ".</p><p>Undecidable with " + esc(help[2]) + ".</p>";
    out += '<label>Passes when the value is</label><select id="oicmp">' + cmps.map(function (x) {
      return '<option value="' + x + '"' + (x === c.comparison ? " selected" : "") + ">" + esc(K.cmp[x]) + "</option>"; }).join("") + "</select>";
    var n = K.arity[c.comparison] || 0;
    for (var j = 0; j < n; j++) {
      out += '<label>' + (n === 2 ? (j ? "and" : "from") : "value") + (K.percent.indexOf(c.element) >= 0 ? " (%)" : "") +
        '</label><input id="oiv' + j + '" inputmode="decimal" value="' + esc(shown(c.element, c.values[j] || "")) + '">';
    }
    Object.keys(cat[3]).forEach(function (p) {
      out += "<label>" + esc(p) + '</label><select data-param="' + p + '">' + cat[3][p].map(function (x) {
        return '<option' + (x === c.params[p] ? " selected" : "") + ">" + esc(x) + "</option>"; }).join("") + "</select>";
    });
    if (c.element === "level.key") { out += '<div id="oimatrix"><p>Reading the levels of ' + esc(coin()) + "…</p></div>"; levels(c); }
    //: THE CRITERION NOW, on the preview's instruments — on demand: a preview reads the market
    out += '<div id="oilive"><div class="btns" style="margin:12px 0 0"><button data-act="live" data-i="' + i +
      '">Now on ' + esc(coins().join(", ")) + "</button></div></div>";
    return out + '<div class="btns" style="margin:14px 0 0"><button data-act="remove" data-i="' + i + '">Remove</button>' +
      '<button class="primary" data-act="set" data-i="' + i + '">Done</button></div></div>';
  }
  function levels(c) {                       // the key-level matrix of one contract, now
    fetch("/api/strategies/levels", {method: "POST", headers: {"Content-Type": "application/json", "X-OI-Decide": "1"},
      body: JSON.stringify({coin: coin()})}).then(function (r) { return r.json(); }).then(function (j) {
      var box = el("oimatrix"); if (!box) return;
      if (!j.matrix) { box.innerHTML = '<label>Levels read on</label><input id="oicoin" value="' + esc(coin()) + '"><p>' +
        esc(j.say || "Levels unavailable.") + "</p>";
        el("oicoin").onkeydown = function (ev) { if (ev.key === "Enter") { picked = el("oicoin").value.trim().toUpperCase(); levels(c); } };
        return; }
      var tfs = Object.keys(j.matrix), pick = c.params.timeframe;
      function day(ms) { return ms ? new Date(ms).toLocaleDateString("en-GB", {day: "numeric", month: "short"}) : ""; }
      function draw(tf) {
        var rows = Object.keys(j.matrix[tf]).map(function (e) {
          var x = j.matrix[tf][e], on = tf === c.params.timeframe && e === c.params.element;
          return '<div class="pick" data-tf="' + tf + '" data-el="' + e + '"' + (on ? ' style="color:#58A6FF"' : "") + "><b>" +
            esc(j.names[e]) + "</b> " + (x.state === "undecidable" ? "<small>" + esc(x.reason) + "</small>"
            : esc(x.value) + "<small>" + (x.origin_ms ? esc(day(x.origin_ms)) + " · " : "") + esc(x.state) + "</small>") + "</div>"; }).join("");
        //: THE WHOLE MATRIX ON A DESKTOP, one timeframe at a time on a phone (mandate §8.7)
        var wide = window.matchMedia("(min-width: 900px)").matches;
        if (wide) {
          rows = '<div style="overflow-x:auto"><table class="oimx"><tr><th></th>' + tfs.map(function (t) { return "<th>" + t + "</th>"; }).join("") +
            "</tr>" + Object.keys(j.names).map(function (e) {
              return "<tr><th>" + esc(j.names[e]) + "</th>" + tfs.map(function (t) {
                var x = j.matrix[t][e], on = t === c.params.timeframe && e === c.params.element;
                return '<td data-tf="' + t + '" data-el="' + e + '"' + (on ? ' class="on"' : "") + ">" + (x.state === "undecidable"
                  ? "<small>" + esc(x.reason) + "</small>" : esc(x.value) + "<small>" + (x.origin_ms ? esc(day(x.origin_ms)) + " · " : "") +
                  esc(x.state) + "</small>") + "</td>"; }).join("") + "</tr>"; }).join("") + "</table></div>";
        }
        box.innerHTML = '<label>Levels read on</label><input id="oicoin" value="' + esc(j.coin) + '" autocapitalize="characters">' +
          "<p>Key level · " + esc(j.coin) + " at " + new Date(j.at_ms).toLocaleTimeString("en-GB", {hour: "2-digit", minute: "2-digit"}) +
          "</p>" + (wide ? "" : '<div class="btns" style="margin:8px 0;flex-wrap:wrap">' + tfs.map(function (t) {
            return '<button data-tab="' + t + '"' + (t === tf ? ' class="primary"' : "") + ">" + t + "</button>"; }).join("") + "</div>") + rows;
        el("oicoin").onclick = function (ev) { ev.stopPropagation(); };
        el("oicoin").onkeydown = function (ev) { if (ev.key !== "Enter") return;
          picked = el("oicoin").value.trim().toUpperCase(); box.innerHTML = "<p>Reading the levels of " + esc(picked) + "…</p>"; levels(c); };
        Array.prototype.forEach.call(box.querySelectorAll("[data-tab]"), function (b) { b.onclick = function (ev) { ev.stopPropagation(); draw(b.dataset.tab); }; });
        Array.prototype.forEach.call(box.querySelectorAll("[data-el]"), function (r) { r.onclick = function (ev) {
          ev.stopPropagation(); c.params = {timeframe: r.dataset.tf, element: r.dataset.el};
          document.querySelector('[data-param="timeframe"]').value = r.dataset.tf;
          document.querySelector('[data-param="element"]').value = r.dataset.el; draw(r.dataset.tf); }; });
      }
      draw(pick);
    }).catch(function () { var box = el("oimatrix"); if (box) box.innerHTML = "<p>The strategy editor is not running.</p>"; });
  }
  function riskValue(risk, f) { var p = f.split("."); return p.length === 2 ? risk[p[0]][p[1]] : risk[f]; }
  function riskShown(spec, v) {
    if (spec[2] === "choice") { return spec[5].filter(function (o) { return o[0] === v; })[0][1]; }
    return spec[2] === "pct" ? shift(String(v), 2) + "%" : spec[2] === "hours" ? v + " h" : String(v);
  }
  function riskRows(risk) {                    // the draft's risk rules, each set within the code's bounds
    return K.risk.map(function (spec) {
      var f = spec[0], v = riskValue(risk, f), out = '<div class="erow" tabindex="0" data-r="' + f + '"><b>' + esc(spec[1]) +
        '</b><span class="where">' + esc(spec[3]) + '</span><span class="rule">' + esc(riskShown(spec, v)) + " ›</span></div>";
      if (S.ropen !== f) return out;
      out += '<div class="panel"><p>' + esc(spec[4]) + "</p><label>" + esc(spec[1]) + (spec[2] === "pct" ? " (%)" : spec[2] === "hours" ? " (h)" : "") + "</label>";
      out += spec[2] === "choice" ? '<select id="oirv">' + spec[5].map(function (o) {
        return '<option value="' + o[0] + '"' + (o[0] === v ? " selected" : "") + ">" + esc(o[1]) + "</option>"; }).join("") + "</select>"
        : '<input id="oirv" inputmode="decimal" value="' + esc(spec[2] === "pct" ? shift(String(v), 2) : v) + '">';
      return out + '<div class="btns" style="margin:14px 0 0"><button class="primary" id="oirdone">Done</button></div></div>';
    }).join("");
  }
  function setRisk(ev) {
    ev.stopPropagation();
    var spec = K.risk.filter(function (s) { return s[0] === S.ropen; })[0], raw = el("oirv").value.trim();
    var value = spec[2] === "pct" ? shift(raw, -2) : spec[2] === "hours" || spec[2] === "count" ? (/^\d+$/.test(raw) ? +raw : raw) : raw;
    post("edit", {op: "risk", field: spec[0].split(".").pop(), value: value}).then(function (r) { if (apply(r)) S.ropen = null, render(); });
  }
  function coins() {
    try { return (localStorage.getItem("oi-preview-coins") || "BTC, ETH, SOL, AVAX").split(/[\s,]+/).filter(Boolean); }
    catch (e) { return ["BTC", "ETH", "SOL", "AVAX"]; }
  }
  function live(i) {                           // this criterion's verdict on each instrument, as last set
    var box = el("oilive"), body = {id: K.id, coins: coins()};
    if (S.draft) { body.draft = true; } else { body.version = S.doc.version; }
    box.innerHTML = "<p>Reading " + esc(body.coins.join(", ")) + "…</p>";
    fetch("/api/strategies/preview", {method: "POST", headers: {"Content-Type": "application/json", "X-OI-Decide": "1"},
      body: JSON.stringify(body)}).then(function (r) { return r.json(); }).then(function (j) {
      if (!j.instruments) { box.innerHTML = "<p>" + esc(j.say || "No preview.") + "</p>"; return; }
      var sym = {pass: "✓", fail: "✗", undecidable: "?"};
      box.innerHTML = "<p>Right now, on the preview instruments" + (S.draft ? " (the draft as last set)" : "") + "</p>" +
        j.instruments.map(function (x) { var v = x.verdicts[i + 1];
          return '<div class="pick" data-live="' + esc(x.coin) + '"><b>' + sym[v.state] + " " + esc(x.coin) + "</b> " +
            esc(v.state === "undecidable" && v.value == null ? "unknown" : v.shown) + (v.reason ? "<small>" + esc(v.reason) + "</small>" : "") +
            "</div>"; }).join("");
    }).catch(function () { box.innerHTML = "<p>The strategy editor is not running.</p>"; });
  }
  function act(ev) {
    ev.stopPropagation();
    var b = ev.currentTarget, i = +b.dataset.i, a = b.dataset.act, c = S.doc.selection.criteria[i];
    if (a === "live") { live(i); return; }
    if (a === "remove") { post("edit", {op: "remove", index: i}).then(function (r) { if (apply(r)) S.open = null, render(); }); return; }
    var cmp = el("oicmp").value, n = K.arity[cmp] || 0, values = [], params = {};
    for (var j = 0; j < n; j++) { var x = el("oiv" + j); values.push(stored(c.element, x ? x.value : "0")); }
    Array.prototype.forEach.call(document.querySelectorAll("[data-param]"), function (s) { params[s.dataset.param] = s.value; });
    post("edit", {op: "set", index: i, comparison: cmp, values: values, params: params}).then(function (r) { if (apply(r)) S.open = null, render(); });
  }
  el("oiadd").onclick = function () {
    var p = el("oipicker"); p.hidden = !p.hidden;
    p.innerHTML = K.groups.map(function (g) { return '<div class="sgroup">' + esc(g[0]) + "</div>" + g[1].map(function (e) {
      return '<div class="pick" tabindex="0" data-e="' + e + '">' + esc(K.labels[e][0]) + " · " + esc(K.labels[e][1]) +
        "<small>" + esc(K.help[e][0]) + "</small></div>"; }).join(""); }).join("") +
      '<p class="note">Not in this version: volume profile, VWAP, breakout quote-volume ratio, 1h and lower, a short side.</p>';
    Array.prototype.forEach.call(p.querySelectorAll(".pick"), function (x) { x.onclick = function () {
      var d = K.defaults[x.dataset.e];
      post("edit", {op: "add", criterion: {element: x.dataset.e, comparison: d[0], values: d[1], params: d[2]}}).then(function (r) {
        if (apply(r)) { p.hidden = true; S.open = S.doc.selection.criteria.length - 1; render(); } });
    }; });
  };
  el("oikind").onchange = function () { post("edit", {op: "result", kind: el("oikind").value, template: el("oikind").value === "watch" ? {} : null}).then(apply); };
  el("oisave").onclick = function () { post("save").then(function (r) {
    if (r[0] !== 200) return say(r[1].say);
    location.href = "watchlist/" + K.id + "/v" + r[1].version.version + "/"; }); };
  el("oidiscard").onclick = function () { post("discard").then(function () { location.href = "watchlist/library/"; }); };
  fetch(api + "/draft").then(function (r) { return r.json(); }).then(function (j) {
    if (!j.words) return say(j.say || "The strategy editor is not running.");
    S.doc = j.draft || j.base; S.draft = !!j.draft; S.words = j.words; el("oikind").value = S.doc.result.kind;
    if (S.doc.name) { el("oititle").textContent = S.doc.name; }
    render();
  }).catch(function () { say("The strategy editor is not running."); });
})();
"""


def edit_page(ident: str, name: str) -> str:
    """The draft's page of strategy `ident`: its static frame and the closed catalogue."""
    groups = {}
    for e in doc.EDITABLE_ELEMENTS:
        groups.setdefault(doc.CATALOGUE[e][0], []).append(e)
    cat = {"id": ident, "catalogue": {e: list(doc.CATALOGUE[e][:3]) + [{k: list(v) for k, v in doc.CATALOGUE[e][3].items()}]
                                      for e in doc.EDITABLE_ELEMENTS},
           #: Data's readings and measures wait for the simple strategy's Builder (Trade Ideas lot F): not on this page
           "help": {e: list(v) for e, v in words.HELP.items() if e not in doc.DATA_ELEMENTS},
           "defaults": {e: list(v) for e, v in words.DEFAULTS.items() if e not in doc.DATA_ELEMENTS},
           "labels": {e: list(v) for e, v in words.LABELS.items() if e not in doc.DATA_ELEMENTS}, "arity": {k: v for k, v in doc.ARITY.items() if k != "holds"}, "cmp": CMP,
           "percent": list(PERCENT), "groups": [[g, es] for g, es in groups.items()], "risk": RISK}
    kinds = "".join(f'<option value="{k}">{h(words.KINDS[k])}</option>' for k in doc.EDITABLE_RESULTS)
    body = (pages.CSS + CSS + f'<a class="backbtn" href="watchlist/library/" aria-label="Back">{market.BACK}</a>'
            f'<div class="vhead"><span class="pill" id="oihead">Draft</span><h1 id="oititle">{h(name)}</h1>'
            '<a id="oipreview" href="watchlist/preview/" style="color:#58A6FF;font-size:14px">Preview on real instruments ›</a></div>'
            '<div class="sgroup">Selection · all must pass</div><div id="oilist"></div>'
            '<div class="erow" id="oiadd" tabindex="0"><b>+ Add criterion</b></div><div class="panel" id="oipicker" hidden></div>'
            f'<div class="sgroup">Result</div><div class="panel"><select id="oikind">{kinds}</select></div>'
            '<div id="oiresult"></div><p class="say" id="oisay"></p>'
            '<div class="btns"><button id="oidiscard">Discard draft</button><button class="primary" id="oisave">Save</button></div>'
            f'<script type="application/json" id="oicat">{json.dumps(cat).replace("</", "<\\/")}</script>'
            f'<script>{SCRIPT}</script>')
    return ui.shell(f"{name} draft", "Portfolio", body, tabs=False)
