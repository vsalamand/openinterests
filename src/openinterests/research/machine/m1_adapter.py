"""THE M1 DRIVER — feeds the S2 battery from the frozen M1 rules.

Track A of the 2026-09-02 execution mandate: re-instantiate the positioning
strategy under Machine V2 per the §5bis legacy-migration clause, which
requires a S2 crash-test on the windows the LEGACY exploration burnt, and
nothing else.

This module supplies the `measure(variant)` callable `stress.run_battery`
takes. It computes no verdict, applies no threshold, and knows nothing
about kills — same contract as `exp1_adapter`, same reasons.

WHAT IT REUSES, AND THE THREE THINGS IT RE-EXPRESSES
-----------------------------------------------------
Conservation rule (`BRIQUES.md`): consult before rebuilding. The candidate
signal (`m1candidate.signal` — the ONE implementation, invariant 2), the
resolution (`engine.resolve_hold`), the exploration dataset
(`m1data.load_exploration`), the point-in-time universe, the daily series
and the stationary bootstrap are all reused verbatim.

Three things did not exist in code and are re-expressed here:

  1. the **price-only twin** (`T01/T02/T03-jumeau-prix-seul` in
     `docs/history/v5/M1-TRIALS.jsonl`);
  2. **T-BH** (`W-TBH`, the long basket);
  3. the **entry loop**, because `m1run.Exploration.run` hardcodes the
     candidate signal and offers no hook for a twin, a placebo or a
     parameter override.

All three were run ONCE, during stage E, and only their RESULTS survive —
in the prereg line `experiment-3-candidate-M1C1`: Calmar_robuste 0.831 for
the candidate, −0.023 for the twin, −0.008 for T-BH. So the re-expression
is checked against those three numbers before anything else may run
(`verify_parity`, and `assert_parity` which the runner calls first). A
witness rebuilt from its prose description, unchecked, is a witness the
battery would compare the candidate against without anyone knowing what it
measures — and K-S2b is decided on exactly that comparison.

**If parity fails, the run STOPS.** It is never "close enough", and the
implementation is never adjusted until the number arrives: two candidate
implementations of a frozen witness, with the published value used to pick
between them, is fitting the witness to the answer. One reading is
attempted; if it misses, that is a finding to escalate, not a knob.

FAIL-CLOSED, AND WHAT §5bis ADDS TO IT
--------------------------------------
`exp1_adapter` refuses an unknown variant field, an unsupported arm, a
window outside the allowlist, Holdout-2, an unknown parameter, a
cross-venue request. All of that holds here. §5bis.7 adds one refusal that
matters more than the others:

    « la fenêtre [T0 legacy, T0 nouveau) est déclarée INTERDITE au
    candidat migré (c'est le forward scellé du legacy — y lire un outcome
    serait un regard volé) ; le crash-test S2 ne lit que les fenêtres
    brûlées par l'exploration legacy. »

Here that is structural rather than promised: the ONLY admissible window
is the legacy exploration window, and the series are TRUNCATED at its end
before any resolver sees them, so no index can reach past it whatever a
resolver does. The exploration archive (`data/binance/`) is itself
fetcher-bounded at 2026-05-31, which is a second, independent bound — but
two bounds that happen to agree are not a proof, so the truncation checks
its own postcondition and the measure records the timestamps actually
indexed.

Holdout-2 (2026-06-01 → 2026-08-31) starts exactly where the exploration
window ends. Nothing here can reach it; the explicit refusal stays anyway,
because a guard that is currently unreachable is the one that survives the
next change of bounds.
"""
from __future__ import annotations

import contextlib

from ..exp1 import data as D
from ..exp1 import m1candidate as M1C
from ..exp1 import m1data as M1D
from ..exp1 import m1run as M1R
from ..exp1 import stats as S
from ..exp1.engine import FEE_RT, resolve_hold, slip_for_rank
from ..exp1.universe import WEEK, membership_table
from . import stress

DAY = 86400
H4 = 4 * 3600

#: THE ONLY ADMISSIBLE WINDOW — the legacy M1 exploration window, copied
#: from the frozen module rather than retyped (`m1run.WINDOW`,
#: 2024-10-29 → 2026-06-01). §5bis.7: the crash-test reads the windows the
#: legacy exploration burnt, and nothing else.
WINDOW = M1R.WINDOW

