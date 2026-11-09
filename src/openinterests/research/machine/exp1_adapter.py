"""THE exp1 ADAPTER — drives the S2 battery from the real engine.

Mandate E2. Plan: `docs/history/machine/E2-DIAGNOSTIC-MANIFEST.md`, committed BEFORE
the first real run. This module supplies the `measure(variant)` callable the
E1 battery takes, and nothing else: it computes no verdict, applies no
threshold, and knows nothing about kills.

WHAT IT REUSES, AND WHY IT REIMPLEMENTS ONE THING
--------------------------------------------------
Conservation rule (`BRIQUES.md`): consult before rebuilding. Resolution
(`engine.resolve_trade` / `resolve_hold`), signals (`signals.h1_signal`,
`h2_signal`, `c0_signal`, `daily_context`), the point-in-time universe,
the daily portfolio series and the stationary bootstrap are all reused
verbatim. No second engine exists.

ONE piece is re-expressed here: the entry-generation loop. `run._entries`
hardcodes the three frozen hypotheses and offers no hook for a placebo, a
parameter override or a twin, and the battery needs all three. So
`_entries_for` takes the signal function as an argument — and
`tests/test_e2_adapter.py` pins it to reproduce `run._entries` EXACTLY on
the baseline, for both H1 and H2. It is a validated re-expression, not an
unchecked copy: if it ever drifts from the historical path, that test goes
red before any diagnostic is published.

FAIL-CLOSED IS THE POINT
------------------------
Every refusal below is a way a diagnostic could quietly read something it
must not, or silently ignore a perturbation it was asked to apply. E1 was
blocked five times, always for the same shape of defect: the permissive
silent path. So here: an unknown `Variant` field combination raises, an
unsupported arm raises, a window outside the control's allowlist raises,
Holdout-2 raises, an unknown parameter name raises, a cross-venue request
raises. Nothing is skipped.

Windows actually read are RECORDED (`windows_read`) rather than declared,
so the report can carry proof instead of a promise.
"""
from __future__ import annotations

import contextlib

from ..exp1 import data as D
from ..exp1 import exp2 as X2
from ..exp1 import run as RUN
from ..exp1 import signals as SIG
from ..exp1 import stats as S
from ..exp1.engine import (FEE_RT, STOP_SLIP, atr, donchian, resolve_hold,
                           resolve_trade, slip_for_rank)
from ..exp1.universe import WEEK, membership_table
from . import stress

DAY = 86400

#: The three burnt windows, and the sealed one. Copied from the frozen
#: modules rather than retyped: `run.RESEARCH`, `exp2.RESEARCH2`,
#: `exp2.HOLDOUT2`.
RESEARCH1 = RUN.RESEARCH
RESEARCH2 = X2.RESEARCH2
HOLDOUT2 = X2.HOLDOUT2

#: The placebo (manifest §4, sealed BEFORE any run): the daily series is
#: rotated CIRCULARLY by 180 bars, timestamps kept — the value used at
#: index i is the one at (i - 180) mod N, the first bars wrapping from the
#: end. The trigger keeps its shape; the confirming feature stops
#: describing the price in front of it.
#:
#: The first implementation applied a plain lag and never wrapped, which
#: did NOT match the sealed word "circulaire" — the reports built on it are
#: kept INVALID (manifest §8.1). Declared limit, inherent to the sealed
#: semantics: wrapping puts later information into the placebo's first
#: bars. The placebo is never a promotion arm; it only has to be dominated.
PLACEBO_ROTATION_BARS = 180

#: Per-control specification. `window` is the ONLY admissible window.
CONTROLS = {
    "H1": {"program": "Exp1", "window": RESEARCH1, "L": 14.0,
           "kind": "trade", "witnesses": (stress.TWIN, stress.T_BH),
           "params": {"d_in": 55, "d_out": 20, "stop_mult": 2.5,
                      "expiry": 60}},
    "H2": {"program": "Exp1", "window": RESEARCH1, "L": 14.0,
           "kind": "trade", "witnesses": (stress.TWIN, stress.T_BH),
           "params": {"z": 3.0, "lookback": 6, "exit_len": 20,
                      "stop_mult": 2.0, "expiry": 12}},
    "HR1": {"program": "Exp2", "window": RESEARCH2, "L": 17.4,
            "kind": "hold", "witnesses": (stress.T_BH,),
            "params": {"sma_regime": 50}},
}

