"""The real-data smoke — the only check that does not drive fakes.

Its INVARIANTS are testable here with synthetic broken states; what cannot
be tested here is the data itself, which is the whole point of running it
on the VPS against the live market.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("smoke", REPO / "deploy" / "smoke.py")
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)


def _run(state):
    smoke.fails.clear()
    smoke.checked = 0
    smoke.state_invariants(state, "BTC")
    return list(smoke.fails)


def test_a_clean_state_passes_every_invariant():
    assert _run({
        "structure": {"spot_usd": 64000.0,
                      "vp_session": {"val": 63800.0, "vah": 64200.0}},
        "orderbook": {"bid_walls": [{"price": 63900.0}],
                      "ask_walls": [{"price": 64100.0}]},
        "liquidations_hl": {"long_zones": [{"px": 61000.0}]},
        "macro": {"events": "Aug 07 12:30 UTC Claims", "next_event_ts": 1},
    }) == []


def test_the_shapes_that_reached_the_reader_through_a_green_suite():
    """Each of these shipped: a price on both sides of the book, a session
    value area with no width, a liquidation zone 70% away, a populated
    calendar with no structured next event."""
    broken = _run({
        "structure": {"spot_usd": 64000.0,
                      "vp_session": {"val": 64000.0, "vah": 64000.0}},
        "orderbook": {"bid_walls": [{"price": 64000.0}],
                      "ask_walls": [{"price": 64000.0}]},
        "liquidations_hl": {"long_zones": [{"px": 19686.0}]},
        "macro": {"events": "Aug 07 12:30 UTC Claims"},
    })
    assert len(broken) == 4, broken


def test_a_wall_the_appendix_cannot_show_is_a_finding():
    """The table carries three per side; a fourth the prose could cite
    would be unverifiable — the shape that made a real number read as
    invented."""
    fails = _run({
        "structure": {"spot_usd": 64000.0},
        "orderbook": {"ask_walls": [{"price": 64100.0 + i} for i in range(4)]},
    })
    assert any("beyond the three" in f for f in fails), fails


def test_a_missing_spot_stops_the_run_rather_than_cascading():
    fails = _run({"structure": {}})
    assert fails == ["BTC: spot present"]


# ------------------------------------------------- the intraday lab

def _lab(tmp_path, monkeypatch, *, cards=None, pool=True, caches=None,
         now=1_786_500_000):
    """Drive `lab_invariants` against a synthetic data directory.

    The invariants are testable here; what is NOT testable here is the
    live tape, which is exactly why this runs on the VPS every morning.
    """
    import json
    (tmp_path / "data").mkdir(exist_ok=True)
    from openinterests.intraday.instruments import slug
    for asset, rows in (caches or {}).items():
        # Écrit LÀ OÙ LE SCAN ÉCRIT (slug du `:` HIP-3) — un helper qui
        # recompose le chemin à la main masquerait le défaut jumeau que
        # le smoke vient de payer trois jours.
        (tmp_path / "data" / f"scan_5m_{slug(asset)}.jsonl").write_text(
            "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    (tmp_path / "data" / "filtered_cards.jsonl").write_text(
        "\n".join(json.dumps(c) for c in (cards or [])) + "\n"
        if cards else "", encoding="utf-8")
    if pool:
        (tmp_path / "data" / "idea_pool.jsonl").write_text(
            json.dumps({"id": "x", "captured": "2026-08-13"}) + "\n",
            encoding="utf-8")
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "scan_for_smoke", REPO / "scripts" / "intraday_scan.py")
    scan = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scan)
    monkeypatch.setattr(scan, "ASSETS", tuple(caches or {"BTC": []}))
    smoke.fails.clear()
    smoke.checked = 0
    try:
        smoke.lab_invariants(now, data_dir=tmp_path / "data", scan=scan)
    except Exception as e:  # noqa: BLE001
        smoke.fails.append(f"crashed: {type(e).__name__}: {e}")
    return list(smoke.fails)


def _card(ruleset="intraday-2.6", ctx=None, created="2026-08-11T12:00:00Z"):
    # `now` in `_lab` is 2026-08-12 (a Wednesday), so the default
    # `created` sits on the last scan weekday and reads as a live lab.
    return {"event": "emitted",
            "card": {"card_id": "a", "asset": "BTC", "ruleset": ruleset,
                     "created_at": created,
                     "context": ctx if ctx is not None else
                     {"arm": "raw", "family": "t3_capitulation",
                      "strict": True, "aperture": 0.3}}}


def test_a_missing_instrument_cache_is_a_failure(tmp_path, monkeypatch):
    """The HYPE defect. A missing file looks like nothing at all, which
    is exactly why it survived a fully green suite for two days — the
    instrument was declared and never fetched."""
    fails = _lab(tmp_path, monkeypatch, cards=[_card()], caches={})
    assert any("5m cache" in f for f in fails)


def test_a_stale_cache_is_a_failure(tmp_path, monkeypatch):
    """The scan fires every five minutes, so ninety minutes of silence
    is eighteen missed passes and cannot be a blip."""
    now = 1_786_500_000
    old = [{"t": now - 3 * 3600, "o": 1, "h": 1, "l": 1, "c": 1, "v": 1}]
    fails = _lab(tmp_path, monkeypatch, cards=[_card()],
                 caches={"BTC": old}, now=now)
    assert any("fresh" in f for f in fails)


def test_a_card_missing_a_sliced_field_is_a_failure(tmp_path, monkeypatch):
    """Not cosmetic: the R chain, the selection census and the
    aperture's response curve each go blind on exactly one of these —
    silently, while still printing a number."""
    fails = _lab(tmp_path, monkeypatch,
                 cards=[_card(ctx={"arm": "raw", "family": "t3"})],
                 caches={})
    assert any("sliced field" in f for f in fails)


def test_the_null_arm_is_exempt_from_the_scoring_fields(tmp_path, monkeypatch):
    """The null arm is a deterministic entry — it is never scored, so
    demanding a selection field of it would fail every single day and
    train everyone to ignore the smoke."""
    fails = _lab(tmp_path, monkeypatch,
                 cards=[_card(ctx={"arm": "null", "family": "null"})],
                 caches={})
    assert not any("sliced field" in f for f in fails)


def test_a_weekend_of_swing_cards_is_not_a_dead_lab(tmp_path, monkeypatch):
    """The guard's own first false positive (2026-08-16, a Sunday): the
    scan is weekday-only, so by Sunday the shared journal's tail was all
    swing cards and `emitted[-10:]` held zero lab cards — the guard read
    a closed weekend as a dead lab. The window must be the lab's own
    tail, and freshness must be measured against the last scan WEEKDAY."""
    sunday = 1_786_858_200                        # 2026-08-16T05:30Z
    cards = [_card(created="2026-08-14T15:00:00Z")]      # Friday
    cards += [_card(ruleset="swing-2.3", ctx={"arm": "filtered"})
              for _ in range(12)]                 # weekend swing tail
    fails = _lab(tmp_path, monkeypatch, cards=cards, caches={}, now=sunday)
    assert not any("intraday-2.x emission" in f for f in fails)
    assert not any("sliced field" in f for f in fails)


def test_a_lab_silent_across_a_scan_day_is_a_failure(tmp_path, monkeypatch):
    """The invariant the window fix must not lose: the null arm emits
    every weekday by construction, so a newest lab card OLDER than the
    last scan weekday means a full scan day produced nothing."""
    fails = _lab(tmp_path, monkeypatch,
                 cards=[_card(created="2026-08-10T12:00:00Z")],  # Monday
                 caches={})                       # now = Wednesday 08-12
    assert any("intraday-2.x emission" in f for f in fails)


def test_the_sliced_field_window_is_the_labs_own_tail(tmp_path, monkeypatch):
    """A dozen swing cards after a defective lab card must not push it
    out of the check's window — filter first, then window."""
    cards = [_card(ctx={"arm": "raw", "family": "t3"})]  # missing fields
    cards += [_card(ruleset="swing-2.3", ctx={"arm": "filtered"})
              for _ in range(12)]
    fails = _lab(tmp_path, monkeypatch, cards=cards, caches={})
    assert any("sliced field" in f for f in fails)


