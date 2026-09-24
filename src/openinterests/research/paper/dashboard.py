"""THE PAPER DASHBOARD — three destinations, one snapshot, nothing to read.

Pure: `render(snapshot, ctx)` returns `{relative path: html}`; `write_site`
puts them on disk atomically. Positions answers "what is open and what does
it risk?", Journal "what did I decide?", Performance "what did it give?".

THE DESIGN IS A BUDGET, NOT A TASTE (Vincent, 2026-09-23, after four
rounds). One question per screen, two figures in a header, three items per
line, and NO explanatory sentence at the first level: the price used, the
times, the entry, the R and everything about the paper stop live one touch
away, on the trade's own page. Body text is 17 px and secondary text 14 px,
so an amateur reads it on an iPhone without zooming; the only 11 px on a
screen are the PAPER and TEST labels, which are marks, not prose.

Three words carry the nature of every amount, and they are the only ones:
`unrealised` for an open position, `realised` for a closed trade,
`simulated` for a signal that was never taken. A signal not taken never
shows dollars. Green and red appear on a P&L or a risk figure and nowhere
else, and each one also carries its sign, so colour is never the only cue.

No chart is drawn, and there is no link to one: a generic chart beside a
trade does not help to read that trade.
"""
from __future__ import annotations

import json
import os
from html import escape
from pathlib import Path

from .model import (APPROVED, EXPIRED, INVALIDATED, PENDING, REJECTED, SIDES,
                    TEST, WON, D, fmt_cash, fmt_int, fmt_r, fmt_size, fmt_usd,
                    local_time)

FONTS = ("https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600"
         "&family=IBM+Plex+Mono:wght@400;500&display=swap")

#: THE STATE DOMINATES, THE QUALIFIER FOLLOWS (Vincent, 2026-09-24). A line
#: says first WHAT this signal is — open, closed, not taken — and only then
#: how to read its result: current while it runs, final once closed,
#: simulated when nobody took it. A signal not taken never looks like a P&L.
OPEN, CLOSED, NOT_TAKEN = "Open", "Closed", "Not taken"
#: A SIGNAL AWAITING A DECISION IS NOT A SIGNAL REFUSED (Vincent,
#: 2026-09-24). While the card sits in Telegram, nothing has been decided:
#: the product said « Not taken » and counted it among the signals left
#: alone. It says what Telegram says — TO APPROVE — and counts nowhere.
TO_APPROVE = "To approve"
CURRENT, FINAL, SIMULATED = "current", "final", "simulated"
#: The experience is named ONCE per screen, by one context word.
CONTEXTE = "PREVIEW"

#: What closed a trade, in the words of the product.
#: LE MOTIF DE CLÔTURE NE RÉINTRODUIT PLUS « paper » (Vincent,
#: 2026-09-24) : l'expérience est nommée une fois par écran, et le mot
#: revenait ici, dans la ligne de valeurs d'une fiche.
CAUSES = {"take profit": "take profit", "stop": "stop",
          "exit rule": "opposite EMA cross"}