#: Holdout-2, sealed (§1.2.3). It begins exactly where WINDOW ends, so the
#: allowlist alone already excludes it. The named refusal stays: a guard
#: that is unreachable today is the one that still holds after the next
#: change of bounds.
HOLDOUT2 = (1780272000, 1788469200)

#: T0 of the LEGACY candidate (`FREEZE.json` experiment3.candidate:
#: 2026-08-31T22:57+02:00). Everything at or after it belongs to the
#: legacy's sealed forward — §5bis.7 forbids the migrated candidate to
#: read it, and reading an outcome there would be a stolen look.
T0_LEGACY = 1788209820

#: Stationary-bootstrap block length used by the legacy exploration
#: (`m1run.Exploration.run`: `S.bootstrap(series, 14.0, ...)`). Reused, not
#: re-derived: re-deriving L would make the crash-test measure a different
#: quantity than the exploration whose numbers it must reproduce.
L_BLOCK = 14.0

#: The placebo, DECLARED AT FREEZE (§S2.6, K-S2c) and hashed with the
#: bundle. §S2.6 asks for "features du mécanisme permutées/décalées". The
#: mechanism of M1 is POSITIONING PRESSURE: its features are open interest
#: and funding. Price is the substrate the trigger is shaped on, and it is
#: left untouched — rotating it too would test a different candidate.
#:
#: Circular rotation by 180 4h bars (30 days), the same primitive and the
#: same 180 as the E2 placebo, so the two diagnostics stay comparable.
#: Circular, not lagged: a plain lag drops the head of the series and
#: shortens it, which changes the population as well as the alignment.
#: Declared limit, inherent to circularity: the first 180 bars of the
#: placebo carry information from the end of the window. The placebo is
#: never a promotion arm — it only has to be dominated.
PLACEBO_ROTATION_BARS = 180
PLACEBO_SPEC = (
    "séries `oi` et `fund` tournées CIRCULAIREMENT de 180 barres 4h "
    "(30 jours), horodatages conservés, prix INTACT — la forme du "
    "déclencheur est conservée, les features de pression de positionnement "
    "ne décrivent plus le marché qu'elles précèdent. Scellé au T0 du "
    "candidat migré, avant toute exécution de la batterie.")

#: THE FROZEN NUMERIC THRESHOLDS K-S2e PERTURBS, and the two that are
#: DECLARED NON-PERTURBABLE, with the reason. Both exclusions are
#: structural properties of the rule, checkable without seeing a single
#: result — which is what makes declaring them at T0 legitimate rather
#: than a knob:
#:
#:   - `A_FUND_MAX = 0.0` is a SIGN threshold ("funding ≤ 0"), not a scale.
#:     ±20 % of zero is zero: the grid collapses onto the frozen value and
#:     `stress.neighborhood` raises rather than measure nothing. Widening
#:     it would mean inventing an additive step the spec does not contain;
#:   - `B_FUND_PCTILE = 0.90` indexes a percentile of a finite sample
#:     (`funds[int(p·n)]`). At +20 % (1.08) the rule is UNDEFINED — there is
#:     no 108th percentile — so half the grid would measure the adapter's
#:     error handling, not the candidate's plateau.
#:
#: Everything else is perturbed on the standard ±20 % template, including
#: `B_OI_FRAC = 0.999`, whose +20 % point (1.1988) is unreachable BY
#: CONSTRUCTION — open interest cannot exceed 120 % of its own 180-bar
#: maximum. That point is a real measurement of a threshold with no upward
#: plateau, and it is left in: excluding it because it is expected to be
#: dead would be tuning the battery to survive it (§6.3).
FROZEN_PARAMS = {
    "A_OI_WIN": M1C.A_OI_WIN,
    "A_OI_DD": M1C.A_OI_DD,
    "A_PX_DD": M1C.A_PX_DD,
    "B_OI_WIN": M1C.B_OI_WIN,
    "B_OI_FRAC": M1C.B_OI_FRAC,
    "B_PX_UP": M1C.B_PX_UP,
    "B_PX_WIN": M1C.B_PX_WIN,
    "HOLD_BARS": M1C.HOLD_BARS,
    "ATR_MULT_SIZING": M1C.ATR_MULT_SIZING,
}
NON_PERTURBABLE = {
    "A_FUND_MAX": ("seuil de SIGNE (funding ≤ 0), pas d'échelle : ±20 % de "
                   "zéro est zéro, le voisinage s'effondre sur la valeur "
                   "gelée et ne mesurerait rien"),
    "B_FUND_PCTILE": ("indexe un percentile d'un échantillon fini ; à "
                      "+20 % (1,08) la règle est INDÉFINIE — il n'existe "
                      "pas de 108ᵉ percentile — et la moitié du voisinage "
                      "mesurerait la gestion d'erreur de l'adaptateur"),
}

