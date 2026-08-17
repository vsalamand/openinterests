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

The throughput is not decoration either: at 0.33 selected setups a day,
every read is months away, which makes it the binding constraint on the
whole cycle. It is reported and it pronounces nothing — the floor that
used to turn it into a verdict was removed once it had decided the one
build order it existed to decide.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.intraday import book                    # noqa: E402
from openinterests.intraday.instruments import slug        # noqa: E402
from openinterests.intraday import execution               # noqa: E402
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



#: Le bras des cartes `selected` déjà émises. Elles ne sont ni lues ni
#: supprimées : le CTO a demandé exactement ça — *« selected devient mort
#: pour l'attribution mais garde une valeur d'archive d'émission (fills,
#: dédoublonnage) — cessez de le lire, ne le supprimez pas encore »*.
TWIN_ARM = "jumeau (archive)"

#: Les cartes `raw` sans score. Un score ABSENT et un score FAIBLE sont
#: deux faits différents : les confondre serait l'inversion faux-négatif
#: R-05 que le veto a fermée. Elles restent comptées, dans leur propre
#: seau, et n'entrent dans aucun maillon.
UNSCORED_ARM = "raw (sans score)"


def derived_arm(row: dict) -> str:
    """Le groupe d'une setup card, rejoué avec LA FONCTION DE PRODUCTION.

    LE DÉFAUT QUE ÇA CORRIGE. La première version appliquait un simple
    seuil, `sel_score >= 4`. Or la règle de production a TROIS
    conditions : un veto de structure (un setup qui n'est pas à un
    niveau est rejeté quel que soit son score), un minimum d'axes
    évaluables, et la part de 4 sur 6 calculée sur les axes réellement
    évaluables. Le seuil seul n'en reproduit qu'une.

    Le chiffre publié ce jour-là mesurait donc une règle que la
    production ne fait pas tourner. L'écart se voyait dans la donnée —
    11 setup cards passaient le seuil, 2 doublons seulement avaient été
    émis — et c'est ce qui a mené au code.

    LA FONCTION EST IMPORTÉE, JAMAIS RECOPIÉE. Réécrire les trois
    conditions ici créerait deux implémentations d'une même décision,
    qui divergeraient au premier changement de règle : le défaut de
    surfaces jumelles que ce projet paie en boucle.

    Aucune ligne n'est jetée : chacune atterrit dans un groupe nommé,
    parce qu'une population qui rétrécit en silence est la règle 3 de
    `strata`.
    """
    from openinterests.intraday.detect22 import select_verdict
    arm = row.get("arm")
    if arm == "selected":
        return TWIN_ARM
    if arm != "raw":
        return arm                      # contrôle, ou un groupe à venir
    if row.get("sel_score") is None or row.get("sel_axes") is None:
        return UNSCORED_ARM
    selected, _reason, _n = select_verdict(row["sel_score"], row["sel_axes"])
    return "selected" if selected else "raw"


def derive_arms(rows: list) -> list:
    """Les mêmes lignes, avec `arm` dérivé et `emitted_arm` conservé.

    L'étiquette d'origine reste sur la ligne : elle est ce qui permet de
    vérifier la dérivation après coup, et l'effacer rendrait le
    changement invérifiable — ce que le gate appellerait, à raison, une
    correction qu'on ne peut pas auditer.
    """
    out = []
    for row in rows:
        new = dict(row)
        new["emitted_arm"] = row.get("arm")
        new["arm"] = derived_arm(row)
        out.append(new)
    return out

#: Links the chain would carry if the stages existed. Printed as an
#: honest absence rather than omitted: a decomposition that silently
#: stops at the third link reads as complete.
NOT_REALISED = (
    ("géométrie", "virtuel — les bras RAW et SELECTED partagent les "
                  "niveaux du détecteur ; recalculable sur MFE/MAE"),
    ("portefeuille", "mesuré à part — le livre ci-dessous chiffre chaque "
                     "politique ; aucune n'est vive tant que le plafond "
                     "n'est pas tranché"),
    ("exécution", "virtuel — recalculé sur les bougies : le journal "
                  "résout au prix théorique, aucune carte n'a jamais été "
                  "remplie au prix modélisé (voir le recensement)"),
    ("gestion", "virtuel — l'intraday tourne UNMANAGED par doctrine"),
)

