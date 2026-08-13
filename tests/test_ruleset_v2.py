"""Ruleset swing-2.x: version stamps, emission filter/guards, managed
resolution (2.0 partial semantics kept as changelog guards; 2.2 BE-only
15m semantics are the active rules).

The pre-registration is docs/RULESET.md; these tests are its guards.
"""
import json
from pathlib import Path

from openinterests.cards import journal as journal_mod
from openinterests.cards.emit import emit_cards
from openinterests.cards.resolver import resolve_card
from openinterests.cards.ruleset import (
    RULESET, active_swing_ruleset, emission_filter_reason, management_for,
)
from openinterests.cards.schema import SetupCard, CardSource, EntryZone

NOW = "2026-08-11T06:30:00Z"


# ------------------------------------------------------------- helpers

class _Atom:
    def __init__(self, v):
        self.value, self.display = v, f"{v:,}"


def _read(trigger_up=71000.0, trigger_dn=67000.0):
    """Duck-typed gated read: an up branch AT the VAH and a down branch AT
    the VAL — both classify as breakouts (leaving value)."""
    def level(direction, trig, tgt, inv):
        lv = type("Lv", (), {})()
        lv.direction = direction
        lv.trigger, lv.first_target, lv.invalidation = (
            _Atom(trig), _Atom(tgt), _Atom(inv))
        lv.grade, lv.guardrail = "B", "a wick doesn't count"
        lv.distance_pct = _Atom(1.0)
        lv.prose_chain = "Trigger: the level."
        return lv

    meta = type("Meta", (), {})()
    meta.timestamp, meta.asset = "2026-08-11T06:30Z", "BTC"
    meta.lexicon_version, meta.cadence = "0.6", "swing-2x-week"
    r = type("R", (), {})()
    r.meta = meta
    r.levels = [level("up", trigger_up, trigger_up * 1.06, trigger_up * 0.98),
                level("down", trigger_dn, trigger_dn * 0.94, trigger_dn * 1.02)]
    return r


def _state(spot=69000.0, vah=71000.0, val=67000.0, trending=False,
           candle_range=800.0):
    """State whose 4h series yields a deterministic Kaufman regime: a
    monotone walk reads trending, a flat oscillation reads ranging.
    `candle_range` sets the 4h high/low span, hence the daily ATR the
    swing-2.2 guards read — the default is wide enough that a ~2% stop
    passes the 1.5×ATR guard (real tape geometry); pass a tight range to
    make the guard fire."""
    candles = []
    for day in range(21):
        for i in range(6):
            t = 1753920000 + day * 86400 + i * 14400  # midnight-aligned
            if trending:
                px = 60000 + (day * 6 + i) * 100
            else:
                px = 69000 + (150 if (day * 6 + i) % 4 < 2 else -150)
            candles.append({"t": t, "o": px, "h": px + candle_range,
                            "l": px - candle_range, "c": px})
    return {"structure": {"spot_usd": spot,
                          "vp_week": {"vah": vah, "val": val, "poc": spot}},
            "series": {"candles_4h": candles}}


def _card(mgmt, direction="long"):
    if direction == "long":
        zone, inv, tgt = (100.0, 100.0), 96.0, 110.0
    else:
        zone, inv, tgt = (100.0, 100.0), 104.0, 90.0
    return {"card_id": "c1", "created_at": "2026-08-11T00:00:00Z",
            "horizon_expiry": "2026-08-14T00:00:00Z", "timeframe": "swing",
            "direction": direction, "entry_zone": {"min": zone[0], "max": zone[1]},
            "invalidation": inv, "targets": [tgt], "management": mgmt}


MGMT = {"partial_frac": 0.5, "partial_r": 0.5, "be_after_partial": True}
T0 = 1786406400  # 2026-08-11T00:00:00Z
H = 3600


def _candle(i, o, h, l, c):  # noqa: E741 — candle low
    return {"t": T0 + i * H, "o": o, "h": h, "l": l, "c": c}


# ------------------------------------------------------------ the rules

def test_the_active_rulesets_are_the_registered_ones():
    assert RULESET == {"swing": "swing-2.3", "intraday": "intraday-1.0"}
    # swing-2.2 (arbitrated BE-only): the WHOLE managed life, hashed with
    # the card. 2.0/2.1 never emitted; their entries are changelog only.
    assert management_for(RULESET["swing"]) == {
        "entry": "close_beyond", "interval": "15m",
        "drift_cap_atr_frac": 0.25, "be_r": 1.0, "be_offset_r": 0.1,
        "scratch_hours": 48, "scratch_min_r": 0.5}
    assert management_for("swing-2.0") == MGMT
    assert management_for("swing-2.1") is None
    assert management_for("intraday-1.0") is None


