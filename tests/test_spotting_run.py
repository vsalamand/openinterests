"""ONE HOURLY RUN OF SPOTTING, WHOLE (epic-spotting-notifications, S1): the operator's watchlist detected, each event
written once, one message to the operator's chat only, nothing on Testnet, missed closes dropped late, a rerun sending
nothing twice, the Coinbase wait bounded at :08, a market unread or removed, the replay command."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal as D

from openinterests.spotting import detect as dt
from openinterests.spotting import run as sr
from openinterests.spotting import send as sd
from openinterests.spotting import store

H, DAY, MIN = dt.H, dt.DAY, 60_000
MONDAY = int(datetime(2026, 12, 14, tzinfo=timezone.utc).timestamp() * 1000)
CLOSE = MONDAY + 2 * H
OP, OTHER = "0x" + "ab" * 20, "0x" + "cd" * 20
CHAT, TOKEN, BASE = 4242, "123:abc", "https://app.openinterests.trade"


def _daily():
    out = []
    for i in range(70, 0, -1):
        lo, hi = (D(90), D(110)) if i == 1 else (D(95), D(105)) if i <= 14 else (D(70), D(130))
        out.append({"t": MONDAY - i * DAY, "o": D(100), "h": hi, "l": lo, "c": D(100), "v": D(1)})
    return out


def _bars(sweep_at=CLOSE):
    """Hourly candles inside the day's range, one wick above yesterday's high (110) closing under it at `sweep_at`."""
    out = []
    for t in range(MONDAY - 30 * H, CLOSE, H):
        h = D(112) if t == sweep_at - H else D(101)
        out.append({"t": t, "o": D(100), "h": h, "l": D(99), "c": D(100), "v": D(1)})
    return out


class Telegram:
    def __init__(self):
        self.calls = []

    def __call__(self, token, payload, *, timeout=None):
        assert token == TOKEN and payload["chat_id"] == CHAT, payload
        self.calls.append(payload)
        return {"message_id": len(self.calls)}


def _inputs(tmp_path, *, at=CLOSE + 5 * MIN, net="mainnet", watch=None, tg=None, candles=None, **over):
    (tmp_path / "operator.json").write_text(json.dumps({"address": OP}))
    clock = {"now": at}
    watch = watch or {OP: ["SOL"], OTHER: ["SOL", "ETH"]}
    tg = tg if tg is not None else Telegram()

    def sleep(s):
        clock["now"] += int(s * 1000)

    def send(folder, chat, close_ms, lines, gate=None):
        return sd.deliver(folder, chat, close_ms, lines, token=TOKEN, base=BASE, now=lambda: clock["now"], call=tg,
                          sleep=sleep, gate=gate)
    x = sr.Inputs(
        watchlist=lambda a: watch.get(a, []), operator=lambda: OP, accounts=lambda: [OP, OTHER],
        candles=candles or (lambda coin: _bars()), daily=lambda coin: _daily(),
        funding=lambda coin, a, b: {"paid": {}, "in_force": {}},
        row=lambda coin: ({}, {"oi": D("2000000"), "volume_x": {"1h": D("3"), "24h": D("2.5")}}),
        now=lambda: clock["now"], sleep=sleep,
        send=send if net == "mainnet" else None,
        chat=lambda a: sd.chat_of(tmp_path, a, {sd.CHAT_ENV: str(CHAT)}, net),
        account_dir=lambda a: tmp_path / net / "accounts" / a)
    for k, v in over.items():
        setattr(x, k, v)
    return x, tg, clock


def test_an_event_on_the_operator_s_watchlist_reaches_the_operator_s_chat_once(tmp_path):
    x, tg, _ = _inputs(tmp_path)
    line = sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert line["events"] == 1 and line["sent"] == 1 and len(tg.calls) == 1
    #: THE OPERATOR'S STYLE NOT SET: SWING, THE READINGS ON 24 HOURS (S5, PO-OQ-3)
    assert "🧹 <b>SOL</b> swept PDH · PWH $110.00\nClose $100.00\n24h: Heavy volume" in tg.calls[0]["text"]
    [e] = store.events_at(tmp_path, CLOSE)
    assert e["oi_usd"] == "2000000" and e["spot"] is None and e["readings"] == [{"tone": "hot", "words": "Heavy volume"}]
    assert e["readings_by"] == {w: [{"tone": "hot", "words": "Heavy volume"}] for w in ("1h", "24h")}
    log = store.fates(tmp_path / "mainnet" / "accounts" / OP, e["id"], CLOSE)
    assert [x_["fate"] for x_ in log] == ["sending", "sent"]
    #: THE SECOND ACCOUNT, WATCHING SOL TOO: no chat, nothing logged nor sent (AD-10)
    assert not (tmp_path / "mainnet" / "accounts" / OTHER).exists()
    #: A RERUN IN THE WINDOW: nothing sent twice
    x2, tg2, _ = _inputs(tmp_path, at=CLOSE + 7 * MIN)
    again = sr.run(tmp_path, x2, net="mainnet", base=BASE)
    assert tg2.calls == [] and again["events"] == 0 and again["sent"] == 0
    assert store.runs(tmp_path, "2026-12-14")[0]["close_ms"] == CLOSE


def test_testnet_detects_and_logs_with_no_telegram_call(tmp_path):
    x, tg, _ = _inputs(tmp_path, net="testnet")
    line = sr.run(tmp_path, x, net="testnet", base=BASE)
    assert line["events"] == 1 and tg.calls == [] and "off" in line["sending"]
    assert len(store.events_at(tmp_path, CLOSE)) == 1


def test_a_close_missed_is_dropped_late_and_the_current_one_sent(tmp_path):
    store.save_markets(tmp_path, {"SOL": {"last_close_ms": CLOSE - 3 * H, "spent": []}})
    #: SOL's sweep a close ago, the run of that close missed; ETH's at the current close
    x, tg, _ = _inputs(tmp_path, watch={OP: ["SOL", "ETH"]},
                       candles=lambda coin: _bars(sweep_at=CLOSE - H if coin == "SOL" else CLOSE))
    line = sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert line["dropped"] == [{"coin": "SOL", "kind": "reclaim", "reason": "late"}] and line["sent"] == 1
    [msg] = tg.calls
    assert "<b>ETH</b> swept" in msg["text"] and "SOL" not in msg["text"]


def test_a_market_unread_gives_no_event_and_is_logged(tmp_path):
    def unread(coin):
        raise sr.Unread("candles not served")
    x, tg, _ = _inputs(tmp_path, candles=unread)
    line = sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert line["unread"] == ["SOL"] and line["events"] == 0 and tg.calls == []


def test_a_market_removed_from_the_watchlist_keeps_its_state_40_days_never_detected(tmp_path):
    """A watchlist read empty by accident never forgets the levels spent nor the funding's sign (edge review)."""
    store.save_markets(tmp_path, {"SOL": {"last_close_ms": CLOSE - H},
                                  "ETH": {"last_close_ms": CLOSE - H, "spent": {"PDH@1": 1}},
                                  "XRP": {"last_close_ms": CLOSE - 41 * 24 * H}})
    x, _, _ = _inputs(tmp_path)
    line = sr.run(tmp_path, x, net="mainnet", base=BASE)
    kept = store.markets(tmp_path)
    assert set(kept) == {"SOL", "ETH"} and kept["ETH"] == {"last_close_ms": CLOSE - H, "spent": {"PDH@1": 1}}
    assert line["coins"] == ["SOL"]


