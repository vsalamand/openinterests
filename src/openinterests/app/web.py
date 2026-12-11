"""THE MOMENTUM DASHBOARD — the AAVE journey validated by Vincent (2026-10-04).

One rule per screen: the chart first wherever a decision is taken, the trade
replacing the plan once filled, the same numbers as the Telegram card.

- The plan's page (`plan_page`): the 4h chart at the top; before the trade,
  the card's own lines (price, entry ≤ the buy limit, stop, Target, the
  plan's RR, size, risk); once filled, the price now, the result in R and $,
  the fill's RR, then entry, stop, Target, risk and the next step (+2R).
  Structure, criteria, levels, the order and the reference are folded.
- The Scan (`scan_plan_row`, `watchlist`): each plan with a small chart and
  its live state; the instruments in a Daily trend without a pause yet.
- Positions and Performance (`positions_body`, `performance_body`): the
  Momentum positions held on Testnet, live; the trades taken and the plans'
  reference outcomes, side by side, never summed.

Testnet positions are priced at Testnet's own mark (`testnet_marks`, one
public read per render); a plan not yet traded at the price its card shows.
"""
from __future__ import annotations

import json
import urllib.request
from decimal import ROUND_HALF_UP, Decimal

from openinterests.app import dashboard

from openinterests.market import chart
from openinterests.ideas import targets
from openinterests.app import ui
from openinterests.notify import momentum_texts as tg


def _said() -> str:
    """« Testnet » or « Mainnet »: the circuit's network, as the pages and the messages say it (Mainnet readiness
    plan, M1)."""
    from openinterests.execution import network
    return network.label(network.current())


def _shown() -> "str | None":
    """« Testnet » on Testnet, None on Mainnet: Mainnet is never named (Vincent, 2026-10-19)."""
    from openinterests.execution import network
    return network.shown()


def _where() -> str:
    """Where an order goes, in a sentence: « Testnet », or « Hyperliquid » on Mainnet."""
    from openinterests.execution import network
    return network.where()


def _pre() -> str:
    """« Testnet » before a noun on Testnet, nothing on Mainnet."""
    from openinterests.execution import network
    return network.prefix()

D = Decimal
#: The small chart of a row: about five days of 4h closes.
SPARK = 30


def h(x) -> str:
    return dashboard.h(str(x))


