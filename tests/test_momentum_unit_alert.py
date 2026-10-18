"""A FAILED MOMENTUM DETECTION IS SAID IN TELEGRAM (Vincent, 2026-10-02).

The 16:00 UTC detection of 2026-10-02 failed at its start and no one knew:
that close issued no plan. systemd now starts `momentum_unit_alert.py` on the
detection's failure (`OnFailure=`); it reads the unit's result and its last
error line and sends one message, without any key."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from tests.l4_telegram_double import TelegramDouble

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"
JETON, CHAT = "jeton-alert", 424242
#: The real journal lines of the 2026-10-02 16:00:05 UTC failure.
JOURNAL_1600 = [
    "Starting openinterests-momentum-detect.service - OpenInterests - Momentum Breakout "
    "Swing rules v3, detection after a 4h close...",
    "Traceback (most recent call last):",
    '  File "/root/openinterests/src/openinterests/research/momentum_breakout/candles.py", '
    "line 114, in _mark",
    "    os.replace(tmp, self.flag)",
    "FileNotFoundError: [Errno 2] No such file or directory: "
    "'/var/lib/openinterests/momentum-breakout/reads/priority.json.tmp' -> "
    "'/var/lib/openinterests/momentum-breakout/reads/priority.json'",
    "openinterests-momentum-detect.service: Main process exited, code=exited, "
    "status=1/FAILURE",
    "openinterests-momentum-detect.service: Failed with result 'exit-code'.",
    "Failed to start openinterests-momentum-detect.service - OpenInterests - Momentum "
    "Breakout Swing rules v3, detection after a 4h close."]
SHOW_1600 = {"Result": "exit-code", "ExecMainStartTimestamp": "@1790956805",
             "Description": "OpenInterests - Momentum Breakout Swing rules v3, detection "
                            "after a 4h close"}


def script():
    spec = importlib.util.spec_from_file_location(
        "momentum_unit_alert", ROOT / "scripts" / "machine" / "momentum_unit_alert.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def env(**more):
    return {"OI_TG_TOKEN_AGENT": JETON, "OI_TG_CHAT_AGENT": str(CHAT), **more}


def test_the_failed_detection_names_its_close_and_its_last_error():
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    m = script()
    assert m.main(["openinterests-momentum-detect.service"], env(),
                  show=lambda u: SHOW_1600, journal=lambda u: JOURNAL_1600,
                  transport=double) == 0
    [sent] = [x["text"] for x in double.envoyes.values()]
    assert sent.startswith("⚠️ <b>Momentum detection failed</b> · 4h close of 18:00 Paris")
    assert "3 attempts failed: no plan comes from this close." in sent
    assert "Last error: FileNotFoundError: [Errno 2]" in sent
    assert sent.endswith("· each failure is logged.")


def test_another_unit_is_named_by_its_description():
    m = script()
    sent = m.text("openinterests-momentum-follow.service",
                  {"Result": "signal", "Description": "OpenInterests - Momentum follow"},
                  None)
    assert sent == "⚠️ <b>OpenInterests - Momentum follow failed</b>\nResult: signal"


def test_the_alert_holds_no_key_and_refuses_one():
    m = script()
    assert m.main(["openinterests-momentum-detect.service"], env(HL_AGENT_KEY="x")) == 2
    assert m.main([], env()) == 2
    unit = (DEPLOY / "openinterests-alert@.service").read_text()
    assert "EnvironmentFile=/etc/openinterests/approval.env" in unit
    assert "momentum_unit_alert.py %i" in unit
    assert "testnet.env" not in unit and "HL_" not in unit


def test_the_detection_says_its_failure_and_the_installer_installs_the_alert():
    detect = (DEPLOY / "openinterests-momentum-detect.service").read_text()
    assert "OnFailure=openinterests-alert@%n.service" in detect
    assert "openinterests-alert@.service" in (DEPLOY / "install-momentum.sh").read_text()


def test_a_dry_run_sends_nothing(capsys):
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    assert script().main(["--dry-run", "openinterests-momentum-detect.service"], env(),
                         show=lambda u: SHOW_1600, journal=lambda u: JOURNAL_1600,
                         transport=double) == 0
    assert double.envoyes == {}
    assert "Momentum detection failed" in capsys.readouterr().out


# -- retried by itself, every failure logged (Vincent, 2026-10-03) ----------------------------

def log_script():
    spec = importlib.util.spec_from_file_location(
        "momentum_unit_failure_log",
        ROOT / "scripts" / "machine" / "momentum_unit_failure_log.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_detection_retries_three_times_within_the_hour_and_alerts_only_then():
    import re
    detect = (DEPLOY / "openinterests-momentum-detect.service").read_text()
    unit = dict(re.findall(r"^(\w+)=(.*)$", detect, re.M))
    assert (unit["Restart"], unit["RestartSec"], unit["RestartMode"]) == (
        "on-failure", "60", "direct")
    assert int(unit["StartLimitBurst"]) == script().ATTEMPTS == 3
    #: three attempts at their timeout, a minute apart, stay inside the window,
    #: and the window inside the 4h close: every attempt judges the same candle
    attempts = 3 * int(unit["TimeoutStartSec"]) + 2 * int(unit["RestartSec"])
    assert attempts <= int(unit["StartLimitIntervalSec"]) < 4 * 3600
    assert "ExecStopPost=-/root/openinterests/.venv/bin/python " \
           "/root/openinterests/scripts/machine/momentum_unit_failure_log.py %n" in detect


def test_each_failed_attempt_is_logged_with_its_traceback(tmp_path):
    m = log_script()
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "SERVICE_RESULT": "exit-code",
           "EXIT_CODE": "exited", "EXIT_STATUS": "1", "INVOCATION_ID": "abc"}
    unit = "openinterests-momentum-detect.service"
    seen = []
    for at in (1790956805, 1790956870):
        assert m.main([unit], env, journal=lambda i: seen.append(i) or JOURNAL_1600,
                      clock=lambda: at) == 0
    rows = [__import__("json").loads(l)
            for l in (tmp_path / "failures.jsonl").read_text().splitlines()]
    assert seen == ["openinterests-momentum-detect.service"] * 2
    assert [(r["close_s"], r["attempt"]) for r in rows] == [(1790956800, 1), (1790956800, 2)]
    assert rows[0]["traceback"][0] == "Traceback (most recent call last):"
    assert rows[0]["traceback"][-1].startswith("FileNotFoundError: [Errno 2]")
    assert (rows[0]["result"], rows[0]["exit_status"]) == ("exit-code", "1")


def test_a_success_logs_nothing_and_the_log_never_fails_the_unit(tmp_path):
    m = log_script()
    unit = "openinterests-momentum-detect.service"
    assert m.main([unit], {"OI_MOMENTUM_DIR": str(tmp_path), "SERVICE_RESULT": "success"}) == 0
    assert not (tmp_path / "failures.jsonl").exists()
    #: a log it cannot write is said, never turned into a failure of the unit
    assert m.main([unit], {"OI_MOMENTUM_DIR": str(tmp_path / "missing"),
                           "SERVICE_RESULT": "exit-code"}, journal=lambda i: [],
                  sleep=lambda s: None) == 0


def test_the_log_waits_for_journald_to_hold_the_traceback(tmp_path):
    """On the VPS, two attempts of three read their journal before journald
    had written it: the log reads again until the traceback is there."""
    m = log_script()
    reads = iter([[], ["Starting x"], JOURNAL_1600])
    assert m.main(["openinterests-momentum-detect.service"],
                  {"OI_MOMENTUM_DIR": str(tmp_path), "SERVICE_RESULT": "exit-code",
                   "INVOCATION_ID": "abc"},
                  journal=lambda i: next(reads), clock=lambda: 1790956805,
                  sleep=lambda s: None) == 0
    row = __import__("json").loads((tmp_path / "failures.jsonl").read_text())
    assert row["traceback"][-1].startswith("FileNotFoundError: [Errno 2]")


def test_a_failed_engine_pass_names_its_close_what_it_wrote_and_its_last_error(tmp_path):
    """Vincent, 2026-10-12: the strategy engine — every recommendation's source since lot 1 — failed silently.
    Its unit names the alert; the message says the close, the recommendations written before the failure, the
    last error; no automatic retry (a separate decision)."""
    import json
    unit = (DEPLOY / "openinterests-strategies-engine.service").read_text()
    assert "OnFailure=openinterests-alert@%n.service" in unit
    recs = tmp_path / "recommendations"
    recs.mkdir()
    for coin, close in (("ETH", "2026-10-12T12:00:00.000Z"), ("SOL", "2026-10-12T12:00:00.000Z"), ("BTC", "2026-10-12T08:00:00.000Z")):
        (recs / f"x--{coin}.json").write_text(json.dumps({"schema": "strategy-recommendation/1", "close": close}))
    (recs / "x--ETH.events.jsonl").write_text("{}\n")
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    show = {"Result": "exit-code", "ExecMainStartTimestamp": "@1791808920", "Description": "OpenInterests - engine"}
    assert script().main(["openinterests-strategies-engine.service"], env(OI_MOMENTUM_DIR=str(tmp_path)),
                         show=lambda u: show, journal=lambda u: ["RuntimeError: the read failed"], transport=double) == 0
    [sent] = [x["text"] for x in double.envoyes.values()]
    assert sent.splitlines() == ["⚠️ <b>Strategy engine failed</b> · close of 14:00 Paris",
                                 "3 attempts failed · 2 recommendations written; the rest of this close is not judged.",
                                 "Last error: RuntimeError: the read failed"]


def test_the_engine_retries_three_times_on_the_same_close_and_alerts_only_then():
    """Vincent, 2026-10-12: the engine's automatic retry, as the detection's — three attempts, all inside the same
    close: since the hourly timer (timeframe mandate §4), two minutes apart and within its hour; the alert only once
    the three have failed; each attempt logged."""
    import re
    engine = (DEPLOY / "openinterests-strategies-engine.service").read_text()
    unit = dict(re.findall(r"^(\w+)=(.*)$", engine, re.M))
    assert (unit["Restart"], unit["RestartSec"], unit["RestartMode"]) == ("on-failure", "120", "direct")
    assert int(unit["StartLimitBurst"]) == script().ATTEMPTS == 3
    attempts = 3 * int(unit["TimeoutStartSec"]) + 2 * int(unit["RestartSec"])
    #: the timer starts the pass two minutes after the close: every attempt ends before the next close
    assert attempts <= int(unit["StartLimitIntervalSec"]) and 120 + attempts < 3600
    assert "ExecStopPost=-/root/openinterests/.venv/bin/python " \
           "/root/openinterests/scripts/machine/momentum_unit_failure_log.py %n" in engine
