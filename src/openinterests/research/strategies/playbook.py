"""THE PLAYBOOK OF THE FOUR PARTS (`docs/machine/IDEAS-MANDATE.md` §6; maquettes parcours 7): under Portfolio, one page
lists, switches on and changes the strategies.

- THE LIST: « Active » then « Inactive »; each row its name and, in grey, its side and unit (« Short · 4H »), its switch;
  the strategies of before listed « Inactive », readable, their switch greyed — they are no simple strategy; « + New
  strategy » at the bottom. No versions on screen.
- THE FICHE: its name and switch; its four parts in lines; « Size · Your risk settings »; « Evaluation · Not evaluated »;
  « Your trades », their number; « Edit » and « Duplicate ».
- THE BUILDER: Context · Setup · Trigger · Plan, the card's words; its name written from its reading and trigger until
  the user writes one; « Save », which serves the next ideas — never an idea born, an order or a position.

A renderer: it reads the store and the trades, never the ideas' folder; it decides nothing (the editor writes)."""
from __future__ import annotations

import json
from urllib.parse import quote
from html import escape as h

from openinterests.research.momentum_breakout import readings, ui
from openinterests.research.momentum_breakout.portfolio_page import nav as _nav

from . import document as doc
from . import starting, store

UNIT = {"4h": "4H", "Daily": "Daily"}
SYMBOL = {"above": ">", "below": "<", "at_least": "≥", "at_most": "≤"}


def _latest(root, ident) -> "dict | None":
    vs = store.versions(root, ident)
    return vs[-1] if vs else store.draft(root, ident)


def sub(d: dict) -> str:
    comp = d["result"]["composition"]
    return f"{comp['direction'].capitalize()} · {UNIT[comp['configuration']['timeframe']]}"


def switch(ident: str, on: bool, *, disabled: bool = False) -> str:
    return (f'<button type="button" role="switch" class="pbsw{" on" if on else ""}" data-sw="{h(ident)}" '
            f'aria-checked="{"true" if on else "false"}"{" disabled" if disabled else ""} aria-label="Active"></button>')


def page(root) -> str:
    """The Playbook's page: its way back to Portfolio, its title and its list, in the column of its fiche and Builder."""
    return (_nav("Playbook") + '<div class="pf">'
            + listing(root) + "</div>")


def listing(root) -> str:
    """THE LIST (§6.1): the simple strategies, Active then Inactive; those of before after them, greyed."""
    on = set(store.observed(root))
    simple, before = [], []
    for s in store.strategies(root):
        if "archived_at" in s:
            continue
        d = _latest(root, s["id"])
        if d is None:
            continue
        (simple if store.simple(root, s["id"]) else before).append((s, d))

    def row(s, d, href, end, words):
        #: THE ROWS OF THE ACCOUNT'S PAGES (Notifications' strategies): a card's row, the switch at its end
        return (f'<div class="prow pbrow" data-sid="{h(s["id"])}"><a class="pk" href="{h(href)}">{h(s["name"])}'
                + (f'<small>{h(words)}</small>' if words else "") + f'</a>{end}</div>')
    active = [row(s, d, f"strategies/{s['id']}/", switch(s["id"], True), sub(d)) for s, d in simple if s["id"] in on]
    rest = [row(s, d, f"strategies/{s['id']}/", switch(s["id"], False), sub(d)) for s, d in simple if s["id"] not in on]
    rest += [row(s, d, f"strategies/{s['id']}/edit/", switch(s["id"], False, disabled=True), "")
             for s, d in sorted(before, key=lambda x: x[0]["name"].lower())]
    def group(name, rows):
        return f'<div class="pgh"><span>{name}</span></div><section class="pcard">{"".join(rows)}</section>' if rows else ""
    return ('<div class="pbl">' + group("Active", active) + group("Inactive", rest)
            + '<a class="btn wide pbnew" href="strategies/new/">+ New strategy</a></div>' + JS)


