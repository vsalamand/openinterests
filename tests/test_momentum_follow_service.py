"""The follow service, the WebSocket framing and the entry point — mandate
§3bis. No network: a fake feed, a fake clock and a fake REST `post`.

The fiche is the shared example (`tests/fixtures/momentum/plan_example.json`,
Coin A: entry 3.500 at 2026-10-02 00:00:31 UTC, stop 3.180, 1 R $75.00,
size 234.37, +2 R 4.140).
"""
from __future__ import annotations

import copy
import gzip
import importlib.util
import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.ideas import follow, follow_service as fs
from openinterests.orders import record
from openinterests.market import ws

S, H, H4 = 1_000, 3_600_000, 14_400_000
EXAMPLE = json.loads((Path(__file__).parent / "fixtures" / "momentum" /
                      "plan_example.json").read_text())
E = record.ms(EXAMPLE["entry"]["at"])
PID = EXAMPLE["plan_id"]


class Clock:
    """ONE FAKE TIME FOR THE SERVICE AND ITS READ BUDGET (CI hang of #1514, 2026-11-24: the clock still, the sleep real —
    the follow told to wait for the background's rate slept for ever): its sleep moves it."""

    def __init__(self, ms):
        self.ms = ms

    def __call__(self):
        return self.ms / 1000

    def sleep(self, seconds):
        self.ms += seconds * 1000


def message(coin, mark, oracle=None):
    return {"channel": "activeAssetCtx",
            "data": {"coin": coin, "ctx": {"markPx": str(mark), "oraclePx": str(oracle or mark)}}}


class Rest:
    """candleSnapshot (4h) and fundingHistory from dicts."""

    def __init__(self, rates=None):
        self.rates = rates or {}
        self.calls = []

    def __call__(self, body):
        self.calls.append(body["type"])
        if body["type"] == "fundingHistory":
            return [{"coin": body["coin"], "fundingRate": str(r), "premium": "0",
                     "time": h + 17} for h, r in sorted(self.rates.items())]
        return []


def service(tmp_path, fiche=None, rates=None, at=E):
    store = record.Store(tmp_path)
    store.save(fiche or copy.deepcopy(EXAMPLE))
    clock = Clock(at)
    svc = fs.FollowService(tmp_path, post=Rest(rates), clock=clock, sleep=clock.sleep)
    svc.reload(at)
    return svc, clock, store


def stream(svc, clock, marks, *, start, step=S, oracle=None):
    t = start
    for m in marks:
        clock.ms = t
        svc.handle(message("COINA", m, oracle), t)
        svc.tick(t)
        t += step
    return t


def test_messages_are_followed_recorded_and_written_into_a_valid_fiche(tmp_path):
    svc, clock, store = service(tmp_path)
    end = stream(svc, clock, [3.5] * 30, start=E + S)
    svc.flush(end, force=True)
    fiche = store.load(PID)
    assert record.validate(fiche) == []
    assert fiche["follow"]["observations"] == 30
    assert fiche["follow"]["median_interval_s"] == "1" and fiche["status"] == "active"
    with gzip.open(tmp_path / "follow" / PID / "stream-2026-10-02.jsonl.gz", "rt") as f:
        assert len(f.readlines()) == 30
    minutes = (tmp_path / "follow" / PID / "minutes.jsonl").read_text().splitlines()
    first = json.loads(minutes[0])
    assert first["minute"] == "2026-10-02T00:00:00.000Z" and first["count"] == 28    # 00:00:32 … 00:00:59


def test_a_stop_closes_the_fiche_and_its_result_is_final_without_a_funding_hour(tmp_path):
    svc, clock, store = service(tmp_path)
    end = stream(svc, clock, [3.5, 3.4, 3.17], start=E + S)
    svc.flush(end, force=True)
    fiche = store.load(PID)
    assert fiche["status"] == "closed"
    assert fiche["result"]["exit"] == {"reason": "initial stop",
                                       "at": "2026-10-02T00:00:34.000Z", "price": "3.17"}
    assert fiche["result"]["state"] == "final"
    assert [e["kind"] for e in fiche["events"]][-2:] == ["exit", "outcome"]
    assert PID not in svc.tracked


