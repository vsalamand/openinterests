#!/usr/bin/env python3
"""THE LIST BEFORE PRESENTING TO VINCENT, APPLIED BY THE TOOL (Vincent, 2026-11-15: « je veux surtout que cette règle soit
complètement intégrée et durable […] ça vaut pour toutes les règles d'améliorations de la livraison et de la qualité »;
the skill `qualite`, « Avant de présenter à Vincent — la liste », its one home since the delivery page was retired on
2026-11-27).

    python3 scripts/presentation_check.py list       the list, as the skill `qualite` holds it
    python3 scripts/presentation_check.py hook       Claude Code's PreToolUse hook on `Artifact` (event JSON on stdin)

As a hook: a page that asks Vincent a decision, a validation or a ratification is refused (exit 2, the reason and the list
on stderr, which Claude reads) unless it carries its box `id="oi-checklist"` with one line `data-check="<key>"` per key of
the list, each holding text: `besoin`, `preuves`, `limites` since the lighter circuit (Vincent, 2026-12-15), which
dropped the check of the « revue » line on a page of screens. Any other page passes. The hook never blocks on its own failure: unreadable input, a
missing file or list, it lets the publication go (exit 0). Python 3.9: the Mac's own `python3` runs it.

A page of screens (it asks a decision and shows mock-ups or captures) also needs its line `testeurs`, two trader
personas and a design critic each named at 5/5 (or each named with its score when the line says the three share no
blocking point), and neither it nor the .html mock-ups published (`files`) or linked
with it carry Vincent's recurring feedback a tool can read: « · » separators, em dashes, emoji, « unchanged »
(Vincent, 2026-12-17: « à chaque fois, c'est les mêmes retours que je fais. Je suis obligé de le répéter […] changer
les règles pour que ce soit automatique »; docs/EXPERIENCE.md, « Vincent's recurring feedback »)."""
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
        self.links = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.depth == 0:
            if a.get("id") == "oi-checklist" and tag not in self.VOID:
                self.depth = 1
            return
        if tag in self.VOID:
            return
        self.depth += 1
        if self.key is not None and tag == "a" and a.get("href"):
            self.links.setdefault(self.key, []).append(a["href"])
        if self.key is not None:
            self.lines[self.key] += " "                     # an item of the line ends where the next one starts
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


#: THE STANDARDS A DECISION RESTS ON, SOURCED (Vincent, 2026-12-17: « J'ai déjà mis dans les règles de vérifier les
#: standards, comparer avec les apps les meilleures du marché, et j'ai l'impression que tu le fais jamais […] Comment il
#: faut faire pour que ce soit inscrit, ancré et automatique ? », then « oui »): the `preuves` line names at least two
#: references outside this product, each by its link, on two distinct sites
SOURCES = 2
#: THE PRODUCT'S OWN SITES AND ITS TOOLS, NEVER A REFERENCE (review of #1736: app., testnet. of openinterests.trade
#: counted as two outside sites)
OWN = {"openinterests.trade", "claude.ai", "anthropic.com", "github.com", "githubusercontent.com", "localhost",
       "127.0.0.1"}
URL = re.compile(r"https?://([^/\s\"'<>)?#]+)", re.I)


def _site(host: str) -> str:
    """A host's site: its last two labels, the port and a trailing punctuation dropped (review of #1736:
    « tradingview.com. » and help.tradervue.com counted apart from tradingview.com and www.tradervue.com)."""
    host = host.lower().split(":")[0].rstrip(".,;:!")
    #: AN ADDRESS, A MACHINE'S NAME OR AN IPv6 IS NEVER A REFERENCE (review of #1736: 127.0.0.1 counted as « 0.1 »)
    if "." not in host or "[" in host or re.fullmatch(r"[\d.]+", host):
        return ""
    return ".".join(host.split(".")[-2:])


def sources(text: str, hrefs=()) -> set:
    """The distinct outside sites a line cites, by its links and the addresses written in it."""
    sites = {_site(m.group(1)) for m in URL.finditer(" ".join([text, *hrefs]))}
    return {s for s in sites if s and s not in OWN}


def missing(html: str, keys) -> list:
    """The keys whose line is absent or empty in the page's box; every key when there is no box; `preuves` too when it
    cites fewer than two outside references by their links."""
    box = _Box()
    box.feed(html)
    out = [k for k in keys if not box.lines.get(k, "").strip()]
    cited = sources(box.lines.get("preuves", ""), box.links.get("preuves", ()))
    if "preuves" in keys and "preuves" not in out and len(cited) < SOURCES:
        out.append("preuves (at least two reference sources, each by its link, on two distinct sites)")
    return out


#: A PAGE OF SCREENS: it asks a decision and shows mock-ups or captures, by an image, a frame or its words (review of
#: #1749: « Tu valides ces écrans ? » escaped)
SHOWS = re.compile(r"<(img|iframe)\b|!\[[^\]]*\]\(", re.I)
SCREENS = re.compile(r"(maquette|mock-?up|capture|écran|screen)", re.I)


