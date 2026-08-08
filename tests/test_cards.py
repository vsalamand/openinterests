"""Setup Card v1 — acceptance criteria (SPEC §9)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from openinterests.cards import emit, journal, report, resolver
from openinterests.cards.schema import (
    CardSource, EntryZone, SetupCard, canonical_hash, new_card_id,
)

SRC = dict(brief_id="2026-07-28T06:30Z", brief_hash="x" * 64,
           lexicon_version="0.6", model_id="claude-opus-4-8")


def _card(direction="long", entry=64000.0, inv=63400.0, targets=(65900.0,),
          timeframe="swing", created="2026-07-28T06:30:00Z",
          expiry="2026-08-02T06:30:00Z", confidence="mod"):
    return SetupCard(
        card_id=new_card_id(), created_at=created, source=CardSource(**SRC),
        asset="BTC", timeframe=timeframe, direction=direction,
        entry_zone=None if direction == "flat" else EntryZone(min=entry, max=entry),
        invalidation=None if direction == "flat" else inv,
        targets=None if direction == "flat" else list(targets),
        horizon_expiry=expiry, confidence=confidence,
    )


def _candle(t, low, high, close=None):
    return {"t": t, "o": close if close is not None else (low + high) / 2,
            "h": high, "l": low, "c": close if close is not None else (low + high) / 2}


T0 = 1785223800  # 2026-07-28T07:30Z — 1h after creation, well inside the horizon
H = 3600


# --- Criterion 1: invalid card rejected with an explicit error ---------------

def test_incoherent_levels_rejected_at_emission():
    with pytest.raises(ValueError, match="long ordering violated"):
        _card(direction="long", entry=64000, inv=65000, targets=(65900,))
    with pytest.raises(ValueError, match="short ordering violated"):
        _card(direction="short", entry=64000, inv=63000, targets=(62000,))
    with pytest.raises(ValueError, match="horizon_expiry out of bounds"):
        _card(expiry="2026-07-28T12:30:00Z")  # 6h horizon on a swing card
    with pytest.raises(ValueError, match="flat card"):
        SetupCard(card_id=new_card_id(), created_at="2026-07-28T06:30:00Z",
                  source=CardSource(**SRC), asset="BTC", timeframe="swing",
                  direction="flat", entry_zone=EntryZone(min=1, max=2),
                  invalidation=None, targets=None,
                  horizon_expiry="2026-08-02T06:30:00Z", confidence="mod")


# --- Criterion 2: invalidation + target in the SAME candle -> invalidated ----

def test_same_candle_invalidation_and_target_resolves_invalidated():
    card = _card().model_dump()
    candles = [
        _candle(T0, 63900, 64100),            # fill at the zone
        _candle(T0 + H, 63300, 66000),        # touches BOTH inv and target
    ]
    evs = resolver.resolve_card(card, candles, now_ts=T0 + 10 * H)
    final = evs[-1]
    assert final["status"] == "invalidated"
    assert final["r"] == -1.0                 # integrity: invalidated == -1R


# --- Criterion 3: flat card -> expired at horizon, R = 0 ---------------------

def test_flat_card_expires_with_zero_r():
    card = _card(direction="flat").model_dump()
    assert resolver.resolve_card(card, [], now_ts=T0) == []  # before expiry
    evs = resolver.resolve_card(card, [], now_ts=T0 + 10 * 86400)
    assert evs[-1]["status"] == "expired" and evs[-1]["r"] == 0.0


# --- Criterion 4: no_fill separated from expectancy in the report ------------

def test_no_fill_rate_reported_separately(tmp_path):
    jp = tmp_path / "cards.jsonl"
    hit, miss = _card(), _card()
    journal.emit_event(hit, "2026-07-28T06:30Z", jp)
    journal.emit_event(miss, "2026-07-28T06:30Z", jp)
    # hit: fill then clean target; miss: price never reaches the zone
    for ev in resolver.resolve_card(hit.model_dump(), [
            _candle(T0, 63900, 64100), _candle(T0 + H, 64500, 66000)],
            now_ts=T0 + 10 * H):
        journal.append_event(ev, jp)
    for ev in resolver.resolve_card(miss.model_dump(), [
            _candle(T0, 64500, 64800)], now_ts=T0 + 10 * 86400):
        journal.append_event(ev, jp)
    md = report.render_report(jp)
    assert "no_fill: 1/2 (50%)" in md and "excluded from expectancy" in md
    assert "hit rate: 1/1 (100%)" in md


# --- Criterion 5: determinism ------------------------------------------------

def test_replaying_resolver_is_deterministic():
    card = _card().model_dump()
    candles = [_candle(T0, 64200, 64600), _candle(T0 + H, 63900, 64100),
               _candle(T0 + 2 * H, 63300, 64050), _candle(T0 + 3 * H, 63000, 63500)]
    a = resolver.resolve_card(card, candles, now_ts=T0 + 10 * H)
    b = resolver.resolve_card(card, candles, now_ts=T0 + 10 * H)
    assert a == b and a[-1]["status"] == "invalidated"


def test_run_resolver_never_duplicates_events(tmp_path):
    jp = tmp_path / "cards.jsonl"
    card = _card()
    journal.emit_event(card, "2026-07-28T06:30Z", jp)
    candles = [_candle(T0, 63900, 64100), _candle(T0 + H, 64500, 66000)]

    def fetcher(coin, interval, s, e, poster=None):
        return candles

    n1 = resolver.run_resolver(jp, poster=None, now_ts=T0 + 10 * H, fetcher=fetcher)
    n2 = resolver.run_resolver(jp, poster=None, now_ts=T0 + 10 * H, fetcher=fetcher)
    assert n1 == 2 and n2 == 0  # filled + resolved once, never again
    st = journal.cards_state(journal.load_events(jp))[card.card_id]
    assert st["status"] == "target_hit"
    assert st["r"] == pytest.approx((65900 - 64000) / (64000 - 63400), abs=1e-3)


# --- Criterion 6: hash verifiable a posteriori -------------------------------

def test_emitted_hash_is_verifiable(tmp_path):
    jp = tmp_path / "cards.jsonl"
    card = _card()
    h = journal.emit_event(card, "2026-07-28T06:30Z", jp)
    assert h == canonical_hash(card)
    assert journal.verify_hash(card.card_id, jp) is True
    # tamper: rewrite the journaled card's target -> verification fails
    lines = jp.read_text().splitlines()
    ev = json.loads(lines[0])
    ev["card"]["targets"] = [70000.0]
    jp.write_text(json.dumps(ev) + "\n")
    assert journal.verify_hash(card.card_id, jp) is False


# --- Criterion 7: one-command cohort report ----------------------------------

def test_report_cli_one_command(tmp_path, capsys):
    jp = tmp_path / "cards.jsonl"
    journal.emit_event(_card(), "2026-07-28T06:30Z", jp)
    rc = report.main(["--journal", str(jp), "--sqlite"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "cohort report" in out and "BTC · swing · lexicon 0.6" in out
    assert (tmp_path / "cards.sqlite").exists()


# --- Emission from a gated read ---------------------------------------------

def test_cards_derived_from_swing_exemplar_read():
    from openinterests.read import load_read
    read = load_read(Path("exemplars/BTC-swing-2026-07-16-1228Z.read.json"))
    cards, errors = emit.cards_from_read(read, "brief text", "claude-opus-4-8")
    assert errors == []
    assert len(cards) == 2
    by_dir = {c.direction: c for c in cards}
    assert by_dir["long"].entry_zone.min == 65450
    assert by_dir["long"].invalidation == 64100
    assert by_dir["long"].targets == [66000]
    assert by_dir["short"].targets == [60300]
    assert all(c.timeframe == "swing" for c in cards)


def test_no_fill_edge_conservative_entry_ref():
    # short card: zone touched -> entry_ref is zone.min (worst bound for shorts)
    card = _card(direction="short", entry=63000.0, inv=63400.0,
                 targets=(62000.0,)).model_dump()
    candles = [_candle(T0, 62900, 63100), _candle(T0 + H, 61900, 62500)]
    evs = resolver.resolve_card(card, candles, now_ts=T0 + 10 * H)
    assert evs[0]["event"] == "filled" and evs[0]["entry_ref"] == 63000.0
    assert evs[-1]["status"] == "target_hit"
    assert evs[-1]["r"] == pytest.approx((63000 - 62000) / (63400 - 63000), abs=1e-3)


# --- Track-record line in the Telegram message --------------------------------

def test_cards_note_track_record(tmp_path):
    import importlib.util, sys
    spec = importlib.util.spec_from_file_location(
        "db_cards_note", Path("scripts/daily_brief.py"))
    db = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(db)

    jp = tmp_path / "cards.jsonl"
    assert db._cards_note(jp) == ""  # empty journal -> silent
    a, b = _card(), _card()
    journal.emit_event(a, "2026-07-28T06:30Z", jp)
    journal.emit_event(b, "2026-07-28T06:30Z", jp)
    note = db._cards_note(jp)
    assert "Cards: 2 live, none resolved yet" in note
    journal.append_event({"event": "resolved", "card_id": a.card_id,
                          "status": "target_hit", "ts": "2026-07-30T10:00:00Z",
                          "entry_ref": 64000.0, "exit_price": 65900.0,
                          "r": 3.1667}, jp)
    note = db._cards_note(jp)
    assert "Track record (last cards): target hit +3.17R." in note
    assert "1 live." in note


def test_emit_dedupes_identical_open_plan(tmp_path):
    from openinterests.read import load_read
    read = load_read(Path("exemplars/BTC-swing-2026-07-16-1228Z.read.json"))
    jp = tmp_path / "cards.jsonl"
    n1, e1 = emit.emit_cards(read, "brief", "claude-opus-4-8", jp, "2026-07-30T06:30Z")
    n2, e2 = emit.emit_cards(read, "brief again", "claude-opus-4-8", jp, "2026-07-30T07:24Z")
    assert n1 == 2 and e1 == []
    assert n2 == 0 and len(e2) == 2 and "skipped" in e2[0]


def test_grade_drives_card_confidence():
    from openinterests.read import load_read
    read = load_read(Path("exemplars/BTC-swing-2026-07-16-1228Z.read.json"))
    cards, errors = emit.cards_from_read(read, "brief text", "claude-opus-4-8")
    assert errors == []
    by_dir = {c.direction: c for c in cards}
    assert by_dir["long"].confidence == "low"    # grade C
    assert by_dir["short"].confidence == "mod"   # grade B


# --- Context snapshot at emission (added 2026-07-30) --------------------------

def _fake_state():
    # 20 full days of monotonically rising 4h closes -> regime "trending".
    candles, t = [], 0
    for d in range(20):
        px = 60000 + d * 300
        for _ in range(6):
            candles.append({"t": t, "c": px, "h": px + 100, "l": px - 100})
            t += 14400
    return {
        "structure": {"spot_usd": 64500.0},
        "series": {"candles_4h": candles},
        "perps": {"funding_8h_pct": 0.004, "funding_pctile_90d": 38.0,
                  "oi_btc": 80000.0, "oi_d24h_pct": 1.2, "oi_pctile_30d": 55.0,
                  "taker_4h": 0.97},
        "positioning": {"ls_global": 1.3, "ls_pctile_30d": 41.0},
        "options": {"iv_front_pct": 38.0, "iv_30d_pct": 42.0,
                    "gex_musd_1pct": 25.0, "flip_usd": 64200.0},
        "spot": {"cvd_24h_btc": -1200.0},
        "stablecoins": {"change_7d_z": 0.4},
    }


def test_context_snapshot_captured_and_hashed(tmp_path):
    from openinterests.read import load_read
    read = load_read(Path("exemplars/BTC-swing-2026-07-16-1228Z.read.json"))
    cards, errors = emit.cards_from_read(read, "brief", "claude-opus-4-8",
                                         state=_fake_state())
    assert errors == []
    ctx = {c.direction: c.context for c in cards}
    lc = ctx["long"]
    assert lc["spot"] == 64500.0
    assert lc["regime"] == "trending"
    assert lc["funding_pctile_90d"] == 38.0
    assert lc["ls_pctile_30d"] == 41.0
    assert lc["stablecoin_7d_z"] == 0.4
    # Long trigger 65,450 vs spot 64,500 -> +1.47% away.
    assert lc["trigger_dist_pct"] == 1.47
    # R:R at emission: (66,000-65,450)/(65,450-64,100) = 0.41 -> effective C.
    assert lc["rr_at_emit"] == 0.41
    assert lc["effective_grade"] == "C"
    # Asymmetry markers: spot 64,500 vs 20d high 65,800 / 7d low 63,800.
    assert lc["dist_20d_high_pct"] == 2.02
    assert lc["dist_7d_low_pct"] == 1.09
    # The context is part of the hashed payload (anteriority covers it) and
    # survives the journal round-trip.
    jp = tmp_path / "cards.jsonl"
    journal.emit_event(cards[0], "2026-07-30T06:30Z", jp)
    ev = json.loads(jp.read_text(encoding="utf-8").splitlines()[0])
    assert ev["card"]["context"]["regime"] == "trending"
    assert ev["hash"] == canonical_hash(cards[0])


def test_context_absent_without_state():
    from openinterests.read import load_read
    read = load_read(Path("exemplars/BTC-swing-2026-07-16-1228Z.read.json"))
    cards, errors = emit.cards_from_read(read, "brief", "claude-opus-4-8")
    assert errors == []
    assert all(c.context is None for c in cards)


# --- MFE/MAE excursion bounds on resolution (added 2026-07-30) ----------------

def test_mfe_mae_conservative_bounds_on_target_hit():
    # Long 64,000 / inv 63,400 (risk 600) / target 65,900.
    card = _card().model_dump()
    candles = [
        _candle(T0, 63900, 64200),          # fill candle: adverse only (-0.17R)
        _candle(T0 + H, 63800, 65000),      # middle: fav +1.67R / adv -0.33R
        _candle(T0 + 2 * H, 65000, 66000),  # exit: target hit; extremes NOT counted
    ]
    evs = resolver.resolve_card(card, candles, now_ts=T0 + 10 * H)
    done = evs[-1]
    assert done["status"] == "target_hit"
    assert done["r"] == pytest.approx(3.1667, abs=1e-3)
    # MFE folds in the exit price (3.17R > the middle candle's 1.67R)...
    assert done["mfe_r"] == pytest.approx(3.1667, abs=1e-3)
    # ...but NOT the exit candle's 66,000 high (would be 3.33R — unprovable).
    assert done["mfe_r"] < 3.3
    # MAE: worst of fill-candle low 63,900 and middle-candle low 63,800.
    assert done["mae_r"] == pytest.approx((63800 - 64000) / 600, abs=1e-3)


def test_mfe_mae_on_invalidation_and_same_candle_fill():
    card = _card().model_dump()
    # Fill, run +1.67R without exiting, then die at the stop: MFE must record
    # the paper profit that was on the table before the -1R.
    candles = [
        _candle(T0, 63900, 64200),
        _candle(T0 + H, 64500, 65000),
        _candle(T0 + 2 * H, 63300, 64600),  # touches inv 63,400
    ]
    done = resolver.resolve_card(card, candles, now_ts=T0 + 10 * H)[-1]
    assert done["status"] == "invalidated" and done["r"] == -1.0
    assert done["mfe_r"] == pytest.approx((65000 - 64000) / 600, abs=1e-3)
    assert done["mae_r"] == -1.0

    # Fill and target in the SAME candle: no counted candles -> both equal r.
    one = [_candle(T0, 63900, 66000)]
    done = resolver.resolve_card(card, one, now_ts=T0 + 10 * H)[-1]
    assert done["status"] == "target_hit"
    assert done["mfe_r"] == done["r"] and done["mae_r"] == done["r"]


def test_mfe_mae_flow_through_cards_state(tmp_path):
    card = _card()
    jp = tmp_path / "cards.jsonl"
    journal.emit_event(card, "2026-07-28T06:30Z", jp)
    st = journal.cards_state(journal.load_events(jp))[card.card_id]
    assert st["mfe_r"] is None and st["mae_r"] is None  # open card
    journal.append_event({"event": "resolved", "card_id": card.card_id,
                          "status": "target_hit", "ts": "2026-07-30T10:00:00Z",
                          "entry_ref": 64000.0, "exit_price": 65900.0,
                          "r": 3.1667, "mfe_r": 3.1667, "mae_r": -0.33}, jp)
    st = journal.cards_state(journal.load_events(jp))[card.card_id]
    assert st["mfe_r"] == 3.1667 and st["mae_r"] == -0.33


# --- Context/session cohort slices (auto-render when the data exists) ---------

def test_fill_session_buckets_weekends_and_us_holidays():
    assert report.fill_session("2026-07-29T04:00:00Z") == "asia"
    assert report.fill_session("2026-07-29T09:00:00Z") == "london"
    assert report.fill_session("2026-07-29T15:00:00Z") == "ny"
    assert report.fill_session("2026-07-29T22:00:00Z") == "late"
    assert report.fill_session("2026-08-01T15:00:00Z") == "weekend"   # Saturday
    assert report.fill_session("2026-11-26T15:00:00Z") == "us_holiday"  # Thanksgiving
    assert report.fill_session(None) is None


def test_cohort_report_context_slices_render_when_data_arrives(tmp_path):
    jp = tmp_path / "cards.jsonl"
    # Below SLICE_MIN: the report says the section is pending, not silent.
    a = _card()
    journal.emit_event(a, "2026-07-28T06:30Z", jp)
    journal.append_event({"event": "filled", "card_id": a.card_id,
                          "ts": "2026-07-28T09:00:00Z", "entry_ref": 64000.0}, jp)
    journal.append_event({"event": "resolved", "card_id": a.card_id,
                          "status": "target_hit", "ts": "2026-07-29T10:00:00Z",
                          "entry_ref": 64000.0, "exit_price": 65900.0,
                          "r": 3.1667, "mfe_r": 3.1667, "mae_r": -0.2}, jp)
    md = report.render_report(jp)
    assert "excursions: MFE med +3.17R" in md
    assert "context slices: pending" in md

    # At SLICE_MIN filled cards: the session slice appears on its own.
    for i in range(report.SLICE_MIN - 1):
        c = _card()
        journal.emit_event(c, "2026-07-28T06:30Z", jp)
        journal.append_event({"event": "filled", "card_id": c.card_id,
                              "ts": f"2026-07-28T{15 + (i % 2):02d}:00:00Z",
                              "entry_ref": 64000.0}, jp)
        journal.append_event({"event": "resolved", "card_id": c.card_id,
                              "status": "invalidated",
                              "ts": "2026-07-29T10:00:00Z",
                              "entry_ref": 64000.0, "exit_price": 63400.0,
                              "r": -1.0}, jp)
    md = report.render_report(jp)
    assert "fill session:" in md
    assert "ny: n=7" in md and "london: n=1" in md


def test_context_carries_observed_liq_zones():
    from openinterests.read import load_read
    read = load_read(Path("exemplars/BTC-swing-2026-07-16-1228Z.read.json"))
    state = _fake_state()
    state["liquidations_hl"] = {
        "observed": True, "long_zones": [{"px": 61300.0, "musd": 11.0}],
        "short_zones": [{"px": 68900.0, "musd": 2.6}]}
    cards, errors = emit.cards_from_read(read, "brief", "claude-opus-4-8",
                                         state=state)
    assert errors == []
    ctx = cards[0].context
    assert ctx["liq_below_px"] == 61300.0 and ctx["liq_below_musd"] == 11.0
    assert ctx["liq_above_px"] == 68900.0
    # Absent block -> fields absent (not None-noise in the hash).
    cards2, _ = emit.cards_from_read(read, "brief", "claude-opus-4-8",
                                     state=_fake_state())
    assert "liq_below_px" not in cards2[0].context


def test_context_carries_orderflow_and_whale_posture():
    from openinterests.read import load_read
    read = load_read(Path("exemplars/BTC-swing-2026-07-16-1228Z.read.json"))
    state = _fake_state()
    state["orderflow"] = {"absorption_px": 64850.0, "absorption_vol_x": 3.1,
                          "cvd_divergence": "bearish"}
    state["liquidations_hl"] = {
        "observed": True, "long_zones": [{"px": 61300.0, "musd": 11.0}],
        "short_zones": [], "whale_net_musd": -42.5}
    cards, errors = emit.cards_from_read(read, "brief", "claude-opus-4-8",
                                         state=state)
    assert errors == []
    ctx = cards[0].context
    assert ctx["absorption_px"] == 64850.0
    assert ctx["cvd_divergence"] == "bearish"
    assert "oi_flush_24h_pct" not in ctx      # detector didn't fire
    assert ctx["whale_net_musd"] == -42.5


def test_context_carries_ephemeral_axes_and_shares_history_fingerprint():
    """Capture audit 2026-08-03: skew/basis/L-S divergence/premium/ETF flow/
    depth walls are unrecoverable if not archived at emission — and card
    context + market_history must draw from ONE shared field list."""
    from openinterests.read import load_read
    read = load_read(Path("exemplars/BTC-swing-2026-07-16-1228Z.read.json"))
    state = _fake_state()
    state["options"].update({"skew_7d_pts": -2.1, "skew_30d_pts": 1.4})
    state["positioning"].update({"ls_divergence": "accounts_long_positions_short",
                                 "basis_annualized_pct": 6.2})
    state["spot"]["coinbase_premium_pct"] = -0.031
    state["etf"] = {"status": "ok", "net_musd": 210.0}
    state["orderbook"] = {
        "top_bid_wall_price": 63200.0, "top_bid_wall_btc": 420.0,
        "top_bid_wall_stable": True, "top_ask_wall_price": 66400.0,
        "top_ask_wall_btc": 150.0, "top_ask_wall_stable": False}
    cards, errors = emit.cards_from_read(read, "brief", "claude-opus-4-8",
                                         state=state)
    assert errors == []
    ctx = cards[0].context
    assert ctx["skew_7d_pts"] == -2.1 and ctx["skew_30d_pts"] == 1.4
    assert ctx["ls_divergence"] == "accounts_long_positions_short"
    assert ctx["basis_annualized_pct"] == 6.2
    assert ctx["coinbase_premium_pct"] == -0.031
    assert ctx["etf_net_musd"] == 210.0
    assert ctx["wall_bid_px"] == 63200.0 and ctx["wall_bid_btc"] == 420.0
    assert ctx["wall_ask_stable"] is False
    # Every fingerprint field rides the card verbatim — context is a
    # superset, so market_history (fingerprint + date/ts/asset) can never
    # drift from what cards capture.
    fp = emit.market_fingerprint(state)
    assert all(ctx[k] == v for k, v in fp.items())
    # Absent orderbook block -> wall fields absent (no None-noise in hash).
    cards2, _ = emit.cards_from_read(read, "brief", "claude-opus-4-8",
                                     state=_fake_state())
    assert "wall_bid_px" not in cards2[0].context


def test_dedupe_is_per_timeframe(tmp_path):
    """A swing card and an intraday card may share the exact same plan —
    two products, two cohorts; they must not dedupe each other."""
    import json as _json
    from openinterests.cards import emit as E

    class _Atom:
        def __init__(self, v):
            self.value, self.display = v, f"{v:,}"

    class _Lv:
        direction = "up"
        trigger = _Atom(64000)
        first_target = _Atom(65900)
        invalidation = _Atom(63300)
        grade = "B"
        guardrail = "a wick doesn't count"
        prose_chain = "Trigger: ..."
        distance_pct = _Atom(1.0)

    def _read(cadence):
        class _Meta:
            timestamp = "2026-08-01T13:00Z"
            asset = "BTC"
            lexicon_version = "0.6"
        _Meta.cadence = cadence
        class _R:
            meta = _Meta
            levels = [_Lv()]
        return _R

    p = tmp_path / "cards.jsonl"
    n1, e1 = E.emit_cards(_read("swing-2x-week"), "md", "m", p, "2026-08-01T13:00:00Z")
    n2, e2 = E.emit_cards(_read("intraday-pre-newyork"), "md", "m", p, "2026-08-01T13:00:10Z")
    assert n1 == 1 and n2 == 1, (e1, e2)
    rows = [_json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines()]
    tfs = sorted(r["card"]["timeframe"] for r in rows if r.get("event") == "emitted")
    assert tfs == ["intraday", "swing"]
    # Same plan, same timeframe -> still deduped.
    n3, e3 = E.emit_cards(_read("swing-2x-week"), "md", "m", p, "2026-08-01T13:00:20Z")
    assert n3 == 0 and any("identical open card" in x for x in e3)


def test_live_card_status_lines_ride_the_telegram_note(tmp_path):
    """Vincent 2026-08-02: following the open cards was hard — each Telegram
    message now carries one status line per live card of the asset."""
    import importlib.util
    from pathlib import Path as _P
    spec = importlib.util.spec_from_file_location(
        "db_live_cards", _P("scripts/daily_brief.py"))
    db = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(db)
    from openinterests.cards import journal

    jp = tmp_path / "cards.jsonl"
    a = _card()  # long 64,000 -> 65,900, inv 63,400 (helper defaults)
    journal.emit_event(a, "2026-08-02T13:00Z", jp)
    import calendar, datetime as _dt
    now = calendar.timegm(_dt.datetime(2026, 8, 1, 13, 0).timetuple())
    note = db._cards_note(jp, timeframe="swing", spot=63500.0, asset="BTC",
                          include_live=True, now_ts=now)
    # Book first, ordered by what matters; the explanatory aside is gone
    # (reader review 2026-08-06).
    assert "Live cards (they fill on touch" not in note
    # …and the block names WHERE its distances are measured from, once, the
    # way the agent book does since B-14 came back on its second surface.
    # " to entry" named the destination and left the reference implicit,
    # which is the same defect wearing the other half of the sentence.
    assert "<b>WAITING</b> · % from spot" in note
    assert "▲ LONG 64,000 · swing" in note
    assert "+0.8%" in note and "to entry" not in note
    # `TP`/`SL` on the TRADING layer: BTC at six figures put the worded
    # row over the phone column with ordinary values, and the words were
    # the eight columns. The brief and its caption keep "target/stop".
    assert "TP 65,900 · SL 63,400" in note
    # ONE FORM ON EVERY SURFACE. This is the no-agent-bot fallback of the
    # agent book, so it renders the same three facts the same way: the
    # ratio as the gain the card is going for, the countdown as an expiry
    # and not an age, the distance never rounded to zero (A-22/A-23/A-25).
    import re as _re
    assert _re.search(r"⏳\d+[hd]", note), note
    assert "→ +3.2R" in note, note
    # And the same phone column its twin is held to — surface 5b had no
    # width test at all, which is how it drifted four forms behind.
    six = _card(entry=104000.0, inv=103000.0, targets=(107000.0,))
    journal.emit_event(six, "2026-08-02T13:00Z", jp)
    wide = db._cards_note(jp, timeframe="swing", spot=103500.0, asset="BTC",
                          include_live=True, now_ts=now)
    import unicodedata as _u
    for line in wide.splitlines():
        if line.startswith("Cards:"):        # the record footer wraps
            continue
        import html as _h
        cols = sum(2 if _u.east_asian_width(ch) in ("W", "F")
                   or ch in "⌛⏳⚠❌✅" else 1
                   for ch in _h.unescape(_re.sub(r"<[^>]+>", "", line)))
        assert cols <= 44, (cols, line)
    # The renderer-facing variant (include_live=False) stays single-line.
    md_note = db._cards_note(jp, timeframe="swing")
    assert "Live cards:" not in md_note


def test_resolver_events_out_collects_new_events(tmp_path):
    jp = tmp_path / "cards.jsonl"
    card = _card()  # long 64,000 / TP 65,900 / SL 63,400
    journal.emit_event(card, "2026-07-28T06:30Z", jp)
    candles = [_candle(T0, 63900, 64100), _candle(T0 + 3600, 65000, 66200)]
    got: list = []
    n = resolver.run_resolver(jp, poster=None, now_ts=T0 + 10 * 3600,
                              fetcher=lambda *a, **k: candles, events_out=got)
    assert n == len(got) == 2                     # filled + resolved
    assert {ev["event"] for ev in got} == {"filled", "resolved"}
    # Second pass: nothing new, collector stays empty.
    got2: list = []
    assert resolver.run_resolver(jp, poster=None, now_ts=T0 + 10 * 3600,
                                 fetcher=lambda *a, **k: candles,
                                 events_out=got2) == 0
    assert got2 == []


def test_resolution_postmortem_reaches_the_asset_bot(tmp_path):
    """UX v2 2026-08-02: resolutions send a 3-line post-mortem (outcome,
    excursion story, what the market did after); fills are silent."""
    import importlib.util
    from pathlib import Path as _P
    spec = importlib.util.spec_from_file_location(
        "db_notify", _P("scripts/daily_brief.py"))
    db = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(db)

    jp = tmp_path / "cards.jsonl"
    card = _card()
    journal.emit_event(card, "2026-07-28T06:30Z", jp)
    events = [
        {"event": "filled", "card_id": card.card_id, "ts": "2026-08-02T15:00:00Z"},
        {"event": "resolved", "card_id": card.card_id, "status": "invalidated",
         "r": -1.0, "mfe_r": 0.09, "mae_r": -1.0,
         "exit_price": 63400.0, "ts": "2026-08-02T18:00:00Z"},
    ]
    sends = []
    env = {"TELEGRAM_BOT_TOKEN": "tok", "TELEGRAM_CHAT_ID": "42",
           "OI_TG_TOKEN_BTC": "btc-tok", "OI_TG_CHAT_BTC": "99"}
    fake_poster_calls = []

    def fake_poster(url, body, **kw):
        fake_poster_calls.append(url)
        # HL candleSnapshot shape: last close 64,000 = +0.9% since exit
        return [{"t": 0, "o": "63400", "h": "64100", "l": "63300", "c": "64000"}]

    db._notify_card_events(events, jp, env,
                           lambda t, c, txt: sends.append((t, c, txt)),
                           poster=fake_poster, now_ts=1785780000)
    assert len(sends) == 1
    tok, chat, txt = sends[0]
    assert (tok, chat) == ("btc-tok", "99")       # the BTC bot, not default
    assert "entry filled" not in txt              # fills are silent now
    assert "❌ Card LONG 64,000 [swing] — SL hit · -1.00R." in txt
    assert "Never advanced (MFE +0.09R)" in txt   # excursion story
    assert "Since the exit: up 0.9% to 64,000." in txt
    # Excursion phrasing branches.
    assert "reversing all the way" in db._excursion_line("invalidated", 0.61, -1.0)
    assert "Clean run" in db._excursion_line("target_hit", 3.0, -0.2)
    assert "deep pullback" in db._excursion_line("target_hit", 3.0, -0.8)
    assert "ran out of time" in db._excursion_line("expired", 0.4, -0.3)
    # A crashing sender never raises out.
    db._notify_card_events(events, jp, env,
                           lambda t, c, txt: (_ for _ in ()).throw(OSError()))


def test_setup_type_classification():
    from openinterests.cards.emit import _setup_type

    class _Lv2:
        def __init__(self, direction, trig):
            self.direction = direction

            class _A:
                value = trig
            self.trigger = _A()

    state = {"structure": {"spot_usd": 64000.0,
                           "vp_week": {"vah": 65400.0, "val": 63400.0}}}
    assert _setup_type(state, _Lv2("up", 63400.0)) == "reclaim"    # VAL from below
    assert _setup_type(state, _Lv2("up", 65400.0)) == "breakout"   # leaves value up
    assert _setup_type(state, _Lv2("down", 65400.0)) == "reclaim"  # VAH from above
    assert _setup_type(state, _Lv2("down", 63400.0)) == "breakout" # leaves value down
    assert _setup_type(state, _Lv2("down", 62877.0)) == "breakout" # below the VAL
    assert _setup_type(state, _Lv2("up", 64100.0)) == "structural" # mid-value shelf
    assert _setup_type({}, _Lv2("up", 64100.0)) is None            # no value area


def test_shadow_control_cards_geometry_and_dedupe(tmp_path):
    """docs/SHADOW-CARDS.md: mechanical 2R control pair, separate journal,
    same-day dedupe, silent resolver compatibility."""
    from openinterests.cards import shadow

    state = {"levels": {"bull_trigger_usd": 63500.0, "bear_trigger_usd": 62877.0},
             "structure": {"spot_usd": 63129.0,
                           "vp_week": {"vah": 64900.0, "val": 63400.0}}}
    sp = tmp_path / "shadow_cards.jsonl"
    n = shadow.emit_control_cards(state, asset="BTC", timeframe="intraday",
                                  now_iso="2026-08-02T13:00Z",
                                  lexicon_version="0.6", shadow_path=sp)
    assert n == 2
    rows = [__import__("json").loads(ln) for ln in
            sp.read_text(encoding="utf-8").splitlines()]
    longs = [r["card"] for r in rows if r["card"]["direction"] == "long"]
    shorts = [r["card"] for r in rows if r["card"]["direction"] == "short"]
    # Mechanical 2R: risk = zone width (623), target = entry ± 2*risk.
    assert longs[0]["entry_zone"]["min"] == 63500.0
    assert longs[0]["invalidation"] == 62877.0
    assert longs[0]["targets"] == [64746.0]
    assert shorts[0]["targets"] == [61631.0]
    assert all(r["card"]["source"]["model_id"] == "control-2R" for r in rows)
    assert all(r["card"]["context"] is not None for r in rows)
    # Same-day re-emission (regen) dedupes to zero.
    assert shadow.emit_control_cards(state, asset="BTC", timeframe="intraday",
                                     now_iso="2026-08-02T14:00Z",
                                     lexicon_version="0.6", shadow_path=sp) == 0
    # The standard resolver runs on the shadow journal unchanged.
    candles = [_candle(1785675600, 63000, 63600)]  # touches the long entry
    n_ev = resolver.run_resolver(sp, poster=None, now_ts=1785675600 + 3600,
                                 fetcher=lambda *a, **k: candles)
    assert n_ev >= 1


def test_shadow_skips_without_trigger_geometry(tmp_path):
    from openinterests.cards import shadow
    sp = tmp_path / "s.jsonl"
    assert shadow.emit_control_cards({}, asset="BTC", timeframe="swing",
                                     now_iso="2026-08-02T13:00Z",
                                     lexicon_version="0.6", shadow_path=sp) == 0
    assert not sp.exists()


# --- Audit 2026-08-03: resolver data-gap guards + hash backward compat --------

def test_resolver_defers_on_empty_candle_window(tmp_path):
    """A 200 with zero candles is a data gap, not evidence: the card must
    stay open (retried next run), never resolve no_fill."""
    jp = tmp_path / "cards.jsonl"
    journal.emit_event(_card(), "2026-07-28T06:30Z", jp)
    n = resolver.run_resolver(
        jp, now_ts=T0 + 10 * 24 * 3600,  # far past expiry
        fetcher=lambda *a, **k: [])
    assert n == 0
    st = list(journal.cards_state(journal.load_events(jp)).values())[0]
    assert st["status"] == "open"


def test_resolver_never_rewrites_filled_to_no_fill(tmp_path):
    """A journaled fill is proof; a later fetch that misses the fill candle
    must not contradict it with a terminal no_fill."""
    card = _card()
    jp = tmp_path / "cards.jsonl"
    journal.emit_event(card, "2026-07-28T06:30Z", jp)
    journal.append_event({"event": "filled", "card_id": card.card_id,
                          "ts": "2026-07-28T09:00:00Z", "entry_ref": 64000.0}, jp)
    # Candles present but never touching the 64,000 entry: recomputed state
    # says "never filled" — the journal knows better.
    far = [_candle(T0 + i * H, 66000, 66500) for i in range(3)]
    n = resolver.run_resolver(jp, now_ts=T0 + 10 * 24 * 3600,
                              fetcher=lambda *a, **k: far)
    st = journal.cards_state(journal.load_events(jp))[card.card_id]
    assert st["status"] == "filled"  # still awaiting a trustworthy window
    assert n == 0


def test_verify_hash_survives_schema_growth(tmp_path):
    """Rows journaled before a SetupCard field existed must still verify:
    the stored dict is what was hashed, not a model round-trip (which would
    inject the new field and flag every old card as tampered)."""
    import hashlib as _hl
    jp = tmp_path / "cards.jsonl"
    old = _card().model_dump()
    old.pop("context")  # simulate a pre-2026-07-30 emission (no context field)
    payload = json.dumps(old, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False)
    journal.append_event({"event": "emitted", "ts": old["created_at"],
                          "card_id": old["card_id"], "card": old,
                          "hash": _hl.sha256(payload.encode()).hexdigest()}, jp)
    assert journal.verify_hash(old["card_id"], jp) is True


def test_created_at_snaps_to_emission_clock_on_drift():
    """read.meta.timestamp is LLM-emitted: a model echoing the exemplar's
    date would mint a backdated, hash-stamped 'prediction'. Beyond 2h of
    drift the journal clock wins."""
    from openinterests.read import load_read
    read = load_read(Path("exemplars/BTC-swing-2026-07-16-1228Z.read.json"))
    # Exemplar timestamp is 2026-07-16; emission clock says 2026-07-30.
    cards, errors = emit.cards_from_read(read, "brief", "claude-opus-4-8",
                                         now_iso="2026-07-30T06:30:00Z")
    assert errors == []
    assert all(c.created_at == "2026-07-30T06:30:00Z" for c in cards)
    # Within 2h: the read timestamp stands (normal operation unchanged).
    cards2, _ = emit.cards_from_read(read, "brief", "claude-opus-4-8",
                                     now_iso="2026-07-16T12:40:00Z")
    assert all(c.created_at == "2026-07-16T12:28:00Z" for c in cards2)
