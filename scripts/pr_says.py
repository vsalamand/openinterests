"""A PULL REQUEST SAYS WHAT WAS CHECKED, OR IT IS NOT MERGED (Vincent, 2026-11-21: « Nous avons souvent mis à jour les règles
de cadrage livraison et qualité mais elles ont quasiment toutes sautées automatiquement […] fais ce qu'il faut pour
déclencher les règles automatiquement à travers les sessions et les chantiers »). The skill `livraison` asks each PR
for three points — « résultat · risque · preuve » — and, « Le résumé tient dans ce qui existe », the journeys followed and the
tools really used with their outcome. Written rules were skipped; this check makes them the merge's condition.

    python3 scripts/pr_says.py BODY_FILE CHANGED_FILE [--lineage LINEAGE_FILE] [--files-json FILES_FILE] [--framing NN-FOLDER]

CHANGED_FILE: the paths the PR changes, one per line. LINEAGE_FILE: its head branch, then its commits' headlines, one
per line. FILES_FILE: GitHub's files of the PR, one JSON object a line (`filename`, `status`, `patch`) — a line that is
not one stops the judgement (an absence is proven, never inferred from a failure).

Required, each a bold label followed by its words on the same paragraph (« **Result.** … »):
- always: **Result.**, **Risk.**, **Proof.**;
- a change of the code (`src/`, `scripts/`): **Review.** — the tool, the head and its outcome, or why none
  (the skill `qualite`, §2);
- a change of what a user sees or does (the app's pages, their script and style, the pinned references, the public
  presentation): **Journeys.** — the journeys followed and the widths, or why none applies (« Les contrôles de parcours,
  systématiques »);
- a change of a screen (the app's pages, their script and style, a page's fixture): **UX review.** — the skill
  `revue-produit-ux` named with its score out of five, the ergonomics of every new or changed screen judged against
  reference products (Vincent, 2026-12-01: « une regle ne suffit pas puisque tu ne les suis pas. Il faut que ce soit
  trigger automatiquement »); a change with nothing to see says « none visible » and why — never when a page's fixture
  (a pinned or new page, image or part) changes;
- a change of a public page (the presentation under `web/landing/`, its share image included): **Marketing review.** —
  the independent product and marketing reviews, their references, their notes and the fate of their findings
  (skill `qualite`, §6; Vincent, 2026-11-25);
- a fix (`--lineage`: the PR's head branch is `fix/…`, or one of its commits merges a `fix/…` branch): **Cause.** —
  what was read to establish it, never « unknown » or « non prouvée » (skill `qualite` §1, « La cause avant le
  correctif »);
- a new data source, collector or service (`--files-json`, see `new_sources`): **Framing.** — citing its framing,
  a `CADRAGE….md` or a folder `openinterests-reviews/<NN>-…` (skill `cadrage`);
- a change of the references Vincent validated (`--framing <NN-folder>`, passed by the merge guard with his words):
  **Framing.**, citing that very folder (`--strict` names the reserved paths a framing never releases), the framing his words validate (framing 89-livraison-continue, Vincent 2026-12-08: « je veux
  juste qu'on valide le cadrage et les maquettes ensemble, puis que tu livres de bout en bout sans interruption »).
The last two after two errors (Vincent, 2026-11-28: « Il faut aussi automatiser ces réflexes dans le process. Contrôle,
hook, je ne sais pas ce qu'il faut »): a Binance 451 taken as final without a second read built two workarounds; a
Hyperliquid collector was reworked on a stated preference without checking it answered the data need. The same words
are asked of a builder agent's brief at its launch (`scripts/brief_guard.py`).
A document-only change (`docs/`, `*.md`, `memory/`) needs the three points only. Exit 0 when it says them all, 1 with
what is missing. Run by `scripts/merge_when_green.sh` on the description and the files of the head it merges — no billed
job (CI budget, CADRAGE-r3 §2.3).

    python3 scripts/pr_says.py --reserved CHANGED_FILE [--root REPO]

WHAT DOES NOT UNDO ITSELF IS VINCENT'S (his « Ok » of 2026-11-27 on reviews/73 §4: « son accord seulement pour ce qui ne
se défait pas »): the paths of the change that belong to his column — the capital contract, the references he validated
(every folder a VALIDATED.json pins, the UX registry, `tests/test_ux_coverage.py`), any path naming a secret — and the
guardrails themselves (security review of this lot: a PR relaxing the gate would otherwise merge on the gate it relaxed):
the permissions and hooks of `.claude/settings.json`, the scripts its hooks run, this file, the merge script and
`tests/test_harness_rules.py`. The merge script runs THIS FILE AS ON origin/main, never the checkout being merged. Exit 0
when there is none, 1 with them, one per line: the merge script holds such a PR until his words. Everything else —
code, tests, workflows, CLAUDE.md, skills, documents, `deploy/` but the Mainnet swap's two scripts — merges on its
proof alone."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ALWAYS = ("Result", "Risk", "Proof")
CODE = re.compile(r"^(src/|scripts/)")
#: WHAT A USER SEES OR DOES: the pages, their shared shell, script and style; the trader's and the signer's pages; the
#: references Vincent validated
#: — the whole of the trader's and the strategies' former packages (Codex review of a129f33b: their idea cards, lists and
#: filters are drawn into the app's pages), wherever step 5 put them (docs/machine/ORG-STEP-5.md): the execution, the
#: ideas, and the chart, the candles, the metrics, the readings, the plan's fiche, fees and funding, Momentum's Telegram
#: texts; a change there with nothing to see says so (« **Journeys.** None visible: … »)
SEEN = re.compile(r"^(src/openinterests/(app|execution|ideas)/|src/openinterests/market/(candles|chart|metrics|readings)\.py"
                  r"|src/openinterests/orders/(record|fees|funding)\.py|src/openinterests/notify/momentum(_texts)?\.py"
                  r"|tests/fixtures/)")
#: A PUBLIC PAGE (Vincent, 2026-11-25: « je veux un process de review product UX et marketing avant validation finale,
#: avec pour but de maximiser la note » ; « assure toi que cette règle soit appliquée automatiquement à travers le
#: projet ») — what a visitor reads before the app: the presentation, its sub-pages, its share image
PUBLIC = re.compile(r"^web/landing/")
#: A SCREEN (Vincent, 2026-12-01: « je veux dire sur tous les nouveaux ecrans et ceux que tu modifies pour la revue
#: d'ergonomie » ; « une regle ne suffit pas puisque tu ne les suis pas ») — the app's pages, their script and style, the
#: public pages, a page's fixture; and the fixtures that ARE a page (an html, an image, a page's part), where « none
#: visible » is never accepted
SCREEN = re.compile(r"^(src/openinterests/app/|web/|tests/fixtures/.+\.(html|png)$|tests/fixtures/.+\.part\.json$)")
PAGE_FIXTURE = re.compile(r"^tests/fixtures/.+\.(html|png|part\.json)$")
UX_SKILL = re.compile(r"revue-produit-ux", re.I)
UX_SCORE = re.compile(r"\b\d(?:[.,]\d)?\s*(?:/|sur|out of)\s*5\b", re.I)
UX_NONE = re.compile(r"\b(none visible|no visible change|nothing visible|aucun écran|rien de visible)\b", re.I)
DOCS = re.compile(r"^(docs/|memory/|[^/]+\.md$)")
#: AT LEAST A FEW WORDS AFTER ITS LABEL — never the label alone
SAID = 12


#: HIS COLUMN, AS PATHS (CLAUDE.md, « Ce qui revient à Vincent »)
CONTRACT = "docs/CONTRAT-CAPITAL.md"
UX_GUARD = "tests/test_ux_coverage.py"
#: THE GUARDRAILS: what decides what is held, and the harness rules that refuse Claude's own gestures
GATE = frozenset({".claude/settings.json", "scripts/pr_says.py", "scripts/merge_when_green.sh",
                  "scripts/merge_guard.py",
                  "tests/test_harness_rules.py", "scripts/session_rules.py", "scripts/presentation_check.py",
                  "scripts/local_tests_guard.py", "scripts/phase_hint.py", "scripts/brief_guard.py",
                  "scripts/push_guard.py",
                  #: the one push to a main an allow rule lets run without a click, the reviews' (Vincent, 2026-12-13)
                  "scripts/push_reviews.py",
                  #: no full proof dispatched by hand (framing 89-livraison-continue, Vincent 2026-12-08)
                  "scripts/proof_dispatch_guard.py",
                  #: two reviews of a kind per PR without capital (Vincent, 2026-12-07)
                  "scripts/review_budget.py",
                  #: no browser test for a rare case without impact (Vincent, 2026-12-07)
                  "scripts/test_impact_guard.py",
                  #: what writes the stamps the push guard trusts (audit of 2026-12-06: an ordinary PR could relax it)
                  "scripts/local_tests.py",
                  #: and what decides its selection and reuse (Opus review of #1635, finding 4; Vincent, 2026-12-06)
                  "scripts/ci_select.py",
                  "scripts/full_suite_green.py", "scripts/ci_delivery_lane.py",
                  #: what the session hook imports (fresh-context review)
                  "scripts/actions_minutes.py", "scripts/daily_digest.py",
                  #: the auto mode rules (what the classifier lets run without a click) and the script that installs them
                  ".claude/auto-mode.json", "scripts/auto_mode.py", "scripts/mainnet_guard.py",
                  #: what decides the effects of the swap on Mainnet — the trading switch, the GO's commit, the release
                  #: served — run without a click from the clone (Vincent's objection of 2026-11-29: « c'est le script
                  #: appelé qui décide de ses effets sur Mainnet »)
                  "deploy/mainnet-swap.sh", "deploy/mainnet-env.sh",
                  #: what Mainnet installs on a local receipt alone (framing 89-livraison-continue)
                  "deploy/local-proof-paths.txt",
                  #: git's own hook, whatever drives git (adversarial review of the plan of 2026-12-06, lot B): what
                  #: points git at `.githooks/`, and what installs it when Orca creates a workspace
                  "scripts/install_hooks.sh", "orca.yaml"})
#: THE GUARDRAILS AS FOLDERS: every hook git runs from the repository, present or to come
GATE_DIRS = (".githooks/",)
SECRET =re.compile(r"\.env($|\.)|secret|credential|\.pem$|\.key$", re.I)

#: A FRAMING CITED: its file, or its folder in the reviews repository (or that repository's clone, skill `cadrage` §5)
FRAMED = re.compile(r"CADRAGE[\w.-]*\.md|(?:openinterests-reviews|reviews-repo)/\d{2,}-")
#: A CAUSE THAT IS NONE: said unknown or unproven, as the claim itself — « Unknown, not read », « unknown for now »,
#: « still unknown », « not established yet », « non prouvée à ce stade » — never an error's own words (« Unknown asset
#: error returned by HL, read twice ») (skill `qualite` §1: no workaround is built on it)
UNPROVEN = re.compile(r"\W*(?:still |yet |toujours |encore )?(unknown|unproven|tbd|inconnue?|à établir)"
                      r"\s*(?:[,.;:!?(—–-]|$|for now|yet|so far|at this stage|until|pour l'instant|à ce stade|jusqu)"
                      r"|\b(not|non|pas) (yet |encore )?(proven|established|prouvée?|établie?)\b"
                      r"|\bto be (found|established|read)\b|\W*\?+\s*$", re.I)
#: WHAT WAS READ: a cause names its reading (Vincent, 2026-11-28: the 451 was believed, not read twice) — a word of a
#: reading done, English or French, never the product's own vocabulary (« reads », « journal », « headers »)
EVIDENCE = re.compile(r"\b(read|re-?read|measured|reproduced|compared|observed|seen|saw|tested|verified|checked|confirmed|"
                      r"found|ran|logs|transcripts?|curl|grep|bisect(ed)?|"
                      r"relu|relue|relus|relues|lu|lue|lus|lues|mesurée?s?|reproduite?s?|comparée?s?|observée?s?|vue?s?|"
                      r"testée?s?|vérifiée?s?|constatée?s?)\b", re.I)


def established(words: str) -> bool:
    """A cause's words: a few, naming what was read, never an unproven one."""
    words = re.sub(r"\s+", " ", words or "").strip()
    return len(words) >= SAID and not UNPROVEN.match(words) and bool(EVIDENCE.search(words))