def shows_screens(html: str) -> bool:
    seen = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>|<!--.*?-->", " ", html)
    return bool(SHOWS.search(seen) or SCREENS.search(_text(seen)))


#: THE TESTERS OF A PAGE OF SCREENS, EACH AT 5/5 (Vincent, 2026-12-14, redit 2026-12-16: « il faut itérer jusqu'à avoir
#: 5 sur 5 »; 2026-12-17: « est-ce que les trader persona ont fait des reviews pour noter 5 sur 5 ? Ça doit être
#: automatique, ça aussi »): the line `testeurs` names at least two trader personas and a design critic, each by its
#: score; every score is a name's, and none is below 5/5, unless the line says the three share no blocking point
#: (Vincent, 2026-12-17, « oui j'accepte »: the 5/5 measured on the blocking points the three readers share, a wish of
#: one reader going to the product manager)
TESTERS, TRADERS = "testeurs", 2
#: THE EXACT MENTION, RIGHT AFTER THE LAST SCORE AND ENDING THE LINE, ALONE OF ITS KIND (adversarial reviews of
#: #1751: « aucun nouveau, reste le mot wall », « sur la Home : aucun ; sur la page d'actif : … », « aucun, soit
#: 5/5 », « nouveaux blocages communs aux trois : aucun » released nothing then)
NONE_SHARED = re.compile(r"(?<=/5)\s*[;,]\s*blocages communs aux trois\s*:\s*aucun\s*\.?\s*$", re.I)
SCORE = re.compile(r"(\d+(?:[.,]\d+)?)\s*/\s*5(?!\d)")
CRITIC = re.compile(r"(critique|critic|design)", re.I)


def tested(html: str) -> list:
    """What the page's `testeurs` line lacks; [] when two trader personas and a design critic are each named at 5/5. The
    name of a score is the text between it and the score before it; a score with no word before it continues the name
    before, its last score the one that counts (review of #1749: « Karim 3/5 → 5/5 » is an iteration that ended at 5)."""
    box = _Box()
    box.feed(html)
    line = box.lines.get(TESTERS, "")
    #: THE MENTION IS READ, THEN TAKEN OFF THE LINE: it is never a reader's name
    mention = NONE_SHARED.search(line)
    shared_none = bool(mention) and len(re.findall(r"blocage", line, re.I)) == 1
    if mention:
        line = line[:mention.start()]
    if not SCORE.search(line):
        return [f"{TESTERS} (two trader personas and a design critic, each named with 5/5)"]
    out, scored, start = [], [], 0
    for m in SCORE.finditer(line):
        name = re.sub(r"\s+", " ", line[start:m.start()]).strip(" ,;:-–→>()[]\u00b7")
        start = m.end()
        if re.search(r"[^\W\d_]", name):
            scored.append([name, m.group(1)])
        elif scored:
            scored[-1][1] = m.group(1)
        else:
            out.append(f"{TESTERS}: a score without its name ({m.group(0)})")
    #: WITH THE MENTION, THE LINE IS THE THREE READERS AND NOTHING ELSE: three names, each a plain name (third
    #: adversarial review of #1751: « … ; Home 5/5, blocages communs aux trois : aucun » scoped the mention to one screen)
    if shared_none and (len(scored) != 3 or any(re.search(r"[:;]", n) or len(n) > 40 for n, _ in scored)):
        shared_none = False
    traders = critics = 0
    for name, score in scored:
        if float(score.replace(",", ".")) < 5 and not shared_none:
            out.append(f"{TESTERS}: {name} at {score}/5, below 5/5")
        elif CRITIC.search(name):
            critics += 1
        else:
            traders += 1
    if traders < TRADERS:
        out.append(f"{TESTERS}: two trader personas" + ("" if shared_none else " at 5/5") + f" (found {traders})")
    if not critics:
        out.append(f"{TESTERS}: a design critic" + ("" if shared_none else " at 5/5"))
    return out


#: VINCENT'S RECURRING FEEDBACK THAT A TOOL CAN READ (docs/EXPERIENCE.md, « Vincent's recurring feedback »): on a page
#: of screens and the mock-ups published or linked with it, their text and their images' alt text
EMOJI = re.compile(                                     # Unicode's Emoji_Presentation, and any symbol asked as emoji
    "[\U0001F000-\U0001FAFF\u231A\u231B\u23E9-\u23EC\u23F0\u23F3\u25FD\u25FE\u2614\u2615\u2648-\u2653\u267F\u2693"
    "\u26A1\u26AA\u26AB\u26BD\u26BE\u26C4\u26C5\u26CE\u26D4\u26EA\u26F2\u26F3\u26F5\u26FA\u26FD\u2705\u270A\u270B"
    "\u2728\u274C\u274E\u2753-\u2755\u2757\u2795-\u2797\u27B0\u27BF\u2B1B\u2B1C\u2B50\u2B55]|.\uFE0F")
FEEDBACK = (("« · » as a separator", re.compile("\u00b7")), ("em dash", re.compile("\u2014")), ("emoji", EMOJI),
            ("« unchanged »", re.compile(r"\bunchanged\b", re.I)))


