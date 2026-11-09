"""THE S2 STRESS BATTERY — it can KILL, it can never CONFIRM.

Spec: `docs/history/MACHINE-V2.md` §S2 (FROZEN at R3, sha256 803924b7…; §S2 is
verbatim what R2 sha256 49e884e2… held, against which this was built —
R3 changed no stage, gate, kill or threshold). Stage S2 runs on
BURNT windows, on a candidate that was built by looking at those very
windows. Surviving is therefore worth nothing; dying is information. That
asymmetry is not a comment here, it is the shape of the module: there is no
code path that produces evidence FOR a candidate. `run_battery` returns
KILL or "no objection", and the word PASS is only ever an absence of kills
(§S2.6 and §6.4).

WHAT THIS MODULE DOES NOT DO
----------------------------
It does not fetch data, it does not know what a candle is, and it never
imports the exp1 engine. It receives a frozen candidate and a `measure`
callable already bound to the data, and asks that callable for perturbed
measurements. The injection is the same discipline `prereg.evaluate` uses
for its `split`: the registry does not know the semantics of the hypotheses
it guards, and pretending otherwise makes it wrong at the second one. Here
it buys two more things:

  1. the battery is testable on synthetic fixtures — the mandate that built
     it forbade running it on any real data, and a design that could only
     be exercised against `data/hl/` would have been untestable under that
     constraint, which is the same as untested;
  2. the battery is versioned harness (§S2.4): its evolution applies to
     FUTURE candidates only. A battery welded to one engine's call
     signature cannot be versioned independently of that engine.

THE FIVE KILLS (§S2.6), VERBATIM IN INTENT
------------------------------------------
  K-S2a friction       pessimistic costs x2 -> `R_an <= 0` = KILL
  K-S2b execution      entry delayed one bar + worst fill -> the 0.05
                       margin over BOTH witnesses disappears = KILL
  K-S2c placebo        mechanism features permuted/shifted (placebo
                       declared AT FREEZE) within 0.05 Calmar_robuste of
                       the candidate = KILL
  K-S2d concentration  dropping the best coin flips the sign of `R_an`
                       = KILL
  K-S2e fragility      > 50% of the +/-20% neighbourhood of a frozen
                       threshold gives `R_an <= 0` = KILL (a peak, not a
                       plateau)

Everything else in the battery — sub-periods/regimes (declared low power),
top-N sensitivity, cross-venue transfer, funding shock — REPORTS WITHOUT
KILLING. `verdict` is computed from `kills` alone, and a test pins that a
catastrophic diagnostic cannot flip it.

WHAT "BEATS" MEANS HERE
-----------------------
One definition for the whole project, taken unchanged from
`EXPERIMENT-3-M1-PROTOCOL.md` §4.3 (and reused by MACHINE-V2 §S1.6):
`Calmar_robuste = R_an / max(Q95 bootstrap-365d of maxDD, observed maxDD)`,
arm beats witness iff its Calmar_robuste exceeds the witness's by MORE than
the margin — **equality is not beating**. K-S2b and K-S2c both use that
convention rather than inventing a second comparison semantics, because two
notions of "beats" in one protocol is how a gate gets argued past.

THE COMPARISON IS EXACT DECIMAL, NOT FLOAT, AND NOT AN EPSILON. In binary
floating point 0.90 - 0.85 is 0.05000000000000004, which is > 0.05: the
frozen rule "equality is not beating" would silently fail at exactly the
boundary it exists to define. The fix is NOT a tolerance — a tolerance
would be a threshold the frozen spec does not contain, and inventing one to
tidy an edge case is how a gate quietly moves (invariant 10/19). Instead
`_beats` converts each operand with `Decimal(str(x))` and subtracts in
Decimal, so `Decimal('0.90') - Decimal('0.85') == Decimal('0.05')` and the
boundary falls exactly where the spec puts it. No margin is widened, none
is narrowed; only the arithmetic is made exact.
"""
from __future__ import annotations

import dataclasses
import decimal
import hashlib
import json

#: The five killing checks, in spec order. A verdict is PASS iff this
#: tuple's intersection with the triggered set is empty.
KILLS = ("K-S2a", "K-S2b", "K-S2c", "K-S2d", "K-S2e")

