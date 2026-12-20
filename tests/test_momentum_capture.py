"""The asset-context capture of Momentum Breakout Swing — mandate §3bis.

Written before the module. Every expected value is read off the recorded
answer (`tests/fixtures/momentum/meta_and_asset_ctxs.json`, a real
`metaAndAssetCtxs` reply of 2026-09-29 trimmed to BTC, ETH, JUP and the
delisted MATIC) or derived by hand from the mandate's numbers: a capture
every 5 minutes, kept 7 days, open interest of D−3 read at t − 72 h within
±10 minutes.
"""
from __future__ import annotations

import gzip
import json
from decimal import Decimal
from pathlib import Path

import pytest

from openinterests.market import capture as cap
from openinterests.market.hl_info import Unavailable

FIXTURE = Path(__file__).parent / "fixtures" / "momentum" / "meta_and_asset_ctxs.json"
#: 2026-09-29 12:00:00 UTC, in milliseconds.
NOON_MS = 1_790_683_200_000
MIN_MS = 60_000
DAY_MS = 86_400_000


def answer():
    return json.loads(FIXTURE.read_text())


def first_market_only(reply=None):
    """A Hyperliquid that lists only its first market, answering `reply`."""
    def post(body):
        if body["type"] == "perpDexs":
            return [None]
        return reply if reply is not None else answer()
    return post


def read_at(t_ms, reply=None):
    return cap.read(post=first_market_only(reply), clock=lambda: t_ms / 1000)


def test_a_capture_keeps_the_five_fields_of_every_listed_perpetual():
    capture = read_at(NOON_MS)
    assert capture["t_ms"] == NOON_MS
    assert capture["source"] == "metaAndAssetCtxs"
    assert sorted(capture["ctx"]) == ["BTC", "ETH", "JUP"]
    # openInterest, markPx, oraclePx, funding, dayNtlVlm — as served.
    assert capture["ctx"]["BTC"] == ["33976.86596", "84409.0", "84438.5",
                                     "0.0000125", "2336371258.2904014587"]
    assert capture["invalid"] == []


def test_a_delisted_perpetual_is_not_captured():
    assert "MATIC" not in read_at(NOON_MS)["ctx"]


@pytest.mark.parametrize("reply", [
    {"not": "a list"},
    [],
    [{"universe": [{"name": "BTC"}]}, []],            # lengths differ
    [{"no_universe": []}, []],
])
def test_an_answer_that_is_not_understood_is_unavailable(reply):
    with pytest.raises(Unavailable):
        read_at(NOON_MS, reply)


def test_a_failed_read_is_unavailable_not_an_empty_capture():
    def boom(_body):
        raise OSError("network down")
    with pytest.raises(Unavailable):
        cap.read(post=boom, clock=lambda: NOON_MS / 1000)


@pytest.mark.parametrize("field,value", [
    ("openInterest", "abc"), ("markPx", None), ("oraclePx", "0"),
    ("markPx", "-1"), ("dayNtlVlm", "NaN"), ("openInterest", "-3"),
])
def test_one_unreadable_value_drops_that_perpetual_only_and_names_it(field, value):
    reply = answer()
    reply[1][3][field] = value                     # JUP
    capture = read_at(NOON_MS, reply)
    assert sorted(capture["ctx"]) == ["BTC", "ETH"]
    assert capture["invalid"] == ["JUP"]


def test_a_negative_funding_rate_is_a_value_not_an_error():
    reply = answer()
    reply[1][3]["funding"] = "-0.0000431"
    assert read_at(NOON_MS, reply)["ctx"]["JUP"][3] == "-0.0000431"


def test_captures_append_to_one_file_per_utc_day(tmp_path):
    cap.append(tmp_path, read_at(NOON_MS))
    cap.append(tmp_path, read_at(NOON_MS + 5 * MIN_MS))
    cap.append(tmp_path, read_at(NOON_MS + DAY_MS))
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "asset-ctx-2026-09-29.jsonl.gz", "asset-ctx-2026-09-30.jsonl.gz"]
    with gzip.open(tmp_path / "asset-ctx-2026-09-29.jsonl.gz", "rt") as f:
        assert [json.loads(l)["t_ms"] for l in f] == [NOON_MS, NOON_MS + 5 * MIN_MS]


