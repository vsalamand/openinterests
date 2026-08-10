from __future__ import annotations
from pathlib import Path

from openinterests.read import load_read
from openinterests.renderers.long_form import render_long_form
from openinterests.pointers import prose_number_tokens, num_key

FIX = Path(__file__).resolve().parent / "fixtures"


def _body(md: str) -> str:
    return md.split("Under the hood")[0]


def test_rendered_covers_original_numbers_and_sections():
    original = (FIX / "2026-07-16-1228Z-original-brief.md").read_text(encoding="utf-8")
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    rendered = render_long_form(read)

    # Strip parentheses first: the renderer's "(±x.x%)" distance form is
    # skip-listed for the lint, but the number is still displayed — coverage
    # should count it.
    def keys(txt):
        txt = txt.replace("(", " ").replace(")", " ")
        return {num_key(t) for t in prose_number_tokens(txt)}

    orig_keys = keys(_body(original))
    rend_keys = keys(_body(rendered))
    # The per-branch prose_chain no longer renders (compression, reader
    # review via Grok 2026-08-10) — its numbers restated the trigger/
    # target/stop atoms the plan line now carries as absolute prices.
    # Numbers that lived ONLY in those chains are cut by decision.
    chain_keys = keys(" ".join(lv.prose_chain or "" for lv in read.levels))
    missing = orig_keys - rend_keys - chain_keys
    assert not missing, f"numbers in original brief missing from render: {sorted(missing)}"

    for section in ("Flow & structure", "Trade plan"):
        assert section in rendered