def test_a_funding_rate_read_late_turns_a_provisional_result_final(tmp_path):
    svc, clock, store = service(tmp_path, rates={})
    # one message per second over 01:00 UTC, then the stop
    t = stream(svc, clock, [3.5] * 3600, start=E + S)
    t = stream(svc, clock, [3.17], start=t)
    svc.flush(t, force=True)
    fiche = store.load(PID)
    assert fiche["result"]["state"] == "provisional"
    assert fiche["result"]["missing"] == ["funding rate 2026-10-02T01:00:00.000Z"]
    assert PID in svc.watch
    svc.post.rates = {E - 31 * S + H: D("0.0000125")}      # 01:00, published later
    later = t + H + S
    clock.ms = later
    svc.tick(later)
    svc.flush(later, force=True)
    fiche = store.load(PID)
    assert fiche["result"]["state"] == "final" and fiche["result"]["funding_usd"] is not None
    assert PID not in svc.watch


def test_a_dropped_connection_makes_the_outcome_incomplete(tmp_path):
    svc, clock, store = service(tmp_path)
    t = stream(svc, clock, [3.5] * 3, start=E + S)
    svc.dropped(t)
    t = stream(svc, clock, [3.6] * 3, start=t + S)
    svc.flush(t, force=True)
    fiche = store.load(PID)
    assert fiche["result"]["state"] == "incomplete"
    assert fiche["follow"]["interruptions"][0]["effect"] == "incomplete"
    assert record.validate(fiche) == []


def test_a_restart_replays_the_stream_to_the_same_state(tmp_path):
    svc, clock, store = service(tmp_path)
    t = stream(svc, clock, [3.5] * 20, start=E + S)
    svc.flush(t, force=True)
    restarted = Clock(t)
    again = fs.FollowService(tmp_path, post=Rest(), clock=restarted, sleep=restarted.sleep)
    again.reload(t)
    assert again.tracked[PID].ref.observations == 20
    assert again.tracked[PID].ref.incomplete is None
    # The restart's own silence is an interruption, like any other.
    again.handle(message("COINA", 3.5), t + 30 * S)
    assert again.tracked[PID].ref.incomplete is not None


def test_a_declared_execution_is_followed_from_its_instant(tmp_path):
    svc, clock, store = service(tmp_path)
    t = stream(svc, clock, [3.512] * 20, start=E + S)
    svc.flush(t, force=True)

    def declare(f):
        f["execution"] = {"state": "declared",
                          "suggested": f["execution"]["suggested"],
                          "declared": {"at": record.iso(E + 10 * S), "entry_price": "3.512",
                                       "size": "250.00", "confirmed_at": record.iso(t), "venue": "Hyperliquid Mainnet", "off_plan": []},
                          "risk_taken_usd": "83.00", "risk_taken_pct": "0.83", "sales": []}
        return f
    store.update(PID, declare)
    svc.reload(t)
    assert svc.tracked[PID].trade is not None
    t = stream(svc, clock, [3.3, 3.17], start=t)
    svc.flush(t, force=True)
    fiche = store.load(PID)
    assert fiche["trade_result"]["exit"]["reason"] == "initial stop"
    # (3.17 − 3.512) × 250 = −85.5; fees 0.00045 × 250 × 6.682 = 0.751725
    assert D(fiche["trade_result"]["net_usd"]) == D("-86.251725")
    assert D(fiche["trade_result"]["final_r_net"]) == (D("-86.251725") / D("83.00")).quantize(
        D("0.0001"))
    assert any(e["detail"].startswith("taken trade:") for e in fiche["events"])
    assert record.validate(fiche) == []


def test_new_events_give_step_4_the_plus_2r_and_the_end(tmp_path):
    before = copy.deepcopy(EXAMPLE)
    after = copy.deepcopy(EXAMPLE)
    after["events"] += [{"kind": "trailing_update", "at": "2026-10-03T00:00:00.000Z", "detail": "x"},
                        {"kind": "plus_2r", "at": "2026-10-03T00:00:01.000Z", "detail": "+2 R"},
                        {"kind": "outcome", "at": "2026-10-04T00:00:00.000Z", "detail": "plan: final"}]
    assert [e["kind"] for e in follow.new_events(before, after)] == ["plus_2r", "outcome"]


def test_plus_2r_waits_for_its_candle_then_resumes_on_the_next_read(tmp_path):
    svc, clock, store = service(tmp_path)
    t = stream(svc, clock, [3.5, 4.2], start=E + S)
    leg = svc.tracked[PID].ref
    assert leg.waiting_for is not None and not leg.trailing_active
    opening = leg.waiting_for
    svc.candles["COINA"] = {opening - i * H4: {"o": D("4"), "h": D("4"), "l": D("3.9"),
                                               "c": D("4")} for i in range(12)}
    svc.last_candles = t - 60 * S           # force a poll, served by the dict already set
    svc.post = lambda body: [] if body["type"] == "candleSnapshot" else []
    svc.tick(t + 31 * S)
    assert leg.trailing_active and leg.level == D("4")


