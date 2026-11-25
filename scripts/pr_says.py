"""A PULL REQUEST SAYS WHAT WAS CHECKED, OR IT IS NOT MERGED (Vincent, 2026-11-21: « Nous avons souvent mis à jour les règles
de cadrage livraison et qualité mais elles ont quasiment toutes sautées automatiquement […] fais ce qu'il faut pour
déclencher les règles automatiquement à travers les sessions et les chantiers »). docs/LIVRAISON.md asks each PR for
three points — « résultat · risque · preuve » — and, « Le résumé tient dans ce qui existe », the journeys followed and the
tools really used with their outcome. Written rules were skipped; this check makes them the merge's condition.

    python3 scripts/pr_says.py BODY_FILE CHANGED_FILE        # CHANGED_FILE: the paths the PR changes, one per line

Required, each a bold label followed by its words on the same paragraph (« **Result.** … »):
- always: **Result.**, **Risk.**, **Proof.**;
- a change of the code (`src/`, `scripts/`): **Review.** — the tool, the head and its outcome, or why none
  (`docs/LIVRAISON.md`, « La chaîne de qualité »);
- a change of what a user sees or does (the app's pages, their script and style, the pinned references, the public
  presentation): **Journeys.** — the journeys followed and the widths, or why none applies (« Les contrôles de parcours,
  systématiques »);
- a change of a public page (the presentation under `web/landing/`, its share image included): **Marketing review.** —
  the independent product and marketing reviews, their references, their notes and the fate of their findings
  (« Une page publique : revue produit et revue marketing »; Vincent, 2026-11-25).
A document-only change (`docs/`, `*.md`, `memory/`) needs the three points only. Exit 0 when it says them all, 1 with
what is missing. Run by `.github/workflows/pr-says.yml` on each PR and each edit of its description; required by
`scripts/merge_when_green.sh`."""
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
    body = Path(argv[0]).read_text(encoding="utf-8") if Path(argv[0]).exists() else ""
    changed = [x for x in Path(argv[1]).read_text().split("\n") if x.strip()]
    gone = missing(body, changed)
    if gone:
        print("The PR's description does not say: " + ", ".join(f"**{x}.**" for x in gone)
              + f" — required for the paths it changes ({', '.join(needed(changed))}); docs/LIVRAISON.md, "
              "« Le chemin ordinaire » and « Les contrôles de parcours, systématiques ». Edit the description: this "
              "check runs again.")
        return 1
    print("The PR says " + ", ".join(needed(changed)) + ".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
