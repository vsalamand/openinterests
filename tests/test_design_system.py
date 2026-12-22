"""THE DESIGN SYSTEM HOLDS ON THE SERVED STYLESHEET (docs/DESIGN-SYSTEM.md §6, Vincent 2026-11-16: « il faut qu'on ait
un design system et qu'on le respecte »): a colour is a token of `:root`, a font size is a step of the scale. The debt
measured on 2026-11-16 is pinned VALUE BY VALUE: a hard-coded colour may only be one of these, at most as often as
today — a new value, or one written more often, fails, even if another disappears. Lower or remove an entry when a
surface is folded into the tokens."""
from __future__ import annotations

import re
from collections import Counter

from openinterests.app import ui

#: the hex colours written outside `:root`, and how often: 134 (41 values) on main 375f8747, 98 (38 values) since
#: framing 107's shell folded the former palette
#: RAISED BY FRAMING 88'S FIXES (C9, C11): the combined line and the OI quadrant reuse the pills' own up and down
#: backgrounds and borders (`.pill`, `.pill.short`, `.posblk`), no new value
HEX_DEBT = {
    "#06210F": 8, "#06240F": 1, "#0B0B0C": 1, "#0B0B0D": 3, "#0F0F11": 3, "#0F1A13": 2, "#121214": 6, "#12301D":
    1, "#13161D": 1, "#13241A": 3, "#17171A": 2, "#17171B": 1, "#1A1012": 1, "#1A1A1D": 2, "#1A1A1E": 1,
    "#1B1B1F": 3, "#1B2A20": 1, "#1C1C20": 6, "#1E3A28": 3, "#1F1F23": 2, "#26262B": 8, "#2A0710": 2, "#2A1418":
    3, "#2A2A30": 1, "#2E2E34": 3, "#3A1E24": 2, "#3A2228": 1, "#3A3A42": 3, "#4A4A52": 3, "#55555A": 1,
    "#5E5E5A": 3, "#5EE896": 1, "#7A7A76": 4, "#7AB8FF": 1, "#B8B8B2": 2, "#F0C541": 7, "#F87171": 1, "#FC8C9C": 1}
#: no font size is written in pixels
PIXEL_FONT_DEBT: dict = {}
SCALE = {"xxs", "xs", "sm", "md", "lg", "xl", "phsm", "ph"}
#: AN INVENTORY TEST: it reads the whole served stylesheet, so every local control plays it (framing 91, lot 3)
PLAYED_BY_EVERY_CONTROL = True


def _css() -> str:
    return ui.assets()[ui.STYLE_FILE]


def _without_root(css: str) -> str:
    return re.sub(r":root\{[^}]*\}", "", css)


def _over(found: Counter, debt: dict) -> dict:
    return {v: n for v, n in found.items() if n > debt.get(v, 0)}


def test_no_new_colour_outside_the_tokens():
    found = Counter(h.upper() for h in re.findall(r"#[0-9A-Fa-f]{6}\b|#[0-9A-Fa-f]{3}\b", _without_root(_css())))
    assert _over(found, HEX_DEBT) == {}, "a hex colour outside :root: use a token of docs/DESIGN-SYSTEM.md §2"


def test_a_colour_swapped_for_a_new_value_is_refused():
    """The contract, not the count: one debt colour replaced by a new value keeps the total and still fails."""
    found = Counter(HEX_DEBT)
    found["#1C1C20"] -= 1
    found["#1C1C21"] += 1
    assert _over(found, HEX_DEBT) == {"#1C1C21": 1}


def test_no_new_font_size_outside_the_scale():
    css = _css()
    sizes = re.findall(r"font-size:\s*([^;}]+)", css) + [
        m.group(1) for m in re.finditer(r"font:\s*(?:\d{3}\s+)?(\d+px)", css)]
    pixels = Counter(s.strip() for s in sizes if re.fullmatch(r"\s*\d+(\.\d+)?px\s*", s))
    assert _over(pixels, PIXEL_FONT_DEBT) == {}, "a font size in pixels: use --oi-fs-* (docs/DESIGN-SYSTEM.md §2)"
    named = set(re.findall(r"--oi-fs-([a-z]+)", css))
    assert named <= SCALE, named - SCALE


def test_the_tokens_the_document_names_are_served():
    root = re.search(r":root\{([^}]*)\}", _css()).group(1)
    for token in ("bg", "panel", "raise", "chip", "line", "line2", "text", "soft", "sub", "dim", "up", "down", "amber",
                  "blue", "hover", "div", "field", "check", "long", "short", "logo", "scrim", "shadow", "font", "nav", "tape",
                  *(f"r-{r}" for r in ("tag", "sm", "md", "lg", "xl")), *(f"fs-{s}" for s in SCALE)):
        assert f"--oi-{token}:" in root, token
