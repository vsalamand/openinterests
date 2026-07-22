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
        "### The story",
    ]
    for block in read.story:
        out.append(block.prose)
        out.append("")
    if read.bias_check:
        out.append("### Bias check")
        for block in read.bias_check:
            out.append(block.prose)
            out.append("")
    out.append("### The levels that matter")
    for lv in read.levels:
        out.append(_level_line(lv))
        out.append("")
    out.append("### Under the hood")
    if state is not None:
        out.append(render_coverage(state))
    if read.visuals:
        kinds = " · ".join(vs.kind for vs in read.visuals)
        out.append(f"Fixed visuals: {kinds}.")
    if state is not None:
        out.append("")
        out.append(render_full_data(state))
    out.append("")
    out.append(
        f"**Frame.** {m.dominant_block} Promotes otherwise: {m.promotion_check}"
    )
    out.append("")
    out.append(
        f"Lexicon v{m.lexicon_version} · state: `{m.state_path}` · {m.frame_note}. "
        f"*Descriptive, not investment advice.*"
    )
    return "\n".join(out).rstrip() + "\n"