# The feed, over a fake connection.

class FakeConnection:
    def __init__(self, script, clock):
        self.script, self.clock = list(script), clock
        self.sent = []

    def subscribe(self, coin):
        self.sent.append(("subscribe", coin))

    def unsubscribe(self, coin):
        self.sent.append(("unsubscribe", coin))

    def ping(self):
        self.sent.append(("ping",))

    def recv(self, timeout=1.0):
        if not self.script:
            raise ws.Dropped("end of script")
        t, item = self.script.pop(0)
        self.clock.ms = t
        if item == "drop":
            raise ws.Dropped("test")
        return item

    def close(self):
        pass


def test_the_loop_subscribes_pings_and_reconnects_after_a_drop(tmp_path):
    svc, clock, store = service(tmp_path)
    first = FakeConnection([(E + i * S, message("COINA", 3.5)) for i in range(1, 8)]
                           + [(E + 8 * S, "drop")], clock)
    second = FakeConnection([(E + 9 * S, message("COINA", 3.5))], clock)
    conns = [first, second]
    svc.connect = lambda: conns.pop(0)
    svc.run(stop=lambda: not conns and not second.script)
    assert ("subscribe", "COINA") in first.sent and ("ping",) in first.sent
    assert ("subscribe", "COINA") in second.sent
    fiche = store.load(PID)
    assert fiche["follow"]["observations"] == 8
    assert fiche["result"]["state"] == "incomplete"


# The WebSocket framing.

def test_a_client_frame_is_masked_and_reads_back():
    frame = ws.encode(b'{"method":"ping"}', mask=b"\x01\x02\x03\x04")
    assert frame[0] == 0x81 and frame[1] & 0x80
    data = bytearray(frame)
    pos = [0]

    def read(n):
        out = bytes(data[pos[0]:pos[0] + n])
        pos[0] += n
        return out
    assert ws.read_frame(read) == (True, 1, b'{"method":"ping"}')


def test_long_frames_use_the_extended_length():
    payload = b"x" * 70_000
    frame = ws.encode(payload, mask=b"\x00\x00\x00\x00")
    assert frame[1] & 0x7F == 127
    pos = [0]

    def read(n):
        out = frame[pos[0]:pos[0] + n]
        pos[0] += n
        return out
    assert ws.read_frame(read)[2] == payload


class FakeSocket:
    def __init__(self, incoming):
        self.incoming, self.sent = bytearray(incoming), bytearray()

    def recv(self, n):
        out = bytes(self.incoming[:n])
        del self.incoming[:n]
        return out

    def sendall(self, data):
        self.sent += data

    def pending(self):
        return 1                    # always "readable": an empty read means closed

    def close(self):
        pass


def server_frame(opcode, payload):
    return bytes([0x80 | opcode, len(payload)]) + payload


def test_a_ping_is_answered_and_the_text_message_decoded():
    sock = FakeSocket(server_frame(0x9, b"hi") + server_frame(0x1, b'{"channel":"pong"}'))
    conn = ws.Connection(sock)
    assert conn.recv(0) == {"channel": "pong"}
    assert sock.sent[0] == 0x8A                       # the pong
    with pytest.raises(ws.Dropped):
        conn.recv(0)                                  # closed: nothing more to read


def test_a_close_frame_is_a_drop():
    conn = ws.Connection(FakeSocket(server_frame(0x8, b"")))
    with pytest.raises(ws.Dropped):
        conn.recv(0)


# The entry point.

_SPEC = importlib.util.spec_from_file_location(
    "momentum_follow_script",
    Path(__file__).resolve().parents[1] / "scripts" / "machine" / "momentum_follow.py")
script = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(script)


def test_the_entry_point_refuses_without_its_directory():
    assert script.main({}) == 2


def test_the_entry_point_refuses_next_to_a_key(tmp_path):
    assert script.main({"OI_MOMENTUM_DIR": str(tmp_path), "COINGECKO_API_KEY": "x"}) == 2


def test_the_entry_point_runs_the_service_it_is_given(tmp_path):
    seen = {}

    class Fake:
        def __init__(self, root):
            seen["root"] = root

        def run(self, stop):
            seen["ran"] = True
    assert script.main({"OI_MOMENTUM_DIR": str(tmp_path)}, service=Fake) == 0
    assert seen == {"root": str(tmp_path), "ran": True}


# The heartbeat the scan reads before issuing any plan (record.follow_running).

