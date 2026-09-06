"""Intraday-2.2 detection runner (docs/INTRADAY-2.2-SELECTION.md guards).

The scan is the LIVE half of the gate: same detectors, same context
builders, same walk. What is asserted here is the wiring the gate could
not test — card emission, dedupe, the all-witness journal shape,
at-signal resolution, and the scope guard that keeps the scan away from
other rulesets' cards.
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
    # LE RÉSEAU EST SCELLÉ, PAS SEULEMENT ABSENT. `_fetch_day_context`
    # appelle les vrais adaptateurs quand aucun seam n'est injecté, et
    # quatre tests ne passaient ICI que parce que ce conteneur est
    # géo-bloqué : le premier run CI (runner non bloqué, 2026-08-15) a
    # obtenu un vrai premium Coinbase contre des prix de fixture — la
    # classe exacte du fix `oi_fetcher` du 2026-08-09. Sceller les
    # adaptateurs rend le comportement identique partout : un défaut
    # non injecté échoue proprement et retombe sur l'état du brief,
    # comme les tests le supposaient. Les tests du chemin live gardent
    # leurs fakes injectés, qui contournent ces défauts.
    import openinterests.data.adapters.coinbase as _cb
    import openinterests.data.adapters.deribit as _dr
    import openinterests.data.adapters.hyperliquid as _hl

    def _sealed(*_a, **_k):
        raise RuntimeError(
            "network sealed in tests — inject a fetcher seam")

    monkeypatch.setattr(_cb, "fetch_candles", _sealed)
    monkeypatch.setattr(_dr, "fetch_option_chain", _sealed)
    monkeypatch.setattr(_hl, "fetch_whale_positions", _sealed)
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
    """Mise à jour du 2026-08-23 (ruleset intraday-2.8-weekend, « go »
    de Vincent) : les mêmes fenêtres horaires valent 7 jours sur 7 —
    le tri jour-de-semaine est descendu dans scan_once, par famille.
    L'ancienne ligne « Sunday → False » épinglait la règle d'avant ;
    la changer ici, datée, est le contraire d'une dérive silencieuse."""
    scan = _scan(tmp_path, monkeypatch)
    assert scan.in_window(D + 8 * 3600)            # Tuesday 08:00
    assert scan.in_window(D + 20 * 3600 + 3300)    # 20:55
    assert not scan.in_window(D + 22 * 3600)       # 22:00: closed
    assert scan.in_window(D + S.DAY_S - 600)       # 23:50 pre-funding
    assert scan.in_window(D + 5 * S.DAY_S)         # Sunday 00:00: funding
    assert scan.in_window(D + 5 * S.DAY_S + 12 * 3600)   # Sunday noon
    assert not scan.in_window(D + 4 * S.DAY_S + 22 * 3600)  # Sat 22:00
    assert scan.in_window(D + 6 * S.DAY_S - 600)   # Sun 23:50 pre-funding


def _seed_cascade(tmp_path, base=D):
    """A -2% three-candle cascade at 09:00 with a flow-flip 20min later
    (T3's shape), on an otherwise flat day. `base` = the cascade's day
    (défaut : le mardi D ; la strate week-end le pose un samedi)."""
    rows = []
    for d in range(20, -1, -1):
        day = base - d * S.DAY_S
        for m in range(0, 1260, 5):
            t = day + m * 60
            px = 70000.0
            row = {"t": t, "o": px, "h": px + 20, "l": px - 20, "c": px,
                   "v": 10.0, "tb": 5.0}
            if d == 0:
                if m == 540:
                    row = {"t": t, "o": 70000, "h": 70010, "l": 69300,
                           "c": 69350, "v": 50.0, "tb": 2.0}
                elif m == 545:
                    row = {"t": t, "o": 69350, "h": 69360, "l": 68900,
                           "c": 68950, "v": 50.0, "tb": 2.0}
                elif m == 550:
                    row = {"t": t, "o": 68950, "h": 68960, "l": 68550,
                           "c": 68600, "v": 50.0, "tb": 2.0}
                elif m == 570:                       # the flip, 20min later
                    row = {"t": t, "o": 68600, "h": 68850, "l": 68580,
                           "c": 68800, "v": 40.0, "tb": 32.0}
                elif 550 < m < 570:
                    row = {"t": t, "o": 68600, "h": 68640, "l": 68560,
                           "c": 68600, "v": 10.0, "tb": 5.0}
                elif m > 570:   # hover between the fade's stop and target
                    row = {"t": t, "o": 68800, "h": 68840, "l": 68760,
                           "c": 68800, "v": 10.0, "tb": 5.0}
            rows.append(row)
    (tmp_path / "scan_5m_BTC.jsonl").write_text(
        "\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n",
        encoding="utf-8")