#: The three Calmar_robuste values the legacy exploration published
#: (prereg `experiment-3-candidate-M1C1`, sha 339d2be04f28b98b). They are
#: the parity target, and they are the ONLY reason this module is allowed
#: to hand a witness to K-S2b.
PARITY_TARGET = {stress.CANDIDATE: 0.831, stress.TWIN: -0.023,
                 stress.T_BH: -0.008}
#: Published to three decimals, so parity is judged at that resolution and
#: not at float equality. Tighter would fail on rounding; looser would let
#: a different witness through.
PARITY_TOL = 0.0005

#: T-BH, from `M1-TRIALS.jsonl` line 0: "temoin panier long quasi-continu
#: (univers PIT), hold 60 bars roulant".
TBH_HOLD_BARS = 60


class AdapterRefusal(Exception):
    """The adapter refuses rather than measuring something other than what
    it was asked for. Every raise site below is a silent-permissive path
    that would otherwise publish a crash-test nobody could trust."""


_BARS_CACHE: dict = {}


def _bars() -> dict:
    """The exploration dataset, TRUNCATED at the window's end.

    The truncation is the structural half of §5bis.7. `data/binance/` is
    already fetcher-bounded at 2026-05-31, but a bound that happens to
    agree with the rule is not the rule being enforced — and the migrated
    candidate must be unable to read the legacy's sealed forward even if
    the archive grows tomorrow.

    Only the END is cut. Causal features look BACKWARD over their own
    history, which is what the frozen rules do and what the exploration
    did; cutting the head would measure a different candidate.
    """
    if "bars" not in _BARS_CACHE:
        raw = M1D.load_exploration()
        out = {c: [b for b in rows if b["t"] < WINDOW[1]]
               for c, rows in raw.items()}
        for coin, rows in out.items():
            # POSTCONDITION, CHECKED. The published claim rests on this and
            # nothing else: if no series holds a bar at or past the bound,
            # no consumer downstream can index one, whatever it does.
            if rows and rows[-1]["t"] >= WINDOW[1]:
                raise AdapterRefusal(
                    f"troncature ratée pour {coin} : barre {rows[-1]['t']} "
                    f">= borne {WINDOW[1]}")
        _BARS_CACHE["bars"] = out
    return _BARS_CACHE["bars"]


def _funding() -> dict:
    if "funding" not in _BARS_CACHE:
        _BARS_CACHE["funding"] = D.load_funding()
    return _BARS_CACHE["funding"]


def _ranks(window: tuple, top_n: int) -> dict:
    key = ("ranks", window, top_n)
    if key not in _BARS_CACHE:
        c1d = D.load_candles("1d")
        members = membership_table(c1d, window[0], window[1], top_n)
        ranks = {}
        for w, coins in members.items():
            for rank, coin in enumerate(coins, 1):
                ranks.setdefault((w, coin), rank)
        _BARS_CACHE[key] = ranks
    return _BARS_CACHE[key]


# ------------------------------------------------------------- the witnesses

def twin_signal(cs: list, i: int) -> int:
    """THE PRICE-ONLY TWIN — the same trigger, stripped of the mechanism.

    `M1-TRIALS.jsonl`: "union des deux jumeaux prix-seul (drawdown -10 % ->
    long ; rally +10 % -> short), hold 3j". Branch A' keeps the price
    drawdown of A and drops the OI and funding conditions; branch B' keeps
    the price rally of B and drops the OI and funding conditions. A' is
    evaluated before B', like the frozen book.

    The OI-availability guards of `m1candidate` (`len(ois) >= 30`, `>= 120`)
    are NOT carried over: they gate a feature this witness does not have,
    and keeping them would make the twin's population depend on data it
    never reads. That reading is what `verify_parity` checks.
    """
    px_max = max(b["h"] for b in cs[max(0, i - M1C.A_OI_WIN + 1):i + 1])
    if px_max > 0 and (cs[i]["c"] / px_max - 1) <= M1C.A_PX_DD:
        return 1
    px_min = min(b["l"] for b in cs[max(0, i - M1C.B_PX_WIN + 1):i + 1])
    if px_min > 0 and (cs[i]["c"] / px_min - 1) >= M1C.B_PX_UP:
        return -1
    return 0


