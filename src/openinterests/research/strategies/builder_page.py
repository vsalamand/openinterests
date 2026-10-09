"""THE STRATEGY BUILDER (Strategy Builder v2 mandate §1, §5; the mock-up v5): one strategy's
draft as a catalogue the admin checks — a sticky top bar (its states, Preview, Save, ⋯),
four sections (Criteria, Key levels, Risk, What it would produce) as a rail on a desktop
and tabs on a phone. Criteria by family, each window with what the product computes today;
key levels as sentences; risk typed freely, a value beyond what the trader executes marked
in amber; the output it would produce, activating nothing. A static page: its script reads
the draft from the editor's API, sends it small operations behind the press header, and
words nothing itself — the words, the builder twins and the catalogue come from the server.
"""
from __future__ import annotations

import json

from openinterests.research.momentum_breakout import chart, market, ui

from . import catalogue, edit_page, pages

h = ui.h
CSS = ("<style>.btop{position:sticky;top:env(safe-area-inset-top,0px);z-index:5;background:#0B0B0D;border-bottom:1px solid #1E1E22;"
       "padding:10px 16px}.brow{display:flex;align-items:center;gap:8px;flex-wrap:nowrap}.brow h1{flex:1;margin:0;font-size:19px;"
       "font-weight:600;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"
       "@media(max-width:520px){.brow h1{font-size:16px}.brow .bbtn{padding:7px 10px}}"
       ".bhead{padding:10px 16px 12px;border-bottom:1px solid #1E1E22}.bsum{margin:10px 0 0;display:grid;gap:6px;font-size:13px}"
       ".bsum div{display:grid;grid-template-columns:72px minmax(0,1fr);gap:8px}.bsum dt{color:#9A9A96}.bsum dd{margin:0;color:#E4E4E0;line-height:1.45}"
       ".bsum summary{cursor:pointer;color:#58A6FF}.bsum ul{margin:6px 0 0;padding-left:18px;color:#C9C9C4}"
       ".bbtn{border:1px solid #2A2A2F;background:#141416;color:#F2F2F0;border-radius:10px;"
       "padding:8px 14px;font:inherit;font-weight:500;cursor:pointer;text-decoration:none}.bbtn.pri{background:#F2F2F0;color:#0B0B0D}"
       ".bbtn:disabled{opacity:.45;cursor:not-allowed}.bst{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}.chipst{font-size:12px;"
       "border-radius:999px;padding:2px 10px;border:1px solid #2A2A2F;color:#9A9A96}.chipst.draft{color:#FBBF24;border-color:transparent;"
       "background:rgba(251,191,36,.12)}.chipst.on{color:#4ADE80;border-color:transparent;background:rgba(74,222,128,.12)}"
       ".bmenu{position:absolute;right:16px;top:56px;background:#18181C;border:1px solid #2A2A2F;border-radius:12px;padding:6px;z-index:9}"
       ".bmenu a,.bmenu button{display:block;width:100%;text-align:left;border:0;background:none;color:#F2F2F0;padding:9px 12px;"
       "border-radius:8px;font:inherit;text-decoration:none;cursor:pointer}.bmenu .off{color:#6E6E6A;cursor:default}"
       ".bbody{display:grid;grid-template-columns:180px minmax(0,1fr) 300px}.brail,.bpv{position:sticky;top:var(--bh,96px);"
       "align-self:start;max-height:calc(100vh - var(--bh,96px));overflow:auto}.bpv{border-left:1px solid #1E1E22;padding:14px;"
       "background:#0E0E11}.bpv h3{margin:0;font-size:15px}.bpvh{display:flex;justify-content:space-between;align-items:center;gap:8px}"
       ".bpv input{width:100%;background:#0B0B0D;border:1px solid #2A2A2F;color:#F2F2F0;border-radius:9px;padding:7px 9px;"
       "font:inherit;margin:8px 0}.bres{border-top:1px solid #1E1E22;padding:8px 0}.bres b{display:flex;justify-content:space-between}"
       ".bres small{color:#9A9A96;display:block}.pass{color:#4ADE80}.fail{color:#FB7185}.undecidable{color:#FBBF24}"
       ".incomplete{color:#9A9A96}.bstale{background:rgba(251,191,36,.12);color:#FBBF24;border-radius:9px;padding:7px 9px;"
       "font-size:12.5px;margin:8px 0}.bsheetbtn{display:none}#bpvclose{display:none}@media(max-width:800px){#bpvclose{display:inline-flex}.bpv{display:none}.bpv.open{display:block;"
       "position:fixed;inset:auto 0 0 0;max-height:78vh;overflow:auto;border:0;border-top:1px solid #2A2A2F;border-radius:18px 18px 0 0;"
       "z-index:20;padding-bottom:calc(14px + env(safe-area-inset-bottom,0px))}.bsheetbtn{display:flex;position:sticky;bottom:0;"
       "width:100%;justify-content:space-between;border:0;border-top:1px solid #1E1E22;background:#0E0E11;color:#F2F2F0;"
       "padding:13px 16px;font:inherit;font-weight:500}}"
       ".brail{padding:14px 8px;border-right:1px solid #1E1E22}"
       ".brail button,.btabs button{border:0;background:none;color:#9A9A96;font:inherit;font-weight:500;cursor:pointer}"
       ".brail button{display:block;width:100%;text-align:left;padding:10px 12px;border-radius:10px}.brail button[aria-current=true]"
       "{background:#141416;color:#F2F2F0}.btabs{display:none;overflow-x:auto;white-space:nowrap;border-bottom:1px solid #1E1E22}"
       ".btabs button{padding:12px 10px;border-bottom:2px solid transparent}.btabs button[aria-current=true]{color:#F2F2F0;"
       "border-color:#F2F2F0}@media(max-width:800px){.bbody{display:block}.brail{display:none}.btabs{display:flex}}"
       ".bmain{padding:14px 16px 40px;min-width:0}.bmain h2{font-size:18px;margin:4px 0}.bsub{color:#9A9A96;font-size:13.5px;margin:0 0 12px}"
       ".bchips{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}.bchip{border:1px solid #2A2A2F;border-radius:999px;"
       "padding:4px 6px 4px 11px;font-size:13px;display:inline-flex;gap:6px;align-items:center}.bchip.nc{border-style:dashed;color:#9A9A96}"
       ".bchip button{border:0;background:#1E1E22;color:#9A9A96;border-radius:50%;width:20px;height:20px;cursor:pointer}"
       ".bfam{border-top:1px solid #1E1E22}.bfamh{display:flex;width:100%;gap:8px;border:0;background:none;color:#F2F2F0;"
       "font:inherit;font-weight:600;padding:13px 2px;cursor:pointer;text-align:left}.bfamh span{margin-left:auto;color:#9A9A96;"
       "font-weight:400;font-size:13px}.bmet{border:1px solid #1E1E22;border-radius:12px;margin:0 0 8px;padding:11px 13px;background:#111114}"
       ".bmet label{display:flex;gap:10px;cursor:pointer}.bmet input[type=checkbox]{width:18px;height:18px;accent-color:#58A6FF}"
       ".bstatus{margin:4px 0 0;font-size:12.5px;color:#9A9A96;min-height:1.2em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"
       ".bstatus.no{color:#FB7185}"
       ".btitle{font-size:14px;margin:12px 0 6px}.bchart{height:300px;border:1px solid #1E1E22;border-radius:12px;overflow:hidden}"
       ".bfig{width:100%;border-collapse:collapse;margin:10px 0;font-size:13px}.bfig td{padding:5px 6px;border-top:1px solid #1E1E22;vertical-align:top}"
       ".bfig td:nth-child(2){font-variant-numeric:tabular-nums;white-space:nowrap}.bfig td:nth-child(3){color:#9A9A96}"
       ".bchange{margin-top:14px}.bchange summary{cursor:pointer;color:#58A6FF;padding:6px 0}"
       ".bnow{margin:6px 0 0;font-size:12.5px;color:#C9C9C4}"
       ".bhow summary{cursor:pointer;color:#7A7A76;font-size:12px;margin-top:4px}"
       ".bdet summary{cursor:pointer;color:#7A7A76;font-size:12.5px;padding:4px 0}.bfig2{width:100%;border-collapse:collapse;font-size:12.5px;color:#9A9A96}"
       ".bfig2 td{padding:4px 6px;border-top:1px solid #1E1E22;vertical-align:top}"
       ".bsentence{margin:6px 0 0;font-size:13px;line-height:1.45;color:#C9C9C4}"
       ".bmet small{display:block;color:#9A9A96}.bbadge{display:inline-block;margin:6px 0 0;padding:2px 8px;border:1px solid #2A2A30;"
       "border-radius:999px;font-size:12px;color:#C9C9C4}.bdraw{display:block;color:#9A9A96;margin-top:6px}"
       ".bcfg{position:relative;margin:10px 0 0 28px;padding:10px 34px 0 0;border-top:1px solid #1E1E22}"
       ".bx{position:absolute;top:6px;right:0;width:28px;height:28px;border:1px solid #2A2A2F;border-radius:8px;background:#141416;"
       "color:#9A9A96;font-size:16px;line-height:1;cursor:pointer}.bx:hover{color:#FB7185;border-color:#FB7185}"
       ".badd{display:block;margin:10px 0 0 28px;width:calc(100% - 28px);border:1px dashed #3A3A40;background:none;color:#58A6FF;"
       "border-radius:10px;padding:9px 12px;font:inherit;text-align:left;cursor:pointer}"
       ".bplab{display:inline-flex;gap:6px;align-items:center;color:#9A9A96;font-size:13px}.btag{font-size:12.5px;margin-top:6px}.btag.ap{color:#58A6FF}.btag.al{color:#9A9A96}.bnote{color:#9A9A96;font-size:12.5px;margin-top:4px}.bcfg.off>*:not(.bx):not(.boff){opacity:.45}.boff{color:#9A9A96;font-size:12.5px;margin:0 0 6px}.bmod{border-top:1px solid #1E1E22;padding:10px 0}.bmod b{display:inline-block;margin-right:8px}.bdef{color:#FBBF24;font-size:12px}.bmod select,.bmod input{max-width:100%;min-width:0}.bflash{margin:6px 0 0;color:#4ADE80;font-size:13px}.bflash.no{color:#FB7185}"
       ".bwin{display:flex;flex-wrap:wrap;gap:6px}.bwin button{border:1px solid #2A2A2F;background:#0B0B0D;color:#F2F2F0;"
       "border-radius:9px;padding:5px 10px;font:inherit;font-size:13px;cursor:pointer}.bwin button[aria-pressed=true]"
       "{background:#F2F2F0;color:#0B0B0D}.bwin .configurable,.bwin .signal{border-style:dashed}.bwin button:disabled"
       "{opacity:.4;text-decoration:line-through;cursor:not-allowed}.bsay{font-size:12.5px;color:#9A9A96;margin:6px 0}"
       ".bsay.nc{color:#FBBF24}.bset{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:8px}.bset select,"
       ".bset input{background:#0B0B0D;border:1px solid #2A2A2F;color:#F2F2F0;border-radius:9px;padding:7px 9px;font:inherit}"
       ".bset input{width:96px}.bpre{border:0;background:#1E1E22;color:#F2F2F0;border-radius:8px;padding:4px 9px;font:inherit;"
       "font-size:12.5px;cursor:pointer}.bcond{display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:#111114;"
       "border:1px solid #1E1E22;border-radius:12px;padding:11px 13px;margin-bottom:8px}.bcond select,.bcond input{background:#0B0B0D;"
       "border:1px solid #2A2A2F;color:#F2F2F0;border-radius:9px;padding:6px 8px;font:inherit}.bcond input{width:70px}"
       ".brisk{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px}.brf{background:#111114;"
       "border:1px solid #1E1E22;border-radius:12px;padding:11px 13px}.brf label{font-weight:500}.brf .in{display:flex;gap:8px;"
       "align-items:center;margin-top:6px}.brf input,.brf select{width:100%;background:#0B0B0D;border:1px solid #2A2A2F;color:#F2F2F0;"
       "border-radius:9px;padding:7px 9px;font:inherit}.bamber{margin-top:7px;font-size:12.5px;color:#FBBF24;"
       "background:rgba(251,191,36,.12);border-radius:8px;padding:5px 8px}.bout{display:flex;gap:10px;background:#111114;"
       "border:1px solid #1E1E22;border-radius:12px;padding:13px;margin-bottom:8px;cursor:pointer}.bout[aria-disabled=true]"
       "{opacity:.5;cursor:not-allowed}.bout small{display:block;color:#9A9A96}.bnote{color:#9A9A96;font-size:13px;"
       "border-left:2px solid #2A2A2F;padding-left:10px;margin-top:12px}.bsearch{width:100%;background:#111114;border:1px solid #2A2A2F;"
       "color:#F2F2F0;border-radius:10px;padding:9px 11px;font:inherit;margin-bottom:6px}.bmx{border-collapse:collapse;font-size:12.5px;"
       "font-variant-numeric:tabular-nums}.bmx th,.bmx td{padding:5px 8px;border-top:1px solid #1E1E22;text-align:left}.bmx th"
       "{color:#9A9A96;font-weight:500}.bmx small{display:block;color:#6E6E6A;font-size:11px}"
       "button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid #58A6FF;outline-offset:2px}</style>")