def test_active_swing_ruleset_holds_at_2_1_until_the_launch_clock():
    # docs/RULESET.md: swing-2.2 "launches Monday 2026-08-11" — the
    # constant flips at merge time, but a card born before that clock must
    # stamp swing-2.1 (unmanaged) or a weekend trigger break would apply
    # 2.2's BE/ATR/witness rules to a card the round never authorized
    # (weekly-review finding, 2026-08-09).
    assert active_swing_ruleset("2026-08-10T23:59:59Z") == "swing-2.1"
    assert active_swing_ruleset("2026-08-11T00:00:00Z") == "swing-2.3"
    assert active_swing_ruleset("2026-08-11T06:30:00Z") == "swing-2.3"
    # Minute-precision timestamps (the shape read.meta.timestamp / the
    # runner's `ts` actually carry) normalize the same way.
    assert active_swing_ruleset("2026-08-10T23:59Z") == "swing-2.1"
    assert active_swing_ruleset("2026-08-11T00:00Z") == "swing-2.3"
    # No clock given -> the configured target, unchanged behaviour for
    # callers that cannot supply one.
    assert active_swing_ruleset(None) == "swing-2.3"


def test_active_swing_ruleset_is_a_no_op_once_the_target_is_not_2_2():
    # Only 2.2 has a launch gate — earlier/later versions take effect at
    # merge time by design, so a future rollback or version bump must not
    # accidentally inherit this boundary.
    import openinterests.cards.ruleset as ruleset_mod
    original = dict(RULESET)
    try:
        ruleset_mod.RULESET["swing"] = "swing-2.1"
        assert active_swing_ruleset("2020-01-01T00:00:00Z") == "swing-2.1"
        assert active_swing_ruleset(None) == "swing-2.1"
    finally:
        ruleset_mod.RULESET.clear()
        ruleset_mod.RULESET.update(original)


def test_filter_fires_only_on_swing_breakout_in_ranging():
    assert emission_filter_reason("swing", "breakout", "ranging") \
        == "breakout in ranging regime"
    assert emission_filter_reason("swing", "breakout", "trending") is None
    assert emission_filter_reason("swing", "reclaim", "ranging") is None
    assert emission_filter_reason("intraday", "breakout", "ranging") is None


# ------------------------------------------------------- emission arm

def test_breakout_in_ranging_routes_to_the_filtered_arm(tmp_path):
    cards_p, filt_p = tmp_path / "cards.jsonl", tmp_path / "filtered.jsonl"
    # Ranging state; the up trigger sits AT the VAH -> setup_type breakout.
    n, errors = emit_cards(_read(), "brief", "m", cards_p, NOW,
                           state=_state(), filtered_path=filt_p)
    # The down trigger at the VAL is a breakout too (leaves value downward).
    assert n == 0
    filtered = [json.loads(l) for l in filt_p.read_text().splitlines()]
    assert {e["card"]["direction"] for e in filtered} == {"long", "short"}
    assert all("filtered" in e for e in errors if "journaled" in e)
    # Product journal never created — nothing published.
    assert not cards_p.exists()


def test_trending_regime_publishes_and_stamps_the_ruleset(tmp_path):
    cards_p, filt_p = tmp_path / "cards.jsonl", tmp_path / "filtered.jsonl"
    n, _ = emit_cards(_read(), "brief", "m", cards_p, NOW,
                      state=_state(trending=True), filtered_path=filt_p)
    assert n == 2
    events = [json.loads(l) for l in cards_p.read_text().splitlines()]
    for e in events:
        assert e["card"]["ruleset"] == "swing-2.3"
        mgmt = e["card"]["management"]
        assert mgmt["entry"] == "close_beyond" and mgmt["be_r"] == 1.0
        # The drift cap is frozen ABSOLUTE at emission (pure resolution).
        assert mgmt["drift_cap_px"] == round(
            0.25 * e["card"]["context"]["atr14_usd"], 2)
    assert not filt_p.exists()


def test_a_card_born_before_the_launch_clock_stamps_2_1_unmanaged(tmp_path):
    # Same trending state, same setup as the 2.2 test above — only the
    # emission clock differs. A weekend trigger break before Monday must
    # not silently inherit 2.2's BE/ATR/witness rules (weekly review,
    # 2026-08-09).
    cards_p, filt_p = tmp_path / "cards.jsonl", tmp_path / "filtered.jsonl"
    pre_launch = "2026-08-09T00:10:00Z"  # event_check.py's nightly slot
    n, _ = emit_cards(_read(), "brief", "m", cards_p, pre_launch,
                      state=_state(trending=True), filtered_path=filt_p)
    assert n == 2
    events = [json.loads(l) for l in cards_p.read_text().splitlines()]
    for e in events:
        assert e["card"]["ruleset"] == "swing-2.1"
        assert e["card"]["management"] is None
    assert not filt_p.exists()