def test_the_window_rolls_after_seven_days(tmp_path):
    for d in range(10):
        cap.append(tmp_path, read_at(NOON_MS - d * DAY_MS))
    removed = cap.prune(tmp_path, now_ms=NOON_MS)
    # Today and the seven previous UTC days stay: 2026-09-22 .. 2026-09-29.
    assert sorted(p.name[10:20] for p in tmp_path.iterdir()) == [
        f"2026-09-{d:02d}" for d in range(22, 30)]
    assert sorted(removed) == ["asset-ctx-2026-09-20.jsonl.gz",
                               "asset-ctx-2026-09-21.jsonl.gz"]


def test_prune_touches_only_capture_files(tmp_path):
    (tmp_path / "notes.txt").write_text("kept")
    cap.prune(tmp_path, now_ms=NOON_MS)
    assert (tmp_path / "notes.txt").exists()


def three_days_before(offset_ms):
    """A capture of BTC at t − 72 h + offset, with a distinct open interest."""
    reply = answer()
    reply[1][0]["openInterest"] = str(30000 + offset_ms // MIN_MS)
    return read_at(NOON_MS - 3 * DAY_MS + offset_ms, reply)


def test_open_interest_of_d_minus_3_is_the_capture_closest_to_t_minus_72h(tmp_path):
    for offset in (-15, -5, 4, 12):
        cap.append(tmp_path, three_days_before(offset * MIN_MS))
    found = cap.open_interest_at(tmp_path, "BTC", NOON_MS - 3 * DAY_MS)
    assert found == (Decimal("30004"), NOON_MS - 3 * DAY_MS + 4 * MIN_MS)


def test_at_equal_distance_the_earlier_capture_is_kept(tmp_path):
    for offset in (-5, 5):
        cap.append(tmp_path, three_days_before(offset * MIN_MS))
    _, t_ms = cap.open_interest_at(tmp_path, "BTC", NOON_MS - 3 * DAY_MS)
    assert t_ms == NOON_MS - 3 * DAY_MS - 5 * MIN_MS


@pytest.mark.parametrize("offset,admitted", [(10, True), (-10, True), (11, False), (-11, False)])
def test_a_capture_is_admitted_only_within_ten_minutes(tmp_path, offset, admitted):
    cap.append(tmp_path, three_days_before(offset * MIN_MS))
    found = cap.open_interest_at(tmp_path, "BTC", NOON_MS - 3 * DAY_MS)
    assert (found is not None) is admitted


def test_a_perpetual_absent_from_the_captures_has_no_history(tmp_path):
    cap.append(tmp_path, three_days_before(0))
    assert cap.open_interest_at(tmp_path, "DOGE", NOON_MS - 3 * DAY_MS) is None


def test_a_capture_across_midnight_is_found_in_the_neighbouring_day(tmp_path):
    midnight = 1_790_640_000_000                       # 2026-09-29 00:00 UTC
    cap.append(tmp_path, read_at(midnight - 3 * MIN_MS))
    found = cap.open_interest_at(tmp_path, "ETH", midnight + 4 * MIN_MS)
    assert found == (Decimal("1175618.3924000002"), midnight - 3 * MIN_MS)


# The entry point run by the timer.

import importlib.util  # noqa: E402

_SPEC = importlib.util.spec_from_file_location(
    "momentum_capture_script",
    Path(__file__).resolve().parents[1] / "scripts" / "machine" / "momentum_capture.py")
script = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(script)


@pytest.fixture(autouse=True)
def _the_capture_s_own_reads(monkeypatch):
    """These tests time and count the capture's own reads: the funding read after it (`kept_series.fill`, waiting for
    the background's room until the next capture) is `tests/test_kept_series.py`'s."""
    monkeypatch.setattr(script.series, "FUNDING_CALLS", 0)


def _fake_time(limit: int = 200):
    """THE CAPTURE'S CLOCK AND SLEEP, ONE FAKE TIME (CI hang of #1514, 2026-11-24: the clock frozen at noon, the sleep
    real — the background's smoothing told the capture to wait for its rate, the frozen clock never let it, the job hung
    35 min): each sleep moves the clock. A GUARD THAT FAILS FAST: more than `limit` sleeps is a loop, never a wait."""
    now, slept = [NOON_MS / 1000], []

    def sleep(dt):
        slept.append(dt)
        assert len(slept) <= limit, f"the capture slept {len(slept)} times: a loop on a clock that does not move"
        now[0] += dt
    return (lambda: now[0]), sleep, slept


def test_the_entry_point_captures_and_rolls(tmp_path, capsys):
    clock, sleep, slept = _fake_time()
    rc = script.main({"OI_MOMENTUM_DIR": str(tmp_path)},
                     post=first_market_only(), clock=clock, sleep=sleep)
    assert rc == 0
    #: ITS READS SMOOTHED (at most the background's ceiling a minute, `candles._over_background`): waited for, in time
    assert sum(slept) < 60, slept
    assert (tmp_path / "asset-ctx-2026-09-29.jsonl.gz").exists()
    assert "3 perpetuals, 0 unreadable" in capsys.readouterr().out


def test_the_entry_point_refuses_without_its_directory():
    assert script.main({}, post=lambda _b: answer()) == 2


def test_the_entry_point_refuses_next_to_a_key(tmp_path):
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "HL_PRIVATE_KEY": "0xabc"}
    assert script.main(env, post=lambda _b: answer()) == 2
    assert not any(tmp_path.iterdir())


