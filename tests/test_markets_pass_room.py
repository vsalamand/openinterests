"""MARKETS' HOURLY PASS GETS ITS ROOM BACK (the coordinator, 2026-11-24, after #1522: « every hour is fine for computed
indicators » — every market's facts at most about an hour old; the 16:20 pass valued 320 of 356 markets, weight 7 595,
about 140 a minute, stopped at 54 min). Background readers only — no ceiling changed, nothing of the entries or exits:
- a capture that ENDS removes its marker at once (`candles.end_capturing`): the pass reads at its next ask, not 20 s
  later; a capture killed still frees it after CAPTURE_S (tests/test_capture_own_slice.py);
- the pass's deadline what its unit's 3 540 s allow, its closing work measured on the VPS kept;
- its weekly renewals the fewest that keep every market renewed within its week, one pass in four renewing nothing.

The proof: the real SharedPacer on a driven clock, a capture every five minutes beside it, 356 markets — the pass
complete within its deadline at Testnet's 200 and Mainnet's 190."""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

from openinterests.market import candles as cd
from openinterests.market import markets_facts as mf
from tests.test_capture_own_slice import World

ROOT = Path(__file__).resolve().parents[1]
H, MIN = 3_600, 60


def _script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "machine" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# -- 1. the capture's marker, removed as it ends --------------------------------------------------------------------

def test_a_capture_that_ends_frees_the_pass_at_its_next_ask(tmp_path, monkeypatch):
    """Its marker removed as its last read is done: the pass reads again within the background's own smoothing after
    the capture's burst (measured: 4.5 s) — not CAPTURE_S (20 s) later, as it did."""
    monkeypatch.setenv("OI_NETWORK", "testnet")
    w = World(tmp_path, False)
    w.run_capture(reads=11)
    w.capture.end_capture()
    ended = w.t
    for _ in range(int((cd.CAPTURE_S + 5) * 2)):
        w.tick()
    again = [x for x in w.passed if x > ended]
    assert again and again[0] - ended < cd.CAPTURE_S / 2, (again[:1], ended)


@pytest.mark.parametrize("fails", [False, True])
def test_the_capture_removes_its_marker_whether_its_read_succeeds_or_fails(tmp_path, monkeypatch, fails):
    """The capture's script (`scripts/machine/momentum_capture.py`): its marker gone once its read is over — done, or
    failed by an answer it sees (`Unavailable`)."""
    capture = _script("momentum_capture")
    from openinterests.market.hl_info import Unavailable
    seen = {}

    def read(*, post, clock, known, pacer):
        pacer.spend(20)                                     # it ran: its marker written
        seen["marked"] = cd.capturing(pacer.folder, clock())
        if fails:
            raise Unavailable("metaAndAssetCtxs: down")
        return {"t_ms": int(clock() * 1000), "ctx": {}, "invalid": []}
    monkeypatch.setattr(capture.cap, "read", read)
    monkeypatch.setattr(capture.cap, "append", lambda root, c: Path(root) / "c.jsonl.gz")
    monkeypatch.setattr(capture.cap, "prune", lambda root, now_ms: [])
    code = capture.main({"OI_MOMENTUM_DIR": str(tmp_path)})
    assert code == (1 if fails else 0) and seen["marked"] is True
    assert not (tmp_path / "reads" / cd.CAPTURING).exists()


# -- 2. the deadline -------------------------------------------------------------------------------------------------

def test_the_deadline_is_what_the_unit_allows_its_closing_and_a_last_market_kept():
    """MEASURED ON THE VPS (journal of 2026-11-24, every pass of the day): the unit starts at :20:00, its first line
    about 3 s later; the verdict 0 to 14 s past the deadline (the market started before it, the trade ideas' and the
    table's writes) and the unit done within the second. Kept: those 17 s and a minute, and a last market renewed
    behind a capture (four whole reads, 124, at 200 a minute: 37 s, behind a capture's 66 s) — CLOSING_S, 120 s."""
    script = _script("markets_facts")
    unit = (ROOT / "deploy" / "openinterests-markets-facts.service").read_text()
    limit = int(re.search(r"^TimeoutStartSec=(\d+)$", unit, re.M).group(1))
    assert script.CLOSING_S >= 14 + 3 + 60 and script.CLOSING_S >= 37 + 66
    assert script.DEADLINE_S + script.CLOSING_S <= limit
    assert script.DEADLINE_S >= 57 * MIN                              # what the unit allows, used


