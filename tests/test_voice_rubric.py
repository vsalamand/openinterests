from pathlib import Path

RUBRIC = Path(__file__).resolve().parent.parent / "docs" / "voice-rubric.md"


def test_rubric_has_required_sections_and_anchors():
    text = RUBRIC.read_text(encoding="utf-8")
    assert "## Rubric" in text
    assert "## Craft anchors" in text
    # at least two attributed craft-anchor excerpts (source named in parentheses or after an em dash)
    anchors = [ln for ln in text.splitlines() if ln.strip().startswith(">")]
    assert len(anchors) >= 2, "need >= 2 quoted craft-anchor excerpts"
    # each anchor must name a source
    assert sum(("(" in a or "—" in a) for a in anchors) >= 2
