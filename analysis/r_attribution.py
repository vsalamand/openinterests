#!/usr/bin/env python3
"""WHERE THE R IS WON AND LOST — the chain decomposition (stage 6).

    PYTHONPATH=src ./.venv/bin/python analysis/r_attribution.py
    PYTHONPATH=src ./.venv/bin/python analysis/r_attribution.py --days 30

docs/INTRADAY-CYCLE.md §2. Today, when a card loses 1R, nobody knows
WHICH stage lost it — the family had no edge, the selection picked the
wrong ones, the target was out of reach, the stop was too tight. Without
an answer, optimising stage 7 is tuning by taste, which is exactly why it
has never fed back.

THE FORM: A CHAIN, NOT INDEPENDENT EFFECTS
------------------------------------------
The first draft decomposed R into four effects measured "all else equal".
Gemini's panel objection killed it and was right: effects measured
independently DO NOT SUM to the total, because selection and geometry are
not orthogonal, and the residue lands silently on the raw-edge term.

The fix is not a covariance term, it is a different shape — nested
populations, each link the difference between two consecutive stages:

    R(null) -> R(detected) -> R(selected) -> R(taken) -> R(filled) -> R(managed)

The links TELESCOPE: their sum is the last stage's mean, exactly, with no
independence assumed anywhere. What is given up instead is
order-independence — a link is worth what it is worth GIVEN the links
before it. That cost is real, it is declared, and the order chosen is the
only defensible one: the pipeline's own. It also happens to answer the
operational question ("what does this stage add on top of what precedes
it"), which is the one you need in order to decide where to spend effort.

WHAT IS REALISED, AND WHAT IS NOT
---------------------------------
The heaviest correction, and the panel did not find this one: **geometry
is not an attributable term today**. `intraday_scan.py` journals the
SELECTED arm as `dict(setup)` — a copy. The two arms carry the SAME
entry, stop and target, so nothing realised separates them on that axis,
and a "geometry" term computed from the journal would measure zero while
presenting itself as a measurement.

    link         | realised today | why
    -------------|----------------|--------------------------------------
    floor        | YES            | the null arm is journalled
    detection    | YES            | raw arm vs null arm
    selection    | YES            | selected arm vs raw arm
    geometry     | no (virtual)   | both arms share the detector's levels
    portfolio    | no             | stage 5 does not exist yet
    execution    | no             | stage 5 does not exist yet
    management   | no (virtual)   | intraday runs UNMANAGED by doctrine

So this script computes the three realised links and says so about the
rest, rather than printing seven numbers of which four are zero for
reasons the reader cannot see. And the shape of that table is itself the
finding: the two informative links are DETECTION and SELECTION — stages 1
and 4, which is where the north star says R comes from.

TWO NUMBERS THAT ARE NOT THE SAME THING
---------------------------------------
Cumulative R is the north star, but it does NOT decompose the way the
per-trade chain does: the arms hold different numbers of trades, so a sum
cannot telescope. What decomposes is R PER TRADE; the count is a separate
lever, and it is reported separately as the funnel throughput. Confusing
"we earn more per trade" with "we take more trades" is how a scale change
gets mistaken for an edge.

The throughput is not decoration either — docs/INTRADAY-CYCLE.md §6 makes
it the pre-registered gate that decides whether stage 5 (portfolio rules)
or stage 1 (harvest) gets built next. The threshold was written before
this script printed its first number.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.research import strata                  # noqa: E402

REPO = Path(__file__).resolve().parent.parent

#: The chain, in pipeline order. Each link is (name, from_arm, to_arm):
#: the mean R of `to_arm` minus the mean R of `from_arm`. `None` as
#: `from_arm` marks the base of the chain, which is a level and not a
#: difference.
CHAIN = (
    ("plancher (bras null)", None, "null"),
    ("détection", "null", "raw"),
    ("sélection", "raw", "selected"),
)

#: Links the chain would carry if the stages existed. Printed as an
#: honest absence rather than omitted: a decomposition that silently
#: stops at the third link reads as complete.
NOT_REALISED = (
    ("géométrie", "virtuel — les bras RAW et SELECTED partagent les "
                  "niveaux du détecteur ; recalculable sur MFE/MAE"),
    ("portefeuille", "étape 5 non construite — coût des trades refusés"),
    ("exécution", "étape 5 non construite — écart fill réel / théorique"),
    ("gestion", "virtuel — l'intraday tourne UNMANAGED par doctrine"),
)

#: Pre-registered in docs/INTRADAY-CYCLE.md §6, BEFORE this script ran:
#: below this many selected setups per day, portfolio rules govern
#: nothing and stage 1 is built before stage 5.
FUNNEL_GATE_PER_DAY = 2.0

#: Floats compared at this tolerance. The telescoping identity is exact
#: in the reals; in binary floating point it is exact to rounding.
EPS = 1e-9


def load_rows(path: Path, days: "int | None" = None) -> list:
    """Resolved cards, one row per resolution, carrying their arm.

    Every arm is kept — unlike `select_min_read.load_rows`, which takes
    the raw arm alone because its arms nest. Here the nesting IS the
    measurement: each link is one arm against the previous.
    """
    rows: list = []
    cards: dict = {}
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("event") == "emitted":
            cards[ev["card"]["card_id"]] = ev["card"]
        elif ev.get("event") == "resolved" and ev.get("r") is not None:
            card = cards.get(ev.get("card_id"))
            if card is None:
                continue
            ctx = card.get("context") or {}
            rows.append({"arm": ctx.get("arm"),
                         "family": ctx.get("family"),
                         "asset": card.get("asset"),
                         # The cohort key. A detection link is only
                         # comparable across time if the detector and the
                         # data behind it are identified (ChatGPT, round
                         # 1) — so the version rides every row and the
                         # stratification invariant refuses to pool.
                         "ruleset": card.get("ruleset"),
                         "day": (ev.get("ts") or "")[:10],
                         "r": float(ev["r"])})
    if days is not None:
        keep = sorted({r["day"] for r in rows if r["day"]})[-days:]
        rows = [r for r in rows if r["day"] in keep]
    return rows


def mean_r(rows: list, arm: str) -> "float | None":
    """Mean R of one arm, or None when the arm is empty.

    None rather than 0.0 on purpose: an arm that resolved nothing has no
    expectancy, and a zero would be indistinguishable from an arm that
    resolved to break-even — which is a real and different result.
    """
    values = [r["r"] for r in rows if r["arm"] == arm]
    return sum(values) / len(values) if values else None


def chain(rows: list) -> dict:
    """The realised links, plus the identity that guarantees the sum.

    Returns `links` (name -> R per trade, or None where an arm is empty),
    `terminal` (the mean of the last arm the chain reaches) and `total`
    (the links summed). `total == terminal` is the telescoping identity —
    true by construction, asserted anyway so a future edit that breaks it
    fails loudly instead of printing a plausible decomposition.
    """
    links: dict = {}
    terminal_arm = None
    for name, from_arm, to_arm in CHAIN:
        to_mean = mean_r(rows, to_arm)
        if to_mean is None:
            links[name] = None
            continue
        if from_arm is None:
            links[name] = to_mean
        else:
            from_mean = mean_r(rows, from_arm)
            if from_mean is None:
                # The previous arm is empty, so this link is not a
                # difference anyone can take. Breaking the chain here is
                # the honest move: carrying on would silently redefine
                # the link as a level.
                links[name] = None
                continue
            links[name] = to_mean - from_mean
        terminal_arm = to_arm
    known = [v for v in links.values() if v is not None]
    total = sum(known) if known else None
    terminal = mean_r(rows, terminal_arm) if terminal_arm else None
    return {"links": links, "total": total, "terminal": terminal,
            "terminal_arm": terminal_arm}


def funnel(rows: list) -> dict:
    """Throughput per day, per arm — the gate of §6, and the scale lever.

    Counted over the days the journal actually covers, not over the
    calendar: a period containing weekends (the scan is weekday-only)
    would understate a rate that is fine.
    """
    days = {r["day"] for r in rows if r["day"]}
    n_days = len(days) or 1
    out = {"days": n_days}
    for arm in ("null", "raw", "selected"):
        n = sum(1 for r in rows if r["arm"] == arm)
        out[arm] = {"n": n, "per_day": n / n_days}
    return out


def cumulative(rows: list, arm: str) -> float:
    """Cumulative R of one arm — the north star, and NOT a link.

    Deliberately not folded into `chain`: cumulative R is
    `n * mean`, so pooling it with the per-trade chain would let a change
    in HOW MANY trades were taken read as a change in edge.
    """
    return sum(r["r"] for r in rows if r["arm"] == arm)


def read(path: Path, days: "int | None" = None) -> dict:
    rows = load_rows(path, days)
    result = chain(rows)
    result["funnel"] = funnel(rows)
    result["rows"] = rows
    result["cumulative"] = {arm: cumulative(rows, arm)
                            for arm in ("null", "raw", "selected")}
    if result["total"] is not None and result["terminal"] is not None:
        # The identity. It holds by construction; the assert is here so
        # that a future link inserted in the wrong order — or a link
        # redefined as a level — fails the run instead of quietly
        # producing numbers that no longer add up to anything.
        assert abs(result["total"] - result["terminal"]) < EPS, (
            f"chain does not telescope: links sum to {result['total']}, "
            f"terminal arm {result['terminal_arm']} means "
            f"{result['terminal']}")
    return result


def _fmt(value: "float | None", unit: str = "R") -> str:
    return "—" if value is None else f"{value:+.3f}{unit}"


def render(result: dict) -> str:
    rows = result["rows"]
    out = ["# Où le R se gagne et se perd", ""]
    if not rows:
        out.append("Aucune carte résolue sur la période : rien à "
                   "décomposer. Ce n'est pas un résultat nul, c'est une "
                   "absence de données.")
        return "\n".join(out) + "\n"

    f = result["funnel"]
    out.append(f"{len(rows)} résolutions sur {f['days']} jours de journal.")
    out.append("")
    out.append("## La chaîne, en R par trade")
    out.append("")
    out.append("| maillon | R/trade | statut |")
    out.append("|---|---|---|")
    for name, _, _ in CHAIN:
        out.append(f"| {name} | {_fmt(result['links'][name])} | réalisé |")
    for name, why in NOT_REALISED:
        out.append(f"| {name} | — | {why} |")
    out.append("")
    if result["total"] is not None:
        out.append(f"**Somme des maillons : {_fmt(result['total'])}** = "
                   f"espérance du bras `{result['terminal_arm']}` "
                   f"({_fmt(result['terminal'])}) — l'identité "
                   "télescopique, vérifiée à l'exécution.")
    else:
        out.append("La chaîne ne se ferme pas : un bras est vide. "
                   "Les maillons manquants sont marqués `—`.")
    out.append("")

    out.append("## Le débit — l'autre levier, qui n'est pas un maillon")
    out.append("")
    out.append("| bras | n | par jour |")
    out.append("|---|---|---|")
    for arm in ("null", "raw", "selected"):
        out.append(f"| {arm} | {f[arm]['n']} | {f[arm]['per_day']:.2f} |")
    out.append("")
    sel_rate = f["selected"]["per_day"]
    verdict = ("étape 1 (moisson) AVANT étape 5"
               if sel_rate < FUNNEL_GATE_PER_DAY
               else "étape 5 (portefeuille) AVANT étape 1")
    out.append(f"Porte pré-enregistrée (§6, seuil {FUNNEL_GATE_PER_DAY} "
               f"setups sélectionnés/jour, écrit avant ce chiffre) : "
               f"**{verdict}**.")
    out.append("")

    out.append("## R cumulé — la north star")
    out.append("")
    for arm, value in result["cumulative"].items():
        out.append(f"- `{arm}` : {_fmt(value)}")
    out.append("")
    out.append("Le cumulé ne se décompose PAS comme la chaîne : les bras "
               "ne portent pas le même nombre de trades, donc une somme "
               "ne télescope pas. Ce qui se décompose est le R PAR TRADE ; "
               "le nombre de trades est un levier distinct, lu ci-dessus.")
    out.append("")

    # The invariant that found R-01 still live in `replay22`. An
    # aggregate that has silently narrowed its population is the defect
    # class this whole effort exists to close, and a decomposition is
    # exactly the shape of aggregate that hides one.
    aggregate = {axis: strata.breakdown(rows, axis)
                 for axis in strata.categorical_axes(rows)}
    strata.assert_stratified(rows, aggregate, what="la décomposition du R")
    out.append("## Populations")
    out.append("")
    for axis in sorted(aggregate):
        detail = ", ".join(f"{k}={v}" for k, v in
                           sorted(aggregate[axis].items(), key=lambda kv: str(kv[0])))
        out.append(f"- **{axis}** : {detail}")
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--journal", default="data/filtered_cards.jsonl",
                    help="witness journal carrying the raw/selected/null arms")
    ap.add_argument("--days", type=int, default=None,
                    help="restrict to the last N journal days")
    args = ap.parse_args()
    path = Path(args.journal)
    if not path.is_absolute():
        path = REPO / path
    print(render(read(path, args.days)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