_PARAM_OWNER = {"d_in": "H1", "d_out": "H1", "z": "H2", "lookback": "H2",
                "exit_len": "H2", "sma_regime": "HR1",
                "stop_mult": None, "expiry": None}


class AdapterRefusal(Exception):
    """The adapter refuses rather than measuring something else than what
    it was asked for. Every raise site is a silent-permissive path that
    would otherwise publish a diagnostic nobody could trust."""


# ----------------------------------------------------------------- loading

_CACHE: dict = {}
#: Bounds materialised since the last reset — the scope of the proof.
_BOUNDS_USED: set = set()


def _load(interval: str) -> dict:
    """Memoised archive read — the ONLY place the raw archive is opened.

    `data.load_candles` is a pure function of the interval over an
    immutable, committed archive, so caching it changes no semantics; it
    only stops K-S2e's twenty-odd variants from re-parsing the same gzip
    twenty times.
    """
    if interval not in _CACHE:
        _CACHE[interval] = D.load_candles(interval)
    return _CACHE[interval]


def _candles(interval: str) -> dict:
    """THE UNBOUNDED SERIES — the parity path, and nothing else.

    A measurement must never reach this: it hands out bars past the
    window, which is exactly how T-BH was still being built from the full
    archive after the resolvers had been bounded. The adversarial test
    replaces this function with one that raises and then runs the whole
    battery, so any consumer that still takes the unbounded route fails
    loudly instead of quietly measuring the wrong thing.
    """
    return _load(interval)


def _funding() -> dict:
    if "funding" not in _CACHE:
        _CACHE["funding"] = D.load_funding()
    return _CACHE["funding"]


def _bounded(interval: str, end_ts: int) -> dict:
    """The archive TRUNCATED at `t < end_ts` — the structural bound.

    THIS IS THE FIX FOR A REAL LEAK, not a tidy-up. `windows_read` used to
    record the window that was ASKED FOR, while the resolvers received the
    full series and indexed past it: H1 exited 9 times beyond Research-1,
    and H-R1 read bar 1780272000 — the FIRST BAR OF HOLDOUT-2 — seven
    times, while the report asserted `holdout2_never_read: true`. A proof
    derived from the declaration it claims to prove is not a proof.

    Truncating before the resolvers makes it structural instead: no index
    into these series can reach `end_ts`, whatever the resolver does. Only
    the END is cut — causal features (ATR, Donchian, the daily context)
    look BACKWARD and legitimately use history before the window, which is
    the frozen protocol's own rule ("features use full history").

    A position still open at the boundary therefore closes on the last
    in-window bar (manifest §8.2, declared before this re-run, with its
    censoring bias).
    """
    key = (interval, end_ts)
    _BOUNDS_USED.add(key)
    if key not in _CACHE:
        out = {c: [b for b in rows if b["t"] < end_ts]
               for c, rows in _load(interval).items()}
        # POSTCONDITION, CHECKED, NOT ASSUMED. The published proof rests on
        # this and on nothing else: if no series contains a bar at or past
        # the bound, no consumer downstream can index one, whatever it does.
        for coin, rows in out.items():
            if rows and rows[-1]["t"] >= end_ts:
                raise AdapterRefusal(
                    f"troncature ratée pour {coin} ({interval}) : barre "
                    f"{rows[-1]['t']} >= borne {end_ts}")
        _CACHE[key] = out
    return _CACHE[key]


# ------------------------------------------------------- frozen parameters