#: A FIX IN THE PR'S LINEAGE: its head branch (`fix/…`, `hotfix/…`, `bugfix/…`, `claude/fix-…`), or a commit merging
#: one (an integration lot carries its fixes by merges)
FIX_BRANCH = re.compile(r"^(?:[\w.-]+/)?(?:hot|bug)?fix[/-]")
#: THE BRANCH A MERGE COMMIT BRINGS IN — never the one it lands « into » (adversarial review of aeb9b510)
MERGED = re.compile(r"^Merge (?:remote-tracking )?branch '(?:origin/)?([^']+)'|^Merge pull request #\d+ from [^/\s]+/(\S+)"
                    r"|^Merge #\d+ \(([^,)\s]+)")
#: WHAT ADDS A SOURCE, A COLLECTOR OR A SERVICE, AS FILES THE PR ADDS: a module of `market/`, a script of the machines'
#: services, a systemd unit — never a private module or a package's `__init__.py` (a name opening with `_`)
NEW_SOURCE = re.compile(r"^(src/openinterests/market/(?:[^/_][^/]*/)*[^/_][^/]*\.py|scripts/machine/[^/_][^/]*\.py"
                        r"|deploy/[^/]+\.(service|timer|path))$")
#: AND A UNIT MAINNET RUNS: a line of `deploy/mainnet/units.py`'s RENDERED naming a unit that no removed line of RENDERED
#: names — a unit moved there from LEFT_OUT, or a new one; a description edited names it on both sides
UNITS = "deploy/mainnet/units.py"
UNIT_KEY = re.compile(r'^\s*"(openinterests-[\w@.-]+\.(?:service|timer|path))"\s*:')
UNITS_LIST = re.compile(r"^(RENDERED|LEFT_OUT|[A-Z_]+)\s*=")
#: OR A UNIT WRITTEN BESIDE THEM (adversarial review of b04bda80: the SSH keys' check is rendered by name, outside
#: RENDERED): a line putting a unit in the rendered output (`out[…] = …`); the render loops' own lines are not changed
UNIT_BESIDE = re.compile(r"^\s*out\[[^\]]+\](?:\s*,\s*out\[[^\]]+\])*\s*=")