CSS = """
*{box-sizing:border-box}
html,body{max-width:100%;overflow-x:hidden}
html,body{margin:0;background:#0B0D10;color:#EDEFF2;font-size:17px;
 font-family:'IBM Plex Sans',system-ui,sans-serif;-webkit-font-smoothing:antialiased;
 -webkit-text-size-adjust:100%}
body{padding-bottom:104px}
a{color:inherit;text-decoration:none;display:block}
.n{font-family:'IBM Plex Mono',monospace;font-variant-numeric:tabular-nums}
.sec{color:#A2AAB4;font-size:14px}
.pos{color:#2FB77F}.neg{color:#F0565C}.neu{color:#9AA2AC}.warn{color:#E2A33C}
.tag{font-family:'IBM Plex Mono',monospace;font-size:11px;letter-spacing:.18em;color:#8A929C}
.grow{flex-grow:1}
.wrap{max-width:960px;margin:0 auto}
.top{padding:16px 20px 0;display:flex;align-items:center;gap:10px}
.hero{padding:14px 20px 20px;border-bottom:1px solid #1B1F25}
h1{margin:0;font-size:25px;font-weight:600;letter-spacing:-.02em}
.kpi{display:flex;align-items:baseline;margin-top:12px}
.kpi .k{font-size:17px;color:#A2AAB4}
.kpi .v{font-family:'IBM Plex Mono',monospace;font-size:25px;font-weight:500;letter-spacing:-.01em}
.row{display:flex;align-items:flex-start;gap:12px;padding:18px 20px;min-height:76px}
.row .name{font-size:17px;font-weight:500;padding-top:2px}
.sep{border-bottom:1px solid #1B1F25}
.right{display:flex;flex-direction:column;align-items:flex-end;gap:2px;text-align:right}
.right .v{font-family:'IBM Plex Mono',monospace;font-size:24px;font-weight:500;letter-spacing:-.01em}
.right .v.small{font-size:19px}
.under{padding:0 20px 22px;margin-top:-12px;font-size:14px;color:#A2AAB4;
 font-family:'IBM Plex Mono',monospace}
.chips{display:flex;gap:8px;padding:14px 20px;border-bottom:1px solid #1B1F25}
.chips button{font:inherit;font-size:15px;min-height:40px;padding:0 16px;border-radius:20px;
 border:1px solid #1B1F25;background:transparent;color:#A2AAB4;cursor:pointer}
.chips button.on{border-color:#2A3039;background:#151A20;color:#EDEFF2;font-weight:500}
.part{padding:24px 20px 6px;font-family:'IBM Plex Mono',monospace;font-size:12px;
 letter-spacing:.18em;color:#8A929C}
.note{padding:18px 20px;font-size:14px;line-height:1.5;color:#8A929C}
.kv{display:flex;align-items:baseline;gap:12px;padding:14px 20px;border-bottom:1px solid #1B1F25;
 font-size:17px}
.kv .k{color:#A2AAB4}
.kv .v{font-family:'IBM Plex Mono',monospace}
.para{padding:16px 20px;font-size:15px;line-height:1.55;color:#A2AAB4;border-bottom:1px solid #1B1F25}
.back{padding:16px 20px 8px;font-size:15px;color:#A2AAB4}
.banner{margin:14px 20px;padding:14px 16px;border-left:2px solid #E2A33C;background:#15130E}
.banner.crit{border-color:#F0565C;background:#170F10}
.banner b{display:block;font-size:17px;font-weight:600}
.banner .sec{margin-top:4px}
.hide{display:none}
.big{font-family:'IBM Plex Mono',monospace;font-size:40px;font-weight:500;letter-spacing:-.02em}
table{width:100%;border-collapse:collapse}
th,td{text-align:left;padding:12px 10px;border-bottom:1px solid #1B1F25;font-size:15px}
th{font-size:12px;letter-spacing:.14em;color:#8A929C;font-weight:400;
 font-family:'IBM Plex Mono',monospace}
td.r{text-align:right;font-family:'IBM Plex Mono',monospace}
.btn{display:inline-block;padding:6px 12px;border:1px solid #2A3039;border-radius:8px;
 font-size:14px;color:#EDEFF2}
.btn:hover{background:#151A20}
.desk{display:none}
nav.tabs{position:fixed;left:0;right:0;bottom:0;display:flex;gap:4px;
 padding:10px 12px calc(20px + env(safe-area-inset-bottom));background:#0B0D10;
 border-top:1px solid #1B1F25;z-index:2}
nav.tabs a{flex-grow:1;min-height:48px;display:flex;flex-direction:column;align-items:center;
 justify-content:center;gap:5px;font-size:12px;color:#8A929C}
nav.tabs a.on{color:#EDEFF2;font-weight:500}
nav.tabs svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.7;
 stroke-linecap:round;stroke-linejoin:round}
@media(min-width:900px){
 body{padding-bottom:40px}
 /* `nav.tabs` gagne sur `.mob` par spécificité : la barre du bas restait
    visible sur desktop (constaté 2026-09-24, même famille que `.tabs.desk`). */
 .mob,nav.tabs.mob{display:none}
 .desk{display:block}
 nav.tabs.desk{position:static;display:flex;border-top:0;padding:0;gap:6px;background:none}
 nav.tabs.desk a{flex-grow:0;min-height:40px;padding:0 14px;flex-direction:row;font-size:15px}
 .cols{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 24px}
 .cols>*{border-bottom:1px solid #1B1F25}
}
"""

