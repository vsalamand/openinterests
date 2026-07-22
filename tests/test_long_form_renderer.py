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
    assert "Lexicon v0.5" in md
    assert "data/2026-07-16-1228Z-state.json" in md
    assert md.endswith("\n") and not md.endswith("\n\n")


def test_render_is_deterministic():
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    assert render_long_form(read) == render_long_form(read)


def test_renders_bias_check_and_frame_line():
    # The golden fixture now carries its real bias_check counter-arguments
    # (authored alongside the exemplar); this exercises the render logic
    # against the actual fixture content.
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    assert len(read.bias_check) >= 2
    md = render_long_form(read)
    # bias check section is in the body, before the levels
    assert "### Bias check" in md
    assert "The bear case: centralized funding still reads rich" in md
    assert "The bull case: the morning dip to 63,843 held" in md
    assert md.index("### Bias check") < md.index("### The levels that matter")
    # frame reasoning renders after Under the hood (not in the linted body)
    assert "**Frame.**" in md
    assert "Auction-market holds: balance at the weekly POC" in md
    assert md.index("### Under the hood") < md.index("**Frame.**")


def test_empty_bias_check_renders_no_heading():
    # Mutate an in-memory copy to exercise the empty-bias_check render branch
    # without depending on the golden fixture's (now non-empty) bias_check.
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    read.bias_check = []
    md = render_long_form(read)
    assert "### Bias check" not in md