#: Arm names the `measure` callable is asked for. Fixed strings rather than
#: caller-chosen keys: a typo in an arm name must be a hard error, never a
#: silently absent witness that lets K-S2b pass by default.
CANDIDATE = "candidate"
TWIN = "twin_price_only"
T_BH = "t_bh"
PLACEBO = "placebo"

#: Default gate TEMPLATES (§3, last paragraph): every candidate instantiates
#: them at T0 and may HARDEN them freely; any loosening needs a written
#: justification in the prereg. They are defaults here and frozen values
#: there — `run_battery` hashes whatever it was actually given, so the
#: report can never claim thresholds it did not run with.
DEFAULT_THRESHOLDS = {
    "cost_mult": 2.0,                  # K-S2a: x2 on top of pessimistic
    "entry_delay_bars": 1,             # K-S2b
    "witness_margin_calmar": 0.05,     # K-S2b (S1 margin, must SURVIVE)
    "placebo_margin_calmar": 0.05,     # K-S2c
    "neighborhood_rel": 0.20,          # K-S2e: +/-20%
    "neighborhood_points": 4,          # K-S2e: grid size per threshold
    "neighborhood_dead_fraction": 0.50,  # K-S2e: "> 50%"
}


class StressRefusal(Exception):
    """The battery refuses to run rather than produce a report that would
    read as evidence. Every raise site is a way the S2 stage could be
    silently defanged (an undeclared placebo, no frozen thresholds to
    perturb, a missing witness) — failing loudly is the only behaviour that
    keeps "PASS" meaning "the battery ran and found no objection"."""


@dataclasses.dataclass(frozen=True)
class Arm:
    """One measured arm of one variant.

    `per_coin_r_an` is only needed by K-S2d (it names the coin to drop);
    `calmar_robuste` only by K-S2b/K-S2c. Absent-and-needed raises rather
    than defaulting: a missing number and a bad number are different facts
    (R-05), and defaulting either way would decide a kill by accident.
    """
    r_an: float
    calmar_robuste: "float | None" = None
    per_coin_r_an: "dict | None" = None
    n_trades: "int | None" = None


@dataclasses.dataclass(frozen=True)
class Variant:
    """A perturbation REQUEST handed to `measure`.

    Frozen and hashable-by-value so a report can quote exactly what was
    asked for. The engine adapter decides how to honour each field; the
    battery only decides which fields to set, and that decision is the
    spec.
    """
    name: str
    check: str = ""
    venue: "str | None" = None
    cost_mult: float = 1.0
    entry_delay_bars: int = 0
    worst_fill: bool = False
    placebo: bool = False
    drop_coins: tuple = ()
    #: ((param_name, value), ...) — a tuple of pairs, not a dict, so the
    #: variant stays hashable and quotable in the report.
    param_overrides: tuple = ()
    top_n: "int | None" = None
    funding_shock: float = 0.0
    window: "tuple | None" = None
    arms: tuple = (CANDIDATE,)

    def as_dict(self) -> dict:
        d = dataclasses.asdict(self)
        d["drop_coins"] = list(self.drop_coins)
        d["param_overrides"] = [list(p) for p in self.param_overrides]
        d["arms"] = list(self.arms)
        d["window"] = list(self.window) if self.window else None
        return d


@dataclasses.dataclass(frozen=True)
class Candidate:
    """The FROZEN bundle, as far as the battery needs to know it.

    `frozen_params` are the numeric thresholds K-S2e perturbs. Empty is a
    refusal, not a pass: a candidate that declares no thresholds would sail
    through the fragility kill by having nothing to test, and "the check
    could not fail" must never be recorded as "the check did not fail".

    `placebo_spec` is the placebo DEFINED AT FREEZE (§S2.6, K-S2c). It is
    required and only ever stored/hashed here — choosing a placebo after
    seeing the candidate's numbers is the exact overfit route S2 exists to
    close, so the battery cannot be the thing that picks it.
    """
    name: str
    sha_bundle: str
    frozen_params: dict
    placebo_spec: str
    witnesses: tuple = (TWIN, T_BH)
    #: Non-killing diagnostics the candidate declares (§S2.6, last bullet).
    subperiods: tuple = ()          # ((label, start, end), ...)
    top_n_grid: tuple = ()          # (15, 25, 40)
    funding_shocks: tuple = ()      # (0.5, 2.0) multipliers on funding
    #: Venues the mechanism claims to transfer to, e.g. ("binance",). Named
    #: rather than a boolean: a `cross_venue=True` flag promises a transfer
    #: test without saying to WHERE, so nothing can honour it and the
    #: option silently does nothing. Empty = not applicable, and the report
    #: says so instead of staying quiet.
    cross_venues: tuple = ()