#: NO FLOOR. There was one — 2 selected setups a day, below which stage
#: 5 was to wait for stage 1 — and Vincent removed it 2026-08-12: *« il
#: ne doit pas y avoir de plancher de 2 setups/jour »*.
#:
#: It had done its one job: the build order it decided is decided. Kept
#: any longer it would only manufacture a verdict every day from a number
#: nobody chose on evidence — 2.0 was picked because it sounded like a
#: minimum, which is the same class as the two-account rule and the
#: weekly quota, both removed the same day.
#:
#: The THROUGHPUT is still reported, because it is a real measurement and
#: the binding constraint on everything: at 0.33 selected setups a day,
#: any read is months away. It simply no longer pronounces.

#: Row keys that are NOT strata: an identifier identifies, it does not
#: partition, and an instant is continuous. They ride the rows because
#: stage 5 needs them, and they are excluded from axis DISCOVERY only —
#: every other key a row grows still has to appear in the populations
#: block.
NON_AXES = ("card_id", "created_at", "res_ts")

#: The gate reads a ROLLING window rather than the whole journal, so one
#: volatile fortnight cannot flip a decision that costs weeks of build.
GATE_WINDOW_DAYS = 14

#: Below this many resolutions, a link is reported and explicitly NOT
#: called a reading. The same floor the cohort report uses for its
#: slices; the first real run produced a selection link of -0.604R on a
#: single trade, which is a number and not a measurement.
LINK_MIN_N = 8

#: Floats compared at this tolerance. The telescoping identity is exact
#: in the reals; in binary floating point it is exact to rounding.
EPS = 1e-9