def test_a_hip3_assets_cache_is_found_under_the_scans_own_name(
        tmp_path, monkeypatch):
    """Le faux « perte amont » du 2026-08-16 : le scan écrit
    `scan_5m_xyz-SP500.jsonl` (slug du `:`), le smoke cherchait
    `scan_5m_xyz:SP500.jsonl` et a lu « absent » trois jours de suite
    des caches bien vivants. Le chemin vient du scan, jamais recomposé."""
    now = 1_786_500_000                               # Wednesday 02:00Z
    fresh = [{"t": now - 120, "o": 1, "h": 1, "l": 1, "c": 1, "v": 1}]
    fails = _lab(tmp_path, monkeypatch, cards=[_card()],
                 caches={"xyz:SP500": fresh}, now=now)
    assert not any("5m cache" in f for f in fails)
    assert not any("fresh" in f for f in fails)


def test_an_absent_idea_pool_is_a_failure(tmp_path, monkeypatch):
    """The file IS the effect — the runner calling the harvest is not
    (finding R-10)."""
    fails = _lab(tmp_path, monkeypatch, cards=[_card()], pool=False)
    assert any("idea pool" in f for f in fails)


def test_after_the_weekend_stratum_a_mute_saturday_is_a_dead_lab(
        tmp_path, monkeypatch):
    """La bascule du 2026-08-23 (ruleset intraday-2.8-weekend) : le bras
    null émet AUSSI le samedi et le dimanche à partir du premier
    week-end couvert (WEEKEND_LAB_SINCE). Un dimanche matin dont la
    carte la plus récente date du vendredi signifie un samedi de scan
    entier sans une seule émission — une panne, plus jamais le
    calendrier. L'ancien recul par-dessus le week-end aurait couvert ce
    samedi mort avec le vendredi : vert par absence."""
    sunday = 1_788_067_800                        # 2026-08-30T05:30Z
    fails = _lab(tmp_path, monkeypatch,
                 cards=[_card(created="2026-08-28T15:00:00Z")],  # Friday
                 caches={}, now=sunday)
    assert any("intraday-2.x emission" in f for f in fails), fails


