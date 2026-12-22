"""THE PREVIEW'S PAGE (mandate §1.4; mock-ups screens 7, 8 and 9): one strategy's draft or
version judged on up to ten instruments at the last closes — the data used and its
instants, a row per instrument (selected or not, how many criteria pass, which fail), the
same instant under the base version, then one instrument in detail: every criterion with
its value, instant, state and reason, and for a selected one the plan the template would
compute with the dated preview capital. A static page: its script asks the editor's API
for the preview (behind the press header, as every call that reads the market) and shows
the words and figures the server wrote. Nothing is sent.
"""
from __future__ import annotations

from openinterests.app import market_page as market, ui

from openinterests.app import edit_page, strategy_pages as pages

CSS = ("<style>.srow{display:flex;gap:10px;align-items:center;padding:12px 16px;border-top:1px solid var(--oi-line);cursor:pointer}"
       ".srow .mid{flex:1}.srow .sub,.vrow .rsn,.meta{color:var(--oi-sub);font-size:13px}.srow.open{background:var(--oi-raise)}"
       ".vrow{display:grid;grid-template-columns:18px 1fr auto;gap:2px 10px;padding:10px 16px;border-top:1px solid var(--oi-line)}"
       ".vrow .st{font-weight:600}.vrow .st.pass{color:var(--oi-up)}.vrow .st.fail{color:var(--oi-down)}.vrow .st.undecidable{color:var(--oi-amber)}"
       ".vrow .at{color:var(--oi-dim);font-size:12.5px;margin-left:6px}.vrow .val{text-align:right;font-variant-numeric:tabular-nums}"
       ".vrow .rsn{grid-column:2/4}.prow{display:flex;gap:10px;padding:9px 16px;border-top:1px solid var(--oi-line)}"
       ".prow b{font-weight:500;min-width:84px;flex:none}.prow .fig{font-variant-numeric:tabular-nums}.prow .sub{margin-left:auto;"
       "color:var(--oi-sub);font-size:13px;text-align:right}.meta{margin:8px 16px;line-height:1.5}"
       ".pill.no{color:var(--oi-sub);background:var(--oi-chip)}.trow{display:grid;grid-template-columns:auto 1fr;gap:2px 12px;padding:9px 16px;border-top:1px solid var(--oi-line)}"
       ".trow b{font-weight:500}.trow .fig{text-align:right;font-variant-numeric:tabular-nums}.trow .sub{grid-column:1/3;"
       "color:var(--oi-sub);font-size:13px}.msg{margin:4px 16px 12px;padding:12px;border-radius:12px;"
       "background:var(--oi-raise);border:1px solid var(--oi-line2);line-height:1.45}</style>")