SCRIPT = r"""
(function () {
  var K = JSON.parse(document.getElementById("oicat").textContent);
  if (!K.id) { K.id = new URLSearchParams(location.search).get("id") || ""; }
  var api = "/api/strategies/" + K.id, el = function (x) { return document.getElementById(x); };
  var S = {doc: null, words: null, builder: [], draft: false, base: null, running: null, section: "criteria", open: {}, menu: false};
  var SECTIONS = [["universe", "Universe"], ["criteria", "Criteria"], ["levels", "Key levels"], ["risk", "Risk"], ["trade", "Trade"]];
  var USABLE = {computed: 1, configurable: 1, signal: 1};
  function esc(t) { return String(t == null ? "" : t).replace(/[&<>"]/g, function (c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]; }); }
  function shift(s, k) {                       // the decimal point moved k places, never a float
    var neg = s[0] === "-", t = neg ? s.slice(1) : s, p = t.split("."), i = p[0], f = p[1] || "";
    if (k > 0) { f = f + "0".repeat(k); i = i + f.slice(0, k); f = f.slice(k); }
    else { i = "0".repeat(-k) + i; f = i.slice(i.length + k) + f; i = i.slice(0, i.length + k); }
    i = i.replace(/^0+(?=\d)/, ""); f = f.replace(/0+$/, "");
    return (neg ? "-" : "") + (i || "0") + (f ? "." + f : "");
  }
  function pct(unit) { return unit === "%" || unit === "%/h"; }
  function say(t) { el("bsay").textContent = t || ""; }
  function post(verb, body) {
    return fetch(api + "/" + verb, {method: "POST", headers: {"Content-Type": "application/json", "X-OI-Decide": "1"},
      body: JSON.stringify(body || {})}).then(function (r) { return r.json().then(function (j) { return [r.status, j]; }); });
  }
  function take(j, isDraft) { S.doc = j.draft || j.base; S.words = j.words; S.builder = j.builder || []; S.running = j.running; S.draft = isDraft; S.undo = !!j.undo;
    if ("archived" in j) S.archived = j.archived; }
  //: ONE EDITING RULE (usability §2.3): every control sends on change; one polite region says what happened
  function status(t, no) { var s = el("bstatus"); s.textContent = t; s.className = "bstatus" + (no ? " no" : ""); }
  function refuse(t) { status("Not saved: " + t, true); }
  function op(body) { status("Saving…"); post("edit", body).then(function (r) {
    if (r[0] !== 200) { refuse(r[1].say || "nothing written."); return render(); }
    say(""); take(r[1], !!r[1].draft); render();
    if (body.op === "undo") return status("Undone · " + paris(Date.now(), true) + (S.draft ? " — the draft is back one change" : " — no draft left"));
    status("Saved to the draft · " + paris(Date.now(), true) + " — Save as v" + S.doc.version + " keeps it"); }); }
  //: ONE VOCABULARY FOR A TIMEFRAME (UX review 2026-10-09), as the server words it
  var WN = {"1D": "Daily", "1W": "Weekly"};
  var METRICS = {}; K.cat.families.forEach(function (f) { f.metrics.forEach(function (m) { METRICS[m.id] = [m, f.name]; }); });
  // the top bar: the states, never merged; activation is never here
  function top() {
    var d = S.doc, v = d.version, st = "";
    if (S.draft) { st += '<span class="chipst draft">Draft · unsaved changes</span>'; }
    var saved = S.draft ? d.from_version : v;
    st += saved ? '<span class="chipst">Saved · v' + saved + "</span>" : '<span class="chipst">Never saved</span>';
    st += S.running ? '<span class="chipst on">In service · v' + S.running + "</span>" : '<span class="chipst">Not activated</span>';
    if (S.archived) { st += '<span class="chipst">Archived</span>'; }
    if (el("barchive")) { el("barchive").textContent = S.archived ? "Restore to the list" : "Archive"; }
    el("bstates").innerHTML = st;
    el("bname").textContent = d.name; document.title = d.name;
    //: THE SUMMARY IN FOUR LINES (UX review 2026-10-09), the conditions folded — kept open once opened
    var li = function (x) { return "<li>" + esc(x) + "</li>"; };
    el("bsummary").innerHTML = (S.words.summary || []).map(function (r) {
      return "<div><dt>" + esc(r.label) + "</dt><dd>" + (r.items && r.items.length ? '<details id="bwhen"' + (S.whenOpen ? " open" : "") + "><summary>" +
        esc(r.text) + "</summary><ul>" + r.items.map(li).join("") + "</ul></details>" : esc(r.text)) + "</dd></div>"; }).join("");
    if (el("bwhen")) el("bwhen").ontoggle = function () { S.whenOpen = el("bwhen").open; };
    el("bundo").disabled = !S.undo;
    el("bsave").disabled = !S.draft; el("bsave").textContent = S.draft ? "Save as v" + d.version : "Saved";
    el("bsave").className = "bbtn" + (S.draft ? " pri" : "");

    el("bvers").href = "strategies/" + K.id + "/versions/";
   pin(); }
  function nav() {
    var html = SECTIONS.map(function (s) { return '<button data-sec="' + s[0] + '" aria-current="' + (S.section === s[0]) + '">' + s[1] + "</button>"; }).join("");
    el("brail").innerHTML = html; el("btabs").innerHTML = html;
    Array.prototype.forEach.call(document.querySelectorAll("[data-sec]"), function (b) { b.onclick = function () { S.section = b.dataset.sec; render(); }; });
    SECTIONS.forEach(function (s) { el("s-" + s[0]).hidden = S.section !== s[0]; });
  }
  // criteria: the catalogue, each metric checked when the draft holds it
  function holds(id) { var out = []; S.builder.forEach(function (b, i) { if (b && b.element === id) out.push(i); }); return out; }
  function winOf(m, c) { return c.params[m.window_param]; }
  function shown(m, v) { return pct(m.unit) ? shift(String(v), 2) : String(v); }
  function stored(m, v) { return pct(m.unit) ? shift(v.trim(), -2) : v.trim(); }
  function block(m, i) {
    var c = S.builder[i], w = winOf(m, c), win = m.windows.filter(function (x) { return x.window === w; })[0] || {says: ""};
    var off = c.enabled === false;
    var out = '<div class="bcfg' + (off ? " off" : "") + '" data-i="' + i + '">' + (off ? '<p class="boff">Off — its settings kept; check the criterion to use them again.</p>' : "") + '<button class="bx" data-k="rm" aria-label="Remove this window" title="Remove this window">×</button><div class="bwin">' + m.windows.map(function (x) {
      return '<button class="' + x.status + '" data-w="' + esc(x.window) + '" aria-pressed="' + (x.window === w) + '"' + (USABLE[x.status] ? "" : " disabled") +
        ' title="' + esc(x.says) + '">' + esc(WN[x.window] || x.window) + "</button>"; }).join("") + "</div>";
    if (win.status !== "computed") out += '<p class="bsay nc">' + esc(win.says) + " — the preview gives it no verdict until it is computed.</p>";
    var n = (m.comparisons.filter(function (x) { return x[0] === c.comparison; })[0] || [0, 0])[1];
    out += '<div class="bset"><select data-k="cmp">' + m.comparisons.map(function (x) {
      return '<option value="' + x[0] + '"' + (x[0] === c.comparison ? " selected" : "") + ">" + esc(K.cmp[x[0]] || x[0]) + "</option>"; }).join("") + "</select>";
    for (var j = 0; j < n; j++) { out += (j ? "<span>to</span>" : "") + '<input data-v="' + j + '" inputmode="decimal" value="' + esc(c.values[j] == null ? "" : shown(m, c.values[j])) + '">'; }
    out += (n ? "<span>" + esc(m.unit) + "</span>" : "") + Object.keys(m.params).map(function (k) {
      if (m.free && m.free[k]) {                              // a free whole number, the catalogue's values suggested
        return '<label class="bplab">' + esc(m.param_labels[k] || k) + ' <input data-p="' + k + '" inputmode="numeric" style="width:72px" list="sug-' +
          m.id + "-" + k + '" value="' + esc(c.params[k] || (m.defaults.params[k] || "")) + '"><datalist id="sug-' + m.id + "-" + k + '">' +
          m.params[k].map(function (o) { return "<option>" + esc(o) + "</option>"; }).join("") + "</datalist> <small>" + m.free[k][0] + "–" + m.free[k][1] + "</small></label>"; }
      return '<label class="bplab">' + esc(m.param_labels[k] || k) + ' <select data-p="' + k + '">' + m.params[k].map(function (o) { return "<option" + (o === c.params[k] ? " selected" : "") + ">" + esc(o) + "</option>"; }).join("") + "</select></label>"; }).join("") +
      (m.id === "m.funding" && n ? '<span class="bsub" data-yr></span>' : "") + "</div>";
    //: THE SAMPLE'S VALUE beside the setting (usability §2.5): the first market's, from a current preview only
    var P = S.preview, r0 = P && P.preview && P.fresh ? (P.preview.result.instruments || [])[0] : null, v0 = r0 && r0.verdicts[i + 1];
    if (v0 && v0.shown) { out += '<p class="bnow">' + esc(r0.coin) + " at the preview: " + esc(v0.shown) + "</p>"; }
    if (m.limit) { out += '<p class="bsay">' + esc(m.limit) + "</p>"; }
    if (m.presets.length) { out += '<div class="bset">' + m.presets.map(function (p, k) { return '<button class="bpre" data-pre="' + k + '">' + esc(p.label) + "</button>"; }).join("") + "</div>"; }
    return out + "</div>";
  }
  function criteria() {
    var w = S.words.criteria, q = (el("bsearch").value || "").toLowerCase();
    el("bchips").innerHTML = S.doc.selection.criteria.map(function (c, i) {
      var b = S.builder[i], m = b && METRICS[b.element] && METRICS[b.element][0];
      var win = m ? m.windows.filter(function (x) { return x.window === winOf(m, b); })[0] : null, nc = win && win.status !== "computed";
      return '<span class="bchip' + (nc ? " nc" : "") + '">' + esc(w[i][0] + " · " + w[i][1] + " · " + w[i][2]) + (nc ? " · not computed yet" : "") +
        ' <button aria-label="Remove" data-rm="' + i + '">×</button></span>'; }).join("") || '<span class="bsub">No criterion yet.</span>';
    var html = "";
    K.cat.families.forEach(function (f) {
      var ms = f.metrics.filter(function (m) { return !q || (m.label + " " + f.name + " " + (m.search || "")).toLowerCase().indexOf(q) >= 0; });
      if (!ms.length) return;
      var n = ms.reduce(function (a, m) { return a + holds(m.id).length; }, 0), open = q || S.open[f.name] || n;
      html += '<div class="bfam"><button class="bfamh" data-fam="' + esc(f.name) + '">' + esc(f.name) + "<span>" + (n ? n + " on" : ms.length) + "</span></button>";
      if (open) ms.forEach(function (m) {
        var at = holds(m.id);
        var on = at.filter(function (i) { return S.builder[i].enabled !== false; });
        html += '<div class="bmet" data-m="' + m.id + '"><label><input type="checkbox"' + (on.length ? " checked" : "") + '><span>' + esc(m.label) +
          "<small>" + esc(m.plain || m.what) + "</small>" + (m.how ? '<details class="bhow"><summary>How it is computed</summary><small>' +
          esc(m.how) + "</small></details>" : "") + (m.badge ? '<span class="bbadge">' + esc(m.badge) + "</span>" : "") +
          (m.schematic ? '<span class="bdraw">' + m.schematic + "</span>" : "") + "</span></label>" +
          //: RECIPES FIRST (usability §2.5): a preset of an unchecked metric adds it in one gesture
          (!at.length && m.presets.length ? '<div class="bset brec">' + m.presets.map(function (p, k) {
            return '<button class="bpre" data-add-pre="' + k + '">' + esc(p.label) + "</button>"; }).join("") + "</div>" : "") + at.map(function (i) { return block(m, i); }).join("") +
          (at.length ? '<button class="badd" data-more="1">+ Add ' + esc(m.label) + " on another window</button>" : "") + "</div>"; });
      html += "</div>";
    });
    var kept = S.builder.map(function (b, i) { return b ? "" : '<div class="bmet"><b>' + esc(w[i][0]) + "</b> · " + esc(w[i][1] + " · " + w[i][2]) +
      '<small>Kept from an earlier version: it has no builder twin.</small><button class="bbtn" data-rm="' + i + '">Remove</button></div>'; }).join("");
    if (kept) html += '<div class="bfam"><div class="bfamh">Kept from an earlier version</div>' + kept + "</div>";
    html += '<div class="bfam"><div class="bfamh">Not offered</div>' + K.cat.unavailable.map(function (u) {
      return '<div class="bmet"><b>' + esc(u.name) + "</b> · " + esc(u.windows.map(function (x) { return x.window; }).join(", ")) +
        "<small>" + esc(u.windows[0].says) + "</small></div>"; }).join("") + "</div>";
    el("bfams").innerHTML = html;
  }
  //: A ROW OF OPERATIONS, one after the other, the page drawn once at the end
  function seq(ops) { if (!ops.length) return render(); post("edit", ops[0]).then(function (r) {
    if (r[0] !== 200) { refuse(r[1].say || "nothing written."); return render(); } take(r[1], true); seq(ops.slice(1)); }); }
  function wireCriteria() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-rm]"), function (b) { b.onclick = function () { op({op: "remove", index: +b.dataset.rm}); }; });
    Array.prototype.forEach.call(document.querySelectorAll("[data-fam]"), function (b) { b.onclick = function () { S.open[b.dataset.fam] = !S.open[b.dataset.fam]; render(); }; });
    Array.prototype.forEach.call(document.querySelectorAll(".bmet[data-m]"), function (box) {
      var m = METRICS[box.dataset.m][0], at = holds(m.id);
      Array.prototype.forEach.call(box.querySelectorAll("[data-add-pre]"), function (b) { b.onclick = function () {
        var pr = m.presets[+b.dataset.addPre];
        op({op: "add", criterion: {element: m.id, comparison: pr.comparison, values: pr.values.slice(),
                                   params: Object.assign(JSON.parse(JSON.stringify(m.defaults.params)), pr.params || {})}}); }; });
      box.querySelector("input[type=checkbox]").onchange = function (ev) {
        //: CHOICE B (Builder v3 §8.3): unchecked = inactive, its settings kept; checked again = the same settings
        var off = at.filter(function (i) { return S.builder[i].enabled === false; });
        if (ev.target.checked && off.length) { seq(off.map(function (i) { return {op: "toggle", index: i, enabled: true}; })); }
        else if (ev.target.checked) { op({op: "add", criterion: {element: m.id, comparison: m.defaults.comparison, values: m.defaults.values, params: m.defaults.params}}); }
        else { seq(at.filter(function (i) { return S.builder[i].enabled !== false; }).map(function (i) { return {op: "toggle", index: i, enabled: false}; })); }
      };
      var more = box.querySelector("[data-more]");
      if (more) more.onclick = function () {
        var used = at.map(function (i) { return winOf(m, S.builder[i]); }), free = m.windows.filter(function (x) { return USABLE[x.status] && used.indexOf(x.window) < 0; })[0];
        if (!free) return refuse("every window of " + m.label + " is already used.");
        var p = JSON.parse(JSON.stringify(m.defaults.params)); p[m.window_param] = free.window;
        op({op: "add", criterion: {element: m.id, comparison: m.defaults.comparison, values: m.defaults.values, params: p}});
      };
      Array.prototype.forEach.call(box.querySelectorAll(".bcfg"), function (cfg) {
        var i = +cfg.dataset.i, c = JSON.parse(JSON.stringify(S.builder[i]));
        var yr = cfg.querySelector("[data-yr]"), hourly = cfg.querySelector('[data-v="0"]');
        //: THE YEARLY FIGURE, hourly × 24 × 365: indicative, never a forecast
        function year() { var x = parseFloat((hourly.value || "").replace(",", ".")); yr.textContent = isNaN(x) ? "" :
          "≈ " + (Math.round(x * 8760 * 10) / 10) + " % a year, indicative"; }
        if (yr && hourly) { year(); hourly.oninput = year; }
        function send() { op({op: "replace", index: i, criterion: c}); }
        Array.prototype.forEach.call(cfg.querySelectorAll("[data-w]"), function (b) { b.onclick = function () { c.params[m.window_param] = b.dataset.w; send(); }; });
        Array.prototype.forEach.call(cfg.querySelectorAll("[data-pre]"), function (b) { b.onclick = function () {
          var p = m.presets[+b.dataset.pre]; c.comparison = p.comparison; c.values = p.values.slice();
          Object.assign(c.params, p.params || {}); send(); }; });
        cfg.querySelector("[data-k=rm]").onclick = function () { op({op: "remove", index: i}); };
        //: the comparison, its values and parameters: sent on change (typed ones on change/blur)
        function collect() {
          c.comparison = cfg.querySelector("[data-k=cmp]").value;
          var n = (m.comparisons.filter(function (x) { return x[0] === c.comparison; })[0] || [0, 0])[1], vals = [];
          for (var j = 0; j < n; j++) { var x = cfg.querySelector('[data-v="' + j + '"]'); vals.push(x && x.value.trim() ? stored(m, x.value) : (m.defaults.values[j] || "0")); }
          c.values = vals;
          Array.prototype.forEach.call(cfg.querySelectorAll("[data-p]"), function (s) { c.params[s.dataset.p] = s.value; });
          send(); }
        Array.prototype.forEach.call(cfg.querySelectorAll("[data-k=cmp],[data-v],[data-p]"), function (x) { x.onchange = collect; });
      });
    });
  }
  // key levels: a sentence per condition
  function levels() {
    var L = K.cat.levels, rows = [];
    S.builder.forEach(function (b, i) { if (b && b.element === "level.condition") rows.push(i); });
    var opt = function (list, v, lab) { return list.map(function (o) { var val = o.window || o; return '<option value="' + esc(val) + '"' + (val === v ? " selected" : "") + ">" + esc(lab ? lab(o) : val) + "</option>"; }).join(""); };
    el("blevels").innerHTML = rows.map(function (i) {
      var c = S.builder[i], p = c.params;
      return '<div class="bcond" data-i="' + i + '">The <select data-c="candle">' + opt(L.candles, p.candle, function (o) { return o.window + (o.status === "computed" ? "" : " · not computed yet"); }) +
        '</select> candle <select data-c="cmp">' + opt(L.comparisons, c.comparison, function (o) { return K.cmp[o] || o; }) + "</select>" +
        (c.comparison === "within_pct" ? '<input data-c="pct" inputmode="decimal" value="' + esc(c.values[0] || "1") + '"> %' : "") +
        ' the <select data-c="level">' + opt(L.levels, p.level, function (o) { return K.names[o] || o; }) + '</select> of the <select data-c="period">' + opt(L.periods, p.period) +
        '</select><button class="bbtn" data-c="rm" aria-label="Remove condition">×</button><p class="bsay">Reads: ' + esc(S.words.criteria[i][1] + " · " + S.words.criteria[i][2]) + "</p></div>"; }).join("") ||
      '<p class="bsub">No level condition.</p>';
    Array.prototype.forEach.call(document.querySelectorAll(".bcond"), function (row) {
      var i = +row.dataset.i, c = JSON.parse(JSON.stringify(S.builder[i]));
      Array.prototype.forEach.call(row.querySelectorAll("select"), function (s) { s.onchange = function () {
        var k = s.dataset.c;
        if (k === "cmp") { c.comparison = s.value; c.values = s.value === "within_pct" ? ["1"] : []; } else { c.params[k] = s.value; }
        op({op: "replace", index: i, criterion: c}); }; });
      var pc = row.querySelector("[data-c=pct]");
      if (pc) pc.onchange = function () { c.values = [pc.value.trim()]; op({op: "replace", index: i, criterion: c}); };
      row.querySelector("[data-c=rm]").onclick = function () { op({op: "remove", index: i}); };
    });
  }
  // risk: any positive value; beyond what the trader executes, in amber
  //: WHAT EACH VALUE MEETS TODAY (§8.6): a limit the trader applies, one the strategy in service
  //: applies, or a threshold that only alerts — the value stays free and simulated either way
  function today(f, lim, beyond) {
    if (!lim) return "";
    var v = esc(f[2] === "pct" ? shift(lim[0], 2) + " %" : lim[0]);
    if (lim[2] === "trader") return '<div class="btag ap">Applied by the trader today: ' + v + "</div>" + (beyond ?
      '<div class="bamber">Above what the trader applies (' + v + "): saved and simulated — not executable today.</div>" : "");
    return '<div class="btag al">Alert only today: ' + v + " — it never blocks an order</div>" + (beyond ?
      '<div class="bnote">Above today\'s alert threshold: it would alert later, never block.</div>' : "");
  }
  function risk() {
    var r = S.doc.risk;
    el("brisk").innerHTML = K.risk.map(function (f) {
      var parts = f[0].split("."), v = parts.length === 2 ? r[parts[0]][parts[1]] : r[f[0]], lim = K.cat.limits[f[0]];
      var beyond = lim && v != null && parseFloat(v) > parseFloat(lim[0]);
      var input = f[2] === "choice" ? '<select data-f="' + f[0] + '">' + f[5].map(function (o) { return '<option value="' + o[0] + '"' + (o[0] === v ? " selected" : "") + ">" + esc(o[1]) + "</option>"; }).join("") + "</select>"
        : '<input data-f="' + f[0] + '" inputmode="decimal" value="' + esc(f[2] === "pct" ? shift(String(v), 2) : v) + '"><span>' + (f[2] === "pct" ? "%" : f[2] === "hours" ? "h" : "") + "</span>";
      var name = r.exposure && r.exposure.mode === "alert" ? f[1].replace(/^Cap /, "Alert ") : f[1];
      return '<div class="brf"><label>' + esc(name) + "</label><small class=\"bsay\"> " + esc(f[4]) + '</small><div class="in">' + input + "</div>" +
        today(f, lim, beyond) + "</div>"; }).join("");
    Array.prototype.forEach.call(document.querySelectorAll("[data-f]"), function (x) { x.onchange = function () {
      var f = K.risk.filter(function (y) { return y[0] === x.dataset.f; })[0], raw = x.value.trim();
      var value = f[2] === "pct" ? shift(raw, -2) : (f[2] === "hours" || f[2] === "count") && /^\d+$/.test(raw) ? +raw : raw;
      op({op: "risk", field: f[0].split(".").pop(), value: value}); }; });
  }
  // THE PLAN (Builder v3 §1bis): every strategy aims at a trade plan composed of separate
  // modules — a preview exploration, never an approved rule, never activable here
  function output() {
    var k = S.doc.result.kind, C = K.cat.composer, comp = S.doc.result.composition, h = "";
    var say0 = "";
    if (k !== "plan:composed") {
      var mine = k === "plan:4h-structure-long" ? C.momentum : null;
      h += mine ? '<p class="bsay">This version uses Momentum Long\'s composition: the 4h structure entry, the stop one step beyond C, ' +
          "the key level the rule in service selects, " + esc(S.doc.risk.validity_hours) + ' h of validity.</p><button class="bbtn" id="bcompose">Compose it differently</button>'
        : '<p class="bsay">This strategy produces no plan (' + esc(k === "watch" ? "Watchlist" : k === "alert" ? "Alert" : k) +
          "). Every new strategy aims at a trade plan.</p>" + '<button class="bbtn" id="bcompose">Compose a plan</button>';
      el("bout").innerHTML = h + say0;
      el("bcompose").onclick = function () { op({op: "result", kind: "plan:composed", composition: mine || C.defaults}); };
      return;
    }
    function opts(list, cur) { return Object.keys(list).map(function (x) { return '<option value="' + x + '"' + (x === cur ? " selected" : "") + ">" + esc(list[x]) + "</option>"; }).join(""); }
    function arr(list, cur) { return list.map(function (x) { return "<option" + (x === cur ? " selected" : "") + ">" + esc(x) + "</option>"; }).join(""); }
    function dflt(m) { return JSON.stringify(comp[m]) === JSON.stringify(C.defaults[m]) ? '<small class="bdef">exploration default — not an approved rule</small>' : ""; }
    var e = comp.entry, st = comp.stop, t = comp.target, v = comp.validity;
    h += '<div class="bmod" data-mod="direction"><b>Direction</b>' + dflt("direction") + '<div class="bset"><label><input type="radio" name="bdir" value="long"' +
      (comp.direction === "long" ? " checked" : "") + '> Long</label> <label><input type="radio" name="bdir" value="short"' + (comp.direction === "short" ? " checked" : "") +
      "> Short</label></div>" + (comp.direction === "short" ? '<small class="bnote">Not executable today: the trader executes long only.</small>' : "") + "</div>";
    h += '<div class="bmod" data-mod="entry"><b>Entry condition</b>' + dflt("entry") + '<div class="bset"><select data-c="kind">' + opts(C.entries, e.kind) + "</select>" +
      (e.kind === "signal_candle" ? '<label class="bplab">signal timeframe <select data-c="timeframe">' + arr(C.timeframes, e.timeframe) + '</select></label><label class="bplab">worst entry ' +
        (comp.direction === "long" ? "above" : "below") + ' the close <input data-c="max_over" data-pct style="width:64px" value="' + esc(shift(e.max_over, 2)) + '"> %</label>' : "") +
      '</div><small class="bsay">Reference price: ' + (e.kind === "signal_candle" ? "the signal candle's close" : "the mark at detection") + "; the " +
      (comp.direction === "long" ? "maximum buy price" : "minimum sell price") + " is the worst allowed entry price — size, loss and risk-reward are computed there.</small></div>";
    h += '<div class="bmod" data-mod="stop"><b>Stop</b>' + dflt("stop") + '<div class="bset"><select data-c="kind">' + opts(C.stops, st.kind) + "</select>" +
      (st.kind === "extreme_n" ? '<label class="bplab">N <input data-c="n" style="width:56px" value="' + esc(st.n) + '"></label>' : "") +
      (st.kind === "level" ? '<select data-c="period">' + arr(C.periods, st.period) + '</select><select data-c="level">' + opts(C.levels, st.level) + "</select>" : "") +
      (st.kind === "share" ? '<label class="bplab"><input data-c="share" data-pct style="width:64px" value="' + esc(shift(st.share, 2)) + '"> % of the reference price</label>' : "") + "</div></div>";
    h += '<div class="bmod" data-mod="target"><b>Target</b>' + dflt("target") + '<div class="bset"><select data-c="kind">' + opts(C.targets, t.kind) + "</select>" +
      (t.kind === "r_multiple" ? '<label class="bplab"><input data-c="r" style="width:56px" value="' + esc(t.r) + '"> R</label>' : "") +
      (t.kind === "level" ? '<select data-c="period">' + arr(C.periods, t.period) + '</select><select data-c="level">' + opts(C.levels, t.level) + "</select>" : "") + "</div></div>";
    h += '<div class="bmod" data-mod="validity"><b>Validity</b>' + dflt("validity") + '<div class="bset"><select data-c="kind">' + opts(C.validities, v.kind) + "</select>" +
      '<input data-c="' + (v.kind === "hours" ? "hours" : "n") + '" style="width:64px" value="' + esc(v.kind === "hours" ? v.hours : v.n) + '"></div></div>';
    h += '<div class="bmod"><b>Size</b><small class="bsay">The risk per plan set in Risk, of the capital base, at the worst allowed entry price.</small></div>';
    el("bout").innerHTML = h + say0;
    Array.prototype.forEach.call(document.querySelectorAll("input[name=bdir]"), function (x) { x.onchange = function () {
      op({op: "compose", module: "direction", value: x.value}); }; });
    //: A MODULE'S NEW VALUE: its kind with the defaults of its parameters, or one parameter changed
    var PARAMS = {entry: {signal_candle: {timeframe: "4h", max_over: "0.01"}, structure: {}},
                  stop: {c: {}, signal_extreme: {}, extreme_n: {n: "10"}, level: {level: "prev_low", period: "Weekly"}, share: {share: "0.05"}},
                  target: {key_level: {}, r_multiple: {r: "2"}, level: {level: "prev_high", period: "Weekly"}},
                  validity: {hours: {hours: "48"}, candles: {n: "6"}}};
    Array.prototype.forEach.call(document.querySelectorAll(".bmod[data-mod] [data-c]"), function (x) { x.onchange = function () {
      var m = x.closest(".bmod").dataset.mod, cur = JSON.parse(JSON.stringify(comp[m])), key = x.dataset.c, val = x.value.trim();
      if (key === "kind") { cur = Object.assign({kind: val}, PARAMS[m][val]); }
      else { cur[key] = x.hasAttribute("data-pct") ? shift(val, -2) : val; }
      var mods = {}; mods[m] = cur;
      //: AN ENTRY CHANGED CARRIES THE STOP AND THE VALIDITY IT NEEDS (beyond C ↔ beyond the signal candle)
      if (m === "entry" && key === "kind" && val === "signal_candle" && comp.stop.kind === "c") { mods.stop = {kind: "signal_extreme"}; }
      if (m === "entry" && key === "kind" && val === "structure") {
        if (comp.stop.kind === "signal_extreme") { mods.stop = {kind: "c"}; }
        if (comp.validity.kind === "candles") { mods.validity = {kind: "hours", hours: "48"}; }
        if (comp.direction === "short") { return refuse("the structure entry is Momentum Long's: a short has no A–B–C defined."); }
      }
      op({op: "compose", modules: mods}); }; });
  }

  // the one link to inspect a contract's levels — not needed to build
  function inspect(coin) {
    var box = el("binspect"); box.hidden = false; box.innerHTML = "<p class=\"bsay\">Reading the levels of " + esc(coin) + "…</p>";
    fetch("/api/strategies/levels", {method: "POST", headers: {"Content-Type": "application/json", "X-OI-Decide": "1"},
      body: JSON.stringify({coin: coin})}).then(function (r) { return r.json(); }).then(function (j) {
      if (!j.matrix) { box.innerHTML = "<p class=\"bsay\">" + esc(j.say || "Levels unavailable.") + "</p>"; return; }
      var tfs = Object.keys(j.matrix);
      box.innerHTML = '<div style="overflow-x:auto"><table class="bmx"><tr><th>' + esc(j.coin) + "</th>" + tfs.map(function (t) { return "<th>" + t + "</th>"; }).join("") + "</tr>" +
        Object.keys(j.names).map(function (e) { return "<tr><th>" + esc(j.names[e]) + "</th>" + tfs.map(function (t) { var x = j.matrix[t][e];
          return '<td data-cell="' + t + "|" + e + '">' + (x.state === "undecidable" ? "—" : esc(x.value)) + "<small>" + esc(x.state) + "</small></td>"; }).join("") + "</tr>"; }).join("") + "</table></div>";
    }).catch(function () { box.innerHTML = "<p class=\"bsay\">The strategy editor is not running.</p>"; });
  }
  el("binspectgo").onclick = function () { inspect((el("bcoin").value || "BTC").trim().toUpperCase()); };
  //: THE SAMPLE: the strategy's own list when it has one (its first ten), else the last one typed
  function coins() {
    var allow = S.doc && S.doc.selection.universe.allow;
    if (allow && allow.length) return allow.slice(0, 10).join(", ");
    try { return localStorage.getItem("oi-preview-coins") || "BTC, ETH, SOL, AVAX"; } catch (e) { return "BTC, ETH, SOL, AVAX"; } }
  // universe: every market, or only a list — and the 24h volume floor
  function universe() {
    var u = S.doc.selection.universe, only = !!(u.allow && u.allow.length);
    var h = '<div class="brf"><label><input type="radio" name="bscope" value="all"' + (only ? "" : " checked") + '> All markets</label> ' +
      '<label><input type="radio" name="bscope" value="only"' + (only ? " checked" : "") + '> Only these markets</label></div>' +
      '<div class="brf"' + (only ? "" : " hidden") + ' id="bonly"><textarea id="ballow" rows="3" style="width:100%" placeholder="BTC, ETH, SOL, xyz:AMD">' +
      esc((u.allow || []).join(", ")) + '</textarea>' +
      (only && u.allow.length > 10 ? '<p class="bsay">The preview reads ten markets at once: its sample is the list\'s first ten of ' + u.allow.length + ".</p>" : "") +
      "</div>" +
      '<div class="brf"><label>Markets</label><select id="bmarkets"><option value="first"' + (u.markets === "first" ? " selected" : "") +
      ">Hyperliquid's own market</option><option value=\"all\"" + (u.markets === "all" ? " selected" : "") + ">Every Hyperliquid market (HIP-3 included)</option></select></div>" +
      '<div class="brf"><label>24h volume over</label><div class="in"><input id="bfloor" inputmode="decimal" value="' + esc(String(Number(u.notional_24h_floor) / 1e6)) +
      '"><span>$M</span></div></div>';
    el("buni").innerHTML = h;
    Array.prototype.forEach.call(document.querySelectorAll("input[name=bscope]"), function (x) { x.onchange = function () {
      if (x.value === "all") { op({op: "universe", field: "allow", value: null}); } else { el("bonly").hidden = false; } }; });
    el("ballow").onchange = function () {
      var list = el("ballow").value.split(/[\s,]+/).filter(Boolean);
      if (!list.length) return refuse("type at least one market, or choose All markets.");
      op({op: "universe", field: "allow", value: list}); };
    el("bmarkets").onchange = function () { op({op: "universe", field: "markets", value: el("bmarkets").value}); };
    el("bfloor").onchange = function () { var x = el("bfloor").value.trim(); if (!/^\d+(\.\d+)?$/.test(x)) return refuse("a number of millions of dollars.");
      op({op: "universe", field: "notional_24h_floor", value: String(Math.round(parseFloat(x) * 1e6))}); };
  }
  function paris(ms, secs) { var o = {hour: "2-digit", minute: "2-digit", timeZone: "Europe/Paris"}; if (secs) o.second = "2-digit";
    return new Date(ms).toLocaleTimeString("en-GB", o); }
  function panel() {
    var P = S.preview, h = '<div class="bpvh"><h3>Preview</h3><button class="bbtn" id="brun">' + (P && P.preview ? "Run again" : "Run preview") +
      '</button><button class="bbtn" id="bpvclose" aria-label="Close the preview">Close</button></div>' +
      //: THE SIMULATION'S STATE, with the preview it describes (UX review 2026-10-09)
      (P && P.preview ? '<div class="bst" id="bpvstate"><span class="chipst" style="border-style:dashed;color:#58A6FF">Simulated ' +
        paris(P.preview.at_ms) + " · " + P.preview.coins.length + " markets · " + (P.preview.on === "draft" ? "on the draft" : "on " + P.preview.on) +
        "</span>" + (P.fresh ? "" : '<span class="chipst draft">Preview outdated</span>') + "</div>" : "") +
      '<input id="bcoins" aria-label="Markets of the sample" value="' + esc(S.doc.selection.universe.allow || !el("bcoins") ? coins() : el("bcoins").value) + '">';
    if (!P || !P.preview) { h += '<p class="bsay">Runs the ' + (S.draft ? "draft" : "saved version") + " on the markets above at the last closes. Nothing is saved or activated by a preview.</p>"; }
    else {
      var s = P.preview, res = s.result, rows = res.instruments || [], pass = rows.filter(function (r) { return r.selected; }).length;
      if (!P.fresh) { h += '<div class="bstale">Outdated — ' + esc(P.stale) + ". The results below are those of what was simulated at " + paris(s.at_ms) + ". Run again to see the current ones.</div>"; }
      h += '<p class="bsay">Simulated on the ' + (s.on === "draft" ? "draft" : s.on) + " · " + rows.length + " markets read at " + paris(res.instants.read, true) +
        " Paris · last 4h close " + paris(res.instants.four_hours) + "<br><b>" + pass + " of " + rows.length + "</b> pass in this sample — not the whole market.</p>";
      rows.forEach(function (r) {
        var st = r.selected ? "pass" : r.incomplete ? "incomplete" : r.verdicts.some(function (v) { return v.state === "fail"; }) ? "fail" : "undecidable";
        var why = r.selected ? "every criterion passes" : r.verdicts.filter(function (v) { return v.state !== "pass" && v.state !== "off"; }).map(function (v) {
          return v.label + (v.state === "not_computed" ? " · not computed yet" : v.reason ? " · " + v.reason : ""); }).join(" · ");
        h += '<div class="bres" data-coin="' + esc(r.coin) + '"><b>' + esc(r.coin) + '<span class="' + st + '">' + {pass: "passes", fail: "fails", undecidable: "undecidable", incomplete: "incomplete"}[st] +
          "</span></b><small>" + esc(why) + "</small>" + plan(r) + "</div>"; });
      h += '<p class="bsay"><a href="strategies/preview/?id=' + K.id + "&v=" + (s.on === "draft" ? "draft" : s.on.slice(1)) + '" style="color:#58A6FF">Every criterion, the plan ›</a></p>';
    }
    el("bpv").innerHTML = h;
    el("brun").onclick = run;
    el("bpvclose").onclick = function () { el("bpv").classList.remove("open"); };
    el("bsheetlbl").textContent = P && P.preview ? "Preview · " + paris(P.preview.at_ms) + (P.fresh ? "" : " · outdated") : "Preview · not run yet";
  }
  //: A SELECTED MARKET'S PLAN, its worst allowed entry price and its execution status (§1bis.5)
  function plan(r) {
    if (!r.plan_rows) return "";
    var row = {}; r.plan_rows.forEach(function (x) { row[x[0]] = x; });
    if (row["No plan"]) return '<small class="bnote">' + esc(row["No plan"][2]) + "</small>";
    var w = row["Maximum buy price"] || row["Minimum sell price"], ex = row["Execution"];
    return '<small class="bplan">' + esc((w ? w[0] + " " + w[1] : "") + (row.Stop ? " · stop " + row.Stop[1] : "") + (row.Target ? " · Target " + row.Target[1] : "") +
      (row["Risk-reward"] ? " · " + row["Risk-reward"][1] : "")) + "</small>" + (ex ? '<small class="bnote">' + esc(ex[1] + (ex[2] ? " — " + ex[2] : "")) + "</small>" : "");
  }
  function loadPreview() { return fetch(api + "/preview").then(function (r) { return r.json(); }).then(function (j) { S.preview = j; top(); panel(); trade(); criteria(); wireCriteria(); }); }
  function run() {
    var list = el("bcoins").value.split(/[\s,]+/).filter(Boolean).map(function (c) { return c.indexOf(":") > 0 ? c : c.toUpperCase(); });
    try { localStorage.setItem("oi-preview-coins", list.join(", ")); } catch (e) {}
    say("Reading " + list.length + " markets…");
    var body = {id: K.id, coins: list}; if (S.draft) { body.draft = true; } else { body.version = S.doc.version; }
    fetch("/api/strategies/preview", {method: "POST", headers: {"Content-Type": "application/json", "X-OI-Decide": "1"}, body: JSON.stringify(body)})
      .then(function (r) { return r.json().then(function (j) { return [r.status, j]; }); }).then(function (r) {
        if (r[0] !== 200) return say(r[1].say || "No preview.");
        say(""); loadPreview(); });
  }
  function pin() { document.documentElement.style.setProperty("--bh", document.querySelector(".btop").offsetHeight + "px"); }
  window.addEventListener("resize", pin);
  //: THE TRADE (usability §2.2): the plan on its market's chart, its figures and statuses, the modules folded
  function trade() {
    var P = S.preview, h = "", row = null, planned = [];
    if (P && P.preview) {
      planned = (P.preview.result.instruments || []).filter(function (r) { return r.plan_rows && !r.plan_rows.some(function (x) { return x[0] === "No plan"; }); });
      var charted = planned.filter(function (r) { return r.chart; });
      row = charted.filter(function (r) { return r.coin === S.chartCoin; })[0] || charted[0] || null;
    }
    if (!P || !P.preview) { h += '<p class="bsay">No preview yet: run one to see the plan on a market\'s chart.</p><button class="bbtn" data-k="run">Run preview</button>'; }
    else if (!planned.length) { h += '<p class="bsay">No market of this sample has a plan. Run the preview on other markets to see one.</p><button class="bbtn" data-k="run">Run again</button>'; }
    else {
      if (!P.fresh) { h += '<div class="bstale">Outdated — ' + esc(P.stale) + ". Run again to see the current plan.</div>"; }
      h += '<div class="bset"><label class="bplab">Market <select data-k="coin">' + planned.map(function (r) {
        return "<option" + (row && r.coin === row.coin ? " selected" : "") + ">" + esc(r.coin) + "</option>"; }).join("") + "</select></label></div>";
      if (row) {
        //: FOUR FIGURES DECIDE (UX review 2026-10-09): the worst allowed entry, the stop, the Target with its
        //: risk-reward, the loss at the stop; the execution status never hidden; the rest under « Details »
        var by = {}, KEY = ["Maximum buy price", "Minimum sell price", "Stop", "Target", "Loss at the stop"];
        row.plan_rows.forEach(function (x) { by[x[0]] = x; });
        var tr = function (x, note) { return "<tr><td>" + esc(x[0]) + "</td><td>" + esc(x[1]) + "</td><td>" + esc(note === undefined ? x[2] || "" : note) + "</td></tr>"; };
        var rr = by["Risk-reward"] ? by["Risk-reward"][1] : "";
        h += '<h3 class="btitle">' + esc(row.chart.title) + '</h3><div id="bchart" class="bchart"></div><table class="bfig">' +
          KEY.filter(function (k) { return by[k]; }).map(function (k) {
            return tr(by[k], k === "Target" ? [by[k][2], rr].filter(Boolean).join(" · ") : undefined); }).join("") + "</table>";
        var ex = by.Execution;
        if (ex && ex[1] !== "Within the trader's limits today") h += '<p class="bnote">' + esc(ex[1] + (ex[2] ? " — " + ex[2] : "")) + "</p>";
        var rest = row.plan_rows.filter(function (x) { return KEY.indexOf(x[0]) < 0 && ["Execution", "Status", "Risk-reward"].indexOf(x[0]) < 0; });
        if (rest.length) h += '<details class="bdet"><summary>Details</summary><table class="bfig2">' + rest.map(function (x) { return tr(x); }).join("") + "</table></details>";
      } else { h += '<p class="bsay">Choose the market: the preview runs again to draw its plan.</p>'; }
    }
    el("btrade").innerHTML = h;
    Array.prototype.forEach.call(el("btrade").querySelectorAll("[data-k=run]"), function (b) { b.onclick = run; });
    var pick = el("btrade").querySelector("[data-k=coin]");
    if (pick) pick.onchange = function () { S.chartCoin = pick.value; trade(); };          // every chart is already here
    if (row && window.oiDrawChart) {
      //: the last 45 candles and room on the right: the plan's box readable, the signal candle marked,
      //: its three prices named on the axis
      var n = row.chart.bars.length, cp = Object.assign({}, row.chart, {frame: {from: Math.max(0, n - 45), to: n + 12}});
      var c = oiDrawChart(el("bchart"), cp, {web: true});
      if (row.chart.signal) LightweightCharts.createSeriesMarkers(c.oiSeries, [{time: row.chart.signal, position: "belowBar",
        color: "#58A6FF", shape: "arrowUp"}]);
      //: the last price is the signal candle's close, named — never an unnamed red line
      c.oiSeries.applyOptions({priceLineVisible: false, lastValueVisible: false});
      var last = cp.bars.length ? cp.bars[cp.bars.length - 1].close : null;
      if (last !== null) c.oiSeries.createPriceLine({price: last, color: "#8b98a7", lineWidth: 1, lineStyle: 3, lineVisible: true,
        axisLabelVisible: true, title: "Signal close"});
      [[cp.target, "#26a69a", "Target"], [cp.entry, "#58a6ff", cp.entry_label], [cp.stop, "#ef5350", "Stop"]].forEach(function (x) {
        c.oiSeries.createPriceLine({price: x[0], color: x[1], lineWidth: 1, lineStyle: 2, lineVisible: true, axisLabelVisible: true, title: x[2]}); });
      window.__oiTrade = row.chart;
    }
    //: folded by default for a plan, open for a strategy without one — set once, never closed under the user's hands
    if (!S.changeSet) { S.changeSet = true; el("bchange").open = S.doc.result.kind !== "plan:composed" && S.doc.result.kind !== "plan:4h-structure-long"; }
  }
  function render() { top(); nav(); universe(); criteria(); wireCriteria(); levels(); risk(); output(); loadPreview(); }
  el("bsearch").oninput = function () { criteria(); wireCriteria(); };
  //: ARCHIVE AND RESTORE (§8.1): never erased; the strategy in service is refused by the editor
  el("barchive").onclick = function () {
    var verb = S.archived ? "restore" : "archive";
    fetch(api + "/" + verb, {method: "POST", headers: {"Content-Type": "application/json", "X-OI-Decide": "1"}, body: "{}"})
      .then(function (r) { return r.json().then(function (j) { return [r.status, j]; }); }).then(function (r) {
        if (r[0] !== 200) return refuse(r[1].say || "nothing written.");
        S.archived = verb === "archive"; status(S.archived ? "Archived: out of the list, its versions and pages kept." : "Restored to the list."); top(); }); };
  el("bsheet").onclick = function () { el("bpv").classList.toggle("open"); };
  el("baddlvl").onclick = function () { op({op: "add", criterion: {element: "level.condition", comparison: "closes_above", values: [],
    params: {candle: "4H", level: "prev_high", period: "Weekly"}}}); };
  el("bundo").onclick = function () { op({op: "undo"}); };
  el("bsave").onclick = function () { post("save").then(function (r) {
    if (r[0] !== 200) return refuse(r[1].say);
    status("Saved as v" + r[1].version.version + " — not activated."); fetch(api + "/draft").then(function (x) { return x.json(); }).then(function (j) { take(j, false); render(); }); }); };
  el("bmore").onclick = function (ev) { ev.stopPropagation(); el("bmenu").hidden = !el("bmenu").hidden; };
  document.addEventListener("click", function () { el("bmenu").hidden = true; });
  el("bdiscard").onclick = function () { post("discard").then(function () { location.reload(); }); };
  fetch(api + "/draft").then(function (r) { return r.json(); }).then(function (j) {
    if (!j.words) return say(j.say || "The strategy editor is not running.");
    take(j, !!j.draft); render();
  }).catch(function () { say("The strategy editor is not running."); });
})();
"""
#: What a strategy would produce once activated — choosing one activates nothing.
OUTPUTS = [["watch", "Watchlist", "The markets that pass appear in the Screener under this strategy. No order, no notification.", False],
           ["plan:4h-structure-long", "Trade plan", "For a market that passes: entry, stop and Target computed under the risk "
            "below, sent to Telegram for your approval.", False],
           ["alert", "Alert", "A message when the strategy fires. Not available yet — no runtime sends it.", True]]


