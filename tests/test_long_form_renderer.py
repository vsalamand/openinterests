from __future__ import annotations
from pathlib import Path

from openinterests.read import load_read
from openinterests.renderers.long_form import render_long_form

FIX = Path(__file__).resolve().parent / "fixtures"


def test_renders_required_sections_and_content():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    md = render_long_form(read)
    assert md.startswith("# Edge Brief · Jul 16, 2026, 12:28 UTC (8:28am ET)")
    assert "## Balance into the print, map unchanged" in md
    assert "### The story" in md
    assert "### The levels that matter" in md
    assert "### Under the hood" in md
    # verdict is bold
    assert "**The auction spent the morning balancing" in md
    # level head line, verbatim shape
    assert "**↑ 65,450 · 2.0% away ($64,146 vs $65,450).**" in md
    assert "**↓ 63,700 · 0.7% away ($64,146 vs $63,700).**" in md
    # footer carries lexicon version + state path (lint requirement)
    assert "Lexicon v0.4" in md
    assert "data/2026-07-16-1228Z-state.json" in md
    assert md.endswith("\n") and not md.endswith("\n\n")


def test_render_is_deterministic():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    assert render_long_form(read) == render_long_form(read)
