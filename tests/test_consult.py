"""Ad-hoc consultation runner: every voice asked, one failure never blocks."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "analysis"))

from consult import CONSULT_PROMPT, run_consult  # noqa: E402


def _doc(tmp_path):
    p = tmp_path / "2026-08-09-topic.md"
    p.write_text("# Question\nLe contexte. 1. La question ?\n")
    return p


def test_every_voice_is_asked_and_a_dead_one_never_blocks(tmp_path):
    seen, lines = [], []

    def voices(env):
        def ok(prompt, doc):
            seen.append((prompt, doc))
            return "Position: oui."

        def dead(prompt, doc):
            raise RuntimeError("429 quota")

        return [("claude", ok), ("gemini", dead), ("grok", ok)]

    rc = run_consult(_doc(tmp_path), {}, reviewers_fn=voices,
                     out=lines.append)
    text = "\n".join(lines)
    assert rc == 0
    assert len(seen) == 2 and seen[0][0] == CONSULT_PROMPT
    assert "La question ?" in seen[0][1]
    assert "## claude" in text and "## gemini" in text and "## grok" in text
    assert "voice failed: RuntimeError: 429 quota" in text
    assert "2/3 voices answered." in text


def test_all_voices_dead_returns_nonzero(tmp_path):
    def voices(env):
        return [("claude", lambda p, b: (_ for _ in ()).throw(RuntimeError("x")))]

    rc = run_consult(_doc(tmp_path), {}, reviewers_fn=voices, out=lambda s: None)
    assert rc == 1


def test_the_comex_lens_swaps_the_prompt_and_title(tmp_path):
    from consult import COMEX_PROMPT, run_consult
    seen, lines = [], []

    def voices(env):
        return [("claude", lambda p, b: seen.append(p) or "NOTE: 4/5")]

    run_consult(_doc(tmp_path), {}, reviewers_fn=voices, out=lines.append,
                prompt=COMEX_PROMPT, title="Comex multi-IA")
    assert seen == [COMEX_PROMPT]
    assert "NOTE: x/5" in COMEX_PROMPT      # the parseable score contract
    assert lines[0].startswith("# Comex multi-IA — ")


def test_vendors_filter_restricts_the_voices(tmp_path):
    from consult import run_consult
    doc = tmp_path / "q.md"
    doc.write_text("contexte + questions", encoding="utf-8")
    calls = []
    voices = [("Fable", lambda p, d: "a"), ("Grok (grok-4)", lambda p, d: "b"),
              ("Gemini", lambda p, d: "c")]
    lines = []
    rc = run_consult(doc, {}, reviewers_fn=lambda env: voices,
                     out=lines.append, vendors="grok,gemini")
    text = "\n".join(lines)
    assert rc == 0
    assert "## Grok (grok-4)" in text and "## Gemini" in text
    assert "## Fable" not in text
    assert "2/2 voices answered" in text
    # An unmatched filter fails loudly, never silently consults everyone.
    assert run_consult(doc, {}, reviewers_fn=lambda env: voices,
                       out=lines.append, vendors="claude-9") == 1


def test_research_lens_demands_falsifiable_form():
    from consult import RESEARCH_PROMPT
    assert "DÉTERMINISTE" in RESEARCH_PROMPT
    assert "setups/semaine" in RESEARCH_PROMPT
    assert "SURVENDU" in RESEARCH_PROMPT