def test_the_coinbase_run_is_waited_for_until_08_at_most(tmp_path):
    x, tg, clock = _inputs(tmp_path, coinbase=lambda coin: True, coinbase_done=lambda c: False)
    sr.run(tmp_path, x, net="mainnet", base=BASE)
    sent_at = store.fates(tmp_path / "mainnet" / "accounts" / OP, store.events_at(tmp_path, CLOSE)[0]["id"], CLOSE)
    assert CLOSE + 8 * MIN <= sent_at[0]["t_ms"] < CLOSE + 9 * MIN and len(tg.calls) == 1


def test_s5_each_account_s_alert_reads_its_style_s_window(tmp_path):
    """PO-OQ-3 (framing 99-pre-order-review-s5, Vincent 2026-12-20): the account's Style picks the window. Intraday keeps
    the closed hour as served; Swing reads 24 hours, « Close » alone and « 24h: » leading the readings."""
    folder = tmp_path / "mainnet" / "accounts" / OP
    folder.mkdir(parents=True)
    (folder / "profile.json").write_text(json.dumps({"style": "intraday"}))
    hour = lambda coin: ({}, {"oi": D("2000000"), "volume_x": {"1h": D("3"), "24h": D("1.0")}})  # noqa: E731
    x, tg, _ = _inputs(tmp_path, row=hour)
    assert sr.run(tmp_path, x, net="mainnet", base=BASE)["sent"] == 1
    assert tg.calls[0]["text"].endswith("$110.00\nClose $100.00 · Heavy volume")
    #: THE SAME HOUR ON SWING: the day's volume usual, no reading, the close alone
    other = tmp_path / "swing"
    (other / "mainnet" / "accounts" / OP).mkdir(parents=True)
    (other / "mainnet" / "accounts" / OP / "profile.json").write_text(json.dumps({"style": "swing"}))
    x, tg, _ = _inputs(other, row=hour)
    assert sr.run(other, x, net="mainnet", base=BASE)["sent"] == 1
    assert tg.calls[0]["text"].endswith("$110.00\nClose $100.00")


