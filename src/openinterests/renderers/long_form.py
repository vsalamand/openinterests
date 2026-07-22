from __future__ import annotations

from openinterests.read import Read, Level
from openinterests.renderers.audit import render_coverage, render_full_data

_ARROW = {"up": "↑", "down": "↓"}


def _level_line(lv: Level) -> str:
    arrow = _ARROW.get(lv.direction, "•")
    head = (
        f"**{arrow} {lv.trigger.display} · {lv.distance_pct.display}% away "
        f"(${lv.spot_ref.display} vs ${lv.trigger.display}).**"
    )
    return f"{head} {lv.prose_chain} *{lv.guardrail}*"


#: Sentinel marking the narrative/appendix boundary. The output lint
#: (scripts/brief_lint.py) scans everything BEFORE it (verdict + levels +
#: change_note + story + the bias-check <details> body) and excludes
#: everything from it onward — the whole "Under the hood" appendix: coverage,
#: the Frame line (IV/GEX/POC acronyms), and the raw data table.
FULL_DATA_SENTINEL = "<!-- FULL-DATA-TABLE -->"


def render_long_form(read: Read, state: dict | None = None) -> str:
    m, v = read.meta, read.validity
    out = [
        f"# Edge Brief · {m.datetime_display}",
        "",
        f"## {read.bias}",
        f"*{v.snapshot} {v.horizon} {v.spot_display}*",
        "",
        f"**{read.verdict.prose}**",
        "",
        # Levels promoted above the story — the 10-second scan.
        "### The levels that matter",
    ]
    for lv in read.levels:
        out.append(_level_line(lv))
        out.append("")
    out.append(f"**What changed:** {m.change_note}")
    out.append("")
    # Story stays VISIBLE; each block is its own well-spaced paragraph.
    out.append("### The story")
    for block in read.story:
        out.append(block.prose)
        out.append("")
    # Bias check collapses; each block its own spaced paragraph.
    if read.bias_check:
        out.append("<details>")
        out.append("<summary>Bias check</summary>")
        out.append("")
        for block in read.bias_check:
            out.append(block.prose)
            out.append("")
        out.append("</details>")
        out.append("")
    # Sentinel = the narrative/appendix boundary. Everything from here down is
    # the collapsed "Under the hood" appendix, excluded from the output lint's
    # number-reconciliation and acronym scan. Always emitted (the lint boundary)
    # even when state is None — no false table claim, boundary preserved.
    out.append(FULL_DATA_SENTINEL)
    out.append("")
    out.append("<details>")
    out.append("<summary>Under the hood — full data</summary>")
    out.append("")
    if state is not None:
        out.append(render_coverage(state))
        out.append("")
    if read.visuals:
        kinds = " · ".join(vs.kind for vs in read.visuals)
        out.append(f"Fixed visuals: {kinds}.")
        out.append("")
    # Frame reasoning is optional (lite leaves dominant_block empty) — guard it
    # so lite never prints "**Frame.**  Promotes otherwise: " with empty fields.
    if m.dominant_block.strip():
        out.append(
            f"**Frame.** {m.dominant_block} Promotes otherwise: {m.promotion_check}"
        )
        out.append("")
    if state is not None:
        out.append(render_full_data(state))
    out.append("</details>")
    out.append("")
    out.append(
        f"Lexicon v{m.lexicon_version} · state: `{m.state_path}` · {m.frame_note}. "
        f"*Descriptive, not investment advice.*"
    )
    return "\n".join(out).rstrip() + "\n"