JS = """
(function(){
var chips=document.querySelectorAll('.chips [data-filter]');
if(!chips.length)return;
chips.forEach(function(c){c.addEventListener('click',function(){
 chips.forEach(function(x){x.classList.remove('on')});c.classList.add('on');
 var f=c.dataset.filter,n=0;
 document.querySelectorAll('[data-kind]').forEach(function(row){
  var ok=!f||row.dataset.kind===f;row.classList.toggle('hide',!ok);});
 /* LE COMPTE VIENT D'UNE SEULE LISTE : chaque décision existe deux fois
    dans la page, en ligne sur mobile et en rang de table sur desktop, et
    le compteur affichait le double (constaté 2026-09-24). */
 n=document.querySelectorAll('.mob [data-kind]:not(.hide)').length;
 var e=document.getElementById('count');
 if(e)e.textContent=n+(n===1?' decision':' decisions');});});
})();
"""

ICONS = {
    "Positions": '<path d="M4 12l8-7 8 7"></path><path d="M6 11v8h12v-8"></path>',
    "Journal": '<path d="M5 5h14v14H5z"></path><path d="M8 10h8M8 14h5"></path>',
    "Performance": '<path d="M4 19h16"></path><path d="M7 19v-6M12 19V7M17 19v-9"></path>',
}
PAGES = (("Positions", "index.html"), ("Journal", "journal.html"),
         ("Performance", "performance.html"))


# -- small helpers -------------------------------------------------------------

def h(text) -> str:
    return escape(str(text), quote=True)


def when(ts, ctx, with_date=False) -> str:
    if ts is None:
        return "—"
    if ctx.get("fixture"):
        return local_time(ts, with_date)
    return local_time(ts, with_date)


def signed(value, fmt=fmt_r) -> str:
    """An amount with its colour and its sign — never colour alone."""
    if value is None:
        return '<span class="neu">—</span>'
    classe = "pos" if D(value) > 0 else "neg" if D(value) < 0 else "neu"
    return f'<span class="{classe}">{h(fmt(value))}</span>'


def identity(sig) -> str:
    """`BTC LONG · #6 · TEST` — what ties a line to its Telegram card."""
    marque = f' · <span class="tag">TEST</span>' if sig["source"] == TEST else ""
    return f'BTC {h(SIDES[sig["side"]])} · #{sig["n"]}{marque}'


def waiting(sig) -> bool:
    """A card is out and no decision has come back yet."""
    return sig["decision"] == PENDING and sig["proposal"] == "proposed"


def kind_of(sig) -> str:
    """`taken`, `untaken` or `waiting`: the categories a decision falls in.
    A signal still waiting belongs to neither of the first two — it is
    filtered out of both, and it enters no performance figure."""
    if waiting(sig):
        return "waiting"
    return "taken" if sig["decision"] == APPROVED and sig["recorded"] else "untaken"


def state_of(sig) -> str:
    """`Open`, `Closed` or `Not taken` — the first thing a line says."""
    rec = sig["recorded"]
    if rec and rec["status"] == "open":
        return OPEN
    if rec and rec["status"] == "closed":
        return CLOSED
    return TO_APPROVE if waiting(sig) else NOT_TAKEN


def qualifier_of(sig) -> str:
    """How to read the figure beside it: current, final or simulated.

    A signal still waiting for a decision carries NO qualifier: it has no
    result of yours to read, and calling its reference simulation
    « simulated » beside a card you can still approve reads as a verdict.
    """
    if waiting(sig):
        return ""
    rec = sig["recorded"]
    if rec and rec["status"] == "open":
        return CURRENT
    if rec and rec["status"] == "closed":
        return FINAL
    return SIMULATED


