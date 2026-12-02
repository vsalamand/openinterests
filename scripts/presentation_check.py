#!/usr/bin/env python3
"""THE LIST BEFORE PRESENTING TO VINCENT, APPLIED BY THE TOOL (Vincent, 2026-11-15: « je veux surtout que cette règle soit
complètement intégrée et durable […] ça vaut pour toutes les règles d'améliorations de la livraison et de la qualité »;
the skill `qualite`, « Avant de présenter à Vincent — la liste », its one home since the delivery page was retired on
2026-11-27).

    python3 scripts/presentation_check.py list       the list, as the skill `qualite` holds it
    python3 scripts/presentation_check.py hook       Claude Code's PreToolUse hook on `Artifact` (event JSON on stdin)

As a hook: a page that asks Vincent a decision, a validation or a ratification is refused (exit 2, the reason and the list
on stderr, which Claude reads) unless it carries its box `id="oi-checklist"` with one line `data-check="<key>"` per key of
the list, each holding text. Any other page passes. The hook never blocks on its own failure: unreadable input, a
missing file or list, it lets the publication go (exit 0). Python 3.9: the Mac's own `python3` runs it."""
from __future__ import annotations

import json
import re
import sys
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOME = Path(".claude") / "skills" / "qualite" / "SKILL.md"
START, END = "<!-- checklist -->", "<!-- /checklist -->"
#: A PAGE THAT ASKS VINCENT TO DECIDE — any word of deciding, validating, ratifying, choosing, approving or recommending
#: (Codex's review: « peux-tu valider » passed); a page saying none of them asks nothing
ASKS = re.compile(r"(décision|décide|valid|ratifi|tranch|choisi|choix|approuv|recommand|arbitr)", re.I)


def checklist(root=ROOT) -> list:
    """`[(key, text)]`, the list between its markers in the skill `qualite`."""
    doc = (Path(root) / HOME).read_text(encoding="utf-8")
    body = doc.split(START, 1)[1].split(END, 1)[0]
    return [(m.group(1), m.group(2).strip()) for m in re.finditer(r"^- `([a-z]+)` — (.+)$", body, re.M)]


def said(root=ROOT) -> str:
    """The list as the session reads it."""
    return "\n".join(f"- `{k}` — {t}" for k, t in checklist(root))


def _text(html: str) -> str:
    return unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", html))))


class _Box(HTMLParser):
    """The text of each `data-check` line INSIDE the element `id="oi-checklist"` (Codex's review: lines elsewhere on the
    page counted for an empty box)."""
    VOID = {"br", "img", "hr", "input", "meta", "link", "source", "wbr", "col", "area", "base", "embed", "param", "track"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth, self.lines, self.key, self.key_depth = 0, {}, None, 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.depth == 0:
            if a.get("id") == "oi-checklist" and tag not in self.VOID:
                self.depth = 1
            return
        if tag in self.VOID:
            return
        self.depth += 1
        if self.key is None and a.get("data-check"):
            self.key, self.key_depth = a["data-check"], self.depth
            self.lines.setdefault(self.key, "")

    def handle_endtag(self, tag):
        if self.depth == 0 or tag in self.VOID:
            return
        if self.key is not None and self.depth == self.key_depth:
            self.key = None
        self.depth -= 1

    def handle_data(self, data):
        if self.key is not None:
            self.lines[self.key] += data


def missing(html: str, keys) -> list:
    """The keys whose line is absent or empty in the page's box; every key when there is no box."""
    box = _Box()
    box.feed(html)
    return [k for k in keys if not box.lines.get(k, "").strip()]


#: A PAGE OF SCREENS (an image) ASKING A VALIDATION NAMES ITS PRODUCT DESIGN REVIEW on its « revue » line (Vincent,
#: 2026-11-29: « Je veux une review de product design sur ces écrans. Ça devrait être dans le process automatique
#: aussi »): the independent review of the skill `revue-produit-ux`, §8, its score said
#: Vincent, 2026-11-30 (« ok pour le garde fou »): seven mockup lots went out on fidelity reviews alone — a line naming
#: « revue produit » or a reviewer passed. The line names the skill itself and its score out of five.
DESIGN = re.compile(r"revue-produit-ux", re.I)
SCORE = re.compile(r"\b\d(?:[.,]\d)?\s*(?:/|sur|out of)\s*5\b", re.I)
#: SCREENS: an image, or a link to another local page (a hub linking each lot's page of screens, 2026-11-30)
SCREENS = re.compile(r"<img\b|<a\b[^>]*\bhref=[\"'](?![a-z][a-z0-9+.-]*:|//|#)[^\"']*\.html?\b", re.I)


def judge(html: str, root=ROOT) -> "str | None":
    """None when the page may go out; else why not, with the list."""
    if not ASKS.search(_text(html)):
        return None
    keys = [k for k, _ in checklist(root)]
    lack = missing(html, keys)
    if not lack:
        box = _Box()
        box.feed(html)
        line = box.lines.get("revue", "")
        if SCREENS.search(html) and not (DESIGN.search(line) and SCORE.search(line)):
            return ("Publication refused: this page asks Vincent to validate screens (an image, or a link to a page of "
                    "screens), and its « revue » line does not name the skill `revue-produit-ux` with its score out of "
                    "five — the builder's self-review (§0 bis first) then the independent product design review (§8), "
                    "run on these screens before presenting them, and what became of its findings.")
        return None
    return ("Publication refused: this page asks Vincent to decide, and its box « Ce que j'ai vérifié » "
            f'(id="oi-checklist", one data-check per key) lacks: {", ".join(lack)}.\n'
            "The skill `qualite`, « Avant de présenter à Vincent — la liste »:\n" + said(root))


def hook(stdin) -> int:
    try:
        ev = json.loads(stdin.read())
        inp = ev.get("tool_input") or {}
        path = inp.get("file_path")
        if not path or not str(path).endswith((".html", ".htm", ".md")):
            return 0
        html = Path(path).read_text(encoding="utf-8")
        for e in inp.get("edits") or []:
            html = html.replace(e.get("old_str", ""), e.get("new_str", ""), 1)
        why = judge(html)
    except Exception:                                       # noqa: BLE001 — the hook never blocks on its own failure
        return 0
    if why:
        sys.stderr.write(why + "\n")
        return 2
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["hook"]:
        sys.exit(hook(sys.stdin))
    print(said())