def test_s5_an_event_written_before_s5_is_sent_with_its_hour_s_readings_as_served():
    e = {"kind": dt.RECLAIM, "readings": [{"words": "Heavy volume", "tone": "hot"}]}
    assert sr._readings_of(e, None) == {"readings": ["Heavy volume"], "window": None}
    e["readings_by"] = {"1h": [{"words": "Heavy volume", "tone": "hot"}], "24h": []}
    assert sr._readings_of(e, "intraday") == {"readings": ["Heavy volume"], "window": None}
    assert sr._readings_of(e, None) == {"readings": [], "window": "24h"}


def test_a_reading_unread_sends_the_event_without_it(tmp_path):
    def broken(coin):
        raise OSError("binance down")
    x, tg, _ = _inputs(tmp_path, row=broken)
    line = sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert line["sent"] == 1 and tg.calls[0]["text"].endswith("Close $100.00")


def test_the_replay_lists_the_events_of_a_day_never_scored(tmp_path):
    events = sr.replay(tmp_path, "SOL", candles=_bars(), daily=_daily(), funding={}, first_ms=MONDAY + H,
                       last_ms=CLOSE)
    assert [(e["kind"], e["close_ms"]) for e in events] == [("reclaim", CLOSE)]
    assert all("score" not in e and "pnl" not in e for e in events)


def _script():
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / "scripts" / "machine" / "spotting.py"
    spec = importlib.util.spec_from_file_location("spotting_script", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_entry_point_refuses_a_key_a_root_or_a_network_missing(tmp_path):
    main = _script().main
    assert main({}, []) == 2
    assert main({"OI_MOMENTUM_DIR": str(tmp_path), "OI_NETWORK": "testnet", "HL_SECRET": "x"}, []) == 2
    assert main({"OI_MOMENTUM_DIR": str(tmp_path)}, []) == 2


def test_the_entry_point_runs_on_testnet_without_sending(tmp_path):
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "OI_NETWORK": "testnet", "OI_SPOT_DIR": str(tmp_path / "spot")}

    def no_call(*a, **k):
        raise AssertionError("Testnet never calls Telegram")
    assert _script().main(env, [], clock=lambda: CLOSE / 1000 + 300, call=no_call) == 0
    [line] = store.runs(tmp_path, "2026-12-14")
    assert line["coins"] == [] and "off" in line["sending"] and line["weight"] == 0


def test_a_close_whose_candle_is_not_served_yet_is_judged_at_the_next_run(tmp_path):
    """Blind review: the close's candle absent at :04:30 never marks the close done unjudged."""
    store.save_markets(tmp_path, {"SOL": {"last_close_ms": CLOSE - H}})
    x, tg, _ = _inputs(tmp_path, candles=lambda coin: _bars()[:-1])
    line = sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert line["unread"] == ["SOL"] and tg.calls == [] and store.markets(tmp_path)["SOL"]["last_close_ms"] == CLOSE - H
    #: THE NEXT HOUR'S RUN JUDGES IT, PAST ITS WINDOW: logged dropped late, never lost unjudged
    later = lambda coin: _bars() + [{"t": CLOSE, "o": D(100), "h": D(101), "l": D(99), "c": D(100), "v": D(1)}]  # noqa: E731
    x2, tg2, _ = _inputs(tmp_path, at=CLOSE + H + 5 * MIN, candles=later)
    line2 = sr.run(tmp_path, x2, net="mainnet", base=BASE)
    assert line2["dropped"] == [{"coin": "SOL", "kind": "reclaim", "reason": "late"}] and tg2.calls == []