def test_filtered_without_a_journal_is_dropped_loudly(tmp_path):
    n, errors = emit_cards(_read(), "brief", "m", tmp_path / "c.jsonl", NOW,
                           state=_state(), filtered_path=None)
    assert n == 0
    assert any("no filtered journal configured" in e for e in errors)


# --------------------------------------------------- managed resolution

def test_partial_then_be_exit_banks_a_quarter_r():
    candles = [
        _candle(0, 99, 100.5, 98.5, 100),   # fill (touch), no partial on fill candle
        _candle(1, 100, 102.5, 100, 102),   # +0.5R = 102 -> partial fires
        _candle(2, 102, 102.5, 99.5, 99.6),  # BE (100) touched -> exit
    ]
    events = resolve_card(_card(MGMT), candles, T0 + 4 * H)
    res = events[-1]
    assert res["status"] == "invalidated" and res["exit_price"] == 100.0
    assert res["r"] == 0.25 and res["managed"] is True
    assert res["partial_ts"] == "2026-08-11T02:00:00Z"
    # The unmanaged walk is still open (neither 96 nor 110 touched).
    assert res.get("unmanaged_open") is True


def test_partial_then_target_keeps_three_quarters_of_the_run():
    candles = [
        _candle(0, 99, 100.5, 98.5, 100),
        _candle(1, 100, 103, 100, 102.5),    # partial at 102
        _candle(2, 102.5, 110.5, 102, 110),  # target 110 hit
    ]
    res = resolve_card(_card(MGMT), candles, T0 + 4 * H)[-1]
    assert res["status"] == "target_hit"
    # 0.5*0.5R banked + 0.5 * 2.5R remainder = 1.5R (vs 2.5R unmanaged).
    assert res["r"] == 1.5
    assert res["r_unmanaged"] == 2.5


def test_stop_before_partial_is_the_full_loss():
    candles = [
        _candle(0, 99, 100.5, 98.5, 100),
        _candle(1, 100, 101, 95.9, 96),      # inv 96 before any partial
    ]
    res = resolve_card(_card(MGMT), candles, T0 + 4 * H)[-1]
    assert res["status"] == "invalidated" and res["r"] == -1.0
    # No partial fired -> the walks are identical: no counterfactual noise.
    assert "managed" not in res and "r_unmanaged" not in res


def test_the_partial_candles_own_dip_does_not_fill_the_new_stop():
    """The stop moves to BE at the partial candle's CLOSE: that candle's
    own retreat to entry (it typically LEAVES from entry) cannot be ordered
    against the partial and is not an exit — the next candle's is."""
    candles = [
        _candle(0, 99, 100.5, 98.5, 100),
        _candle(1, 100, 102.5, 99.9, 101),   # partial fires; own dip ignored
    ]
    events = resolve_card(_card(MGMT), candles, T0 + 4 * H)
    assert events[-1]["event"] == "filled"   # still open, stop now at BE
    res = resolve_card(_card(MGMT),
                       candles + [_candle(2, 101, 101.5, 99.9, 100.2)],
                       T0 + 5 * H)[-1]
    assert res["status"] == "invalidated" and res["r"] == 0.25


def test_unmanaged_card_resolution_is_unchanged():
    candles = [
        _candle(0, 99, 100.5, 98.5, 100),
        _candle(1, 100, 102.5, 100, 102),
        _candle(2, 102, 102.5, 99.5, 99.6),  # would be a BE exit if managed
        _candle(3, 99.6, 100, 95.9, 96),     # rides to the full stop
    ]
    res = resolve_card(_card(None), candles, T0 + 5 * H)[-1]
    assert res["status"] == "invalidated" and res["r"] == -1.0
    assert "managed" not in res and "partial_ts" not in res


def test_managed_expiry_prices_the_remainder_at_the_last_close():
    candles = [
        _candle(0, 99, 100.5, 98.5, 100),
        _candle(1, 100, 102.5, 100, 102),    # partial at 102
        _candle(2, 102, 103, 101.5, 102.4),  # drifts, BE never touched
    ]
    card = _card(MGMT)
    card["horizon_expiry"] = "2026-08-11T03:00:00Z"
    res = resolve_card(card, candles, T0 + 5 * H)[-1]
    assert res["status"] == "expired"
    # 0.25 banked + 0.5 * (102.4-100)/4 R = 0.25 + 0.3 = 0.55
    assert res["r"] == 0.55


# ------------------------------------------------------------- schema