def testnet_marks(*, timeout=5, dexes=("xyz",)) -> dict:
    """{coin: mark} from the circuit's network's public mids (Mainnet readiness plan, M1) — the main dex and the
    builder-deployed ones named (« xyz:BRENTOIL ») — or {} when unreadable: a
    position then shows « price unavailable », never an old price."""
    out = {}
    for dex in (None, *dexes):
        try:
            body = {"type": "allMids", **({"dex": dex} if dex else {})}
            from openinterests.app.market_page import circuit_info
            req = urllib.request.Request(circuit_info(), data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                out.update({k: D(v) for k, v in json.loads(r.read()).items()})
        except Exception:                               # noqa: BLE001
            continue
    return out


# -- one position -----------------------------------------------------------------------

def number_of(f) -> int:
    """The plan's number, as Telegram says it (#3); the rank before any proposal."""
    return (f.get("approval") or {}).get("number") or f["rank"]


def position(f, mark=None) -> "dict | None":
    """A filled Momentum trade: its fill, size, stop, Target, the risk taken,
    the fill's RR and +2R, and — given the mark — its result now."""
    d = f["execution"].get("declared")
    if not d or not f.get("target"):
        return None
    entry, size, stop = D(d["entry_price"]), D(d["size"]), D(f["initial_stop"])
    #: BOTH SIDES (2026-10-12): a short gains as the price falls; its risk is above its entry
    sign = -1 if f.get("direction") == "short" else 1
    risk = size * abs(entry - stop)
    out = {"entry": entry, "size": size, "stop": stop, "target": D(f["target"]["price"]),
           "risk": risk, "rr": targets.plan_rr(f)["rr"], "plus_2r": entry + 2 * (entry - stop),
           "at": d["at"], "mark": mark, "pnl": None, "r": None, "sign": sign}
    if mark is not None and risk > 0:
        out["pnl"] = (D(mark) - entry) * size * sign
        out["r"] = (out["pnl"] / risk).quantize(D("0.1"), rounding=ROUND_HALF_UP)
    return out


def _money(x) -> str:
    x = D(x).quantize(D("0.01"), rounding=ROUND_HALF_UP)
    return f'{"+" if x > 0 else "−" if x < 0 else ""}${abs(x):,.2f}'


def _r(x) -> str:
    return f'{"+" if x > 0 else "−" if x < 0 else ""}{abs(x)}R'


def _pct(x) -> str:
    return f'{"+" if x > 0 else "−" if x < 0 else ""}{abs(x)}%'


def _cls(x) -> str:
    return "pos" if x is not None and x > 0 else "neg" if x is not None and x < 0 else "neu"


def open_trade(f) -> bool:
    return f["status"] == "active" and f["execution"]["state"] == "declared"


def state(f) -> tuple:
    """(pill class, words) of a plan, as every screen names it."""
    w = f.get("entry_window") or {}
    if open_trade(f):
        return "go", "In position"
    if f["status"] == "closed":
        return "off", ("Withdrawn" if w.get("state") == "withdrawn" else "Ended")
    choice = f["decision"]["choice"]
    if choice == "pending":
        return "warn", "To approve"
    return "off", choice.capitalize()


def pill(f) -> str:
    kind, words = state(f)
    return f'<span class="pill {kind}">{h(words)}</span>'


# -- the small chart of a row --------------------------------------------------------------

def spark(f, candles) -> str:
    """Five days of 4h closes as a line, with the stop, the entry and the
    Target — no axis, no label: the shape at a glance."""
    closes = [D(k["c"]) for k in candles[-SPARK:]]
    if len(closes) < 2:
        return '<div class="spark"></div>'
    p = position(f)
    entry = p["entry"] if p else D(f["execution"]["suggested"]["entry_price"])
    stop, target = D(f["initial_stop"]), D(f["target"]["price"])
    lo, hi = min(closes + [stop]), max(closes + [target])
    w, ht = 120.0, 56.0

    def y(v):
        return round(ht - 3 - float((v - lo) / (hi - lo)) * (ht - 6), 1) if hi > lo else ht / 2
    step = w / (len(closes) - 1)
    pts = " ".join(f"{round(i * step, 1)},{y(v)}" for i, v in enumerate(closes))
    line = lambda v, c: f'<line x1="0" x2="{w:g}" y1="{y(v)}" y2="{y(v)}" stroke="{c}" stroke-width="1"/>'
    return (f'<svg class="spark" viewBox="0 0 {w:g} {ht:g}" preserveAspectRatio="none" aria-hidden="true">'
            + line(target, "#4ADE80") + line(entry, "#58a6ff") + line(stop, "#FB7185")
            + f'<polyline points="{pts}" fill="none" stroke="#C8C8C4" stroke-width="1.3"/></svg>')


CSS = """<style>
.chartbox{height:300px;border-top:1px solid rgba(255,255,255,.09);border-bottom:1px solid rgba(255,255,255,.09)}
.chartnote{padding:6px 20px 0;font-size:12.5px;color:#9A9A96}
.tfbar{display:flex;gap:6px;padding:0 20px 10px}
.tfbar button{font:600 12px 'IBM Plex Sans',system-ui,sans-serif;letter-spacing:.04em;color:#9A9A96;background:#141417;border:1px solid rgba(255,255,255,.09);border-radius:6px;padding:5px 10px}
.tfbar button.on{color:#0A0A0B;background:#F2F2F0;border-color:#F2F2F0}.tfbar button.off{opacity:.4}
.lines{padding:12px 20px 4px;display:flex;flex-direction:column;gap:6px;font-size:16px;font-variant-numeric:tabular-nums}
.lines b{font-weight:600}
.trio{display:grid;grid-template-columns:repeat(3,1fr);margin-top:14px;border-top:1px solid rgba(255,255,255,.09);border-bottom:1px solid rgba(255,255,255,.09)}
.trio div{padding:12px 20px;border-right:1px solid rgba(255,255,255,.09)}.trio div:last-child{border-right:0}
.trio b{display:block;font-size:22px;font-weight:600;font-variant-numeric:tabular-nums}
.trio span{font-size:13px;color:#9A9A96}
.next{margin:14px 20px;padding:12px 14px;border:1px solid rgba(255,255,255,.12);border-radius:10px;font-size:15px}
.spark{width:120px;height:56px;flex:none;border-radius:6px;background:#141417}
.prow{display:flex;gap:14px;align-items:center;padding:14px 20px;border-top:1px solid rgba(255,255,255,.09)}
.prow .w{flex:1;min-width:0}.prow .t{display:flex;justify-content:space-between;align-items:baseline;gap:8px}
.prow .t b{font-size:18px;font-weight:600}.prow .s{font-size:14px;color:#9A9A96;font-variant-numeric:tabular-nums}
.chips2{display:flex;flex-wrap:wrap;gap:8px;padding:4px 20px 14px}
.chips2 span{font-size:13px;font-weight:500;padding:4px 9px;border-radius:6px;background:#1B1B1F;color:#C8C8C4}
.decide{margin:14px 20px 6px;padding:14px;border:1px solid rgba(255,255,255,.14);border-radius:12px;background:#111114}
.decide h3{margin:0 0 6px;font-size:16px;font-weight:600}.decide p{margin:6px 0;font-size:14.5px;color:#C8C8C4}
.decide .why{color:#F0A93B}.decide .ok{color:#4ADE80}.decide .muted{color:#9A9A96;font-size:13px}
.decide .row2{display:flex;gap:10px;margin-top:12px}.decide button{flex:1;font:600 16px 'IBM Plex Sans',system-ui,sans-serif;padding:13px 10px;border-radius:10px;border:0}
.decide .go{background:#F2F2F0;color:#0A0A0B}.decide .no{background:#1B1B1F;color:#F2F2F0;border:1px solid rgba(255,255,255,.14)}
.decide button:disabled{opacity:.35}.decide.busy{pointer-events:none}.decide button.doing:disabled{opacity:1}
.decide .lines{padding:6px 0 0;font-size:15px}
.group{padding:22px 20px 8px;font-size:12px;letter-spacing:.1em;text-transform:uppercase;color:#9A9A96}
.track{position:relative;height:6px;border-radius:3px;margin:6px 20px 4px}
.track i{position:absolute;top:-4px;width:2px;height:14px}
.tl{display:flex;justify-content:space-between;padding:0 20px 14px;font-size:13px;color:#9A9A96;font-variant-numeric:tabular-nums}
</style>"""


# -- the plan's page ---------------------------------------------------------------------

def _chart_block(f, candles, *, now_ms) -> str:
    if not candles:
        return '<p class="note">The 4h chart appears with the next detection.</p>'
    mode = "post" if f["execution"].get("declared") else "pre"
    p = chart.payload(f, candles, mode=mode, until_ms=now_ms if mode == "pre" else None)
    last = p["bars"][-1]["time"] * 1000 + chart.H4_MS if p["bars"] else None
    from .pages import paris
    note = (f'4H · Hyperliquid candles closed by {h(paris(last))} · other timeframes read live · TradingView Lightweight Charts'
            if last else "4h · Hyperliquid candles · TradingView Lightweight Charts")
    return (chart.switch_bar("oitf") + '<div class="chartbox" id="oichart"></div>'
            + chart.web_script("oichart", "oitf", p) + f'<p class="chartnote">{note}</p>')


def _decision_lines(f, mark, now_ms, network=None) -> list:
    """Before the trade: the card's own lines."""
    n = tg.numbers(f, price=None if mark is None else (mark, now_ms))
    return tg.trade_lines(f, n, network=network)


def _trade_block(f, p) -> list:
    from .pages import _px, at, paris
    coin = f["instrument"]
    price = "unavailable" if p["mark"] is None else _px(f, p["mark"])
    trio = (f'<div class="trio"><div><b>{h(price)}</b><span>{_pre()}price</span></div>'
            f'<div><b class="{_cls(p["r"])}">{h(_r(p["r"]) if p["r"] is not None else "—")}</b>'
            f'<span>{h(_money(p["pnl"]) if p["pnl"] is not None else "result unavailable")}</span></div>'
            f'<div><b>{h(p["rr"])}</b><span>RR from the fill</span></div></div>')
    stop_pct = _pct(((p["stop"] - p["entry"]) / p["entry"] * 100).quantize(D("0.1")))
    t = f["target"]
    #: THE SHARE OF THE ALLOCATED CAPITAL (swing product mandate, lot 4): the base the risk was taken on
    from openinterests.app.market_page import _base
    base = _base(f)
    lines = [trio, '<div class="lines">',
             f'<div>Entry <b>{h(_px(f, p["entry"]))}</b> · filled {h(at(p["at"]))} · '
             f'{h(tg.qty_text(p["size"]))} {h(coin)} · ${(p["entry"] * p["size"]).quantize(D(1)):,}</div>',
             f'<div>Stop loss <b>{h(_px(f, p["stop"]))}</b> · {stop_pct} · resting on the exchange</div>',
             f'<div>Target <b>{h(_px(f, p["target"]))}</b> · {h(t["kind"])} · sell all</div>',
             f'<div>Risk <b>{h(_money(-p["risk"]))}</b> · '
             + (f'{(p["risk"] / base * 100).quantize(D("0.01"))}% of ${base:,.0f} ' if base else "")
             + 'at the stop</div>', '</div>']
    #: NO TRAILING STOP (Vincent, 2026-10-07): the Target or the stop ends the trade
    return lines


#: THE DECISION PANEL (Vincent, 2026-10-04): Approve, Confirm and Reject on the
#: page, the same decision as the Telegram card. Every state answers the
#: questions one asks before pressing: can I decide here, what will it send,
#: what do I risk, is the price still right, did it work, did I already decide
#: on Telegram, why not, can I undo.
DECIDE_JS = r"""
(function () {
  var el = document.getElementById("oidecide"); if (!el) return;
  var plan = el.dataset.plan, polls = 0;
  function esc(t) { var d = document.createElement("div"); d.textContent = t || ""; return d.innerHTML; }
  function buttons(a, b) {
    return '<div class="row2">' + (a ? '<button class="go" data-g="' + a[0] + '"' + (a[2] ? " disabled" : "") + '>' + a[1] + '</button>' : "")
      + (b ? '<button class="no" data-g="' + b[0] + '">' + b[1] + '</button>' : "") + "</div>";
  }
  //: SHOWN = SENT, IN PLACE (Vincent, 2026-10-12): the block's rows are the order's figures — the size rule's
  //: now, then the ones shown at Approve and sent at Confirm; the chart's Entry line follows them; after
  //: Confirm, Order · Stop · Target as Testnet holds them; then the position's block, in place — no reload.
  //: THE TRADE BLOCK: a Momentum plan's (.held), or every strategy's v6 trade card (.tb) — NIL, 2026-10-16: the swap
  //: looked for the former only, and the v6 card never became the position's
  var block = el.closest(".held, .tb"), timer = null, shownAt = null, reloaded = false;
  //: ONE PENDING READ AT A TIME, never stopped (review 2026-10-12: a cap left an open page on « Sending… »)
  function later(ms) { clearTimeout(timer); timer = setTimeout(load, ms); }
  //: A CLOSED POSITION'S PAGE IS RENDERED A MINUTE LATER: one reload then, never a periodic one
  function once() { if (!reloaded) { reloaded = true; setTimeout(function () { location.reload(); }, 60000); } }
  function rows(s) {
    shownAt = s.quote ? s.quote.id : null;
    //: THE TRADE CARD SHOWS ONE QUOTE'S FIGURES TOGETHER while one is in progress (Vincent, 2026-10-15): its Entry, stop,
    //: risk, size and value in the rows marked data-q — every strategy's page; the leverage comes with `s.lev`
    var tb = el.closest(".tb");
    if (tb && s.card) Object.keys(s.card).forEach(function (k) {
      var e = tb.querySelector('[data-q="' + k + '"]'); if (e && e.textContent !== s.card[k]) e.textContent = s.card[k];
      //: A FIGURE THE DESK GIVES EMPTY HAS NO ROW (At the stops after with no other stop resting: it would repeat Risk)
      if (e && e.closest(".hr")) e.closest(".hr").style.display = s.card[k] === "" ? "none" : "";   //: a flex row ignores `hidden`
      if (e && e.classList.contains("oi-sk")) { e.classList.remove("oi-sk"); e.removeAttribute("aria-busy"); } });
    var r = block && block.querySelector("[data-rows]");
    if (r && s.rows && r.innerHTML !== s.rows) r.innerHTML = s.rows;
    //: THE LEVERAGE ONLY WHEN TRUE (2026-10-13): the side alone, then the quote's isolated leverage
    var g = block && block.querySelector(".ph .tag");
    if (g && s.side && g.textContent !== s.side) g.textContent = s.side;
    if (s.limit && window.oiHeldLine) window.oiHeldLine("Entry", +s.limit);
  }
  function steps(st) {
    if (!st) return '<div class="hrs steps"><div class="hr"><span>Order</span><b class="wait">Sending…</b></div>'
      + '<div class="hr"><span>Stop</span><b class="no">—</b></div><div class="hr"><span>Target</span><b class="no">—</b></div></div>';
    var row = function (k, v) { return '<div class="hr"><span>' + k + '</span><b class="' + v[0] + '">' + esc(v[1]) + "</b></div>"; };
    return '<div class="hrs steps">' + row("Order", st.order) + row("Stop", st.stop) + row("Target", st.target) + "</div>";
  }
  //: THE POSITION'S CARD under its own key (2026-10-16), and on a v6 page its status line « Open · #n »: what the
  //: position's page shows once rendered
  function swap(s) {
    var t = document.createElement("div"); t.innerHTML = s.position;
    var nb = t.firstElementChild, keep = block.querySelector(".bact"), slot = nb.querySelector(".bact");
    if (keep && slot) slot.replaceWith(keep);
    block.replaceWith(nb); block = nb;
    //: THE HEADER'S LINE, though the reason now sits under Approve (#987, 2026-10-16): the header says Open, and the
    //: reason's line leaves with the trade card — the position's page has none
    var box = st && (st.closest(".st") || document.querySelector(".dh .st")), why = st && st.closest(".ost");
    if (box && s.head) { box.innerHTML = s.head; if (why) why.remove(); st = null; }
    if (window.oiHeldLines && s.lines) window.oiHeldLines(s.lines);
  }
  //: THE DECISION HEADER'S STATUS (v6, Vincent 2026-10-13): the first blocking reason, in order — not a
  //: recommendation · not listed on Testnet · the page's own (window passed, stale data) · the desk's (margin…) —
  //: else nothing (Vincent, 2026-10-19); the trade card's leverage from the margin rule. A page without it keeps its line.
  //: ALWAYS THE DESK'S ANSWER (Vincent, 2026-10-14): closed, not proposed, not executed and an unreachable desk
  //: say their reason in the desk's words — the page's own never over a close the desk announces — and the three
  //: labels he validated: « Declined », « New figures · confirm again », « Sending… »,
  //: « New proposal · waiting ».
  var st = document.getElementById("oistatus"), fresh = null;
  function said(t) {
    t = (t || "").replace(/\.$/, ""); var i = t.indexOf(": ");
    if (i >= 0) t = t.slice(i + 2);
    return t.charAt(0).toLowerCase() + t.slice(1);
  }
  function line(text, ok) { if (st) { st.textContent = text; st.className = ok ? "ok" : "no"; st.removeAttribute("aria-busy"); } }
  function status(s) {
    //: THE LEVERAGE WAITED AS A SKELETON (2026-10-14): the desk's, or « — » when it answers none
    document.querySelectorAll("[data-lev]").forEach(function (e) {
      if (s && s.lev) { e.textContent = s.lev + "\u00d7 isolated"; e.classList.remove("oi-sk"); e.removeAttribute("aria-busy"); }
      else if (e.classList.contains("oi-sk")) { e.classList.remove("oi-sk"); e.removeAttribute("aria-busy"); e.textContent = "\u2014"; } });
    //: A FIGURE THE DESK DID NOT GIVE ENDS ITS WAIT the same way: « — », never a skeleton left
    document.querySelectorAll(".tb [data-q].oi-sk").forEach(function (e) {
      if (!s || !s.card || !(e.dataset.q in s.card)) { e.classList.remove("oi-sk"); e.removeAttribute("aria-busy"); e.textContent = "\u2014"; } });
    if (!st) return false;
    if (!s) { line("Not takeable · decisions here are unavailable now"); return true; }
    //: FILLED, NOTHING TO DECIDE (2026-10-16): no reason of the page's own nor of the desk's — the position's status
    //: line comes with its card (`swap`)
    if (s.panel === "filled") return false;
    var why = null, own = st.dataset.block || "";
    if (s.panel === "closed" || s.panel === "not_executed") why = said(s.say);
    else if (s.panel === "not_proposed") why = "not proposed yet";
    else if (s.panel === "rejected") { line("Declined"); return true; }
    else if (s.panel === "recommendation" && s.short && s.short !== "Not listed on Testnet") why = s.short.charAt(0).toLowerCase() + s.short.slice(1);
    else if (own) why = own;
    else if (s.panel === "recommendation") why = "not listed on Testnet";
    else if (s.block) why = s.block;
    if (why) { line("Not takeable · " + why); return true; }
    //: NO PHRASE UNDER A BUTTON THAT SAYS WHAT IT DOES (Vincent, 2026-10-19): Approve and Confirm stand alone; only new
    //: figures at Confirm are said — what was approved changed
    if (s.panel === "confirming") {
      line(fresh && s.quote && s.quote.id === fresh ? "New figures · confirm again" : "", true);
    } else if (s.panel === "to_decide") { line("", true); }
    //: Vincent, 2026-10-14 (« oui c'est tout bon »): the order being sent after Confirm, a new proposal in progress
    else if (s.panel === "approved") { line("Sending…", true); }
    else if (s.panel === "reopening") { line("New proposal · waiting", true); }
    else { line(""); }
    return false;
  }
  var last = null;
  function draw(s, say, bad) {
    var html = "";
    last = s;
    if (!s || (s.panel !== "to_decide" && s.panel !== "confirming" && s.panel !== "recommendation")) status(s);
    if (!s) { html = '<p class="why">' + esc(say) + "</p>"; }
    else if (s.panel === "filled" && !document.querySelector('[data-kind="held"]')) {
      if (s.position && block) { swap(s); return draw(s, say, bad); }
      if (s.position) { once(); }
      html = steps(s.steps); later(1500);
    }
    else if (s.panel === "none" || (s.panel === "filled" && !s.close)) {
      el.hidden = true; if (s.panel === "filled") { once(); } return; }
    else if (s.panel === "filled") { html = closing(s); }
    else if (s.panel === "to_decide" || s.panel === "confirming") {
      rows(s);
      //: IN THE TRADE BLOCK, APPROVE THEN CONFIRM — no Reject, no sentence (Vincent, 2026-10-06):
      //: a plan not confirmed sends nothing.
      var off = status(s) || !!s.refusal;
      html = (s.refusal && !st ? '<p class="why">⛔ ' + esc(s.refusal) + "</p>" : "")
        + (s.panel === "to_decide" ? buttons(["approve", "Review order", off]) : buttons(["confirm", "Place order", off]));
      later(5000);
    } else if (s.panel === "approved") {
      rows(s); html = steps(s.steps); later(1500);
    } else if (s.panel === "rejected") { html = "<h3>Rejected</h3><p>No order. Decided here or on Telegram.</p>" + again(s); }
    else if (s.panel === "not_executed") { html = "<h3>Not executed</h3><p>" + esc(s.say) + "</p>" + again(s); }
    else if (s.panel === "reopening") {
      html = "<h3>Proposing it again…</h3><p>A new card under a new number, within a minute; Approve and Confirm decide it.</p>";
      later(5000);
    }
    //: NO ORDER CAN LEAVE: the reason in one line beside Approve, unmistakably off (Vincent, 2026-10-13)
    else if (s.panel === "recommendation") { status(s); html = (st ? "" : '<p class="why">⛔ ' + esc(s.short || s.say) + "</p>") + buttons(["approve", "Review order", true]); }
    else { html = "<h3>No decision here</h3><p>" + esc(s.say) + "</p>"; }
    //: NO SENTENCE WHEN ALL WENT WELL (Vincent, 2026-10-09 and 2026-10-12): a press's answer shows only when refused
    if (say && bad) html += '<p class="why">' + esc(say) + "</p>";
    el.innerHTML = html;
    el.querySelectorAll("button[data-g]").forEach(function (b) { b.addEventListener("click", function () {
      var v = b.dataset.v || (b.dataset.in ? (document.getElementById("oimv") || {}).value : undefined);
      if (b.dataset.g.indexOf("move_") === 0 || b.dataset.g === "reduce") asking = null;
      press(b.dataset.g, v); }); });
    el.querySelectorAll("button[data-m]").forEach(function (b) { b.addEventListener("click", function () {
      asking = b.dataset.m; draw(last); }); });
  }
  // DECIDING AGAIN (2026-10-05): a plan rejected or never executed, still valid.
  function again(s) {
    if (s.again) {
      return (s.again_said ? '<p class="why">' + esc(s.again_said) + "</p>" : "")
        + '<div class="row2"><button class="go" data-g="again">Propose again</button></div>';
    }
    return s.again_why ? '<p class="muted">Cannot be proposed again: ' + esc(s.again_why) + ".</p>" : "";
  }
  // CLOSE POSITION (2026-10-05): two presses; « Closed » only once the trader read it flat.
  //: THE GESTURES ON THE POSITION (swing trader experience mandate, lot 4): Move stop, Move Target, Reduce, beside Close;
  //: a sheet shows the figures « after » before Confirm — the trader checks them again before anything is sent
  var asking = null;
  function hrs(rows) {
    return '<div class="hrs mvs">' + rows.map(function (r) { return '<div class="hr"><span>' + esc(r[0]) + '</span><b class="'
      + esc(r[2]) + '">' + esc(r[1]) + "</b></div>"; }).join("") + "</div>";
  }
  function sheet(m) {
    return hrs(m.rows) + (m.refused ? '<p class="why">' + esc(m.refused) + "</p>" : "")
      + '<div class="row2"><button class="go" data-g="move_confirm"' + (m.refused ? " disabled" : "") + '>Confirm</button>'
      + '<button class="no" data-g="move_keep">Keep</button></div>';
  }
  function ask(kind, s) {
    if (kind === "reduce") return '<div class="row3">' + ["0.25", "0.5", "0.75"].map(function (q) {
      return '<button class="mv" data-g="reduce" data-v="' + q + '">' + (q * 100) + "%</button>"; }).join("") + "</div>";
    return '<div class="mvin"><input type="number" step="any" inputmode="decimal" id="oimv" aria-label="'
      + (kind === "stop" ? "New stop" : "New Target") + '"><button class="go" data-g="' + (kind === "stop" ? "move_stop" : "move_target")
      + '" data-in="1">Review</button></div>';
  }
  function closing(s) {
    var c = s.close;
    //: A CONFIRMATION SHOWS THE GESTURE ALONE (review, 2026-10-18): the card's rows step aside — its alerts stay —,
    //: and come back after Confirm or Keep
    if (block) block.classList.toggle("focus", !!(s.move && (c === "open" || c === "stalled")) || c === "confirming");
    if (s.move && (c === "open" || c === "stalled")) { later(10000); return sheet(s.move); }
    if (c === "open" || c === "stalled") {
      //: NO SENTENCE ABOVE THE BUTTON (Vincent, 2026-10-06): what a close does is said
      //: where it is decided, at Confirm close.
      later(10000);                                     //: the stop or the Target may close it: read it
      return (c === "stalled" ? '<p class="why">' + esc(s.say) + "</p>" : "")
        + (asking ? ask(asking, s) : '<div class="row3"><button class="mv" data-m="stop">Move stop</button>'
           + '<button class="mv" data-m="target">Move Target</button><button class="mv" data-m="reduce">Reduce</button></div>')
        + '<div class="row2"><button class="cl" data-g="close">Close position</button></div>';
    }
    if (c === "confirming") {
      //: WHAT IS CLOSED, THEN ITS EXPLICIT CONFIRM — no sentence (Vincent, 2026-10-18)
      return hrs(s.close_rows || [["Close", "Size not read", "amb"]])
        + '<div class="row2"><button class="cl" data-g="close_confirm">Confirm close</button><button class="no" data-g="close_keep">Keep</button></div>';
    }
    if (c === "closed") { once(); return "<h3" + (s.say === "Closed · by you" ? ' class="ok"' : "") + ">" + esc(s.say) + "</h3>"; }
    later(3000);
    return "<h3>" + esc(s.say) + "</h3>";
  }
  function load() {
    fetch("/api/state?plan=" + encodeURIComponent(plan), {credentials: "same-origin"})
      .then(function (r) { return r.json(); }).then(function (s) { draw(s); })
      .catch(function () { draw(null, "Decisions here are unavailable now — Telegram still works."); });
  }
  // AT ONCE, BEFORE THE ANSWER (Vincent, 2026-10-06): the button pressed says what is
  // happening and every button waits; the answer then redraws the panel.
  var DOING = {approve: "Approving…", confirm: "Sending the order…", reject: "Rejecting…",
               again: "Proposing again…", close: "Close position…", close_confirm: "Closing…",
               close_keep: "Keeping…", move_stop: "Reading…", move_target: "Reading…", reduce: "Reading…",
               move_confirm: "Asking…", move_keep: "Keeping…"};
  function press(g, value) {
    var sent = shownAt;
    el.querySelectorAll("button[data-g]").forEach(function (b) {
      b.disabled = true;
      if (b.dataset.g === g) { b.textContent = DOING[g] || "…"; b.classList.add("doing"); }
    });
    el.classList.add("busy");
    fetch("/api/" + g, {method: "POST", credentials: "same-origin",
      headers: {"Content-Type": "application/json", "X-OI-Decide": "1"},
      body: JSON.stringify({plan: plan, quote_at: shownAt, value: value})})
      .then(function (r) { return r.json(); })
      .then(function (j) {
        el.classList.remove("busy");
        //: NEW FIGURES AT CONFIRM: the desk shows others than those the page confirmed
        if (g === "confirm" && j.state && j.state.panel === "confirming" && j.state.quote && j.state.quote.id !== sent)
          fresh = j.state.quote.id;
        if (j.state) draw(j.state, j.say, !j.ok); else draw(null, j.say, true); })
      .catch(function () { el.classList.remove("busy"); draw(null, "Unreachable — nothing was decided. Telegram still works."); });
  }
  load();
})();
"""


#: MAINNET IS NEVER NAMED (Vincent, 2026-10-19, a global rule; his decision over the review's « Confirm · Mainnet »): the
#: buttons keep their validated words on both networks; the script's own « not listed on Testnet » says where the order
#: goes instead. Testnet's pages are Vincent's validated references, byte for byte: the script is rewritten off Testnet
#: only.
_OFF_TESTNET = (('s.short !== "Not listed on Testnet"', 's.short !== "Not listed on {where}"'),
                ('why = "not listed on Testnet";', 'why = "not listed on {where}";'))


#: A PREPARED ENTRY'S PANEL (Mainnet readiness plan, M3, lot P4): inserted into the decision script of a prepared
#: entry's page only — every other page's script stays as validated, byte for byte
_PREPARED_JS = (
    ("""    if (s.panel === "filled") return false;
""", """    //: A PREPARED ENTRY (M3, lot P4): its state is the header's, nothing under its button
    if (s.panel === "prepared") { line("", true); return false; }
"""),
    ("""      rows(s); html = steps(s.steps); later(1500);
""", """    } else if (s.panel === "prepared") {
      //: PREPARED · ORDER RESTING · PARTLY FILLED · CANCELLED (M3, lot P4): the header's state, the card's Order, Stop
      //: and Target as they stand, one button when it can be cancelled — « Cancel », alone
      rows(s);
      var hb = document.querySelector(".dh .st"); if (hb && s.head && hb.innerHTML !== s.head) hb.innerHTML = s.head;
      //: ITS LIMIT ON THE BOOK, SOLID (the four journeys' review, 2026-10-29): a price planned until the desk says so
      if (window.oiOnBook) window.oiOnBook(!!s.on_book);
      chevron(false);
      //: ENDED, SAID IN THE PAST AT ONCE (independent review, 2026-10-20): its condition no longer awaited, nothing
      //: left to invalidate — the minute's render says the same
      if (/>(Cancelled|Not sent)/.test(s.head || "") && s.condition)
        document.querySelectorAll(".ev.two .what").forEach(function (w) {
          if (w.textContent === "Invalid if") { w.textContent = "Condition";
            if (w.nextElementSibling) w.nextElementSibling.textContent = s.condition; } });
      html = s.cancel ? '<div class="row2"><button class="no" data-g="cancel">' + esc(s.cancel) + "</button></div>" : "";
      later(5000);
"""),
    #: THE ENTRY SHEET OF THE TRADE PAGE (M3, lot P4): before Approve, this trade's price within the plan — the
    #: gestures' grammar: a price, Review, its figures, then Use or Keep
    ("""        + (s.panel === "to_decide" ? buttons(["approve", "Review order", off]) : buttons(["confirm", "Place order", off]));
      later(5000);
""", """      //: THE SHEET REPLACES THE CARD WHILE IT IS OPEN (independent review, 2026-10-20): the change and its effects
      //: alone, as a gesture's confirmation — the card's rows step aside, then come back
      var sheetOpen = !!(s.entry_editable && asking === "entry");
      if (sheetOpen) html = entryAsk();
      if (block) block.classList.toggle("focus", sheetOpen);
      if (s.entry_editable) wireEntry();
      chevron(!!s.entry_editable);
"""),
    #: THE PLAN DRAWN AT THE PRICE APPLIED (independent review of 29cfa67c, 2026-10-21): the Entry line and the box
    ("""    if (s.limit && window.oiHeldLine) window.oiHeldLine("Entry", +s.limit);
""", """    if (s.plan_entry && window.oiPlanEntry) window.oiPlanEntry(+s.plan_entry);
"""),
    #: THE ACT, SAID ON ITS BUTTON (independent review, 2026-10-20): « Place order », « Prepare trade »
    ("""buttons(["confirm", "Place order", off])""", """buttons(["confirm", s.confirm_label || "Place order", off])""",
     "replace"),
    #: NO LEVERAGE BEFORE ITS FIGURES (independent review, 2026-10-20): its row hidden, never « — »
    ("""    //: A FIGURE THE DESK DID NOT GIVE ENDS ITS WAIT the same way: « — », never a skeleton left
""", """    document.querySelectorAll("[data-lev]").forEach(function (e) { var r = e.closest(".hr");
      if (r) r.style.display = s && s.lev ? "" : "none"; });
""", "before"),
    ("""  function load() {
""", """  var entrySheet = null;
  function entryAsk() {
    var cur = block && block.querySelector('[data-q="entry"]');
    if (entrySheet) return hrs(entrySheet.rows) + (entrySheet.refused ? '<p class="why">' + esc(entrySheet.refused) + "</p>" : "")
      + '<div class="row2"><button class="go" data-g="entry_use" data-v="' + esc(entrySheet.value) + '"'
      + (entrySheet.refused ? " disabled" : "") + '>Use</button><button class="no" data-m="">Keep</button></div>';
    return hrs([["Entry", cur ? cur.textContent : "", ""]])
      + '<div class="mvin"><input type="number" step="any" inputmode="decimal" id="oimv" aria-label="Entry">'
      + '<button class="go" data-g="entry_price" data-in="1">Review</button></div>'
      + '<div class="row2"><button class="no" data-m="">Keep</button></div>';
  }
  //: THE ENTRY ROW'S CHEVRON while its price can be set — never once it is decided
  function chevron(on) {
    var e = block && block.querySelector('[data-q="entry"]'), c = e && e.nextElementSibling;
    if (c) c.style.display = on ? "" : "none";
  }
  function wireEntry() {
    var e = block && block.querySelector('[data-q="entry"]'), r = e && e.closest(".hr");
    if (r && !r.dataset.sheet) { r.dataset.sheet = "1"; r.style.cursor = "pointer";
      r.addEventListener("click", function () { asking = asking === "entry" ? null : "entry"; entrySheet = null; draw(last); }); }
  }
""", "before"),
    #: A PART FILLED (M3, lot P4): the rest's cancel beside the position's gestures
    ("""        + '<div class="row2"><button class="cl" data-g="close">Close position</button></div>';
""", """        + (s.cancel ? '<div class="row2"><button class="no" data-g="cancel">' + esc(s.cancel) + "</button></div>" : "")
""", "before"),
    ("""      .then(function (j) {
        el.classList.remove("busy");
""", """        if (g === "entry_price") entrySheet = j.entry || null;
        if (g === "entry_use" && j.ok) { asking = null; entrySheet = null; }
"""),
)


def decide_js(where: str, prepared: bool = False) -> str:
    """The decision script as the circuit's network says it: Testnet's as validated, otherwise with `where`; a
    prepared entry's page with its panel (`_PREPARED_JS`)."""
    js = DECIDE_JS
    if prepared:
        for at, add, *place in _PREPARED_JS:
            assert js.count(at) == 1, at                    # the script moved: the insertion would silently miss it
            js = js.replace(at, add if place == ["replace"] else add + at if place == ["before"] else at + add)
    if where != "Testnet":
        for old, new in _OFF_TESTNET:
            assert js.count(old) == 1, old                  # a wording moved: the rewrite would silently miss it
            js = js.replace(old, new.replace("{where}", where))
    return js


#: THE ENTRY CHOSEN AT THE TRADE (Builder cadrage 42; Vincent, 2026-11-01): Market buy · Limit buy and the limit's menu,
#: drawn from the desk's answer at each read (`trade_view.entry_control`); a choice is written by the desk, which answers
#: the page's new state. « #limit » in the address (Telegram's « Define Entry ») opens it on Limit buy, its menu open.
ENTRY_JS = r"""
(function () {
  var opened = location.hash === "#limit", side = opened ? "limit" : null, last = null, send = null;
  function esc(t) { var d = document.createElement("div"); d.textContent = t || ""; return d.innerHTML; }
  function draw(s) {
    var tb = document.querySelector(".tb"); if (!tb) return;
    var bar = tb.querySelector("[data-entry-side]"), pick = tb.querySelector("[data-entry-pick]"),
        menu = tb.querySelector("[data-entry-menu]"), text = tb.querySelector('.ef [data-q="entry"]');
    if (!bar || !pick || !menu) return;
    var e = s && s.entry;
    //: APPROVED, THE ENTRY IS THE ONE CONFIRMED: the card's own words, nothing to choose any more
    if (!e) { bar.hidden = true; pick.hidden = true; menu.hidden = true; if (text) text.hidden = false; return; }
    bar.hidden = false;
    var lim = e.chosen !== "Market";
    if (lim) side = "limit"; else if (side === null) side = "market";
    bar.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.side === side)); });
    var cur = e.options.filter(function (o) { return o.name === e.chosen; })[0];
    pick.hidden = !lim; if (text) text.hidden = lim;
    if (lim && cur) pick.firstElementChild.textContent = cur.name + " · " + cur.text;
    //: THE CHART SAYS THE LIMIT CHOSEN AT ONCE (lot B3's review): its line named « Limit · Fib 50% » and drawn as a
    //: limit, the EMA it sits on traced (maquette j6); back at Market, the line's own name and no curve
    if (window.oiHeldName) window.oiHeldName("Entry", lim && cur ? "Limit · " + cur.name : null, lim && cur ? "limit" : null);
    if (window.oiEmaCurve) window.oiEmaCurve(lim && cur && cur.curve ? cur.curve : null);
    if (window.oiDock) window.oiDock();
    menu.innerHTML = e.options.map(function (o) {
      return '<div class="o' + (o.name === e.chosen ? " on" : "") + (o.why ? " off" : "") + '" role="option" data-n="'
        + esc(o.name) + '"' + (o.why ? ' aria-disabled="true"' : "") + "><span>" + esc(o.name)
        + (o.why ? "<small>" + esc(o.why) + "</small>" : "") + "</span>" + (o.why ? "" : "<em>RR " + esc(o.rr) + "</em>")
        + "<b>" + esc(o.text) + "</b></div>"; }).join("");
    menu.hidden = !(side === "limit" && opened);
    pick.setAttribute("aria-expanded", String(!menu.hidden));
    if (tb.dataset.entryWired) return;
    tb.dataset.entryWired = "1";
    bar.addEventListener("click", function (ev) {
      var b = ev.target.closest("button[data-side]"); if (!b || !last || !last.entry) return;
      side = b.dataset.side; opened = side === "limit";
      if (side === "market" && last.entry.chosen !== "Market") send("entry_choose", "Market"); else draw(last);
    });
    pick.addEventListener("click", function () { opened = !opened; draw(last); });
    menu.addEventListener("click", function (ev) {
      var o = ev.target.closest(".o"); if (!o || o.classList.contains("off")) return;
      opened = false; send("entry_choose", o.dataset.n);
    });
  }
  //: THE DECISION NEVER SCROLLED AWAY ON A PHONE (maquette j3s; Vincent, 2026-11-01: « le menu doit être sticky quand
  //: je scroll »): once the panel's button is out of view, a bar at the bottom repeats Market buy · Limit buy, the entry
  //: and that button — each press the page's own (the buttons above, the menu opened in place, the panel's button)
  var dk = null, away = false;
  function openMenu() {
    var tb = document.querySelector(".tb"), pick = tb && tb.querySelector("[data-entry-pick]");
    if (tb) tb.scrollIntoView({block: "start"});
    if (pick && !pick.hidden && pick.getAttribute("aria-expanded") !== "true") pick.click();
  }
  function dock() {
    var v6 = document.querySelector(".v6"), tb = document.querySelector(".tb"), panel = document.getElementById("oidecide");
    if (!v6 || !tb || !panel) return;
    if (!dk) {
      dk = document.createElement("div"); dk.className = "ddock"; dk.hidden = true; dk.setAttribute("data-dock", "");
      v6.appendChild(dk);
      dk.addEventListener("click", function (ev) {
        var b = ev.target.closest("button"); if (!b) return;
        if (b.dataset.side) {
          var real = tb.querySelector('[data-entry-side] [data-side="' + b.dataset.side + '"]'); if (real) real.click();
          if (b.dataset.side === "limit") openMenu();
        } else if (b.hasAttribute("data-dpick")) openMenu();
        else if (b.hasAttribute("data-dgo")) { var g = panel.querySelector(".row2 button.go"); if (g && !g.disabled) g.click(); }
      });
      if (window.IntersectionObserver) new IntersectionObserver(function (es) {
        es.forEach(function (e) { away = !e.isIntersecting; }); dock(); }).observe(panel);
      if (window.MutationObserver) new MutationObserver(function () { dock(); }).observe(panel, {childList: true, subtree: true});
    }
    var go = panel.querySelector(".row2 button.go"), bar = tb.querySelector("[data-entry-side]"),
        pick = tb.querySelector("[data-entry-pick]"), text = tb.querySelector('.ef [data-q="entry"]');
    if (!go) { dk.hidden = true; return; }
    var side = bar && !bar.hidden ? '<div class="dsd">' + [].slice.call(bar.querySelectorAll("button")).map(function (b) {
      return '<button type="button" data-side="' + b.dataset.side + '" aria-pressed="' + b.getAttribute("aria-pressed") + '">'
        + esc(b.textContent) + "</button>"; }).join("") + "</div>" : "";
    var lim = pick && !pick.hidden;
    var entry = lim ? '<button type="button" class="deb" data-dpick><span>' + esc(pick.firstElementChild.textContent)
                      + "</span><i>⌄</i></button>"
                    : '<span class="deb">' + esc(text ? text.textContent : "") + "</span>";
    var html = side + '<div class="drow">' + entry + '<button type="button" class="dgo" data-dgo' + (go.disabled ? " disabled" : "")
      + ">" + esc(go.textContent) + "</button></div>";
    if (dk.innerHTML !== html) dk.innerHTML = html;
    dk.hidden = !away;
  }
  window.oiDock = dock;
  window.oiEntry = function (s, press) { last = s; send = press; draw(s); };
})();
"""


#: THE CHOOSER'S HOOK IN THE DECISION SCRIPT: each answer of the desk draws the entry's buttons and menu
_CHOOSER_JS = (("""    shownAt = s.quote ? s.quote.id : null;
""", """    if (window.oiEntry) window.oiEntry(s, press);
"""),)


#: WATCHING'S PANEL (Builder cadrage 42, § 1): Dismiss alone, never Approve; dismissed, nothing more to do — added to the
#: script of a Watching page only, every validated page's script byte for byte as it was
_WATCHING_JS = (('''    } else if (s.panel === "rejected") {''',
                 '''    } else if (s.panel === "watching") { html = s.dismissed ? "" : buttons(null, ["dismiss", "Dismiss"]);
    } else if (s.panel === "rejected") {'''),)


def panel_js(where: str, *, prepared: bool, watch_only: bool, chooser: bool) -> str:
    """The decision panel's script for one page's case: every case's, listed by the pages' policy (`policy._static`)."""
    js = decide_js(where, prepared=prepared)
    if watch_only:
        for at, add in _WATCHING_JS:
            assert js.count(at) == 1, at                    # the script moved: the insertion would silently miss it
            js = js.replace(at, add)
    if chooser:
        for at, add in _CHOOSER_JS:
            assert js.count(at) == 1, at                    # the script moved: the insertion would silently miss it
            js = js.replace(at, at + add)
    return js


def decision_panel(f) -> str:
    """The panel's place on the page; its state is read live from the desk."""
    chooser = f.get("entry_options") is not None
    js = panel_js(_where(), prepared=bool(f.get("wait") or f.get("limit_order") or chooser),
                  watch_only=bool((f.get("wait") or {}).get("watch_only")), chooser=chooser)
    return (f'<div class="decide" id="oidecide" data-plan="{h(f["plan_id"])}">'
            #: THE PANEL WAITS AS A SKELETON (2026-10-14), no sentence: the desk's answer draws it
            f'<div class="oi-sk blk btn" aria-busy="true"></div></div>'
            + (f"<script>{ENTRY_JS}</script>" if chooser else "") + f"<script>{js}</script>")



def pair_page(rendered_ms: int) -> str:
    """The page the former /web link opens: nothing to sign in to any more."""
    from . import pages
    body = (pages.UI + '<div class="hero"><h1>Decide on the dashboard</h1></div>'
            '<p class="note">No sign-in is needed: every browser that opens the dashboard '
            #: MAINNET NEVER SHOWN (Vincent, 2026-11-22: « On n'affiche jamais "Mainnet" dans le produit »)
            + ('decides there. Testnet orders only.</p>' if _said() == "Testnet"
               else 'decides there.</p>')
            + f'<a class="back sec" href="{ui.MARKETS}">Positions ›</a><div class="tail"></div>')
    return pages.shell("Sign in", body, rendered_ms)


def plan_page(f, *, rendered_ms: int, candles=(), mark=None, network=None) -> str:
    """The rules-v3 plan's page, chart first (Vincent, 2026-10-04)."""
    from . import pages
    coin = f["instrument"]
    p = position(f, mark) if open_trade(f) or f["execution"].get("declared") else None
    body = [pages.UI, CSS, f'<a class="back sec" href="{ui.MARKETS}">‹ Markets</a>',
            f'<div class="state"><b>PLAN · #{number_of(f)}</b>{pill(f)}</div>',
            f'<div class="hero" style="padding-bottom:10px"><h1>{h(coin)} <span class="sec" '
            f'style="font-size:18px">LONG</span></h1></div>',
            _chart_block(f, list(candles), now_ms=rendered_ms)]
    if p is not None:
        body += _trade_block(f, p)
    else:
        body += ['<div class="lines">'] + [f'<div>{x}</div>' for x in
                                           _decision_lines(f, mark, rendered_ms, network)] + ['</div>']
        body.append(decision_panel(f))
        if not f.get("no_end"):                         # no duration (Builder cadrage 42, § 2)
            body.append(pages.kv("Valid until", pages.at(f["signal_expires_at"])))
    body.append(pages._fold("Why this plan", f'{len(f["filters"])} ✓',
                            "".join(pages._entry_rows(f)) + pages._criteria_rows(f)
                            + f'<p class="note">Read at {h(pages.at(f["scan_at"]))} from Hyperliquid · '
                              f'{h(pages.version_of(f))}.</p>'))
    body.append(pages._fold("Levels to the Target", "", "".join(pages._target_rows(f))
                            + pages._technical_levels(f)))
    if f.get("testnet_trade"):
        body.append(pages._fold("The order", "Testnet", "".join(pages._testnet_rows(f))))
    body.append(pages._row("fiche-" + f["plan_id"] + ".html",
                           '<span class="name">Plan\'s reference outcome</span>', "",
                           "followed apart, never added to your trade"))
    body.append('<div class="tail"></div>')
    return pages.shell(f"{coin} plan", "".join(body), rendered_ms)


# -- the Scan ------------------------------------------------------------------------------

def scan_plan_row(f, candles, mark=None) -> str:
    from .pages import _px
    p = position(f, mark) if f["execution"].get("declared") else None
    if p is not None:
        sub = f'RR {p["rr"]} from the fill' + (f' · {_r(p["r"])} now' if p["r"] is not None else "")
    else:
        rr = targets.plan_rr(f)["rr"]
        stop_pct = ((D(f["initial_stop"]) - D(f["execution"]["suggested"]["entry_price"]))
                    / D(f["execution"]["suggested"]["entry_price"]) * 100).quantize(D("0.1"))
        sub = f'RR {rr} · stop {_pct(stop_pct)}'
    sub2 = f'stop {_px(f, f["initial_stop"])} · Target {_px(f, f["target"]["price"])}'
    href = ui.page_href(f)
    tag = "a" if href else "div"
    return (f'<{tag} class="prow"' + (f' href="{h(href)}"' if href else "") + f'>{spark(f, list(candles))}'
            f'<div class="w"><div class="t"><b>{h(f["instrument"])}</b>{pill(f)}</div>'
            f'<div class="s">{h(sub)}</div><div class="s">{h(sub2)}</div></div></{tag}>')


def watchlist(record) -> str:
    coins = record.get("without_structure") or []
    if not coins:
        return ""
    names = "".join(f'<span>{h(c.split(":")[-1])}</span>' for c in coins)
    return (f'<div class="group">Watchlist · in Daily trend, no pause yet · {len(coins)}</div>'
            f'<div class="chips2">{names}</div>')


# -- Positions and Performance -----------------------------------------------------------

def positions_body(fiches, *, marks, candles_of) -> str:
    held = [f for f in fiches if open_trade(f)]
    head = (f'<div class="hero"><h1>{"Nothing open" if not held else "Positions"}</h1>'
            + (f'<div class="kpi"><span class="k">{len(held)} open{" · " + _shown() if _shown() else ""}</span></div>'
               if held else "") + '</div>')
    rows = []
    for f in sorted(held, key=lambda x: x["execution"]["declared"]["at"]):
        p = position(f, marks.get(f["instrument"]))
        rows.append(f'<a class="prow" href="{h(ui.page_href(f))}">{spark(f, candles_of(f))}'
                    f'<div class="w"><div class="t"><b>{h(f["instrument"])}</b>'
                    f'<b class="{_cls(p["r"])}">{h(_r(p["r"]) if p["r"] is not None else "—")}</b></div>'
                    f'<div class="s">{h(tg.qty_text(p["size"]))} at {h(p["entry"])}'
                    + (f' · {h(_money(p["pnl"]))}' if p["pnl"] is not None else " · price unavailable")
                    + f'</div><div class="s">RR {h(p["rr"])} · risk {h(_money(-p["risk"]))}</div>'
                    f'</div></a>')
        lo, hi = p["stop"], p["target"]
        where = lambda v: max(0.0, min(1.0, float((D(v) - lo) / (hi - lo))))
        marks_html = f'<i style="left:{where(p["entry"]):.1%};background:#58a6ff"></i>'
        if p["mark"] is not None:
            marks_html += f'<i style="left:{where(p["mark"]):.1%};background:#F2F2F0"></i>'
        cut = where(p["entry"])
        rows.append(f'<div class="track" style="background:linear-gradient(90deg,#4a2427 0 {cut:.1%},'
                    f'#1f3d39 {cut:.1%} 100%)">{marks_html}</div>'
                    f'<div class="tl"><span class="neg">stop {h(p["stop"])}</span>'
                    f'<span>entry {h(p["entry"])}</span><span class="pos">Target {h(p["target"])}</span></div>')
    if not held:
        rows.append('<p class="note">A Momentum position appears here once its order is filled.</p>')
    return head + "".join(rows)


REFERENCE_WORDS = {"invalidated": "invalidated before entry", "expired before entry":
                   "expired before entry", "target reached": "Target reached before entry",
                   "withdrawn": "withdrawn"}


def performance_body(fiches, summary) -> str:
    """Momentum only: the trades taken on Testnet, then the plans' reference
    outcomes — two readings, never summed."""
    momentum = [f for f in fiches if f.get("entry_window")]
    closed = [s["closed"] for s in summary.values() if s.get("closed")]
    held = [f for f in momentum if open_trade(f)]
    net = sum((D(str(c["pnl_usd"])) for c in closed if c.get("pnl_usd") is not None), D(0))
    cum = sum((D(str(c["r"])) for c in closed if c.get("r") is not None), D(0))
    out = [f'<div class="group">Your trades · Hyperliquid{" " + _shown() if _shown() else ""}</div>',
           f'<div class="trio" style="margin-top:0"><div><b>{len(held)}</b><span>open</span></div>'
           f'<div><b>{len(closed)}</b><span>closed</span></div>'
           f'<div><b class="{_cls(net if closed else None)}">'
           f'{h(_money(net) if closed else "—")}</b><span>'
           f'{h(_r(cum) if closed else "no result yet")}</span></div></div>']
    for f in sorted(momentum, key=lambda x: x["scan_at"], reverse=True):
        s = summary.get(f["plan_id"]) or {}
        if open_trade(f):
            out.append(dashboard.kv(f'{f["instrument"]} #{number_of(f)}', "open"))
        elif s.get("closed"):
            c = s["closed"]
            out.append(dashboard.kv(f'{f["instrument"]} #{number_of(f)}',
                                    h(f'{c["outcome"]} · {_money(c["pnl_usd"]) if c.get("pnl_usd") else ""}'
                                      + (f' · {c["r"]}R' if c.get("r") else ""))))
    out.append('<div class="group">Plans\' reference · never added to your trades</div>')
    for f in sorted(momentum, key=lambda x: x["scan_at"], reverse=True):
        w = f["entry_window"]
        if f["decision"]["choice"] == "rejected":
            words = "rejected by you"
        elif w["state"] in REFERENCE_WORDS:
            words = REFERENCE_WORDS[w["state"]]
        elif w["state"] == "triggered":
            res = f["result"]
            words = ("running" if res["state"] in ("open", "incomplete") and not res.get("exit")
                     else f'{res["state"]}' + (f' · {res["final_r_net"]}R' if res.get("final_r_net") else ""))
        else:
            words = "waiting for its entry"
        out.append(dashboard.kv(f'{f["instrument"]} #{number_of(f)}', h(words)))
    return "".join(out)
