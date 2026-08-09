"""Ruleset swing-2.0: version stamps, emission filter, managed resolution.

The pre-registration is docs/RULESET.md; these tests are its guards.
"""
import json
from pathlib import Path

from openinterests.cards import journal as journal_mod
from openinterests.cards.emit import emit_cards
from openinterests.cards.resolver import resolve_card
from openinterests.cards.ruleset import (
    RULESET, emission_filter_reason, management_for,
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


def _state(spot=69000.0, vah=71000.0, val=67000.0, trending=False):
    """State whose 4h series yields a deterministic Kaufman regime: a
    monotone walk reads trending, a flat oscillation reads ranging."""
    candles = []
    for day in range(21):
        for i in range(6):
            t = 1753920000 + day * 86400 + i * 14400  # midnight-aligned
            if trending:
                px = 60000 + (day * 6 + i) * 100
            else:
                px = 69000 + (150 if (day * 6 + i) % 4 < 2 else -150)
            candles.append({"t": t, "o": px, "h": px + 50, "l": px - 50, "c": px})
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
    assert RULESET == {"swing": "swing-2.1", "intraday": "intraday-1.0"}
    # swing-2.1: management SUSPENDED pre-launch (2026-08-10) — the 2.0
    # entry survives only as changelog; the ACTIVE swing version has none.
    assert management_for(RULESET["swing"]) is None
    assert management_for("swing-2.0") == MGMT
    assert management_for("intraday-1.0") is None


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
        assert e["card"]["ruleset"] == "swing-2.1"
        assert e["card"]["management"] is None   # suspended pre-launch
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


def test_execution_block_stays_silent_while_management_is_suspended():
    # swing-2.1: no management rule -> no management line, no stale promise.
    from openinterests.renderers.long_form import _execution_block
    for profile in ("swing", "full"):
        assert "If filled" not in "\n".join(_execution_block(_read(), profile))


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