def _sha(obj) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, ensure_ascii=False,
                   separators=(",", ":")).encode("utf-8")).hexdigest()


def thresholds_sha(thresholds: dict) -> str:
    """The hash the spec requires BEFORE execution (§S2.6: "seuils
    instanciés et hashés à T0, AVANT exécution"). Exposed on its own so a
    candidate's prereg line can carry the value, and `run_battery` can be
    told to refuse if what it was handed no longer hashes to it."""
    return _sha(thresholds)


def _sign(x: float) -> int:
    return 1 if x > 0 else (-1 if x < 0 else 0)


def _beats(value: float, other: float, margin: float) -> bool:
    """`value` beats `other` by MORE than `margin` — exactly, in Decimal.

    The frozen definition (M1 §4.3, reused by §S1.6) says equality is not
    beating. In binary float it silently is: 0.90 - 0.85 evaluates to
    0.05000000000000004 > 0.05. Converting each operand through
    `Decimal(str(x))` — the shortest round-tripping decimal form — and
    subtracting in Decimal puts the boundary back exactly where the spec
    put it, WITHOUT introducing a tolerance the spec does not contain.
    """
    d = decimal.Decimal(str(value)) - decimal.Decimal(str(other))
    return d > decimal.Decimal(str(margin))


def _need(arms: dict, name: str, variant: Variant) -> Arm:
    a = arms.get(name)
    if a is None:
        raise StressRefusal(
            f"variant {variant.name!r}: arm {name!r} absent from the "
            "measurement — a missing witness must never let a kill pass "
            "by default")
    return a


def _need_calmar(arm: Arm, who: str, variant: Variant) -> float:
    if arm.calmar_robuste is None:
        raise StressRefusal(
            f"variant {variant.name!r}: {who} carries no Calmar_robuste, "
            "and this check is defined on it (M1 §4.3) — an absent number "
            "is not a low number")
    return float(arm.calmar_robuste)


def neighborhood(value, rel: float, points: int) -> list:
    """The +/-`rel` grid around a frozen threshold, `points` values, zero
    excluded, endpoints included.

    points=4, rel=0.20 -> -20%, -10%, +10%, +20%. An integer threshold
    (a lookback in bars) stays an integer: handing an engine 13.6 bars
    would measure the adapter's rounding, not the candidate's plateau.
    Duplicates after rounding are collapsed — counting the same measured
    point twice would move the ">50% dead" fraction for free.
    """
    if points < 2 or points % 2:
        raise StressRefusal(
            "neighborhood_points must be an even number >= 2 so the grid "
            "is symmetric around the frozen value")
    half = points // 2
    out = []
    for k in range(half, 0, -1):
        out.append(-rel * k / half)
    for k in range(1, half + 1):
        out.append(rel * k / half)
    vals = []
    is_int = isinstance(value, int) and not isinstance(value, bool)
    for f in out:
        v = value * (1.0 + f)
        v = int(round(v)) if is_int else v
        if v != value and v not in vals:
            vals.append(v)
    return vals


def _check_friction(cand: Candidate, measure, th: dict) -> dict:
    """K-S2a — pessimistic costs x2, `R_an <= 0` on the exploration window."""
    v = Variant("costs_x2", check="K-S2a", cost_mult=float(th["cost_mult"]),
                arms=(CANDIDATE,))
    arm = _need(measure(v), CANDIDATE, v)
    return {"triggered": arm.r_an <= 0.0,
            "measured": {"R_an": arm.r_an},
            "variant": v.as_dict(),
            "rule": f"R_an <= 0 with costs x{th['cost_mult']} = KILL"}