def test_an_unavailable_answer_writes_nothing(tmp_path):
    rc = script.main({"OI_MOMENTUM_DIR": str(tmp_path)}, post=lambda _b: {"bad": 1},
                     clock=lambda: NOON_MS / 1000)
    assert rc == 1
    #: No capture is written; only the shared read budget's ledger says a read was spent.
    assert [p.name for p in tmp_path.iterdir()] == ["reads"]
    assert not list(tmp_path.glob("asset-ctx-*"))



# Rules v2 (Vincent, 2026-09-30): every Hyperliquid market.

def xyz_answer():
    return [{"universe": [{"name": "xyz:TSLA", "szDecimals": 3, "deployerFeeScale": "1.0",
                           "growthMode": "enabled"},
                          {"name": "xyz:OLD", "isDelisted": True}]},
            [{"openInterest": "4471.2", "markPx": "353.24", "oraclePx": "353.02",
              "funding": "0.0000125", "dayNtlVlm": "16097130.42"}, {}]]


def all_markets(fail=()):
    def post(body):
        if body["type"] == "perpDexs":
            return [None, {"name": "xyz"}, {"name": "flx"}]
        market = body.get("dex", "first")
        if market in fail:
            raise OSError("down")
        return {"first": answer(), "xyz": xyz_answer(),
                "flx": [{"universe": []}, []]}[market]
    return post


def test_a_capture_reads_every_market_and_keeps_its_contracts_names():
    c = cap.read(post=all_markets(), clock=lambda: NOON_MS / 1000, sizes=True)
    assert c["markets"] == ["first", "xyz", "flx"] and c["unread"] == []
    assert sorted(c["ctx"]) == ["BTC", "ETH", "JUP", "xyz:TSLA"]
    assert c["ctx"]["xyz:TSLA"][4] == "16097130.42"
    assert c["sizes"]["xyz:TSLA"] == 3
    assert c["fees"]["xyz:TSLA"] == {"deployer_fee_scale": "1.0", "growth_mode": True}
    assert c["fees"]["BTC"] == {"deployer_fee_scale": None, "growth_mode": False}
    assert cap.market_of("xyz:TSLA") == "xyz" and cap.market_of("BTC") == "first"