@contextlib.contextmanager
def _overridden(control: str, overrides: dict):
    """Temporarily apply `param_overrides` to the FROZEN signal parameters.

    The frozen dicts are mutated IN PLACE and restored in `finally`, because
    `signals.h1_signal` and `run._entries` both close over those exact
    objects: rebinding would leave one of them reading the old values, and
    copying the signal bodies to make them parameterisable would duplicate
    the mechanism the conservation rule says not to rebuild. A test asserts
    the frozen values come back even when the body raises.
    """
    saved_h1, saved_h2 = dict(SIG.H1), dict(SIG.H2)
    saved_sma, saved_sma_x2 = SIG.SMA_REGIME, X2.SMA_REGIME
    try:
        for key, value in overrides.items():
            if key not in _PARAM_OWNER:
                raise AdapterRefusal(
                    f"paramètre inconnu {key!r} — les seuls perturbables "
                    f"sont {sorted(_PARAM_OWNER)}")
            owner = _PARAM_OWNER[key]
            if owner is not None and owner != control:
                raise AdapterRefusal(
                    f"paramètre {key!r} appartient à {owner}, pas à "
                    f"{control} — une perturbation qui ne s'applique pas "
                    "n'est jamais ignorée en silence")
            if key == "sma_regime":
                SIG.SMA_REGIME = int(value)
                X2.SMA_REGIME = int(value)
            elif control == "H1":
                SIG.H1[key] = value
            else:
                SIG.H2[key] = value
        yield
    finally:
        SIG.H1.clear(), SIG.H1.update(saved_h1)
        SIG.H2.clear(), SIG.H2.update(saved_h2)
        SIG.SMA_REGIME, X2.SMA_REGIME = saved_sma, saved_sma_x2


# ------------------------------------------------------ entry generation

def _entries_for(signal_fn, forced: int, window: tuple, top_n: int,
                 rotate: bool = False, bound: bool = True) -> list:
    """[(coin, entry_bar, side, rank)] — the entry loop of `run._entries`,
    with the signal function injected.

    Pinned to reproduce `run._entries` exactly on the baseline — with
    `bound=False`, which is what the parity test uses, since the historical
    loop ran on untruncated series. Published runs use `bound=True`.
    `rotate` applies the circular placebo to the daily series.
    """
    if bound:
        c4, c1d = _bounded("4h", window[1]), _bounded("1d", window[1])
    else:
        c4, c1d = _candles("4h"), _candles("1d")
    members = membership_table(c1d, window[0], window[1], top_n)
    ranks = {}
    for w, coins in members.items():
        for rank, coin in enumerate(coins, 1):
            ranks.setdefault((w, coin), rank)
    out = []
    for coin, cs in c4.items():
        dly = c1d.get(coin, [])
        if rotate:
            dly = _rotate_daily(dly)
        open_until = -1
        prev_on = False
        for i, b in enumerate(cs[:-1]):
            t = b["t"]
            if not (window[0] <= t < window[1]):
                continue
            w = t - ((t - 4 * DAY) % WEEK)
            rank = ranks.get((w, coin))
            if rank is None:
                prev_on = False
                continue
            ctx = SIG.daily_context(dly, t)
            side = signal_fn(cs, i, ctx)
            if forced == 0:                      # C0-style edge trigger
                if side and not prev_on:
                    out.append((coin, i + 1, side, rank))
                prev_on = bool(side)
                continue
            if side and i + 1 > open_until:
                out.append((coin, i + 1, side, rank))
                open_until = i + 1 + forced
    return out


def _rotate_daily(rows: list, k: int = PLACEBO_ROTATION_BARS) -> list:
    """Circular rotation of the daily bars by `k`, timestamps preserved.

    One primitive for the three controls: H1/H2 read their daily context
    from it, H-R1 its regime flips. `k >= len(rows)` is reduced modulo the
    length, so a short series still rotates instead of silently returning
    itself unchanged.
    """
    n = len(rows)
    if n == 0:
        return rows
    k %= n
    if k == 0:
        return rows
    return [dict(rows[(i - k) % n], t=rows[i]["t"]) for i in range(n)]


def _twin_h1(cs, i, ctx):
    """H1's price-only twin: the Donchian-55 break WITHOUT the ret_30d
    confirmation. Reuses `engine.donchian`; only the mechanism feature is
    removed, which is what a price-only twin means."""
    if i < SIG.H1["d_in"] or ctx is None:
        return 0
    if cs[i]["c"] > donchian(cs, i, SIG.H1["d_in"], hi=True):
        return 1
    if cs[i]["c"] < donchian(cs, i, SIG.H1["d_in"], hi=False):
        return -1
    return 0


def _twin_h2(cs, i, ctx):
    """H2's price-only twin: the |ret_6| > z*ATR reversal WITHOUT the daily
    regime condition. Direction is taken as mean-reverting on the move."""
    lb = SIG.H2["lookback"]
    if i < lb + 14 or ctx is None:
        return 0
    a = atr(cs, i)
    if a <= 0 or cs[i - lb]["c"] <= 0:
        return 0
    move = cs[i]["c"] - cs[i - lb]["c"]
    if move < -SIG.H2["z"] * a:
        return 1
    if move > SIG.H2["z"] * a:
        return -1
    return 0