def test_a_daily_unread_judges_nothing(tmp_path):
    x, tg, _ = _inputs(tmp_path, daily=lambda coin: [])
    line = sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert line["unread"] == ["SOL"] and line["events"] == 0 and "SOL" not in store.markets(tmp_path)


def test_a_send_after_12_and_a_refusal_are_in_the_run_s_line(tmp_path):
    x, tg, _ = _inputs(tmp_path, at=CLOSE + 13 * MIN)
    line = sr.run(tmp_path, x, net="mainnet", base=BASE)
    [late] = line["late_sends"]
    assert (late["coin"], late["kind"], late["t_ms"]) == ("SOL", "reclaim", CLOSE + 13 * MIN)

    def blocked(token, payload, *, timeout=None):
        raise sd.Refused(403, "Forbidden: bot was blocked by the user", None)
    (tmp_path / "b").mkdir()
    x2, _, _ = _inputs(tmp_path / "b", tg=blocked)
    assert sr.run(tmp_path / "b", x2, net="mainnet", base=BASE)["refused"] == [
        {"coin": "SOL", "kind": "reclaim", "reason": "403"}]


def test_a_run_that_fails_still_writes_its_line_and_two_runs_never_overlap(tmp_path):
    def broken(coin):
        raise RuntimeError("boom")
    x, _, _ = _inputs(tmp_path, candles=broken)
    try:
        sr.run(tmp_path, x, net="mainnet", base=BASE)
    except RuntimeError:
        pass
    [line] = store.runs(tmp_path, "2026-12-14")
    assert line["failed"] == "RuntimeError: boom"
    x2, tg, _ = _inputs(tmp_path)
    with store.run_lock(tmp_path) as mine:
        assert mine
        held = sr.run(tmp_path, x2, net="mainnet", base=BASE)
        assert held["notes"] == ["another run in progress"] and held["duration_s"] == 0.0
    assert tg.calls == []


def test_the_entry_point_on_mainnet_sends_to_the_product_s_address_and_fails_unconfigured(tmp_path):
    """Verification review: Mainnet's send wiring; its bot's settings missing is a failed run (its unit alerts),
    never a silent « detects only »."""
    script = _script()
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "OI_NETWORK": "mainnet", "OI_SPOT_DIR": str(tmp_path / "spot")}
    assert script.main(env, [], clock=lambda: CLOSE / 1000 + 300, call=Telegram()) == 1
    [line] = store.runs(tmp_path, "2026-12-14")
    assert line["sending"] == "not configured"
    x, base = script._inputs(tmp_path, dict(env, **{sd.TOKEN_ENV: TOKEN}), "mainnet", clock=lambda: CLOSE / 1000,
                             sleep=lambda s: None, call=Telegram())
    assert base == "https://app.openinterests.trade" and x.send is not None
    x, _ = script._inputs(tmp_path, dict(env, OI_NETWORK="testnet", **{sd.TOKEN_ENV: TOKEN}), "testnet",
                          clock=lambda: CLOSE / 1000, sleep=lambda s: None, call=Telegram())
    assert x.send is None


def test_the_replay_command_refuses_a_bad_day(tmp_path, capsys):
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "OI_NETWORK": "mainnet"}
    main = _script().main
    assert main(env, ["--replay"]) == 2 and main(env, ["--replay", "17-12"]) == 2
    assert main(env, ["--replay", "2026-12-14", "--coin"]) == 2
    assert main(env, ["--replay", "2026-12-14"]) == 2 and "no operator" in capsys.readouterr().err


def test_the_coinbase_collector_s_files_are_its_own():
    from pathlib import Path
    from openinterests.market.spot import coinbase_trades as ct
    script = _script()
    assert Path("/s") / script.STATUS == ct.status_path("/s")
    assert Path("/s") / script.WATCHED == ct.status_path("/s").parent / ct.WATCHED