def test_schema_accepts_and_hashes_the_new_fields():
    card = SetupCard(
        card_id="x", created_at="2026-08-11T06:30:00Z",
        source=CardSource(brief_id="b", brief_hash="h",
                          lexicon_version="0.6", model_id="m"),
        asset="BTC", timeframe="swing", direction="long",
        entry_zone=EntryZone(min=100.0, max=100.0), invalidation=96.0,
        targets=[110.0], horizon_expiry="2026-08-14T06:30:00Z",
        confidence="mod", ruleset="swing-2.0", management=MGMT)
    from openinterests.cards.schema import canonical_hash
    assert card.ruleset == "swing-2.0"
    h1 = canonical_hash(card)
    h2 = canonical_hash(card.model_copy(update={"ruleset": "swing-2.1"}))
    assert h1 != h2  # the version is part of the prediction's identity


# ---------------------------------------------------------- the surfaces

def test_filtered_branch_renders_the_flag_and_no_entry_cap():
    from openinterests.renderers.long_form import _level_line
    lv = _read().levels[0]
    line = _level_line(lv, friction=0.1, spot=69000.0,
                       filter_note="breakout in ranging regime")
    assert ("**observation only: filtered by rule "
            "(breakout in ranging regime)**") in line
    assert "Entry cap" not in line


def test_decision_box_says_filtered_in_lexicon_words():
    from openinterests.renderers.long_form import _decision_box
    rows = _decision_box(_read(), _state(), "swing")
    text = "\n".join(rows)
    assert "filtered: breakout in ranging" in text
    # The generic flag line still opens it — one grammar, two causes.
    assert "observation only" in text


def test_execution_block_states_the_be_only_rule():
    # swing-2.2: the Execution line states the BE-only managed life with
    # the exact ruleset constants — never the retired partial promise.
    from openinterests.renderers.long_form import _execution_block
    text = "\n".join(_execution_block(_read(), "swing"))
    assert ("Execution: entry on the first 15m candle close beyond the "
            "trigger; stop to break-even (+0.1R) after a 15m candle close "
            "at +1R; without a 15m candle close at +0.5R within 48h, the "
            "trade exits.") in text
    assert "If filled: take" not in text
    # intraday (full profile) carries no management rule -> silent.
    assert "Execution: entry" not in "\n".join(_execution_block(_read(), "full"))


def test_the_management_line_is_lint_exempt():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "brief_lint", Path(__file__).resolve().parent.parent
        / "scripts" / "brief_lint.py")
    bl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bl)
    nums = bl.body_numbers(
        "If filled: take 50% off at +0.5R, stop to break-even.")
    assert nums == []


# ------------------------------------------- code-review regression guards

def test_a_sub_half_r_target_never_banks_a_partial():
    """entry 100, inv 90, target 104: partial_px 105 is BEYOND the target —
    banking it would invent a fill at a price never traded."""
    card = _card(MGMT)
    card["invalidation"], card["targets"] = 90.0, [104.0]
    candles = [
        _candle(0, 99, 100.5, 98.5, 100),
        _candle(1, 100, 104.2, 100, 104),    # target hit, 105 never traded
    ]
    res = resolve_card(card, candles, T0 + 4 * H)[-1]
    assert res["status"] == "target_hit"
    assert res["r"] == 0.4               # full size to target, no partial
    assert "partial_ts" not in res and "managed" not in res


def test_regime_flip_on_regeneration_dedupes_across_arms(tmp_path):
    """The same frozen plan must not live open in BOTH arms when the
    regime label flips between two emissions of the same day."""
    cards_p, filt_p = tmp_path / "cards.jsonl", tmp_path / "filtered.jsonl"
    n1, _ = emit_cards(_read(), "brief", "m", cards_p, NOW,
                       state=_state(), filtered_path=filt_p)          # ranging
    n2, errors = emit_cards(_read(), "brief", "m", cards_p,
                            "2026-08-11T14:00:00Z",
                            state=_state(trending=True),
                            filtered_path=filt_p)                     # trending
    assert n1 == 0 and n2 == 0
    assert not cards_p.exists()          # the twin stayed in the filtered arm
    assert sum("identical open card" in e for e in errors) == 2


def test_checkin_action_respects_the_emission_filter():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "db_ruleset", Path(__file__).resolve().parent.parent
        / "scripts" / "daily_brief.py")
    db = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(db)
    prior = {"meta": {"cadence": "swing-2x-week"},
             "levels": [{"direction": "up",
                         "trigger": {"value": 71000.0},
                         "first_target": {"value": 75260.0},
                         "invalidation": {"value": 69580.0}}]}
    # Net R:R clears 2 — only the filter can (and must) flag it.
    assert db._act_of(prior, "long", _state()) == "long (observation only)"
    assert db._act_of(prior, "long", _state(trending=True)) == "long"
    assert db._act_of(prior, "long", None) == "long"