def _tbh_signal(cs: list, i: int) -> int:
    """T-BH — always long. The basket is made continuous by the hold, not
    by the signal (`W-TBH`: "panier long quasi-continu, hold 60 bars
    roulant"): every coin in the point-in-time universe is entered long as
    soon as it holds no position, so the arm is long the whole universe
    almost all of the time."""
    return 1


def _rotate(rows: list, keys: tuple, k: int = PLACEBO_ROTATION_BARS) -> list:
    """The placebo: circular rotation of `keys` by `k` bars, timestamps and
    every other field preserved. The value used at index i is the one at
    (i − k) mod N, the first bars wrapping from the end."""
    n = len(rows)
    if n == 0:
        return rows
    out = []
    for i, b in enumerate(rows):
        src = rows[(i - k) % n]
        nb = dict(b)
        for key in keys:
            if key in src:
                nb[key] = src[key]
            else:
                nb.pop(key, None)
        out.append(nb)
    return out


# ------------------------------------------------------- frozen parameters

@contextlib.contextmanager
def _overridden(overrides: dict):
    """Temporarily apply `param_overrides` to the FROZEN M1 constants.

    The module globals are rebound and restored in `finally`, because
    `m1candidate.signal_a` / `signal_b` read them by module attribute at
    call time. Copying the signal bodies to make them parameterisable would
    duplicate the mechanism the conservation rule says not to rebuild, and
    would leave two implementations of a frozen rule (invariant 2).

    An unknown name RAISES: a perturbation that does not apply is never
    ignored in silence — K-S2e would then report a plateau it never
    measured. The two names declared NON-PERTURBABLE at T0 are refused
    here too, and by their own name, so a caller cannot reach them by
    going around `FROZEN_PARAMS`.
    """
    saved = {}
    try:
        for key, value in overrides.items():
            if key in NON_PERTURBABLE:
                raise AdapterRefusal(
                    f"{key!r} est déclaré NON PERTURBABLE au T0 : "
                    f"{NON_PERTURBABLE[key]}")
            if key not in FROZEN_PARAMS:
                raise AdapterRefusal(
                    f"paramètre inconnu {key!r} — les seuls perturbables "
                    f"sont {sorted(FROZEN_PARAMS)}")
            saved[key] = getattr(M1C, key)
            setattr(M1C, key, value)
        yield
    finally:
        for key, value in saved.items():
            setattr(M1C, key, value)


# ------------------------------------------------------------- the measure