# -- 3. the renewals -------------------------------------------------------------------------------------------------

def test_the_weekly_renewals_are_the_fewest_that_renew_every_market_within_its_week():
    """A series read whole again after a week (`REFRESH_MS`): 356 markets over 168 passes a week need 2.1 a pass; one
    pass in four renewing nothing (incomplete before reaching them), 2.8 — so 3. Seven was a ceiling for the heavy
    hour's deadline (2026-11-03), each renewal 124 of weight the pass no longer has."""
    passes = 7 * 24
    assert mf.REFRESH_MS == 7 * 86_400_000
    assert mf.RENEW_PER_PASS * passes * 3 // 4 >= 356
    assert (mf.RENEW_PER_PASS - 1) * passes * 3 // 4 < 356             # the fewest


# -- 4. the proof: the real pacer, a capture every five minutes, 356 markets ---------------------------------------------

CAPTURE_EVERY = 5 * MIN


def simulate(root, net, monkeypatch, *, ends=True, renewals=None, deadline=None) -> dict:
    """One pass of 356 markets from :20:00 — its renewals first (four whole reads each: 26, 26, 26, 46), then a 1h tail
    of 21 each — on the real SharedPacer under its share and the background's ceiling, a capture every five minutes
    on the grid (13 reads of 20 at the hour's first, 11 otherwise), each read taking half a second. Returns when the
    pass ended, its weight, the captures'."""
    monkeypatch.setenv("OI_NETWORK", net)
    renewals = mf.RENEW_PER_PASS if renewals is None else renewals
    deadline = _script("markets_facts").DEADLINE_S if deadline is None else deadline
    t0 = 1_800_000_000.0 // H * H + 20 * MIN
    clock = {"t": t0}
    now = lambda: clock["t"]                                              # noqa: E731
    pass_ = cd.pacer_for(root, "markets-facts", clock=now, budget_per_min=600, share=cd.PASS_SHARE)
    cap = cd.pacer_for(root, "capture", clock=now)
    reads = [26, 26, 26, 46] * renewals + [21] * (356 - renewals)
    i, pass_at = 0, t0
    captures, cap_reads, cap_at, cap_spent = [], [], t0, 0
    while i < len(reads):
        if clock["t"] - t0 > deadline:
            break
        if not cap_reads and cap_at <= pass_at:
            first = int(cap_at) % H < CAPTURE_EVERY
            cap_reads = [20] * (13 if first else 11)
            captures.append(cap_at)
        if cap_reads and cap_at <= pass_at:
            clock["t"] = cap_at
            wait = cap._try(cap_reads[0])
            if wait is None:
                cap_spent += cap_reads.pop(0)
                cap_at = clock["t"] + 0.5
                if not cap_reads:
                    if ends:
                        cap.end_capture()
                    cap_at = (int(clock["t"]) // CAPTURE_EVERY + 1) * CAPTURE_EVERY
            else:
                cap_at = clock["t"] + min(wait, cd.CAPTURE_ASK_S)
            continue
        clock["t"] = pass_at
        wait = pass_._try(reads[i])
        if wait is None:
            i += 1
            pass_at = clock["t"] + 0.5
        else:
            pass_at = clock["t"] + min(wait, cd.CAPTURE_ASK_S)
    return {"complete": i == len(reads), "minutes": (clock["t"] - t0) / MIN, "weight": sum(reads[:i]),
            "needed": sum(reads), "capture": cap_spent, "deadline": deadline / MIN}


@pytest.mark.parametrize("net, ceiling", [("testnet", 200), ("mainnet", 190)])
def test_the_pass_is_complete_within_its_deadline_beside_a_capture_every_five_minutes(tmp_path, monkeypatch, net,
                                                                                      ceiling):
    assert cd.background_share(tmp_path / "reads", 0.0, net) == ceiling
    got = simulate(tmp_path / "now", net, monkeypatch)
    before = simulate(tmp_path / "before", net, monkeypatch, ends=False, renewals=7, deadline=54 * MIN)
    margin_min = got["deadline"] - got["minutes"]
    rate = got["weight"] / got["minutes"]
    print(f"{net} ({ceiling}): complete in {got['minutes']:.1f} min of {got['deadline']:.0f}, weight {got['weight']} "
          f"(captures {got['capture']}), {rate:.0f} a minute; margin {margin_min:.1f} min ≈ {margin_min * rate:.0f} "
          f"units — before: {'complete' if before['complete'] else 'INCOMPLETE'} at {before['minutes']:.1f} min, "
          f"{before['weight']} of {before['needed']}")
    #: MEASURED HERE: complete in 54.6 min of 57 on Testnet (2.4 min, about 345 units), 54.8 on Mainnet (2.2, 308);
    #: before, incomplete at 54 min (7 525 then 7 273 of 8 197) — the VPS's 16:20 pass, 7 595 at about 140 a minute
    assert got["complete"] and margin_min >= 2
    assert not before["complete"] or before["minutes"] > got["minutes"]


def test_a_capture_removes_only_its_own_marker(tmp_path, monkeypatch):
    """Codex's adversarial review of 1994b139: the marker an instant only, its removal unconditional — a capture ending
    after another one marked would free the background under the living one. Each capture removes the marker it wrote
    and no other (under the window's lock). Two captures never overlap in production: one unit, which systemd never
    starts again while it runs; a stray one is harmless."""
    monkeypatch.setenv("OI_NETWORK", "testnet")
    now = {"t": 1_800_000_000.0}
    a = cd.pacer_for(tmp_path, "capture", clock=lambda: now["t"])
    b = cd.pacer_for(tmp_path, "capture", clock=lambda: now["t"])
    assert a._try(20) is None
    now["t"] += 3
    assert b._try(20) is None                                        # B marks after A
    a.end_capture()                                                  # A ends: B's marker stays
    assert cd.capturing(a.folder, now["t"])
    b.end_capture()
    assert not cd.capturing(a.folder, now["t"])


def test_every_outbound_read_of_the_pass_ends_before_its_publication(tmp_path, monkeypatch):
    """Codex's adversarial review of 1994b139: bounding the pacer's waits left the reads themselves — a renewed market
    admitted at the last minute, four requests of up to 20 s each, ended past the unit's limit, before publication.
    Every outbound read — Hyperliquid's, Binance's spot and USDⓈ-M, the other sources — starts only if its longest
    (READ_S) ends by LAST_S; past it, `Interrupted`: the pass publishes what it valued and ends. Driven clock, every
    response 19.9 s long."""
    script = _script("markets_facts")
    clock = {"t": 0.0}
    t0 = 0.0
    due = script.guard(t0, clock=lambda: clock["t"])
    from tests.test_markets_ws_serve import Rest, _perps, _spot

    def slow(fn):
        def call(*a, **k):
            clock["t"] += 19.9
            return fn(*a, **k)
        return script.guarded(call, due)
    rest = Rest()
    clock["t"] = script.DEADLINE_S - 5                               # the last market starts just before the deadline
    stop = lambda: clock["t"] - t0 > script.DEADLINE_S               # noqa: E731
    mf.run(tmp_path, [f"C{i:02d}" for i in range(4)], now_ms=1_795_406_400_000, read=slow(rest),
           daily_read=slow(rest), spot_rows=slow(_spot), perps_rows=slow(_perps), stop=stop, renew_per_pass=4)
    assert (tmp_path / mf.FILE).exists()                              # published
    assert clock["t"] - t0 <= script.LAST_S <= 3540 - 17              # every read ended by LAST_S; closing after


def test_the_pass_s_waits_end_at_its_last_minute_whatever_the_ceiling(monkeypatch):
    """Codex's review of 8cf3dd91: on Testnet a signed asset page open lowers the background to 61 a minute and a
    capture lasts 240 to 295 s — a market started just before the deadline could wait past the unit's limit, killed
    before its last publication. The pass's pacer waits through `bounded`: a wait that would leave no room for a read
    (READ_S) before LAST_S raises `Interrupted`."""
    script = _script("markets_facts")
    now = {"t": 1000.0}
    slept = []
    wait = script.bounded(1000.0, sleep=slept.append, clock=lambda: now["t"])
    now["t"] = 1000.0 + script.LAST_S - script.READ_S - 25
    wait(25)                                                         # a read still fits after it: waited
    with pytest.raises(mf.Interrupted):
        wait(26)                                                     # it would not
    assert slept == [25] and script.DEADLINE_S < script.LAST_S


def test_every_market_is_renewed_within_its_week_in_steady_state_and_said_after_a_synchronized_fill():
    """Codex's adversarial review of 1994b139: three a pass is a capacity, not an age. Simulated over six weeks, one pass
    in four renewing nothing, a series due once seven days old, at most RENEW_PER_PASS renewed a pass (the oldest due
    first): in steady state (ages spread) no full read older than seven days and five hours; after a universe filled in
    one evening (every series due together), the last renewed about RENEW_PER_PASS-bound later — said, printed."""
    week, hour = 7 * 24, 1

    def run(ages):
        last, worst = list(ages), 0
        for n in range(6 * week):
            due = sorted((i for i, a in enumerate(last) if n - a >= week), key=lambda i: last[i])
            if n % 4 != 3:
                for i in due[:mf.RENEW_PER_PASS]:
                    worst = max(worst, n - last[i])
                    last[i] = n
        return worst
    steady = run([-(i * week) // 356 for i in range(356)])
    synchronized = run([0] * 356)
    print(f"renewal age: steady {steady / 24:.2f} days, after a synchronized fill {synchronized / 24:.1f} days")
    assert steady <= week + 5 * hour
    assert synchronized <= week + 356 * 4 // (3 * mf.RENEW_PER_PASS) + 1


def test_each_request_of_another_source_is_guarded_and_its_interruption_never_absorbed(monkeypatch):
    """Codex's review of 98f7557b (P1): a column's other source — `markets_sources.binance_perps` — makes up to five
    requests of up to 25 s each and goes on past their failures; guarded at its entry only, admitted at 3 490 s it
    could end at 3 615 s, past the unit's limit. Each of its requests is guarded with its own timeout (the readers'
    `getter`, `data.http.get_json`), and `Interrupted` is not an `Exception`: no reader's generic handler absorbs it."""
    assert not issubclass(mf.Interrupted, Exception)
    script = _script("markets_facts")
    clock = {"t": 0.0}
    from openinterests.data import http

    def get_json(url, *a, **k):
        clock["t"] += 24.9                                           # every response at its timeout's edge
        return []
    monkeypatch.setattr(http, "get_json", get_json)
    readers = script.sources(script.guard(0.0, clock=lambda: clock["t"]))
    clock["t"] = script.LAST_S - 60
    with pytest.raises(mf.Interrupted):
        readers["Binance"]("BTC", 1_795_406_400_000, {"price_change", "oi_change", "funding"})
    assert clock["t"] <= script.LAST_S


def test_an_interruption_in_the_trade_ideas_callback_still_publishes_the_pass(tmp_path):
    """Codex's review of 11fa20a6 (P2): the trade ideas' judge reads the size decimals with the pass's bounded pacer
    (`_ideas.sizes`); its `Interrupted`, no longer an `Exception`, escaped `on_valued` outside the pass's handler and
    ended it before its publication. The market valued keeps its facts; the pass publishes and ends."""
    from tests.test_markets_ws_serve import Rest, _perps, _spot
    calls = []

    def on_valued(coin, r, got, t):
        calls.append(coin)
        if len(calls) == 2:
            raise mf.Interrupted("its wait past the pass's last read")
    doc = mf.run(tmp_path, ["A", "B", "C"], now_ms=1_795_406_400_000, read=Rest(), daily_read=Rest(),
                 spot_rows=_spot, perps_rows=_perps, on_valued=on_valued)
    assert calls == ["A", "B"] and set(doc["markets"]) == {"A", "B"}
    assert mf.load(tmp_path)["markets"].keys() == {"A", "B"} and doc["complete"] is False


def test_the_trade_ideas_size_decimals_read_guarded_request_by_request(monkeypatch):
    """Codex's review of 81a0d148 (P2): the trade ideas' size decimals (`capture.read(sizes=True)`, several requests)
    read with the pass's pacer only: admitted at once, slow answers could carry it past the unit's limit. Each of its
    requests is guarded (`read_sizes`, its `post`), its interruption never absorbed."""
    script = _script("markets_facts")
    clock = {"t": 0.0}
    seen = {}

    def read(*, post, sizes, pacer):
        seen["sizes"] = sizes
        for _ in range(5):
            clock["t"] += 19.9
            post({"type": "metaAndAssetCtxs"})
        return {"sizes": {"BTC": 5}}
    monkeypatch.setattr(script, "_capture_read", read)
    monkeypatch.setattr(script, "post_json", lambda body: [])
    due = script.guard(0.0, clock=lambda: clock["t"])
    clock["t"] = script.LAST_S - 60
    with pytest.raises(mf.Interrupted):
        script.read_sizes(pacer=None, due=due)
    assert seen["sizes"] is True and clock["t"] <= script.LAST_S
