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


#: Sentinel emitted immediately before the Full-data table. The output lint
#: (scripts/brief_lint.py) scans everything BEFORE it (narrative, incl. the
#: bias-check <details> body + change_note) and excludes the raw table onward.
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
    # Under the hood collapses: coverage + frame line stay ABOVE the sentinel
    # (inside the collapsed section); the raw data table sits below it.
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
    out.append(
        f"**Frame.** {m.dominant_block} Promotes otherwise: {m.promotion_check}"
    )
    out.append("")
    # Sentinel always emitted (the lint boundary), even when state is None and
    # there is no table to render — no false table claim, boundary preserved.
    out.append(FULL_DATA_SENTINEL)
    if state is not None:
        out.append(render_full_data(state))
    out.append("</details>")
    out.append("")
    out.append(
        f"Lexicon v{m.lexicon_version} · state: `{m.state_path}` · {m.frame_note}. "
        f"*Descriptive, not investment advice.*"
    )
    return "\n".join(out).rstrip() + "\n"