def _part(c: dict) -> tuple:
    """A criterion as the card says it: `(words, under)` — a reading by its name and period, its measures under it; a
    measure by its name, period and comparison."""
    p = c["params"]
    if c["element"] == "m.reading":
        return f"{p['reading']} · {p['window']}", readings.FACTS[p["reading"]]
    if c["element"] == "m.level":
        return f"Price vs {p['level']} {SYMBOL[c['comparison']]} {c['values'][0]} %", ""
    from openinterests.research.momentum_breakout import columns
    unit = readings.unit_of(p["metric"], p["window"])
    return (f"{columns.METRICS[p['metric']]['name']}{' · ' + unit if unit else ''} {SYMBOL[c['comparison']]} "
            f"{c['values'][0]}"), ""


#: THE CONDITIONS' ROLES (Vincent, 2026-11-13): the former Context and Setup, judged alike, said as one part
CONDITION_ROLES = ("context", "precondition")


def parts_grouped(d: dict) -> list:
    """THE THREE PARTS IN LINES, the Conditions by Data's family: `[(part, family or "", words, under)]`."""
    from openinterests.research.momentum_breakout import readings
    conds = [c for c in d["selection"]["criteria"] if c.get("role") in CONDITION_ROLES]
    out = [("Conditions", fam, *_part(c)) for fam, cs in readings.by_family(conds) for c in cs]
    return out + [(k, "", v, under) for k, v, under in parts(d) if k != "Conditions"]


def parts(d: dict) -> list:
    """THE THREE PARTS IN LINES (§6.2; Conditions, Trigger, Plan since 2026-11-13), the card's words: `[(part, words)]`."""
    comp, crit = d["result"]["composition"], d["selection"]["criteria"]
    long = comp["direction"] == "long"
    out = [("Conditions", *_part(c)) for c in crit if c.get("role") in CONDITION_ROLES]
    t = next(c for c in crit if c.get("role") == "setup")
    out.append(("Trigger", f"{UNIT[comp['configuration']['timeframe']]} close {'above' if long else 'below'} the "
                           f"{t['params'].get('n', '20')}-candle {'high' if long else 'low'}", ""))
    pct = f"{float(comp['entry']['max_over']) * 100:g} %"
    out += [("Plan", f"Entry up to {pct} {'above' if long else 'below'} the trigger close", ""),
            ("Plan", "Stop " + stop_words(comp["stop"], long), ""),
            ("Plan", "Target " + target_words(comp["target"]), ""), ("Plan", f"Valid {comp['validity']['n']} candles", "")]
    return out


def stop_words(s: dict, long: bool) -> str:
    """§6.4's stop in the validated Builder's words."""
    from .levels import NAMES
    side = "under" if long else "above"
    return {"signal_extreme": f"{side} the trigger candle",
            "extreme_n": f"{side} the {s.get('n')}-candle {'low' if long else 'high'}",
            "level": f"{side} {s.get('period')} · {NAMES.get(s.get('level'), s.get('level'))}",
            #: A SHARE OF THE TRIGGER'S CLOSE, the plan's reference (`composer.stop_of`), never of the entry (GPT review)
            "share": f"{float(s.get('share') or 0) * 100:g} % {'below' if long else 'above'} the trigger close"}[s["kind"]]


def target_words(t: dict) -> str:
    from .levels import NAMES
    return f"{t['r']} R" if t["kind"] == "r_multiple" else f"{t['period']} · {NAMES.get(t['level'], t['level'])}"