def test_the_loop_writes_a_heartbeat_connected_then_disconnected_after_a_drop(tmp_path):
    svc, clock, store = service(tmp_path)
    beats = []
    first = FakeConnection([(E + i * S, message("COINA", 3.5)) for i in range(1, 8)]
                           + [(E + 8 * S, "drop")], clock)
    conns = [first]
    svc.connect = lambda: conns.pop(0) if conns else (_ for _ in ()).throw(ws.Dropped("no"))
    original = record.write_heartbeat

    def spy(root, **kw):
        beats.append(kw)
        original(root, **kw)
    record.write_heartbeat, restore = spy, original
    try:
        svc.run(stop=lambda: len(beats) >= 1 and not beats[-1]["connected"]
                and not first.script)
    finally:
        record.write_heartbeat = restore
    assert any(b["connected"] and b["followed"] == 1 for b in beats)
    # the latest mark of the followed coin rides with the heartbeat (the card shows it)
    assert any(str(b["marks"].get("COINA", ("",))[0]) == "3.5" for b in beats)
    assert beats[-1]["connected"] is False
    assert record.follow_running(tmp_path, now_ms=clock.ms) == "reference follow disconnected"


# -- rules v3: the conditional entry, written by the follow -------------------------------

from tests.momentum_v3_example import v3_fiche  # noqa: E402

V3 = v3_fiche()


def test_the_follow_triggers_the_reference_under_the_limit_and_a_restart_rebuilds_it(tmp_path):
    """The order at Confirm: the first mark at or under the buy limit 3.5333
    enters, under the pivot 3.500 too (Vincent, 2026-10-02/03)."""
    svc, clock, store = service(tmp_path, fiche=copy.deepcopy(V3))
    end = stream(svc, clock, [3.42, 3.45, 3.60, 3.52, 3.55], start=E + S)
    svc.flush(end, force=True)
    f = store.load(V3["plan_id"])
    assert record.validate(f) == []
    w = f["entry_window"]
    assert (w["state"], w["triggered_price"], w["triggered_at"]) == (
        "triggered", "3.42", record.iso(E + S))
    assert w["first_above_max_at"] == record.iso(E + 3 * S)
    assert f["result"]["state"] == "open" and f["status"] == "active"
    assert [e["kind"] for e in f["events"]].count("triggered") == 1
    again, clock2, _ = service(tmp_path, fiche=f, at=end)
    stream(again, clock2, [3.56], start=end + S)
    again.flush(end + 2 * S, force=True)
    f2 = store.load(V3["plan_id"])
    assert f2["entry_window"]["triggered_price"] == "3.42"
    assert [e["kind"] for e in f2["events"]].count("triggered") == 1


def test_a_plan_invalidated_before_entry_closes_without_a_reference_trade(tmp_path):
    """Above the buy limit, then at the stop: never entered, invalidated."""
    svc, clock, store = service(tmp_path, fiche=copy.deepcopy(V3))
    end = stream(svc, clock, [3.60, 3.58, 3.17], start=E + S)
    svc.flush(end, force=True)
    f = store.load(V3["plan_id"])
    assert f["entry_window"]["state"] == "invalidated" and f["status"] == "closed"
    assert f["result"]["exit"] is None and f["follow"]["observations"] == 3


def test_after_the_trigger_the_target_sells_the_position_and_ends_the_plan(tmp_path):
    svc, clock, store = service(tmp_path, fiche=copy.deepcopy(V3))
    end = stream(svc, clock, [3.52, 3.58, 3.63, 3.60], start=E + S)
    svc.flush(end, force=True)
    f = store.load(V3["plan_id"])
    assert f["entry_window"]["state"] == "target reached"
    assert f["result"]["target_sale"]["price"] == "3.63"
    assert f["result"]["exit"]["reason"] == "target" and f["result"]["exit"]["price"] == "3.63"
    assert f["status"] == "closed" and f["running"] is None


def test_a_new_plan_is_written_as_followed_at_its_first_observation(tmp_path):
    """Found in the VPS rehearsal (2026-10-02): a new plan was written as
    followed only at the next periodic flush, up to 10 s later — after the
    notifier the detection starts 12 s on. Its first observation is now
    written at once, so the alert leaves on that run."""
    svc, clock, store = service(tmp_path, fiche=copy.deepcopy(V3))
    svc.flush(E, force=True)                     # the periodic flush ran before any mark
    assert not record.followed(store.load(V3["plan_id"]))
    stream(svc, clock, [3.42], start=E + 2 * S)  # one mark, 2 s later: no periodic flush yet
    assert record.followed(store.load(V3["plan_id"]))
