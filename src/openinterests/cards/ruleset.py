"""Ruleset versioning — the contract of docs/RULESET.md (2026-08-09).

Frozen rounds are gone (Vincent, 2026-08-09): rules may change any week,
but every card is stamped with the RULESET VERSION that produced it, so
the journal slices cleanly by version and a rule change without a bump
is the one remaining sin. Per-product versions — the two products iterate
on their own clocks (Vincent: "peut-être a-t-on des rounds par produit").

Every constant here is part of the pre-registration: changing any value
REQUIRES a version bump and a dated changelog line in docs/RULESET.md.
"""
from __future__ import annotations

#: Active ruleset per timeframe. intraday stays at 1.x (the launch ruleset)
#: until the decorrelated session product replaces it (INTRADAY-V2-PLAN).
#: swing-2.2 (2026-08-10, arbitrated "BE seul, oui, oui" + the scored
#: validation loop closed at 4.1/5): 15m-close entries with a 0.25×ATR(14)
#: drift cap, touch stops/targets, BE-only management (stop to entry+0.1R
#: on a 15m close at/beyond entry+1R), 48h time-scratch, re-trigger and
#: ETH-correlation witness arms. docs/SWING-V2-RULES-REVIEW.md is the
#: validated spec; docs/RULESET.md the pre-registration of record.
#: swing-2.3 (2026-08-11, Vincent: "si les briefs utilisent une donnee
#: fausse ca ne vaut pas le coup d'attendre") changes NO trade rule — the
#: management dict below is 2.2's, unchanged. What moved is an INPUT: the
#: volume profile now spreads each candle's volume across the bins it
#: traded through instead of booking it all at (h+l+c)/3, so POC/VAH/VAL
#: and every level derived from them shift. A card's geometry can change
#: without a rule changing, and that is exactly what a version stamp is
#: for: the one remaining measurement sin is silent drift.
RULESET = {"swing": "swing-2.3", "intraday": "intraday-1.0"}

#: The $0 lab scan (`scripts/intraday_scan.py`) is its OWN product line —
#: witness arms, never published — and stamps its own version. The brief
#: products above never share it, but the constant lives HERE: the stamp
#: is the cohort key, and two literals for the same key in two files is
#: the twin-surface defect (found on 2026-08-15 with the scan carrying
#: "intraday-2.8" while this module still said only "intraday-1.0", and
#: nothing relating the two). One module owns every live stamp;
#: tests/test_ruleset_stamps.py holds each of them to a RULESET.md header.
LAB_RULESET = "intraday-2.8"


#: Le bras témoin des setups X (2026-08-23, « Ok go » de Vincent ; round
#: daily-x-setups-v1, 4/4). Des cartes EXTRAITES PAR LLM d'une parole de
#: trader — jamais poolées avec quoi que ce soit, jamais publiées :
#: l'objet mesuré est l'alpha de X (le R par auteur et par type de
#: setup), pas notre lecture. La clause « never LLM-extracted » du
#: produit reste vraie ; ces cartes portent source: llm-extracted.
X_SETUPS_RULESET = "x-setups-1.0"


def is_scan_card(card: dict) -> bool:
    """La carte se résout-elle sur NOS bougies 5m (le scan) ?

    LA CLAUSE DE VENUE, EN UN SEUL ENDROIT (revue hebdo 2026-08-23,
    constat [Q5] du gate). Deux résolveurs doivent trancher la même
    question de façon exactement opposée — `scripts/intraday_scan.py`
    prend ces cartes, `scripts/daily_brief.py` doit les laisser au
    fetcher HL — et chacun portait sa propre copie du prédicat, avec le
    tampon en dur. Deux copies d'une même décision divergent au premier
    changement de règle : c'est le défaut de surface jumelle que ce
    projet a déjà payé, et le partage de la seule CONSTANTE ne le
    fermait qu'à moitié. Le prédicat entier vit ici ; les deux sites
    l'importent, et le second est littéralement `not is_scan_card(c)`.

    Deux familles, une seule venue :
    - `entry == "at_signal"` : les cartes du scan 2.x, rejouées sur
      Binance ;
    - `ruleset == X_SETUPS_RULESET` : entrée TOUCH, mais résolues sur la
      whitelist Binance 5m locale (RULESET.md, clause de venue).
    """
    return ((card.get("management") or {}).get("entry") == "at_signal"
            or card.get("ruleset") == X_SETUPS_RULESET)


