from __future__ import annotations
from pathlib import Path

from openinterests.read import Block, load_read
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
    # The shared golden fixture's bias_check content lands in a later task
    # (exemplar authoring); here we mutate an in-memory copy so this test can
    # exercise the render logic without depending on that fixture edit or
    # perturbing the other fixture-driven tests (coverage/lint/cli/elevated).
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    read.bias_check = [
        Block(
            prose=(
                "The bear case: centralized funding still reads rich at 0.0044% per 8h "
                "against 0.0012% on Hyperliquid, and the 25d skew is put-bid at +2.9 points "
                "on the 7-day — a rejection at the 64,100 point of control turns the 63,700 "
                "stops into the first domino."
            ),
        ),
        Block(
            prose=(
                "The bull case: the morning dip to 63,843 held above the 63,700 trigger and "
                "rotated straight back to value, and open interest trimmed 3.1% in 24h — "
                "leverage flushed, not built, leaving the 65,450 breakout the lighter path "
                "if the print surprises."
            ),
        ),
    ]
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
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    assert read.bias_check == []
    md = render_long_form(read)
    assert "### Bias check" not in md