def validated(root) -> list:
    """The folders of references Vincent validated, as this checkout has them: each one a VALIDATED.json pins, and the
    UX registry."""
    fixtures = Path(root) / "tests" / "fixtures"
    dirs = {p.parent.relative_to(root).as_posix() + "/" for p in fixtures.rglob("VALIDATED.json")}
    return sorted(dirs | {"tests/fixtures/ux/"})


def reserved(changed: list, root=Path(__file__).resolve().parents[1]) -> list:
    """The changed paths that are Vincent's to decide. A VALIDATED.json anywhere counts, even in a folder this checkout
    does not have yet (a new folder of references)."""
    folders = tuple(d.lower() for d in validated(root))
    #: A DISK THAT IGNORES CASE (macOS) reads `.GitHooks/pre-push` as `.githooks/pre-push` and `docs/contrat-capital.md`
    #: as the contract: every reserved path is compared without case (Opus review of #1640, m4; its security review)
    #: and a name outside ASCII, which the disk may fold to another (`İ`, `K`), is held, never modelled: this
    #: repository has none (its security review)
    #: a reserved folder's own name (a symbolic link, a submodule: `.githooks`, no slash) too (adversarial review, F4)
    exact = {g.lower() for g in GATE | {CONTRACT, UX_GUARD}} | {d.rstrip("/") for d in GATE_DIRS}
    return [p for p in changed if p.lower() in exact or p.lower().startswith(GATE_DIRS + folders) or SECRET.search(p)
            or p.rsplit("/", 1)[-1].lower() == "validated.json" or not p.isascii()]


