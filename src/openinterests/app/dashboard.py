"""THE PAPER DASHBOARD — three destinations, one snapshot, nothing to read.

Pure: `render(snapshot, ctx)` returns `{relative path: html}`; `write_site`
puts them on disk atomically. Positions answers "what is open and what does
it risk?", Journal "what did I decide?", Performance "what did it give?".

IT MUST BEHAVE LIKE AN APP, NOT READ LIKE A STATEMENT (Vincent,
2026-09-24). Every open position is DRAWN between its stop and its target,
entry marked, current price as the dot: three figures already in the data,
one picture of where the trade stands. Lines are full-width rows with a
hairline and a chevron, the way a native list behaves — never stacked
rounded cards. Figures are tabular, never a typewriter face, which reads as
a log.

NO TECHNICAL METADATA ON A USER SCREEN (Vincent, 2026-09-24): no footer
naming the absence of a key or a capital, no intention identifier, no
driver name. They belong to the journal and to diagnostics. One context
word per screen, `PREVIEW`, and nothing else of the machine.

THE DESIGN IS A BUDGET, NOT A TASTE (Vincent, 2026-09-23, after four
rounds). One question per screen, and NO explanatory sentence at the first
level: the price used, the times, the entry and the R live one touch away,
on the trade's own page. Body text is 17 px and secondary text 14 px, so an
amateur reads it on an iPhone without zooming.

A signal not taken never shows dollars. Green and red appear on a P&L or a
risk figure and nowhere else, and each one also carries its sign, so colour
is never the only cue.
"""
from __future__ import annotations

import json
import os
from html import escape
from pathlib import Path

from openinterests.simulation.model import (APPROVED, EXPIRED, INVALIDATED, PENDING, REJECTED, RISK_USD, SIDES, WON, D,
                                            fmt_cash, fmt_int, fmt_r, fmt_size, fmt_usd, local_time)

FONTS = ("https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600"
         "&display=swap")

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
#: LE NOM DE L'APP, PAS UN MOT DE CONTEXTE (Vincent, 2026-09-24). Le coin
#: haut gauche portait « PREVIEW », que rien sur l'écran n'expliquait. Il
#: porte le nom du produit. La nature paper de l'expérience se lit dans
#: Telegram, où la décision se prend, et dans les journaux.
MARQUE = "Open Interests"

#: What closed a trade, in the words of the product.
#: LE MOTIF DE CLÔTURE NE RÉINTRODUIT PLUS « paper » (Vincent,
#: 2026-09-24) : l'expérience est nommée une fois par écran, et le mot
#: revenait ici, dans la ligne de valeurs d'une fiche.
CAUSES = {"take profit": "take profit", "stop": "stop",
          "exit rule": "opposite EMA cross"}
#: A SPECIALIST'S WORDS (contract MVP 2 §5): its trade is FOLLOWED from a
#: reference price and ENDS — « open » and « closed » name an observed fill.
FOLLOWED, ENDED = "In progress", "Ended"


def _agent(sig) -> bool:
    return sig.get("plan") is not None


def _cause(sig, kind) -> str:
    if not _agent(sig):
        return CAUSES.get(kind, "")
    #: THE SIGNAL'S FAMILY names its exits (mandate MVP 2 T2 §3).
    from openinterests.simulation.telegram_text import cause_of
    texte = cause_of(sig, kind)
    return texte[0].lower() + texte[1:]

