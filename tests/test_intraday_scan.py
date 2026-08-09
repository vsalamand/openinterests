"""Intraday-2.1 detection runner (docs/INTRADAY-2.1-LAUNCH.md guards).

The scan is the LIVE half of the gate: same detectors, same context
builders, same walk. What is asserted here is the wiring the gate could
not test — card emission, dedupe, the staleness SLA, at-signal
resolution, and the scope guard that keeps the scan away from other
rulesets' cards.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from openinterests.cards import journal as journal_mod
from openinterests.intraday import session as S

D = 1786406400  # 2026-08-11T00:00Z, Tuesday
REPO = Path(__file__).resolve().parent.parent


def _scan(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "intraday_scan", REPO / "scripts" / "intraday_scan.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(mod, "ASSETS", ("BTC",))
    return mod


def _seed_cache(tmp_path, days=20, red_at=None):
    """A flat 5m history ending 'today' (day D); optionally one red
    candle near the 08:00 funding event."""
    rows = []
    for d in range(days, -1, -1):
        day = D - d * S.DAY_S
        for m in range(0, 1260, 5):
            t = day + m * 60
            px = 70000.0
            row = {"t": t, "o": px, "h": px + 20, "l": px - 20, "c": px,
                   "v": 10.0, "tb": 5.0}
            if red_at is not None and t == red_at:
                row = {"t": t, "o": px, "h": px + 20, "l": px - 60,
                       "c": px - 50, "v": 12.0, "tb": 3.0}
            rows.append(row)
    (tmp_path / "scan_5m_BTC.jsonl").write_text(
        "\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n",
        encoding="utf-8")


def _seed_funding(tmp_path, rate=0.0009):
    """95 days of tiny rates, then today's 08:00 event at an extreme."""
    rows = []
    for d in range(95, 0, -1):
        for ev in (0, 8 * 3600, 16 * 3600):
            rows.append({"t": D - d * S.DAY_S + ev, "fr": 0.0001})
    rows.append({"t": D + 8 * 3600, "fr": rate})
    (tmp_path / "binance_funding.jsonl").write_text(
        "\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n",
        encoding="utf-8")


def test_the_window_guard_is_the_registered_clock(tmp_path, monkeypatch):
    scan = _scan(tmp_path, monkeypatch)
    assert scan.in_window(D + 8 * 3600)            # Tuesday 08:00
    assert scan.in_window(D + 20 * 3600 + 3300)    # 20:55
    assert not scan.in_window(D + 22 * 3600)       # 22:00: closed
    assert scan.in_window(D + S.DAY_S - 600)       # 23:50 pre-funding
    assert not scan.in_window(D + 5 * S.DAY_S)     # Sunday
    assert scan.in_window(D + 6 * S.DAY_S - 600)   # Sun 23:50 -> Monday 00:00


def test_a_funding_extreme_journals_witness_only_while_demoted(tmp_path,
                                                                monkeypatch):
    """2026-08-09, Vincent: the funding candidate is DEMOTED — the
    candidate slot stays empty until the selection-first proposal;
    everything journals as witness, nothing posts."""
    scan = _scan(tmp_path, monkeypatch)
    ev = D + 8 * 3600
    _seed_cache(tmp_path, red_at=ev + 300)
    _seed_funding(tmp_path)
    sent = []
    now = ev + 300 + 300 + 30   # 30s after the signal close: inside SLA
    summary = scan.scan_once(
        now, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl",
        send=sent.append, candle_fetcher=lambda *a, **k: [],
        funding_fetcher=lambda *a, **k: [],
        perp_fetcher=lambda *a, **k: [], oi_fetcher=lambda *a, **k: [],
        ls_fetcher=lambda *a, **k: [], smart_getter=lambda *a, **k: [],
        smart_poster=lambda *a, **k: {}, out=lambda *_: None)
    assert summary["cards"] == 0 and summary["witness"] >= 1
    assert not (tmp_path / "cards.jsonl").exists()   # nothing published
    assert sent == []                                # no Telegram either
    events = journal_mod.load_events(tmp_path / "filtered.jsonl")
    demoted = [e for e in events
               if (e.get("arm_reason") or "").endswith("funding@95 (demoted)")]
    card = demoted[0]["card"]
    assert card["ruleset"] == "intraday-2.1"
    assert card["management"] == {"entry": "at_signal", "interval": "5m"}
    assert card["direction"] == "short"        # positive funding = fade short
    assert card["source"]["model_id"] == "detector-2.1"  # no LLM anywhere
    # Second pass, same day: the one-per-family-per-direction cap holds.
    n_before = len(journal_mod.load_events(tmp_path / "filtered.jsonl"))
    scan.scan_once(
        now + 300, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl",
        send=sent.append, candle_fetcher=lambda *a, **k: [],
        funding_fetcher=lambda *a, **k: [],
        perp_fetcher=lambda *a, **k: [], oi_fetcher=lambda *a, **k: [],
        ls_fetcher=lambda *a, **k: [], smart_getter=lambda *a, **k: [],
        smart_poster=lambda *a, **k: {}, out=lambda *_: None)
    events2 = journal_mod.load_events(tmp_path / "filtered.jsonl")
    demoted2 = [e for e in events2
                if (e.get("arm_reason") or "").endswith("funding@95 (demoted)")]
    assert len(demoted2) == len(demoted)


