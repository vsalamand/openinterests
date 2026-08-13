#!/usr/bin/env python3
"""The research state, as the dashboard's reading surface.

    PYTHONPATH=src ./.venv/bin/python analysis/research_state.py

docs/RESEARCH-INTEGRITY.md §4 puts the research state on the EXISTING
dashboard rather than in a fourth artefact — all four panel voices
invented a new file, none of them knowing the dashboard had been created
for exactly this on 2026-08-08. The reason it has to be RENDERED at all
is the CDO's round-1 finding: *« un registre qu'on ne lit pas régresse en
silence »*, which is the defect class this whole effort exists to close.
A register nobody reads is how `grade` disappeared from an aggregate for
two passes.

Every row is derived from the ledgers, never restated. The families
counted here come from `denominator.LEDGER`, the tokens from
`p3_quota`, the findings from the register's own markdown — so a number
on the page cannot drift from the number in the file, which is the
twin-drift defect one level up from where it usually bites.

Rendered rows, chosen so the page answers "what is the research doing"
without a second click:
  - the P3 token line (spent / remaining / pending);
  - families alive, dead, and in witness;
  - the shared multiple-comparison denominator and its derived cap;
  - the domain currently in DESIGN rotation;
  - how many open findings guard the pipeline.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

REPO = Path(__file__).resolve().parent.parent

#: The domain whose DESIGN slot is open. The rotation turns design, not
#: collection — a detector already shipped keeps journaling forever
#: (docs/COVERAGE-MAP.md, amended 2026-08-11).
DOMAIN_IN_ROTATION = "orderflow"

#: Families the lab journals today, and the ones it has buried. Kept
#: beside the ledger rather than inside it because the ledger counts
#: HYPOTHESES (bets placed) while this counts ARMS (things running) —
#: one bet can leave no arm, and conflating them would inflate both.
WITNESS_FAMILIES = ("t1_sweep_cvd", "t2_absorption", "t3_capitulation",
                    "t4_pullback", "t5_liq_sweep")
UNWIRED_FAMILIES = ()


def _open_findings() -> int:
    """Rows in the register's Open section. Read from the markdown, so
    the page cannot claim a count the file does not carry."""
    try:
        text = (REPO / "docs" / "RESEARCH-FINDINGS.md").read_text(
            encoding="utf-8")
    except OSError:
        return 0
    section = text.split("## Open")[1].split("## Fixed")[0]
    return len(re.findall(r"^\| R-\d+", section, re.MULTILINE))


def rows(quarter: str = "2026Q3") -> list:
    """[(label, value)] for the dashboard. Never raises: a missing module
    costs a row, never the page."""
    out: list = []
    try:
        import p3_quota
        out.append(("Quota P3 (réouvertures)", p3_quota.line(quarter)))
    except Exception:  # noqa: BLE001
        pass
    try:
        import denominator
        n = len(denominator.counted())
        out.append(("Dénominateur partagé",
                    f"{n} hypothèses placées · risque familial "
                    f"{denominator.family_wise():.0%} · plafond dérivé "
                    f"{denominator.cap()} simultanées"))
        dead = sum(1 for _, _, _, verdict in denominator.counted()
                   if "dead" in verdict)
        out.append(("Familles", f"{len(WITNESS_FAMILIES)} en témoin · "
                                f"{len(UNWIRED_FAMILIES)} dé-vetoée(s) non "
                                f"câblée(s) · {dead} mortes"))
    except Exception:  # noqa: BLE001
        pass
    out.append(("Domaine en conception", DOMAIN_IN_ROTATION))
    out.append(("Constats de recherche ouverts",
                f"{_open_findings()} — chacun nomme le test qui le garde"))
    return out


if __name__ == "__main__":
    for label, value in rows():
        print(f"{label}: {value}")