def _hr1_spans(window: tuple, top_n: int, rotate: bool = False,
               bound: bool = True) -> list:
    """H-R1 spans, optionally on the circularly rotated daily series
    (the placebo). Built from `exp2`'s own primitives — `_regime_flips`,
    `_member_spans`, `_bar_at_or_after`, `_rank_of` — so the span semantics
    stay the frozen ones."""
    if bound:
        c4, c1d = _bounded("4h", window[1]), _bounded("1d", window[1])
    else:
        c4, c1d = _candles("4h"), _candles("1d")
    members = membership_table(c1d, window[0], window[1], top_n)
    out = []
    for coin, cs in c4.items():
        dly = c1d.get(coin, [])
        if rotate:
            dly = _rotate_daily(dly)
        flips = X2._regime_flips(dly)
        for m0, m1 in X2._member_spans(members, coin, window):
            pre = [u for e, u in flips if e <= m0]
            segs, cur = [], (m0 if (pre and pre[-1]) else None)
            for eff, up in flips:
                if eff <= m0:
                    continue
                if eff >= m1:
                    break
                if up and cur is None:
                    cur = eff
                elif not up and cur is not None:
                    segs.append((cur, eff))
                    cur = None
            if cur is not None:
                segs.append((cur, m1))
            for s0, s1 in segs:
                eb = X2._bar_at_or_after(cs, s0)
                xb = X2._bar_at_or_after(cs, s1)
                if eb is None:
                    continue
                if xb is None:
                    xb = len(cs) - 1
                if xb > eb:
                    out.append((coin, eb, xb, X2._rank_of(members, coin, s0)))
    return out


# ------------------------------------------------------------- resolution

def _slip(rank: int, variant) -> float:
    """Pessimistic slippage, then the variant's adverse modifiers.

    `worst_fill` forces the WORST rank tier for every position regardless of
    its real rank; `cost_mult` multiplies on top. They are separate levers
    on purpose — one hits the fill, the other the fees — so K-S2b and K-S2a
    cannot be confused for one another.
    """
    base = slip_for_rank(99 if variant.worst_fill else rank, pessimistic=True)
    return base * variant.cost_mult


def _metrics(trades: list, window: tuple, L: float,
             by_coin: bool) -> "stress.Arm":
    series = S.daily_series([t["marks"] for t in trades], *window)
    ra = S.r_an(series)
    dd_dist = S.bootstrap(series, L, S.max_dd, reps=1000, path_len=365)
    ddr = max(S.pct(dd_dist, 0.95), S.max_dd(series))
    per_coin = None
    if by_coin:
        grouped: dict = {}
        for t in trades:
            grouped.setdefault(t["_coin"], []).append(t["marks"])
        per_coin = {c: S.r_an(S.daily_series(m, *window))
                    for c, m in grouped.items()}
    return stress.Arm(
        r_an=ra, calmar_robuste=(ra / ddr) if ddr > 0 else None,
        per_coin_r_an=per_coin, n_trades=len(trades))