class M1Measure:
    """`measure(variant) -> {arm: Arm}` for the migrated M1 candidate.

    Stateless with respect to outcomes: it resolves what the variant asks
    for and hands back numbers. It never writes a file, never touches
    `docs/history/v5/LOOKS.jsonl`, and never calls anything that would consume a
    look — the legacy candidate's forward is sealed and stays sealed
    (§5bis.5: "zéro regard journalisé pour le legacy à la date du nouveau
    T0 ; son premier regard clôt l'éligibilité").
    """

    def __init__(self):
        #: THE ACCESS PROOF: the timestamps of the bars the resolvers
        #: really indexed, recorded per resolved position — never the
        #: windows that were asked for. A proof derived from the
        #: declaration it claims to prove is not a proof.
        self.access_min_ts: "int | None" = None
        self.access_max_ts: "int | None" = None
        self.windows_read: list = []

    # -- window allowlist, fail-closed ---------------------------------
    def _window(self, variant) -> tuple:
        w = tuple(variant.window) if variant.window else WINDOW
        if (len(w) != 2 or not all(isinstance(x, int) for x in w)
                or w[0] >= w[1]):
            raise AdapterRefusal(f"fenêtre malformée {w!r}")
        if w[0] < HOLDOUT2[1] and HOLDOUT2[0] < w[1]:
            raise AdapterRefusal(
                f"HOLDOUT-2 {HOLDOUT2} est SCELLÉ — aucun stage n'y a droit "
                "par défaut (MACHINE-V2 §1.2.3) ; ouverture unique sur "
                "décision Vincent, pré-enregistrée AVANT")
        if w[1] > T0_LEGACY:
            raise AdapterRefusal(
                f"fenêtre {w} déborde sur le forward SCELLÉ du legacy "
                f"(T0 = {T0_LEGACY}) — §5bis.7 déclare "
                "[T0 legacy, T0 nouveau) INTERDITE au candidat migré : y "
                "lire un outcome serait un regard volé")
        if not (WINDOW[0] <= w[0] and w[1] <= WINDOW[1]):
            raise AdapterRefusal(
                f"fenêtre {w} hors de la fenêtre d'exploration legacy "
                f"{WINDOW} — §5bis.7 : le crash-test S2 ne lit que les "
                "fenêtres brûlées par l'exploration legacy")
        if w not in self.windows_read:
            self.windows_read.append(w)
        return w

    def _record(self, cs: list, tr: dict) -> None:
        lo = cs[tr["entry_bar"]]["t"] if tr["entry_bar"] < len(cs) else None
        xb = tr["exit_bar"] if tr["exit_bar"] is not None else len(cs) - 1
        hi = cs[xb]["t"] if 0 <= xb < len(cs) else None
        for ts in (lo, hi):
            if ts is None:
                continue
            if self.access_min_ts is None or ts < self.access_min_ts:
                self.access_min_ts = ts
            if self.access_max_ts is None or ts > self.access_max_ts:
                self.access_max_ts = ts

    def verify_bounds(self) -> dict:
        """What the resolvers actually indexed, and whether it stayed
        inside. Reported rather than asserted, and checked over the real
        access record instead of over the requested windows."""
        ok = (self.access_max_ts is None
              or self.access_max_ts < min(WINDOW[1], T0_LEGACY, HOLDOUT2[0]))
        return {"access_min_ts": self.access_min_ts,
                "access_max_ts": self.access_max_ts,
                "windows_requested": [list(w) for w in self.windows_read],
                "exploration_window": list(WINDOW),
                "legacy_T0": T0_LEGACY,
                "holdout2": list(HOLDOUT2),
                "stayed_inside_burnt_windows": bool(ok)}

    def _funding_for(self, coin: str, variant):
        f = _funding().get(coin)
        if f is None or variant.funding_shock in (0.0, 1.0):
            return f
        return {h: r * variant.funding_shock for h, r in f.items()}

    def _run_arm(self, signal_fn, hold_bars: int, window: tuple, top_n: int,
                 drop: set, bars: dict, variant) -> "stress.Arm":
        """One arm, end to end — the loop of `m1run.Exploration.run` with
        the signal function injected.

        RESOLUTION STAYS INSIDE THE LOOP, as it is in `m1run`, because the
        occupancy rule depends on it: `open_until` is set from the
        RESOLVED exit bar, and a position that fails to resolve leaves the
        coin free for the next bar. Splitting entry generation from
        resolution — the shape `exp1_adapter` uses, where the two are
        genuinely independent — would silently change the population here,
        and the population is what `verify_parity` has to reproduce.

        One position per coin, branch A evaluated before B: the book that
        was REALLY evaluated, per the erratum in `M1-TRIALS.jsonl` (the
        T03 line said "une position par (coin, branche)"; the code keyed
        `open_until` by coin, and the frozen candidate describes the code,
        not the line).

        `resolve_hold`, never `resolve_trade`: the frozen candidate carries
        NO STOP — `ATR_MULT_SIZING` is a sizing denominator only ("1R =
        2.5xATR14 sizing seulement, AUCUN ordre stop", prereg
        `experiment-3-candidate-M1C1`).
        """
        ranks = _ranks(window, top_n)
        trades, open_until = [], {}
        for coin, cs in sorted(bars.items()):
            if coin in drop:
                continue
            for i in range(60, len(cs) - 1):
                t = cs[i]["t"]
                if not (window[0] <= t < window[1]):
                    continue
                w = t - ((t - 4 * DAY) % WEEK)
                rank = ranks.get((w, coin))
                if rank is None:
                    continue
                if i + 1 <= open_until.get(coin, -1):
                    continue
                side = signal_fn(cs, i)
                if not side:
                    continue
                eb = i + 1 + variant.entry_delay_bars
                if eb >= len(cs) - 1:
                    continue
                xb = min(eb + hold_bars, len(cs) - 1)
                tr = resolve_hold(cs, entry_bar=eb, exit_bar=xb,
                                  slip=self._slip(rank, variant),
                                  fee_rt=2 * FEE_RT * variant.cost_mult,
                                  funding=self._funding_for(coin, variant))
                if not tr:
                    continue
                if side < 0:
                    # Short leg: the hold resolver is long-only, so the
                    # marks are negated — exactly as `m1run._resolve`
                    # does. Doing it anywhere else would create a second
                    # resolution semantics.
                    tr = dict(tr,
                              marks={d: -r for d, r in tr["marks"].items()},
                              r_net=-tr["r_net"])
                tr["_coin"] = coin
                trades.append(tr)
                self._record(cs, tr)
                open_until[coin] = tr["exit_bar"]
        return _metrics(trades, window)

    @staticmethod
    def _slip(rank: int, variant) -> float:
        """Pessimistic slippage, then the variant's adverse modifiers.

        `worst_fill` forces the WORST rank tier for every position whatever
        its real rank; `cost_mult` multiplies on top. Two separate levers
        on purpose — one hits the fill, the other the fees — so K-S2a and
        K-S2b cannot be mistaken for one another."""
        base = slip_for_rank(99 if variant.worst_fill else rank,
                             pessimistic=True)
        return base * variant.cost_mult

    # -- the callable the battery holds ---------------------------------
    def __call__(self, variant) -> dict:
        if variant.venue is not None:
            raise AdapterRefusal(
                f"transfert inter-venue demandé ({variant.venue!r}) : "
                "l'exploration M1 est Binance seule (OI 5 min, klines "
                "taker) et le funding est HL — aucun transfert n'est "
                "mesurable ici, et une option qui ne fait rien est un "
                "mensonge d'API")
        if variant.placebo and stress.PLACEBO not in variant.arms:
            raise AdapterRefusal(
                "placebo=True sans l'arme 'placebo' dans `arms` : la "
                "rotation ne s'applique qu'à l'arme placebo (l'arme "
                "candidate d'une variante placebo reste non perturbée, "
                "c'est ce que K-S2c compare). Cette demande ne "
                "perturberait rien")
        window = self._window(variant)
        top_n = int(variant.top_n) if variant.top_n else 25
        drop = set(variant.drop_coins)
        overrides = {k: v for k, v in variant.param_overrides}
        out = {}
        with _overridden(overrides):
            hold = int(getattr(M1C, "HOLD_BARS"))
            for arm in variant.arms:
                out[arm] = self._arm(arm, window, top_n, drop, hold,
                                     variant)
        return out

    def _arm(self, arm, window, top_n, drop, hold, variant) -> "stress.Arm":
        bars = _bars()
        if arm == stress.CANDIDATE:
            return self._run_arm(M1C.signal, hold, window, top_n, drop,
                                 bars, variant)
        if arm == stress.TWIN:
            return self._run_arm(twin_signal, hold, window, top_n, drop,
                                 bars, variant)
        if arm == stress.T_BH:
            return self._run_arm(_tbh_signal, TBH_HOLD_BARS, window, top_n,
                                 drop, bars, variant)
        if arm == stress.PLACEBO:
            if not variant.placebo:
                raise AdapterRefusal(
                    "arme 'placebo' demandée sur une variante qui ne porte "
                    "pas placebo=True — l'arme rendrait le candidat non "
                    "perturbé sous le nom du placebo")
            rot = {c: _rotate(rows, ("oi", "fund"))
                   for c, rows in bars.items()}
            return self._run_arm(M1C.signal, hold, window, top_n, drop,
                                 rot, variant)
        raise AdapterRefusal(
            f"arme inconnue {arm!r} — les seules définies pour M1 sont "
            f"{(stress.CANDIDATE, stress.TWIN, stress.T_BH, stress.PLACEBO)}")