def _check_execution(cand: Candidate, measure, th: dict) -> dict:
    """K-S2b — one bar late, worst fill: the S1 margin must SURVIVE.

    The kill fires if the margin over EITHER witness is gone, not both:
    §S1.6 requires beating BOTH witnesses to exist at all, so a candidate
    that keeps only one margin no longer satisfies the condition it was
    frozen under.
    """
    v = Variant("delayed_entry_worst_fill", check="K-S2b",
                entry_delay_bars=int(th["entry_delay_bars"]),
                worst_fill=True, arms=(CANDIDATE,) + tuple(cand.witnesses))
    arms = measure(v)
    c = _need_calmar(_need(arms, CANDIDATE, v), "the candidate", v)
    margin = float(th["witness_margin_calmar"])
    per_w, lost = {}, []
    for w in cand.witnesses:
        wc = _need_calmar(_need(arms, w, v), f"witness {w!r}", v)
        delta = float(decimal.Decimal(str(c)) - decimal.Decimal(str(wc)))
        beaten = _beats(c, wc, margin)   # equality is NOT beating
        per_w[w] = {"calmar_robuste": wc, "delta": delta,
                    "still_beaten": beaten}
        if not beaten:
            lost.append(w)
    return {"triggered": bool(lost),
            "measured": {"candidate_calmar_robuste": c, "witnesses": per_w,
                         "margin_lost_over": lost},
            "variant": v.as_dict(),
            "rule": (f"margin > {margin} over BOTH witnesses must survive "
                     "the delayed entry; equality is not beating")}


def _check_placebo(cand: Candidate, measure, th: dict) -> dict:
    """K-S2c — the placebo declared at freeze must stay clearly behind.

    Kill iff the candidate does NOT beat its placebo by more than the
    margin, which also kills when the placebo is BETTER: in both cases the
    mechanism adds nothing beyond the shape of the trigger.
    """
    v = Variant("placebo_features", check="K-S2c", placebo=True,
                arms=(CANDIDATE, PLACEBO))
    arms = measure(v)
    c = _need_calmar(_need(arms, CANDIDATE, v), "the candidate", v)
    p = _need_calmar(_need(arms, PLACEBO, v), "the placebo", v)
    margin = float(th["placebo_margin_calmar"])
    delta = float(decimal.Decimal(str(c)) - decimal.Decimal(str(p)))
    return {"triggered": not _beats(c, p, margin),
            "measured": {"candidate_calmar_robuste": c,
                         "placebo_calmar_robuste": p, "delta": delta},
            "variant": v.as_dict(),
            "placebo_spec": cand.placebo_spec,
            "rule": (f"placebo within {margin} Calmar_robuste of the "
                     "candidate = KILL (equality included)")}


def _check_concentration(cand: Candidate, measure, th: dict) -> dict:
    """K-S2d — drop the best coin (jackknife); a sign flip on `R_an` kills.

    "Best" is read from the baseline per-coin `R_an` the adapter reports.
    The battery picks the coin rather than letting the caller name one:
    choosing which coin to jackknife after seeing the result is how this
    check gets talked past.
    """
    base_v = Variant("baseline", check="K-S2d", arms=(CANDIDATE,))
    base = _need(measure(base_v), CANDIDATE, base_v)
    if not base.per_coin_r_an:
        raise StressRefusal(
            "K-S2d needs the baseline per-coin R_an to identify the best "
            "coin — the battery must not be told which coin to drop")
    best = max(sorted(base.per_coin_r_an), key=lambda c: base.per_coin_r_an[c])
    v = Variant("jackknife_best_coin", check="K-S2d", drop_coins=(best,),
                arms=(CANDIDATE,))
    jack = _need(measure(v), CANDIDATE, v)
    flipped = _sign(base.r_an) != _sign(jack.r_an)
    return {"triggered": flipped,
            "measured": {"best_coin": best, "R_an_baseline": base.r_an,
                         "R_an_without_best": jack.r_an,
                         "per_coin_r_an": dict(base.per_coin_r_an)},
            "variant": v.as_dict(),
            "rule": "sign(R_an) changes when the best coin is removed = KILL"}


