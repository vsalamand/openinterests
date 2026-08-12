#!/usr/bin/env python3
"""The P3 reopening quota, COUNTED (docs/RESEARCH-INTEGRITY.md, P3).

    PYTHONPATH=src ./.venv/bin/python analysis/p3_quota.py

P3 says a death verdict may be reopened only on a DEMONSTRATED
measurement failure, and that each reopening spends **one token of two
per quarter, all families combined**. The quota is what stops "the
instrument was faulty" becoming a universal excuse: any motivated
researcher can find a line of code to criticise, so the scarcity does
the work the argument cannot.

It was declared fixed and public on 2026-08-11 and then **counted
nowhere** — no ledger, no dashboard line, nothing that would notice a
third reopening in a quarter. A quota nobody counts is not a quota, it
is a sentence in a document; that is the exact failure mode this
project's whole research-integrity effort exists to close, reproduced
inside the rule meant to close it.

So the tokens live here, as data. Every request is recorded whether it
was GRANTED or REFUSED — P3 requires the register to carry both, because
a refusal that leaves no trace is indistinguishable from a request that
was never made, and the pattern of refusals is itself evidence about how
plaidable the rule has become.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

#: Tokens per quarter, all families combined. Fixed and public: no
#: case-by-case arbitration, because a discretionary quota is a soft one
#: — every request becomes a negotiation, which is the "plaidable" the
#: rule was written to close (Grok, round 3).
TOKENS_PER_QUARTER = 2

#: (date, quarter, family, verdict, what was demonstrated).
#: verdict: "granted" spends a token; "refused" spends none and is
#: recorded anyway.
REQUESTS = (
    ("2026-08-11", "2026Q3", "T1 sweep-reclaim (intraday)", "granted",
     "R-01: `detect_sweep_reclaim` tags each setup grade B/C and every "
     "2.2 pass pooled both into one number; the split reproduces the "
     "gate 2.0 populations exactly (23 at +0.38R, 62 at -0.36R), and "
     "`test_calibrate_fails_when_populations_are_pooled_together` fails "
     "before the fix and passes after."),
    ("2026-08-11", "2026Q3", "V1-V5 mechanical families (swing)", "granted",
     "The volume profile those backtests read booked each candle's whole "
     "volume at (h+l+c)/3, collapsing a seven-bin profile into two and "
     "misplacing the value area by three bins "
     "(tests/test_volume_profile.py). Cited code, written derivation and "
     "a failing-then-passing test — the three P3 conditions are met. "
     "Granted by the reader on 2026-08-11; it spends the quarter's second "
     "and last token, so no further reopening is possible before October "
     "whatever is found. The re-measurement runs "
     "`analysis/backtest_structure.py --profile spread`, and P1 requires "
     "the `--profile point` control to reproduce the recorded verdicts "
     "FIRST: a re-measurement whose control has silently moved measures "
     "nothing."),
    # OUTCOME, recorded because a spent token with no recorded result is
    # a token nobody can audit.
    ("2026-08-12", "2026Q3", "V1-V5 re-measurement — OUTCOME", "outcome",
     "The correction makes V1 WORSE: tradable n=64 net -0.227R becomes "
     "n=40 net -0.579R, and the observation cohort flips from +0.022R to "
     "-0.154R. No family is resurrected; V1-V4 are now dead on a correct "
     "instrument. V5 is identical to the digit because the funding family "
     "never read the volume profile. The P1 control landed within one "
     "trade of the record rather than on it — the dataset is refetched "
     "each run, so this instrument has no frozen reference and cannot be "
     "exactly re-calibrated (finding R-08)."),
)


def quarter_of(date: str) -> str:
    year, month = int(date[:4]), int(date[5:7])
    return f"{year}Q{(month - 1) // 3 + 1}"


def spent(quarter: str) -> int:
    """Only grants spend. An `outcome` row records what a spent token
    BOUGHT — a token with no recorded result is a token nobody can
    audit — and must not be counted as a second spend."""
    return sum(1 for _, q, _, verdict, _ in REQUESTS
               if q == quarter and verdict == "granted")


def remaining(quarter: str) -> int:
    return max(0, TOKENS_PER_QUARTER - spent(quarter))


def pending(quarter: str) -> tuple:
    return tuple(r for r in REQUESTS
                 if r[1] == quarter and r[3] == "pending")


def line(quarter: str) -> str:
    """The one line the dashboard carries."""
    n_pending = len(pending(quarter))
    tail = f" · {n_pending} en attente d'arbitrage" if n_pending else ""
    return (f"P3 {quarter}: {spent(quarter)}/{TOKENS_PER_QUARTER} jetons "
            f"consommés, {remaining(quarter)} restant(s){tail}")


def render(quarter: str = "2026Q3") -> str:
    out = ["# P3 — le quota de réouvertures", "", line(quarter), ""]
    out.append("| date | trimestre | famille | verdict | défaut démontré |")
    out.append("|---|---|---|---|---|")
    for date, q, family, verdict, why in REQUESTS:
        out.append(f"| {date} | {q} | {family} | **{verdict}** | {why} |")
    out.append("")
    out.append("Un refus est inscrit comme une acceptation : sans trace, un "
               "refus est indiscernable d'une demande jamais faite, et la "
               "suite des refus est elle-même une mesure de la plaidabilité "
               "de la règle.")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    print(render())