def strict(changed: list, root=Path(__file__).resolve().parents[1]) -> list:
    """THE RESERVED PATHS HIS WORDS RATIFY ON A HEAD, NEVER BY A FRAMING (the reviews of 0951b4c4 on framing 89): the
    guardrails themselves, the capital contract, a path naming a secret, a name outside ASCII. Only the references he
    validated (a folder a VALIDATED.json pins, the UX registry, the UX guard) are released by his words on a framing."""
    folders = tuple(d.lower() for d in validated(root))

    def by_framing(p):
        low = p.lower()
        return p.isascii() and not SECRET.search(p) and (
            low.startswith(folders) or low.rsplit("/", 1)[-1] == "validated.json" or low == UX_GUARD.lower())
    return [p for p in reserved(changed, root) if not by_framing(p)]


def mainnet_units_added(patch: str) -> list:
    """The units a patch of `deploy/mainnet/units.py` adds to what Mainnet runs: to RENDERED, or beside it by name
    (`UNIT_BESIDE`); a line changed only in its words names the same unit on both sides. The list a line is in is told by the last
    module-level assignment seen — in a hunk's header (git names the enclosing line) or in its lines; a unit line whose
    list cannot be told counts as RENDERED's (it asks for a framing rather than lose one)."""
    plus, minus, where = set(), set(), None
    for line in (patch or "").split("\n"):
        if line.startswith("@@"):
            m = UNITS_LIST.match(line.split("@@", 2)[-1].strip())
            where = m.group(1) if m else None
            continue
        body = line[1:]
        m = UNITS_LIST.match(body)
        if m:
            where = m.group(1)
        side = plus if line.startswith("+") else minus if line.startswith("-") else set()
        k = UNIT_KEY.match(body)
        if k and where in (None, "RENDERED"):
            side.add(k.group(1))
        elif UNIT_BESIDE.search(body):
            side.add(body.strip())
    return sorted(plus - minus)