def weekend_stamp(ruleset_id: str) -> str:
    """Le tampon de la STRATE WEEK-END (2026-08-23, « go » de Vincent
    sur le round comex weekend-intraday-v1, 4/4 voix).

    Une carte émise un samedi ou un dimanche porte un ruleset DISTINCT
    (`intraday-2.8-weekend`), jamais celui de la semaine. C'est ce qui
    rend la séparation MÉCANIQUE au lieu de disciplinaire : la chaîne R,
    la persistance et chaque readout cohortent déjà par ruleset, donc
    aucune moyenne commune semaine/week-end ne peut se produire par
    accident — l'exigence unanime du siège Risk (un tape à 0,45x le
    volume est un régime distinct, ses R ne se poolent pas). Le tampon
    vit ICI, à côté du ruleset qu'il suffixe, parce que deux écrivains
    qui fabriquent chacun leur chaîne divergent au premier renommage —
    la surface jumelle, encore."""
    return ruleset_id + "-weekend"

#: Trade management applied by the resolver to FILLED cards of a ruleset.
#: swing-2.0 and swing-2.1 never emitted a card (2.0 suspended pre-launch,
#: 2.1 superseded by the validated 2.2 before its Monday launch); their
#: entries stay for the changelog's sake. The swing-2.2 dict is the whole
#: managed life of a card, hashed with it:
#:   entry "close_beyond" — first 15m CLOSE beyond the trigger fills (the
#:     daily close still ARMS the plan; the 15m layer decides execution);
#:   drift_cap_atr_frac — the arming close must sit within 0.25×ATR(14,
#:     daily) of the trigger, else the card dies unfilled (no chasing);
#:     emission stamps the absolute `drift_cap_px` so resolution is a pure
#:     function of the card + candles;
#:   be_r/be_offset_r — stop moves to entry+0.1R at the CLOSE of the first
#:     15m candle closing at/beyond entry+1R (a wick is not established
#:     gain; +0.1R makes break-even break-even NET of the 0.10R friction);
#:   scratch_hours/scratch_min_r — no 15m close ≥ entry+0.5R within 48h of
#:     the fill → exit at market (the round-trip pathology cutter).
_SWING_22 = {"entry": "close_beyond", "interval": "15m",
             "drift_cap_atr_frac": 0.25, "be_r": 1.0,
             "be_offset_r": 0.1, "scratch_hours": 48,
             "scratch_min_r": 0.5}
MANAGEMENT = {
    "swing-2.0": {"partial_frac": 0.5, "partial_r": 0.5,
                  "be_after_partial": True},
    "swing-2.2": _SWING_22,
    # 2.3 shares 2.2's management by REFERENCE, not by a copied literal:
    # the version differs on an input, not on a rule, and two literals
    # that must stay equal are the stale-twin defect waiting to happen.
    "swing-2.3": _SWING_22,
}

#: Emission guard (swing-2.2, §7 of the review): a plan whose stop
#: distance exceeds this multiple of ATR(14, daily) does not publish —
#: structural levels stay the thesis, but a structurally-correct stop
#: 3×ATR away is untradeable in practice. Filtered-arm routed.
ATR_STOP_MULT = 1.5