def test_a_market_that_cannot_be_read_is_named_and_the_others_kept():
    c = cap.read(post=all_markets(fail=("xyz",)), clock=lambda: NOON_MS / 1000)
    assert c["unread"] == ["xyz"] and "BTC" in c["ctx"] and "xyz:TSLA" not in c["ctx"]


def test_no_market_readable_is_unavailable():
    with pytest.raises(Unavailable):
        cap.read(post=all_markets(fail=("first", "xyz", "flx")), clock=lambda: NOON_MS / 1000)


def test_a_name_that_is_not_of_its_market_is_refused():
    def post(body):
        if body["type"] == "perpDexs":
            return [None]
        return [{"universe": [{"name": "xyz:TSLA"}]}, [{}]]
    with pytest.raises(Unavailable):
        cap.read(post=post, clock=lambda: NOON_MS / 1000)


def test_the_previous_day_price_is_kept_beside_the_five_fields():
    """For the 24h change of the frozen UX (2026-10-05): `prevDayPx` comes in the
    same answer; the five fields that the scan unpacks stay as they are."""
    capture = read_at(NOON_MS)
    assert capture["prev_day"] == {"BTC": "83385.0", "ETH": "2685.1", "JUP": "0.34549"}
    assert len(capture["ctx"]["BTC"]) == 5
    assert cap.day_change(capture, "BTC") == Decimal("84409.0") / Decimal("83385.0") - 1
    assert cap.day_change(capture, "MATIC") is None


def test_a_missing_previous_day_price_leaves_the_change_unknown_not_zero():
    reply = answer()
    reply[1][1].pop("prevDayPx")                           # ETH
    reply[1][3]["prevDayPx"] = "0"                         # JUP: not a price
    capture = read_at(NOON_MS, reply)
    assert sorted(capture["ctx"]) == ["BTC", "ETH", "JUP"]
    assert sorted(capture["prev_day"]) == ["BTC"]
    assert cap.day_change(capture, "ETH") is None and cap.day_change(capture, "JUP") is None


def test_a_capture_within_the_hour_reuses_its_markets_and_categories_never_read_again(tmp_path):
    """Fable's decision of 2026-11-24 (option D, sized on 61 a minute): `perpDexs` and `perpCategories` read once an hour
    — a capture less than an hour old carries both (`markets`, `categories`): the next one reads its markets only (260 ->
    220 on Testnet's 11). Past the hour, or none carried: read again."""
    asked = []

    def post(body):
        asked.append(body["type"])
        if body["type"] == "perpDexs":
            return [None]
        if body["type"] == "perpCategories":
            return [["BTC", "crypto"]]
        return answer()
    clock, sleep, _slept = _fake_time()
    assert script.main({"OI_MOMENTUM_DIR": str(tmp_path)}, post=post, clock=clock, sleep=sleep) == 0
    assert asked.count("perpDexs") == 1 and asked.count("perpCategories") == 1
    asked.clear()
    assert script.main({"OI_MOMENTUM_DIR": str(tmp_path)}, post=post,
                       clock=lambda: clock() + 300, sleep=sleep) == 0
    #: THE CONTEXTS; THE CAPTURE WRITTEN, THE PREDICTED FUNDING (epic-pre-order-review, design 2.5.0, AD-94)
    assert "perpDexs" not in asked and "perpCategories" not in asked
    assert asked == ["metaAndAssetCtxs", "predictedFundings"]
    latest = cap.latest(tmp_path, now_ms=int((clock() + 300) * 1000))
    assert latest["categories"] == {"BTC": "crypto"} and latest["markets"] == [cap.FIRST]
    asked.clear()
    assert script.main({"OI_MOMENTUM_DIR": str(tmp_path)}, post=post,
                       clock=lambda: clock() + 300 + 3601, sleep=sleep) == 0
    assert asked.count("perpDexs") == 1 and asked.count("perpCategories") == 1