def test_a_market_new_to_spotting_never_announces_a_level_broken_days_ago(tmp_path):
    """Independent review: SOL above yesterday's high for hours when first watched: its warm closes spend the level."""
    def above(coin):
        return [{"t": t, "o": D(112), "h": D(113), "l": D(111), "c": D(112), "v": D(1)}
                for t in range(MONDAY - 30 * H, CLOSE, H)]
    x, tg, _ = _inputs(tmp_path, candles=above)
    line = sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert line["events"] == 0 and tg.calls == [] and store.markets(tmp_path)["SOL"]["last_close_ms"] == CLOSE
    assert any("funding" in n for n in line["notes"])


def test_7_7_a_state_written_before_it_is_read_and_the_earlier_events_stay_byte_for_byte(tmp_path):
    """Story 7.7 (SP-REQ-06): SOL's state as S1 wrote it (`sign`, no `flip_sign`), the month's events file already
    holding earlier lines; the run records the flip against that sign, appends, and rewrites no earlier line."""
    store.save_markets(tmp_path, {"SOL": {"spent": [], "sign": -1, "cooldown_ms": CLOSE - 3 * H,
                                          "last_close_ms": CLOSE - H}})
    earlier = {"id": dt.event_id("SOL", dt.FUNDING_FLIP, [], CLOSE - 27 * H), "coin": "SOL", "kind": dt.FUNDING_FLIP,
               "levels": [], "close_ms": CLOSE - 27 * H, "close": "100", "extreme": None, "move": None,
               "mean_rate": "-0.00001", "bridged_hour_ms": None, "spot": None, "readings": [], "oi_usd": None}
    store.write_events(tmp_path, [earlier])
    before = store.events_path(tmp_path, CLOSE).read_bytes()
    paid = {CLOSE - i * H: D("0.00001") for i in range(30)}
    x, _, _ = _inputs(tmp_path, funding=lambda coin, a, b: {"paid": paid, "in_force": {}})
    line = sr.run(tmp_path, x, net="mainnet", base=BASE)
    after = store.events_path(tmp_path, CLOSE).read_bytes()
    assert line["events"] == 2 and after.startswith(before) and after != before
    assert sorted(e["kind"] for e in store.events_at(tmp_path, CLOSE)) == [dt.FUNDING_FLIP, dt.RECLAIM]
    sol = store.markets(tmp_path)["SOL"]
    assert sol["sign"] == sol["flip_sign"] == 1 and sol["cooldown_ms"] == CLOSE + DAY


def _flips(root):
    """SOL's funding flips written, oldest first: `(close_ms, sign)`."""
    return [(e["close_ms"], dt._sign(D(e["mean_rate"])))
            for e in store.events_of(root, "SOL", CLOSE - 7 * DAY, CLOSE + DAY) if e["kind"] == dt.FUNDING_FLIP]


def _written_flip(close_ms, mean_rate):
    return {"id": dt.event_id("SOL", dt.FUNDING_FLIP, [], close_ms), "coin": "SOL", "kind": dt.FUNDING_FLIP,
            "levels": [], "close_ms": close_ms, "close": "100", "extreme": None, "move": None, "mean_rate": mean_rate,
            "bridged_hour_ms": None, "spot": None, "readings": [], "oi_usd": None}


def test_7_7_a_state_written_mid_cooldown_is_seeded_from_the_last_flip_written_not_its_turned_sign(tmp_path):
    """Review of 54cb132a: SOL flipped negative 23 hours before this close and turned positive inside the cooldown, its
    state written by S1 then (`sign` +1, no `flip_sign`). The cooldown ends at the next close: a positive mean that held
    is recorded once, then; a mean back to negative records nothing."""
    end = CLOSE + H
    flip = _written_flip(end - DAY, "-0.00001")
    later = lambda coin: _bars() + [{"t": t, "o": D(100), "h": D(101), "l": D(99), "c": D(100), "v": D(1)}  # noqa: E731
                                    for t in (CLOSE, CLOSE + H)]
    for case, rate, want in (("held", "0.00001", [(end - DAY, -1), (end, 1)]), ("back", "-0.00001", [(end - DAY, -1)])):
        root = tmp_path / case
        root.mkdir()
        store.save_markets(root, {"SOL": {"spent": [], "sign": 1, "cooldown_ms": end, "last_close_ms": CLOSE - H}})
        store.write_events(root, [flip])
        paid = {CLOSE + 2 * H - i * H: D(rate) for i in range(30)}
        for at in (CLOSE, CLOSE + H, CLOSE + 2 * H):
            x, _, _ = _inputs(root, at=at + 5 * MIN, candles=later,
                              funding=lambda coin, a, b: {"paid": paid, "in_force": {}})
            sr.run(root, x, net="mainnet", base=BASE)
        assert _flips(root) == want, case
        assert store.markets(root)["SOL"]["flip_sign"] == want[-1][1]