#: Correlated-exposure cap (swing-2.2, §7): ETH cards route to the witness
#: arm SYSTEMATICALLY while the 20-period BTC/ETH daily-return correlation
#: exceeds this — an ETH card in a 0.9-correlation tape is the same trade
#: twice, not diversification. ETH results are non-decisional until BTC
#: swing-2.2 has 20 fills; the −15R stop rule reads per asset.
ETH_CORR_MAX = 0.85

#: Cumulative-R stop per version (pooled product cards): a version that
#: reaches this stops itself — pre-registered, no discussion needed.
VERSION_STOP_R = -15.0

#: swing-2.2's pre-registered launch instant (docs/RULESET.md: "launches
#: Monday 2026-08-11"). RULESET["swing"] flips to "swing-2.2" at MERGE
#: time so the constant is reviewable right away; PRODUCTION must flip at
#: this clock time instead — every emission decision goes through
#: `active_swing_ruleset()`, never `RULESET["swing"]` directly, or a
#: trigger break before Monday stamps a card with rules the round never
#: authorized (weekly-review finding, 2026-08-09: event_check.py has no
#: weekend guard and would do exactly that).
SWING_2_2_LAUNCH = "2026-08-11T00:00:00Z"


def management_for(ruleset: "str | None") -> "dict | None":
    return MANAGEMENT.get(ruleset or "")


def active_swing_ruleset(now_iso: "str | None" = None) -> str:
    """The swing ruleset version actually in force at `now_iso`.

    Falls back to the configured target (`RULESET["swing"]`) when no clock
    is given, or when the target predates the launch gate (versions before
    2.2 took effect at merge time by design).

    The gate is keyed on a SET, not on the string "swing-2.2": bumping to
    2.3 for the volume-profile input made the old identity check fall
    through, so a card dated before the Monday launch would have stamped
    2.3 and skipped the gate entirely. Every version launched under this
    clock belongs here."""
    target = RULESET["swing"]
    if target not in LAUNCH_GATED or now_iso is None:
        return target
    from openinterests.cards.schema import norm_ts, parse_iso
    ts = parse_iso(norm_ts(now_iso))
    return target if ts >= parse_iso(SWING_2_2_LAUNCH) else "swing-2.1"


#: Swing versions whose activation waits for the Monday launch clock.
LAUNCH_GATED = ("swing-2.2", "swing-2.3")

#: Swing versions carrying the 2.2 emission guards (ATR cap on the stop,
#: one active plan per direction per asset). A SET rather than an equality
#: test on "swing-2.2": the 2.3 bump changes an INPUT and no trade rule,
#: so it must keep every 2.2 guard — and a rollback to 2.1, which really
#: does drop them, simply stays out of this tuple. Version strings used as
#: feature flags by identity re-arm the same trap on every bump.
GUARDED_BY_2_2 = ("swing-2.2", "swing-2.3")


def atr_guard_reason(stop_dist: "float | None",
                     atr14: "float | None") -> "str | None":
    """swing-2.2 ATR guard. None when the card may publish. An unavailable
    ATR never blocks emission (a data gap must not silently kill the
    product); the guard simply cannot fire."""
    if stop_dist is None or atr14 is None or atr14 <= 0:
        return None
    if stop_dist > ATR_STOP_MULT * atr14:
        return (f"stop {stop_dist:.0f} beyond {ATR_STOP_MULT:g}x"
                f" ATR14 {atr14:.0f}")
    return None


def emission_filter_reason(timeframe: str, setup_type: "str | None",
                           regime: "str | None") -> "str | None":
    """swing-2.0 emission filter: no breakout card in ranging regime —
    every round-1 breakout fill (5/5) died at the full stop, all emitted
    in ranging. Returns the human-readable reason, or None (publish).
    The filtered card is still journaled in the filtered arm and resolved
    identically: published-vs-filtered is the comparison, at full N."""
    if not (RULESET.get(timeframe) or "").startswith("swing-2"):
        return None
    if setup_type == "breakout" and regime == "ranging":
        return "breakout in ranging regime"
    return None