class Exp1Measure:
    """`measure(variant) -> {arm: Arm}` for ONE diagnostic control.

    Stateless with respect to outcomes: it resolves what the variant asks
    for and hands back numbers. It never writes a file, never touches
    `LOOKS.jsonl`, and never calls `run.evaluate` or `exp2.evaluate2` — the
    two functions that would consume a look.
    """

    def __init__(self, control: str):
        if control not in CONTROLS:
            raise AdapterRefusal(
                f"contrôle inconnu {control!r} — les trois diagnostics sont "
                f"{sorted(CONTROLS)}")
        self.control = control
        self.spec = CONTROLS[control]
        #: The windows ASKED FOR. Kept, but it is NOT the access proof —
        #: it never was, and saying so was the defect.
        self.windows_read: list = []
        #: THE ACTUAL ACCESS PROOF: the timestamps of the bars the
        #: resolvers really indexed. Recorded per resolved position, not
        #: derived from the request.
        self.access_min_ts: "int | None" = None
        self.access_max_ts: "int | None" = None
        #: Every (interval, bound) actually materialised for this measure.
        #: `_bounded` verifies its own postcondition, so this set IS the
        #: scope of the structural proof.
        self.bounds_used: set = set()

    def _record(self, cs: list, tr: dict) -> None:
        """Record the real span of bars a resolved position indexed.

        `exit_bar` is an INDEX into the series that was handed to the
        resolver, so it is converted through THAT series — converting it
        through anything else is how the first version convinced itself it
        had stayed inside the window.
        """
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

    # -- window allowlist, fail-closed ---------------------------------
    def _window(self, variant) -> tuple:
        allowed = self.spec["window"]
        w = tuple(variant.window) if variant.window else allowed
        if (len(w) != 2 or not all(isinstance(x, int) for x in w)
                or w[0] >= w[1]):
            raise AdapterRefusal(f"fenêtre malformée {w!r}")
        if w[0] < HOLDOUT2[1] and HOLDOUT2[0] < w[1]:
            raise AdapterRefusal(
                f"HOLDOUT-2 {HOLDOUT2} est SCELLÉ — aucun stage n'y a droit "
                "par défaut (MACHINE-V2 §1.2.3) ; ouverture unique sur "
                "décision Vincent, pré-enregistrée AVANT")
        if not (allowed[0] <= w[0] and w[1] <= allowed[1]):
            raise AdapterRefusal(
                f"fenêtre {w} hors de l'allowlist de {self.control} "
                f"{allowed} — une sous-période diagnostique ne peut être "
                "qu'un sous-intervalle de la fenêtre déclarée au manifeste")
        if w not in self.windows_read:
            self.windows_read.append(w)
        self.bounds_used.add(w[1])
        return w

    def verify_bounds(self) -> dict:
        """Re-check, over EVERY series this measure materialised, that no
        row reaches its bound — and report the scope of that check.

        This is what the published claim rests on. The previous version
        published `holdout2_never_touched` while proving only that the
        resolvers' entry and exit endpoints stayed inside: a local check
        presented as a whole-path guarantee. Here the guarantee is a
        property of the DATA every consumer received, so it covers span
        building, membership, features and resolution alike.
        """
        checked = 0
        allowed_end = self.spec["window"][1]
        for bound in sorted(self.bounds_used):
            if bound > allowed_end:
                raise AdapterRefusal(
                    f"borne {bound} au-delà de la fenêtre autorisée "
                    f"{allowed_end}")
            for interval in ("4h", "1d"):
                for coin, rows in _bounded(interval, bound).items():
                    if rows and rows[-1]["t"] >= bound:
                        raise AdapterRefusal(
                            f"{coin} ({interval}) dépasse la borne {bound}")
                    checked += 1
        return {"bounds": sorted(self.bounds_used),
                "series_checked": checked,
                "max_bound": max(self.bounds_used) if self.bounds_used
                else None}

    # -- one arm --------------------------------------------------------
    def _resolve_trade_arm(self, entries, window, variant) -> "stress.Arm":
        c4 = _bounded("4h", window[1])
        p = dict(self.spec["params"])
        p.update({k: v for k, v in variant.param_overrides})
        if self.control == "H1":
            ek, el = "donchian", int(p["d_out"])
        else:
            ek, el = "sma", int(p["exit_len"])
        best = None
        for stop_model in ("intrabar", "close"):
            trades = []
            for coin, eb, side, rank in entries:
                cs = c4[coin]
                tr = resolve_trade(
                    cs, entry_bar=eb + variant.entry_delay_bars, side=side,
                    stop_mult=float(p["stop_mult"]), exit_kind=ek,
                    exit_len=el, expiry=int(p["expiry"]),
                    slip=_slip(rank, variant),
                    stop_slip=2 * STOP_SLIP * variant.cost_mult,
                    fee_rt=2 * FEE_RT * variant.cost_mult,
                    stop_model=stop_model,
                    funding=self._funding_for(coin, variant))
                if tr:
                    tr["_coin"] = coin
                    trades.append(tr)
                    self._record(cs, tr)
            arm = _metrics(trades, window, self.spec["L"], by_coin=True)
            # THE WORST OF THE TWO STOP MODELS DECIDES (V5.2 §8.5).
            if best is None or arm.r_an < best.r_an:
                best = arm
        return best

    def _resolve_hold_arm(self, spans, window, variant) -> "stress.Arm":
        c4 = _bounded("4h", window[1])
        trades = []
        for coin, eb, xb, rank in spans:
            tr = resolve_hold(
                c4[coin], entry_bar=eb + variant.entry_delay_bars,
                exit_bar=xb, slip=_slip(rank, variant),
                fee_rt=2 * FEE_RT * variant.cost_mult,
                funding=self._funding_for(coin, variant))
            if tr:
                tr["_coin"] = coin
                trades.append(tr)
                self._record(c4[coin], tr)
        return _metrics(trades, window, self.spec["L"], by_coin=True)

    def _funding_for(self, coin: str, variant):
        f = _funding().get(coin)
        if f is None or variant.funding_shock in (0.0, 1.0):
            return f
        return {h: r * variant.funding_shock for h, r in f.items()}

    # -- the callable the battery holds ---------------------------------
    def __call__(self, variant) -> dict:
        if variant.venue is not None:
            raise AdapterRefusal(
                f"transfert inter-venue demandé ({variant.venue!r}) : "
                "l'archive est Hyperliquid seule pour ces trois contrôles — "
                "aucun transfert n'est mesurable, et une option qui ne fait "
                "rien est un mensonge d'API (manifeste §5)")
        if variant.placebo and stress.PLACEBO not in variant.arms:
            # THE SILENT-PERMISSIVE PATH, CAUGHT BY ITS OWN TEST. The lag
            # applies to the PLACEBO arm only — the candidate arm of a
            # placebo variant must stay unperturbed, since K-S2c compares
            # the two. So asking for `placebo=True` without asking for the
            # placebo arm perturbs nothing at all, and returning the
            # untouched baseline would look like a measured placebo.
            raise AdapterRefusal(
                "placebo=True sans l'arme 'placebo' dans `arms` : le lag ne "
                "s'applique qu'à l'arme placebo (l'arme candidate d'une "
                "variante placebo reste non perturbée, c'est ce que K-S2c "
                "compare). Cette demande ne perturberait rien")
        window = self._window(variant)
        top_n = int(variant.top_n) if variant.top_n else 25
        drop = set(variant.drop_coins)
        overrides = {k: v for k, v in variant.param_overrides}
        rotate = bool(variant.placebo)
        out = {}
        with _overridden(self.control, overrides):
            for arm in variant.arms:
                out[arm] = self._arm(arm, window, top_n, drop, rotate,
                                     variant)
        return out

    def _arm(self, arm, window, top_n, drop, rotate,
             variant) -> "stress.Arm":
        # The specific refusal FIRST: the generic one would swallow it and
        # report "arm undefined" where the real reason is a mechanism fact.
        if arm == stress.TWIN and self.control == "HR1":
            raise AdapterRefusal(
                "H-R1 n'a pas de jumeau prix-seul : son mécanisme EST le "
                "régime dérivé du prix, il n'y a aucune feature non-prix à "
                "retirer (manifeste §4). Témoin unique : T-BH")
        known = (stress.CANDIDATE, stress.PLACEBO, stress.T_BH, "c0")
        if arm not in known + self.spec["witnesses"]:
            raise AdapterRefusal(
                f"arme {arm!r} non définie pour {self.control} — armes "
                f"disponibles : {sorted(set(known + self.spec['witnesses']))}")
        if arm == stress.T_BH:
            # BOUNDED BEFORE ANY PROCESSING. This branch used to build the
            # witness from the FULL archive — `build_spans` searched its
            # indices in it and `membership_table` walked the whole daily
            # series — and only the resolver was bounded afterwards. The
            # bound has to come first, or the proof covers one step of the
            # path and is presented as covering all of it.
            c4b = _bounded("4h", window[1])
            c1b = _bounded("1d", window[1])
            spans = [s for s in X2.build_spans(
                window, "TBH", c4b, c1b,
                membership_table(c1b, window[0], window[1], top_n))
                if s[0] not in drop]
            return self._resolve_hold_arm(spans, window, variant)
        if self.control == "HR1":
            # THE ROTATION BELONGS TO THE PLACEBO ARM AND NOTHING ELSE.
            # This branch used to perturb every arm, candidate included:
            # both came back identical, K-S2c's delta collapsed to 0.000,
            # and the check "killed" a coding artefact instead of measuring
            # a placebo. That invalidated the first H-R1 report, kept at
            # STRESS-REPORT-HR1-INVALID-1.json with its cause.
            use_rot = rotate and arm == stress.PLACEBO
            spans = [s for s in _hr1_spans(window, top_n, use_rot)
                     if s[0] not in drop]
            return self._resolve_hold_arm(spans, window, variant)
        # H1 / H2 family
        if arm == stress.CANDIDATE or arm == stress.PLACEBO:
            fn = SIG.h1_signal if self.control == "H1" else SIG.h2_signal
            forced = int(SIG.H1["expiry"] if self.control == "H1"
                         else SIG.H2["expiry"])
            use_rot = rotate and arm == stress.PLACEBO
        elif arm == stress.TWIN:
            fn = _twin_h1 if self.control == "H1" else _twin_h2
            forced = int(SIG.H1["expiry"] if self.control == "H1"
                         else SIG.H2["expiry"])
            use_rot = False
        else:                                   # c0, diagnostic only
            fn, forced, use_rot = (
                lambda cs, i, ctx: SIG.c0_signal(ctx)), 0, False
        entries = [e for e in _entries_for(fn, forced, window, top_n, use_rot)
                   if e[0] not in drop]
        if forced == 0:                          # C0 holds to expiry 60
            return self._c0_arm(entries, window, variant)
        return self._resolve_trade_arm(entries, window, variant)

    def _c0_arm(self, entries, window, variant) -> "stress.Arm":
        """C0 is resolved as the historical readout does: no stop path of
        its own, expiry 60 bars, exit_kind 'none' (`run.evaluate`'s
        `exit_of["C0"]`)."""
        c4 = _bounded("4h", window[1])
        best = None
        for stop_model in ("intrabar", "close"):
            trades = []
            for coin, eb, side, rank in entries:
                tr = resolve_trade(
                    c4[coin], entry_bar=eb + variant.entry_delay_bars,
                    side=side, stop_mult=2.5, exit_kind="none", exit_len=0,
                    expiry=60, slip=_slip(rank, variant),
                    stop_slip=2 * STOP_SLIP * variant.cost_mult,
                    fee_rt=2 * FEE_RT * variant.cost_mult,
                    stop_model=stop_model,
                    funding=self._funding_for(coin, variant))
                if tr:
                    tr["_coin"] = coin
                    trades.append(tr)
                    self._record(c4[coin], tr)
            arm = _metrics(trades, window, self.spec["L"], by_coin=True)
            if best is None or arm.r_an < best.r_an:
                best = arm
        return best