def _check_fragility(cand: Candidate, measure, th: dict) -> dict:
    """K-S2e — is the candidate a plateau or a peak?

    READ OF AN AMBIGUITY, DECLARED. The spec says "> 50 % du voisinage
    +/-20 % de CHAQUE seuil gelé donne R_an <= 0 = KILL". "chaque" is read
    per-threshold: each frozen threshold gets its own neighbourhood, and
    the kill fires if ANY single threshold's neighbourhood is more than
    half dead. The pooled fraction across all thresholds is reported too,
    but does not decide — pooling would let a wide, robust parameter
    dilute a knife-edge one, which is the failure mode the check names.
    The grid SIZE is not specified by the spec; it is a threshold like the
    others, instantiated and hashed at T0 (`neighborhood_points`).
    """
    rel = float(th["neighborhood_rel"])
    pts = int(th["neighborhood_points"])
    frac = float(th["neighborhood_dead_fraction"])
    if not cand.frozen_params:
        raise StressRefusal(
            "K-S2e has nothing to perturb: the candidate declares no frozen "
            "numeric threshold. A check that cannot fail must never be "
            "recorded as a check that did not fail")
    per_param, pooled_dead, pooled_n, fragile = {}, 0, 0, []
    for key in sorted(cand.frozen_params):
        value = cand.frozen_params[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            per_param[key] = {"skipped": "not a numeric threshold"}
            continue
        grid = neighborhood(value, rel, pts)
        if not grid:
            # A SMALL INTEGER THRESHOLD IS A TRAP: +/-20% around 1 rounds
            # back to 1 at every grid point, the neighbourhood is empty,
            # and K-S2e would report "not fragile" having measured
            # nothing. Same rule as an empty `frozen_params`: a check that
            # CANNOT fail is never recorded as a check that did not fail.
            raise StressRefusal(
                f"K-S2e: the +/-{rel:.0%} neighbourhood of {key!r} "
                f"(= {value!r}) collapses onto the frozen value itself — "
                "nothing would be measured. Widen the grid at T0, or "
                "declare why this threshold is not perturbable")
        pts_out, dead = [], 0
        for v_ in grid:
            var = Variant(f"neighborhood:{key}={v_}", check="K-S2e",
                          param_overrides=((key, v_),), arms=(CANDIDATE,))
            arm = _need(measure(var), CANDIDATE, var)
            is_dead = arm.r_an <= 0.0
            dead += 1 if is_dead else 0
            pts_out.append({"value": v_, "R_an": arm.r_an, "dead": is_dead})
        n = len(pts_out)
        share = (dead / n) if n else 0.0
        over = n > 0 and share > frac
        per_param[key] = {"frozen_value": value, "points": pts_out,
                          "dead": dead, "n": n, "dead_share": share,
                          "over_threshold": over}
        pooled_dead += dead
        pooled_n += n
        if over:
            fragile.append(key)
    if pooled_n == 0:
        raise StressRefusal(
            "K-S2e measured nothing: the candidate declares thresholds, but "
            "none of them is a perturbable number. A vacuous check must not "
            "be reported as a survived one")
    return {"triggered": bool(fragile),
            "measured": {"per_param": per_param, "fragile_params": fragile,
                         "pooled_dead_share": (pooled_dead / pooled_n)
                         if pooled_n else 0.0},
            "rule": (f"> {frac:.0%} of the +/-{rel:.0%} neighbourhood of ANY "
                     "single frozen threshold with R_an <= 0 = KILL")}


_CHECKS = (("K-S2a", _check_friction), ("K-S2b", _check_execution),
           ("K-S2c", _check_placebo), ("K-S2d", _check_concentration),
           ("K-S2e", _check_fragility))


def _diagnostics(cand: Candidate, measure) -> dict:
    """The non-killing half of the battery (§S2.6, last bullet).

    Published fragilities, never a verdict. Sub-period power is LOW and
    said so in the output itself, because a sub-period table with no such
    label is read as a robustness proof by the next reader — including the
    one who wrote it.
    """
    out = {"_note": ("REPORTS WITHOUT KILLING (§S2.6). None of this feeds "
                     "`verdict`. Sub-period splits have low power BY "
                     "CONSTRUCTION and prove nothing either way.")}
    if cand.subperiods:
        rows = {}
        for label, start, end in cand.subperiods:
            v = Variant(f"subperiod:{label}", check="diagnostic",
                        window=(start, end), arms=(CANDIDATE,))
            a = _need(measure(v), CANDIDATE, v)
            rows[label] = {"R_an": a.r_an, "n_trades": a.n_trades}
        out["subperiods"] = rows
    if cand.top_n_grid:
        rows = {}
        for n in cand.top_n_grid:
            v = Variant(f"top_n:{n}", check="diagnostic", top_n=int(n),
                        arms=(CANDIDATE,))
            a = _need(measure(v), CANDIDATE, v)
            rows[str(n)] = {"R_an": a.r_an, "n_trades": a.n_trades}
        out["top_n_sensitivity"] = rows
    if cand.funding_shocks:
        rows = {}
        for s in cand.funding_shocks:
            v = Variant(f"funding_shock:{s}", check="diagnostic",
                        funding_shock=float(s), arms=(CANDIDATE,))
            a = _need(measure(v), CANDIDATE, v)
            rows[str(s)] = {"R_an": a.r_an}
        out["funding_shock"] = rows
    if cand.cross_venues:
        rows = {}
        for venue in cand.cross_venues:
            v = Variant(f"cross_venue:{venue}", check="diagnostic",
                        venue=venue, arms=(CANDIDATE,))
            a = _need(measure(v), CANDIDATE, v)
            rows[venue] = {"R_an": a.r_an, "n_trades": a.n_trades}
        out["cross_venue_transfer"] = rows
    else:
        out["cross_venue_transfer"] = ("not applicable — no transfer venue "
                                       "declared at freeze")
    return out


def run_battery(candidate: Candidate, measure, *, expect_thresholds_sha: str,
                thresholds=None, diagnostics: bool = True) -> dict:
    """Run S2 on a FROZEN candidate and return a structured verdict.

    `measure(variant) -> {arm_name: Arm}` is the only door to data. It is
    supplied by the caller, already bound to the burnt windows the
    candidate declared — the battery never opens a file and therefore can
    never read Holdout-2 by accident.

    `expect_thresholds_sha` is the hash written into the candidate's prereg
    line at T0, and it is REQUIRED — keyword-only, no default. §S2.6 says
    the thresholds are "instanciés et hashés à T0, AVANT exécution"; an
    optional parameter makes that invariant optional, which is the same as
    not having it. There is deliberately no way to call this function
    without stating which frozen thresholds you believe you are running,
    and a mismatch refuses the run rather than producing a report whose
    thresholds nobody can tie back to the freeze.

    The returned dict is the `STRESS-REPORT.json` payload of §S2.9. Hash it
    with `report_sha256` and file it with the candidate: it is part of what
    the micro-live must not contradict (§S2.5).
    """
    if not candidate.placebo_spec:
        raise StressRefusal(
            "the placebo is DEFINED AT FREEZE (§S2.6, K-S2c). Choosing it "
            "now, with the candidate's numbers already known, is the exact "
            "overfit route S2 exists to close")
    if not candidate.sha_bundle:
        raise StressRefusal(
            "a candidate without its frozen bundle hash is not a candidate "
            "(§1.1: identity IS the sha256 of the bundle)")
    th = dict(DEFAULT_THRESHOLDS)
    th.update(thresholds or {})
    sha_th = thresholds_sha(th)
    if not expect_thresholds_sha:
        raise StressRefusal(
            "no T0 threshold hash was stated. §S2.6 requires the thresholds "
            "to be instantiated AND HASHED at T0, before execution — a run "
            "that cannot name the freeze it belongs to produces a report "
            "that proves nothing about which gate was applied")
    if expect_thresholds_sha != sha_th:
        raise StressRefusal(
            "the thresholds handed to the battery do not hash to the value "
            f"frozen at T0 ({expect_thresholds_sha} != {sha_th}) — a gate "
            "is never modified to be passed (invariant 10/19)")
    checks, kills = {}, []
    for name, fn in _CHECKS:
        res = fn(candidate, measure, th)
        res["kill_id"] = name
        checks[name] = res
        if res["triggered"]:
            kills.append(name)
    report = {
        "spec": "docs/history/MACHINE-V2.md S2",
        "candidate": candidate.name,
        "sha_bundle": candidate.sha_bundle,
        "thresholds": th,
        "thresholds_sha": sha_th,
        "checks": checks,
        # THE VERDICT READS `kills` AND NOTHING ELSE. Diagnostics are
        # assembled after it is decided, so no future edit can make one of
        # them decide by accident.
        "kills": kills,
        "verdict": "KILL" if kills else "PASS",
        "reading": ("PASS is the ABSENCE OF OBJECTION on burnt windows, "
                    "never evidence for the candidate: it was fitted on "
                    "these windows, so surviving proves nothing (§S2.1, "
                    "§6.4). Only post-T0 data promotes."),
    }
    if diagnostics:
        report["diagnostics"] = _diagnostics(candidate, measure)
    return report


def report_sha256(report: dict) -> str:
    """The hash of the stress report (§S2.5/§S2.9), computed on the report
    as it will be written — canonical JSON, sorted keys."""
    return _sha(report)
