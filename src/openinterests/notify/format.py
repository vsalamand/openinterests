from __future__ import annotations

import re

from openinterests.renderers.long_form import FULL_DATA_SENTINEL

_BOLD = re.compile(r"\*\*(.+?)\*\*", re.DOTALL)
_ITALIC = re.compile(r"(?<!\*)\*([^*\n]+)\*(?!\*)")
_SUMMARY = re.compile(r"<summary>(.*?)</summary>", re.DOTALL | re.IGNORECASE)
_HEADING = re.compile(r"^\s{0,3}#{1,3}\s+(.*)$")
_FENCE = re.compile(r"^```[a-z]*\n(.*?)^```$", re.DOTALL | re.MULTILINE)


def _escape(text: str) -> str:
    """Escape HTML specials so raw brief text can't inject tags. Ampersand first."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def brief_to_telegram(md: str) -> str:
    """Convert the brief markdown to the Telegram HTML narrative.

    Keep only the narrative before FULL_DATA_SENTINEL (drop the data-table
    appendix + footer). Unwrap <details>/<summary> (the summary label becomes a
    bold heading, e.g. "Bias check"). Escape raw <, >, & FIRST, then apply the
    light markdown -> Telegram HTML conversion so our own tags survive.
    """
    narrative = md.split(FULL_DATA_SENTINEL, 1)[0]

    # The editorial-v2 appendix becomes a Telegram EXPANDABLE BLOCKQUOTE —
    # genuinely collapsed on mobile, one tap to open (2026-08-05). Marked
    # with placeholders here, turned into real tags after escaping.
    narrative = re.sub(
        r'<details class="appendix">\s*<summary>(.*?)</summary>(.*?)</details>',
        lambda m: ("__BQ____BOLD__" + m.group(1).strip() + "__ENDBOLD__\n"
                   + m.group(2).strip() + "__ENDBQ__"),
        narrative, flags=re.DOTALL | re.IGNORECASE)

    # Unwrap remaining <details> wrappers; the <summary> label becomes bold.
    # Done on the raw markdown (before escaping) so the tags are recognised.
    narrative = _SUMMARY.sub(lambda m: f"__BOLD__{m.group(1).strip()}__ENDBOLD__", narrative)
    narrative = re.sub(r"</?details[^>]*>", "", narrative, flags=re.IGNORECASE)

    out_lines = []
    for line in narrative.splitlines():
        heading = _HEADING.match(line)
        if heading:
            out_lines.append(f"__BOLD__{heading.group(1).strip()}__ENDBOLD__")
        else:
            out_lines.append(line)
    text = "\n".join(out_lines)

    # Escape raw HTML specials in the brief prose BEFORE emitting our own tags.
    text = _escape(text)

    # Now convert the light markdown / placeholders into real Telegram tags.
    text = text.replace("__BOLD__", "<b>").replace("__ENDBOLD__", "</b>")
    text = _BOLD.sub(lambda m: f"<b>{m.group(1)}</b>", text)
    # Single-star italics (e.g. the validity note, level guardrails) — after
    # bold, so only genuine single-star pairs remain.
    text = _ITALIC.sub(lambda m: f"<i>{m.group(1)}</i>", text)

    # Fenced blocks (Decision Box, key-levels ladder) become monospace <pre>.
    text = _FENCE.sub(lambda m: f"<pre>{m.group(1).rstrip()}</pre>", text)

    # Appendix placeholders -> the expandable blockquote (after escaping,
    # so the tags survive; the chunk balancer knows how to split it).
    text = (text.replace("__BQ__", "<blockquote expandable>")
                .replace("__ENDBQ__", "</blockquote>"))

    # Collapse the runs of blank lines the unwrapping can leave behind.
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