def result_of(sig) -> tuple:
    """`(text, css class, small)` — THE NET R, the value a decision is read
    by (Vincent, 2026-09-24): it compares two decisions even when the risk
    of a trade differs. Its nature travels beside it, never in its unit.

    Each R comes from the net result and the costs of THAT simulation — the
    trade's own for a trade taken, the reference simulation's own for a
    signal that was not taken. A simulation still running has no result.
    """
    if waiting(sig):
        return "—", "neu", True
    rec, ref = sig["recorded"], sig["reference"]
    if rec and rec["status"] == "open":
        r = rec.get("unrealized_r")
        return (fmt_r(r) if r is not None else "—",
                "pos" if r and D(r) > 0 else "neg" if r and D(r) < 0 else "neu",
                r is None)
    if rec and rec["status"] == "closed":
        return (fmt_r(rec["r"]) if rec["r"] is not None else "pending",
                "pos" if rec["r"] and D(rec["r"]) > 0 else "neg", rec["r"] is None)
    if ref and ref["status"] == "closed" and ref.get("r") is not None:
        return fmt_r(ref["r"]), "neu", True
    if ref and ref["status"] == "open":
        return "running", "neu", True
    return "—", "neu", True


def amount_of(sig) -> tuple:
    """`(text, css class, small)` — the amount in dollars: what Positions
    leads with, and what a trade's page shows beside its R."""
    if waiting(sig):
        return "—", "neu", True
    rec, ref = sig["recorded"], sig["reference"]
    if rec and rec["status"] == "open":
        montant = rec.get("unrealized")
        return (fmt_usd(montant) if montant is not None else "—",
                "pos" if montant and D(montant) > 0 else
                "neg" if montant and D(montant) < 0 else "neu", montant is None)
    if rec and rec["status"] == "closed":
        return (fmt_usd(rec["net"]) if rec["net"] is not None else "pending",
                "pos" if rec["net"] and D(rec["net"]) > 0 else "neg", rec["net"] is None)
    #: NOT TAKEN: a simulated result, never dollars.
    if ref and ref["status"] == "closed" and ref.get("r") is not None:
        return fmt_r(ref["r"]), "neu", True
    if ref and ref["status"] == "open":
        return "running", "neu", True
    return "—", "neu", True


def shell(title, active, body, snap, ctx) -> str:
    tabs = "".join(
        f'<a class="{"on" if nom == active else ""}" href="{page}">'
        f'<svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[nom]}</svg>{nom}</a>'
        for nom, page in PAGES)
    fixture = ""
    if ctx.get("fixture"):
        #: UNE LIGNE DE CONTEXTE, PAS UN HABILLAGE TECHNIQUE (Vincent,
        #: 2026-09-24) : la page est l'interface réelle, sur un scénario
        #: contrôlé, et elle le dit en une ligne avec le retour au live.
        fixture = (f'<div class="banner"><span class="sec">Scenario · not live '
                   f'data · <a style="display:inline" href="paused.html">paused '
                   f'system</a> · <a style="display:inline" '
                   f'href="{ctx["live_href"]}">live dashboard ›</a></span></div>')
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{h(title)} · OpenInterests paper</title>
<link rel="stylesheet" href="{FONTS}"><style>{CSS}</style></head>
<body data-rendered="{0 if ctx.get('fixture') else ctx['rendered']}">
<div class="wrap">
<div class="top"><span class="tag">{CONTEXTE}</span>
<nav class="tabs desk">{tabs}</nav><span class="grow"></span>
<span class="sec">{h(when(ctx['rendered'], ctx))}</span></div>
{fixture}{body}
<p class="note">paper · no key · no capital · Europe/Paris</p>
</div>
<nav class="tabs mob">{tabs}</nav>
<script>{JS}</script></body></html>"""


def state_banner(snap) -> str:
    """The only banner: the system needs a look, and it says what is kept."""
    st = snap["status"]
    if st["system"] != "online":
        return (f'<div class="banner crit"><b>System paused</b><span class="sec">'
                f'{h(st["paused_reason"])}. Positions are kept exactly as they were, '
                f'nothing is evaluated and nothing is closed.</span></div>')
    if st["data"] != "up to date":
        return ('<div class="banner"><b>Price data unavailable</b><span class="sec">'
                'No closed candle came. Positions are kept exactly as they were, '
                'nothing closed.</span></div>')
    return ""


# -- Positions -------------------------------------------------------------------

def position_row(sig, ctx) -> str:
    rec = sig["recorded"]
    montant, classe, petit = amount_of(sig)
    cible = (f' · target {h(fmt_int(rec["target"]))}' if rec.get("target") is not None
             else " · no target")
    return f"""<a href="trade-{sig['n']}.html"><div class="row">