def test_7_7_a_state_whose_cooldown_ended_is_seeded_from_its_sign_and_records_no_stale_flip(tmp_path):
    """Review of 06fa67b1 (story 7.7, « Seeded »: no flip at that close): SOL flipped negative six days ago, turned
    positive inside that cooldown and held; its state, written by S1 after, says `sign` +1. Seeded from the flip
    written, installing 7.7 would alert a change days old: seeded from `sign`, nothing."""
    store.save_markets(tmp_path, {"SOL": {"spent": [], "sign": 1, "cooldown_ms": CLOSE - 5 * DAY,
                                          "last_close_ms": CLOSE - H}})
    store.write_events(tmp_path, [_written_flip(CLOSE - 6 * DAY, "-0.00001")])
    paid = {CLOSE - i * H: D("0.00001") for i in range(30)}
    x, _, _ = _inputs(tmp_path, funding=lambda coin, a, b: {"paid": paid, "in_force": {}})
    sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert _flips(tmp_path) == [(CLOSE - 6 * DAY, -1)] and store.markets(tmp_path)["SOL"]["flip_sign"] == 1


def test_an_event_a_failed_run_wrote_gets_its_fate_at_the_next_run(tmp_path):
    """Independent review: written, then the run failed before sending: the next hour logs it dropped late."""
    x, tg, _ = _inputs(tmp_path, accounts=lambda: (_ for _ in ()).throw(RuntimeError("accounts unread")))
    try:
        sr.run(tmp_path, x, net="mainnet", base=BASE)
    except RuntimeError:
        pass
    [e] = store.events_at(tmp_path, CLOSE)
    later = lambda coin: _bars() + [{"t": CLOSE, "o": D(100), "h": D(101), "l": D(99), "c": D(100), "v": D(1)}]  # noqa: E731
    x2, tg2, _ = _inputs(tmp_path, at=CLOSE + H + 5 * MIN, candles=later)
    assert sr.run(tmp_path, x2, net="mainnet", base=BASE)["dropped"] == [
        {"coin": "SOL", "kind": "reclaim", "reason": "late"}]
    assert [f["fate"] for f in store.fates(tmp_path / "mainnet" / "accounts" / OP, e["id"], CLOSE)] == ["dropped"]


def test_systemd_s_stop_is_an_exit_that_writes_the_run_s_line(tmp_path):
    """Independent review: TimeoutStartSec's SIGTERM at :15 runs the `finally`; the handler is put back after."""
    import os
    import signal
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "OI_NETWORK": "testnet", "OI_SPOT_DIR": str(tmp_path / "spot")}
    before = signal.getsignal(signal.SIGTERM)

    def stopped(*a, **k):
        os.kill(os.getpid(), signal.SIGTERM)
    script = _script()
    real = script._inputs

    def inputs(*a, **k):
        x, base = real(*a, **k)
        x.watched = stopped
        return x, base
    script._inputs = inputs
    try:
        script.main(env, [], clock=lambda: CLOSE / 1000 + 300)
    except SystemExit as exc:
        assert exc.code == 143
    [line] = store.runs(tmp_path, "2026-12-14")
    assert line["failed"].startswith("SystemExit") and signal.getsignal(signal.SIGTERM) == before


# -- pre-order review S4 (design 2.4.0, AD-86): the typical orders reviewed after the sends ---------------------------

def _reviewer(tg, *, fail=False):
    seen = []

    def review(events):
        #: WHAT HAD LEFT FOR TELEGRAM WHEN THE REVIEW BEGAN
        seen.append({"sent_before": len(tg.calls), "events": [(e["coin"], e["close_ms"]) for e in events]})
        if fail:
            raise OSError("the map's candles not read")
        return [{"v": 1, "event_id": e["id"], "side": "long", "close_ms": e["close_ms"], "coin": e["coin"]}
                for e in events]
    return review, seen