def test_chart_caption_carries_the_filter_verdict():
    from openinterests.renderers.plan_chart import plan_caption, _positions, _filter_notes
    read = _read()
    cap = plan_caption(read, _state())
    assert "observation only (filtered)" in cap
    assert plan_caption(read) == plan_caption(read, None)  # no state: unchanged
    notes = _filter_notes(_state(), read)
    pos = _positions([("up", 71000.0, 75260.0, 69580.0, "B", 3.0)],
                     71000.0, 0.1, filter_notes=notes)
    assert pos[0]["weak"] is True        # the box renders hollow, like sub-2


def test_postmortem_tells_the_be_exit_story():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "db_ruleset2", Path(__file__).resolve().parent.parent
        / "scripts" / "daily_brief.py")
    db = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(db)
    line = db._excursion_line("invalidated", 0.62, -0.1, partial=True)
    assert "break-even" in line and "banked" in line
    assert "all the way to the stop" not in line
    # swing-2.2 BE-only: same honesty without a partial in the story.
    line22 = db._excursion_line("invalidated", 1.2, -0.1, be=True)
    assert "break-even" in line22 and "banked" not in line22
    assert "all the way to the stop" not in line22
    # The scratch tells the time story, not a direction story.
    sc = db._excursion_line("scratched", 0.3, -0.4)
    assert "time scratch" in sc or "scratch" in sc


# ================================================== swing-2.2 (BE-only, 15m)

MGMT22 = {"entry": "close_beyond", "interval": "15m", "drift_cap_px": 2.0,
          "be_r": 1.0, "be_offset_r": 0.1, "scratch_hours": 48,
          "scratch_min_r": 0.5}
Q = 900  # one 15m candle


def _card22(**over):
    card = {"card_id": "c22", "created_at": "2026-08-11T00:00:00Z",
            "horizon_expiry": "2026-08-14T00:00:00Z", "timeframe": "swing",
            "direction": "long", "entry_zone": {"min": 100.0, "max": 100.0},
            "invalidation": 96.0, "targets": [110.0], "ruleset": "swing-2.2",
            "management": dict(MGMT22)}
    card.update(over)
    return card


def _c15(i, o, h, l, c):  # noqa: E741
    return {"t": T0 + i * Q, "o": o, "h": h, "l": l, "c": c}


def test_22_a_touch_no_longer_fills_only_a_15m_close_beyond_does():
    touch_only = [_c15(0, 99.5, 100.5, 99.4, 99.8)]   # v1 would have filled
    assert resolve_card(_card22(), touch_only, T0 + 4 * Q) == []
    events = resolve_card(
        _card22(), touch_only + [_c15(1, 99.8, 101, 99.6, 100.8)], T0 + 4 * Q)
    assert events[-1]["event"] == "filled"
    # R is denominated on the ACTUAL entry close, not the trigger.
    assert events[-1]["entry_ref"] == 100.8


def test_22_a_runaway_close_beyond_the_drift_cap_kills_the_card():
    events = resolve_card(
        _card22(), [_c15(0, 99.5, 103.5, 99.4, 103.0)], T0 + 4 * Q)
    assert events[-1]["status"] == "no_fill"
    assert events[-1]["drift_cap_exceeded"] is True


def test_22_be_moves_on_a_15m_close_at_1r_own_dip_is_not_an_exit():
    candles = [
        _c15(0, 99.5, 100.2, 99.4, 100.0),    # fill at the close, entry 100
        _c15(1, 100, 102, 99.9, 101.5),
        _c15(2, 101.5, 104.5, 100.3, 104.2),  # closes >= +1R; dips to 100.3
    ]
    # The BE stop (100.4) exists only from candle 2's CLOSE: its own dip
    # to 100.3 is not an exit — the card is still open.
    events = resolve_card(_card22(), candles, T0 + 5 * Q)
    assert events[-1]["event"] == "filled"
    # The NEXT candle's touch of 100.4 is the exit: +0.1R, flagged be_exit,
    # with the unmanaged counterfactual stamped for the kill criterion.
    res = resolve_card(_card22(),
                       candles + [_c15(3, 104, 104.5, 100.3, 101.0)],
                       T0 + 6 * Q)[-1]
    assert res["status"] == "invalidated" and res["be_exit"] is True
    assert res["exit_price"] == 100.4 and res["r"] == 0.1
    assert res["managed"] is True and res.get("unmanaged_open") is True
    assert res["be_ts"] == "2026-08-11T00:45:00Z"


def test_22_be_exit_counterfactual_prices_the_wickout_cost():
    candles = [
        _c15(0, 99.5, 100.2, 99.4, 100.0),
        _c15(1, 100, 104.5, 100, 104.2),      # BE moves at this close
        _c15(2, 104, 104.5, 100.3, 101.0),    # BE exit +0.1R
        _c15(3, 101, 110.5, 101, 110.0),      # unmanaged would hit target
    ]
    res = resolve_card(_card22(), candles, T0 + 6 * Q)[-1]
    assert res["be_exit"] is True and res["r"] == 0.1
    assert res["r_unmanaged"] == 2.5          # the R the BE rule COST here