<span class="name">{identity(sig)}</span><span class="grow"></span>
<span class="right"><span class="v {classe}{' small' if petit else ''}">{h(montant)}</span>
<span class="sec">{CURRENT}</span></span></div>
<div class="under">stop {h(fmt_int(rec["stop"]))}{cible}</div></a>"""


def pending_row(sig, ctx) -> str:
    return f"""<a href="trade-{sig['n']}.html"><div class="row">
<span class="name">{identity(sig)}</span><span class="grow"></span>
<span class="right"><span class="v small warn">waiting</span>
<span class="sec">decide in Telegram</span></span></div>
<div class="under">expires {h(when(sig["expires"], ctx))}</div></a>"""


def page_home(snap, ctx) -> str:
    v = views(snap)
    ouvertes, attente = v["open"], v["pending"]
    risque = sum((D(s["recorded"]["stop_loss_gross"]) for s in ouvertes), D(0))
    titre = ("No position open" if not ouvertes else
             f"{len(ouvertes)} position{'s' if len(ouvertes) > 1 else ''} open")
    entete = f'<div class="hero"><h1>{titre}</h1>'
    if ouvertes:
        entete += (f'<div class="kpi"><span class="k">Planned loss at stops</span>'
                   f'<span class="grow"></span><span class="v neg">'
                   f'{h(fmt_usd(-risque))}</span></div>')
    entete += "</div>"
    lignes = "".join(pending_row(s, ctx) for s in attente)
    lignes += "".join(position_row(s, ctx) for s in ouvertes)
    if not ouvertes and not attente:
        lignes = (f'<p class="note">Nothing is open. The next signal comes from the '
                  f'next EMA cross of a 1h candle.</p>')
    corps = state_banner(snap) + entete + f'<div class="cols">{lignes}</div>'
    return shell("Positions", "Positions", corps, snap, ctx)


# -- Journal ----------------------------------------------------------------------

def journal_row(sig, ctx) -> str:
    montant, classe, petit = result_of(sig)
    #: EN ATTENTE : l'échéance, pas un qualificatif de résultat.
    dessous = (f'expires {h(when(sig["expires"], ctx))}' if waiting(sig)
               else f"{qualifier_of(sig)}")
    return f"""<a class="sep" href="trade-{sig['n']}.html" data-kind="{kind_of(sig)}">
<div class="row"><span class="col"><span class="name">{identity(sig)}</span>
<span class="sec">{state_of(sig)}</span></span><span class="grow"></span>
<span class="right"><span class="v {classe}{' small' if petit else ''}">{h(montant)}</span>
<span class="sec">{dessous} ›</span></span></div></a>"""


def journal_table(sigs, ctx) -> str:
    lignes = []
    for sig in sigs:
        montant, classe, _petit = result_of(sig)
        #: LE NET EN DOLLARS RESTE, À CÔTÉ ET JAMAIS À LA PLACE — et un
        #: signal non pris n'en porte pas : son résultat est hypothétique.
        dollars = ("" if kind_of(sig) == "untaken" else amount_of(sig)[0])
        lignes.append(
            f'<tr data-kind="{kind_of(sig)}"><td>{identity(sig)}</td>'
            f'<td><b>{state_of(sig)}</b></td>'
            f'<td class="r"><span class="{classe}">{h(montant)}</span>'
            f' <span class="sec">{qualifier_of(sig)}</span></td>'
            f'<td class="r sec">{h(dollars)}</td>'
            f'<td class="r"><a class="btn" href="trade-{sig["n"]}.html">Open ›</a>'
            f'</td></tr>')
    return (f'<div class="desk" style="padding:0 20px"><table><thead><tr>'
            f'<th>SIGNAL</th><th>STATE</th><th class="r">NET R</th>'
            f'<th class="r">NET</th><th></th></tr></thead><tbody>'
            f'{"".join(lignes)}</tbody></table></div>')


def page_journal(snap, ctx) -> str:
    sigs = sorted(snap["signals"], key=lambda s: -s["n"])
    chips = ('<div class="chips">'
             '<button type="button" class="on" data-filter="">All</button>'
             '<button type="button" data-filter="taken">Taken</button>'
             '<button type="button" data-filter="untaken">Not taken</button></div>')
    corps = (f'<div class="hero" style="padding-bottom:0;border-bottom:0"><h1>Journal</h1>'
             f'<div class="sec" style="margin-top:6px"><span id="count">{len(sigs)} '
             f'decision{"s" if len(sigs) != 1 else ""}</span></div></div>'
             + chips
             + f'<div class="mob">{"".join(journal_row(s, ctx) for s in sigs)}</div>'
             + journal_table(sigs, ctx))
    return shell("Journal", "Journal", corps, snap, ctx)


# -- Performance -------------------------------------------------------------------

def perf_row(titre, valeur, classe, sous, *, petit=False) -> str:
    return f"""<div class="row sep" style="flex-direction:column;align-items:stretch;gap:6px">