class _Lint(HTMLParser):
    """`[(line, text)]` a reader sees: the text out of scripts and comments, a style's `content:` strings (review of
    #1749: the served `.na::before{content:"· "}`), and the images' alt text. Emoji inside an element
    `data-emoji-kept` stay, only where Vincent kept them: a Telegram message, the spotting Home's event (2026-12-16:
    « Laisse les emojis »)."""
    CONTENT = re.compile(r"""content\s*:\s*(["'])(.*?)\1""", re.S)

    def __init__(self):
        super().__init__(convert_charrefs=True)
        #: the raw element (script, style: html.parser reads no tag inside); the kept element, counted by its own tag
        #: name so that an unclosed <p> or <li> inside never leaves the exemption open (review of #1749)
        self.seen, self.raw, self.kept, self.kept_n = [], None, None, 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("alt"):
            self.seen.append((self.getpos()[0], a["alt"], self.kept is not None))
        if tag in ("script", "style"):
            self.raw = tag
        elif tag in _Box.VOID:
            return
        elif self.kept is None and "data-emoji-kept" in a:
            self.kept, self.kept_n = tag, 1
        elif tag == self.kept:
            self.kept_n += 1

    def handle_endtag(self, tag):
        if tag == self.raw:
            self.raw = None
        elif tag == self.kept:
            self.kept_n -= 1
            if not self.kept_n:
                self.kept = None

    def handle_data(self, data):
        first = self.getpos()[0]
        if self.raw == "script":
            return
        if self.raw == "style":
            for m in self.CONTENT.finditer(data):
                self.seen.append((first + data.count("\n", 0, m.start()), m.group(2), False))
            return
        for i, text in enumerate(data.split("\n")):
            self.seen.append((first + i, text, self.kept is not None))


def lint(name: str, text: str) -> list:
    """`- <file>:<line>: <item> « <text> »` for each of Vincent's recurring remarks found in a page or a mock-up."""
    seen = _Lint()
    seen.feed(text)
    seen.close()
    out = []
    for line, said_, kept in seen.seen:
        for item, rx in FEEDBACK:
            if rx.search(said_) and not (kept and item == "emoji"):
                out.append(f"- {name}:{line}: {item} « {said_.strip()[:80]} »")
    return out


def judge(html: str, root=ROOT, name="page.html", siblings=()) -> "str | None":
    """None when the page may go out; else why not, with the list. A page of screens also needs its testers at 5/5,
    and neither it nor its mock-ups (`siblings`, `[(name, text)]`) carry Vincent's recurring feedback."""
    if not ASKS.search(_text(html)):
        return None
    keys = [k for k, _ in checklist(root)]
    lack, found = missing(html, keys), []
    if shows_screens(html):
        lack += tested(html)
        found = lint(name, html) + [x for n, t in siblings for x in lint(n, t)]
    why = []
    if lack:
        why.append("Publication refused: this page asks Vincent to decide, and its box « Ce que j'ai vérifié » "
                   f'(id="oi-checklist", one data-check per key) lacks: {", ".join(lack)}.\n'
                   "The skill `qualite`, « Avant de présenter à Vincent — la liste »:\n" + said(root))
    if found:
        why.append("Publication refused: these screens carry Vincent's recurring feedback (docs/EXPERIENCE.md, "
                   "« Vincent's recurring feedback »):\n" + "\n".join(found))
    return "\n".join(why) or None


def siblings(inp: dict, page: Path, html: str) -> list:
    """`[(name, text)]`: the .html files published with the page (its `files`) and those it links beside it."""
    root = Path(inp["root"]) if inp.get("root") else None
    if root is not None and not root.is_absolute():
        root = Path.cwd() / root
    files, srcs = inp.get("files") or {}, []
    for v in (files.values() if isinstance(files, dict) else files):
        if isinstance(v, dict):                             # {from} or {path}; another artifact's file is not here
            v = None if "artifact" in v else v.get("from") or v.get("path")
        if isinstance(v, str) and v:
            srcs.append([Path(v)] if Path(v).is_absolute() else
                        [b / v for b in (root, Path.cwd(), page.parent) if b is not None])
    for m in re.finditer(r"""(?:href|src)\s*=\s*["']([^"'#?:]+\.html?)["'#?]""", html, re.I):
        if not m.group(1).startswith("/"):
            srcs.append([page.parent / m.group(1)])
    out, done = [], {page.resolve()}
    for cands in srcs:
        try:                        # a file that cannot be read is left out, never the page's own checks (review of #1749)
            p = next((c for c in cands if c.is_file()), None)
            if p is not None and p.suffix.lower() in (".html", ".htm") and p.resolve() not in done:
                done.add(p.resolve())
                out.append((p.name, p.read_text(encoding="utf-8", errors="replace")))
        except (OSError, ValueError):
            continue
    return out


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
        try:
            near = siblings(inp, Path(path), html)
        except Exception:                                   # noqa: BLE001 — the page's own checks still run
            near = []
        why = judge(html, name=Path(path).name, siblings=near)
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