def test_before_the_stratum_weekends_still_step_back_to_friday(
        tmp_path, monkeypatch):
    """La transition est datée : les week-ends ANTÉRIEURS à
    WEEKEND_LAB_SINCE restent des jours sans scan — exiger d'eux une
    émission accuserait tout l'historique d'une panne qui n'a jamais
    existé (le test du dimanche 2026-08-16 ci-dessus épingle déjà le cas
    vivant ; celui-ci épingle que la BASCULE ne le casse pas)."""
    sunday_before = 1_786_858_200                 # 2026-08-16T05:30Z
    fails = _lab(tmp_path, monkeypatch,
                 cards=[_card(created="2026-08-14T15:00:00Z")],  # Friday
                 caches={}, now=sunday_before)
    assert not any("intraday-2.x emission" in f for f in fails), fails


def test_after_the_stratum_a_stale_saturday_cache_is_a_failure(
        tmp_path, monkeypatch):
    """La fraîcheur du cache se juge 7 jours sur 7 depuis la strate
    week-end : un scan mort le samedi ne doit plus attendre le lundi
    pour se voir — c'est la classe « vert par absence » que le smoke
    existe pour fermer, et le week-end en était l'angle mort."""
    saturday = 1_788_004_800                      # 2026-08-29T12:00Z
    old = [{"t": saturday - 3 * 3600, "o": 1, "h": 1, "l": 1, "c": 1,
            "v": 1}]
    fails = _lab(tmp_path, monkeypatch, cards=[_card()],
                 caches={"BTC": old}, now=saturday)
    assert any("fresh" in f for f in fails), fails