def test_no_candidate_is_ever_emitted_while_the_slot_is_empty(tmp_path,
                                                              monkeypatch):
    """Even a perfectly fresh extreme emits nothing to the product
    journal while the candidate slot is empty (the SLA downgrade path
    stays in place for the day a candidate returns)."""
    scan = _scan(tmp_path, monkeypatch)
    ev = D + 8 * 3600
    _seed_cache(tmp_path, red_at=ev + 300)
    _seed_funding(tmp_path)
    late = ev + 300 + 300 + 300   # would have blown the SLA too
    summary = scan.scan_once(
        late, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl",
        send=None, candle_fetcher=lambda *a, **k: [],
        funding_fetcher=lambda *a, **k: [],
        perp_fetcher=lambda *a, **k: [], oi_fetcher=lambda *a, **k: [],
        ls_fetcher=lambda *a, **k: [], smart_getter=lambda *a, **k: [],
        smart_poster=lambda *a, **k: {}, out=lambda *_: None)
    assert summary["cards"] == 0
    assert not (tmp_path / "cards.jsonl").exists()


def test_at_signal_cards_resolve_on_the_local_binance_cache(tmp_path,
                                                            monkeypatch):
    scan = _scan(tmp_path, monkeypatch)
    ev = D + 8 * 3600
    _seed_cache(tmp_path, red_at=ev + 300)
    _seed_funding(tmp_path)
    now = ev + 300 + 300 + 30
    scan.scan_once(now, cards_path=tmp_path / "cards.jsonl",
                   filtered_path=tmp_path / "filtered.jsonl", send=None,
                   candle_fetcher=lambda *a, **k: [],
                   funding_fetcher=lambda *a, **k: [],
        perp_fetcher=lambda *a, **k: [], oi_fetcher=lambda *a, **k: [],
        ls_fetcher=lambda *a, **k: [], smart_getter=lambda *a, **k: [],
        smart_poster=lambda *a, **k: {}, out=lambda *_: None)
    # Overwrite the cache tail: price runs to the target after the signal.
    card = journal_mod.load_events(tmp_path / "filtered.jsonl")[0]["card"]
    target = card["targets"][0]
    rows = [json.loads(ln) for ln in
            (tmp_path / "scan_5m_BTC.jsonl").read_text().splitlines()]
    for r in rows:
        if r["t"] > ev - 300:
            r.update(o=target + 30, h=target + 40, l=target - 10,
                     c=target + 20)
    (tmp_path / "scan_5m_BTC.jsonl").write_text(
        "\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n",
        encoding="utf-8")
    sent = []
    summary = scan.scan_once(
        ev + 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=sent.append,
        candle_fetcher=lambda *a, **k: [],
        funding_fetcher=lambda *a, **k: [],
        perp_fetcher=lambda *a, **k: [], oi_fetcher=lambda *a, **k: [],
        ls_fetcher=lambda *a, **k: [], smart_getter=lambda *a, **k: [],
        smart_poster=lambda *a, **k: {}, out=lambda *_: None)
    assert summary["resolved"] >= 1
    states = journal_mod.cards_state(
        journal_mod.load_events(tmp_path / "filtered.jsonl"))
    st = list(states.values())[0]
    assert st["status"] == "target_hit" and st["r"] > 0
    assert sent == []   # witness resolutions never post