def test_22_target_after_the_be_move_keeps_the_full_run():
    candles = [
        _c15(0, 99.5, 100.2, 99.4, 100.0),
        _c15(1, 100, 104.5, 100, 104.2),      # BE moves
        _c15(2, 104.2, 110.2, 104, 109.8),    # target 110 touched
    ]
    res = resolve_card(_card22(), candles, T0 + 5 * Q)[-1]
    assert res["status"] == "target_hit" and res["r"] == 2.5
    # BE never shaped this exit: no counterfactual noise.
    assert "managed" not in res and "r_unmanaged" not in res


def test_22_stop_touch_before_be_is_the_full_loss():
    candles = [
        _c15(0, 99.5, 100.2, 99.4, 100.0),
        _c15(1, 100, 101, 95.9, 97.0),
    ]
    res = resolve_card(_card22(), candles, T0 + 4 * Q)[-1]
    assert res["status"] == "invalidated" and res["r"] == -1.0
    assert "managed" not in res


def test_22_same_candle_stop_beats_target():
    candles = [
        _c15(0, 99.5, 100.2, 99.4, 100.0),
        _c15(1, 100, 110.5, 95.5, 100),       # touches BOTH ends
    ]
    res = resolve_card(_card22(), candles, T0 + 4 * Q)[-1]
    assert res["status"] == "invalidated" and res["r"] == -1.0


def test_22_scratch_fires_at_48h_without_a_half_r_close():
    candles = [
        _c15(0, 99.5, 100.2, 99.4, 100.0),          # fill, ts T0+900
        _c15(100, 100, 101.9, 99.0, 100.2),          # meanders under +0.5R
        _c15(200, 100.2, 101.0, 99.2, 100.5),        # 48h+ after the fill
    ]
    res = resolve_card(_card22(), candles, T0 + 202 * Q)[-1]
    assert res["status"] == "scratched" and res["scratch"] is True
    assert res["exit_price"] == 100.5 and res["r"] == 0.125
    assert res["managed"] is True                    # the scratch shaped it


def test_22_a_close_after_a_data_gap_cannot_retroactively_cancel_the_scratch():
    """HL gap spans the 48h deadline; the first candle after it closes at
    +0.6R — but no close printed WITHIN 48h, so the scratch the rule owed
    still fires, at that candle's close (review 2026-08-09)."""
    candles = [
        _c15(0, 99.5, 100.2, 99.4, 100.0),           # fill at 100
        _c15(240, 100, 102.6, 99.9, 102.4),          # 60h later, +0.6R close
    ]
    res = resolve_card(_card22(), candles, T0 + 242 * Q)[-1]
    assert res["status"] == "scratched" and res["exit_price"] == 102.4


def test_22_the_scratch_story_reads_the_cards_own_rule():
    db = _db()
    line = db._excursion_line("scratched", 0.3, -0.4,
                              mgmt={"scratch_hours": 72, "interval": "15m",
                                    "scratch_min_r": 0.4})
    assert "72h" in line and "+0.4R" in line   # never a hardcoded twin


def test_22_a_half_r_close_at_the_deadline_counts_and_cancels_the_scratch():
    # Candle 192 ENDS exactly at fill+48h: its +0.5R close is a close
    # printed within the window — both live at the candle close, so the
    # scratch does not fire and the card stays open.
    candles = [
        _c15(0, 99.5, 100.2, 99.4, 100.0),           # fill ts = T0+900
        _c15(192, 100, 102.4, 99.9, 102.2),
    ]
    events = resolve_card(_card22(), candles, T0 + 202 * Q)
    assert events[-1]["event"] == "filled"           # still open, no scratch


def test_22_expiry_prices_the_mark():
    card = _card22(horizon_expiry="2026-08-13T00:00:00Z")
    candles = [
        _c15(0, 99.5, 100.2, 99.4, 100.0),
        _c15(10, 100, 102.4, 99.9, 102.2),           # +0.5R close: no scratch
    ]
    res = resolve_card(card, candles, T0 + 3 * 86400)[-1]
    assert res["status"] == "expired" and res["r"] == 0.55
    assert res["ts"] == "2026-08-13T00:00:00Z"


def test_22_resolver_fetches_15m_for_managed_cards():
    from openinterests.cards.resolver import interval_for
    assert interval_for(_card22()) == "15m"
    assert interval_for({"timeframe": "swing"}) == "1h"
    assert interval_for({"timeframe": "intraday", "management": None}) == "5m"