CSS = """
/* the tokens `pages.py`'s rules read (app/ui.py): these pages do not link oi.css */
:root{--oi-text:#ECEDEF;--oi-soft:#ECEDEF;--oi-sub:#9299A3;--oi-chip:#1C1F24;--oi-up:#3DD68C;--oi-amber:#E9B44C}
*{box-sizing:border-box}
html,body{max-width:100%;overflow-x:hidden}
html,body{margin:0;background:#0B0C0E;color:#ECEDEF;font-size:17px;
 font-family:Inter,system-ui,sans-serif;-webkit-font-smoothing:antialiased;
 -webkit-text-size-adjust:100%}
body{padding-bottom:104px}
a{color:inherit;text-decoration:none;display:block}
.n{font-variant-numeric:tabular-nums}
.sec{color:#9299A3;font-size:14px}
.pos{color:#3DD68C}.neg{color:#F0616D}.neu{color:#9299A3}.warn{color:#E9B44C}
.marque{font-size:16px;font-weight:600;letter-spacing:-.01em;color:#ECEDEF}
.grow{flex-grow:1}
.wrap{max-width:960px;margin:0 auto}
.top{padding:16px 20px 0;display:flex;align-items:center;gap:10px}
.dot{width:6px;height:6px;border-radius:3px;background:#3DD68C}
.dot.warn{background:#E9B44C}
.hero{padding:18px 20px 20px}
h1{margin:0;font-size:34px;font-weight:600;letter-spacing:-.015em;line-height:1.1}
.kpi{display:flex;align-items:baseline;gap:14px;margin-top:14px}
.kpi .v{font-size:20px;font-weight:600;font-variant-numeric:tabular-nums}
.kpi .k{font-size:16px;color:#9299A3}
.item{border-top:1px solid rgba(255,255,255,.09);padding:18px 20px}
.row{display:flex;align-items:center;gap:10px}
.row .name{font-size:18px;font-weight:600;white-space:nowrap}
.right{text-align:right}
.right .v{font-size:24px;font-weight:600;font-variant-numeric:tabular-nums}
.right .v.small{font-size:19px}
svg.chev{width:9px;height:15px;flex:none;fill:none;stroke:#5C626C;stroke-width:1.8;
 stroke-linecap:round}
.bar{position:relative;height:8px;background:#262A31;margin:18px 19px 0 0}
.bar i{position:absolute;top:0;bottom:0;display:block}
.bar u{position:absolute;top:-5px;width:2px;height:18px;background:#9299A3;display:block}
.bar b{position:absolute;top:-5px;width:18px;height:18px;margin-left:-9px;
 border-radius:9px;background:#ECEDEF;border:3px solid #0B0C0E;display:block}
.legend{display:flex;margin:9px 19px 0 0;font-variant-numeric:tabular-nums}
.legend>*{width:33%;font-size:14.5px}
.legend .m{width:34%;text-align:center}
.legend .e{text-align:right}
.legend span{display:block;font-size:14px;color:#9299A3;font-variant-numeric:normal}
.chips{display:flex;gap:22px;padding:0 20px 2px}
.chips button{font:inherit;font-size:15px;min-height:40px;padding:0;border:0;
 border-bottom:2px solid transparent;background:none;color:#9299A3;cursor:pointer}
.chips button.on{color:#ECEDEF;border-bottom-color:#ECEDEF;font-weight:500}
.state{display:flex;align-items:center;gap:10px;padding:10px 20px 0}
.state b{font-size:15px;font-weight:600;letter-spacing:.1em}
.state .p{width:9px;height:9px;border-radius:5px}
.big{font-size:52px;font-weight:600;letter-spacing:-.025em;line-height:1;
 font-variant-numeric:tabular-nums;margin-top:20px}
.kv{display:flex;align-items:baseline;gap:12px;padding:14px 20px;
 border-top:1px solid rgba(255,255,255,.09);font-size:16px}
.kv .k{color:#9299A3}
.kv .v{font-weight:500;font-variant-numeric:tabular-nums}
.note{padding:14px 20px;font-size:14.5px;line-height:1.5;color:#9299A3}
.back{padding:14px 20px 4px;font-size:16px;min-height:44px}
.banner{margin:14px 20px;padding:14px 16px;border-left:2px solid #E9B44C;background:#15130E}
.banner.crit{border-color:#F0616D;background:#170F10}
.banner b{display:block;font-size:17px;font-weight:600}
.banner .sec{margin-top:4px}
.hide{display:none}
.split{display:flex;height:7px;background:#262A31;margin-top:22px}
.tail{flex-grow:1;border-top:1px solid rgba(255,255,255,.09);min-height:24px}
.desk{display:none}
nav.tabs{position:fixed;left:0;right:0;bottom:0;display:flex;
 padding-bottom:env(safe-area-inset-bottom);background:#0B0C0E;
 border-top:1px solid rgba(255,255,255,.09);z-index:2}
nav.tabs a{flex-grow:1;min-height:62px;display:flex;flex-direction:column;align-items:center;
 justify-content:center;gap:4px;font-size:12px;color:#9299A3}
nav.tabs a.on{color:#ECEDEF;font-weight:600}
nav.tabs svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.8;
 stroke-linecap:round;stroke-linejoin:round}
@media(min-width:900px){
 body{padding-bottom:40px}
 /* `nav.tabs` gagne sur `.mob` par spécificité : la barre du bas restait
    visible sur desktop (constaté 2026-09-24, même famille que `.tabs.desk`). */
 .mob,nav.tabs.mob{display:none}
 .desk{display:block}
 nav.tabs.desk{position:static;display:flex;border-top:0;padding:0;gap:6px;background:none}
 nav.tabs.desk a{flex-grow:0;min-height:40px;padding:0 14px;flex-direction:row;font-size:15px}
}
"""

JS = """
(function(){
var chips=document.querySelectorAll('.chips [data-filter]');
if(!chips.length)return;
chips.forEach(function(c){c.addEventListener('click',function(){
 chips.forEach(function(x){x.classList.remove('on')});c.classList.add('on');
 var f=c.dataset.filter;
 document.querySelectorAll('[data-kind]').forEach(function(row){
  row.classList.toggle('hide',!(!f||row.dataset.kind===f));});});});
})();
"""

ICONS = {
    "Positions": '<path d="M4 12l8-7 8 7"></path><path d="M6 11v8h12v-8"></path>',
    "Journal": '<path d="M5 5h14v14H5z"></path><path d="M8 10h8M8 14h5"></path>',
    "Performance": '<path d="M4 19h16"></path><path d="M7 19v-6M12 19V7M17 19v-9"></path>',
    "Screener": '<circle cx="11" cy="11" r="6"></circle><path d="M20 20l-4.5-4.5"></path>',
}
PAGES = (("Positions", "index.html"), ("Journal", "journal.html"),
         ("Performance", "performance.html"), ("Screener", "markets/"))