def test_the_scan_never_touches_other_rulesets_cards(tmp_path, monkeypatch):
    scan = _scan(tmp_path, monkeypatch)
    _seed_cache(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)      # quiet: no new cards
    # A swing-2.2 card sits open in the journal; the scan's 5m cache
    # must not resolve it (its walk is 15m, its venue HL).
    swing = {"card_id": "sw1", "created_at": "2026-08-11T00:00:00Z",
             "horizon_expiry": "2026-08-16T00:00:00Z", "asset": "BTC",
             "timeframe": "swing", "direction": "long",
             "entry_zone": {"min": 69000.0, "max": 69000.0},
             "invalidation": 68000.0, "targets": [71000.0],
             "ruleset": "swing-2.2",
             "management": {"entry": "close_beyond", "interval": "15m"}}
    journal_mod.append_event({"event": "emitted", "ts": "2026-08-11T00:00:00Z",
                              "card_id": "sw1", "card": swing, "hash": "x"},
                             tmp_path / "cards.jsonl")
    scan.scan_once(D + 8 * 3600, cards_path=tmp_path / "cards.jsonl",
                   filtered_path=tmp_path / "filtered.jsonl", send=None,
                   candle_fetcher=lambda *a, **k: [],
                   funding_fetcher=lambda *a, **k: [],
        perp_fetcher=lambda *a, **k: [], oi_fetcher=lambda *a, **k: [],
        ls_fetcher=lambda *a, **k: [], smart_getter=lambda *a, **k: [],
        smart_poster=lambda *a, **k: {}, out=lambda *_: None)
    states = journal_mod.cards_state(
        journal_mod.load_events(tmp_path / "cards.jsonl"))
    assert states["sw1"]["status"] == "open"   # untouched


def test_an_open_card_at_the_data_edge_stays_open(tmp_path, monkeypatch):
    """Review 2026-08-09 finding 1: clamping the walk's expiry to `now`
    falsely expired every still-open card at the mark ten minutes after
    its fill. With the real expiry passed through, the card stays open
    until stop/target/true expiry."""
    scan = _scan(tmp_path, monkeypatch)
    ev = D + 8 * 3600
    _seed_cache(tmp_path, red_at=ev + 300)
    _seed_funding(tmp_path)
    now = ev + 300 + 300 + 30
    scan.scan_once(now, cards_path=tmp_path / "cards.jsonl",
                   filtered_path=tmp_path / "filtered.jsonl", send=None,
                   candle_fetcher=lambda *a, **k: [],
                   funding_fetcher=lambda *a, **k: [],
        perp_fetcher=lambda *a, **k: [], oi_fetcher=lambda *a, **k: [],
        ls_fetcher=lambda *a, **k: [], smart_getter=lambda *a, **k: [],
        smart_poster=lambda *a, **k: {}, out=lambda *_: None)
    # Twenty minutes later, price flat between stop and target: OPEN.
    scan.scan_once(now + 1200, cards_path=tmp_path / "cards.jsonl",
                   filtered_path=tmp_path / "filtered.jsonl", send=None,
                   candle_fetcher=lambda *a, **k: [],
                   funding_fetcher=lambda *a, **k: [],
        perp_fetcher=lambda *a, **k: [], oi_fetcher=lambda *a, **k: [],
        ls_fetcher=lambda *a, **k: [], smart_getter=lambda *a, **k: [],
        smart_poster=lambda *a, **k: {}, out=lambda *_: None)
    states = journal_mod.cards_state(
        journal_mod.load_events(tmp_path / "filtered.jsonl"))
    st = list(states.values())[0]
    assert st["status"] == "filled"      # not falsely 'expired' at the mark


def test_the_in_progress_kline_is_never_cached(tmp_path, monkeypatch):
    """Review 2026-08-09 finding 2: Binance serves the open candle when
    endTime is now; caching it froze a ~30s stub forever."""
    scan = _scan(tmp_path, monkeypatch)
    now = D + 8 * 3600 + 90   # mid-candle: Binance would serve a stub
    calls = []

    def fetcher(interval, frm, to, symbol=None, market=None):
        if calls:
            return []
        calls.append(1)
        mk = {"o": 70000.0, "h": 70010.0, "l": 69990.0, "c": 70000.0,
              "vb": 5.0, "vs": 5.0}
        return [{"t": now - 690, **mk}, {"t": now - 390, **mk},
                {"t": now - 90, **mk}]   # the last one is IN PROGRESS

    rows = scan.refresh_candles("BTC", now, fetcher=fetcher)
    assert rows and all(r["t"] + 300 <= now for r in rows)
    cached = [json.loads(ln) for ln in
              (tmp_path / "scan_5m_BTC.jsonl").read_text().splitlines()]
    assert len(cached) == 2
    assert all(r["t"] + 300 <= now for r in cached)   # no frozen stub, ever


