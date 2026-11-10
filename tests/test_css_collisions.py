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
BUNDLE = (("momentum_breakout.ui", "CSS"), ("momentum_breakout.market", "CSS"), ("momentum_breakout.columns", "CSS"),
          ("momentum_breakout.columns", "POP_CSS"), ("momentum_breakout.markets_filters", "CSS"),
          ("momentum_breakout.asset_page", "CSS"))
#: A PAGE MODULE'S OWN SHEET, added to the common one on its pages
#: (`web.CSS` is the former plan page's, served by the paper dashboard's own shell: never with the common sheet)
PAGE_SHEETS = (("momentum_breakout.profile_page", "CSS"), ("momentum_breakout.trade_view", "CSS"),
               ("strategies.pages", "CSS"), ("strategies.notifications_page", "CSS"))
#: SHEETS ONE PAGE CARRIES TOGETHER beyond the common one (Notifications: the Profile's and its own)
TOGETHER = ((("momentum_breakout.profile_page", "CSS"), ("strategies.notifications_page", "CSS")),)


def _sheet(mod: str, attr: str) -> str:
    css = getattr(importlib.import_module("openinterests.research." + mod), attr)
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
        for s in selectors.split(","):
            s = s.strip()
            if re.fullmatch(r"\.[\w-]+", s):
                rules.setdefault(s, {}).update(decls)
    return rules


def collisions(a: str, b: str) -> list:
    ra, rb = plain_rules(a), plain_rules(b)
    return sorted(f"{name} {prop}: {ra[name][prop]} | {rb[name][prop]}"
                  for name in ra.keys() & rb.keys() for prop in ra[name].keys() & rb[name].keys()
                  if ra[name][prop] != rb[name][prop])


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
