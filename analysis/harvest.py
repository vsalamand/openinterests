#!/usr/bin/env python3
"""STAGE 1, v0 — harvesting candidate ideas from our own journal.

    PYTHONPATH=src ./.venv/bin/python analysis/harvest.py
    PYTHONPATH=src ./.venv/bin/python analysis/harvest.py --write

docs/INTRADAY-CYCLE.md stage 1. The pre-registered funnel gate ruled for
this before stage 5: `r_attribution.py` measured 0.33 selected setups per
day against a floor of 2.0, so portfolio rules would govern almost
nothing. Three panel voices reached the same conclusion independently.

WHY THIS SOURCE, AND ONLY THIS ONE
----------------------------------
`docs/IDEA-ENGINE.md` grew to five scored rounds and 3.6/5 without a line
of code — the exact failure Vincent stopped ("ça tourne en boucle").
This is the v0 that document should have been: ONE source, running, no
LLM, no network, no schema registry, no whitelist, no quota. The
governance can come back when there is a flow to govern.

The source chosen is the journal itself, because it is the only one that
speaks about OUR tape, costs nothing, and reads what our detectors
already saw and discarded. A thin funnel is not evidence that the market
offers nothing; it is evidence that what we look at, we mostly refuse.

THE TEMPORAL LOCK, KEPT
-----------------------
One lock survives the simplification, because without it this source is
actively harmful: an idea born from our own tape carries its CAPTURE
DATE, and any detector built from it is measured only on data AFTER that
date. Harvesting an anomaly and then re-testing it on the window that
suggested it is the garden of forking paths with extra steps. The date is
written at capture, never decided at reading.

The second lock kept: ONE entry per source anomaly. Five ideas from the
same anomaly are one bet wearing five hats, and the shared denominator
cannot see the difference.

WHAT IT LOOKS FOR
-----------------
Four deterministic questions, each answerable from the journal alone, and
each pointing at a different way the funnel could be starved:

  A1 frontier_paid      the selection threshold discarded winners
  A2 null_beats_raw     the detector is worse than a random entry
  A3 selection_negative selection destroys R rather than adding it
  A4 unjudgeable_axes   missing data caps the score and starves selection

A1 and A4 are the two that plausibly explain a 0.33/day funnel. A2 and A3
are the ones that would be bad news, which is why they are asked.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import r_attribution as ra                                 # noqa: E402

REPO = Path(__file__).resolve().parent.parent

#: Where captured ideas live. Append-only in spirit; `--write` refuses to
#: re-add an anomaly already in the file, which is how "one entry per
#: source anomaly" is enforced mechanically rather than by memory.
POOL = "data/idea_pool.jsonl"

#: An anomaly needs this many observations before it is worth a slot. The
#: same floor `r_attribution` uses to refuse calling a link a reading —
#: an idea harvested from two trades is a story about two trades.
MIN_OBS = 5

#: A1: a frontier setup that resolved above this counts as "the threshold
#: discarded a winner". Zero, not a margin: the question is whether the
#: refused population made money at all, and a chosen margin here would
#: be the first free parameter in a file whose whole point is not to have
#: any.
WIN_R = 0.0

#: A4: an axis unjudgeable on more than this share of setups is a data
#: gap, not a market fact. Above it, the axis caps every score it touches
#: and the selection layer starves on missing data rather than on
#: disagreement.
UNJUDGEABLE_SHARE = 0.5


#: Selection context this stage needs on top of the attribution row.
EXTRA = {"sel_score": "sel_score", "sel_frontier": "sel_frontier",
         "unjudgeable": "sel_unjudgeable"}


def load_rows(path: Path, days: "int | None" = None) -> list:
    """Journal rows carrying the selection fields the anomalies need.

    ONE parser: `r_attribution.load_rows` grafts the extras during its own
    walk. The first draft of this file re-walked the journal and matched
    the two passes BY INDEX, which is the twin-drift defect in miniature —
    it would have silently mislabelled every row the moment the two walks
    filtered differently, and `days` already makes them filter
    differently.
    """
    return ra.load_rows(path, days, extra=EXTRA)


def _anomaly_id(kind: str, scope: str) -> str:
    """Stable across runs: the same anomaly must not be captured twice on
    two different days under two different ids."""
    return hashlib.sha256(f"{kind}:{scope}".encode()).hexdigest()[:12]


def frontier_paid(rows: list) -> list:
    """A1 — the threshold refused setups that went on to pay.

    Read per family, not per card: one anomaly, one specification. A
    family whose refused frontier band is profitable is the single most
    direct explanation of a starved funnel, and the cheapest to act on
    because the detector already exists.
    """
    out = []
    families = {r["family"] for r in rows if r["family"]}
    for family in sorted(families):
        band = [r for r in rows
                if r["family"] == family and r["arm"] == "raw"
                and bool(r["sel_frontier"])]
        if len(band) < MIN_OBS:
            continue
        winners = [r for r in band if r["r"] > WIN_R]
        mean = sum(r["r"] for r in band) / len(band)
        if mean > WIN_R:
            out.append({
                "kind": "frontier_paid", "scope": family,
                "observation": (
                    f"la bande frontière de `{family}` — les setups que le "
                    f"seuil refuse de justesse — rend {mean:+.3f}R sur "
                    f"{len(band)} observations ({len(winners)} gagnants). "
                    "Le seuil de sélection jette une population rentable."),
                "n": len(band), "mean_r": mean})
    return out


def null_beats_raw(chain_result: dict, scope: str) -> list:
    """A2 — the floor beats the detector.

    The one anomaly nobody wants to find and everybody should look for: if
    a deterministic pseudo-random entry outperforms what the detectors
    pick, the detectors are not merely weak, they are anti-predictive, and
    every downstream stage is decorating noise.
    """
    lv = chain_result["levels"]
    if (lv["null"]["n"] < MIN_OBS or lv["raw"]["n"] < MIN_OBS
            or lv["null"]["mean"] is None or lv["raw"]["mean"] is None):
        return []
    if lv["null"]["mean"] <= lv["raw"]["mean"]:
        return []
    return [{
        "kind": "null_beats_raw", "scope": scope,
        "observation": (
            f"le bras null rend {lv['null']['mean']:+.3f}R (n="
            f"{lv['null']['n']}) contre {lv['raw']['mean']:+.3f}R (n="
            f"{lv['raw']['n']}) pour les setups détectés : une entrée "
            "déterministe bat la détection. Si ça tient, la détection est "
            "anti-prédictive et non simplement faible."),
        "n": lv["raw"]["n"], "mean_r": lv["raw"]["mean"]}]


def selection_negative(chain_result: dict, scope: str) -> list:
    """A3 — selection subtracts R instead of adding it."""
    lv = chain_result["levels"]
    if (lv["raw"]["n"] < MIN_OBS or lv["selected"]["n"] < MIN_OBS
            or lv["raw"]["mean"] is None or lv["selected"]["mean"] is None):
        return []
    delta = lv["selected"]["mean"] - lv["raw"]["mean"]
    if delta >= 0:
        return []
    return [{
        "kind": "selection_negative", "scope": scope,
        "observation": (
            f"la sélection coûte {delta:+.3f}R par trade (détecté "
            f"{lv['raw']['mean']:+.3f}R n={lv['raw']['n']}, sélectionné "
            f"{lv['selected']['mean']:+.3f}R n={lv['selected']['n']}) : "
            "la couche de sélection retire du R au lieu d'en ajouter."),
        "n": lv["selected"]["n"], "mean_r": delta}]


def unjudgeable_axes(rows: list) -> list:
    """A4 — an axis that is almost never judgeable.

    A confluence axis returning `None` most of the time does not express
    disagreement, it expresses a data gap; and because the score has a
    judgeable floor, that gap silently caps every setup it touches. This
    is the starvation explanation that costs no new research to fix — the
    data either exists or it does not.
    """
    scored = [r for r in rows
              if r["arm"] == "raw" and r["unjudgeable"] is not None]
    if len(scored) < MIN_OBS:
        return []
    counts: dict = {}
    for row in scored:
        for axis in row["unjudgeable"]:
            counts[axis] = counts.get(axis, 0) + 1
    out = []
    for axis, n in sorted(counts.items()):
        share = n / len(scored)
        if share > UNJUDGEABLE_SHARE:
            out.append({
                "kind": "unjudgeable_axis", "scope": axis,
                "observation": (
                    f"l'axe `{axis}` est non jugeable sur {share:.0%} des "
                    f"setups détectés ({n}/{len(scored)}) : il ne mesure "
                    "pas un désaccord, il mesure une donnée absente, et il "
                    "plafonne tous les scores qu'il touche."),
                "n": n, "mean_r": None})
    return out


def harvest(path: Path, days: "int | None" = None) -> list:
    """Every anomaly the journal supports today, deduped by identity."""
    rows = load_rows(path, days)
    found: list = []
    found.extend(frontier_paid(rows))
    found.extend(unjudgeable_axes(rows))
    for cohort, sub in sorted(ra.cohorts(rows).items()):
        result = ra.analyse(sub)
        found.extend(null_beats_raw(result, cohort))
        found.extend(selection_negative(result, cohort))
    seen = set()
    out = []
    for item in found:
        item["id"] = _anomaly_id(item["kind"], item["scope"])
        if item["id"] in seen:
            continue
        seen.add(item["id"])
        out.append(item)
    return out


def existing(pool: Path) -> set:
    if not pool.exists():
        return set()
    ids = set()
    for line in pool.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                ids.add(json.loads(line)["id"])
            except (ValueError, KeyError):
                continue
    return ids


def to_write(items: list, pool: Path) -> list:
    """Anomalies not already captured — the one-entry-per-anomaly lock."""
    known = existing(pool)
    return [i for i in items if i["id"] not in known]


def entry(item: dict, captured: str) -> dict:
    """A pool row. `captured` is the temporal lock and is supplied by the
    caller rather than read from a clock, so a replay produces the same
    file and the date can never drift to the day somebody re-ran this."""
    row = {"id": item["id"], "captured": captured, "status": "captée",
           "source": "journal", "kind": item["kind"], "scope": item["scope"],
           "observation": item["observation"], "n": item["n"],
           "mean_r": item["mean_r"],
           "measured_after": captured}
    # Attribution, when the source has it (Vincent, 2026-08-12: record
    # the trader behind the idea). Kept optional rather than defaulted to
    # an empty list: the journal source has no author, and writing `[]`
    # for it would make "nobody said this" look like "we lost the name".
    for key in ("handles", "posts", "strength", "notes"):
        if item.get(key):
            row[key] = item[key]
    return row


def render(items: list, pool: Path) -> str:
    out = ["# Moisson d'idées — les anomalies de notre propre journal", ""]
    if not items:
        out.append("Aucune anomalie au-dessus des planchers. Ce n'est pas "
                   "un journal sain : c'est un journal trop petit — "
                   f"chaque anomalie demande au moins {MIN_OBS} "
                   "observations, et le débit mesuré est de 0,33 setup "
                   "sélectionné par jour.")
        return "\n".join(out) + "\n"
    known = existing(pool)
    out.append(f"{len(items)} anomalie(s), dont "
               f"{sum(1 for i in items if i['id'] not in known)} nouvelle(s).")
    out.append("")
    for item in items:
        flag = "déjà captée" if item["id"] in known else "**nouvelle**"
        out.append(f"## `{item['kind']}` · {item['scope']} — {flag}")
        out.append("")
        out.append(item["observation"])
        out.append("")
        out.append(f"n={item['n']} · id `{item['id']}`")
        out.append("")
    out.append("Toute idée née d'ici porte sa DATE DE CAPTURE, et son "
               "détecteur n'est mesuré que sur les données postérieures : "
               "rejouer une anomalie sur la fenêtre qui l'a inspirée ne "
               "pré-enregistre rien.")
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--journal", default="data/filtered_cards.jsonl")
    ap.add_argument("--pool", default=POOL)
    ap.add_argument("--days", type=int, default=None)
    ap.add_argument("--captured", default=None,
                    help="capture date (YYYY-MM-DD); required with --write")
    ap.add_argument("--write", action="store_true",
                    help="append new anomalies to the pool")
    args = ap.parse_args()
    path = Path(args.journal)
    if not path.is_absolute():
        path = REPO / path
    pool = Path(args.pool)
    if not pool.is_absolute():
        pool = REPO / pool
    items = harvest(path, args.days)
    print(render(items, pool))
    if args.write:
        # THE TEMPORAL LOCK, and the production defect it caused. The rule
        # was "supplied, never clocked", so that a replay reproduces the
        # file byte for byte and a date can never drift to the day
        # somebody re-ran this. Correct — and it made the daily runner a
        # NO-OP: a cron has no human to supply a date, so stage 1 fired
        # every morning, printed its harvest, and wrote nothing. The pool
        # did not exist on the box (probe, 2026-08-13).
        #
        # The distinction that was missing: this source is LIVE. It mines
        # our own journal at the instant it runs, so the clock IS the true
        # capture date and reading it back-dates nothing. What the rule
        # actually protects is the PASTE path — an answer captured on
        # Monday and written on Thursday — and that path lives in
        # harvest_x.py, where the requirement stays.
        captured = args.captured or date.today().isoformat()
        if not args.captured:
            print(f"date de capture horodatée : {captured} (source vive — "
                  "la moisson a lieu maintenant)")
        fresh = to_write(items, pool)
        pool.parent.mkdir(parents=True, exist_ok=True)
        with pool.open("a", encoding="utf-8") as fh:
            for item in fresh:
                fh.write(json.dumps(entry(item, captured),
                                    ensure_ascii=False) + "\n")
        print(f"{len(fresh)} anomalie(s) ajoutée(s) à {pool}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