# ------------------------------------------------ swing-2.2 emission guards

def test_22_atr_guard_routes_a_wide_stop_to_the_witness_arm(tmp_path):
    cards_p, filt_p = tmp_path / "cards.jsonl", tmp_path / "filtered.jsonl"
    # Calm tape: tight 4h ranges -> small ATR14 -> a ~2% stop is >1.5xATR.
    n, errors = emit_cards(_read(), "brief", "m", cards_p, NOW,
                           state=_state(trending=True, candle_range=50.0),
                           filtered_path=filt_p)
    assert n == 0 and not cards_p.exists()
    events = [json.loads(l) for l in filt_p.read_text().splitlines()]
    assert len(events) == 2
    assert all("beyond 1.5x ATR14" in e["arm_reason"] for e in events)
    assert any("beyond 1.5x ATR14" in e for e in errors)


def test_22_second_active_plan_in_a_direction_routes_to_witness(tmp_path):
    cards_p, filt_p = tmp_path / "cards.jsonl", tmp_path / "filtered.jsonl"
    n1, _ = emit_cards(_read(), "brief", "m", cards_p, NOW,
                       state=_state(trending=True), filtered_path=filt_p)
    # A LATER read with different levels, same directions, old cards open.
    n2, errors = emit_cards(_read(trigger_up=71500.0, trigger_dn=66500.0),
                            "brief2", "m", cards_p, "2026-08-12T06:30:00Z",
                            state=_state(trending=True), filtered_path=filt_p)
    assert n1 == 2 and n2 == 0
    assert len([json.loads(l) for l in cards_p.read_text().splitlines()]) == 2
    events = [json.loads(l) for l in filt_p.read_text().splitlines()]
    assert {e["arm_reason"] for e in events} == {"second active plan in direction"}


def test_22_witness_reason_overrides_everything(tmp_path):
    cards_p, filt_p = tmp_path / "cards.jsonl", tmp_path / "filtered.jsonl"
    n, _ = emit_cards(_read(), "brief", "m", cards_p, NOW,
                      state=_state(trending=True), filtered_path=filt_p,
                      witness_reason="ETH witness: BTC/ETH 20d corr 0.93 > 0.85")
    assert n == 0 and not cards_p.exists()
    events = [json.loads(l) for l in filt_p.read_text().splitlines()]
    assert len(events) == 2
    assert all(e["arm_reason"].startswith("ETH witness") for e in events)


def test_22_correlation_is_day_keyed_and_needs_15_returns():
    from openinterests.cards.emit import btc_eth_corr20
    a, b = _state(trending=True), _state(trending=True)
    assert btc_eth_corr20(a, b) == 1.0            # identical walks
    anti = _state()                                # oscillation, opposite sign
    corr = btc_eth_corr20(_state(trending=True), anti)
    assert corr is not None and corr < 0.85
    short = {"series": {"candles_4h": a["series"]["candles_4h"][:60]}}
    assert btc_eth_corr20(short, b) is None        # <15 paired returns


def test_22_the_execution_line_is_lint_exempt():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "brief_lint22", Path(__file__).resolve().parent.parent
        / "scripts" / "brief_lint.py")
    bl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bl)
    nums = bl.body_numbers(
        "Execution: entry on the first 15m candle close beyond the "
        "trigger; stop to break-even (+0.1R) after a 15m candle close at "
        "+1R; without a 15m candle close at +0.5R within 48h, the trade "
        "exits.")
    assert nums == []


# --------------------------------------------- swing-2.2 re-trigger witness

def _db():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "db_ruleset3", Path(__file__).resolve().parent.parent
        / "scripts" / "daily_brief.py")
    db = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(db)
    return db


def _hl_poster(trending=True):
    def poster(url, payload):
        out = []
        for day in range(21):
            for i in range(6):
                t = (1753920000 + day * 86400 + i * 14400) * 1000
                if trending:
                    px = 60000 + (day * 6 + i) * 100
                else:
                    px = 69000 + (150 if (day * 6 + i) % 4 < 2 else -150)
                out.append({"t": t, "o": px, "h": px + 800,
                            "l": px - 800, "c": px})
        return out
    return poster


def _parent_journal(tmp_path, card_id="p1"):
    cards_p = tmp_path / "cards.jsonl"
    parent = _card22(card_id=card_id, asset="BTC", confidence="mod",
                     source={"brief_id": "b", "brief_hash": "h",
                             "lexicon_version": "0.6", "model_id": "m"},
                     status="open", context=None)
    journal_mod.append_event({"event": "emitted", "ts": NOW,
                              "card_id": card_id, "card": parent,
                              "hash": "x"}, cards_p)
    return cards_p, parent