# ==================== intraday-2.2 wiring (Vincent's go, 2026-08-09) ====
#
# T1/T3 and the confluence score are unit-tested directly against
# openinterests.intraday.detect22/selection22 (tests/test_intraday_v2.py,
# tests/test_intraday22_selection.py) — building a realistic multi-day
# OHLCV fixture that trips a real sweep-reclaim through build_states21's
# FULL derivation (prior-day POC far enough from entry for a 2.5-3R
# target, asia/london/pdh all independently placed) is disproportionate
# effort for what it would additionally prove. What is NEW and untested
# elsewhere is the ORCHESTRATION — dedupe, the raw/selected/null journal
# shape, the ruleset/model stamps — so these tests inject a deterministic
# fake trigger via FAMILIES22 and check the wiring around it.

def _fake_family22(direction="short"):
    def detect(day_candles, state):
        return [{"family": "fake22", "direction": direction,
                "ts": D + 810 * 60, "entry": 70020.0, "stop": 70335.15,
                "target": 69153.34, "rr_gross": 2.75,
                "expiry_ts": D + 810 * 60 + 8 * 3600}]
    return {"fake22": (detect, {})}


def _fake_family22_dual():
    """Both directions fire the same pass, same day — the case that must
    NOT let one direction's risk geometry silently stand in for the
    other's in the null arm (code-review 2026-08-09)."""
    def detect(day_candles, state):
        return [
            {"family": "fake22", "direction": "short", "ts": D + 810 * 60,
             "entry": 70020.0, "stop": 70335.15, "target": 69153.34,
             "rr_gross": 2.75, "expiry_ts": D + 810 * 60 + 8 * 3600},
            {"family": "fake22", "direction": "long", "ts": D + 815 * 60,
             "entry": 70020.0, "stop": 69000.0, "target": 71550.0,
             "rr_gross": 1.5, "expiry_ts": D + 815 * 60 + 8 * 3600},
        ]
    return {"fake22": (detect, {})}


