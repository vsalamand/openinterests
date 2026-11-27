"""A PULL REQUEST SAYS WHAT WAS CHECKED, OR IT IS NOT MERGED (Vincent, 2026-11-21: « Nous avons souvent mis à jour les règles
de cadrage livraison et qualité mais elles ont quasiment toutes sautées automatiquement […] fais ce qu'il faut pour
déclencher les règles automatiquement à travers les sessions et les chantiers »). The skill `livraison` asks each PR
for three points — « résultat · risque · preuve » — and, « Le résumé tient dans ce qui existe », the journeys followed and the
tools really used with their outcome. Written rules were skipped; this check makes them the merge's condition.

    python3 scripts/pr_says.py BODY_FILE CHANGED_FILE        # CHANGED_FILE: the paths the PR changes, one per line

Required, each a bold label followed by its words on the same paragraph (« **Result.** … »):
- always: **Result.**, **Risk.**, **Proof.**;
- a change of the code (`src/`, `scripts/`): **Review.** — the tool, the head and its outcome, or why none
  (the skill `qualite`, §2);
- a change of what a user sees or does (the app's pages, their script and style, the pinned references, the public
  presentation): **Journeys.** — the journeys followed and the widths, or why none applies (« Les contrôles de parcours,
  systématiques »);
- a change of a public page (the presentation under `web/landing/`, its share image included): **Marketing review.** —
  the independent product and marketing reviews, their references, their notes and the fate of their findings
  (skill `qualite`, §6; Vincent, 2026-11-25).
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
code, tests, workflows, CLAUDE.md, skills, documents, `deploy/` — merges on its proof alone."""
from __future__ import annotations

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
DOCS = re.compile(r"^(docs/|memory/|[^/]+\.md$)")
#: AT LEAST A FEW WORDS AFTER ITS LABEL — never the label alone
SAID = 12


#: HIS COLUMN, AS PATHS (CLAUDE.md, « Ce qui revient à Vincent »)
CONTRACT = "docs/CONTRAT-CAPITAL.md"
UX_GUARD = "tests/test_ux_coverage.py"
#: THE GUARDRAILS: what decides what is held, and the harness rules that refuse Claude's own gestures
GATE = frozenset({".claude/settings.json", "scripts/pr_says.py", "scripts/merge_when_green.sh",
                  "tests/test_harness_rules.py", "scripts/session_rules.py", "scripts/presentation_check.py",
                  "scripts/local_tests_guard.py", "scripts/phase_hint.py",
                  #: what the merge script's other refusals run (adversarial pass: a broken `--main-fresh` would merge
                  #: on its own proof, then disable the check for every merge after it)
                  "scripts/full_suite_green.py", "scripts/ci_ask.sh",
                  #: what the session hook imports (fresh-context review)
                  "scripts/actions_minutes.py", "scripts/daily_digest.py"})
SECRET = re.compile(r"\.env($|\.)|secret|credential|\.pem$|\.key$", re.I)


def validated(root) -> list:
    """The folders of references Vincent validated, as this checkout has them: each one a VALIDATED.json pins, and the
    UX registry."""
    fixtures = Path(root) / "tests" / "fixtures"
    dirs = {p.parent.relative_to(root).as_posix() + "/" for p in fixtures.rglob("VALIDATED.json")}
    return sorted(dirs | {"tests/fixtures/ux/"})


def reserved(changed: list, root=Path(__file__).resolve().parents[1]) -> list:
    """The changed paths that are Vincent's to decide. A VALIDATED.json anywhere counts, even in a folder this checkout
    does not have yet (a new folder of references)."""
    folders = validated(root)
    return [p for p in changed if p == CONTRACT or p == UX_GUARD or p in GATE or SECRET.search(p)
            or p.rsplit("/", 1)[-1] == "VALIDATED.json" or any(p.startswith(d) for d in folders)]


def needed(changed: list) -> tuple:
    labels = list(ALWAYS)
    if any(CODE.match(p) for p in changed):
        labels.append("Review")
    if any(SEEN.match(p) or PUBLIC.match(p) for p in changed):
        labels.append("Journeys")
    if any(PUBLIC.match(p) for p in changed):
        labels.append("Marketing review")
    return tuple(labels)


def missing(body: str, changed: list) -> list:
    out = []
    for label in needed(changed):
        #: ITS WORDS UP TO A BLANK LINE, THE NEXT LABEL OR THE END (Codex review of a129f33b: labels on following lines
        #: lent their words to the empty ones before them)
        m = re.search(rf"\*\*{label}\.?\*\*\.?(.*?)(?=\n\s*\n|\n\s*\*\*[A-Z]|\Z)", body or "", re.S)
        if not m or len(re.sub(r"\s+", " ", m.group(1)).strip()) < SAID:
            out.append(label)
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--reserved"]:
        root = Path(argv[3]) if argv[2:3] == ["--root"] and len(argv) > 3 else Path(__file__).resolve().parents[1]
        held = reserved([x for x in Path(argv[1]).read_text().split("\n") if x.strip()], root)
        print("\n".join(held))
        return 1 if held else 0
    body = Path(argv[0]).read_text(encoding="utf-8") if Path(argv[0]).exists() else ""
    changed = [x for x in Path(argv[1]).read_text().split("\n") if x.strip()]
    gone = missing(body, changed)
    if gone:
        print("The PR's description does not say: " + ", ".join(f"**{x}.**" for x in gone)
              + f" — required for the paths it changes ({', '.join(needed(changed))}); the skill `livraison`, "
              "§3. Edit the description: the merge "
              "script judges it again.")
        return 1
    print("The PR says " + ", ".join(needed(changed)) + ".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