def load_rows(path: Path, days: "int | None" = None,
              extra: "dict | None" = None) -> list:
    """Resolved cards, one row per resolution, carrying their arm.

    Every arm is kept — unlike `select_min_read.load_rows`, which takes
    the raw arm alone because its arms nest. Here the nesting IS the
    measurement: each link is one arm against the previous.

    `extra` maps row key -> context key for callers that need more of the
    emission context (stage 1's harvest needs the selection fields). It
    exists so there is ONE parser: a second walk grafting fields by index
    onto these rows is the twin-drift defect, and the first draft of
    `harvest.py` had exactly that bug. The extras stay OUT of the default
    row on purpose — every key here becomes a stratification axis, and
    the chain's population block should not grow axes that the chain does
    not slice on.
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
            row = {"arm": ctx.get("arm"),
                   "family": ctx.get("family"),
                   "asset": card.get("asset"),
                   # Identity and the two instants. Stage 5 needs them —
                   # capacity is an OVERLAP property, so a book cannot be
                   # replayed from rows that only carry the day. They ride
                   # the ONE parser rather than a second walk grafting
                   # timestamps by index, which is the twin-drift defect
                   # `harvest.py` already paid for once.
                   "card_id": ev.get("card_id"),
                   "direction": card.get("direction"),
                   "created_at": card.get("created_at"),
                   "res_ts": ev.get("ts"),
                   # Geometry, for stage 5's fill census. Floats, so
                   # `is_categorical` keeps them out of axis discovery
                   # without needing a NON_AXES entry.
                   "entry": _entry_of(card),
                   "invalidation": card.get("invalidation"),
                   # The cohort key. A detection link is only comparable
                   # across time if the detector and the data behind it
                   # are identified (ChatGPT, round 1) — so the version
                   # rides every row and the stratification invariant
                   # refuses to pool.
                   "ruleset": card.get("ruleset"),
                   "day": (ev.get("ts") or "")[:10],
                   "r": float(ev["r"])}
            for key, ctx_key in (extra or {}).items():
                row[key] = ctx.get(ctx_key)
            rows.append(row)
    if days is not None:
        keep = sorted({r["day"] for r in rows if r["day"]})[-days:]
        rows = [r for r in rows if r["day"] in keep]
    return rows


def _entry_of(card: dict) -> "float | None":
    """The card's intended fill. Intraday cards carry a zero-width entry
    zone (`at_signal`), so either bound is the same number; a swing card
    with a real zone takes the side its direction enters from."""
    zone = card.get("entry_zone") or {}
    lo, hi = zone.get("min"), zone.get("max")
    if lo is None or hi is None:
        return None
    return hi if card.get("direction") == "long" else lo


def load_candles(directory: Path, assets: "set | list") -> dict:
    """`{asset: candles}` from the scan's own 5m caches.

    Missing is MISSING: an asset with no cache maps to an empty list and
    its cards leave the fill census counted, never scored at zero.
    """
    out = {}
    for asset in sorted(set(assets)):
        # The scan's own slug, never a hand-rebuilt path (2026-08-16):
        # HIP-3 names carry a colon the scan strips from file names, so
        # this line was silently reading every RWA asset's candles as
        # an empty list — "missing is missing" hid a name mismatch.
        path = directory / f"scan_5m_{slug(asset)}.jsonl"
        rows = []
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    try:
                        rows.append(json.loads(line))
                    except ValueError:
                        continue
        out[asset] = sorted(rows, key=lambda c: c.get("t") or 0)
    return out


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
    prefix: list = []
    terminal_arm = None
    unbroken = True
    for name, from_arm, to_arm in CHAIN:
        to_mean = mean_r(rows, to_arm)
        from_mean = mean_r(rows, from_arm) if from_arm else None
        if to_mean is None or (from_arm is not None and from_mean is None):
            # An empty arm on either side: this link is not a difference
            # anyone can take. Breaking the chain here is the honest
            # move — carrying on would silently redefine the link as a
            # level.
            links[name] = None
            unbroken = False
            continue
        links[name] = to_mean if from_arm is None else to_mean - from_mean
        if unbroken:
            # Only the UNBROKEN PREFIX telescopes. A link computed after
            # a gap is still reported — it is real information — but it
            # is not part of a chain that sums to anything, and summing
            # it in was a live crash: a cohort holding raw and selected
            # but no null arm tripped the identity assert, because the
            # sum of the links that happened to be computable is not the
            # terminal level. Found by a test, not by production.
            prefix.append(name)
            terminal_arm = to_arm
    total = sum(links[n] for n in prefix) if prefix else None
    terminal = mean_r(rows, terminal_arm) if terminal_arm else None
    return {"links": links, "total": total, "terminal": terminal,
            "terminal_arm": terminal_arm, "levels": levels(rows)}


def _ts(value) -> "int | None":
    """ISO instant -> epoch seconds, or None. Same tolerance as the rest
    of the pipeline: a missing or malformed instant is missing, never a
    zero that would read as an interval starting at the epoch."""
    try:
        return int(datetime.fromisoformat(
            str(value).replace("Z", "+00:00")).timestamp())
    except (ValueError, TypeError):
        return None


def effective_n(rows: list) -> dict:
    """{asset: (n_nominal, n_effectif)} — l'indépendance des fills.

    Instrumentation demandée par Risk au comex du 2026-08-16 (4/4) :
    *« LINK_MIN_N trivialement satisfait par des cartes non
    indépendantes »*. Le résolveur (resolver.py) n'a aucune conscience
    inter-cartes — rien n'empêche deux cartes du même actif de partager
    une fenêtre d'ouverture (émission→résolution) et donc le même
    mouvement de marché. Deux cartes dont les fenêtres se chevauchent
    sont comptées comme UNE observation indépendante, jamais deux — même
    algorithme que `analysis/selection_census.py:clusters` (fusion par
    balayage, triée par début de fenêtre), appliqué ici aux mêmes lignes
    que `levels()` compte.

    Les lignes sans `asset` ou sans les deux horodatages (`created_at`,
    `res_ts`) sont exclues du calcul plutôt que devinées — un
    horodatage absent n'est pas une fenêtre nulle (R-05). `n_nominal`
    ici peut donc être inférieur au nombre total de lignes de l'arme :
    la différence est déclarée par l'appelant, jamais taise.
    """
    by_asset: dict = {}
    for r in rows:
        asset = r.get("asset")
        start, end = _ts(r.get("created_at")), _ts(r.get("res_ts"))
        if asset is None or start is None or end is None:
            continue
        by_asset.setdefault(asset, []).append((start, end))
    out = {}
    for asset, spans in by_asset.items():
        spans.sort()
        n_eff, reach = 0, None
        for start, end in spans:
            if reach is None or start > reach:
                n_eff += 1
                reach = end
            else:
                reach = max(reach, end)
        out[asset] = (len(spans), n_eff)
    return out


def levels(rows: list) -> dict:
    """Mean R and n per arm — the LEVELS the links are derived from.

    Published beside the chain because it is the cheapest possible answer
    to the order-dependence the chain buys its exactness with (Gemini
    asked for a quarterly permutation audit; the levels make every
    permutation recomputable by the reader, for free and continuously).
    A link is `to_level - from_level`; give the reader the levels and no
    ordering can hide a residue.

    The `n` is what stops a single trade reading as an expectancy — the
    first real run produced a selection link of -0.604R on n=1.

    `n_effectif` and `n_date` are DISCLOSURE, never a gate — see
    `effective_n`. `n_date` is how many of the `n` rows carried both
    timestamps `effective_n` needs; when it is under `n`, some cards are
    excluded from `n_effectif` for missing data, not for overlapping —
    printing only `n_effectif` without `n_date` would make that
    invisible.
    """
    out: dict = {}
    for arm in ("null", "raw", "selected"):
        arm_rows = [r for r in rows if r["arm"] == arm]
        values = [r["r"] for r in arm_rows]
        eff = effective_n(arm_rows)
        out[arm] = {"n": len(values),
                    "mean": (sum(values) / len(values)) if values else None,
                    "n_effectif": sum(n_eff for _n_nom, n_eff in eff.values()),
                    "n_date": sum(n_nom for n_nom, _n_eff in eff.values())}
    return out


def funnel(rows: list) -> dict:
    """Throughput per day, per arm — the gate of §6, and the scale lever.

    Counted over the days the journal actually covers, not over the
    calendar: a period containing weekends (the scan is weekday-only)
    would understate a rate that is fine. Read over a ROLLING WINDOW
    (Gemini, round 2) so one volatile week cannot flip a build-order
    decision that costs weeks of work.

    `stamped` is the guard the first real run made necessary: on
    `data/cards.jsonl` every arm counted zero — not because nothing was
    selected but because nothing carries an arm stamp — and the gate
    printed a verdict anyway. A verdict computed from missing metadata is
    indistinguishable from a verdict computed from a measurement, which
    is precisely the failure this project keeps paying for.
    """
    days = sorted({r["day"] for r in rows if r["day"]})[-GATE_WINDOW_DAYS:]
    window = [r for r in rows if r["day"] in days] if days else []
    n_days = len(days) or 1
    out = {"days": n_days, "window_days": GATE_WINDOW_DAYS,
           "stamped": any(r.get("arm") in ("null", "raw", "selected")
                          for r in window)}
    for arm in ("null", "raw", "selected"):
        n = sum(1 for r in window if r["arm"] == arm)
        out[arm] = {"n": n, "per_day": n / n_days}
    return out


def cumulative(rows: list, arm: str) -> float:
    """Cumulative R of one arm — the north star, and NOT a link.

    Deliberately not folded into `chain`: cumulative R is
    `n * mean`, so pooling it with the per-trade chain would let a change
    in HOW MANY trades were taken read as a change in edge.
    """
    return sum(r["r"] for r in rows if r["arm"] == arm)


def scoreboard(rows: list) -> dict:
    """{bras: {n, sum, mean}} — poolé sur toutes les cohortes.

    La grandeur que `cohorts()` avait le droit de refuser est la
    DIFFÉRENCE DE MOYENNES entre deux bras : elle prétend mesurer un
    mécanisme, et la pooler pondère deux détecteurs par un accident de
    calendrier. La SOMME de R réalisés n'a pas ce problème — 1R est 1R
    dans tout ruleset, par construction du stop — et c'est elle la north
    star (clause du 2026-08-12).

    Les bras sont séparés et jamais additionnés entre eux : `null` est
    un contrôle, il est là pour perdre. `mean` est reporté parce qu'un
    cumul sans son n se lit comme une performance alors qu'il mesure
    aussi le volume ; il décrit la population affichée et ne mesure
    aucun maillon.
    """
    out: dict = {}
    for arm in sorted({r.get("arm") for r in rows}, key=str):
        rs = [r["r"] for r in rows if r.get("arm") == arm]
        if rs:
            out[arm if arm is not None else strata.UNKNOWN] = {
                "n": len(rs), "sum": sum(rs), "mean": sum(rs) / len(rs)}
    return out


def cohorts(rows: list) -> dict:
    """{ruleset: rows} — the populations the chain may be computed on.

    The first real run pooled `intraday-2.2`, `intraday-2.4` AND
    `swing-2.1` into single link means: two products and three grid
    versions averaged into one number. That is R-01 one level up, and
    `strata.assert_stratified` did not catch it because the invariant
    checks that an aggregate REPORTS its axes, not that the computation
    RESPECTS them — the populations block printed all three rulesets
    faithfully, underneath a chain that had already mixed them.

    So the split happens before the arithmetic, not after it. There is no
    pooled chain: a number that averages two products is not a weaker
    measurement, it is a different quantity with no meaning.
    """
    out: dict = {}
    for row in rows:
        out.setdefault(row.get("ruleset") or strata.UNKNOWN, []).append(row)
    return out


def analyse(rows: list, candles: "dict | None" = None) -> dict:
    """The chain, funnel, book and fill census for ONE cohort."""
    result = chain(rows)
    result["funnel"] = funnel(rows)
    result["rows"] = rows
    result["cumulative"] = {arm: cumulative(rows, arm)
                            for arm in ("null", "raw", "selected")}
    # STAGE 5. The book replays the deepest arm that RESOLVED anything —
    # the flow that would actually have been offered to a portfolio — and
    # it replays every policy in parallel, because the live one is not the
    # agent's to pick.
    #
    # Deliberately NOT `terminal_arm`: that one is None as soon as the
    # chain fails to telescope, and a cohort whose null arm is empty but
    # whose selected arm resolved would then print "nothing to replay"
    # while holding trades. Which arm the chain can DECOMPOSE and which
    # arm the book can REPLAY are two different questions.
    result["book_arm"] = next(
        (a for a in ("selected", "raw", "null")
         if result["levels"][a]["n"]), None)
    # Stage 5's second half. The candles are injected rather than read
    # here so this stays a pure function of its inputs — the whole reason
    # the resolver can be trusted.
    result["execution"] = (
        execution.census(
            [{"asset": r.get("asset"), "direction": r.get("direction"),
              "entry": r.get("entry"), "invalidation": r.get("invalidation"),
              "signal_ts": book._epoch(r.get("created_at"))}
             for r in rows if r.get("arm") == result["book_arm"]],
            candles or {})
        if result["book_arm"] else None)
    result["book"] = (book.replay(*book.flow(rows, result["book_arm"]))
                      if result["book_arm"] else None)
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


def read(path: Path, days: "int | None" = None,
         candles_dir: "Path | None" = None) -> dict:
    # LE SCORE EST CHARGÉ, ET LES BRAS SONT DÉRIVÉS DE LUI (phase 1.3).
    # Sans `extra`, `sel_score` n'atteint jamais la ligne et la
    # dérivation retomberait silencieusement sur « sans score » pour
    # TOUT le journal — un correctif qui se désarme lui-même.
    # LES AXES AUSSI, pas seulement le score : la règle de production
    # les lit (veto de structure, minimum d'axes évaluables). Sans eux
    # la dérivation retomberait sur « sans score » pour tout le journal
    # — un correctif qui se désarme lui-même.
    rows = derive_arms(load_rows(path, days,
                                 extra={"sel_score": "sel_score",
                                        "sel_axes": "sel_axes",
                                        "sel_judged": "sel_judged"}))
    candles = (load_candles(candles_dir, {r.get("asset") for r in rows})
               if candles_dir else {})
    return {"rows": rows,
            "cohorts": {key: analyse(sub, candles)
                        for key, sub in sorted(cohorts(rows).items())}}


def _fmt(value: "float | None", unit: str = "R") -> str:
    return "—" if value is None else f"{value:+.3f}{unit}"


def _render_cohort(key: str, result: dict) -> list:
    rows = result["rows"]
    f = result["funnel"]
    lv = result["levels"]
    out = [f"## Cohorte `{key}` — {len(rows)} résolutions sur "
           f"{f['days']} jours", ""]

    out.append("| maillon | R/trade | n | statut |")
    out.append("|---|---|---|---|")
    for name, from_arm, to_arm in CHAIN:
        n = lv[to_arm]["n"]
        if result["links"][name] is None:
            status = "bras vide"
        elif n < LINK_MIN_N:
            status = f"**pas une lecture** (n < {LINK_MIN_N})"
        else:
            status = "réalisé"
        out.append(f"| {name} | {_fmt(result['links'][name])} | {n} | "
                   f"{status} |")
    for name, why in NOT_REALISED:
        out.append(f"| {name} | — | — | {why} |")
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

    # The levels, from which any ordering is recomputable. Gemini asked
    # for a periodic permutation audit; publishing the levels answers the
    # same worry continuously and for free — order-dependence becomes
    # visible instead of argued.
    out.append("Niveaux par bras (le maillon est une différence de deux "
               "niveaux — publiés pour que toute autre chaîne soit "
               "recalculable) : "
               + " · ".join(f"`{a}` {_fmt(lv[a]['mean'])} (n={lv[a]['n']})"
                            for a in ("null", "raw", "selected")))
    out.append("")
    out.append("n indépendant (disclosure, Risk 2026-08-16) — cartes du "
               "même actif dont les fenêtres émission→résolution se "
               "chevauchent comptées comme UNE observation : "
               + " · ".join(f"`{a}` {lv[a]['n_effectif']} contre "
                            f"{lv[a]['n']} nominal"
                            for a in ("null", "raw", "selected"))
               + ". LINK_MIN_N ci-dessus compte en nominal — passer au "
                 "n indépendant est un arbitrage, pas fait ici (clause "
                 "du 2026-08-12).")
    out.append("")

    out.append(f"Débit sur les {f['window_days']} derniers jours de "
               "journal :")
    out.append("")
    out.append("| bras | n | par jour |")
    out.append("|---|---|---|")
    for arm in ("null", "raw", "selected"):
        out.append(f"| {arm} | {f[arm]['n']} | {f[arm]['per_day']:.2f} |")
    out.append("")
    if not f["stamped"]:
        # The defect the first real run exposed: on `data/cards.jsonl`
        # every arm counted zero because nothing carries an arm stamp,
        # and the gate printed a verdict anyway. Zero-because-unstamped
        # and zero-because-nothing-selected are different facts.
        other = sorted({r["arm"] for r in rows if r.get("arm")})
        if other:
            # Stamped, but not with the chain's vocabulary. The swing
            # product emits ONE card down one path, so its filtered arm
            # holds only refusals — there is no RAW twin, and therefore no
            # nested contrast to decompose. Saying "no stamp" here would
            # be false, and calling those arms raw/selected would be
            # worse: a disjoint contrast wearing a nested one's name.
            out.append("**La chaîne ne s'applique pas à cette cohorte** : "
                       "ses résolutions portent les bras `"
                       + "`, `".join(other)
                       + "`, pas ceux de la chaîne. Le produit swing émet "
                         "UNE carte sur UN chemin — son bras filtré ne "
                         "contient que des refus, il n'existe pas de "
                         "jumeau RAW, donc aucun maillon n'est calculable "
                         "sans en fabriquer un.")
        else:
            out.append("**La porte ne tranche pas** : aucune résolution de "
                       "cette cohorte ne porte d'estampille de bras. Un "
                       "débit nul faute de métadonnée n'est pas un débit "
                       "nul — c'est une absence de mesure.")
    else:
        out.append(f"Débit sélectionné : **{f['selected']['per_day']:.2f} "
                   "setup/jour**. Aucun seuil n'en tire de verdict — c'est "
                   "la contrainte qui domine tout le reste, pas une porte.")
    out.append("")

    out.append("R cumulé : "
               + " · ".join(f"`{a}` {_fmt(v)}"
                            for a, v in result["cumulative"].items())
               + " — le cumulé ne se décompose PAS comme la chaîne (les "
                 "bras ne portent pas le même nombre de trades), le "
                 "nombre de trades est un levier distinct.")
    out.append("")
    out += _render_book(result)
    if result.get("execution"):
        out += execution.render(result["execution"]).splitlines()
    return out


def _render_book(result: dict) -> list:
    """Stage 5, per cohort: what each portfolio rule would have done.

    Printed even when it is empty. A stage that renders nothing when it
    has nothing to say is a stage nobody can tell apart from one that was
    never built — and this one was, for two days, exactly that.
    """
    arm = result.get("book_arm")
    res = result.get("book")
    if not arm or not res:
        return ["### Étape 5 — le livre", "",
                "Aucun bras résolu à rejouer : le livre n'a rien à "
                "chiffrer. Ce n'est pas un plafond gratuit, c'est un "
                "plafond non mesuré.", ""]
    out = ["### Étape 5 — le livre "
           f"(bras `{arm}`, le plus profond que la chaîne atteigne)", "",
           "| politique | pris | refusés | R cumulé | R refusé |",
           "|---|---|---|---|---|"]
    for name in book.POLICIES:
        r = res.get(name)
        if not r:
            continue
        out.append(f"| `{name}` | {r['taken']} | {r['refused']} | "
                   f"{r['cumulative_r']:+.2f}R | {r['refused_r']:+.2f}R |")
    out.append("")
    refused = sum(r["refused"] for r in res.values())
    if not refused:
        # The honest reading of a lab at 0.5 setups a day: no cap can
        # bite a flow this thin, so a zero here says nothing about the
        # caps and everything about stage 1.
        out.append("Aucune politique n'a refusé quoi que ce soit : à ce "
                   "débit, le livre n'est jamais plein. Un plafond ne peut "
                   "pas être évalué tant que le flux ne le touche pas — "
                   "la contrainte est en amont, à l'étape 1.")
    else:
        out.append("**`R refusé` positif = la règle a coûté de l'argent.** "
                   "Le niveau auquel une règle mord se tranche par Vincent "
                   "(CLAUDE.md, 2026-08-12) ; l'agent le chiffre, il ne le "
                   "choisit pas.")
    out.append("")
    return out


def render(result: dict) -> str:
    rows = result["rows"]
    out = ["# Où le R se gagne et se perd", ""]
    if not rows:
        out.append("Aucune carte résolue sur la période : rien à "
                   "décomposer. Ce n'est pas un résultat nul, c'est une "
                   "absence de données.")
        return "\n".join(out) + "\n"

    # LE TABLEAU D'AFFICHAGE, AVANT LA DÉCOMPOSITION.
    #
    # Vincent, 2026-08-15 : « pour le blocage du R, je n'ai pas
    # l'impression que ce soit essentiel ». Il a raison sur la moitié qui
    # compte, et voici la ligne de partage.
    #
    # `cohorts()` refuse de pooler, et ce refus est juste — pour les
    # MOYENNES. Une moyenne de maillon qui mélange deux détecteurs est
    # pondérée par le nombre de jours que chaque version a tourné : un
    # accident de calendrier déguisé en mesure.
    #
    # Mais ce refus avait été appliqué à une grandeur qui n'en relève
    # pas. Une SOMME de R réalisés est invariante à la version : une
    # carte vaut 1R de risque par définition, fixée par son stop, dans
    # tout ruleset. L'additionner est de l'arithmétique. Résultat du
    # refus mal placé : le readout imprimait le cumul d'UNE cohorte, la
    # north star du projet n'était calculée nulle part, et le premier
    # calcul l'a trouvée très loin de zéro.
    #
    # Un tableau d'affichage ne prétend rien : il ne compare pas deux
    # populations, il dit où on en est. C'est la décomposition qui
    # infère, et elle reste stratifiée, entière, en dessous.
    board = scoreboard(rows)
    out.append("## Tableau d'affichage — la somme, toutes cohortes")
    out.append("")
    out.append("| bras | n | R cumulé | R/trade |")
    out.append("|---|---|---|---|")
    for arm, s in board.items():
        out.append(f"| `{arm}` | {s['n']} | {s['sum']:+.2f}R | "
                   f"{s['mean']:+.3f}R |")
    out.append("")
    out.append("Une SOMME poole (l'unité est la même dans toute "
               "version) ; les MOYENNES par maillon, non — c'est "
               "pourquoi la colonne R/trade est ici une description de "
               "la population affichée, et jamais la mesure d'un "
               "maillon. Les bras ne s'additionnent pas entre eux : le "
               "bras `null` existe pour perdre, sa perte est une "
               "mesure et non un coût.")
    out.append("")

    cohort_results = result["cohorts"]
    if len(cohort_results) > 1:
        out.append(f"**{len(cohort_results)} cohortes**, décomposées "
                   "séparément et jamais poolées : une moyenne qui "
                   "mélange deux versions de grille — ou deux produits — "
                   "n'est pas une mesure plus faible, c'est une autre "
                   "quantité, sans signification.")
        out.append("")

    for key, sub in cohort_results.items():
        out.extend(_render_cohort(key, sub))

    # The invariant that found R-01 still live in `replay22`. It runs on
    # the WHOLE population, after the per-cohort arithmetic, so it guards
    # the reporting while `cohorts()` guards the computation — the two
    # failures are different and neither covers the other.
    # Axis discovery runs on the rows MINUS the identity and the two
    # instants. Discovery is the point — an axis nobody remembered is
    # exactly what strata exists to catch — but a card_id is not a
    # stratum and an instant is continuous until someone buckets it, and
    # bucketing is a decision. Left in, they read as axes for as long as
    # the journal holds fewer than MAX_AXIS_CARDINALITY rows and then
    # silently stop, which is the worst of both.
    axis_rows = [{k: v for k, v in row.items() if k not in NON_AXES}
                 for row in rows]
    aggregate = {axis: strata.breakdown(axis_rows, axis)
                 for axis in strata.categorical_axes(axis_rows)}
    strata.assert_stratified(axis_rows, aggregate,
                             what="la décomposition du R")
    out.append("## Populations (toutes cohortes)")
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
    ap.add_argument("--candles", default="data",
                    help="directory holding scan_5m_{asset}.jsonl, for "
                         "stage 5's fill census")
    args = ap.parse_args()
    path = Path(args.journal)
    if not path.is_absolute():
        path = REPO / path
    cdir = Path(args.candles)
    if not cdir.is_absolute():
        cdir = REPO / cdir
    print(render(read(path, args.days, cdir)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