def fiche(root, ident) -> str:
    """THE FICHE (§6.2)."""
    d = _latest(root, ident)
    name = store.name(root, ident)
    from openinterests.research import manual
    trades = sum(1 for m in manual.read(root) if (m.get("idea") or {}).get("strategy") == ident)
    groups, seen = {}, set()
    for k, fam, v, under in parts_grouped(d):
        #: THE CONDITIONS BY DATA'S FAMILY (Vincent, 2026-11-13): the family's name over its first line
        head = (f'<div class="pfam">{h(fam)}</div>' if fam and (k, fam) not in seen else "")
        seen.add((k, fam))
        groups.setdefault(k, []).append(head + f'<div class="prow"><span class="pk">{h(v)}'
                                        + (f'<small>{h(under)}</small>' if under else "") + "</span></div>")
    lines = "".join(f'<div class="pgh"><span>{h(k)}</span></div><section class="pcard">{"".join(rows)}</section>'
                    for k, rows in groups.items())
    lines += ('<div class="pgh"><span>Size</span></div><section class="pcard"><div class="prow"><span class="pk">'
              'Your risk settings</span></div></section><section class="pcard"><div class="prow"><span class="pk">'
              'Evaluation</span><span class="pv">Not evaluated</span></div>'
              #: ITS TRADES, ONLY THEIRS (review of the journeys, 2026-11-12: the whole Journal opened, even at 0): the
              #: Journal filtered by its name; none, nothing to open
              + (f'<a class="prow" href="/portfolio/journal/?origin={quote(name)}"><span class="pk">Your trades</span>'
                 f'<span class="pv">{trades} ›</span></a>' if trades else
                 '<div class="prow"><span class="pk">Your trades</span><span class="pv">0</span></div>')
              + '</section>')
    head = (f'<div class="pbh"><div class="ptitle">{h(name)}</div>'
            f'{switch(ident, ident in store.observed(root))}</div>'
            f'<div class="pbsub">{h(sub(d))}</div>')
    #: PAGE ACTIONS, COMPACT (aesthetic review of lot 1: two full-width buttons weighed more than the strategy itself)
    acts = (f'<div class="pbact"><a class="btn" href="strategies/{h(ident)}/simple/">Edit</a>'
            f'<a class="btn" href="strategies/{h(ident)}/duplicate/">Duplicate</a></div>')
    #: ITS ACTIONS UNDER ITS NAME (Vincent, 2026-11-13: « je ne vois même pas le bouton Éditer »), never at the bottom
    return f'{_nav("Playbook")}<div class="pf">{head}{acts}{lines}</div>' + JS


def builder(root, ident: "str | None", *, copy_of: "str | None" = None) -> str:
    """THE BUILDER OF THE FOUR PARTS (§6.4), the validated Builder's components (`builder_simple`): its fields from the
    strategy, a copy, or the defaults of a new one, its parts empty."""
    from . import builder_simple
    src = ident or copy_of
    base = _latest(root, src) if src and store.simple(root, src) else None
    name = store.name(root, ident) if ident else ""
    return builder_simple.page(root, ident, base, name=name, active=bool(ident) and ident in store.observed(root))


def files(root) -> dict:
    """The fiche and the Builder of each simple strategy, and the new strategy's Builder, at their addresses."""
    from .pages import CSS as LIST_CSS
    from openinterests.research.momentum_breakout import profile_page
    LIST_CSS = LIST_CSS + profile_page.CSS
    from . import builder_page, builder_simple
    from .pages import CSS as PAGES_CSS
    #: THE VALIDATED BUILDER'S STYLES, ITS OWN STACK (`builder_page`): never the account pages' rows over its rows
    BUILDER_CSS = PAGES_CSS + builder_page.CSS + builder_simple.CSS
    out = {"strategies/new/index.html": ui.shell("New strategy", "Portfolio", BUILDER_CSS + builder(root, None))}
    for s in store.strategies(root):
        if "archived_at" in s or not store.simple(root, s["id"]) or _latest(root, s["id"]) is None:
            continue
        out[f"strategies/{s['id']}/index.html"] = ui.shell(s["name"], "Portfolio", LIST_CSS + CSS + fiche(root, s["id"]))
        out[f"strategies/{s['id']}/simple/index.html"] = ui.shell(s["name"], "Portfolio",
                                                                  BUILDER_CSS + builder(root, s["id"]))
        out[f"strategies/{s['id']}/duplicate/index.html"] = ui.shell("New strategy", "Portfolio",
                                                                     BUILDER_CSS + builder(root, None, copy_of=s["id"]))
    return out