def new_sources(files: list) -> list:
    """The data sources, collectors and services a PR adds: a file added under `src/openinterests/market/` (a module),
    `scripts/machine/` (a service's script) or `deploy/` (a systemd unit), and a unit added to what Mainnet runs. A file
    changed, moved or renamed adds none."""
    out = [f["filename"] for f in files if f.get("status") == "added" and NEW_SOURCE.match(f.get("filename", ""))]
    for f in files:
        if f.get("filename") == UNITS:
            out += [f"{UNITS}: {u}" for u in mainnet_units_added(f.get("patch") or "")]
    return out


def fixes(lineage: list) -> bool:
    """Its head branch (the first line) is a fix, or a commit merges one in."""
    lines = [x.strip() for x in lineage]
    names = lines[:1] + [next(g for g in m.groups() if g) for m in map(MERGED.match, lines[1:]) if m]
    return any(FIX_BRANCH.match(n) for n in names)


def cites(words: str, framing: str) -> bool:
    """The folder `framing` (« 89-livraison-continue ») named whole in `words`, never as a part of another name."""
    return bool(re.search(rf"(?<![\w-]){re.escape(framing)}(?![\w-])", words or ""))


def needed(changed: list, lineage=(), files=(), framing=None) -> tuple:
    labels = list(ALWAYS)
    if any(CODE.match(p) for p in changed):
        labels.append("Review")
    if any(SEEN.match(p) or PUBLIC.match(p) for p in changed):
        labels.append("Journeys")
    if any(SCREEN.match(p) for p in changed):
        labels.append("UX review")
    if any(PUBLIC.match(p) for p in changed):
        labels.append("Marketing review")
    if fixes(list(lineage)) and not all(DOCS.match(p) for p in changed):
        labels.append("Cause")
    if new_sources(list(files)) or framing:
        labels.append("Framing")
    return tuple(labels)


def ux_said(words: str, changed: list) -> bool:
    """The product UX review named with its score out of five; or « none visible » and why, only when no page's fixture
    changes."""
    if UX_SKILL.search(words) and UX_SCORE.search(words):
        return True
    return bool(UX_NONE.search(words)) and not any(PAGE_FIXTURE.match(p) for p in changed)


def missing(body: str, changed: list, lineage=(), files=(), framing=None) -> list:
    out = []
    for label in needed(changed, lineage, files, framing):
        #: ITS WORDS UP TO A BLANK LINE, THE NEXT LABEL OR THE END (Codex review of a129f33b: labels on following lines
        #: lent their words to the empty ones before them)
        m = re.search(rf"\*\*{label}\.?\*\*\.?(.*?)(?=\n\s*\n|\n\s*\*\*[A-Z]|\Z)", body or "", re.S)
        words = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
        if (len(words) < SAID or (label == "Cause" and not established(words))
                or (label == "Framing" and not FRAMED.search(words))
                or (label == "Framing" and framing and not cites(words, framing))
                or (label == "UX review" and not ux_said(words, changed))):
            out.append(label)
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] in (["--reserved"], ["--strict"]):
        root = Path(argv[3]) if argv[2:3] == ["--root"] and len(argv) > 3 else Path(__file__).resolve().parents[1]
        judge = reserved if argv[0] == "--reserved" else strict
        held = judge([x for x in Path(argv[1]).read_text().split("\n") if x.strip()], root)
        print("\n".join(held))
        return 1 if held else 0
    body = Path(argv[0]).read_text(encoding="utf-8") if Path(argv[0]).exists() else ""
    changed = [x for x in Path(argv[1]).read_text().split("\n") if x.strip()]
    opts = dict(zip(argv[2::2], argv[3::2]))
    lineage = ([x for x in Path(opts["--lineage"]).read_text(encoding="utf-8").split("\n") if x.strip()]
               if "--lineage" in opts else [])
    files = ([json.loads(x) for x in Path(opts["--files-json"]).read_text(encoding="utf-8").split("\n") if x.strip()]
             if "--files-json" in opts else [])
    if not all(isinstance(f, dict) for f in files):
        raise ValueError("--files-json: one JSON object a line")
    framing = opts.get("--framing")
    gone = missing(body, changed, lineage, files, framing)
    if gone:
        print("The PR's description does not say: " + ", ".join(f"**{x}.**" for x in gone)
              + f": required for the paths it changes ({', '.join(needed(changed, lineage, files, framing))}); a "
              "**Cause.** says what was read, never an unproven one; a **Framing.** cites its CADRAGE"
              + (f" and the folder Vincent's words validate (openinterests-reviews/{framing})" if framing else "")
              + "; a **UX review.** names "
              "`revue-produit-ux` and its score out of five; the skill `livraison`, "
              "§3. Edit the description: the merge "
              "script judges it again.")
        return 1
    print("The PR says " + ", ".join(needed(changed, lineage, files, framing)) + ".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