#: ONCE MOMENTUM IS LIVE, the Screener is the home page and Positions has its
#: own address (frozen UX of 2026-10-05, Momentum's `ui.TABS`) — Markets, at `/markets/` since 2026-11-18.
PAGES_MOMENTUM = (("Screener", "markets/"), ("Positions", "positions.html"),
                  ("Journal", "journal.html"), ("Performance", "performance.html"))
#: WHAT SAYS « YOU CAN PRESS THIS » (Vincent, 2026-09-24): the rows of
#: Positions were links with nothing to show it.
CHEVRON = ('<svg class="chev" viewBox="0 0 9 15" aria-hidden="true">'
           '<path d="M1.5 1.5L7 7.5L1.5 13.5"></path></svg>')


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
    """`BTC LONG · #6` — what ties a line to its Telegram card.

    UN SEUL PRODUIT À L'ÉCRAN (Vincent, 2026-09-24) : les scénarios
    éprouvent le produit final, ils ne sont pas commentés dans son
    interface. La source d'un signal reste dans le journal et dans les
    périmètres de `performance`, jamais sur une ligne que Vincent lit.
    """
    return f'BTC {h(SIDES[sig["side"]])} · #{sig["n"]}'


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
        return FOLLOWED if _agent(sig) else OPEN
    if rec and rec["status"] == "closed":
        return ENDED if _agent(sig) else CLOSED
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
        for nom, page in (PAGES_MOMENTUM if ctx.get("momentum_live") else PAGES)
        #: THE SCREENER TAB appears once its page exists (Momentum Breakout
        #: Swing, mandate §7): the scans write it, not this render.
        if nom != "Screener" or ctx.get("screener"))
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
<title>Open Interests</title>
<link rel="stylesheet" href="{FONTS}"><style>{CSS}</style></head>
<body data-rendered="{0 if ctx.get('fixture') else ctx['rendered']}">
<div class="wrap">
<div class="top"><span class="marque">{MARQUE}</span>
<nav class="tabs desk">{tabs}</nav><span class="grow"></span>
<span class="dot{' warn' if snap['status']['system'] != 'online' else ''}"></span>
<span class="sec">{h(when(ctx['rendered'], ctx))}</span></div>
{fixture}{body}
</div>
<nav class="tabs mob">{tabs}</nav>
<script>{JS}</script></body></html>"""


def state_banner(snap) -> str:
    """The only banner: the system needs a look, and it says what is kept."""
    st = snap["status"]
    #: CE QUE ÇA CHANGE POUR LE LECTEUR, PAS LA CAUSE TECHNIQUE (Vincent,
    #: 2026-09-24) : la bannière nommait un registre incohérent. La cause
    #: reste dans le journal et dans les diagnostics.
    if st["system"] != "online":
        return ('<div class="banner crit"><b>Paused</b><span class="sec">'
                'Your positions are frozen where they were. Nothing will be '
                'closed and no new trade will be proposed until it is '
                'fixed.</span></div>')
    if st["data"] != "up to date":
        return ('<div class="banner"><b>No price yet</b><span class="sec">'
                'The last hourly candle has not arrived. Your positions are '
                'kept exactly as they were.</span></div>')
    return ""


# -- Positions -------------------------------------------------------------------

def _pct(valeur, bas, haut) -> float:
    """Where a price sits between the stop and the target, 0 to 1. The axis
    always runs from the loss to the gain, whichever side the trade is."""
    etendue = D(haut) - D(bas)
    if not etendue:
        return 0.0
    part = float((D(valeur) - D(bas)) / etendue)
    return min(1.0, max(0.0, part))


def plan_bar(plan, prix, *, haut=False, ici="current price") -> str:
    """THE TRADE, DRAWN (Vincent, 2026-09-24): stop, entry and target on one
    axis, the current price as the dot, the travelled ground coloured by its
    sign. Three figures already on the screen, one picture.

    A driver version without a take profit has no axis to draw on: the
    figures stay, the bar does not appear rather than being invented.
    """
    if plan is None or plan.get("target") is None or prix is None:
        return ""
    bas, haut_px = plan["stop"], plan["target"]
    entree, ou = _pct(plan["fill"], bas, haut_px), _pct(prix, bas, haut_px)
    gagne = ou >= entree
    a, b = sorted((entree, ou))
    style = "" if not haut else ' style="height:10px"'
    return (f'<div class="bar"{style}>'
            f'<i style="left:{a:.1%};right:{1 - b:.1%};'
            f'background:{"#2F6B4A" if gagne else "#8E3A4E"}"></i>'
            f'<u style="left:{entree:.1%}"></u>'
            f'<b style="left:{ou:.1%}"></b></div>'
            f'<div class="legend"><div>{h(fmt_int(bas))}<span>stop</span></div>'
            f'<div class="m">{h(fmt_int(prix))}<span>{ici}</span></div>'
            f'<div class="e">{h(fmt_int(haut_px))}<span>target</span></div></div>')


def position_row(sig, ctx, *, frais=True, marche=None) -> str:
    """One open position: what it is worth now, where it stands in its
    plan, and the price it was entered at.

    LE PRIX COURANT EST CELUI DU MARCHÉ, PAS CELUI DE LA POSITION (Vincent,
    2026-09-24) : une position ouverte depuis la dernière clôture 1h n'a
    pas encore de prix à elle, et montrer son entrée sous l'étiquette
    « current price » serait faux.
    """
    rec = sig["recorded"]
    montant, classe, petit = amount_of(sig)
    prix = marche or rec.get("last_price") or rec["fill"]
    #: UN PRIX QUI N'ARRIVE PLUS N'EST PAS LE PRIX MAINTENANT (Vincent,
    #: 2026-09-23) : la légende le dit, sur la barre comme ailleurs.
    return f'''<a class="item" href="trade-{sig['n']}.html"><div class="row">
<span><span class="name">{identity(sig)}</span>
<span class="sec" style="display:block;margin-top:3px">entry {h(fmt_int(rec["fill"]))}</span></span>
<span class="grow"></span>
<span class="right"><span class="v {classe}{' small' if petit else ''}">{h(montant)}</span></span>
{CHEVRON}</div>{plan_bar(rec, prix, ici="current price" if frais else "last seen")}</a>'''


def pending_row(sig, ctx) -> str:
    return f'''<a class="item" href="trade-{sig['n']}.html"><div class="row">
<span class="name">{identity(sig)}</span><span class="grow"></span>
<span class="right"><span class="v small warn">{TO_APPROVE}</span>
<span class="sec">decide in Telegram · {h(when(sig["expires"], ctx))}</span></span>
{CHEVRON}</div></a>'''


def _momentum_home(snap, ctx) -> str:
    from openinterests.market import chart
    from openinterests.app import web
    live = ctx["momentum_live"]
    corps = web.CSS + web.positions_body(
        live["fiches"], marks=live["marks"],
        candles_of=lambda f: chart.load_candles(live["root"], f["instrument"]))
    return shell("Positions", "Positions", state_banner(snap) + corps + '<div class="tail"></div>',
                 snap, ctx)


def page_home(snap, ctx) -> str:
    #: MOMENTUM'S POSITIONS once the EMA pilot is retired (Vincent, 2026-10-04:
    #: the page said « Nothing open » while AAVE was held on Testnet).
    if ctx.get("momentum_live") and not views(snap)["open"] and not views(snap)["pending"]:
        return _momentum_home(snap, ctx)
    v = views(snap)
    ouvertes, attente = v["open"], v["pending"]
    risque = sum((D(s["recorded"]["stop_loss_gross"]) for s in ouvertes), D(0))
    latent = sum((D(s["recorded"]["unrealized"]) for s in ouvertes
                  if s["recorded"].get("unrealized") is not None), D(0))
    frais = snap["status"]["data"] == "up to date"
    titre = ("Nothing open" if not ouvertes else
             f"{len(ouvertes)} trade{'s' if len(ouvertes) > 1 else ''} open")
    entete = f'<div class="hero"><h1>{titre}</h1>'
    if ouvertes:
        entete += (f'<div class="kpi"><span class="v '
                   f'{"pos" if latent > 0 else "neg" if latent < 0 else "neu"}">'
                   f'{h(fmt_usd(latent))}</span>'
                   f'<span class="k">{"now" if frais else "last seen"}</span>'
                   f'<span class="grow"></span><span class="k n">'
                   f'{h(fmt_usd(-risque))} at the stops</span></div>')
    entete += "</div>"
    lignes = "".join(pending_row(s, ctx) for s in attente)
    #: NO MARKET BEFORE A CANDLE IS READ (`derive._market`), and a retired driver reads none: an empty journal — a
    #: fresh environment's first state (load bench L1, 2026-11-17) — has no price, never a failed render
    marche = (snap["market"] or {}).get("last_close")
    lignes += "".join(position_row(s, ctx, frais=frais, marche=marche)
                      for s in ouvertes)
    if not ouvertes and not attente:
        lignes = ('' if snap["strategy"].get("specialist") else
                  '<p class="note">The next signal comes from the next EMA '
                  'cross of a 1h candle.</p>')
    if snap["strategy"].get("specialist"):
        #: THE CATALOGUE IS ALWAYS ONE TOUCH AWAY (contract MVP 2 §1).
        lignes = (f'<p class="note"><a href="catalogue.html">'
                  f'{h(snap["strategy"]["display"])}</a> · '
                  f'{"watching BTC" if snap["strategy"]["status"] == "active" else "suspended"}'
                  f'</p>') + lignes
    corps = state_banner(snap) + entete + lignes + '<div class="tail"></div>'
    return shell("Positions", "Positions", corps, snap, ctx)


# -- Journal ----------------------------------------------------------------------

def journal_row(sig, ctx) -> str:
    montant, classe, petit = result_of(sig)
    #: EN ATTENTE : l'échéance, pas un qualificatif de résultat.
    #: DEUX LIGNES COURTES DE CHAQUE CÔTÉ : le nom se repliait sur sa
    #: marque, et le qualificatif coupait le montant en deux (2026-09-24).
    if waiting(sig):
        dessous = f'expires {h(when(sig["expires"], ctx))}'
    else:
        #: LE NET EN DOLLARS RESTE, À CÔTÉ ET JAMAIS À LA PLACE — et un
        #: signal non pris n'en porte pas : son résultat est hypothétique.
        dessous = (h(amount_of(sig)[0]) if kind_of(sig) == "taken"
                   else qualifier_of(sig))
    return f'''<a class="item" href="trade-{sig['n']}.html" data-kind="{kind_of(sig)}">
<div class="row"><span><span class="name">{identity(sig)}</span>
<span class="sec" style="display:block;margin-top:3px">{state_of(sig)}</span></span>
<span class="grow"></span>
<span class="right"><span class="v {classe}{' small' if petit else ''}">{h(montant)}</span>
<span class="sec" style="display:block">{dessous}</span></span>{CHEVRON}</div></a>'''


def page_journal(snap, ctx) -> str:
    sigs = sorted(snap["signals"], key=lambda s: -s["n"])
    #: MOMENTUM BREAKOUT'S PLANS in the same chips (mandate §7): approved
    #: without a declared execution counts in All only.
    fiches = sorted(ctx.get("momentum") or [], key=lambda f: f["scan_at"], reverse=True)
    if fiches:
        from openinterests.app import pages as mb
    genres = [kind_of(s) for s in sigs] + [mb.journal_kind(f) for f in fiches]
    pris = genres.count("taken")
    laisses = genres.count("untaken")
    chips = (f'<div class="chips">'
             f'<button type="button" class="on" data-filter="">All {len(genres)}</button>'
             f'<button type="button" data-filter="taken">Traded {pris}</button>'
             f'<button type="button" data-filter="untaken">Skipped {laisses}'
             f'</button></div>')
    note = ""
    if fiches and mb.incomplete_count(fiches):
        n = mb.incomplete_count(fiches)
        note = (f'<p class="note">{n} reference outcome{"s" if n > 1 else ""} '
                f'incomplete</p>')
    corps = ('<div class="hero" style="padding-bottom:14px"><h1>Journal</h1></div>'
             + note + chips
             + "".join(mb.journal_row(f) for f in fiches)
             + "".join(journal_row(s, ctx) for s in sigs)
             + '<div class="tail"></div>')
    return shell("Journal", "Journal", corps, snap, ctx)


# -- Performance -------------------------------------------------------------------

def _latent(sigs) -> "D":
    return sum((D(s["recorded"]["unrealized"]) for s in sigs
                if s["recorded"] and s["recorded"]["status"] == "open"
                and s["recorded"].get("unrealized") is not None), D(0))


def _ouvertes_ligne(ouvert, sigs) -> str:
    """What is still running, in dollars — never mixed with what closed."""
    if not ouvert["n"]:
        return ""
    latent = _latent(sigs)
    return (f'<div class="kv"><span class="k">{ouvert["n"]} still open</span>'
            f'<span class="grow"></span><span class="v '
            f'{"pos" if latent > 0 else "neg" if latent < 0 else "neu"}">'
            f'{h(fmt_usd(latent))}</span></div>')


def _skipped(perf, sigs) -> str:
    """The signals left alone: their hypothetical total, set apart, and
    named so — never added to what the trades taken gave."""
    non_pris = len([s for s in sigs if kind_of(s) == "untaken"])
    if not non_pris:
        return ""
    refuses, expires = perf["hypothetical"][REJECTED], perf["hypothetical"][EXPIRED]
    finis = refuses["n"] + expires["n"]
    somme = D(refuses["cum_r"]) + D(expires["cum_r"])
    return (f'<div class="kv"><span class="k">{non_pris} signal'
            f'{"s" if non_pris != 1 else ""} skipped<span class="sec" '
            f'style="display:block;margin-top:2px">never in the figure above'
            f'</span></span><span class="grow"></span>'
            f'<span class="v neu">{h(fmt_r(somme) if finis else "—")}</span></div>')


def _block(perf, sigs) -> str:
    """One block: what the closed trades gave, how they split, what is
    still open, and the skipped signals set apart.

    UN SEUL PÉRIMÈTRE À L'ÉCRAN (Vincent, 2026-09-24) : la page montrait
    « TEST RESULTS » puis « PAPER TRADES », c'est-à-dire le banc d'essai
    commenté dans le produit. Les trois périmètres restent dans le
    snapshot (`performance.live`, `.test`, `.all`) pour les diagnostics et
    le rejeu ; l'écran, lui, en montre un.
    """
    pris, ouvert = perf["taken"], perf["open"]
    if not pris["n"]:
        #: RIEN DE CLOS N'EST PAS RIEN : une position ouverte compte quand
        #: même comme une ligne, sans être présentée comme un résultat.
        return (f'<div class="hero" style="padding-top:0">'
                f'<div class="kpi"><span class="k">Nothing closed yet</span>'
                f'</div></div>') + _ouvertes_ligne(ouvert, sigs) \
            + _skipped(perf, sigs)
    gagnes, perdus = pris["wins"], pris["losses"]
    part = 100.0 * gagnes / max(1, gagnes + perdus)
    corps = [f'<div class="hero" style="padding-top:0">',
             f'<div class="big {"pos" if D(pris["net_usd"]) > 0 else "neg"}">'
             f'{h(fmt_usd(pris["net_usd"]))}</div>',
             f'<div class="kpi"><span class="k n">{h(fmt_r(pris["cum_r"]))}</span>'
             f'<span class="k">·</span><span class="k">{pris["n"]} trade'
             f'{"s" if pris["n"] != 1 else ""} closed</span></div>',
             f'<div class="split"><i style="width:{part:.0f}%;background:#3DD68C">'
             f'</i><i style="width:1.5%"></i><i style="flex-grow:1;'
             f'background:#F0616D"></i></div>',
             f'<div class="legend" style="margin-right:0"><div style="width:50%">'
             f'<span style="font-size:14.5px;color:#9299A3">{gagnes} won</span>'
             f'</div><div class="e" style="width:50%"><span style="font-size:14.5px;'
             f'color:#9299A3">{perdus} lost</span></div></div></div>']
    return ("".join(corps) + _ouvertes_ligne(ouvert, sigs)
            + _skipped(perf, sigs))


def page_performance(snap, ctx) -> str:
    sigs = snap["signals"]
    if ctx.get("momentum_live"):
        #: MOMENTUM ONLY (Vincent, 2026-10-04): the trades taken and the plans'
        #: reference, never summed; the retired EMA pilot kept, folded.
        from openinterests.app import web
        live = ctx["momentum_live"]
        pilot = (f'<details class="fold"><summary><span class="t">Retired paper pilot (EMA)</span>'
                 f'<span class="grow"></span><span class="sec">'
                 f'{h(fmt_r(snap["performance"]["all"]["taken"]["cum_r"]))}</span>{CHEVRON}</summary>'
                 + _block(snap["performance"]["all"], sigs) + '</details>')
        corps = ('<div class="hero" style="padding-bottom:10px"><h1>Performance</h1>'
                 '<div class="kpi"><span class="k">Momentum Breakout</span></div></div>'
                 + web.CSS + web.performance_body(live["fiches"], live["summary"])
                 + (pilot if sigs else "") + '<div class="tail"></div>')
        return shell("Performance", "Performance", corps, snap, ctx)
    corps = ('<div class="hero" style="padding-bottom:10px"><h1>Performance</h1>'
             '</div>' + _block(snap["performance"]["all"], sigs)
             + '<div class="tail"></div>')
    return shell("Performance", "Performance", corps, snap, ctx)


# -- one page per signal ------------------------------------------------------------

#: LA COULEUR DE L'ÉTAT, ET SON POINT. Une pastille et un mot : ce que ce
#: trade EST, avant tout chiffre.
ETATS = {OPEN: ("pos", "#3DD68C"), CLOSED: ("neu", "#5C626C"),
         TO_APPROVE: ("warn", "#E9B44C"), NOT_TAKEN: ("neu", "#5C626C")}


def _hero_trade(sig, snap, ctx) -> str:
    """THE STATE FIRST, THEN THE RESULT, THEN THE PLAN (Vincent,
    2026-09-24): a pill says what this trade is, the money follows at the
    size of the page, and the R travels beside it — never instead of it."""
    rec, ref = sig["recorded"], sig["reference"]
    montant, classe, petit = (result_of(sig) if kind_of(sig) != "taken"
                              else amount_of(sig))
    etat, qualite = state_of(sig), qualifier_of(sig)
    couleur = ETATS.get(etat, ("neu", "#5C626C"))
    lignes = [f'<div class="state"><span class="p" style="background:'
              f'{couleur[1]}"></span><b class="{couleur[0]}">{h(etat.upper())}'
              f'</b></div>',
              f'<div class="hero" style="padding-top:12px">'
              f'<div style="display:flex;align-items:baseline;gap:10px">'
              f'<span style="font-size:26px;font-weight:600">BTC '
              f'{h(SIDES[sig["side"]])}</span><span class="sec n" '
              f'style="font-size:19px">#{sig["n"]}</span></div>',
              f'<div class="big {classe}">{h(montant)}</div>']
    seconde = qualite
    if rec and rec["status"] == "closed" and rec.get("r") is not None:
        seconde = (f'{h(fmt_r(rec["r"]))} · {qualite} · '
                   f'{_cause(sig, rec["exit_kind"])}')
    elif rec and rec["status"] == "open" and rec.get("unrealized_r") is not None:
        seconde = (f'{h(fmt_r(rec["unrealized_r"]))} · {qualite}'
                   + (f' · at {h(fmt_int(rec["last_price"]))}, '
                      f'1h close {h(when(rec["last_ts"], ctx))}'
                      if rec.get("last_ts") else ""))
    elif etat == TO_APPROVE:
        seconde = f'decide in Telegram before {h(when(sig["expires"], ctx))}'
    elif qualite == SIMULATED and ref and ref["status"] == "closed" \
            and ref.get("net") is not None:
        seconde = f'{h(fmt_usd(ref["net"]))} · {qualite}, never your P&amp;L'
    elif qualite == SIMULATED:
        seconde = f'{qualite} · no result yet'
    lignes.append(f'<div class="sec" style="font-size:16px;margin-top:10px">'
                  f'{seconde}</div>')
    if rec and rec["status"] == "open" and not rec.get("last_ts"):
        lignes.append(f'<div class="sec" style="margin-top:8px">no 1h candle has '
                      f'closed since the entry · first value at '
                      f'{h(when(snap["status"]["next_decision"], ctx))}</div>')
    return "".join(lignes) + "</div>"


def kv(cle, valeur) -> str:
    return (f'<div class="kv"><span class="k">{h(cle)}</span><span class="grow"></span>'
            f'<span class="v">{valeur}</span></div>')


def page_trade(sig, snap, ctx) -> str:
    """The plan, drawn and then listed — and NOT ONE line of the machine:
    no intention identifier, no driver name (Vincent, 2026-09-24)."""
    rec, ref = sig["recorded"], sig["reference"]
    plan = rec or ref
    #: LE RETOUR SUIT LE CHEMIN, ET L'ONGLET ACTIF AVEC LUI : la fiche
    #: montrait « Journal » en onglet même venue de Positions (relevé
    #: 2026-09-24).
    depuis = "Positions" if rec and rec["status"] == "open" else "Journal"
    retour = "index.html" if depuis == "Positions" else "journal.html"
    corps = [f'<a class="back sec" href="{retour}">‹ Back</a>',
             _hero_trade(sig, snap, ctx)]
    if plan and plan.get("target") is not None:
        fini = plan.get("status") == "closed"
        prix = ((plan.get("exit") if fini else plan.get("last_price"))
                or plan["fill"])
        ici = "exit" if fini else "current price"
        corps.append(f'<div style="padding:0 20px 24px">'
                     f'{plan_bar(plan, prix, haut=True, ici=ici)}</div>')
    if plan:
        corps.append(kv("Entry" if rec else "Asked for", h(fmt_int(plan["fill"]))))
        #: LA BARRE PORTE DÉJÀ LES DEUX PRIX : la ligne ne les répète pas.
        dessine = plan.get("target") is not None
        corps.append(kv("Loss at the stop",
                        f'<span class="neg">{h(fmt_usd(-D(plan["stop_loss_gross"])))}'
                        f'</span>' + ("" if dessine else
                                      f' · {h(fmt_int(plan["stop"]))}')))
        if dessine:
            corps.append(kv("Gain at the target",
                            f'<span class="pos">'
                            f'{h(fmt_usd(plan["target_gain_gross"]))}</span>'))
        else:
            corps.append(kv("Target", '<span class="neu">none</span>'))
        corps.append(kv("Size", f'{h(fmt_size(plan["size"]))} BTC · '
                                f'{h(fmt_cash(plan["notional"], 0))}'))
    if sig["decided_at"] and not waiting(sig):
        corps.append(kv(h(sig["decision_label"]), h(when(sig["decided_at"], ctx))))
    if rec and rec["status"] == "closed":
        corps.append(kv(ENDED if _agent(sig) else "Closed",
                        f'{h(when(rec["exit_ts"], ctx))} · '
                        f'{h(fmt_int(rec["exit"]))} · '
                        f'{_cause(sig, rec["exit_kind"])}'))
        corps.append(kv("Held", h(_held(rec["held_s"]))))
    if kind_of(sig) == "untaken" and ref and ref["status"] == "closed":
        corps.append(kv("Simulated exit", f'{h(when(ref["exit_ts"], ctx))} · '
                                          f'{h(fmt_int(ref["exit"]))} · '
                                          f'{_cause(sig, ref["exit_kind"])}'))
    if _agent(sig):
        #: THE SPECIALIST AND ITS VERSION (contract MVP 2 §6): what keeps the
        #: meaning of this recommendation.
        corps.append(kv("Specialist", h(f'{sig["driver"]["display"]} · '
                                        f'v{sig["driver"]["version"]}')))
    corps.append('<div class="tail"></div>')
    return shell(f'{state_of(sig)} #{sig["n"]}', depuis, "".join(corps),
                 snap, ctx)


def _held(seconds) -> str:
    """How long a trade stayed open, in the unit a human uses."""
    seconds = int(seconds)
    if seconds < 3600:
        return f"{max(1, round(seconds / 60))} min"
    return f"{round(seconds / 3600)} h"


# -- the site ---------------------------------------------------------------------

# -- the catalogue (contract MVP 2 §1, §5) -----------------------------------------

def page_catalogue(snap, ctx) -> str:
    """The specialist the user follows: its job, its universe, its risk per
    trade and its two counters — recommendations issued, trades executed
    after a decision — never summed. A banner only on an interruption."""
    from openinterests.specialists import families
    s = snap["strategy"]
    corps = ['<a class="back sec" href="index.html">‹ Back</a>',
             '<div class="hero"><h1>Specialists</h1></div>']
    if not s.get("specialist"):
        corps.append('<p class="note">No specialist is followed yet.</p>')
        return shell("Specialists", "", "".join(corps), snap, ctx)
    d = snap["driver"]
    siens = [x for x in snap["signals"] if x.get("plan") is not None
             and x["source"] == "live" and x["driver"]["strategy"] == s["id"]
             and x["proposal"] == "proposed"]
    executes = [x for x in siens if x["decision"] == APPROVED and x["recorded"]]
    etat = "Watching" if s["status"] == "active" else "Suspended"
    corps += [state_banner(snap),
              '<div id="stale" class="banner" hidden><span class="sec">Interrupted — '
              'the market has not been checked for more than ten minutes.</span></div>',
              f'<div style="padding:0 20px"><h2>{h(s["display"])}</h2>'
              f'<p>{h(families.get(d["family"]).JOB)}</p></div>',
              kv("Status", h(etat)), kv("Universe", h(", ".join(d["universe"]))),
              kv("Risk per trade", h(f"{fmt_cash(RISK_USD)} · 1 R")),
              kv("Recommendations issued", h(len(siens))),
              kv("Trades executed after a decision", h(len(executes))),
              '<div class="tail"></div>',
              '<script>(function(){var r=+document.body.dataset.rendered;'
              'if(r&&Date.now()/1000-r>600)document.getElementById("stale")'
              '.hidden=false;})();</script>']
    return shell("Specialists", "", "".join(corps), snap, ctx)


def views(snap) -> dict:
    sigs = snap["signals"]
    return {"signals": sigs,
            "open": [s for s in sigs if s["recorded"] and s["recorded"]["status"] == "open"],
            "pending": [s for s in sigs if s["decision"] == PENDING
                        and s["proposal"] == "proposed"]}


def render(snap, ctx) -> dict:
    fichiers = {"index.html": page_home(snap, ctx),
                "catalogue.html": page_catalogue(snap, ctx),
                "journal.html": page_journal(snap, ctx),
                "performance.html": page_performance(snap, ctx)}
    for s in snap["signals"]:
        fichiers[f"trade-{s['n']}.html"] = page_trade(s, snap, ctx)
    if ctx.get("momentum"):
        from openinterests.app import pages as mb
        from openinterests.account import profile
        root = (ctx.get("momentum_live") or {}).get("root")
        for f in ctx["momentum"]:
            #: the plan read with the profile: its risk said as a share of the allocated capital (2026-10-13)
            read = profile.attach(root, f) if root is not None else f
            fichiers[f"fiche-{f['plan_id']}.html"] = mb.fiche_page(read, snap, ctx)
    return fichiers


def write_site(fichiers: dict, out_dir, *, sole_owner_of=(), owned=()) -> None:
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
        #: A PAGE UNCHANGED IS NOT REWRITTEN (Momentum's 331 market pages, every minute).
        try:
            if cible.read_text(encoding="utf-8") == texte:
                continue
        except OSError:
            pass
        cible.parent.mkdir(parents=True, exist_ok=True)
        tmp = cible.with_name(cible.name + ".tmp")
        tmp.write_text(texte, encoding="utf-8")
        os.replace(tmp, cible)
    ecrits = {(racine / nom).resolve() for nom in fichiers}
    for dossier in sole_owner_of:
        for reste in sorted((racine / dossier).glob("*.html")):
            if reste.resolve() not in ecrits:
                reste.unlink()
    #: `owned`: GLOBS OF PAGES THIS RENDER WRITES WHENEVER THEY EXIST (Strategies, lot 4 review: a deleted strategy's
    #: page stayed served) — a file they match and this render did not write is removed; nothing else is touched
    #: NEVER OUTSIDE THE SITE, NEVER THROUGH A LINK (lot 4 review: a linked folder's page was removed outside it), and
    #: the folders it empties removed with it, up to the glob's first folder, never above (no directory left to list)
    base = racine.resolve()
    for motif in owned:
        top = racine / Path(motif).parts[0]
        for reste in sorted(racine.glob(motif)):
            rel = reste.relative_to(racine)
            if any((racine.joinpath(*rel.parts[:i + 1])).is_symlink() for i in range(len(rel.parts))):
                continue
            vrai = reste.resolve()
            if not reste.is_file() or vrai in ecrits or not vrai.is_relative_to(base):
                continue
            reste.unlink()
            dossier = reste.parent
            while dossier != top and top in dossier.parents and not any(dossier.iterdir()):
                dossier.rmdir()
                dossier = dossier.parent


def context(*, rendered, driver_sha, fixture=None, live_href="../index.html",
            screener=False, momentum=None, momentum_live=None) -> dict:
    """`momentum`: the Momentum Breakout plan fiches the Journal shows beside
    the pilot's signals (mandate §7); none, and every page is as before.
    `momentum_live` (root, fiches, summary, marks): Positions and Performance
    become Momentum's (the AAVE journey, Vincent 2026-10-04)."""
    return {"rendered": int(rendered), "driver_sha": driver_sha, "fixture": fixture,
            "live_href": live_href, "screener": screener, "momentum": momentum or [],
            "momentum_live": momentum_live}


def test_site(driver_bytes: bytes, driver_sha: str) -> dict:
    """The TEST scenarios under `test/`: the synthetic journal — both driver
    versions, a target reached, a stop, a rejection, an expiry, an
    invalidation, a current status unknown — and its paused variant."""
    from openinterests.simulation import fixtures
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