#: THE SWITCH: Active is observed — ideas, never a proposal (§6.3); the row re-reads its state from the answer
JS = """<script>(function(){document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest("[data-sw]");
if(!b||b.disabled)return;e.preventDefault();e.stopPropagation();var on=b.getAttribute("aria-checked")==="true";
b.disabled=true;fetch("/api/strategies/"+b.dataset.sw+"/"+(on?"unobserve":"observe"),{method:"POST",
headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:"{}"}).then(function(r){return r.json().then(function(j){
b.disabled=false;if(r.status!==200)return;var now=!!j.observed;b.classList.toggle("on",now);
b.setAttribute("aria-checked",now?"true":"false");});}).catch(function(){b.disabled=false;});},true);})();</script>"""

CSS = """<style>
.pbsw{flex:none;width:44px;height:26px;border-radius:13px;border:1px solid var(--oi-line2);background:var(--oi-raise);position:relative;cursor:pointer}
.pbsw::after{content:"";position:absolute;top:3px;left:3px;width:18px;height:18px;border-radius:50%;background:var(--oi-sub)}
.pbsw.on{background:rgba(74,222,128,.25);border-color:var(--oi-up)}.pbsw.on::after{left:21px;background:var(--oi-up)}
.pbsw[disabled]{opacity:.4;cursor:default}
.pbh{display:flex;align-items:center;gap:12px;padding-top:12px}.pbh .ptitle{flex:1;min-width:0;padding:0}

.pbsub{margin-top:2px;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.pbname{flex:1;min-width:0;min-height:46px;padding:0 12px;border-radius:10px;border:1px solid var(--oi-line2);background:#0E0E10;
 color:var(--oi-text);font:inherit;font-size:var(--oi-fs-xl);font-weight:600;letter-spacing:-.01em}
.pf .pgh{display:flex;justify-content:space-between;align-items:center}.pf .pfam{padding:10px 0 0;font-size:var(--oi-fs-xs);color:var(--oi-sub)}
.pbact{display:flex;gap:8px;margin-top:12px}.pbact .btn{width:auto;min-height:36px;padding:0 16px}.pbsave{width:100%;margin-top:16px}#sbsay:not(:empty){margin-top:12px}
.pf a.prow{color:inherit;text-decoration:none}
.pbl .pbrow{align-items:center}.pbl .pbrow a.pk{flex:1;min-width:0;color:inherit;text-decoration:none}
.pbl .pbnew{display:flex;align-items:center;justify-content:center;width:100%;margin-top:16px}.sbnone{color:var(--oi-sub)}
.sbr{align-items:center}.sbr .sbv{display:flex;justify-content:flex-end;flex:none}.sbr .sbv b{font-weight:600}
.sbi{flex-direction:column;align-items:stretch;gap:8px}.sbl{display:flex;gap:8px;align-items:center;min-width:0}
.pf select,.pf .sbv input,.sbl input{min-height:40px;min-width:0;padding:0 34px 0 12px;border-radius:10px;border:1px solid var(--oi-line2);
 background:#0E0E10 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%239A9AA0' stroke-width='2'%3E%3Cpath d='M7 10l5 5 5-5'/%3E%3C/svg%3E") no-repeat right 10px center/16px;
 color:var(--oi-text);font:inherit;font-size:var(--oi-fs-md);-webkit-appearance:none;appearance:none}
.pf .sbv input,.sbl input{width:96px;padding-right:12px;background-image:none;text-align:right;font-variant-numeric:tabular-nums}
.sbl select.wide{flex:1}.sbl select{flex:0 0 auto}
.sbadd,.sbx{flex:none;border:0;background:none;font:inherit;cursor:pointer}.sbadd{color:var(--oi-up);font-size:var(--oi-fs-sm);padding:0}
.sbx{width:40px;height:40px;color:var(--oi-sub);font-size:20px;line-height:1}
</style>"""