def test_a_capture_every_five_minutes_still_reads_its_markets_again_each_hour(tmp_path):
    """Codex code review of 5b20ff30 [P2]: the hour counted from the latest capture, each one inheriting the markets
    renewed it — `perpDexs` and `perpCategories` never read again while captures ran. The hour counts from when they
    were READ (`known_ms`): captures every 5 minutes for 125 minutes read them at 0, 60 and 120 minutes."""
    asked = []

    def post(body):
        asked.append(body["type"])
        if body["type"] == "perpDexs":
            return [None]
        if body["type"] == "perpCategories":
            return [["BTC", "crypto"]]
        return answer()
    now = [NOON_MS / 1000]
    start = now[0]

    def sleep(dt):
        now[0] += dt
    for k in range(26):                                     # 0 to 125 minutes
        now[0] = max(now[0], start + 300 * k)
        assert script.main({"OI_MOMENTUM_DIR": str(tmp_path)}, post=post, clock=lambda: now[0], sleep=sleep) == 0
    assert asked.count("perpDexs") == 3 and asked.count("perpCategories") == 3, asked.count("perpDexs")


def test_a_day_file_cut_short_never_stops_the_next_capture(tmp_path):
    """Codex code review of d6761de9 [P2]: the markets taken from the latest capture — a day file cut short by a capture
    killed mid-write raised (`EOFError`) before anything was read, every capture after it failing. Unreadable: the
    markets read again, the capture written."""
    clock, sleep, _slept = _fake_time()
    assert script.main({"OI_MOMENTUM_DIR": str(tmp_path)}, post=first_market_only(), clock=clock, sleep=sleep) == 0
    (day,) = tmp_path.glob("asset-ctx-*.jsonl.gz")
    day.write_bytes(day.read_bytes()[:-9])                  # its last write cut short
    assert script.main({"OI_MOMENTUM_DIR": str(tmp_path)}, post=first_market_only(),
                       clock=lambda: clock() + 300, sleep=sleep) == 0


def test_reused_markets_are_never_older_than_an_hour_when_written_whatever_the_capture_s_waits(tmp_path):
    """Codex adversarial review of ce326595 [medium]: `known_ms` stamped after the market loop, the reuse judged at the
    start only — a paced capture published names 3 639 s old. Stamped when `perpDexs` is read; reused only while they
    stay under the hour through the capture's longest run (CAPTURE_RUN_MS), so never older than an hour once written."""
    asked = []

    def post(body):
        asked.append(body["type"])
        if body["type"] == "perpDexs":
            return [None]
        if body["type"] == "perpCategories":
            return [["BTC", "crypto"]]
        return answer()
    now = [NOON_MS / 1000]

    def sleep(dt):
        now[0] += dt
    real_read = cap.read

    def slow_read(**k):                                     # each request paced 20 s, as at 61 a minute
        post_ = k["post"]

        def paced(body):
            now[0] += 20
            return post_(body)
        return real_read(**dict(k, post=paced))
    script.cap.read = slow_read
    try:
        assert script.main({"OI_MOMENTUM_DIR": str(tmp_path)}, post=post, clock=lambda: now[0], sleep=sleep) == 0
        first = cap.latest(tmp_path, now_ms=int(now[0] * 1000))
        assert first["known_ms"] == NOON_MS + 20_000 and first["known_ms"] < first["t_ms"]   # when perpDexs answered
        now[0] = first["known_ms"] / 1000 + 3600 - 200      # 200 s left of its hour, a run longer than that
        asked.clear()
        assert script.main({"OI_MOMENTUM_DIR": str(tmp_path)}, post=post, clock=lambda: now[0], sleep=sleep) == 0
        assert asked.count("perpDexs") == 1             # read again: reused, they would be written past the hour
        last = cap.latest(tmp_path, now_ms=int(now[0] * 1000))
        assert last["t_ms"] - last["known_ms"] < cap.KNOWN_MS
    finally:
        script.cap.read = real_read