<div style="display:flex;align-items:baseline"><span class="name">{h(titre)}</span>
<span class="grow"></span><span class="right"><span class="v {classe}
{' small' if petit else ''}">{h(valeur)}</span></span></div>
<div class="sec">{h(sous)}</div></div>"""


def _group(perf, sigs) -> str:
    """The three lines of a scope: what closed, what is open, what was left.

    THE NET R LEADS, THE DOLLARS FOLLOW (Vincent, 2026-09-24): R compares
    decisions, the net in dollars is the economic measure of the trades
    TAKEN — and the two totals never mix with the hypothetical results of
    the signals that were not taken.
    """
    pris, ouvert = perf["taken"], perf["open"]
    refuses, expires = perf["hypothetical"][REJECTED], perf["hypothetical"][EXPIRED]
    #: TOUS LES SIGNAUX NON PRIS COMPTENT, pas seulement ceux dont la
    #: simulation est terminée : sinon un signal laissé passer dont la
    #: simulation tourne encore disparaissait de la page (constaté en
    #: production le 2026-09-24).
    non_pris = len([s for s in sigs if kind_of(s) == "untaken"])
    finis = refuses["n"] + expires["n"]
    tournent = non_pris - finis
    clos = (perf_row("Closed", fmt_r(pris["cum_r"]),
                     "pos" if D(pris["cum_r"]) > 0 else "neg",
                     f'{fmt_usd(pris["net_usd"])} net · '
                     f'{pris["n"]} trade{"s" if pris["n"] != 1 else ""} · '
                     f'{pris["wins"]} won, {pris["losses"]} lost')
            if pris["n"] else
            perf_row("Closed", "—", "neu", "nothing closed yet", petit=True))
    latent = sum((D(s["recorded"]["unrealized"]) for s in sigs
                  if s["recorded"] and s["recorded"]["status"] == "open"
                  and s["recorded"].get("unrealized") is not None), D(0))
    ouvertes = (perf_row("Open", fmt_r(ouvert["unrealized_r"]),
                         "pos" if D(ouvert["unrealized_r"]) >= 0 else "neg",
                         f'{fmt_usd(latent)} {CURRENT} · {ouvert["n"]} '
                         f'position{"s" if ouvert["n"] != 1 else ""}')
                if ouvert["n"] else "")
    if not non_pris:
        return clos + ouvertes
    somme = D(refuses["cum_r"]) + D(expires["cum_r"])
    reste = ("still running" if non_pris == 1 else "all still running"
             ) if not finis else (
        "the other still running" if tournent == 1 else f"{tournent} still running")
    if not tournent:
        detail = (f'{finis} {SIMULATED} result{"s" if finis != 1 else ""} · '
                  f'hypothetical, never in your P&L')
    elif not finis:
        detail = f'{non_pris} {SIMULATED} · {reste}'
    else:
        detail = (f'{finis} of {non_pris} {SIMULATED} · {reste} · '
                  f'hypothetical, never in your P&L')
    return clos + ouvertes + perf_row(
        "Not taken", fmt_r(somme) if finis else "—", "neu", detail, petit=True)


def page_performance(snap, ctx) -> str:
    sigs = snap["signals"]
    tests = [s for s in sigs if s["source"] == TEST]
    live = [s for s in sigs if s["source"] != TEST]
    corps = f'<div class="hero" style="padding-bottom:0;border-bottom:0"><h1>Performance</h1></div>'
    if tests:
        corps += ('<div class="part">TEST RESULTS</div>'
                  + _group(snap["performance"][TEST], tests))
    corps += ('<div class="part">PAPER TRADES</div>'
              + _group(snap["performance"]["live"], live))
    corps += ('<p class="note">Test results never qualify the strategy.</p>'
              if tests else "")
    return shell("Performance", "Performance", corps, snap, ctx)


# -- one page per signal ------------------------------------------------------------

def _hero_trade(sig, snap, ctx) -> str:
    """THE STATE FIRST, THEN THE TWO UNITS (Vincent, 2026-09-24): one word
    tells what this trade is, and the dollars and the net R follow."""
    rec, ref = sig["recorded"], sig["reference"]
    montant, classe, petit = (result_of(sig) if kind_of(sig) == "untaken"
                              else amount_of(sig))
    etat, qualite = state_of(sig), qualifier_of(sig)
    lignes = [f'<div class="hero"><h1>{h(etat)}</h1>',
              f'<div class="sec" style="margin-top:6px">BTC '
              f'{h(SIDES[sig["side"]])} · #{sig["n"]} · {CONTEXTE}</div>',
              f'<div class="big {classe}" style="margin-top:16px">{h(montant)}</div>']
    seconde = qualite
    if rec and rec["status"] == "closed" and rec.get("r") is not None:
        seconde = (f'{h(fmt_r(rec["r"]))} · {qualite} · '
                   f'{CAUSES.get(rec["exit_kind"], "")}')
    elif rec and rec["status"] == "open" and rec.get("unrealized_r") is not None:
        seconde = f'{h(fmt_r(rec["unrealized_r"]))} · {qualite}'
    elif qualite == SIMULATED and ref and ref["status"] == "closed" \
            and ref.get("net") is not None:
        seconde = f'{h(fmt_usd(ref["net"]))} · {qualite}, never your P&amp;L'
    elif qualite == SIMULATED:
        seconde = f'{qualite} · no result yet'
    lignes.append(f'<div class="sec" style="font-size:16px;margin-top:4px">'
                  f'{seconde}</div>')
    if rec and rec["status"] == "open" and rec.get("last_ts"):
        lignes.append(f'<div class="sec" style="margin-top:10px">from the 1h candle '
                      f'closed at {h(when(rec["last_ts"], ctx))} · '
                      f'<span class="n">{h(fmt_int(rec["last_price"]))}</span></div>')
    elif rec and rec["status"] == "open":
        lignes.append(f'<div class="sec" style="margin-top:10px">no 1h candle has closed '
                      f'since the entry · first value at '
                      f'{h(when(snap["status"]["next_decision"], ctx))}</div>')
    return "".join(lignes) + "</div>"


def kv(cle, valeur) -> str:
    return (f'<div class="kv"><span class="k">{h(cle)}</span><span class="grow"></span>'
            f'<span class="v">{valeur}</span></div>')


def page_trade(sig, snap, ctx) -> str:
    """The plan, the decision and the exit — four figures, four instants,
    and NOT ONE sentence explaining the screen (Vincent, 2026-09-24)."""
    rec, ref = sig["recorded"], sig["reference"]
    plan = rec or ref
    retour = ("index.html" if rec and rec["status"] == "open" else "journal.html")
    nom = "Positions" if retour == "index.html" else "Journal"
    corps = [f'<a class="back" href="{retour}">‹ {nom}</a>',
             _hero_trade(sig, snap, ctx)]
    if plan:
        corps.append(kv("Entry" if rec else "Asked for", h(fmt_int(plan["fill"]))))
        corps.append(kv("Stop", f'{h(fmt_int(plan["stop"]))} · '
                                f'{h(fmt_usd(-D(plan["stop_loss_gross"])))}'))
        if plan.get("target") is not None:
            corps.append(kv("Take profit", f'{h(fmt_int(plan["target"]))} · '
                                           f'{h(fmt_usd(plan["target_gain_gross"]))}'))
        else:
            corps.append(kv("Take profit", '<span class="neu">none · '
                                           f'{h(sig["driver"]["strategy"])}</span>'))
        corps.append(kv("Size", f'{h(fmt_size(plan["size"]))} BTC ≈ '
                                f'{h(fmt_cash(plan["notional"], 0))}'))
    if sig["decided_at"]:
        corps.append(kv(h(sig["decision_label"]), h(when(sig["decided_at"], ctx))))
    if rec and rec["status"] == "closed":
        corps.append(kv("Closed", f'{h(when(rec["exit_ts"], ctx))} · '
                                  f'{h(fmt_int(rec["exit"]))} · '
                                  f'{CAUSES.get(rec["exit_kind"], "")}'))
        corps.append(kv("Held", h(_held(rec["held_s"]))))
    if kind_of(sig) == "untaken" and ref and ref["status"] == "closed":
        corps.append(kv("Simulated exit", f'{h(when(ref["exit_ts"], ctx))} · '
                                          f'{h(fmt_int(ref["exit"]))} · '
                                          f'{CAUSES.get(ref["exit_kind"], "")}'))
    corps.append(f'<p class="note">{h(sig["intention_id"] or "")} · '
                 f'{h(sig["driver"]["strategy"])}</p>')
    return shell(f'{state_of(sig)} #{sig["n"]}', "Journal", "".join(corps),
                 snap, ctx)


def _held(seconds) -> str:
    """How long a trade stayed open, in the unit a human uses."""
    seconds = int(seconds)
    if seconds < 3600:
        return f"{max(1, round(seconds / 60))} min"
    return f"{round(seconds / 3600)} h"


# -- the site ---------------------------------------------------------------------

def views(snap) -> dict:
    sigs = snap["signals"]
    return {"signals": sigs,
            "open": [s for s in sigs if s["recorded"] and s["recorded"]["status"] == "open"],
            "pending": [s for s in sigs if s["decision"] == PENDING
                        and s["proposal"] == "proposed"]}


def render(snap, ctx) -> dict:
    fichiers = {"index.html": page_home(snap, ctx),
                "journal.html": page_journal(snap, ctx),
                "performance.html": page_performance(snap, ctx)}
    for s in snap["signals"]:
        fichiers[f"trade-{s['n']}.html"] = page_trade(s, snap, ctx)
    return fichiers


def write_site(fichiers: dict, out_dir, *, sole_owner_of=()) -> None:
    """Write the pages, each one replaced atomically.

    `sole_owner_of` names directories this render OWNS ENTIRELY: any `.html`
    left there by an earlier version is removed. Four pages of the previous
    design survived the mobile rewrite and were still served under `test/`
    (found 2026-09-23) — a screen nobody generates any more is a screen
    nobody corrects.
    """
    racine = Path(out_dir)
    racine.mkdir(parents=True, exist_ok=True)
    for nom, texte in fichiers.items():
        cible = racine / nom
        cible.parent.mkdir(parents=True, exist_ok=True)
        tmp = cible.with_name(cible.name + ".tmp")
        tmp.write_text(texte, encoding="utf-8")
        os.replace(tmp, cible)
    ecrits = {(racine / nom).resolve() for nom in fichiers}
    for dossier in sole_owner_of:
        for reste in sorted((racine / dossier).glob("*.html")):
            if reste.resolve() not in ecrits:
                reste.unlink()


def context(*, rendered, driver_sha, fixture=None, live_href="../index.html") -> dict:
    return {"rendered": int(rendered), "driver_sha": driver_sha, "fixture": fixture,
            "live_href": live_href}


def test_site(driver_bytes: bytes, driver_sha: str) -> dict:
    """The TEST scenarios under `test/`: the synthetic journal — both driver
    versions, a target reached, a stop, a rejection, an expiry, an
    invalidation, a current status unknown — and its paused variant."""
    from . import fixtures
    snap = fixtures.snapshot(driver_bytes=driver_bytes)
    ctx = context(rendered=snap["generated_at"], driver_sha=driver_sha,
                  fixture="rare journeys")
    fichiers = {f"test/{nom}": texte for nom, texte in render(snap, ctx).items()}
    pause = fixtures.snapshot(paused=True, driver_bytes=driver_bytes)
    fichiers["test/paused.html"] = page_home(pause, context(
        rendered=pause["generated_at"], driver_sha=driver_sha, fixture="system paused"))
    return fichiers


def dumps(snap) -> str:
    return json.dumps(snap, sort_keys=True, ensure_ascii=False)
