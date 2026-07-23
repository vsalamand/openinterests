from __future__ import annotations

from openinterests.read import Read, Level
from openinterests.renderers.audit import render_coverage, render_full_data

_ARROW = {"up": "↑", "down": "↓"}

#: Ladder candidates: (path under `structure`, label). Order = dedupe priority —
#: when two levels sit within _LADDER_DEDUPE_PCT of each other the earlier
#: (more-watched) entry wins. Labels stay lexicon vocabulary, lowercase, no
#: acronyms, so the ladder passes the output lint unchanged.
_LADDER_CANDIDATES = [
    (("vp_week", "vah"), "weekly value-area high"),
    (("vp_week", "poc"), "weekly point of control"),
    (("vp_week", "val"), "weekly value-area low"),
    (("pdh",), "prior day high"),
    (("pdl",), "prior day low"),
    (("vp_comp30", "vah"), "30-day value-area high"),
    (("vp_comp30", "poc"), "30-day point of control"),
    (("vp_comp30", "val"), "30-day value-area low"),
]
_LADDER_DEDUPE_PCT = 0.15
_LADDER_PER_SIDE = 3


def render_key_levels(state: dict | None) -> list[str]:
    """The scannable price ladder that opens the brief: spot + nearby levels.

    Built deterministically from the facts file, not the LLM read, so spot and
    the map are always visible even when the narrative buries them. Returns []
    when the state carries no spot (the brief then falls back to the validity
    line's spot display).
    """
    struct = (state or {}).get("structure") or {}
    spot = struct.get("spot_usd")
    if not isinstance(spot, (int, float)) or not spot:
        return []
    picked: list = []
    for path, label in _LADDER_CANDIDATES:
        node = struct
        for key in path:
            node = node.get(key) if isinstance(node, dict) else None
        if not isinstance(node, (int, float)):
            continue
        if any(abs(node - price) / spot * 100 < _LADDER_DEDUPE_PCT
               for price, _ in picked):
            continue
        picked.append((node, label))
    above = sorted((p for p in picked if p[0] > spot))[:_LADDER_PER_SIDE]
    below = sorted((p for p in picked if p[0] <= spot), reverse=True)[:_LADDER_PER_SIDE]
    lines = ["### Key levels"]
    for price, label in reversed(above):
        lines.append(f"↑ {price:,.0f} · {label}")
    lines.append(f"**● {spot:,.0f} · spot**")
    for price, label in below:
        lines.append(f"↓ {price:,.0f} · {label}")
    lines.append("")
    return lines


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
    ladder = render_key_levels(state)
    # The ladder already shows spot prominently; repeating the LLM's spot
    # display in the validity note would just re-bury it in italics. Keep the
    # spot display only as the no-state fallback.
    validity = (f"*{v.snapshot} {v.horizon}*" if ladder
                else f"*{v.snapshot} {v.horizon} {v.spot_display}*")
    # The ladder sits flush under the title — no blank lines inside the top
    # block, so the whole map + spot fits one phone screen.
    out = [f"# Edge Brief · {m.datetime_display}"]
    out += ladder if ladder else [""]
    out += [
        f"## {read.bias}",
        validity,
        "",
        # The verdict is the TL;DR: render its short sentences as airy lines
        # (preserve the line breaks) rather than one dense bold blob.
        read.verdict.prose.replace("\n", "  \n"),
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
