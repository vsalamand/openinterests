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
    cd.end_capturing(w.capture.folder)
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
                        cd.end_capturing(cap.folder)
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


def test_the_pass_s_waits_end_at_its_last_minute_whatever_the_ceiling(monkeypatch):
    """Codex's review of 8cf3dd91: on Testnet a signed asset page open lowers the background to 61 a minute and a
    capture lasts 240 to 295 s — a market started just before the deadline could wait past the unit's limit, killed
    before its last publication. The pass's pacer waits through `bounded`: a wait that would end past DEADLINE_S + 60 s
    raises `Interrupted` (the market keeps what was published, the pass writes and ends), the closing measured within
    the rest of CLOSING_S."""
    script = _script("markets_facts")
    now = {"t": 1000.0}
    slept = []
    wait = script.bounded(1000.0, sleep=slept.append, clock=lambda: now["t"])
    now["t"] = 1000.0 + script.DEADLINE_S + 30
    wait(20)                                                         # within its last minute: waited
    with pytest.raises(mf.Interrupted):
        wait(31)                                                     # would end past it
    assert slept == [20] and script.DEADLINE_S + 60 + 17 <= script.DEADLINE_S + script.CLOSING_S