def test_a_raw22_setup_journals_unmanaged_under_the_2_2_ruleset(tmp_path,
                                                                 monkeypatch):
    scan = _scan(tmp_path, monkeypatch)
    _seed_cache(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    monkeypatch.setattr(scan, "FAMILIES22", _fake_family22())
    monkeypatch.setattr(scan, "confluence_score",
                        lambda *a, **k: {"axes": {}, "n_agree": 0,
                                        "n_judged": 0, "selected": False})
    now = D + 811 * 60
    summary = scan.scan_once(
        now, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        perp_fetcher=lambda *a, **k: [], oi_fetcher=lambda *a, **k: [],
        ls_fetcher=lambda *a, **k: [], smart_getter=lambda *a, **k: [],
        smart_poster=lambda *a, **k: {}, out=lambda *_: None)
    assert summary["raw22"] == 1 and summary["selected22"] == 0
    events = journal_mod.load_events(tmp_path / "filtered.jsonl")
    raw = [e["card"] for e in events
          if (e["card"].get("context") or {}).get("family") == "fake22"]
    assert len(raw) == 1
    card = raw[0]
    assert card["ruleset"] == "intraday-2.2"
    assert card["management"] is None                  # unmanaged by design
    assert card["source"]["model_id"] == "detector-2.2"
    assert card["context"]["arm"] == "raw"
    assert card["direction"] == "short"


def test_a_selected22_setup_journals_a_second_paired_entry(tmp_path,
                                                            monkeypatch):
    scan = _scan(tmp_path, monkeypatch)
    _seed_cache(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    monkeypatch.setattr(scan, "FAMILIES22", _fake_family22())
    monkeypatch.setattr(scan, "confluence_score",
                        lambda *a, **k: {"axes": {}, "n_agree": 5,
                                        "n_judged": 6, "selected": True})
    now = D + 811 * 60
    summary = scan.scan_once(
        now, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        perp_fetcher=lambda *a, **k: [], oi_fetcher=lambda *a, **k: [],
        ls_fetcher=lambda *a, **k: [], smart_getter=lambda *a, **k: [],
        smart_poster=lambda *a, **k: {}, out=lambda *_: None)
    assert summary["raw22"] == 1 and summary["selected22"] == 1
    events = journal_mod.load_events(tmp_path / "filtered.jsonl")
    fake = [e["card"] for e in events
           if (e["card"].get("context") or {}).get("family") == "fake22"]
    assert {c["context"]["arm"] for c in fake} == {"raw", "selected"}
    # A selected pair reports the SAME price geometry as its raw twin —
    # it is a second accounting line on the same trigger, not a re-detect.
    assert fake[0]["entry_zone"] == fake[1]["entry_zone"]


def test_a_null_arm_fires_once_per_family_per_day_alongside_a_raw_setup(
        tmp_path, monkeypatch):
    scan = _scan(tmp_path, monkeypatch)
    _seed_cache(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    monkeypatch.setattr(scan, "FAMILIES22", _fake_family22())
    monkeypatch.setattr(scan, "confluence_score",
                        lambda *a, **k: {"axes": {}, "n_agree": 0,
                                        "n_judged": 0, "selected": False})
    now = D + 811 * 60
    summary = scan.scan_once(
        now, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        perp_fetcher=lambda *a, **k: [], oi_fetcher=lambda *a, **k: [],
        ls_fetcher=lambda *a, **k: [], smart_getter=lambda *a, **k: [],
        smart_poster=lambda *a, **k: {}, out=lambda *_: None)
    assert summary["null22"] == 1
    events = journal_mod.load_events(tmp_path / "filtered.jsonl")
    nulls = [e["card"] for e in events
            if (e["card"].get("context") or {}).get("family") == "fake22_null"]
    assert len(nulls) == 1
    assert nulls[0]["context"]["arm"] == "null"
    assert nulls[0]["ruleset"] == "intraday-2.2"
    # Second pass, same day: raw/selected/null all hold their one-per-day cap.
    scan.scan_once(
        now + 300, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        perp_fetcher=lambda *a, **k: [], oi_fetcher=lambda *a, **k: [],
        ls_fetcher=lambda *a, **k: [], smart_getter=lambda *a, **k: [],
        smart_poster=lambda *a, **k: {}, out=lambda *_: None)
    events2 = journal_mod.load_events(tmp_path / "filtered.jsonl")
    fake2 = [e["card"] for e in events2
            if (e["card"].get("context") or {}).get("family")
            in ("fake22", "fake22_null")]
    assert len(fake2) == 2           # exactly one raw + one null, still


def test_the_null_arm_uses_the_first_fired_directions_geometry(tmp_path,
                                                                monkeypatch):
    """Regression guard: when a family fires BOTH directions the same
    pass, the null arm's stop%/RR must come from the FIRST one detected
    (the short leg here, stop 315.15 wide), never whichever setup the
    detection loop happened to bind last (found via code-review: a
    stale-loop-variable pattern this project has already been burned by
    once, in T3's direction bug)."""
    scan = _scan(tmp_path, monkeypatch)
    _seed_cache(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    monkeypatch.setattr(scan, "FAMILIES22", _fake_family22_dual())
    monkeypatch.setattr(scan, "confluence_score",
                        lambda *a, **k: {"axes": {}, "n_agree": 0,
                                        "n_judged": 0, "selected": False})
    now = D + 816 * 60
    scan.scan_once(
        now, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        perp_fetcher=lambda *a, **k: [], oi_fetcher=lambda *a, **k: [],
        ls_fetcher=lambda *a, **k: [], smart_getter=lambda *a, **k: [],
        smart_poster=lambda *a, **k: {}, out=lambda *_: None)
    events = journal_mod.load_events(tmp_path / "filtered.jsonl")
    nulls = [e["card"] for e in events
            if (e["card"].get("context") or {}).get("family") == "fake22_null"]
    assert len(nulls) == 1
    null = nulls[0]
    entry = null["entry_zone"]["min"]
    stop_pct = abs(entry - null["invalidation"]) / entry
    short_stop_pct = abs(70020.0 - 70335.15) / 70020.0
    long_stop_pct = abs(70020.0 - 69000.0) / 70020.0
    assert abs(stop_pct - short_stop_pct) < 0.001
    assert abs(stop_pct - long_stop_pct) > 0.005


def test_the_smart_money_archiver_is_polled_every_pass(tmp_path, monkeypatch):
    scan = _scan(tmp_path, monkeypatch)
    _seed_cache(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    calls = []
    scan.scan_once(
        D + 8 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        perp_fetcher=lambda *a, **k: [], oi_fetcher=lambda *a, **k: [],
        ls_fetcher=lambda *a, **k: [],
        smart_getter=lambda *a, **k: (calls.append("getter") or []),
        smart_poster=lambda *a, **k: {}, out=lambda *_: None)
    assert calls == ["getter"]    # maybe_archive actually ran, not dead code


def test_a_broken_smart_money_poll_never_blocks_detection(tmp_path,
                                                           monkeypatch):
    scan = _scan(tmp_path, monkeypatch)
    _seed_cache(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)

    def broken_getter(*a, **k):
        raise RuntimeError("leaderboard down")

    summary = scan.scan_once(
        D + 8 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        perp_fetcher=lambda *a, **k: [], oi_fetcher=lambda *a, **k: [],
        ls_fetcher=lambda *a, **k: [], smart_getter=broken_getter,
        smart_poster=lambda *a, **k: {}, out=lambda *_: None)
    assert summary is not None   # the pass completed despite the crash