def candidate_for(control: str) -> "stress.Candidate":
    """The `stress.Candidate` describing one diagnostic control.

    `sha_bundle` is NOT a candidate freeze hash — there is no candidate and
    no T0 here. It identifies the diagnostic bundle, and says so.
    """
    spec = CONTROLS[control]
    numeric = {k: v for k, v in spec["params"].items()}
    w0, w1 = spec["window"]
    return stress.Candidate(
        name=f"E2-DIAG-{control}",
        sha_bundle=f"e2diag-{control}",
        frozen_params=numeric,
        placebo_spec=(
            f"série journalière tournée circulairement de "
            f"{PLACEBO_ROTATION_BARS} barres "
            "(rotation CIRCULAIRE déterministe, manifeste §4, scellé "
            "avant tout run ; §8.3 pour la mise en œuvre) — "
            "la forme du déclencheur est conservée, la feature de "
            "confirmation ne décrit plus le prix qu'elle précède"),
        witnesses=spec["witnesses"],
        # Non-killing diagnostics (manifest §4bis), declared before the run.
        # Sub-periods are the two calendar halves of the allowed window —
        # low power by construction, and the report says so itself.
        subperiods=((f"{control}-H1st", w0, w0 + (w1 - w0) // 2),
                    (f"{control}-H2nd", w0 + (w1 - w0) // 2, w1)),
        top_n_grid=(15, 25, 40),
        funding_shocks=(0.5, 2.0),
        # Hyperliquid-only archive: no transfer is measurable, so nothing is
        # declared and the report says "not applicable" instead of staying
        # quiet. Asking for one raises (manifest §5).
        cross_venues=(),
    )