SCRIPT = r"""
(function () {
  var q = new URLSearchParams(location.search), id = q.get("id") || "", v = q.get("v") || "draft", vb = q.get("base");
  var el = function (x) { return document.getElementById(x); }, S = {out: null, open: null};
  function esc(t) { return String(t == null ? "" : t).replace(/[&<>"]/g, function (c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]; }); }
  function at(ms, secs) {                      // Paris time, as the mock-ups write it
    var o = {hour: "2-digit", minute: "2-digit", timeZone: "Europe/Paris"}; if (secs) o.second = "2-digit";
    return new Date(ms).toLocaleTimeString("en-GB", o);
  }
  function coins() { try { return localStorage.getItem("oi-preview-coins") || "BTC, ETH, SOL, AVAX"; } catch (e) { return "BTC, ETH, SOL, AVAX"; } }
  el("oiback").href = v === "draft" ? "watchlist/edit/?id=" + id : "watchlist/" + id + "/v" + v + "/";
  el("oicoins").value = coins();
  function count(r) { var n = 0; r.verdicts.forEach(function (x) { n += x.state === "pass"; }); return n; }
  function failing(r) { return r.verdicts.filter(function (x) { return x.state !== "pass" && x.state !== "off"; }).map(function (x) { return x.label; }); }
  function summary(r) {
    var u = r.verdicts[0], n = r.verdicts.length, und = r.verdicts.filter(function (x) { return x.state === "undecidable"; }).length;
    var why = r.selected ? (r.plan_rows ? (r.plan_rows[0][0] === "No plan" ? "no plan: " + r.plan_rows[0][2] : "plan · maximum buy price " + r.plan_rows[1][1]) : "")
      : failing(r).join(" · ");
    return '<div class="srow' + (S.open === r.coin ? " open" : "") + '" tabindex="0" data-c="' + esc(r.coin) + '"><div class="mid"><b>' + esc(r.coin) +
      '</b><div class="sub">' + esc(u.shown) + " Vol · " + count(r) + " of " + n + " pass" + (und ? " · " + und + " undecidable" : "") +
      '</div><div class="sub">' + esc(why) + '</div></div><span class="pill' + (r.selected ? "" : " no") + '">' +
      (r.selected ? "Selected" : "Not selected") + "</span></div>";
  }
  function compare(j) {
    var rs = j.instruments.filter(function (r) { return r.base; }); if (!rs.length) return "";
    var parts = rs.map(function (r) { return r.coin + (r.base.selected ? " selected" : " not (" + r.base.first + ")"); });
    var moved = rs.filter(function (r) { return r.base.selected !== r.selected; }).map(function (r) { return r.coin; });
    var who = j.of.draft ? "The draft" : "v" + j.of.version;
    return '<p class="meta">Under v' + j.of.base_version + " at the same instant: " + esc(parts.join(", ")) + ". " +
      (moved.length ? who + " changes the verdict of " + esc(moved.join(", ")) + "." : who + " changes no verdict.") + "</p>";
  }
  function detail(r, j) {
    var sym = {pass: "✓", fail: "✗", undecidable: "?"}, out = '<div class="sgroup">' + (r.selected ? "Selected" : "Not selected") +
      " · " + esc(r.coin) + '</div><p class="meta">Hyperliquid perp' + (r.mark ? " · $" + esc(r.mark) + " at " + at(j.instants.read, true) : "") +
      " · criteria " + count(r) + " of " + r.verdicts.length + " pass</p>";
    r.verdicts.forEach(function (x) {
      out += '<div class="vrow"><span class="st ' + x.state + '">' + sym[x.state] + "</span><span>" + esc(x.label) +
        '<span class="at">' + esc(x.where) + (x.at_ms ? " " + at(x.at_ms, x.where === "read") : "") + '</span></span><span class="val">' +
        esc(x.state === "undecidable" && x.value == null ? "unknown" : x.shown) + "</span>" + (x.reason ? '<span class="rsn">' + esc(x.reason) + (x.state === "undecidable" ? ". Unknown is not a pass." : "") + "</span>" : "") + "</div>";
      if (x.story) { out += told(x.story); }
    });
    if (r.plan_rows) {
      out += '<div class="sgroup">Plan the template would issue · risk of ' + (j.of.draft ? "the draft" : "v" + j.of.version) + "</div>";
      r.plan_rows.forEach(function (p) { out += '<div class="prow"><b>' + esc(p[0]) + '</b><span class="fig">' + esc(p[1]) +
        '</span><span class="sub">' + esc(p[2]) + "</span></div>"; });
      out += '<p class="meta">' + esc(j.capital_line) + "</p>";
    }
    return out;
  }
  function told(s) {                           // a divergence told: its pivots, indicators and alert
    var out = '<div class="sgroup">' + esc(s.state) + " · " + esc(s.why) + "</div>";
    s.rows.forEach(function (p) { out += '<div class="trow"><b>' + esc(p[0]) + '</b><span class="fig">' + esc(p[1]) +
      '</span><span class="sub">' + esc(p[2]) + "</span></div>"; });
    if (s.message) { out += '<p class="meta">Message the alert would carry — not sent, no button:</p><p class="msg">' +
      esc(s.message).replace(/\n/g, "<br>") + "</p>"; }
    return out;
  }
  function render() {
    var j = S.out, i = j.instants;
    el("oihead").textContent = j.of.draft ? "Preview · draft from v" + j.of.from_version : "Preview · v" + j.of.version +
      (j.of.base_version ? " against v" + j.of.base_version : "");
    if (j.of.draft && !j.of.from_version) { el("oihead").textContent = "Preview · new draft"; }
    el("oidata").innerHTML = '<p class="meta">Data used · 4h candles closed ' + at(i.four_hours) + " Paris · Daily closed " +
      at(i.daily) + " Paris · Hyperliquid read " + at(i.read, true) + " Paris · open interest 72 h before from the 5-minute capture. " +
      (j.cvd ? "CVD: " + esc(j.cvd) + ". " : "") + esc(j.say) + "</p>";
    el("oirows").innerHTML = j.instruments.map(summary).join("") + compare(j);
    var r = j.instruments.filter(function (x) { return x.coin === S.open; })[0];
    el("oidetail").innerHTML = r ? detail(r, j) : "";
    Array.prototype.forEach.call(document.querySelectorAll(".srow"), function (x) {
      x.onclick = function () { S.open = S.open === x.dataset.c ? null : x.dataset.c; render(); }; });
  }
  function run() {
    var list = el("oicoins").value.split(/[\s,]+/).filter(Boolean).map(function (c) { return c.indexOf(":") > 0 ? c : c.toUpperCase(); });
    try { localStorage.setItem("oi-preview-coins", list.join(", ")); } catch (e) {}
    el("oisay").textContent = "Reading " + list.length + " instrument" + (list.length === 1 ? "" : "s") + "…";
    var body = {id: id, coins: list}; if (v === "draft") { body.draft = true; } else { body.version = +v; if (vb) { body.base = +vb; } }
    fetch("/api/strategies/preview", {method: "POST", headers: {"Content-Type": "application/json", "X-OI-Decide": "1"},
      body: JSON.stringify(body)}).then(function (r) { return r.json().then(function (j) { return [r.status, j]; }); }).then(function (r) {
      if (r[0] !== 200) { el("oisay").textContent = r[1].say || "No preview."; return; }
      el("oisay").textContent = ""; S.out = r[1];
      var first = S.out.instruments.filter(function (x) { return x.selected; })[0] || S.out.instruments[0];
      S.open = first ? first.coin : null; render();
    }).catch(function () { el("oisay").textContent = "The strategy editor is not running."; });
  }
  el("oirun").onclick = run;
  el("oicoins").onkeydown = function (ev) { if (ev.key === "Enter") run(); };
  run();
})();
"""


def preview_page() -> str:
    """The preview's page, one for every strategy: ?id=<strategy>&v=draft|<version>."""
    body = (pages.CSS + edit_page.CSS + CSS + f'<a class="backbtn" id="oiback" href="watchlist/library/" aria-label="Back">{market.BACK}</a>'
            '<div class="vhead"><span class="pill" id="oihead">Preview</span><h1>On real instruments</h1></div>'
            '<div class="panel"><label for="oicoins">Up to ten instruments, the last closes</label>'
            '<input id="oicoins" autocapitalize="characters"><div class="btns" style="margin:12px 0 0">'
            '<button class="primary" id="oirun">Preview</button></div></div><p class="say" id="oisay"></p>'
            '<div id="oidata"></div><div id="oirows"></div><div id="oidetail"></div>'
            f'<script>{SCRIPT}</script>')
    from .builder_page import STILL
    return ui.shell("Preview", "Portfolio", STILL + body, tabs=False)
