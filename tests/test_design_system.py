"""THE DESIGN SYSTEM HOLDS ON THE SERVED STYLESHEET (docs/DESIGN-SYSTEM.md §5, Vincent 2026-11-16: « il faut qu'on ait
un design system et qu'on le respecte »): a colour is a token of `:root`, a font size is a step of the scale. The debt
measured on 2026-11-16 can only go down; lower the ceilings when it does."""
from __future__ import annotations

import re

from openinterests.research.momentum_breakout import ui

#: measured on main 375f8747: 134 hex colours written outside `:root`, one font size in pixels (11 px)
HEX_OUTSIDE_TOKENS = 134
PIXEL_FONT_SIZES = 1
SCALE = {"xs", "sm", "md", "lg", "xl", "xxl"}


def _css() -> str:
    return ui.assets()[ui.STYLE_FILE]


def _without_root(css: str) -> str:
    return re.sub(r":root\{[^}]*\}", "", css)


def test_no_new_colour_outside_the_tokens():
    found = re.findall(r"#[0-9A-Fa-f]{6}\b|#[0-9A-Fa-f]{3}\b", _without_root(_css()))
    assert len(found) <= HEX_OUTSIDE_TOKENS, (
        f"{len(found)} hex colours outside :root (ceiling {HEX_OUTSIDE_TOKENS}): use a token of docs/DESIGN-SYSTEM.md §2")


def test_no_new_font_size_outside_the_scale():
    css = _css()
    sizes = re.findall(r"font-size:\s*([^;}]+)", css) + [
        m.group(1) for m in re.finditer(r"font:\s*(?:\d{3}\s+)?(\d+px)", css)]
    pixels = [s for s in sizes if re.fullmatch(r"\s*\d+(\.\d+)?px\s*", s)]
    assert len(pixels) <= PIXEL_FONT_SIZES, f"font sizes in pixels {pixels}: use --oi-fs-* (docs/DESIGN-SYSTEM.md §2)"
    named = set(re.findall(r"--oi-fs-([a-z]+)", css))
    assert named <= SCALE, named - SCALE


def test_the_tokens_the_document_names_are_served():
    root = re.search(r":root\{([^}]*)\}", _css()).group(1)
    for token in ("bg", "panel", "raise", "chip", "line", "line2", "text", "soft", "sub", "dim", "up", "down", "amber",
                  "blue", *(f"fs-{s}" for s in SCALE)):
        assert f"--oi-{token}:" in root, token