def test_at25_the_typical_orders_are_reviewed_after_the_close_s_sends_and_written(tmp_path):
    tg = Telegram()
    review, seen = _reviewer(tg)
    x, _, _ = _inputs(tmp_path, tg=tg, review=review)
    line = sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert seen == [{"sent_before": 1, "events": [("SOL", CLOSE)]}]
    assert line["reviewed"] == 1 and "review_s" in line
    [e] = store.events_at(tmp_path, CLOSE)
    assert [(t["event_id"], t["side"]) for t in store.typical_in(tmp_path, CLOSE, CLOSE + 1)] == [(e["id"], "long")]
    #: A RERUN OF THE CLOSE DETECTS NOTHING NEW AND REVIEWS NOTHING
    again = sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert len(seen) == 1 and "reviewed" not in again and len(store.typical_in(tmp_path, CLOSE, CLOSE + 1)) == 1


def test_at25_a_review_that_fails_leaves_the_events_the_sends_and_the_run_s_line(tmp_path):
    tg = Telegram()
    review, seen = _reviewer(tg, fail=True)
    x, _, _ = _inputs(tmp_path, tg=tg, review=review)
    line = sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert line["events"] == 1 and line["sent"] == 1 and len(tg.calls) == 1 and "failed" not in line
    assert "reviewed" not in line and any(n.startswith("typical orders not reviewed: OSError") for n in line["notes"])
    assert store.typical_in(tmp_path, CLOSE, CLOSE + 1) == []
    [kept] = store.runs(tmp_path, "2026-12-14")
    assert kept["notes"] == line["notes"]


def test_each_phase_is_said_as_it_starts_and_a_run_stopped_in_its_review_names_it(tmp_path):
    """INCIDENT OF 2026-12-21: three runs stopped by systemd at :15 had printed nothing; their lines said `failed:
    SystemExit: 143` only. Each phase is now said as it starts, and the line of a run stopped on its way names it."""
    import pytest
    said = []

    def review(events):
        raise SystemExit(143)                           # systemd's stop at :15, as the script's SIGTERM handler raises it
    x, tg, _ = _inputs(tmp_path, review=review, say=said.append)
    with pytest.raises(SystemExit):
        sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert said == ["watchlist", "detection of 1 markets", "readings of 1 events", "sends", "review of 1 events"]
    [kept] = store.runs(tmp_path, "2026-12-14")
    assert kept["failed"] == "SystemExit: 143" and kept["phase"] == "review of 1 events" and kept["sent"] == 1
    #: A RUN THAT ENDS KEEPS NO PHASE
    x2, _, _ = _inputs(tmp_path, at=CLOSE + 7 * MIN, say=said.append)
    assert "phase" not in sr.run(tmp_path, x2, net="mainnet", base=BASE)


def test_at25_testnet_reviews_its_close_too(tmp_path):
    review, seen = _reviewer(Telegram())
    x, _, _ = _inputs(tmp_path, net="testnet", review=review)
    assert sr.run(tmp_path, x, net="testnet", base=BASE)["reviewed"] == 1 and len(seen) == 1


def test_at24_the_catch_up_s_earlier_closes_are_not_reviewed(tmp_path):
    store.save_markets(tmp_path, {"SOL": {"last_close_ms": CLOSE - 3 * H, "spent": []}})
    tg = Telegram()
    review, seen = _reviewer(tg)
    x, _, _ = _inputs(tmp_path, tg=tg, review=review, watch={OP: ["SOL", "ETH"]},
                      candles=lambda coin: _bars(sweep_at=CLOSE - H if coin == "SOL" else CLOSE))
    line = sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert line["events"] == 2 and seen[0]["events"] == [("ETH", CLOSE)]


def test_at26_the_review_shows_nothing_the_alert_and_the_events_file_unchanged(tmp_path):
    def run(folder, review):
        tg = Telegram()
        x, _, _ = _inputs(folder, tg=tg, **({"review": review(tg)[0]} if review else {}))
        sr.run(folder, x, net="mainnet", base=BASE)
        return tg.calls, store.events_path(folder, CLOSE).read_bytes()
    (tmp_path / "with").mkdir()
    (tmp_path / "without").mkdir()
    assert run(tmp_path / "with", _reviewer) == run(tmp_path / "without", None)
