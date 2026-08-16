#!/usr/bin/env python3
"""THE shared multiple-comparison ledger (chantier C).

    PYTHONPATH=src ./.venv/bin/python analysis/denominator.py

Five domains do not get five budgets. Every hypothesis ever placed on
this tape — swing or intraday, whichever school it came from — costs the
same currency, and the plan's own cap is derived from it: to hold a
family-wise error at 20% with each test at 5%, `n <= log(0.80)/log(0.95)`
is about **four** hypotheses. Not forty.

The ledger lived inside `analysis/veto22.py` and counted intraday only,
which meant the swing side's four dead mechanical families were free and
the count printed with every intraday verdict was too small. That is the
same shape as R-01: an instrument reporting a number over a population it
had silently narrowed.

Two properties this file exists to hold:

- **It is DATA, not prose.** A count written in a paragraph drifts the
  first time somebody forgets to update it. A list is countable, and its
  entries carry the date and the outcome, so "the n-th bet placed on the
  same tape" is checkable rather than asserted.
- **A death still counts.** The temptation is to count only the
  hypotheses that produced a result worth reporting; that is precisely
  the survivorship the denominator exists to price. Every test placed
  is a test placed.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

#: Family-wise error we are willing to carry, and the per-test alpha it
#: is spent at. Both pre-registered; the cap below is DERIVED from them,
#: never chosen — the same discipline the veto line now follows.
FAMILY_WISE_TARGET = 0.20
PER_TEST_ALPHA = 0.05

#: (date, domain, hypothesis, outcome). Append-only in spirit: an entry
#: is never deleted, because deleting a dead hypothesis is exactly how a
#: denominator shrinks itself into flattery.
LEDGER = (
    # The six selection axes, entered the day the weekly per-axis
    # calibration went live (2026-08-16, comex 4/4: "la multiplicité
    # 6-axes se facture au dénominateur comme 6 regards"). Exploratory
    # reads every Sunday; each axis is one standing opportunity to find
    # something, and it costs the shared currency from day one.
    ("2026-08-16", "selection", "axe regime (calibration hebdomadaire)",
     "en cours (exploratoire)"),
    ("2026-08-16", "selection", "axe structure (calibration hebdomadaire)",
     "en cours (exploratoire)"),
    ("2026-08-16", "selection", "axe funding (calibration hebdomadaire)",
     "en cours (exploratoire)"),
    ("2026-08-16", "selection", "axe oi (calibration hebdomadaire)",
     "en cours (exploratoire)"),
    ("2026-08-16", "selection", "axe perp_cvd (calibration hebdomadaire)",
     "en cours (exploratoire)"),
    ("2026-08-16", "selection",
     "axe spot_premium (calibration hebdomadaire)",
     "en cours (exploratoire)"),
    # HUIT axes, pas six (finding [Q6] du gate, qui a attrapé une vraie
    # sous-facturation) : « 6 axes » était le cadrage historique de la
    # part 4/6, mais `confluence` émet AUSSI volume et spot_perp_div
    # depuis intraday-2.4 — et la calibration lira tout ce que les
    # cartes portent. Deux regards de plus, facturés ; le test de
    # parité tient désormais ce ledger à ce que `confluence` émet.
    ("2026-08-16", "selection", "axe volume (calibration hebdomadaire)",
     "en cours (exploratoire)"),
    ("2026-08-16", "selection",
     "axe spot_perp_div (calibration hebdomadaire)",
     "en cours (exploratoire)"),
    # NEUF regards, pas huit — trouvé en lisant le PREMIER rapport de
    # calibration (2026-08-16) : la calibration découvre les axes depuis
    # les cartes, et quatre cartes anciennes portent `spot_confirm`, un
    # axe que `confluence` n'émet plus. Le test de parité tient le
    # ledger aux axes émis AUJOURD'HUI ; celui-ci est un regard sur les
    # cartes d'HIER, rendu chaque dimanche tant que ces cartes sont dans
    # le set — un regard rendu est un regard facturé. Libellé hors du
    # motif « (calibration » exprès : la parité ne le compare pas à
    # `confluence`, qui ne l'émettra plus jamais.
    ("2026-08-16", "selection",
     "axe spot_confirm (historique — porté par d'anciennes cartes, "
     "lu par la calibration)",
     "en cours (exploratoire)"),
    # T6/T7/T8 — the first families harvested through stage 1 rather
    # than proposed by a panel (2026-08-13, from named X accounts).
    # They count from the day they are WIRED, not from a verdict: the
    # denominator prices opportunities to find something, and a witness
    # arm running forward is exactly one such opportunity.
    ("2026-08-13", "orderflow", "T6 CVD/OI divergence fade", "en cours"),
    ("2026-08-13", "positioning", "T7 crowded-side squeeze fade", "en cours"),
    ("2026-08-13", "liquidity", "T8 liquidation-cluster compression break",
     "en cours"),
    # --- price/structure, swing (analysis/backtest_structure.py) --------
    ("2026-07-30", "structure", "V1 structure levels alone", "dead"),
    ("2026-07-30", "structure", "V2 levels + filters", "dead (IS->OOS)"),
    ("2026-07-30", "structure", "V3 levels + regime", "dead"),
    ("2026-07-30", "auction", "V4 Tradingriot AMT cells", "dead (OOS net)"),
    ("2026-07-30", "positioning", "V5 funding extremes", "dead (OOS net)"),
    # --- intraday 2.0 ---------------------------------------------------
    ("2026-08-09", "auction", "2.0 sweep-reclaim", "dead (instrument)"),
    ("2026-08-09", "auction", "2.0 IB break-retest", "dead"),
    # --- intraday 2.1 ---------------------------------------------------
    ("2026-08-09", "orderflow", "2.1 F1 absorption", "dead"),
    ("2026-08-09", "orderflow", "2.1 F2 vwap break", "dead"),
    ("2026-08-09", "orderflow", "2.1 F3 cascade", "dead"),
    ("2026-08-09", "positioning", "2.1 F4 funding fade", "demoted to witness"),
    # --- intraday 2.2 ---------------------------------------------------
    ("2026-08-09", "auction", "2.2 T1 sweep-reclaim (pooled)",
     "dead by instrument fault (R-01) — still counted, see below"),
    ("2026-08-09", "orderflow", "2.2 T2 absorption", "witness, wired"),
    ("2026-08-09", "orderflow", "2.2 T3 capitulation fade", "witness, wired"),
    ("2026-08-10", "orderflow", "2.2 T4 impulse-pullback", "witness, wired"),
    ("2026-08-11", "auction", "2.2 T1 sweep-reclaim (CVD-confirmed)",
     "witness, wired"),
    ("2026-08-12", "auction", "2.2 T5 long-gamma liquidity sweep",
     "witness, wired"),
    # --- selection layer -------------------------------------------------
    ("2026-08-11", "selection", "SELECT_MIN monotone response curve",
     "pre-registered, collecting"),
)

def counted() -> tuple:
    """EVERY entry. There is no forgiveness clause, and the absence is
    deliberate — it was drafted and removed the same hour.

    The tempting rule was: a hypothesis measured by a demonstrably faulty
    instrument was never really tested, so it should not charge the
    budget. It is wrong twice. A faulty pass still CONSUMED A LOOK at
    this tape — the multiple-comparison count prices opportunities to
    find something, not the quality of the looking. And a forgiveness
    clause recreates, inside the counter, the exact incentive P3 exists
    to close: claim an instrument fault, reclaim budget. P3's quota
    already prices re-measurement; the denominator must not also forgive,
    or a correction becomes cheaper than an honest bet.

    So the pooled T1 death counts AND its CVD-confirmed re-entry counts.
    Re-entering a family on a narrower population is another test, not a
    free do-over.
    """
    return LEDGER


def cap() -> int:
    """The derived ceiling on simultaneous hypotheses."""
    return int(math.floor(math.log(1 - FAMILY_WISE_TARGET)
                          / math.log(1 - PER_TEST_ALPHA)))


def family_wise(n: int = None) -> float:
    """P(at least one false positive at PER_TEST_ALPHA across n tests)."""
    n = len(counted()) if n is None else n
    return 1 - (1 - PER_TEST_ALPHA) ** n


def by_domain() -> dict:
    out: dict = {}
    for _, domain, _, _ in counted():
        out[domain] = out.get(domain, 0) + 1
    return out


def note() -> str:
    """The one-paragraph line every verdict prints."""
    n = len(counted())
    return (f"DENOMINATOR: {n} hypotheses placed on this tape across "
            f"{len(by_domain())} domains. Across {n} independent "
            f"tests the chance at least one shows a spurious "
            f"p<{PER_TEST_ALPHA} result is {family_wise():.0%}. The "
            f"derived cap for a {FAMILY_WISE_TARGET:.0%} family-wise "
            f"error is {cap()} simultaneous hypotheses — a single "
            "positive read is not evidence on its own.")


def render() -> str:
    out = ["# The shared multiple-comparison ledger", "", note(), ""]
    out.append("| date | domain | hypothesis | outcome |")
    out.append("|---|---|---|---|")
    for date, domain, hypothesis, outcome in LEDGER:
        out.append(f"| {date} | {domain} | {hypothesis} | {outcome} |")
    out.append("")
    out.append("## By domain")
    out.append("")
    for domain, n in sorted(by_domain().items(), key=lambda kv: -kv[1]):
        out.append(f"- {domain}: {n}")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    print(render())
