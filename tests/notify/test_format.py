from __future__ import annotations

import json
from pathlib import Path

from openinterests.notify.format import brief_to_telegram
from openinterests.read import load_read
from openinterests.renderers.long_form import render_long_form, FULL_DATA_SENTINEL

FIX = Path(__file__).resolve().parent.parent / "fixtures"


def _sample_brief() -> str:
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    state = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))
    return render_long_form(read, state)


def test_drops_data_table_appendix_and_sentinel():
    out = brief_to_telegram(_sample_brief())
    assert FULL_DATA_SENTINEL not in out
    assert "Under the hood" not in out
    assert "Descriptive, not investment advice" not in out


def test_unwraps_details_and_summary():
    out = brief_to_telegram(_sample_brief())
    assert "<details>" not in out
    assert "</details>" not in out
    assert "<summary>" not in out
    assert "</summary>" not in out
    # The bias-check summary label survives as a bold heading.
    assert "<b>Bias check</b>" in out


def test_bold_markdown_becomes_html_bold():
    out = brief_to_telegram(_sample_brief())
    assert "**" not in out
    assert "<b>" in out and "</b>" in out


def test_headings_become_bold_lines():
    md = "# Edge Brief\n\n**strong**\n\nplain text\n\n" + FULL_DATA_SENTINEL + "\ntable"
    out = brief_to_telegram(md)
    assert "<b>Edge Brief</b>" in out
    assert "<b>strong</b>" in out
    assert "table" not in out


def test_escapes_raw_angle_brackets_in_prose_but_keeps_own_tags():
    md = "## Heading\n\nprice a < b & c > d\n\n" + FULL_DATA_SENTINEL
    out = brief_to_telegram(md)
    assert "&lt;" in out and "&gt;" in out and "&amp;" in out
    assert "<b>Heading</b>" in out


def test_output_is_nonempty_narrative():
    out = brief_to_telegram(_sample_brief())
    assert len(out.strip()) > 100


def test_key_levels_ladder_survives_to_telegram():
    out = brief_to_telegram(_sample_brief())
    assert "<b>Key levels</b>" in out
    assert "<b>Spot 64,146</b>" in out
    # ladder appears before the bias headline
    assert out.index("Bias: Balance into the print") < out.index("<b>Key levels</b>")


def test_single_star_italics_become_html_italic():
    md = "## H\n\n*Snapshot taken minutes before the print.*\n\n" + FULL_DATA_SENTINEL
    out = brief_to_telegram(md)
    assert "<i>Snapshot taken minutes before the print.</i>" in out
    assert "*Snapshot" not in out


def test_fenced_ladder_becomes_pre_block():
    out = brief_to_telegram(_sample_brief())
    assert "<pre>" in out and "</pre>" in out
    assert "```" not in out
    # aligned rows survive inside the pre block
    # Editorial v2: the FIRST fence is the Decision Box; the ladder is a
    # later <pre> inside the appendix blockquote.
    pres = [p.split("</pre>", 1)[0] for p in out.split("<pre>")[1:]]
    assert any("Resistance" in p and "Support" in p for p in pres)
    assert any("Action  Flat between" in p for p in pres)
