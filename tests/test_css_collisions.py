"""NO ACCIDENTAL CSS COLLISION (overall review 52, étage 2; Vincent, 2026-11-10: « protège contre les collisions
involontaires constatées. N'ajoute pas de contrôle qui interdit les variantes CSS normales »).

What it catches, and only that: a plain class rule — `.name{…}`, outside any media query — written in two
stylesheets that reach the same page, giving the same property two different values. That is the collision met
before (`.pchips`, `.pmenu`, `.prow`, `.pseg`, a chevron 8 px in one module and 14 px in another): two modules naming
two different things alike, the later one silently restyling the other's. Variants stay free: a modifier
(`.name.on`), a context (`.x .name`), a media query, a rule that only adds properties the other does not set.

Which stylesheets share a page: the common `oi.css` (`ui.assets`) is on every page; each page module's own
`<style>` is added to it; Notifications carries the Profile's sheet with its own."""
from __future__ import annotations

import importlib
import re

#: THE COMMON SHEET, in its order (`ui.assets`): every page loads it
BUNDLE = (("app.ui", "CSS"), ("app.market_page", "CSS"), ("app.columns", "CSS"),
          ("app.columns", "POP_CSS"), ("app.markets_filters", "CSS"),
          ("app.asset_page", "CSS"), ("app.your_trades", "CSS"))
#: A PAGE MODULE'S OWN SHEET, added to the common one on its pages
#: (`web.CSS` is the former plan page's, served by the paper dashboard's own shell: never with the common sheet)
PAGE_SHEETS = (("app.profile_page", "CSS"), ("app.trade_view", "CSS"),
               ("app.strategy_pages", "CSS"), ("app.notifications_page", "CSS"))
#: SHEETS ONE PAGE CARRIES TOGETHER beyond the common one (Notifications: the Profile's and its own)
TOGETHER = ((("app.profile_page", "CSS"), ("app.notifications_page", "CSS")),)


def _sheet(mod: str, attr: str) -> str:
    css = getattr(importlib.import_module("openinterests." + mod), attr)      # under the package (step 3: app/)
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return re.sub(r"</?style>", "", css)


def _outside_media(css: str) -> str:
    out, i = [], 0
    while (k := css.find("@media", i)) >= 0:
        out.append(css[i:k])
        j, depth = css.index("{", k) + 1, 1
        while depth:
            depth += {"{": 1, "}": -1}.get(css[j], 0)
            j += 1
        i = j
    out.append(css[i:])
    return "".join(out)


def plain_rules(css: str) -> dict:
    """`{".name": {property: value}}` of the plain class rules outside media queries, declarations merged in order."""
    rules: dict = {}
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", _outside_media(css)):
        decls = {}
        for d in body.split(";"):
            if ":" in d:
                k, v = d.split(":", 1)
                decls[k.strip().lower()] = re.sub(r"\s+", " ", v.strip().lower())
        for s in re.split(r",(?![^(]*\))", selectors):
            s = s.strip()
            #: A CLASS UNDER ITS PAGE'S ROOTS (`columns.scoped`, `:where`) reaches that page alone: read with its roots
            if re.fullmatch(r"\.[\w-]+(:where\([^)]*\))?", s):
                rules.setdefault(s, {}).update(decls)
    return rules


def collisions(a: str, b: str) -> list:
    ra, rb = plain_rules(a), plain_rules(b)
    pairs = [(x, y) for x in ra for y in rb if x.split(":")[0] == y.split(":")[0]
             and (x == y or not (":" in x and ":" in y))]          # two different scopes never meet on one element's page
    return sorted(f"{x if x == y else f'{x} / {y}'} {prop}: {ra[x][prop]} | {rb[y][prop]}"
                  for x, y in pairs for prop in ra[x].keys() & rb[y].keys() if ra[x][prop] != rb[y][prop])


def _pairs():
    bundle = [(m, _sheet(*m)) for m in BUNDLE]
    for i, (ma, a) in enumerate(bundle):
        for mb, b in bundle[i + 1:]:
            if ma[0] != mb[0]:
                yield ma, a, mb, b
    for mp in PAGE_SHEETS:
        page = _sheet(*mp)
        for mb, b in bundle:
            yield mb, b, mp, page
    for ma, mb in TOGETHER:
        yield ma, _sheet(*ma), mb, _sheet(*mb)


def test_no_plain_class_gets_two_values_on_one_page():
    found = [f"{'.'.join(ma)} × {'.'.join(mb)} — {c}" for ma, a, mb, b in _pairs() for c in collisions(a, b)]
    assert found == [], "\n".join(found)


def test_the_guard_sees_a_collision_and_lets_a_variant_pass():
    #: the collision met before: one name, two meanings
    assert collisions(".chev{width:8px;stroke:#6e6e6a}", ".chev{width:14px;fill:none}") == [".chev width: 8px | 14px"]
    #: variants are free: a modifier, a context, a media query, another property
    assert collisions(".pill{color:red}", ".pill.on{color:green}.row .pill{color:blue}"
                      "@media(min-width:900px){.pill{color:white}}.pill{margin:0}") == []
    #: a class under its page's roots still meets the common one, and its own page's other sheet; never another page's
    assert collisions(".mk{gap:1px}", ".mk:where(.a,.a *),.b{gap:2px}") == [".mk / .mk:where(.a,.a *) gap: 1px | 2px"]
    assert collisions(".mk:where(.a,.a *){gap:1px}", ".mk:where(.a,.a *){gap:2px}") == [".mk:where(.a,.a *) gap: 1px | 2px"]
    assert collisions(".mk:where(.a,.a *){gap:1px}", ".mk:where(.b,.b *){gap:2px}") == []