def _journal_be_exit(cards_p, card_id="p1", **extra):
    journal_mod.append_event({"event": "resolved", "card_id": card_id,
                              "status": "invalidated", "be_exit": True,
                              "ts": "2026-08-12T10:00:00Z", **extra}, cards_p)


def test_22_be_exit_arms_one_witness_retrigger(tmp_path):
    db = _db()
    cards_p, parent = _parent_journal(tmp_path)
    filt_p = tmp_path / "filtered.jsonl"
    _journal_be_exit(cards_p)
    now = T0 + 2 * 86400  # a day before the parent's expiry
    n = db._emit_retriggers(cards_p, filt_p,
                            poster=_hl_poster(trending=True), now_ts=now)
    assert n == 1
    events = [json.loads(l) for l in filt_p.read_text().splitlines()]
    child = events[-1]
    assert child["retrigger_of"] == "p1" and child["plan_id"] == "p1"
    assert child["arm_reason"].startswith("re-trigger witness")
    assert child["card"]["card_id"] != "p1"
    assert child["card"]["entry_zone"] == parent["entry_zone"]
    assert child["card"]["horizon_expiry"] == parent["horizon_expiry"]
    # Max ONE per parent: a re-run emits nothing — and because the pass is
    # journal-derived, a run that MISSED the be_exit (crash between the
    # resolver write and this pass) heals on the next call, same code path.
    assert db._emit_retriggers(cards_p, filt_p,
                               poster=_hl_poster(True), now_ts=now) == 0


def test_22_no_retrigger_when_regime_flipped_to_ranging(tmp_path):
    db = _db()
    cards_p, _ = _parent_journal(tmp_path)
    filt_p = tmp_path / "filtered.jsonl"
    _journal_be_exit(cards_p)
    n = db._emit_retriggers(cards_p, filt_p,
                            poster=_hl_poster(trending=False),
                            now_ts=T0 + 2 * 86400)
    assert n == 0 and not filt_p.exists()


def test_22_no_retrigger_on_a_real_stop_out_or_a_dead_plan(tmp_path):
    db = _db()
    cards_p, _ = _parent_journal(tmp_path)
    filt_p = tmp_path / "filtered.jsonl"
    # A stop-out at the INVALIDATION never re-triggers (the plan was wrong).
    journal_mod.append_event({"event": "resolved", "card_id": "p1",
                              "status": "invalidated",
                              "ts": "2026-08-12T10:00:00Z"}, cards_p)
    assert db._emit_retriggers(cards_p, filt_p, poster=_hl_poster(True),
                               now_ts=T0 + 2 * 86400) == 0
    # A BE exit minutes before expiry has no candle left to re-enter on.
    cards_p2, _ = _parent_journal(tmp_path / "late", card_id="p2")
    _journal_be_exit(cards_p2, card_id="p2")
    late = int(T0 + 3 * 86400 - 600)
    assert db._emit_retriggers(cards_p2, filt_p,
                               poster=_hl_poster(True), now_ts=late) == 0
    assert not filt_p.exists()


def test_every_emitted_card_carries_its_arm_stamp(tmp_path):
    """Unstamped swing resolutions reach the R decomposition as
    `arm: unknown`, which is indistinguishable from a bug — and the
    chain's gate then refuses to read the cohort at all (3 of 12
    resolutions, 2026-08-13).

    The names are `product`/`filtered` and NOT `raw`/`selected` on
    purpose: intraday emits a RAW TWIN of every setup, so its selected
    arm is a SUBSET of its raw arm and the link is a nested contrast.
    Swing emits one card down one path — its filtered arm holds only
    refusals. Reusing the chain's names here would make a disjoint
    contrast wear a nested one's name, which is the R-01 defect class.
    """
    cards_p, filt_p = tmp_path / "cards.jsonl", tmp_path / "filtered.jsonl"
    emit_cards(_read(), "brief", "m", cards_p, NOW,
               state=_state(), filtered_path=filt_p)          # ranging
    refused = [json.loads(l) for l in filt_p.read_text().splitlines()]
    assert refused and all(e["card"]["context"]["arm"] == "filtered"
                           for e in refused)
    # The reason rides the card, not only the event: the readout slices
    # arms from the card context.
    assert all(e["card"]["context"]["arm_reason"] for e in refused)

    # A fresh pair of journals: the identical plan is already open in the
    # filtered arm above, and the dedupe spans both arms by design.
    cards_q, filt_q = tmp_path / "c2.jsonl", tmp_path / "f2.jsonl"
    emit_cards(_read(), "brief", "m", cards_q, NOW,
               state=_state(trending=True), filtered_path=filt_q)
    published = [json.loads(l) for l in cards_q.read_text().splitlines()]
    assert published and all(e["card"]["context"]["arm"] == "product"
                             for e in published)
    assert all("arm_reason" not in e["card"]["context"] for e in published)