def _metrics(trades: list, window: tuple) -> "stress.Arm":
    series = S.daily_series([t["marks"] for t in trades], *window)
    ra = S.r_an(series)
    dd_dist = S.bootstrap(series, L_BLOCK, S.max_dd, reps=1000, path_len=365)
    ddr = max(S.pct(dd_dist, 0.95), S.max_dd(series))
    grouped: dict = {}
    for t in trades:
        grouped.setdefault(t["_coin"], []).append(t["marks"])
    per_coin = {c: S.r_an(S.daily_series(m, *window))
                for c, m in grouped.items()}
    return stress.Arm(
        r_an=ra, calmar_robuste=(ra / ddr) if ddr > 0 else None,
        per_coin_r_an=per_coin, n_trades=len(trades))


def candidate_for(name: str, sha_bundle: str) -> "stress.Candidate":
    """The `stress.Candidate` for the migrated M1 candidate.

    `name` and `sha_bundle` are supplied by the caller because they belong
    to the FREEZE, not to this module: the bundle hash is computed over the
    frozen bundle at T0 and journalled in the prereg and registry lines
    (§5bis.8). A module that invented its own hash would let the battery
    run against a candidate nobody had frozen.
    """
    w0, w1 = WINDOW
    return stress.Candidate(
        name=name,
        sha_bundle=sha_bundle,
        frozen_params=dict(FROZEN_PARAMS),
        placebo_spec=PLACEBO_SPEC,
        witnesses=(stress.TWIN, stress.T_BH),
        # Non-killing diagnostics, declared BEFORE the run. Sub-periods are
        # the two calendar halves of the exploration window — low power by
        # construction, and the report says so itself.
        subperiods=(("M1-H1st", w0, w0 + (w1 - w0) // 2),
                    ("M1-H2nd", w0 + (w1 - w0) // 2, w1)),
        top_n_grid=(15, 25, 40),
        funding_shocks=(0.5, 2.0),
        # The exploration substrate is Binance for OI/klines and HL for
        # funding; there is no second venue with the same OI history, so
        # no transfer is measurable. Declared empty so the report says
        # "not applicable" instead of staying quiet.
        cross_venues=(),
    )


def verify_parity(measure=None) -> dict:
    """Re-measure the three published arms on the untouched baseline.

    §5bis.1-3 require rules, parameters, features, signs, witnesses and
    sizing to be STRICTLY IDENTICAL to the legacy. For the candidate that
    is enforced by importing `m1candidate` (invariant 2: one
    implementation). For the two WITNESSES it cannot be, because they were
    never code — only their results survive. So they are re-expressed and
    then checked against those results, and the check is the licence to
    use them at all.

    Returns the measured values and `parity_ok`. `assert_parity` turns a
    miss into a refusal; nothing in this module quietly proceeds without
    it.
    """
    m = measure or M1Measure()
    v = stress.Variant("parity_baseline", check="parity",
                       arms=(stress.CANDIDATE, stress.TWIN, stress.T_BH))
    arms = m(v)
    rows = {}
    for name, target in PARITY_TARGET.items():
        got = arms[name].calmar_robuste
        rows[name] = {
            "published": target,
            "measured": got,
            "n_trades": arms[name].n_trades,
            "r_an": arms[name].r_an,
            "ok": got is not None and abs(round(got, 3) - target) <= PARITY_TOL,
        }
    return {"arms": rows, "parity_ok": all(r["ok"] for r in rows.values()),
            "source": ("prereg `experiment-3-candidate-M1C1` (sha "
                       "339d2be04f28b98b) : Calmar_robuste 0.831 candidat, "
                       "-0.023 jumeau, -0.008 T-BH"),
            "bounds": m.verify_bounds()}


def assert_parity(measure=None) -> dict:
    """`verify_parity`, but a miss STOPS the run.

    A witness rebuilt from prose and never checked is a witness K-S2b
    would decide on without anyone knowing what it measures. And a
    near-miss is not a pass: the correct response to a miss is to
    escalate, never to try readings until one lands on the published
    number — that would be fitting the witness to the answer it is
    supposed to provide independently.
    """
    rep = verify_parity(measure)
    if not rep["parity_ok"]:
        bad = ", ".join(
            f"{k}: publié {v['published']}, mesuré {v['measured']}"
            for k, v in rep["arms"].items() if not v["ok"])
        raise AdapterRefusal(
            "PARITÉ D'EXPLORATION ÉCHOUÉE — " + bad + ". La ré-expression "
            "ne reproduit pas les nombres gelés du legacy : elle mesure "
            "autre chose. Le crash-test S2 ne peut pas tourner sur des "
            "témoins dont personne ne sait ce qu'ils mesurent. Escalader ; "
            "ne PAS ajuster l'implémentation jusqu'à ce que le chiffre "
            "tombe — ce serait ajuster le témoin à sa propre réponse")
    return rep