#: The marker the site's script reads: this page is not reloaded every minute.
STILL = '<i data-still hidden></i>'

def builder_page(ident: str, name: str) -> str:
    """The builder of strategy `ident` (or, with an empty id, of the one named in the address)."""
    from . import levels as lv
    k = {"id": ident, "cat": catalogue.payload(), "cmp": edit_page.CMP, "names": lv.NAMES, "outputs": OUTPUTS,
         "risk": [list(f) for f in edit_page.RISK]}
    body = (pages.CSS + CSS + '<div class="btop"><div class="brow">'
            f'<a class="backbtn" href="strategies/" aria-label="Back">{market.BACK}</a><h1 id="bname">{h(name)}</h1>'
            '<button class="bbtn" id="bundo">Undo</button><button class="bbtn pri" id="bsave">Save</button>'
            '<button class="bbtn" id="bmore" aria-label="More actions">⋯</button></div>'
            '<p class="bstatus" id="bstatus" role="status" aria-live="polite"></p>'
            '<div class="bmenu" id="bmenu" hidden><button id="bdiscard">Discard changes</button>'
            '<a id="bvers" href="strategies/">Versions and differences</a>'
            '<button id="barchive">Archive</button>'
            '<p class="off" style="padding:9px 12px;margin:0;max-width:300px">In service today: one version of Momentum Breakout Swing; '
            'every other version and strategy produces plans in preview only. Activating a saved version is a separate '
            'decision; deactivating stops new plans, and open positions are managed to their end.</p></div></div>'
            '<div class="bhead"><div class="bst" id="bstates"></div><dl class="bsum" id="bsummary"></dl></div>'
            '<nav class="btabs" id="btabs"></nav><div class="bbody"><nav class="brail" id="brail"></nav><main class="bmain">'
            '<p class="say" id="bsay"></p>'
            '<section id="s-universe" hidden><h2>Universe</h2><p class="bsub">The markets the strategy reads: every market, or only '
            'those of a list; and the 24h volume a market must exceed.</p><div id="buni"></div></section>'
            '<section id="s-criteria"><h2>Criteria</h2><p class="bsub">Every criterion must pass. Check one to set its window, '
            'its comparison and its value.</p><div class="bchips" id="bchips"></div>'
            '<input class="bsearch" id="bsearch" placeholder="Search criteria" aria-label="Search criteria"><div id="bfams"></div></section>'
            '<section id="s-levels" hidden><h2>Key levels</h2><p class="bsub">Name the level, the candle that must close against '
            'it, and how.</p><div id="blevels"></div><button class="bbtn" id="baddlvl">+ Add a level condition</button>'
            '<p class="bsay" style="margin-top:14px">Check today\'s values on <input id="bcoin" value="BTC" aria-label="Contract" '
            'style="width:90px;background:#0B0B0D;border:1px solid #2A2A2F;color:#F2F2F0;border-radius:8px;padding:4px 7px;font:inherit">'
            ' <button class="bbtn" id="binspectgo">Check ›</button></p><div id="binspect" hidden></div></section>'
            '<section id="s-risk" hidden><h2>Risk</h2><p class="bsub">Type any value: a draft takes it. A value above what the '
            'trader executes today is saved and simulated, never executed until decided separately.</p>'
            '<div class="brisk" id="brisk"></div></section>'
            '<section id="s-trade" hidden><h2>Trade</h2><p class="bsub">The plan on the chart of a market of the preview, '
            'at the timeframe that produced its entry. A preview: no order is sent.</p><div id="btrade"></div>'
            '<details class="bchange" id="bchange"><summary>Change the plan</summary><p class="bsub">Six modules, none chosen '
            'for you.</p><div id="bout"></div></details></section>'
            '</main><aside class="bpv" id="bpv"></aside></div>'
            '<button class="bsheetbtn" id="bsheet"><span id="bsheetlbl">Preview</span><span>⌃</span></button>'
            f'<script type="application/json" id="oicat">{json.dumps(k).replace("</", "<\\/")}</script>'
            f'<script src="{chart.LIBRARY_FILE}"></script><script>{SCRIPT}</script>')
    return ui.shell(f"{name} · builder", "Strategies", STILL + body, tabs=False)