def test_the_lab_journals_raw_and_null_never_a_card(tmp_path, monkeypatch):
    """2.2 all-witness lab: the T3 capitulation journals RAW; with every
    flow axis unjudgeable the confluence stays under SELECT_MIN so no
    selected twin appears; the null arm journals once; the product
    journal stays untouched and nothing posts."""
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    sent = []
    now = D + 10 * 3600
    summary = scan.scan_once(
        now, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl",
        send=sent.append, candle_fetcher=lambda *a, **k: [],
        funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    assert summary["cards"] == 0 and sent == []
    assert not (tmp_path / "cards.jsonl").exists()
    events = journal_mod.load_events(tmp_path / "filtered.jsonl")
    reasons = sorted(e.get("arm_reason") or "" for e in events)
    assert "2.2 raw: t3_capitulation" in reasons
    assert "2.2 null arm" in reasons
    assert not any("selected" in (r or "") for r in reasons)
    raw = next(e for e in events
               if e.get("arm_reason") == "2.2 raw: t3_capitulation")
    # Two assertions, not one: that the card carries the module's ruleset
    # (a card stamped with anything else corrupts the cohort key — the
    # MODEL_ID mislabel of 2026-08-09 was exactly this), and that the
    # module's ruleset is the version we think we are running (so a bump
    # is a deliberate edit here rather than a silent drift, which is the
    # one remaining sin under versioned iteration).
    assert raw["card"]["ruleset"] == scan.RULESET_ID
    assert scan.RULESET_ID == "intraday-2.8"
    assert raw["card"]["context"]["arm"] == "raw"
    assert raw["card"]["direction"] == "long"     # fading the sell cascade
    # Second pass: per-arm/day dedupe holds.
    n1 = len(events)
    scan.scan_once(now + 300, cards_path=tmp_path / "cards.jsonl",
                   filtered_path=tmp_path / "filtered.jsonl", send=None,
                   candle_fetcher=lambda *a, **k: [],
                   funding_fetcher=lambda *a, **k: [],
                   oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    assert len(journal_mod.load_events(tmp_path / "filtered.jsonl")) == n1


def test_the_smart_money_archiver_writes_positions_and_heartbeat(
        tmp_path, monkeypatch):
    scan = _scan(tmp_path, monkeypatch)
    (tmp_path / "hl_watchlist.json").write_text(
        json.dumps({"ts": 1, "addrs": ["0xabc", "0xdef"]}), encoding="utf-8")

    def poster(url, payload):
        if payload["user"] == "0xabc":
            return {"assetPositions": [{"position": {
                "coin": "BTC", "szi": "1.5", "entryPx": "70000",
                "positionValue": "105000"}}]}
        return {"assetPositions": []}   # flat book = information too

    now = D - (D % 900)                 # on a 15-minute slot
    n = scan.archive_smart_money(now, poster=poster, out=lambda *_: None)
    assert n == 1
    rows = [json.loads(ln) for ln in
            (tmp_path / "hl_smart.jsonl").read_text().splitlines()]
    assert rows[0]["heartbeat"] is True and rows[0]["polled"] == 2
    assert rows[1]["coin"] == "BTC" and rows[1]["addr"] == "0xabc"
    # Off-slot: no poll at all (one archive per 15 minutes).
    assert scan.archive_smart_money(now + 400, poster=poster,
                                    out=lambda *_: None) == 0


def test_at_signal_cards_resolve_on_the_local_binance_cache(tmp_path,
                                                            monkeypatch):
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    now = D + 10 * 3600
    scan.scan_once(now, cards_path=tmp_path / "cards.jsonl",
                   filtered_path=tmp_path / "filtered.jsonl", send=None,
                   candle_fetcher=lambda *a, **k: [],
                   funding_fetcher=lambda *a, **k: [],
                   oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    # Overwrite the cache tail: price runs to the target after the signal.
    events = journal_mod.load_events(tmp_path / "filtered.jsonl")
    card = next(e for e in events
                if e.get("arm_reason") == "2.2 raw: t3_capitulation")["card"]
    target = card["targets"][0]
    sig = D + 9 * 3600 + 35 * 60
    rows = [json.loads(ln) for ln in
            (tmp_path / "scan_5m_BTC.jsonl").read_text().splitlines()]
    for r in rows:
        if r["t"] >= sig:
            r.update(o=target + 30, h=target + 40, l=target - 10,
                     c=target + 20)
    (tmp_path / "scan_5m_BTC.jsonl").write_text(
        "\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n",
        encoding="utf-8")
    sent = []
    summary = scan.scan_once(
        D + 11 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=sent.append,
        candle_fetcher=lambda *a, **k: [],
        funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    assert summary["resolved"] >= 1
    states = journal_mod.cards_state(
        journal_mod.load_events(tmp_path / "filtered.jsonl"))
    st = next(s for s in states.values()
              if (s["card"].get("context") or {}).get("family")
              == "t3_capitulation")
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
                   oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    states = journal_mod.cards_state(
        journal_mod.load_events(tmp_path / "cards.jsonl"))
    assert states["sw1"]["status"] == "open"   # untouched


def test_an_open_card_at_the_data_edge_stays_open(tmp_path, monkeypatch):
    """Review 2026-08-09 finding 1: clamping the walk's expiry to `now`
    falsely expired every still-open card at the mark ten minutes after
    its fill. With the real expiry passed through, the card stays open
    until stop/target/true expiry."""
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    now = D + 10 * 3600
    scan.scan_once(now, cards_path=tmp_path / "cards.jsonl",
                   filtered_path=tmp_path / "filtered.jsonl", send=None,
                   candle_fetcher=lambda *a, **k: [],
                   funding_fetcher=lambda *a, **k: [],
                   oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    # Twenty minutes later, price flat between stop and target: OPEN.
    scan.scan_once(now + 1200, cards_path=tmp_path / "cards.jsonl",
                   filtered_path=tmp_path / "filtered.jsonl", send=None,
                   candle_fetcher=lambda *a, **k: [],
                   funding_fetcher=lambda *a, **k: [],
                   oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    states = journal_mod.cards_state(
        journal_mod.load_events(tmp_path / "filtered.jsonl"))
    st = next(s for s in states.values()
              if (s["card"].get("context") or {}).get("family")
              == "t3_capitulation")
    assert st["status"] == "filled"      # not falsely 'expired' at the mark


def test_off_window_fires_only_the_smart_archiver(tmp_path, monkeypatch):
    """2.2 §4: the archive is 24/7 (HL trades weekends — capture-or-
    lose); only the detection/resolution lab keeps the weekday window."""
    scan = _scan(tmp_path, monkeypatch)
    called = []
    monkeypatch.setattr(scan, "archive_smart_money",
                        lambda ts, **k: called.append(ts) or 0)
    # Depuis le 2026-08-23 le dimanche midi est DANS la fenêtre (strate
    # week-end) ; le hors-fenêtre est desormais purement horaire.
    sunday_late = D + 5 * S.DAY_S + 22 * 3600
    monkeypatch.setattr(scan.time, "time", lambda: sunday_late)
    assert scan.main() == 0
    assert called == [sunday_late]
    assert not (tmp_path / "scan_5m_BTC.jsonl").exists()   # lab untouched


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


def test_refresh_oi_paginates_a_multi_day_gap(tmp_path, monkeypatch):
    """Regression guard (code-review 2026-08-09): the OI endpoint
    hard-caps at 500 rows/call (~41.6h of 5m data). An unpaginated fetch
    over the 3-day cold-start lookback would silently return only its
    most recent slice and never backfill the rest of the gap — the same
    pagination loop refresh_candles/refresh_perp already use."""
    scan = _scan(tmp_path, monkeypatch)
    now = D + 8 * 3600
    calls = []

    def fetcher(interval, frm, to, symbol=None):
        calls.append((frm, to))
        ts, out = frm, []
        while ts <= to and len(out) < 5:   # simulate a small per-call cap
            out.append({"t": ts, "oi_btc": 100.0 + ts})
            ts += S.SPAN_5M
        return out

    rows = scan.refresh_oi("BTC", now, fetcher=fetcher)
    assert len(calls) > 1                       # it actually paginated
    assert rows[0]["t"] <= now - 3 * S.DAY_S + S.SPAN_5M
    assert rows[-1]["t"] <= now
    ts_sorted = [r["t"] for r in rows]
    assert all(b - a == S.SPAN_5M for a, b in zip(ts_sorted, ts_sorted[1:]))
    cached = [json.loads(ln) for ln in
              (tmp_path / "scan_oi_BTC.jsonl").read_text().splitlines()]
    assert len(cached) == len(rows)             # every fetched row persisted


# --- T1 sweep-reclaim, CVD-confirmed only (2026-08-11) ------------------

def test_t1_wires_only_the_cvd_confirmed_population(tmp_path, monkeypatch):
    # docs/RESEARCH-FINDINGS.md R-01: the detector tags grade B
    # (CVD-confirmed) / C, and every 2.2 pass pooled both into the
    # -0.166R that killed the family. Split, B clears 7/7 readable grid
    # cells all net positive while C clears 0/9 — so only B is wired.
    # A future refactor that stops filtering would silently resurrect
    # the population the evidence says is dead.
    mod = _scan(tmp_path, monkeypatch)
    monkeypatch.setattr(mod, "detect_t1_sweep",
                        lambda c, s, p=None: [{"family": "t1_sweep", "grade": "B",
                                       "direction": "long"},
                                      {"family": "t1_sweep", "grade": "C",
                                       "direction": "short"},
                                      {"family": "t1_sweep", "grade": "C",
                                       "direction": "long"}])
    out = mod._t1_confirmed([], {})
    assert len(out) == 1
    assert out[0]["grade"] == "B"


def test_t1_confirmed_cannot_be_mixed_with_the_pooled_record(tmp_path,
                                                             monkeypatch):
    # The wired family name must DIFFER from the dead pooled one: the
    # journal's cohort key includes the family, so sharing the name is
    # what would let the confirmed population blend into the record of
    # the population that was killed.
    mod = _scan(tmp_path, monkeypatch)
    monkeypatch.setattr(mod, "detect_t1_sweep",
                        lambda c, s, p=None: [{"family": "t1_sweep", "grade": "B",
                                       "direction": "long"}])
    out = mod._t1_confirmed([], {})
    assert out[0]["family"] == mod.T1_CVD_FAMILY != "t1_sweep"


def test_every_raw_card_carries_its_confluence_score(tmp_path, monkeypatch):
    """CHANTIER A' (docs/RESEARCH-INTEGRITY.md): SELECT_MIN = 4 was chosen
    and never measured, and R-03 makes it unmeasurable by replay. The
    exact score rides every raw card so the threshold curve is DERIVED at
    read time — no duplicated arms, no dedupe change, production
    untouched. A raw card without a score is a setup that can never enter
    the read."""
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    scan.scan_once(
        D + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    events = journal_mod.load_events(tmp_path / "filtered.jsonl")
    raw = next(e for e in events
               if e.get("arm_reason") == "2.2 raw: t3_capitulation")
    ctx = raw["card"]["context"]
    assert isinstance(ctx["sel_score"], int)
    assert 0 <= ctx["sel_score"] <= 8
    assert isinstance(ctx["sel_axes"], dict) and len(ctx["sel_axes"]) == 8
    # The frontier flag marks the band a threshold change could flip.
    # It is computed against THIS setup's own bar, not a fixed score
    # pair: with a tri-state denominator two setups face different bars,
    # so "score is 3 or 4" stopped meaning anything (intraday-2.4).
    from openinterests.intraday.detect22 import is_frontier
    assert ctx["sel_frontier"] is is_frontier(ctx["sel_score"],
                                              ctx["sel_judged"])
    # The unjudgeable counter, read off the detail rather than inferred
    # from the flow dict: this fixture serves funding (judgeable) and no
    # Coinbase premium (not), so the count must agree with the axes
    # themselves. Telling three unjudgeable axes from three hostile ones
    # is what makes the "next suspect" measurable instead of arguable.
    assert ctx["sel_missing"] == sum(
        1 for v in ctx["sel_axes"].values() if v is None)
    assert ctx["sel_judged"] == 8 - ctx["sel_missing"]


def test_the_null_arm_carries_no_score(tmp_path, monkeypatch):
    """The null arm is the zero line, not a selection candidate: giving
    it a score would put it in a curve it is the baseline for."""
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    scan.scan_once(
        D + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    events = journal_mod.load_events(tmp_path / "filtered.jsonl")
    null = next(e for e in events if e.get("arm_reason") == "2.2 null arm")
    assert "sel_score" not in null["card"]["context"]


def test_the_archive_captures_without_emitting_a_card(tmp_path, monkeypatch):
    """CHANTIER D (docs/RESEARCH-INTEGRITY.md): its entry gate is not met,
    so SOL and HYPE get an archive and nothing else — no card, no arm, no
    place in any read. What cannot wait is the CAPTURE: venues serve a
    bounded window and never backfill, so a candidate born in six weeks
    can only ever be measured on instruments whose archive started
    before it."""
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    now = D + 10 * 3600

    def fake(frm, to):
        return [{"t": t, "o": 100.0, "h": 101.0, "l": 99.0, "c": 100.0,
                 "v": 5.0}
                for t in range(frm, min(to, now - 300), 300)][:50]

    summary = scan.scan_once(
        now, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [],
        archive_fetchers={"SOL": fake, "HYPE": fake}, out=lambda *_: None)
    assert summary["archived"] > 0
    for asset in ("SOL", "HYPE"):
        assert (tmp_path / f"archive_5m_{asset}.jsonl").exists()
    # Not one card, not one witness row, for either instrument.
    events = journal_mod.load_events(tmp_path / "filtered.jsonl")
    assert not any(e.get("card", {}).get("asset") in ("SOL", "HYPE")
                   for e in events)
    assert summary["cards"] == 0


def test_the_archive_never_caches_a_forming_candle(tmp_path, monkeypatch):
    """The same guard the traded caches carry: a candle cached while it
    is still forming is frozen forever, because the resume logic never
    re-fetches a cached t."""
    scan = _scan(tmp_path, monkeypatch)
    now = D + 10 * 3600

    def fake(frm, to):
        # The last row is the in-progress candle: it ends AFTER now.
        return [{"t": now - 300, "o": 1.0, "h": 1.0, "l": 1.0, "c": 1.0,
                 "v": 1.0},
                {"t": now, "o": 1.0, "h": 1.0, "l": 1.0, "c": 1.0, "v": 1.0}]

    scan.archive_instrument("SOL", "binance", now, fetcher=fake)
    rows = [json.loads(ln) for ln in
            (tmp_path / "archive_5m_SOL.jsonl").read_text().splitlines()
            if ln.strip()]
    assert rows and all(r["t"] + 300 <= now for r in rows)


def test_the_archive_failing_never_breaks_the_lab(tmp_path, monkeypatch):
    """An archive for a future experiment must never cost the live one."""
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)

    def boom(frm, to):
        raise RuntimeError("venue down")

    summary = scan.scan_once(
        D + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [],
        archive_fetchers={"SOL": boom, "HYPE": boom}, out=lambda *_: None)
    assert summary["archived"] == 0


def test_a_scan_without_an_archive_seam_captures_nothing(tmp_path,
                                                         monkeypatch):
    """Sans seam injecté, l'archive doit échouer et n'écrire aucune
    ligne — jamais capturer un vrai marché au milieu d'une suite. Avant
    le sceau, ce même appel archivait 12 960 bougies réelles par test.
    C'est déjà ce que la CI observait ; ce test rend l'observation
    identique partout, et c'est lui qui GARDE le temps repris."""
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    summary = scan.scan_once(
        D + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    assert summary.get("archived", 0) == 0
    for asset, _venue in scan.ARCHIVE_ASSETS:
        f = tmp_path / f"archive_5m_{asset}.jsonl"
        assert not (f.exists() and f.read_text(encoding="utf-8").strip())
    assert summary["witness"] > 0     # the lab ran regardless


def test_hyperliquid_candles_match_the_binance_row_shape():
    """Two shapes for one concept is the twin-drift defect. HYPE is
    archived from HL because Binance does not list it; a caller must not
    have to know which venue a row came from."""
    from openinterests.data.adapters.hyperliquid import fetch_candles
    rows = fetch_candles(
        "5m", 0, 1, coin="HYPE",
        poster=lambda url, body: [
            {"t": 1700000000000, "o": "1.5", "h": "2.0", "l": "1.0",
             "c": "1.8", "v": "42.0"}])
    assert rows == [{"t": 1700000000, "o": 1.5, "h": 2.0, "l": 1.0,
                     "c": 1.8, "v": 42.0}]


def _seed_gamma(tmp_path, gex):
    """Today's brief state, carrying the options block the selector
    reads. Written as the pipeline writes it: {date}-{asset}.state.json."""
    briefs = tmp_path / "briefs"
    briefs.mkdir(exist_ok=True)
    (briefs / "2026-08-11-BTC.state.json").write_text(
        json.dumps({"options": {"gex_musd_1pct": gex},
                    "spot": {"coinbase_premium_pct": 0.04}}),
        encoding="utf-8")
    return briefs


def test_short_gamma_blocks_the_fade_family_but_still_journals_raw(
        tmp_path, monkeypatch):
    """intraday-2.3, unanimous 4/4: dealer gamma decides WHICH family the
    day offers. Under SHORT gamma the tape trends, so a capitulation FADE
    is not on the menu — but its RAW arm still journals, because a
    selector that erased the setup would make itself unfalsifiable."""
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    briefs = _seed_gamma(tmp_path, gex=-8.0)      # dealers short gamma
    scan.scan_once(
        D + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], briefs_dir=briefs,
        out=lambda *_: None)
    events = journal_mod.load_events(tmp_path / "filtered.jsonl")
    raw = next(e for e in events
               if e.get("arm_reason") == "2.2 raw: t3_capitulation")
    ctx = raw["card"]["context"]
    assert ctx["gamma_regime"] == "short"
    assert ctx["gamma_blocked"] is True
    # Blocked means no selected twin, and no score was even computed.
    assert not any("selected" in (e.get("arm_reason") or "") for e in events)
    assert "sel_score" not in ctx


def test_long_gamma_lets_the_fade_through_and_stamps_the_regime(
        tmp_path, monkeypatch):
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    briefs = _seed_gamma(tmp_path, gex=15.0)      # dealers long gamma
    scan.scan_once(
        D + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], briefs_dir=briefs,
        out=lambda *_: None)
    raw = next(e for e in journal_mod.load_events(tmp_path / "filtered.jsonl")
               if e.get("arm_reason") == "2.2 raw: t3_capitulation")
    ctx = raw["card"]["context"]
    assert ctx["gamma_regime"] == "long"
    assert "gamma_blocked" not in ctx
    assert isinstance(ctx["sel_score"], int)      # scored, as before


def test_a_missing_brief_leaves_every_family_allowed(tmp_path, monkeypatch):
    """No brief today, no Deribit, unreadable file — the selector returns
    None and nothing is blocked. A data outage must never masquerade as a
    market reading; that is the defect the tri-state rewrite removed one
    level down, and it must not reappear one level up."""
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    scan.scan_once(
        D + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], briefs_dir=tmp_path / "nowhere",
        out=lambda *_: None)
    raw = next(e for e in journal_mod.load_events(tmp_path / "filtered.jsonl")
               if e.get("arm_reason") == "2.2 raw: t3_capitulation")
    ctx = raw["card"]["context"]
    assert ctx["gamma_regime"] is None
    assert "gamma_blocked" not in ctx
    assert "sel_score" in ctx


def test_gamma_at_survives_a_corrupt_state_file(tmp_path, monkeypatch):
    scan = _scan(tmp_path, monkeypatch)
    briefs = tmp_path / "briefs"
    briefs.mkdir()
    (briefs / "2026-08-11-BTC.state.json").write_text("{not json",
                                                      encoding="utf-8")
    assert scan._brief_context("BTC", D + 10 * 3600,
                               briefs_dir=briefs)["gamma"] is None


def test_the_daily_state_feeds_the_spot_premium_axis(tmp_path, monkeypatch):
    """intraday-2.4: the grid never read spot conviction in LEVEL, only
    relative to the perp. The Coinbase premium comes from the same 06:30
    state as the gamma regime — a daily value, so it conditions the day
    rather than the bar, and causal because 06:30 precedes every signal
    in the 07:00-21:00 window."""
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    briefs = _seed_gamma(tmp_path, gex=15.0)     # long gamma: fade allowed
    scan.scan_once(
        D + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], briefs_dir=briefs,
        out=lambda *_: None)
    raw = next(e for e in journal_mod.load_events(tmp_path / "filtered.jsonl")
               if e.get("arm_reason") == "2.2 raw: t3_capitulation")
    ctx = raw["card"]["context"]
    # The fixture's premium is +0.04% and the fade is LONG: axis favorable.
    assert ctx["sel_axes"]["spot_premium"] is True
    # And its magnitude rides the probe, so a deadband can be MEASURED
    # later rather than chosen now.
    assert ctx["probe_axes"]["coinbase_premium_pct"] == 0.04


def test_no_brief_leaves_the_premium_axis_unjudgeable(tmp_path, monkeypatch):
    """Not False. An absent daily state must not read as spot selling."""
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    scan.scan_once(
        D + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], briefs_dir=tmp_path / "nowhere",
        out=lambda *_: None)
    raw = next(e for e in journal_mod.load_events(tmp_path / "filtered.jsonl")
               if e.get("arm_reason") == "2.2 raw: t3_capitulation")
    assert raw["card"]["context"]["sel_axes"]["spot_premium"] is None


def test_the_day_context_walks_back_to_the_last_brief(tmp_path, monkeypatch):
    """The defect a production probe found an hour after shipping: the
    first version read TODAY's state only, and today's state exists only
    on full-brief days (Monday and Thursday). Three weekdays in five the
    gamma selector blocked nothing and the premium axis was permanently
    unjudgeable — silently, with every test green."""
    scan = _scan(tmp_path, monkeypatch)
    briefs = tmp_path / "briefs"
    briefs.mkdir()
    # Monday's brief; the scan runs on Wednesday.
    (briefs / "2026-08-10-BTC.state.json").write_text(
        json.dumps({"options": {"gex_musd_1pct": 12.0},
                    "spot": {"coinbase_premium_pct": 0.03}}),
        encoding="utf-8")
    ctx = scan._brief_context("BTC", D + 10 * 3600, briefs_dir=briefs)
    assert ctx["gamma"] == "long"
    assert ctx["coinbase_premium_pct"] == 0.03
    assert ctx["gamma_age_days"] == 1        # D is Tuesday 2026-08-11
    assert ctx["source"] == "brief"


def test_a_stale_context_is_refused_rather_than_used(tmp_path, monkeypatch):
    """Dealer gamma is a daily regime: a one-day-old value is defensible,
    a four-day-old one is a different market. The line is drawn, not
    assumed."""
    scan = _scan(tmp_path, monkeypatch)
    briefs = tmp_path / "briefs"
    briefs.mkdir()
    (briefs / "2026-08-01-BTC.state.json").write_text(
        json.dumps({"options": {"gex_musd_1pct": 12.0}}), encoding="utf-8")
    ctx = scan._brief_context("BTC", D + 10 * 3600, briefs_dir=briefs)
    assert ctx["gamma"] is None and ctx["gamma_age_days"] is None


def test_the_context_age_rides_the_card(tmp_path, monkeypatch):
    """"How stale was the selector when it fired" must be a question the
    journal can answer, not one we assume away."""
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    briefs = _seed_gamma(tmp_path, gex=15.0)     # dated today
    scan.scan_once(
        D + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], briefs_dir=briefs,
        out=lambda *_: None)
    raw = next(e for e in journal_mod.load_events(tmp_path / "filtered.jsonl")
               if e.get("arm_reason") == "2.2 raw: t3_capitulation")
    assert raw["card"]["context"]["gamma_age_days"] == 0


def _chain(gex_positive=True):
    """A minimal Deribit chain whose net GEX has the wanted sign."""
    spot = 70000.0
    strike = 60000 if gex_positive else 80000
    return {"spot": spot,
            "options": [{"K": strike, "exp": "26SEP26", "iv": 0.5,
                         "oi": 1000.0, "call": True}]}


def test_the_day_context_uses_TODAY_data_not_the_last_brief(
        tmp_path, monkeypatch):
    """Vincent, 2026-08-12: "une fonctionnalité doit utiliser les données
    les plus récentes. Pas le brief le plus récent." Both earlier
    versions read a cached brief state — at best hours old, at worst
    three days — for a feature whose whole job is to describe TODAY's
    dealer regime. It fetches now, and says so."""
    scan = _scan(tmp_path, monkeypatch)
    briefs = _seed_gamma(tmp_path, gex=-99.0)   # the brief says SHORT gamma
    (tmp_path / "scan_5m_BTC.jsonl").write_text(
        json.dumps({"t": D, "o": 1, "h": 1, "l": 1, "c": 70000.0, "v": 1}),
        encoding="utf-8")
    ctx = scan.day_context(
        "BTC", D + 10 * 3600, briefs_dir=briefs,
        chain_fetcher=lambda currency=None, **k: _chain(True),
        cb_fetcher=lambda product=None, **k: [{"c": "70350.0"}])
    assert ctx["source"] == "live"            # NOT the brief
    assert ctx["gamma_age_days"] == 0
    assert ctx["coinbase_premium_pct"] == 0.5  # 70350 vs the local 70000


def test_the_brief_is_the_FALLBACK_when_the_venues_are_down(
        tmp_path, monkeypatch):
    """A venue outage degrades the selector; it does not switch it off.
    But the fallback is labelled, so a stale reading is visible in the
    journal instead of passing for a live one."""
    scan = _scan(tmp_path, monkeypatch)
    briefs = _seed_gamma(tmp_path, gex=15.0)

    def boom(**kwargs):
        raise RuntimeError("venue down")

    ctx = scan.day_context("BTC", D + 10 * 3600, briefs_dir=briefs,
                           chain_fetcher=boom, cb_fetcher=boom)
    assert ctx["source"] == "brief" and ctx["gamma"] == "long"


def test_everything_down_leaves_the_selector_permissive(tmp_path, monkeypatch):
    """No venue, no brief: gamma is None and every family stays allowed.
    Missing data must never masquerade as a market reading."""
    scan = _scan(tmp_path, monkeypatch)

    def boom(**kwargs):
        raise RuntimeError("down")

    ctx = scan.day_context("BTC", D + 10 * 3600,
                           briefs_dir=tmp_path / "nowhere",
                           chain_fetcher=boom, cb_fetcher=boom)
    assert ctx["gamma"] is None and ctx["source"] is None


def test_the_day_context_is_cached_for_an_hour(tmp_path, monkeypatch):
    """The scan fires every five minutes and must not hammer Deribit
    twelve times an hour for a number that barely moves."""
    scan = _scan(tmp_path, monkeypatch)
    calls = []

    def chain(currency=None, **k):
        calls.append(currency)
        return _chain(True)

    for offset in (0, 300, 900):
        scan.day_context("BTC", D + 10 * 3600 + offset,
                         briefs_dir=tmp_path / "nowhere",
                         chain_fetcher=chain,
                         cb_fetcher=lambda product=None, **k: [])
    assert len(calls) == 1
    # Past the TTL it refetches.
    scan.day_context("BTC", D + 10 * 3600 + scan.DAY_CTX_TTL_S + 1,
                     briefs_dir=tmp_path / "nowhere", chain_fetcher=chain,
                     cb_fetcher=lambda product=None, **k: [])
    assert len(calls) == 2


def test_the_card_records_which_source_answered(tmp_path, monkeypatch):
    """A consumer that cannot tell a live reading from a three-day-old
    one is the defect this project keeps paying for."""
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    scan.scan_once(
        D + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl", send=None,
        candle_fetcher=lambda *a, **k: [], funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], briefs_dir=tmp_path / "nowhere",
        chain_fetcher=lambda currency=None, **k: _chain(True),
        cb_fetcher=lambda product=None, **k: [{"c": "70350.0"}],
        out=lambda *_: None)
    raw = next(e for e in journal_mod.load_events(tmp_path / "filtered.jsonl")
               if e.get("arm_reason") == "2.2 raw: t3_capitulation")
    ctx = raw["card"]["context"]
    assert ctx["gamma_source"] == "live"
    assert ctx["gamma_age_days"] == 0


def test_every_card_carries_the_aperture_and_its_strict_flag(tmp_path,
                                                             monkeypatch):
    """The response curve (intraday-2.6). Without `strict` on the card,
    widening the detectors is IRREVERSIBLE in the journal: the
    pre-widening population stops being recoverable and "was 30% the
    right amount" becomes an argument instead of a read."""
    from openinterests.intraday import aperture
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    scan.scan_once(
        D + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl",
        send=None, candle_fetcher=lambda *a, **k: [],
        funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    events = journal_mod.load_events(tmp_path / "filtered.jsonl")
    raw = [e for e in events
           if (e.get("arm_reason") or "").startswith("2.2 raw")]
    assert raw, "the fixture journaled no raw card"
    for e in raw:
        ctx = e["card"]["context"]
        assert isinstance(ctx.get("strict"), bool)
        assert ctx.get("aperture") == aperture.WIDEN


def test_the_instrument_set_is_declared_before_it_is_read(tmp_path,
                                                          monkeypatch):
    """Thirteen instruments, ARBITRATED (2026-08-13). Vincent removed
    AVAX and named HYPE and ZEC; then, on the measurement that HIP-3
    carries ~38% of Hyperliquid's open interest, he opened the lab to
    real-world assets and named silver and the nasdaq himself.

    The list is his, not a derivation — the "most liquid on both venues"
    rule I wrote produced AVAX, and dressing a choice as a rule made it
    look checkable when it was not.

    What survives that correction is what this guards: the list is fixed
    and declared BEFORE the cards resolve, so it cannot grow to fit a
    result. The anti-cherry-picking rule binds harder with eight than
    with three — eight looks at one hypothesis is eight tests, and the
    shared denominator cannot tell the difference unless we refuse to
    take them."""
    # Read from the SOURCE, not from the imported module: the test
    # harness narrows ASSETS to ("BTC",) so a scan test stays fast, and
    # asserting on the patched value would assert the fixture.
    import ast
    tree = ast.parse((Path(__file__).resolve().parent.parent
                      / "scripts" / "intraday_scan.py").read_text())
    declared = next(ast.literal_eval(n.value) for n in ast.walk(tree)
                    if isinstance(n, ast.Assign)
                    and getattr(n.targets[0], "id", "") == "ASSETS")
    assert len(declared) == 13
    assert {"BTC", "ETH", "SOL", "HYPE", "ZEC"} < set(declared)
    assert {"xyz:SP500", "xyz:XYZ100", "xyz:GOLD", "xyz:SILVER",
            "xyz:BRENTOIL"} < set(declared)
    assert "AVAX" not in declared
    # A tuple, not a list: a run must not be able to mutate the
    # population it is measuring.
    assert isinstance(declared, tuple)


def test_the_flow_family_list_matches_the_family_constant(tmp_path,
                                                          monkeypatch):
    """FLOW_FAMILIES spells `t1_sweep_cvd` out because T1_CVD_FAMILY is
    defined further down the module. This is what stops the literal
    drifting away from the constant."""
    scan = _scan(tmp_path, monkeypatch)
    assert scan.T1_CVD_FAMILY in scan.FLOW_FAMILIES


def test_a_venue_without_a_taker_split_runs_no_flow_family(tmp_path,
                                                           monkeypatch):
    """HYPE is native to Hyperliquid, whose candleSnapshot returns OHLCV
    with no buy/sell breakdown. `detect22` reads taker volume as
    `float(c.get("tb") or 0)`, so running a flow family there would
    compute delta = -volume on EVERY candle and put the instrument in
    permanent fabricated capitulation — not a weak signal, a wrong one.

    T5 still runs: its reference is Hyperliquid's own liquidation
    engine, price penetrates a cluster and reclaims, and no delta is
    read anywhere.
    """
    scan = _scan(tmp_path, monkeypatch)
    assert scan.has_taker_flow("BTC") is True
    assert scan.has_taker_flow("HYPE") is False
    assert "t5_liq_sweep" not in scan.FLOW_FAMILIES
    for family in ("t3_capitulation", "t2_absorption", "t4_pullback"):
        assert family in scan.FLOW_FAMILIES


def test_a_hyperliquid_candle_omits_the_taker_split_rather_than_zeroing_it(
        tmp_path, monkeypatch):
    """Absent is a missing measurement; zero is a wrong one. A zeroed
    `tb` reads as maximum sell pressure, which is the same defect one
    layer lower than the family skip above."""
    scan = _scan(tmp_path, monkeypatch)
    monkeypatch.setitem(scan.VENUES, "HYPE", "hyperliquid")
    now = D + 10 * 3600

    def hl_shaped(_i, frm, to, symbol=None, market=None):
        return [{"t": frm, "o": 30.0, "h": 31.0, "l": 29.0, "c": 30.5,
                 "v": 900.0, "vb": None, "vs": 0.0}]

    monkeypatch.setattr(scan, "CACHE_DIR", tmp_path)
    rows = scan.refresh_candles("HYPE", now, fetcher=hl_shaped)
    assert rows, "the HL branch cached nothing"
    assert all("tb" not in r for r in rows)
    assert all(r["v"] == 900.0 for r in rows)


def test_a_venue_shorter_than_the_retention_still_caches(tmp_path,
                                                         monkeypatch):
    """The bug that made HYPE invisible. DAYS_KEPT is 45 and Hyperliquid
    serves 5m about 14 days deep, so the first window the resume loop
    asked for — days 45 to 40 ago — came back empty and `break` exited
    immediately. HYPE cached ZERO candles on every run, silently, and
    nothing looked wrong because the cache simply never existed.

    The same defect emptied `archive_5m_HYPE.jsonl`: the instrument the
    archive exists FOR had never archived a candle.
    """
    scan = _scan(tmp_path, monkeypatch)
    monkeypatch.setattr(scan, "CACHE_DIR", tmp_path)
    now = D + 10 * 3600
    young = now - 3 * 86400          # the venue only knows the last 3 days

    def short_history(_i, frm, to, symbol=None, market=None):
        return [{"t": t, "o": 30.0, "h": 31.0, "l": 29.0, "c": 30.5,
                 "v": 900.0, "vb": 500.0, "vs": 400.0}
                for t in range(max(frm, young), to, S.SPAN_5M)]

    rows = scan.refresh_candles("HYPE", now, fetcher=short_history)
    assert rows, "the loop broke on the first empty window and cached nothing"
    assert rows[0]["t"] >= young


def test_the_advance_terminates_instead_of_looping(tmp_path, monkeypatch):
    """Advancing on empty must still end: a venue that serves nothing at
    all has to return an empty cache, not spin."""
    scan = _scan(tmp_path, monkeypatch)
    monkeypatch.setattr(scan, "CACHE_DIR", tmp_path)
    calls = []

    def always_empty(_i, frm, to, symbol=None, market=None):
        calls.append(frm)
        return []

    rows = scan.refresh_candles("HYPE", D + 10 * 3600, fetcher=always_empty)
    assert rows == []
    # Bounded by the retention window, not unbounded.
    assert 0 < len(calls) <= scan.DAYS_KEPT * 86400 // (1500 * S.SPAN_5M) + 2


def test_a_second_episode_the_same_day_is_not_dropped(tmp_path, monkeypatch):
    """NO DAILY CAP (2026-08-13, Vincent: « Plafond : aucun »).

    The key used to end in the DAY, so a second cascade after the US
    open on a day the morning one already fired was not merely
    unpublished — it was dropped before the journal and left no trace
    anywhere, not even in the raw arm. The denominator of what the
    detectors found was wrong too.

    The legitimate worry was one EPISODE multiplying into ten cards as
    it re-fires bar after bar, and that is what the signal instant
    dedupes.
    """
    scan = _scan(tmp_path, monkeypatch)
    morning = {"family": "t3_capitulation", "direction": "long",
               "ts": D + 9 * 3600}
    afternoon = {**morning, "ts": D + 15 * 3600}
    same_again = dict(morning)

    def key_of(setup):
        from datetime import datetime, timezone
        from openinterests.cards.schema import iso
        return ("BTC", setup["family"], "raw", setup["direction"],
                iso(datetime.fromtimestamp(setup["ts"], timezone.utc)))

    assert key_of(morning) != key_of(afternoon)   # a distinct episode emits
    assert key_of(morning) == key_of(same_again)  # the same one dedupes


def test_the_journal_key_carries_the_instant_not_the_day(tmp_path,
                                                         monkeypatch):
    """Read back off a real journal, so the writer and the reader cannot
    drift apart on what identifies a setup."""
    scan = _scan(tmp_path, monkeypatch)
    path = tmp_path / "f.jsonl"
    path.write_text(json.dumps({
        "event": "emitted",
        "card": {"card_id": "a", "asset": "BTC", "direction": "long",
                 "created_at": "2026-08-13T09:00:00Z",
                 "context": {"family": "t3_capitulation", "arm": "raw"}}})
        + "\n", encoding="utf-8")
    keys = scan._existing_keys([path])
    assert keys == {("BTC", "t3_capitulation", "raw", "long",
                     "2026-08-13T09:00:00Z")}


def test_a_setup_killed_for_missing_data_is_journalled_not_just_counted(tmp_path):
    """PHASE 1.1 — la seule vraie perte de capture (siège CTO, 4 voix
    sur 4, 2026-08-15).

    `axis_gate` ne laissait qu'un compteur dans un dict imprimé en JSON
    dans cron.log : il répond « combien » et jamais « où », donc « pas
    d'alpha » et « pas de données » restaient indiscernables.
    """
    from openinterests.intraday import dropped
    d = tmp_path / "data"
    dropped.record(d, ts=1786000000, asset="BTC", family="t3_capitulation",
                   reason="no_flow", direction="long")
    dropped.record(d, ts=1786000300, asset="ETH", family="t7_crowded",
                   reason="no_positioning", direction="short")
    dropped.record(d, ts=1786000600, asset="BTC", family="t3_capitulation",
                   reason="no_flow", direction="short")
    rows = dropped.load(d)
    assert len(rows) == 3
    # « où », pas seulement « combien »
    c = dropped.census(d)
    assert c[("BTC", "t3_capitulation", "no_flow")] == 2
    assert c[("ETH", "t7_crowded", "no_positioning")] == 1


def test_a_dropped_setup_carries_no_R_and_no_status():
    """Ce n'est PAS une carte. Trois voix sur quatre ont refusé la carte
    `raw` à axes `None` : elle contaminerait les dénominateurs et le
    résolveur. Un setup qu'on ne peut pas juger n'a ni score, ni R, ni
    résolution — et ce test tombe le jour où quelqu'un ajoute le champ
    « juste pour voir »."""
    from openinterests.intraday import dropped
    row = dropped.record("/tmp/oi-does-not-exist-ok", ts=1, asset="BTC",
                         family="t3", reason="no_flow")
    for forbidden in dropped.FORBIDDEN:
        assert forbidden not in row, forbidden
    for required in dropped.REQUIRED:
        assert required in row, required


def test_a_failed_journal_write_is_reported_not_swallowed(capsys):
    """CONSTAT [Q1/Q3] DU GATE QA.

    La donnée manquait déjà ; perdre en plus le scan serait la double
    peine, donc l'échec d'écriture ne se propage pas. Mais la première
    version rendait la ligne QUAND MÊME : l'appelant ne pouvait pas
    savoir si l'écriture avait eu lieu, et le seul témoin était un
    `print` que rien n'agrège — le journal construit pour ne plus
    confondre « pas d'alpha » et « pas de données » portait exactement
    ce défaut.
    """
    from openinterests.intraday import dropped
    assert dropped.record("/proc/impossible/nope", ts=1, asset="BTC",
                          family="t3", reason="no_flow") is None
    assert "non journalisé" in capsys.readouterr().out


def test_the_scan_counts_a_journal_write_it_could_not_make(tmp_path,
                                                           monkeypatch):
    """Et le compte remonte dans le résumé, donc dans cron.log : un
    échec que personne n'agrège est un échec silencieux."""
    from openinterests.intraday import dropped
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    monkeypatch.setattr(scan, "axis_gate", lambda *a, **k: "no_flow")
    monkeypatch.setattr(dropped, "record", lambda *a, **k: None)
    summary = scan.scan_once(
        D + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl",
        send=None, candle_fetcher=lambda *a, **k: [],
        funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    assert summary.get("dropped_unwritten", 0) > 0


def test_a_setup_the_data_gate_kills_leaves_a_line_in_the_journal(
        tmp_path, monkeypatch):
    """CONSTAT [Q5] DU GATE QA sur la première version de ce test.

    Elle lisait le TEXTE SOURCE par regex — « exactement le patron
    d'alerte muette visé par la question 5 » : un refactor la cassait
    sans toucher au comportement, et un vrai défaut passant par un
    chemin non textuel (une exception avalée) lui échappait.

    Celle-ci FAIT TOURNER LE SCAN avec un gate de données qui refuse,
    et lit le journal. C'est l'effet, pas l'invocation.
    """
    from openinterests.intraday import dropped
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    # La donnée manque : la famille ne peut PAS être jugée ici.
    monkeypatch.setattr(scan, "axis_gate", lambda *a, **k: "no_flow")
    scan.scan_once(
        D + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl",
        send=None, candle_fetcher=lambda *a, **k: [],
        funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    rows = dropped.load(tmp_path)
    assert rows, "un setup tué faute de donnée n'a laissé aucune trace"
    assert {r["reason"] for r in rows} == {"no_flow"}
    assert {r["asset"] for r in rows} == {"BTC"}
    assert all(r.get("family") for r in rows), rows
    # et il n'est PAS devenu une carte : un setup injugeable n'a ni
    # score, ni R, ni résolution
    assert not (tmp_path / "cards.jsonl").exists()
    for r in rows:
        assert "r" not in r and "status" not in r


def test_the_data_gate_is_the_only_silent_exit(tmp_path, monkeypatch):
    """La garantie « détection == émission » du siège CTO, mesurée.

    Sans gate de données, chaque setup détecté doit atterrir dans le
    journal des cartes ; avec le gate, dans celui des rejets. La somme
    des deux est la population détectée — c'est ce que le comex appelle
    la définition de population, et c'est ce qui manquait.
    """
    from openinterests.intraday import dropped
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    kw = dict(cards_path=tmp_path / "cards.jsonl",
              filtered_path=tmp_path / "filtered.jsonl",
              send=None, candle_fetcher=lambda *a, **k: [],
              funding_fetcher=lambda *a, **k: [],
              oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    scan.scan_once(D + 10 * 3600, **kw)
    emitted = [e for e in journal_mod.load_events(tmp_path / "filtered.jsonl")
               if (e.get("arm_reason") or "").startswith("2.2 raw")]
    assert emitted, "aucun setup détecté : le test ne prouverait rien"
    assert dropped.load(tmp_path) == [], "rien ne devait être rejeté ici"


def test_the_scan_journals_the_axes_the_readout_needs(tmp_path, monkeypatch):
    """FINDING [Q5] DE LA REVUE, deuxième fois aujourd'hui : la version
    précédente cherchait `'"sel_axes": detail'` dans le TEXTE SOURCE.
    Un assemblage par variable intermédiaire, ou une ligne jamais
    exécutée, la laissait verte pendant que rien n'atterrissait au
    journal.

    Ici le scan TOURNE et on lit le JSON écrit. C'est ce qui compte :
    `r_attribution` rejoue la règle de production à partir de ces axes,
    et sans eux chaque ligne retombe silencieusement dans « sans score »
    pendant que la lecture affiche « pas assez de données ».
    """
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    scan.scan_once(
        D + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl",
        send=None, candle_fetcher=lambda *a, **k: [],
        funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    events = journal_mod.load_events(tmp_path / "filtered.jsonl")
    raw = [e for e in events
           if (e.get("arm_reason") or "").startswith("2.2 raw")]
    assert raw, "aucune setup card émise : le test ne prouverait rien"
    scored = [e for e in raw
              if (e["card"].get("context") or {}).get("sel_score") is not None]
    assert scored, "aucune carte notée"
    for e in scored:
        ctx = e["card"]["context"]
        assert ctx.get("sel_axes"), (
            "une carte notée sans ses axes : la règle de production "
            "n'est pas rejouable et la lecture retombe en silence")
        assert ctx.get("sel_judged") is not None
        # la réconciliation : le score EST le compte des axes favorables
        assert ctx["sel_score"] == sum(
            1 for v in ctx["sel_axes"].values() if v is True)


def test_weekend_states_are_opt_in_and_never_change_the_weekday_chain():
    """La population du replay est ÉPINGLÉE : `build_states21` par
    défaut ne rend AUCUN état week-end (le gate 2.1 rejoue cette
    fonction — des jours ajoutés par défaut changeraient chaque chiffre
    historique en silence, la classe « lecture dérivée » du
    2026-08-15). En opt-in, le samedi apparaît marqué `weekend: True`,
    et la chaîne `regime_prior` des jours de semaine reste identique au
    mode par défaut : un état week-end la lit, ne l'alimente jamais."""
    from openinterests.intraday.context import build_states21
    days = {}
    saturday = D + 4 * S.DAY_S
    for d in range(20, -1, -1):
        day = saturday - d * S.DAY_S
        days[day] = [{"t": day + m * 60, "o": 70000.0, "h": 70020.0,
                      "l": 69980.0, "c": 70000.0, "v": 10.0, "tb": 5.0}
                     for m in range(0, 1260, 5)]
    default = build_states21(days)
    assert saturday not in default
    assert not any(st.get("weekend") for st in default.values())
    both = build_states21(days, include_weekends=True)
    assert both[saturday]["weekend"] is True
    for day, st in default.items():
        assert both[day]["regime_prior"] == st["regime_prior"], day
        assert both[day].get("weekend") is False


def test_a_saturday_pass_runs_flow_families_only_in_its_own_stratum(
        tmp_path, monkeypatch):
    """La strate week-end (2026-08-23, « go » de Vincent, round comex
    4/4) : un samedi, la cascade T3 — qui émettrait un mardi — n'émet
    RIEN (famille de session, ses références n'existent pas), le bras
    null journalise, et TOUT ce qui journalise porte le ruleset
    `intraday-2.8-weekend` plus `weekend: True` et `hour_bucket` en
    contexte. Aucun jumeau « selected » : bras brut seulement."""
    scan = _scan(tmp_path, monkeypatch)
    saturday = D + 4 * S.DAY_S
    _seed_cascade(tmp_path, base=saturday)
    _seed_funding(tmp_path, rate=0.0001)
    sent = []
    summary = scan.scan_once(
        saturday + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl",
        send=sent.append, candle_fetcher=lambda *a, **k: [],
        funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    assert summary["cards"] == 0 and sent == []
    assert not (tmp_path / "cards.jsonl").exists()
    events = journal_mod.load_events(tmp_path / "filtered.jsonl")
    assert events, "le bras null du samedi doit journaliser"
    reasons = sorted(e.get("arm_reason") or "" for e in events)
    assert not any("t3_capitulation" in r for r in reasons), reasons
    assert not any("t1_sweep" in r or "t2_absorption" in r
                   or "t4_pullback" in r or "t5_liq_sweep" in r
                   for r in reasons), reasons
    assert "2.2 null arm" in reasons
    assert not any("selected" in r for r in reasons), reasons
    for e in events:
        card = e["card"] if "card" in e else e
        assert card.get("ruleset") == "intraday-2.8-weekend", card.get(
            "ruleset")
        ctx = card.get("context") or {}
        assert ctx.get("weekend") is True
        assert isinstance(ctx.get("hour_bucket"), int)


def test_a_weekday_pass_is_untouched_by_the_weekend_stratum(
        tmp_path, monkeypatch):
    """Le cohort de semaine `intraday-2.8` continue SANS redémarrage :
    le mardi, la même cascade émet toujours son bras brut T3 sous le
    ruleset de semaine, avec `weekend: False` — les nouvelles clés de
    contexte sont additives, jamais un nouveau cohort."""
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)
    _seed_funding(tmp_path, rate=0.0001)
    scan.scan_once(
        D + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl",
        send=None, candle_fetcher=lambda *a, **k: [],
        funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    events = journal_mod.load_events(tmp_path / "filtered.jsonl")
    raw = next(e for e in events
               if e.get("arm_reason") == "2.2 raw: t3_capitulation")
    card = raw["card"] if "card" in raw else raw
    assert card.get("ruleset") == "intraday-2.8"
    ctx = card.get("context") or {}
    assert ctx.get("weekend") is False
    assert ctx.get("hour_bucket") == 9


def _seed_t6_saturday(tmp_path, saturday):
    """Le samedi porte la forme exacte que T6 fade (fixture unitaire de
    test_detect_t678 transposée au niveau du scan) : une tape qui monte
    sous achat taker agressif (delta +80/bougie) pendant que l'open
    interest FOND — personne à squeezer, l'extrême se fade. Les 20
    jours précédents alternent delta 0 / delta +80, donc le percentile
    90 vaut 80 et la fenêtre du jour (cum 80×13 ≥ 80×12) le franchit.
    Hors de la tape, tout est plat À DELTA NUL avec un OI CONSTANT :
    aucune autre fenêtre ne peut ni presser ni voir l'OI baisser."""
    import json
    rows, oi_rows = [], []
    for d in range(20, -1, -1):
        day = saturday - d * S.DAY_S
        for m in range(0, 1260, 5):
            t = day + m * 60
            i = m // 5
            if d == 0 and 540 <= m < 840:          # 09:00-14:00, la tape
                k = (m - 540) // 5
                px = 70000.0 * (1 + 0.0030 * k)
                rows.append({"t": t, "o": px, "h": px * 1.001,
                             "l": px * 0.999, "c": px, "v": 100.0,
                             "tb": 90.0})
                oi_rows.append({"t": t, "oi_btc": 1000.0 * (1 - 0.002 * k)})
            else:
                tb = 90.0 if (d > 0 and i % 2 == 0) else 50.0
                rows.append({"t": t, "o": 70000.0, "h": 70020.0,
                             "l": 69980.0, "c": 70000.0, "v": 100.0,
                             "tb": tb})
                if d == 0:
                    oi_rows.append({"t": t, "oi_btc": 880.0 if m >= 840
                                    else 1000.0})
    (tmp_path / "scan_5m_BTC.jsonl").write_text(
        "\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n",
        encoding="utf-8")
    (tmp_path / "scan_oi_BTC.jsonl").write_text(
        "\n".join(json.dumps(r, sort_keys=True) for r in oi_rows) + "\n",
        encoding="utf-8")


def test_a_flow_family_actually_emits_on_a_saturday(tmp_path, monkeypatch):
    """LE TEST POSITIF exigé par le gate QA (BLOCK du 2026-08-23,
    constats [Q1]/[Q5], tous deux fondés) : le test samedi précédent ne
    prouvait que le chemin où RIEN ne détecte — supprimer toute la
    branche d'émission week-end restait vert. Vert par absence, dans la
    livraison qui prétend fermer cette classe. Ici T6 TIRE un samedi et
    la carte écrite porte tout ce que la strate promet : bras raw,
    ruleset intraday-2.8-weekend, contexte weekend/hour_bucket,
    probe_axes capturés — et toujours aucun jumeau selected."""
    scan = _scan(tmp_path, monkeypatch)
    saturday = D + 4 * S.DAY_S
    _seed_t6_saturday(tmp_path, saturday)
    _seed_funding(tmp_path, rate=0.0001)
    scan.scan_once(
        saturday + 14 * 3600 + 300, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl",
        send=None, candle_fetcher=lambda *a, **k: [],
        funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    events = journal_mod.load_events(tmp_path / "filtered.jsonl")
    reasons = [e.get("arm_reason") or "" for e in events]
    assert "2.2 raw: t6_cvd_oi" in reasons, reasons
    assert not any("selected" in r for r in reasons), reasons
    raw = next(e for e in events
               if e.get("arm_reason") == "2.2 raw: t6_cvd_oi")
    card = raw["card"] if "card" in raw else raw
    assert card.get("ruleset") == "intraday-2.8-weekend"
    ctx = card.get("context") or {}
    assert ctx.get("weekend") is True
    assert isinstance(ctx.get("hour_bucket"), int)
    assert "probe_axes" in ctx, sorted(ctx)
    assert ctx.get("family") == "t6_cvd_oi" and ctx.get("arm") == "raw"


def test_an_x_setups_card_resolves_on_the_scan_s_local_binance_tape(
        tmp_path, monkeypatch):
    """Preuve d'EFFET du routage de venue (bras x-setups-1.0,
    2026-08-23) : une carte témoin X — entrée TOUCH, pas at_signal —
    émise dans le journal filtré se remplit et se résout sur les bougies
    Binance 5m LOCALES du scan, sans réseau. C'est le filtre étendu du
    résolveur du scan qui fait le travail ; le pipeline l'exclut
    symétriquement (épinglé côté test_x_setups)."""
    import sys as _sys
    _sys.path.insert(0, str(REPO / "analysis"))
    import x_setups as xs
    scan = _scan(tmp_path, monkeypatch)
    _seed_cascade(tmp_path)                       # tape plate 70000±20
    _seed_funding(tmp_path, rate=0.0001)
    row = {"instrument": "BTC", "direction": "long", "entry": 69990.0,
           "invalidation": 69300.0, "target": 70010.0,
           "setup_type": "range fade", "horizon_h": 12,
           "accounts": [{"handle": "@alice",
                         "post_url": "https://x.com/alice/status/1"}],
           "quote": "long 69990 stop 69300 tp 70010"}
    kept, rejected = xs.qualify([row], D + 7 * 3600, ("BTC",), tmp_path)
    # 69990 est dans [69980, 70020] : déjà touché — la garde le refuse.
    assert rejected == {"already_touched": 1}
    # On journalise donc la carte DIRECTEMENT (le chemin résolveur est ce
    # que ce test prouve, pas la garde, déjà couverte ailleurs).
    row.update({"asset": "BTC", "accounts": row["accounts"]})
    card = xs.to_card(row, D + 7 * 3600, "0633")
    from openinterests.cards.schema import iso as _iso
    from datetime import datetime as _dt, timezone as _tz
    journal_mod.emit_raw(card, _iso(_dt.fromtimestamp(D + 7 * 3600, _tz.utc)),
                         tmp_path / "filtered.jsonl", reason="x-setups raw")
    summary = scan.scan_once(
        D + 10 * 3600, cards_path=tmp_path / "cards.jsonl",
        filtered_path=tmp_path / "filtered.jsonl",
        send=None, candle_fetcher=lambda *a, **k: [],
        funding_fetcher=lambda *a, **k: [],
        oi_fetcher=lambda *a, **k: [], out=lambda *_: None)
    assert summary["resolved"] >= 1
    events = journal_mod.load_events(tmp_path / "filtered.jsonl")
    res = [e for e in events if e.get("event") == "resolved"
           and str(e.get("card_id", "")).startswith("xs-")]
    assert res, "la carte x-setups n'a pas été résolue par le scan"
    assert res[0]["status"] == "target_hit"
